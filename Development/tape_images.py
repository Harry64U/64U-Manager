# SPDX-License-Identifier: GPL-2.0-or-later
"""Tape readers yield PETSCII names and complete PRGs, never executable code."""
from struct import unpack_from
from functools import reduce
from operator import xor
import re


def program(name, start, data):
    if not data or start + len(data) > 65536:
        raise ValueError('The program length does not match its load address.')
    return name.rstrip(b'\0 \xa0') or b'UNTITLED', start.to_bytes(2, 'little') + data


def t64(raw):
    if len(raw) < 64 or not raw.lower().startswith((b'c64 tape', b'c64s tape')):
        raise ValueError('This is not a recognized T64 header.')
    version, count, used = unpack_from('<HHH', raw, 32)
    end = 64 + count * 32
    if version not in (256, 257, 512) or end > len(raw) or not 0 < used <= count <= 4096:
        raise ValueError('Check the T64 version and directory size.')
    files, ranges = [], []
    skipped = 0
    for pos in range(64, end, 32):
        kind, flags, start, stop, offset = unpack_from('<BBHH2xI', raw, pos)
        if not kind:
            continue
        if kind != 1 or flags and flags & 15 != 2:
            skipped += 1
            continue
        limit = offset + (stop or 65536) - start
        if not end <= offset < limit <= len(raw):
            raise ValueError('A T64 entry points outside the program area.')
        ranges.append((offset, limit))
        files.append(program(raw[pos+16:pos+32], start, raw[offset:limit]))
    ranges.sort()
    if len(files) + skipped != used or any(a[1] > b[0] for a,b in zip(ranges, ranges[1:])):
        raise ValueError('The tape directory count or program boundaries are inconsistent.')
    return files, f'{skipped} unsupported entries skipped.' if skipped else ''


def durations(raw):
    """Decode standard C64 KERNAL full-wave recordings, versions 0 and 1."""
    if (len(raw)<20 or raw[:12]!=b'C64-TAPE-RAW' or raw[12]>1 or raw[13]
            or int.from_bytes(raw[16:20],'little')!=len(raw)-20):
        raise ValueError('Use a C64 TAP version 0 or 1 with a complete pulse stream.')
    pulses = bytearray()
    pos = 20
    while pos<len(raw):
        length = raw[pos]
        pos += 1
        if length==0 and raw[12]:
            if pos+3>len(raw):
                raise ValueError('The final tape pulse is incomplete.')
            length = int.from_bytes(raw[pos:pos+3],'little')//8
            pos += 3
        pulses.append(min(length,255))
    return pulses


def tap_blocks(lengths):
    pulses = lengths.translate(bytes(1 if 36<=n<=54 else 2 if 55<=n<=73 else 3 if 74<=n<=100 else 0
                                     for n in range(256)))
    i = 0
    while True:
        i = pulses.find(b'\1'*8+b'\3\2',i)
        if i<0:
            return
        begin = i
        while begin and pulses[begin-1] == 1:
            begin -= 1
        i += 8
        block = bytearray()
        checksum = 0
        while i+20<=len(pulses) and pulses[i:i+2]==b'\3\2':
            i += 2
            value = 0
            for bit in range(9):
                a,b = pulses[i],pulses[i+1]
                i += 2
                if a+b!=3 or not a or not b:
                    break
                value |= (a-1)<<bit
            else:
                if value.bit_count()%2:
                    block.append(value&255)
                    if len(block)>9:
                        checksum ^= value&255
                    continue
            break
        if len(block)>10 and not checksum and pulses[i:i+2]==b'\3\1' and block[:9] in (
                bytes(range(137,128,-1)),bytes(range(9,0,-1))):
            yield begin,i+2,block[0]==9,bytes(block[9:-1])
        else:
            yield begin,i,None,None


def turbo250(pulses):
    """Follow pilot and countdown at any bit offset. Never infer missing file lengths."""
    bits = pulses.translate(bytes(48 if 19<=n<=32 else 49 if 33<=n<=49 else 63 for n in range(256)))
    sync = b''.join(f'{n:08b}'.encode() for n in [2]*8+list(range(9,0,-1)))

    def read_bytes(i,count):
        stop = i+8*count
        if stop>len(bits) or bits.find(b'?',i,stop)>=0:
            return None
        return int(bits[i:stop],2).to_bytes(count,'big')

    pos = 0
    header = None
    while True:
        marker = bits.find(sync,pos)
        if marker<0:
            if header:
                yield pos,pos,None
            return
        pos = marker+len(sync)
        # Include the complete pilot, even when not byte-aligned in the dump.
        while marker >= 8 and bits[marker-8:marker] == b'00000010':
            marker -= 8
        flag = read_bytes(pos,1)
        if flag in (b'\1',b'\2'):
            if header:
                yield marker,pos,None
            header = read_bytes(pos,22)
            begin = marker
            header_end = pos+22*8
            if not header:
                yield marker,pos,None
            continue
        if flag!=b'\0' or not header:
            header = None
            yield marker,pos,None
            continue
        start,end = unpack_from('<HH',header,1)
        count = (end or 65536)-start
        block = read_bytes(pos+8,count+1) if count>0 else None
        if block and not reduce(xor,block):
            # Only count known header sizes. A separate recording between
            # header and data must not be hidden by a successful checksum.
            if marker-header_end>=170*8 and read_bytes(header_end,170) is not None:
                header_end += 170*8
            if unaccounted(pulses[header_end:marker],[]):
                yield header_end,marker,None
            yield begin,pos+8*(count+2),program(header[6:22],start,block[:-1])
            pos += 8*(count+2)
        else:
            yield marker,pos,None
        header = None


def pavloda(pulses):
    """Early Pavloda only. One long pulse or a pair of short pulses per bit."""
    symbols = pulses.translate(bytes(1 if 24<=n<=39 else 2 if 51<=n<=75 else 0 for n in range(256)))
    pilot = re.compile(b'(?<!\x02)\x02{512,}\x01\x01')
    cursor = 0
    while match:=pilot.search(symbols,cursor):
        pos = cursor = match.end()

        def take(count):
            nonlocal pos
            buf = bytearray()
            for _ in range(count):
                value = 0
                for _ in range(8):
                    value <<= 1
                    if symbols[pos:pos+1]==b'\2':
                        pos += 1
                    elif symbols[pos:pos+2]==b'\1\1':
                        value |= 1
                        pos += 2
                    else:
                        return None
                buf.append(value)
            return bytes(buf)

        addresses = take(4)
        if addresses:
            start,end = unpack_from('<HH',addresses)
            count = (end or 65536)-start
            data = take(count+1) if count>0 else None
            if data and (sum(data[:-1])+count)&255==data[-1]:
                yield match.start(),pos,program(f'PAVLODA {start:04X}'.encode(),start,data[:-1])
                cursor = pos
                continue
        yield match.start(),pos,None


def super_pavloda(pulses, timings):
    """Decode a primary record and its numbered pages, retaining cross-byte bits."""
    symbols = pulses.translate(bytes(next((i for i,t in enumerate(timings,1)
                                            if abs(n-t) <= 7),0) for n in range(256)))
    pilot = re.compile(rb'(?<!\x01)\x01{24,}\x02')
    cursor = 0
    chain = None
    while match := pilot.search(symbols,cursor):
        pos = cursor = match.end()
        # The medium pulse ending the leader switched the reader from 2 to 1.
        first = True
        pending = 0
        bits = 0

        def take(count):
            nonlocal pos, first, bits, pending
            data = bytearray()
            while len(data)<count:
                if pos>=len(symbols) or not symbols[pos]:
                    return None
                pulse = symbols[pos]
                pos += 1
                value,width = (((1,1),(0,2),(1,2)) if first else
                               ((0,1),(1,1),(0,2)))[pulse-1]
                if pulse == 2:
                    first = not first
                pending = (pending<<width) | value
                bits += width
                if bits>=8:
                    bits -= 8
                    data.append(pending>>bits)
                    pending &= (1<<bits)-1
            return bytes(data)

        if take(2)!=b'\x66\x1b':
            continue
        begin = match.start()
        if match.end()-begin >= 512:
            if chain:
                yield chain[0],begin,None
            chain = None
            head = take(7)
            if not head or head[1] or (sum(head[:6])+6)&255 != head[6]:
                yield begin,pos,None
                continue
            offset = head[5]
            start = (int.from_bytes(head[2:4],'little')+offset)&65535
            length = 256-offset
            total = head[4]*256 + (length % 256)
            part = take(length+1)
            if not part or reduce(xor,part) or total<length or start+total>65536:
                yield begin,pos,None
                continue
            chain = begin,head[0],start,total,bytearray(part[:-1])
        else:
            page = take(259)
            if (not chain or not page or page[0]!=chain[1] or
                    page[1]!=(len(chain[4])+255)//256 or
                    (reduce(xor,page[:-1])+2)&255!=page[-1]):
                chain = None
                yield begin,pos,None
                continue
            chain[4].extend(page[2:-1])
        # The last data pulse and the next pilot may both be short.
        # Match the complete run so the negative lookbehind cannot skip it.
        cursor = pos
        while cursor and symbols[cursor-1]==1:
            cursor -= 1
        begin,number,start,total,data = chain
        if len(data)==total:
            yield begin,pos,program(f'SP {number:02X} {start:04X}'.encode(),start,data)
            chain = None
    if chain:
        yield chain[0],cursor,None


def cyberload(pulses):
    """Common Cyberload F4 pilots. Require a unique fully checked interpretation."""
    # Locate a repeated $0F pilot across several pulse ranges, then derive
    # the actual two pulse bands from that record's final eight pilot bytes.
    signatures = [b'00001111'*8+f'{sync:08b}'.encode() for sync in (170,150,153)]
    examined = set()

    def unpack(start,count,threshold):
        data = pulses[start:start+8*count]
        if len(data)!=8*count or min(data)<10 or max(data)>160:
            return None
        table = bytes(48+int(n*8>=threshold) for n in range(256))
        return int(data.translate(table),2).to_bytes(count,'big')

    for split in (24,32,40,48,56,64,80):
        binary = pulses.translate(bytes(48 if n<split else 49 for n in range(256)))
        for signature in signatures:
            cursor = 0
            while (pos := binary.find(signature,cursor))>=0:
                cursor = pos+72
                if pos in examined:
                    continue
                examined.add(pos)
                leader = pulses[pos:pos+64]
                short = max(leader[j] for j in range(64) if j%8<4)
                long = min(leader[j] for j in range(64) if j%8>=4)
                if short<10 or long-short<6 or long>160:
                    continue
                threshold = 4*(short+long)
                begin = pos
                while begin>=8 and binary[begin-8:begin]==b'00001111':
                    begin -= 8
                matches = []
                for variant,header_length in ((1,21),(2,24),(3,25)):
                    head = unpack(cursor,header_length,threshold)
                    base = int(variant==3)
                    if not head or (variant!=1 and head[-1]!=0):
                        continue
                    if reduce(xor,head[base:21 if variant==1 else -1]):
                        continue
                    addr,size = unpack_from('<HH',head,base+16)
                    if not size or addr+size>65536:
                        continue
                    cutoff = threshold if variant==1 else unpack_from('<H',head,base+20)[0]*3//2
                    if not 80<cutoff<1280:
                        continue
                    end = cursor+8*header_length
                    data = bytearray()
                    while len(data)<size:
                        count = min(256,size-len(data))
                        page = unpack(end,count+1,cutoff)
                        if not page or reduce(xor,page):
                            break
                        data.extend(page[:-1])
                        end += 8*(count+1)
                    if len(data)==size and unpack(end,1,cutoff)==b'\0':
                        matches.append((begin,end+8,program(head[base:base+16],addr,data)))
                yield matches[0] if len(matches)==1 else (begin,cursor,None)


def unaccounted(pulses, spans):
    """Ignore gaps, short edge noise and steady leader/trailer tones."""
    end = 0
    for start,stop in sorted(spans)+[(len(pulses),len(pulses))]:
        if start-end>=32:
            gap = pulses[end:start]
            values = gap.translate(None,b'\x00\xff')
            if len(values)>=32 and max(values)-min(values)>8:
                return True
        end = max(end,stop)
    return False


def analyze_tap(raw):
    pulses = durations(raw)
    spans, files = [], []
    faults = set()
    # Ocean F2/F3 share a pilot, sync and LSB-first $AA marker. Do not
    # manufacture a PRG from pages without a verified address/termination plan.
    ocean = pulses.translate(bytes(1 if 30<=n<=42 else 2 if 78<=n<=94 else 0 for n in range(256)))
    if re.search(rb'(?<!\x01)\x01{3000,}\x02(?:\x01\x02){4}',ocean):
        faults.add('Possible Ocean/Imagine F2 or F3 loader (unsupported)')
    for name,records in (
            ('Turbo Tape 250',turbo250(pulses)),
            ('early Pavloda',pavloda(pulses)),
            ('Cyberload F4',cyberload(pulses)),
            ('Super Pavloda T1',super_pavloda(pulses,(46,69,92))),
            ('Super Pavloda T2',super_pavloda(pulses,(62,93,124)))):
        for begin,end,item in records:
            if item is None:
                faults.add(name+' block incomplete or damaged')
            else:
                files.append((begin,name,item))
                spans.append((begin,end))
    # Do not reinterpret a checked custom record as a KERNAL header.
    standard = pulses.copy()
    for start,end in spans:
        # A short-pulse pilot may include the final short pulse of the
        # preceding KERNAL long/short end marker. Leave that pair readable.
        if start and 74<=pulses[start-1]<=100 and 36<=pulses[start]<=54:
            start += 1
        standard[start:end] = bytes(end-start)
    header = previous = None
    for begin,end,repeat,block in tap_blocks(standard):
        if block is None:
            faults.add('Incomplete or damaged standard block')
            previous = None
            continue
        spans.append((begin,end))
        if repeat and previous is not None:
            if block!=previous:
                raise ValueError('Two readable tape copies disagree. Try another recording.')
            previous = None
            continue
        previous = None if repeat else block
        if header:
            start,stop = unpack_from('<HH',header,1)
            if len(block)==(stop or 65536)-start:
                files.append((begin,'C64 standard',program(header[5:21],start,block)))
                header = None
                continue
            faults.add('Standard data length mismatch')
        header = block if len(block)==192 and block[0] in (1,3) else None
        if not header:
            faults.add('Standard data without a matching header')
    if header:
        faults.add('Missing standard data block')
    if not faults and unaccounted(pulses,spans):
        faults.add('Unrecognized tape data or an unsupported loader')
    if not files:
        raise ValueError('No complete programs passed the tape checks. '+
                         ('. '.join(sorted(faults)) or 'Unknown loader or empty tape')+
                         '. Check the recording or try another copy.')
    files.sort(key=lambda entry:entry[0])
    formats = list(dict.fromkeys(name for _,name,_ in files))
    roles = []
    for index,(_,name,(title,prg)) in enumerate(files):
        # A filename, an apparent KERNAL LOAD instruction or a following
        # stream is evidence, never proof of the program's purpose.
        named = title.strip().upper() in (b'BOOT',b'LOADER',b'BOOTSTRAP',b'TURBO LOADER')
        calls_load = len(prg)<=2048 and any(op in prg[2:] for op in (b'\x20\xd5\xff',b'\x4c\xd5\xff'))
        loader = named or calls_load or (
            name=='C64 standard' and index==0 and (len(formats)>1 or faults))
        roles.append('Possible bootstrap' if loader else 'Checked data')
    if all(role=='Possible bootstrap' for role in roles):
        note = 'Incomplete extraction. Only a possible bootstrap loader was found. It may start a larger program that is missing.'
        if faults:
            note += ' '+'. '.join(sorted(faults))+'.'
        return [item for _,_,item in files],note,roles,True
    note = 'Detected '+', '.join(formats)+'. '
    if faults:
        note += 'Incomplete extraction. '+'. '.join(sorted(faults))+'. '
    if 'Possible bootstrap' in roles and 'Checked data' in roles:
        note += 'A possible bootstrap starts another load. It may still require the tape. '
    note += 'Other loaders may be missing. Running from disk is unverified.'
    return [item for _,_,item in files],note,roles,bool(faults)


def tap(raw):
    return analyze_tap(raw)[:2]


def read(kind,raw):
    if kind not in ('t64','tap'):
        raise ValueError('Choose a T64 or TAP file.')
    files,note = (tap if kind=='tap' else t64)(raw)
    if not files:
        raise ValueError('No intact standard programs found. The loader may be unsupported or the tape incomplete.')
    return files,note


def validate_capture(raw):
    """Validate container and pulse framing independently of loader recognition."""
    if len(raw) > 8*1024*1024:
        raise ValueError('Keep the original TAP. Manager checks recordings up to 8 MiB.')
    pulses = durations(raw)
    if not pulses or not any(pulses):
        raise ValueError('No tape pulses found. Check that the recording contains tape data.')
    if raw[12]==1:
        i = 20
        while (i := raw.find(b'\0',i)) >= 0:
            if not any(raw[i+1:i+4]):
                raise ValueError('The recording contains a zero-length pulse. Keep the original for review.')
            i += 4
    return dict(version=raw[12], pulses=len(pulses), size=len(raw))

# SPDX-License-Identifier: GPL-2.0-or-later
"""In-memory image operations. No filesystem, drive or device access."""
from base64 import b64decode, b64encode
from disk_images import GEOMETRIES, SectorImage, petscii_label, read_directory
import tape_images


def label(text):
    if not isinstance(text, str) or not text.isascii() or not text.isprintable() or not 1 <= len(text.strip()) <= 16:
        raise ValueError('Enter a name of 1 to 16 printable characters.')
    return text.strip().upper().encode()


class Disk:
    def __init__(self, kind, data=None, title=b'MANAGER', code=b'01'):
        if kind not in ('d64','d71','d81'):
            raise ValueError('Choose D64, D71 or D81.')
        self.kind = kind
        tracks = GEOMETRIES[kind][0]
        length = sum(tracks)*256
        if data is not None and len(data) != length:
            raise ValueError('Choose a standard disk image without extra tracks or error tables.')
        self.raw = bytearray(length if data is None else data)
        self.image = SectorImage(self.raw, tracks)
        self.track, self.first, self.name = (40,3,4) if kind=='d81' else (18,1,144)
        self.base = self.image.offset(self.track,0)
        self.reserved = {self.track,53} if kind=='d71' else {self.track}
        self.sectors = [(t,s) for t,n in enumerate(tracks,1) for s in range(n)]
        if data is None:
            self.format(title,code)
        self.verify()

    def pointers(self,t,s):
        if self.kind=='d81':
            n = self.base + (1+(t-1)//40)*256 + 16 + (t-1)%40*6
            return n,n+1+s//8
        if t > 35:
            return self.base+221+t-36,self.image.offset(53,0)+(t-36)*3+s//8
        n = self.base+t*4
        return n,n+1+s//8

    def mark(self,pair,free):
        t,s = pair
        n,i = self.pointers(t,s)
        mask = 1 << (s%8)
        if bool(self.raw[i]&mask)==free:
            raise ValueError('Two files use the same block or the free space map is incorrect.')
        self.raw[i] ^= mask
        self.raw[n] += 1 if free else -1

    def format(self,title,code):
        d,h = self.raw,self.base
        wide = self.kind=='d81'
        d[h:h+4] = bytes((self.track,self.first,68 if wide else 65,128 if self.kind=='d71' else 0))
        i = h+self.name
        d[i:i+25] = title.ljust(18,b'\xa0')+code+b'\xa0'+(b'3D' if wide else b'2A')+b'\xa0\xa0'
        if not wide:
            d[i+25:i+27] = bytes([160,160])
        if wide:
            for sector,link in [(1,b'\x28\x02'),(2,b'\x00\xff')]:
                j=h+sector*256
                d[j:j+8]=link+b'D\xbb'+code+b'\xc0\x00'
        d[h+self.first*256+1] = 255
        for pair in self.sectors:
            if pair[0] not in self.reserved or pair[0]==self.track and pair[1]>self.first:
                self.mark(pair,True)

    def verify(self):
        d = self.raw
        view = read_directory(self.kind,bytes(d),validate_programs=True,include_slots=True)
        if tuple(d[self.base:self.base+2])!=(self.track,self.first):
            raise ValueError('The directory does not start at the standard location.')
        if self.kind=='d81':
            for sector,link in [(1,(40,2)),(2,(0,255))]:
                part = self.image.sector(40,sector)
                if tuple(part[:4])!=(*link,68,187) or part[4:6]!=d[self.base+22:self.base+24]:
                    raise ValueError('The D81 disk ID or free space map header is inconsistent.')
        self.view = view
        self.free = set()
        for t,s in self.sectors:
            _,i = self.pointers(t,s)
            if d[i] & (1<<(s%8)):
                self.free.add((t,s))
        for t in range(1,len(self.image.tracks)+1):
            if d[self.pointers(t,0)[0]] != sum(a==t for a,b in self.free):
                raise ValueError('The disk free block count is incorrect.')
        used = {(self.track,i) for i in range(self.first)}
        if self.kind=='d71':
            used.add((53,0))
            if not d[self.base+3]&128:
                raise ValueError('This D71 is not marked double sided.')
        self.directory = []
        for offset,_ in self.image.directory_sectors((self.track,self.first),self.track):
            pair = self.track,(offset-self.base)//256
            if pair in used:
                raise ValueError('Invalid directory link.')
            used.add(pair)
            self.directory.append(offset)
        self.files = {}
        for e in view['entries']:
            if e['type'] not in ('PRG','SEQ','USR') or 'byteSize' not in e or e.get('programError'):
                raise ValueError('Use a standard disk with intact, closed PRG, SEQ or USR files.')
            slot = e['slot']
            chain,body = [],bytearray()
            pair = tuple(d[slot+3:slot+5])
            while pair[0]:
                if pair in used:
                    raise ValueError('Overlapping file blocks.')
                used.add(pair)
                chain.append(pair)
                block = self.image.sector(*pair)
                body.extend(block[2:256 if block[0] else block[1]+1])
                pair = tuple(block[:2])
            self.files[slot] = (bytes(d[slot+5:slot+21]).rstrip(b'\xa0'),bytes(body),chain)
        if used & self.free:
            raise ValueError('A used sector is marked free.')
        if any(t not in self.reserved for t,s in set(self.sectors)-used-self.free):
            raise ValueError('Unlisted data blocks found. Use an ordinary file disk.')

    def unique(self,name,ignore=None):
        if any(k!=ignore and v[0].upper()==name.upper() for k,v in self.files.items()):
            raise ValueError('Duplicate filename. Choose another name or disk.')

    def add(self,name,body,flags=130):
        self.unique(name)
        d = self.raw
        chain = [p for p in self.sectors if p in self.free and p[0] not in self.reserved][:(len(body)+253)//254 or 1]
        if len(chain)*254 < len(body) or not chain:
            raise ValueError('There is not enough space on the destination image.')
        slot = next((i for h in self.directory for i in range(h,h+256,32) if not d[i+2]),None)
        if slot is None:
            pair = next((p for p in self.sectors if p[0]==self.track and p in self.free),None)
            if not pair:
                raise ValueError('The disk directory is full.')
            self.mark(pair,False)
            self.free.remove(pair)
            last = self.directory[-1]
            d[last:last+2] = bytes(pair)
            slot = self.image.offset(*pair)
            self.directory.append(slot)
            d[slot:slot+256] = b'\0\xff'+bytes(254)
        for j,pair in enumerate(chain):
            self.mark(pair,False)
            self.free.remove(pair)
            i = self.image.offset(*pair)
            part = body[j*254:j*254+254]
            link = chain[j+1] if j+1<len(chain) else (0,len(part)+1)
            d[i:i+256] = bytes(link)+part.ljust(254,b'\0')
        d[slot+2:slot+32] = bytes((flags,*chain[0]))+name.ljust(16,b'\xa0')+bytes(9)+len(chain).to_bytes(2,'little')
        self.files[slot] = name,body,chain

    def checked(self):
        expected = {k:v[:2] for k,v in self.files.items()}
        self.verify()
        if expected != {k:v[:2] for k,v in self.files.items()}:
            raise ValueError('Image readback did not match. Nothing saved.')
        return self.raw


def tape_capacity(disk):
    """Use the same reserved tracks and directory allocation rules as Disk.add."""
    return dict(blocks=sum(t not in disk.reserved for t, _ in disk.free),
                slots=8*(len(disk.directory)+sum(t == disk.track for t, _ in disk.free))-len(disk.files))


def tape_formats():
    return {kind: tape_capacity(Disk(kind)) for kind in ('d64', 'd71', 'd81')}


def tape_programs(programs, archive):
    import re
    from io import BytesIO
    from zipfile import ZipFile

    files = {}
    for index, (name, body) in enumerate(programs, 1):
        if len(body) <= 2 or int.from_bytes(body[:2], 'little') + len(body)-2 > 65536:
            raise ValueError(f'Program {index} has an invalid load address or length.')
        # Keep tape order and avoid collisions even for identical tape names.
        stem = re.sub(r'[^a-zA-Z0-9 _-]', '_', petscii_label(name)).strip() or 'PROGRAM'
        files[f'{index:03d}-{stem}.prg'] = body
    note = f'{len(files)} PRG file(s) checked. Running without the tape is unverified.'
    if archive:
        buffer = BytesIO()
        with ZipFile(buffer, 'w') as bundle:
            for filename, body in files.items():
                bundle.writestr(filename, body)
        with ZipFile(buffer) as bundle:
            if bundle.namelist() != list(files) or any(bundle.read(k) != v for k,v in files.items()):
                raise ValueError('The PRG archive could not be verified.')
        return output(buffer.getvalue(), note)
    return dict(note=note, programs=[dict(name=k, data=b64encode(v).decode()) for k,v in files.items()])


def process(args):
    def decode(key):
        return b64decode(args.get(key,''),validate=True)

    action = args.get('action')
    source = decode('file')
    kind = args.get('kind')
    if action=='inspect-tape':
        import tape_audio
        return tape_audio.inspect(source,kind,args.get('mode','auto'))
    if action=='validate-tap':
        return tape_images.validate_capture(source)
    if action in ('profiles','wrap'):
        from cartridge import CARTRIDGES,build_crt,extract_rom
        if action=='profiles':
            profiles = {}
            for key,profile in CARTRIDGES.items():
                if len(source) not in profile.sizes:
                    continue
                crt = build_crt(source,key)
                addresses = dict.fromkeys(f'${int.from_bytes(crt[i+12:i+14],"big"):04X}'
                                          for i in range(64,len(crt),16+profile.bank_size))
                profiles[key] = profile.label+' · '+ ' / '.join(addresses)
            if not profiles:
                raise ValueError('No supported cartridge mapping matches this ROM size.')
            return dict(size=len(source),profiles=profiles)
        crt = build_crt(source,kind)
        if extract_rom(bytes(crt))!=source:
            raise ValueError('Cartridge verification failed.')
        return output(crt,'CRT header, memory mapping and ROM bytes checked.')
    if action in ('scan','transfer'):
        if len(source) > (8 if kind=='tap' else 1)*1024*1024:
            raise ValueError('Choose a TAP up to 8 MB or a T64 up to 1 MB.')
        if kind=='tap':
            files,note,roles,incomplete = tape_images.analyze_tap(source)
        else:
            files,note = tape_images.read(kind,source)
            roles,incomplete = ['']*len(files),False
        if action=='scan':
            return dict(note=note, incomplete=incomplete, capacities=tape_formats(), entries=[
                dict(name=petscii_label(n),size=len(b)-2, blocks=(len(b)+253)//254,
                     role=role,address=f'${int.from_bytes(b[:2],"little"):04X}')
                for (n,b),role in zip(files,roles)])
        selection = args.get('selection')
        if (not isinstance(selection,list) or not selection or
                any(type(i)!=int or not 0<=i<len(files) for i in selection) or len(set(selection))!=len(selection)):
            raise ValueError('Select at least one program.')
        if all(roles[i]=='Possible bootstrap' for i in selection):
            raise ValueError('Only a possible bootstrap loader is selected. No main program can be confirmed. '
                             'Choose a data program or check another recording. '+note)
        warning = note if incomplete else ''
        programs = [files[i] for i in selection]
        target = args.get('format', 'd64' if 'disk' in args else 'auto')
        if 'disk' in args and target != 'd64':
            raise ValueError('Choose Existing D64 to add files to a disk.')
        if target == 'prg':
            result = tape_programs(programs, args.get('archive') is True)
            if kind=='tap':
                result.update(note=warning+'PRG bytes checked. A complete application is unverified.', incomplete=incomplete)
            return result
        blocks = sum((len(body)+253)//254 for _,body in programs)
        if target == 'auto':
            target = next((fmt for fmt, cap in tape_formats().items()
                           if blocks <= cap['blocks'] and len(programs) <= cap['slots']), None)
            if not target:
                raise ValueError('No disk fits all selected files. Select fewer programs or export PRGs.')
        disk = (Disk(target,decode('disk')) if 'disk' in args else
                Disk(target,title=label(args.get('name','MANAGER'))))
        cap = tape_capacity(disk)
        if blocks > cap['blocks'] or len(programs) > cap['slots']:
            raise ValueError(f"Need {blocks} blocks and {len(programs)} entries. "
                             f"Available space is {cap['blocks']} blocks and {cap['slots']} entries.")
        for filename, body in programs:
            disk.add(filename,body)
        verified = disk.checked()
        note = f'{len(programs)} program(s) verified in {target.upper()}. Running from disk has not been tested.'
        if kind=='tap':
            note = warning+f'{target.upper()} structure and selected bytes checked. A complete application is unverified.'
        return dict(output(verified,note),format=target,incomplete=incomplete)
    elif action in ('blank','verify','import','extract','rename','delete','convert'):
        if action=='blank':
            disk = Disk(kind,title=label(args.get('name')))
        else:
            disk = Disk(kind,source)
        if action=='verify':
            return disk.view
        if action=='convert':
            h = disk.base+disk.name
            target = Disk(args.get('format'),title=bytes(disk.raw[h:h+16]),code=bytes(disk.raw[h+18:h+20]))
            for slot,(name,body,_) in disk.files.items():
                target.add(name,body,disk.raw[slot+2])
            disk = target
        if action=='import':
            body = decode('program')
            if len(body)<=2 or int.from_bytes(body[:2],'little')+len(body)-2>65536:
                raise ValueError('Choose a PRG with a valid load address and program length.')
            disk.add(label(args.get('name')),body)
        if action in ('extract','rename','delete'):
            slot = args.get('slot')
            if type(slot)!=int or slot not in disk.files:
                raise ValueError('Choose a directory entry.')
            name,body,chain = disk.files[slot]
            if action=='extract':
                if disk.raw[slot+2]&15 != 2:
                    raise ValueError('Select a PRG file.')
                return output(body,'PRG extracted from a checked file chain.')
            if disk.raw[slot+2]&64:
                raise ValueError('This entry is locked.')
            if action=='rename':
                name = label(args.get('name'))
                disk.unique(name,slot)
                disk.raw[slot+5:slot+21] = name.ljust(16,b'\xa0')
                disk.files[slot] = name,body,chain
            else:
                del disk.files[slot]
                disk.raw[slot+2] = 0
                for pair in chain:
                    disk.mark(pair,True)
        note = 'Directory, block allocation and file contents checked.'
    else:
        raise ValueError('Unknown image operation.')
    return output(disk.checked(),note)


def output(raw,note):
    return dict(data=b64encode(raw).decode(),note=note)

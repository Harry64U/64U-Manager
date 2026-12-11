/* The linker keeps the C64 program and software stack below the DMA mailbox. */
#include <c64.h>
#include <conio.h>
#include <string.h>
#include "uci.h"

#if SLOT_SIZE < 16384u || SLOT_SIZE > 32768u || MAIL_BASE < 16384u || MAIL_BASE + SLOT_SIZE != 49152u
#error Invalid mailbox memory layout
#endif
#if REU_WINDOW < 32768UL || REU_WINDOW > 262144UL
#error Invalid REU scratch window
#endif
#define MAILBOX ((volatile unsigned char *)MAIL_BASE)
#define REU ((volatile unsigned char *)0xdf00)
#define REU_BASE 0x100000UL
#define DATA 16
#define CAPACITY (SLOT_SIZE - DATA)
#define STATE 4
#define OPCODE 5
#define SEQUENCE 6
#define LENGTH 8
#define RESULT 10
#define READY 1
#define REQUEST 2
#define REPLY 3
#define STOPPED 4
#define BUSY 5

enum { HELLO = 1, LIST, OPEN_READ, READ, OPEN_WRITE, WRITE, VERIFY, PUBLISH,
       CLOSE, STOP, CHDIR, STAT, MKDIR, DELETE, RENAME, COPY };
enum { OK, BAD_REQUEST, STORAGE_ERROR, CONFLICT, WRONG_MODE };
enum { NONE, READING, WRITING, VERIFYING };

#define DOS_WRITE 0x05
#define CONTROL_LOAD_CONFIG 0x50
#define DOS_LOAD_REU 0x21
#define DOS_SAVE_REU 0x22
#define MAX_NAME 63

#define DIRECTORY_STREAM_PAGE 256
#define UCI_CONTROL (*(volatile unsigned char *)0xdf1c)
static unsigned char listing_open;

static UciReply reply;
static unsigned char buffer[340];
static unsigned char reu_registers[9];
static unsigned long from_reu, to_reu;
static unsigned char reu_saved, settings_saved;
static unsigned char mode, staged, eof, writable, install_level = 3;
static unsigned output;
static unsigned long bytes_written, bytes_read;
static char filename[MAX_NAME + 1];
static char path[256];
static char typed_stage[25];
static unsigned char in_dnp;
static unsigned dnp_owner, dnp_owner_high;
/* cc65 encodes lowercase source letters as ASCII uppercase on this target. */
static const char scope[] = "/sd/c64ue/graphical";
static const char stage[] = "c64ue-part.tmp";
static const char backup[] = "reu-back.tmp";
static const char restore_file[] = "restore.cfg";
static const char restore_path[] = "/sd/c64ue/graphical/restore.cfg";
static const char *const turbo_modes[] = {"Off", "Manual", "C64U Turbo Registers", "TurboEnable Bit"};
static const char *const speeds[] = {" 1", " 2", " 3", " 4", " 6", " 8", "10", "12",
                                    "14", "16", "20", "24", "32", "40", "48", "64"};

static unsigned read16(unsigned offset)
{
    return MAILBOX[offset] | ((unsigned)MAILBOX[offset + 1] << 8);
}

static void put16(unsigned offset, unsigned value)
{
    MAILBOX[offset] = value & 255;
    MAILBOX[offset + 1] = value >> 8;
}

static void publish_profile(void)
{
    put16(12, SLOT_SIZE);
    MAILBOX[14] = 1;
    MAILBOX[15] = 4;
}

static unsigned char call(unsigned char command, const void *arg, unsigned length)
{
    return uci_call(DOS_MAIN, command, arg, length, &reply);
}

static unsigned char named(unsigned char command, const char *name)
{
    return call(command, name, strlen(name) + 1);
}

static unsigned char file_absent(const char *name)
{
    return !named(DOS_STAT, name) && !strcmp(reply.status, "82,file not found");
}

static unsigned char open_file(const char *name, unsigned char flags)
{
    buffer[0] = flags;
    strcpy((char *)buffer + 1, name);
    return call(DOS_OPEN_FILE, buffer, strlen(name) + 2);
}

static unsigned char dma(unsigned char command, unsigned ram, unsigned long address, unsigned n)
{
    unsigned spin;
    (void)REU[0];
    REU[2] = ram;
    REU[3] = ram >> 8;
    REU[4] = address;
    REU[5] = address >> 8;
    REU[6] = address >> 16;
    REU[7] = n;
    REU[8] = n >> 8;
    REU[9] = 0;
    REU[10] = 0;
    REU[1] = command;
    /* Some implementations let the CPU run briefly before DMA is granted. */
    for (spin = 0; spin < 4096u; ++spin)
        if (REU[0] & 0x40)
            return 1;
    return 0;
}

static unsigned char reu_file(unsigned char op, unsigned long length, unsigned long *done)
{
    unsigned char i, ch;
    buffer[0] = buffer[1] = buffer[3] = 0;
    buffer[2] = REU_BASE >> 16;
    for (i = 4; i < 8; ++i) {
        buffer[i] = length;
        length >>= 8;
    }
    if (!call(op, buffer, 8) || reply.length < 8 || reply.data[0] != '$')
        return 0;
    *done = 0;
    for (i = 1; i <= 6; ++i) {
        ch = reply.data[i];
        if (ch == ' ')
            continue;
        if (ch >= '0' && ch <= '9')
            ch -= '0';
        else if ((ch & 0xdf) >= 0x41 && (ch & 0xdf) <= 0x46)
            ch = (ch & 0xdf) - 0x41 + 10;
        else
            return 0;
        *done = (*done << 4) | ch;
    }
    return 1;
}

static unsigned char preserve_reu(void)
{
    unsigned char i;
    unsigned long size;
    for (i = 0; i < sizeof(reu_registers); ++i)
        reu_registers[i] = REU[2 + i];
    REU[2] = reu_registers[0] ^ 255;
    i = REU[2];
    REU[2] = reu_registers[0];
    if (i == reu_registers[0] || !file_absent(backup) || !open_file(backup, 6))
        return 0;
    i = reu_file(DOS_SAVE_REU, REU_WINDOW, &size) && size == REU_WINDOW;
    if (!call(DOS_CLOSE_FILE, 0, 0))
        return 0;
    if (!i) {
        named(DOS_DELETE, backup);
        return 0;
    }
    reu_saved = 1;
    return 1;
}

static unsigned char restore_reu(void)
{
    unsigned char i, restored;
    unsigned long size;
    if (!reu_saved)
        return 1;
    if (!open_file(backup, 1))
        return 0;
    restored = reu_file(DOS_LOAD_REU, REU_WINDOW, &size) && size == REU_WINDOW;
    if (!call(DOS_CLOSE_FILE, 0, 0) || !restored)
        return 0;
    for (i = 0; i < sizeof(reu_registers); ++i)
        REU[2 + i] = reu_registers[i];
    if (!named(DOS_DELETE, backup))
        return 0;
    reu_saved = 0;
    return 1;
}

static const char *staging_name(void)
{
    if (typed_stage[0])
        return typed_stage;
    return stage;
}

static unsigned char clean(void)
{
    if (mode != NONE && !call(DOS_CLOSE_FILE, 0, 0))
        return 0;
    mode = NONE;
    if (staged && !named(DOS_DELETE, staging_name()) &&
        (!typed_stage[0] || !file_absent(typed_stage)))
        return 0;
    typed_stage[0] = 0;
    staged = eof = 0;
    from_reu = to_reu = 0;
    return 1;
}

/* Convert source strings from cc65's PETSCII mapping to stock config text. */
static unsigned char *append_text(unsigned char *out, const char *text)
{
    unsigned char value;
    while ((value = *text++)) {
        if (value >= 0xc1 && value <= 0xda)
            value -= 0x80;
        else if (value >= 0x41 && value <= 0x5a)
            value += 0x20;
        *out++ = value;
    }
    return out;
}

static unsigned char prepare_restore(unsigned size)
{
    unsigned char reu, turbo, speed, written;
    unsigned char *out = buffer + 2;
    if (read16(SEQUENCE) != 1)
        return WRONG_MODE;
    if (!size)
        return OK;
    if (size != 3)
        return BAD_REQUEST;
    reu = MAILBOX[DATA];
    turbo = MAILBOX[DATA+1];
    speed = MAILBOX[DATA+2];
    if (reu > 1 || (turbo != 255 && (turbo > 3 || speed > 15)) ||
        (turbo == 255 && speed != 255) || (!reu && turbo == 255))
        return BAD_REQUEST;
    if (!file_absent(restore_file) || !open_file(restore_file, 6))
        return STORAGE_ERROR;
    buffer[0] = buffer[1] = 0;
    if (reu) {
        out = append_text(out, "[C64 and Cartridge Settings]");
        *out++ = 10;
        out = append_text(out, "RAM Expansion Unit=Disabled");
        *out++ = 10;
    }
    if (turbo != 255) {
        out = append_text(out, "[U64 Specific Settings]");
        *out++ = 10;
        out = append_text(out, "Turbo Control=");
        out = append_text(out, turbo_modes[turbo]);
        *out++ = 10;
        out = append_text(out, "CPU Speed=");
        out = append_text(out, speeds[speed]);
        *out++ = 10;
    }
    written = call(DOS_WRITE, buffer, out - buffer);
    if (!call(DOS_CLOSE_FILE, 0, 0))
        return STORAGE_ERROR;
    if (!written) {
        named(DOS_DELETE, restore_file);
        return STORAGE_ERROR;
    }
    settings_saved = 1;
    return OK;
}

static void close_listing(void)
{
    if (listing_open) {
        UCI_CONTROL = 0x04;
        listing_open = 0;
    }
}

static unsigned char shutdown(void)
{
    close_listing();
    if (!clean() || !named(DOS_CD, scope) || !restore_reu())
        return 0;
    if (settings_saved) {
        if (!uci_call(4, CONTROL_LOAD_CONFIG, restore_path, sizeof(restore_path), &reply))
            return 0;
        if (!named(DOS_DELETE, restore_file))
            return 0;
        settings_saved = 0;
    }
    return 1;
}

static unsigned char segment(const unsigned char *value, unsigned n)
{
    unsigned i;
    unsigned char ch;
    if (!n || n > MAX_NAME || value[n - 1] == '.' || value[n - 1] == ' ')
        return 0;
    for (i = 0; i < n; ++i) {
        ch = value[i];
        if (ch < 32 || ch == 127 || ch == '/' || ch == 92 || ch == ':' ||
            ch == '*' || ch == '?' || ch == '"' || ch == '<' || ch == '>' || ch == '|')
            return 0;
    }
    return 1;
}

static unsigned char fold_ascii(unsigned char ch)
{
    return ch >= 0x61 && ch <= 0x7a ? ch - 0x20 : ch;
}

static unsigned char equal_prefix(const char *a, const char *b, unsigned n)
{
    while (n--)
        if (fold_ascii(*a++) != fold_ascii(*b++))
            return 0;
    return 1;
}

static unsigned char equal_name(const char *a, const char *b)
{
    unsigned n = strlen(a);
    return n == strlen(b) && equal_prefix(a, b, n);
}

static unsigned char reserved(const char *name)
{
    return equal_name(name, stage) || (install_level == 3 &&
        (equal_name(name, backup) || equal_name(name, restore_file)));
}

static unsigned char read_name(unsigned offset, unsigned n, char *out)
{
    if (!segment((const unsigned char *)MAILBOX + DATA + offset, n))
        return 0;
    memcpy(out, (const void *)(MAILBOX + DATA + offset), n);
    out[n] = 0;
    return !reserved(out);
}

/* Every directory command starts at the native root and rejects traversal. */
static unsigned char read_path(unsigned offset, unsigned n, unsigned char *write)
{
    unsigned i, start, root = 0;
    if (!n || n >= sizeof(path) || MAILBOX[DATA + offset] != '/')
        return 0;
    memcpy(path, (const void *)(MAILBOX + DATA + offset), n);
    path[n] = 0;
    *write = 0;
    if (n == 1)
        return 1;
    for (i = start = 1; i <= n; ++i) {
        if (path[i] == '/' || i == n) {
            if (!segment((const unsigned char *)path + start, i - start))
                return 0;
            if (!root)
                root = i;
            start = i + 1;
        }
    }
    if (root == 6 && equal_prefix(path + 1, "flash", 5))
        return 1;
    *write = (root == 3 && equal_prefix(path + 1, "sd", 2)) ||
             (root == 5 && (equal_prefix(path + 1, "temp", 4) ||
              equal_prefix(path + 1, "usb0", 4) || equal_prefix(path + 1, "usb1", 4) ||
              equal_prefix(path + 1, "usb2", 4)));
    return *write;
}

static unsigned char enter_directory(unsigned char permitted)
{
    const char *next;
    if (!named(DOS_CD, path))
        return STORAGE_ERROR;
    writable = permitted;
    typed_stage[0] = in_dnp = 0;
    for (next = path; *next; ++next) {
        if (*next == '.' && strlen(next) >= 4 && equal_prefix(next, ".dnp", 4) &&
            (!next[4] || next[4] == '/')) {
            in_dnp = 1;
            break;
        }
    }
    install_level = equal_name(path, "/sd") ? 1 : equal_name(path, "/sd/c64ue") ? 2 :
                    equal_name(path, scope) ? 3 : 0;
    return OK;
}

static unsigned char change_directory(unsigned size)
{
    unsigned char permitted;
    if (!read_path(0, size, &permitted))
        return BAD_REQUEST;
    return enter_directory(permitted);
}

static unsigned char protects_install(const char *name)
{
    return (install_level == 1 && equal_name(name, "c64ue")) ||
           (install_level == 2 && equal_name(name, "graphical")) ||
           (install_level == 3 && (equal_name(name, "app.pak") ||
            equal_name(name, "c64ue-graph.prg")));
}

static unsigned char mutation(unsigned char op, unsigned size)
{
    unsigned first;
    unsigned char permitted;
    if (!size || mode != NONE || staged)
        return WRONG_MODE;
    if (op == STAT) {
        if (!read_name(0, size, filename))
            return BAD_REQUEST;
        if (!named(DOS_STAT, filename) || reply.length < 12)
            return STORAGE_ERROR;
        output = 12;
        memcpy((void *)(MAILBOX + DATA), reply.data, output);
        return OK;
    }
    if (op == MKDIR || op == DELETE) {
        if (in_dnp && !dnp_owner)
            return CONFLICT;
        if (!writable || !read_name(0, size, filename) || protects_install(filename))
            return BAD_REQUEST;
        if (op == MKDIR && !file_absent(filename))
            return CONFLICT;
        return named(op == MKDIR ? DOS_MKDIR : DOS_DELETE, filename) ? OK : STORAGE_ERROR;
    }
    first = MAILBOX[DATA];
    if (first + 1 >= size || !read_name(1, first, filename))
        return BAD_REQUEST;
    if (op == COPY) {
        if (!read_path(first + 1, size - first - 1, &permitted) || !permitted)
            return BAD_REQUEST;
        if (!uci_call(DOS_SECONDARY, DOS_CD, path, strlen(path)+1, &reply))
            return STORAGE_ERROR;
        if (uci_call(DOS_SECONDARY, DOS_STAT, filename, first+1, &reply) ||
            strcmp(reply.status, "82,file not found"))
            return CONFLICT;
        strcpy((char *)buffer, filename);
        strcpy((char *)buffer + first + 1, path);
        return call(DOS_COPY, buffer, first + strlen(path) + 2) ? OK : STORAGE_ERROR;
    }
    if ((in_dnp && !dnp_owner) || !writable || protects_install(filename) || !read_name(first + 1, size - first - 1, path))
        return BAD_REQUEST;
    if (!file_absent(path))
        return CONFLICT;
    strcpy((char *)buffer, filename);
    strcpy((char *)buffer + first + 1, path);
    return call(DOS_RENAME, buffer, first + strlen(path) + 2) ? OK : STORAGE_ERROR;
}

static unsigned char read_blocks(unsigned requested)
{
    unsigned n;
    unsigned long available;
    while (output < requested) {
        if (from_reu == to_reu) {
            if (eof)
                break;
            if (!reu_file(DOS_LOAD_REU, REU_WINDOW, &to_reu) || to_reu > REU_WINDOW)
                return STORAGE_ERROR;
            from_reu = 0;
            eof = to_reu < REU_WINDOW;
            if (!to_reu)
                break;
        }
        available = to_reu - from_reu;
        n = requested - output;
        if (available < n)
            n = (unsigned)available;
        if (!dma(0x91, MAIL_BASE + DATA + output, REU_BASE + from_reu, n))
            return STORAGE_ERROR;
        from_reu += n;
        output += n;
    }
    bytes_read += output;
    return OK;
}

static unsigned char flush(void)
{
    unsigned long written;
    if (!to_reu)
        return 1;
    if (!reu_file(DOS_SAVE_REU, to_reu, &written) || written != to_reu)
        return 0;
    bytes_written += written;
    to_reu = 0;
    return 1;
}

static unsigned char write_blocks(unsigned size)
{
    unsigned at = 0, n;
    while (at < size) {
        n = size - at;
        if (REU_WINDOW - to_reu < n)
            n = (unsigned)(REU_WINDOW - to_reu);
        if (!dma(0x90, MAIL_BASE + DATA + at, REU_BASE + to_reu, n))
            return STORAGE_ERROR;
        at += n;
        to_reu += n;
        if (to_reu == REU_WINDOW && !flush())
            return STORAGE_ERROR;
    }
    return OK;
}

static unsigned char publish(void)
{
    unsigned n;
    if (mode != VERIFYING || !eof || from_reu != to_reu || bytes_read != bytes_written)
        return WRONG_MODE;
    if (!call(DOS_CLOSE_FILE, 0, 0))
        return STORAGE_ERROR;
    mode = NONE;
    if (!file_absent(filename))
        return CONFLICT;
    n = strlen(staging_name()) + 1;
    memcpy(buffer, staging_name(), n);
    strcpy((char *)buffer + n, filename);
    if (!call(DOS_RENAME, buffer, n + strlen(filename) + 1))
        return STORAGE_ERROR;
    staged = 0;
    return OK;
}

/* The old launcher can send filesystem commands and return raw payload bytes.
 * A reserved, non-path CHDIR payload selects a directory stream or size batch. */
static unsigned char stream_directory(unsigned char first)
{
    unsigned name_len, count = 0;
    if (first) {
        close_listing();
        if (!call(DOS_OPEN_DIR, 0, 0)) {
            if (strcmp(reply.status, "01,directory empty"))
                return STORAGE_ERROR;
            MAILBOX[DATA + output++] = 0;
            return OK;
        }
        if (!uci_start(DOS_MAIN, DOS_READ_DIR, 0, 0))
            return STORAGE_ERROR;
        listing_open = 1;
    }
    if (!listing_open)
        return WRONG_MODE;
    output = 1;
    while (listing_open && count < DIRECTORY_STREAM_PAGE && output + 257 <= CAPACITY) {
        if (!uci_next(&reply) || !uci_ok(&reply)) {
            close_listing();
            return STORAGE_ERROR;
        }
        listing_open = reply.more;
        if (reply.length < 2)
            continue;
        name_len = reply.length - 1;
        if ((name_len == sizeof(stage) - 1 && equal_prefix((const char *)reply.data + 1, stage, name_len)) ||
            (install_level == 3 && name_len == sizeof(backup) - 1 && equal_prefix((const char *)reply.data + 1, backup, name_len)) ||
            (install_level == 3 && name_len == sizeof(restore_file) - 1 && equal_prefix((const char *)reply.data + 1, restore_file, name_len)))
            continue;
        if (name_len > 255) {
            close_listing();
            return STORAGE_ERROR;
        }
        MAILBOX[DATA + output++] = reply.data[0];
        MAILBOX[DATA + output++] = name_len;
        memcpy((void *)(MAILBOX + DATA + output), reply.data + 1, name_len);
        output += name_len;
        ++count;
    }
    MAILBOX[DATA] = listing_open;
    return OK;
}

static unsigned char sizes_for_names(unsigned size)
{
    unsigned at = 1, n, i;
    unsigned char data[4];
    while (at < size) {
        n = MAILBOX[DATA + at++];
        if (at + (n < 4 ? 4 : n) > size || !read_name(at, n, filename))
            return BAD_REQUEST;
        at += n < 4 ? 4 : n;
        memset(data, 0xff, sizeof(data));
        if (named(DOS_STAT, filename) && reply.length >= 12)
            memcpy(data, reply.data, sizeof(data));
        for (i = 0; i < sizeof(data); ++i)
            MAILBOX[DATA + output++] = data[i];
    }
    return OK;
}

/* DOS omits the CBM type from listings. A set length high bit marks a stem
 * seen only once, so a wildcard STAT can resolve it without collapsing duplicates. */
static unsigned char dnp_types(unsigned size)
{
    static const char extensions[] = ".prg.seq.usr.rel";
    unsigned at = 1, n, type;
    unsigned char found, unique;
    while (at < size) {
        n = MAILBOX[DATA + at++];
        unique = n & 128;
        n &= 127;
        if (!n || n + 4 > MAX_NAME || at + (n < 4 ? 4 : n) > size ||
            !read_name(at, n, filename))
            return BAD_REQUEST;
        at += n < 4 ? 4 : n;
        found = 0;
        if (unique) {
            strcpy(filename + n, ".*");
            unique = named(DOS_STAT, filename);
        }
        for (type = 0; type < 4; ++type) {
            if (!unique) {
                memcpy(filename + n, extensions + 4 * type, 4);
                filename[n + 4] = 0;
                if (!named(DOS_STAT, filename))
                    continue;
            }
            if (reply.length >= 12 &&
                !(reply.data[11] & 16) && equal_prefix((const char *)reply.data + 8,
                                                       extensions + 4 * type + 1, 3))
                found |= 1 << type;
        }
        MAILBOX[DATA + output++] = found;
    }
    return OK;
}

static unsigned char dispatch(unsigned char op, unsigned size)
{
    unsigned char part, permitted;
    if (size > CAPACITY)
        return BAD_REQUEST;
    if (op == CHDIR && size == 1 && mode == NONE && !staged &&
        (MAILBOX[DATA] == 1 || MAILBOX[DATA] == 2))
        return stream_directory(MAILBOX[DATA] == 1);
    close_listing();
    if (op == CHDIR && size > 1 && mode == NONE && !staged && MAILBOX[DATA] == 3)
        return sizes_for_names(size);
    if (op == CHDIR && size >= 2 && mode == NONE && !staged) {
        part = MAILBOX[DATA + 1];
        if (MAILBOX[DATA] == 4) {
            if (dnp_owner)
                return CONFLICT;
            if (!part || size < 5 || !read_path(2, size - 2, &permitted) || !permitted)
                return BAD_REQUEST;
            if (enter_directory(permitted) != OK)
                return STORAGE_ERROR;
            buffer[0] = part;
            memcpy(buffer + 1, "c64ue:", 6);
            memcpy(buffer + 7, path, size - 2);
            return uci_call(5, 0x20, buffer, size + 5, &reply) ? OK : STORAGE_ERROR;
        }
        if (MAILBOX[DATA] == 5)
            return !dnp_owner && part && size == 2 && uci_call(5, 0x21, &part, 1, &reply) ? OK : STORAGE_ERROR;
        if (in_dnp && MAILBOX[DATA] == 6)
            return dnp_types(size);
        if (size == 5 && MAILBOX[DATA] == 8 && !dnp_owner && read16(DATA + 1)) {
            dnp_owner = read16(DATA + 1);
            dnp_owner_high = read16(DATA + 3);
            return OK;
        }
        if (size == 5 && MAILBOX[DATA] == 9 && dnp_owner == read16(DATA + 1) &&
            dnp_owner_high == read16(DATA + 3)) {
            dnp_owner = 0;
            return OK;
        }
        if (dnp_owner && writable && in_dnp && MAILBOX[DATA] == 7 && size == 21) {
            if (!read_name(1, size - 1, typed_stage) || !equal_prefix(typed_stage, "cue-", 4)) {
                typed_stage[0] = 0;
                return BAD_REQUEST;
            }
            return OK;
        }
    }
    switch (op) {
        case HELLO: return prepare_restore(size);
        case CHDIR:
            return mode == NONE && !staged ? change_directory(size) : WRONG_MODE;
        case STAT: case MKDIR: case DELETE: case RENAME: case COPY:
            return mutation(op, size);
        case OPEN_READ:
        case OPEN_WRITE:
            if (mode != NONE || staged)
                return WRONG_MODE;
            if (!read_name(0, size, filename))
                return BAD_REQUEST;
            bytes_read = bytes_written = eof = 0;
            from_reu = to_reu = 0;
            if (op == OPEN_READ) {
                if (!open_file(filename, 1))
                    return STORAGE_ERROR;
                mode = READING;
                return OK;
            }
            if (!writable || (in_dnp && (!dnp_owner || !typed_stage[0] || size < 5 ||
                !equal_prefix(filename + size - 4, typed_stage + 16, 4))))
                return BAD_REQUEST;
            if (!file_absent(filename) || !file_absent(staging_name()))
                return CONFLICT;
            if (!open_file(staging_name(), 2 | 4))
                return STORAGE_ERROR;
            mode = WRITING;
            staged = 1;
            return OK;
        case READ:
            if (size != 2 || (mode != READING && mode != VERIFYING))
                return WRONG_MODE;
            size = read16(DATA);
            return size && size <= CAPACITY ? read_blocks(size) : BAD_REQUEST;
        case WRITE:
            if (!size || mode != WRITING)
                return WRONG_MODE;
            return write_blocks(size);
        case VERIFY:
            if (size || mode != WRITING)
                return WRONG_MODE;
            if (!flush() || !call(DOS_CLOSE_FILE, 0, 0))
                return STORAGE_ERROR;
            mode = NONE;
            if (!open_file(staging_name(), 1))
                return STORAGE_ERROR;
            mode = VERIFYING;
            return OK;
        case PUBLISH: return size ? BAD_REQUEST : publish();
        case CLOSE:
            return size ? BAD_REQUEST : (clean() ? OK : STORAGE_ERROR);
        case STOP:
            return size ? BAD_REQUEST : (shutdown() ? OK : STORAGE_ERROR);
    }
    return BAD_REQUEST;
}

int main(void)
{
    unsigned expected = 1;
    unsigned char op, result;
    unsigned char old_background = bgcolor(COLOR_BLACK);
    unsigned char old_border = bordercolor(COLOR_BLACK);
    unsigned char old_text = textcolor(COLOR_WHITE);
    memset((void *)MAILBOX, 0, DATA);
    clrscr();
    if (!uci_present() || !named(DOS_CD, scope) || !file_absent(restore_file) || !preserve_reu()) {
        bgcolor(old_background);
        bordercolor(old_border);
        textcolor(old_text);
        cputs("C64UE SERVICE: UCI, REU OR SD DIRECTORY UNAVAILABLE.\r\n");
        return 1;
    }
    memcpy((void *)MAILBOX, "cue4", 4);
    cputs("C64UE REU MAILBOX SERVICE\r\nQ: CLOSE FILES AND RETURN TO BASIC\r\n");
    publish_profile();
    MAILBOX[STATE] = READY;
    for (;;) {
        if (kbhit() && ((cgetc() & 0x7f) == 0x51) && shutdown())
            break;
        if (MAILBOX[STATE] != REQUEST)
            continue;
        MAILBOX[STATE] = BUSY;
        op = MAILBOX[OPCODE];
        output = 0;
        MAILBOX[11] = 0;
        if (read16(SEQUENCE) != expected)
            result = BAD_REQUEST;
        else {
            ++expected;
            result = dispatch(op, read16(LENGTH));
        }
        put16(LENGTH, output);
        MAILBOX[RESULT] = result;
        publish_profile();
        if (op == STOP && result == OK)
            break;
        MAILBOX[STATE] = REPLY;
    }
    clrscr();
    bgcolor(old_background);
    bordercolor(old_border);
    textcolor(old_text);
    cputs("C64UE SERVICE STOPPED\r\n");
    /* The stock launcher accepts an empty BASIC prompt after returning control. */
    *(volatile unsigned *)0x0801 = 0;
    *(volatile unsigned *)0x002d = 0x0803;
    *(volatile unsigned *)0x002f = 0x0803;
    *(volatile unsigned *)0x0031 = 0x0803;
    MAILBOX[STATE] = STOPPED;
    return 0;
}

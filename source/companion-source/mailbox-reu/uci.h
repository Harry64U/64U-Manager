#ifndef C64UE_UCI_H
#define C64UE_UCI_H

#include <stddef.h>

#define DOS_MAIN 1
#define DOS_SECONDARY 2
#define DOS_OPEN_FILE 0x02
#define DOS_CLOSE_FILE 0x03
#define DOS_READ_FILE 0x04
#define DOS_STAT 0x08
#define DOS_DELETE 0x09
#define DOS_RENAME 0x0a
#define DOS_COPY 0x0b
#define DOS_CD 0x11
#define DOS_PATH 0x12
#define DOS_OPEN_DIR 0x13
#define DOS_READ_DIR 0x14
#define DOS_MKDIR 0x16

#define UCI_DATA_CAPACITY 896
#define UCI_ARGUMENT_CAPACITY 893

typedef struct {
    unsigned char data[UCI_DATA_CAPACITY];
    unsigned length;
    char status[64];
    unsigned char more;
    unsigned char overflow;
} UciReply;

unsigned char uci_present(void);
unsigned char uci_start(unsigned char target, unsigned char command,
                        const void *args, unsigned length);
unsigned char uci_next(UciReply *reply);
unsigned char uci_ok(const UciReply *reply);
unsigned char uci_call(unsigned char target, unsigned char command,
                       const void *args, unsigned length, UciReply *reply);

#endif

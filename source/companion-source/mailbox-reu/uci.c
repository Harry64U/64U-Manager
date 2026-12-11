#include "uci.h"

#define CONTROL (*(volatile unsigned char *)0xdf1c)
#define COMMAND (*(volatile unsigned char *)0xdf1d)
#define RESPONSE (*(volatile unsigned char *)0xdf1e)
#define STATUS_DATA (*(volatile unsigned char *)0xdf1f)

#define HAS_DATA 0x80
#define HAS_STATUS 0x40
#define STATE_MASK 0x30
#define DATA_LAST 0x20
#define DATA_MORE 0x30
#define IDLE_MASK 0x37

extern const unsigned char *fast_source;
unsigned __fastcall__ uci_fast_read(unsigned char *destination);
void __fastcall__ uci_fast_write(unsigned length);

/* Bound waits even if the management processor or removable media stalls. */
static unsigned char wait_for(unsigned char mask, unsigned char value)
{
    unsigned char attempt;
    unsigned spin;
    for (attempt = 0; attempt < 8; ++attempt) {
        for (spin = 0; spin < 60000u; ++spin) {
            if ((CONTROL & mask) == value)
                return 1;
        }
    }
    return 0;
}

unsigned char uci_present(void)
{
    return (COMMAND & 0x7f) == 0x49;
}

unsigned char uci_start(unsigned char target, unsigned char command,
                        const void *args, unsigned length)
{
#if !FAST_UCI
    const unsigned char *bytes = args;
#endif
    if (length > UCI_ARGUMENT_CAPACITY || !wait_for(IDLE_MASK, 0))
        return 0;
    COMMAND = target;
    COMMAND = command;
#if FAST_UCI
    fast_source = args;
    uci_fast_write(length);
#else
    while (length--)
        COMMAND = *bytes++;
#endif
    CONTROL = 0x01;
    return 1;
}

unsigned char uci_next(UciReply *reply)
{
    unsigned char length = 0;
    unsigned char state;
    reply->length = reply->more = reply->overflow = 0;
    reply->status[0] = 0;

    if (!wait_for(DATA_LAST, DATA_LAST)) {
        CONTROL = 0x04;
        return 0;
    }

    state = CONTROL & STATE_MASK;
#if FAST_UCI
    reply->length = uci_fast_read(reply->data);
#else
    while ((CONTROL & HAS_DATA) && reply->length < UCI_DATA_CAPACITY)
        reply->data[reply->length++] = RESPONSE;
#endif
    if (CONTROL & HAS_DATA)
        reply->overflow = 1;
    while ((CONTROL & HAS_STATUS) && length < sizeof(reply->status) - 1)
        reply->status[length++] = STATUS_DATA;
    reply->status[length] = 0;
    if (CONTROL & HAS_STATUS)
        reply->overflow = 1;
    reply->more = state == DATA_MORE;
    CONTROL = 0x02;

    /* Let the device acknowledge this block before polling for the next. */
    if (!wait_for(0x02, 0)) {
        CONTROL = 0x04;
        return 0;
    }
    return 1;
}

unsigned char uci_ok(const UciReply *reply)
{
    return !reply->overflow &&
           (!reply->status[0] || (reply->status[0] == '0' && reply->status[1] == '0'));
}

unsigned char uci_call(unsigned char target, unsigned char command,
                       const void *args, unsigned length, UciReply *reply)
{
    reply->status[0] = 0;
    if (!uci_start(target, command, args, length) || !uci_next(reply))
        return 0;
    if (reply->more) {
        CONTROL = 0x04;
        return 0;
    }
    return uci_ok(reply);
}

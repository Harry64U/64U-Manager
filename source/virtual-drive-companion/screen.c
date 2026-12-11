/* SPDX-License-Identifier: CC0-1.0 */
#include <c64.h>
#include <string.h>
#include <time.h>
#include "screen.h"

#pragma code-name ("SERVICE_SCREEN")
#pragma rodata-name ("SERVICE_SCREEN_DATA")

#define SCREEN_WIDTH 40
#define BOX_LEFT 2
#define BOX_RIGHT 37
#define BOX_TOP 3
#define BOX_BOTTOM 19
#define STATUS_ROW 16
#define SCREEN_PAGE (*(volatile unsigned char *)0x0288)
#define SCREEN_COLORS ((volatile unsigned char *)0xd800)
#define VIC_CHARSET_MASK 0x0e
#define VIC_UPPER_GRAPHICS 0x04

/* C64 screen codes for the PETSCII graphics set: $D5, $C9, $CA, $CB, $C0, $DD. */
enum { TOP_LEFT = 0x55, TOP_RIGHT = 0x49, BOTTOM_LEFT = 0x4a,
       BOTTOM_RIGHT = 0x4b, HORIZONTAL = 0x40, VERTICAL = 0x5d };

static void cell(unsigned char row, unsigned char column, unsigned char glyph, unsigned char color)
{
    unsigned offset = (unsigned)row * SCREEN_WIDTH + column;
    volatile unsigned char *screen = (volatile unsigned char *)((unsigned)SCREEN_PAGE << 8);
    screen[offset] = glyph;
    SCREEN_COLORS[offset] = color;
}

static void centered(unsigned char row, const char *message, unsigned char color)
{
    unsigned char column = (SCREEN_WIDTH - strlen(message)) / 2;
    unsigned char ch;
    while ((ch = *message++) != 0) {
        /* cc65 emits PETSCII literals. Direct screen RAM uses $01-$1A for A-Z. */
        ch &= 0x7f;
        if (ch >= 0x41 && ch <= 0x5a)
            ch &= 0x1f;
        cell(row, column++, ch, color);
    }
}

void __fastcall__ service_status(unsigned char status)
{
    static const char *const messages[] = {
        "PLEASE WAIT...", "UPDATING VIRTUAL HARD DRIVE...", "VIRTUAL HARD DRIVE UPDATED", "VIRTUAL HARD DRIVE UPDATE FAILED"
    };
    unsigned char column;
    for (column = BOX_LEFT + 1; column < BOX_RIGHT; ++column)
        cell(STATUS_ROW, column, 0x20, COLOR_YELLOW);
    centered(STATUS_ROW, messages[status], COLOR_YELLOW);
    if (status == UPDATED || status == UPDATE_FAILED) {
        clock_t start;
        centered(17, "RETURNING TO BASIC...", COLOR_YELLOW);
        start = clock();
        while (clock() - start < CLOCKS_PER_SEC * 3 / 4) {
            /* Leave the final status visible before the service clears the screen. */
        }
    }
}

void use_uppercase_graphics(void)
{
    VIC.addr = (VIC.addr & ~VIC_CHARSET_MASK) | VIC_UPPER_GRAPHICS;
}

void service_screen(void)
{
    unsigned char row, column;
    use_uppercase_graphics();
    for (column = BOX_LEFT + 1; column < BOX_RIGHT; ++column) {
        cell(BOX_TOP, column, HORIZONTAL, COLOR_YELLOW);
        cell(BOX_BOTTOM, column, HORIZONTAL, COLOR_YELLOW);
    }
    for (row = BOX_TOP + 1; row < BOX_BOTTOM; ++row) {
        cell(row, BOX_LEFT, VERTICAL, COLOR_YELLOW);
        cell(row, BOX_RIGHT, VERTICAL, COLOR_YELLOW);
    }
    cell(BOX_TOP, BOX_LEFT, TOP_LEFT, COLOR_YELLOW);
    cell(BOX_TOP, BOX_RIGHT, TOP_RIGHT, COLOR_YELLOW);
    cell(BOX_BOTTOM, BOX_LEFT, BOTTOM_LEFT, COLOR_YELLOW);
    cell(BOX_BOTTOM, BOX_RIGHT, BOTTOM_RIGHT, COLOR_YELLOW);
    centered(5, "64U MANAGER", COLOR_WHITE);
    centered(6, "VIRTUAL HARD DRIVE SERVICE", COLOR_WHITE);
    centered(9, "CONNECTING A FOLDER OR DNP IMAGE", COLOR_GRAY3);
    centered(10, "TO THE C64 VIRTUAL HARD DRIVE.", COLOR_GRAY3);
    centered(12, "THE C64 WILL RETURN TO BASIC", COLOR_GRAY3);
    centered(13, "WHEN THE OPERATION IS COMPLETE.", COLOR_GRAY3);
    service_status(WAITING);
}

/* SPDX-License-Identifier: GPL-2.0-or-later */
; SYS 49200. Standard C64 KERNAL only, no open files at entry.
; Phase, result and initial fault are separate. State 5 is a hard lock.
* = $c030
state = $c008
count = $c009
error = $c00b
device = $c00c
channel = $c00d
length = $c00e
cancel = $c00f
name = $c010
buffer = $c400
phase = $c3e0
fault = $c3e1
closed = $c3e2
port = $c3e3
files = $c3e4
aLo = $c3e5
aHi = $c3e6
aCtrl = $c3ed
sp0 = $c3e7
ctrl = $c3e8
lo = $c3e9
hi = $c3ea
initial = $c3eb
reason = $c3ec
start   php
        lda $fb
        pha
        lda $fc
        pha
        tsx
        stx sp0
        lda $dd0e
        sta aCtrl
        lda $dd04
        sta aLo
        lda $dd05
        sta aHi
        lda $dd0f
        sta ctrl
        lda $dd06
        sta lo
        lda $dd07
        sta hi
        lda #1
        sta state
        sta phase
        lda #<watch
        sta $0318
        lda #>watch
        sta $0319
        lda #$50
        sta $dd04
        lda #$c3
        sta $dd05
        lda $dd0d
        lda #$82
        sta $dd0d
        lda #$11
        sta $dd0e
        lda #1
        ldx #20
        jsr arm
        lda length
        ldx #<name
        ldy #>name
        jsr $ffbd
        lda #15
        ldx device
        ldy channel
        jsr $ffba
; A queued SYS can start after its host deadline. Do not touch the bus.
        lda cancel
        beq launch
        jmp aborted
launch  lda #2
        ldx #80
        jsr arm
        jsr $ffc0
        bcc opened
        jmp failed
opened  lda cancel
        beq beginSelect
; OPEN already unlistened. Close the recorded LFN without starting TALK.
        lda #$ff
        sta error
        lda #2
        sta fault
        jmp ended
beginSelect
#ifdef SECTOR
        jmp sectorStart
#endif
        lda #3
        ldx #60
        jsr arm
; NEW runs after the command is unlistened. The long wait is CHKIN
; while the drive prepares its response, never an ordinary status read.
        lda channel
        cmp #15
        bne select
        lda length
        beq select
        ldx #<$0b2c
        ldy #>$0b2c
        jsr resetTimer
select  ldx #15
        jsr $ffc6
        bcc selected
        jmp failed
selected lda #4
        ldx #80
        jsr arm
chunk   lda #0
        sta $fb
        lda #>buffer
        sta $fc
read    lda cancel
        bne aborted
        lda #4
        sta phase
        jsr $ffcf
        bcs failed
        ldy #0
        sta ($fb),y
        ldx #40
        jsr resetTimer
        inc $fb
        bne check
        inc $fc
check   lda $90
        cmp #$40
        beq complete
        cmp #0
        bne failed
        lda $fc
        cmp #$c8
        bne read
        jsr publish
        lda #5
        ldx #100
        jsr arm
        lda #2
        sta state
        cli
wait    lda cancel
        bne aborted
        lda state
        cmp #1
        bne wait
        lda #4
        ldx #80
        jsr arm
        jmp chunk
aborted lda #$ff
failed  sta error
        lda phase
        sta fault
        jmp recover
complete jsr publish
        jmp recover
; One unaddress operation, then exactly one close of our verified LFN.
; OPEN can be interrupted while listening, CHKIN before DFLTN is set.
recover lda #1
        sta state
        lda $dd00
        sta initial
        lda #0
        sta $90
        sta $94
        sta $a3
        lda phase
        cmp #1
        bne bus
        jmp verify
bus     cmp #2
        beq listener
        lda #6
        ldx #30
        jsr arm
        lda $99
        cmp device
        beq clr
        cmp #0
        beq explicit
        jmp unsafe
explicit
        jsr $ffab
        jmp ended
clr     jsr $ffcc
        jmp ended
listener lda #7
        ldx #30
        jsr arm
        lda length
        beq ended
        jsr $ffae
ended   lda $90
        bne unsafe
        lda $98
        cmp #1
        bne unsafe
        lda $0259
        cmp #15
        bne unsafe
        lda $0263
        cmp device
        bne unsafe
        lda channel
        ora #$60
        cmp $026d
        bne unsafe
        lda #8
        ldx #40
        jsr arm
        lda #15
        jsr $ffc3
        bcs unsafe
        lda $90
        bne unsafe
        inc closed
verify  lda #9
        ldx #10
        jsr arm
        lda $98
        ora $99
        bne unsafe
        lda $9a
        cmp #3
        bne unsafe
        lda $dd02
        cmp #$3f
        bne unsafe
        lda $dd00
        and #$f8
        cmp #$c0
        bne unsafe
        ldx #3
        lda error
        beq finish
        inx
        jmp finish
unsafe  lda $dd00
        and #$c7
        sta $dd00
        ldx #5
finish  sei
        lda #2
        sta $dd0d
        lda #0
        sta $dd0f
        sta $dd0e
        lda $dd00
        sta port
        lda $98
        sta files
        lda aLo
        sta $dd04
        lda aHi
        sta $dd05
        lda aCtrl
        sta $dd0e
        lda lo
        sta $dd06
        lda hi
        sta $dd07
        lda ctrl
        sta $dd0f
        lda #$47
        sta $0318
        lda #$fe
        sta $0319
        pla
        sta $fc
        pla
        sta $fb
        stx state
        plp
        rts
publish lda $fb
        sta count
        lda $fc
        sec
        sbc #>buffer
        sta count+1
        rts
arm     sta phase
        ldy #0
; A continuously divides the clock by 50,000. B counts A underflows
; in one-shot mode. No periodic NMI can interrupt an IEC bit handshake.
resetTimer stx $dd06
        sty $dd07
        lda #$59
        sta $dd0f
        rts
watch   lda $dd0d
        and #2
        beq stop
        lda cancel
        bne stop
        lda #$fe
        bne unwind
stop    lda #$ff
unwind  sta reason
        lda phase
        cmp #6
        bcs hard
        sta fault
        lda reason
        sta error
        ldx sp0
        txs
        lda #0
        sta cancel
        cli
        jmp recover
hard    ldx sp0
        txs
        jmp unsafe

#ifdef SECTOR
        .dsb $c400-*,0
#include "source/physical-sector.inc"
#endif

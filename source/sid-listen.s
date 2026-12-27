; SPDX-License-Identifier CC0-1.0
; One complete waveform pass across voices 1, 2 and 3. Register offsets
; come from the loop, only pitch and sound parameters come from the host.
* = $9020
sid = $d400
state = $9008
stage = $9009
lease = $900a
stop = $900b
ticks = $900c
stall = $900d
control = $9010
width = $9011
sr = $9012
length = $9013
vol = $9014
filter = $9017
reg = $900e
        jmp start
#ifdef BURSTS
pitch   .dsb 6,0
#else
pitch   .dsb 36,0
#endif
start   php
        sei
        jsr mute
        ldy #23
        ldx #2
setup   lda filter,x
        sta sid,y
        dey
        dex
        bpl setup
        inc state
        inx
group   ldy stage
        lda vol,y
        ldy #24
        sta sid,y
        inc stage
        ldy reg
        lda width
        sta sid+3,y
        lda #$3e
        sta sid+5,y
        lda sr
        sta sid+6,y
next    lda pitch,x
        sta sid,y
        lda pitch+1,x
        sta sid+1,y
        inx
        inx
        lda control
        sta sid+4,y
        lda length
        sta ticks
tick    ldy #0
line    lda #0
        sta stall
        lda $d012
wait    cmp $d012
        bne moved
        dec stall
        bne wait
        beq fail
moved   dey
        bne line
        lda stop
        bne done
        dec lease
        beq fail
#ifdef BURSTS
        dec ticks
        beq advance
        lda ticks
        cmp #4
        bne tick
        ldy reg
        lda #0
        sta sid+4,y
        beq tick
#else
        dec ticks
        bne tick
        ldy reg
        sta sid+4,y
        cpx #12
        beq advance
        cpx #24
        beq advance
        cpx #36
        bne next
#endif
advance lda reg
        clc
        adc #7
        sta reg
        cmp #21
        bcs done
        jmp group
done    ldx #2
        bne finish
fail    ldx #3
finish  jsr mute
        stx state
        plp
        rts
mute    lda #0
        ldy #24
clear   sta sid,y
        dey
        bpl clear
        rts

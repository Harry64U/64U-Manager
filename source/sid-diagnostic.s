; SPDX-License-Identifier CC0-1.0
; SYS36896. Eight bounded stages with two offset/value writes per stage.
* = $9020
state = $9008
stage = $9009
#ifdef CHARACTERIZE
; $900e is the countdown. $900f holds the host write sequence in the same
; two-byte transfer. The CPU never alters that receipt, the stop byte or ticks
; during a host renewal. The standard diagnostic keeps its original ABI.
lease = $900e
#else
lease = $900a
#endif
stop = $900b
ticks = $900c
stall = $900d
ptr = $fb
        jmp start
base    .word $d400
initial .dsb 25,0
steps   .dsb 32,0
start   php
        sei
        lda ptr
        pha
        lda ptr+1
        pha
        lda base
        sta ptr
        lda base+1
        sta ptr+1
        jsr mute
        ldy #0
init    lda initial,y
        sta (ptr),y
        iny
        cpy #25
        bne init
        inc state
        ldx #0
change  jsr write
        jsr write
        inc stage
#ifdef CHARACTERIZE
        lda #46
#else
        lda #26
#endif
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
        dec ticks
        bne tick
        cpx #32
        bne change
done    ldx #2
        bne finish
fail    ldx #3
finish  jsr mute
        pla
        sta ptr+1
        pla
        sta ptr
        stx state
        plp
        rts
write   ldy steps,x
        lda steps+1,x
        sta (ptr),y
        inx
        inx
        rts
mute    lda #0
        ldy #24
clear   sta (ptr),y
        dey
        bpl clear
        rts

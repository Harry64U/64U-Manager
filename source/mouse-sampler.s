; SPDX-License-Identifier CC0-1.0
; xa default proportional, -DDIGITAL for joystick emulation.
* = $9020
state = $9008
sequence = $9009
low = $900a
high = $900c
buttons = $900e
left = $900f
right = $9010
commit = $9011
lease = $9012
stop = $9013
saved = $9014
line = $9015
previous = $9016
#ifdef PORT1
select = $40
input = $dc01
#else
select = $80
input = $dc00
#endif
port = $dc00
ddra = $dc02
potx = $d419

        php
        sei
        cld
        lda port
        sta saved
        and #$1f
        cmp #$1f
        bne refused
        ldx ddra
        inx
        beq begin
; The host checks both CIA directions and released inputs before SYS.
refused lda #4
        sta state
        plp
        rts

begin
        lda #$c0
        sta ddra
        inc state


        lda #select
        sta port
#ifndef DIGITAL
        ldx #80
        jsr settle
        bcc initok
        jmp fail
initok
        ldx #1
init    lda potx,x
        sta previous,x
        dex
        bpl init
#endif
loop    ldx #40
        jsr settle
        bcs fail
; Invalidate sequence until both totals and button edges are complete.
        inc commit
        lda input
        eor #$ff
        tay
        eor buttons
        sty buttons
        and buttons
        tax
        and #16
        beq noleft
        inc left
noleft
#ifndef DIGITAL
        txa
        and #1
        beq noright
        inc right
noright
#endif

        ldx #1
axis
#ifdef DIGITAL
        lda buttons
        cpx #1
        beq vertical
        lsr
        lsr
vertical and #3
        tay
        lda steps,y
        cpx #1
        beq signed
        eor #$ff
        clc
        adc #1
signed  cmp #128
        bcc add
#else
; Keep last accepted baseline through +/-1 raw SID jitter.
; Signed modulo-128 half steps, including wrap in both directions.
        lda potx,x
        tay
        sec
        sbc previous,x
        and #127
        cmp #2
        bcc skip
        cmp #127
        beq skip
        pha
        tya
        sta previous,x
        pla
        cmp #64
        bcc add
        ora #128
#endif
        dec high,x
add     clc
        adc low,x
        sta low,x
        bcc skip
        inc high,x
skip    dex
        bpl axis
        lda commit
        sta sequence
        ldx stop
        bne done
        and #3
        bne loop
        dec lease
        bne loop
done    ldx #2
        bne restore
fail    ldx #3
restore lda saved
        sta port
        lda #$ff
        sta ddra
        stx state
        plp
        rts
; Count raster changes rather than CPU delay loops so turbo cannot shorten
; the analog settling interval. Bound the wait even if the raster stalls.
settle
next    lda $d012
        ldy #0
        sty line
wait    cmp $d012
        bne moved
        dey
        bne wait
        dec line
        bne wait
        sec
        rts
moved   dex
        bne next
        clc
        rts

#ifdef DIGITAL
steps   .byt 0,1,255,0
#endif

; SPDX-License-Identifier CC0-1.0
; xa -o Development/keyboard-sampler.bin source/keyboard-sampler.s
; SYS 36896. Same leased SYS protocol as the paddle sampler, eight rows.
* = $9020
state = $9008
sequence = $9009
sample = $900a
commit = $9012
lease = $9013
stop = $9014
scratch = $9015
saved = $901d
line = $901e
row = $901f
port = $dc00
ddra = $dc02

        php
        sei
        cld
        lda port
        sta saved
        and #$1f
        cmp #$1f
        bne refused
        lda ddra
        cmp #$ff
        bne refused
        lda $dc03
        beq begin
refused lda #4
        sta state
        plp
        rts
begin   lda #0
        sta ddra
        sta port
        lda #1
        sta state
; Drive only the selected row low. All other PA lines float as inputs.
loop    ldx #0
scan    stx row
        lda masks,x
        sta ddra
        ldx #2
        jsr settle
        bcs fail
        ldx row
        lda $dc01
        eor #$ff
        sta scratch,x
        inx
        cpx #8
        bne scan
        lda #0
        sta ddra
        inc commit
        ldx #7
copy    lda scratch,x
        sta sample,x
        dex
        bpl copy
        lda commit
        sta sequence
        lda stop
        bne done
        dec lease
        beq done
; About 160 raster lines per frame including the scan, as for paddles.
        ldx #144
        jsr settle
        bcc loop
fail    ldx #3
        bne restore
done    ldx #2
restore lda #0
        sta ddra
        lda saved
        sta port
        lda #$ff
        sta ddra
        stx state
        plp
        rts
masks   .byt 1,2,4,8,16,32,64,128
; Bounded raster wait, including on a stalled VIC.
settle  lda $d012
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
        bne settle
        clc
        rts

; SPDX-License-Identifier CC0-1.0
; Assemble with xa -o Development/paddle-sampler.bin source/paddle-sampler.s
; SYS 36896. No ROM hooks. Only use from the standard idle BASIC environment.
* = $9020
state = $9008
sequence = $9009
sample = $900a
commit = $9010
lease = $9011
stop = $9012
scratch = $9013
saved = $9019
line = $901a
port = $dc00
ddra = $dc02
potx = $d419
poty = $d41a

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

begin
        lda #$c0
        sta ddra
        lda #1
        sta state

loop    lda #$40
        sta port
        jsr settle
        bcs fail
        lda potx
        sta scratch
        lda poty
        sta scratch+1
        lda $dc01
        sta scratch+4
        lda #$80
        sta port
        jsr settle
        bcs fail
        lda potx
        sta scratch+2
        lda poty
        sta scratch+3
        lda port
        sta scratch+5

; Publish only complete pairs. Readers require matching sequence bytes.
        inc commit
        ldx #5
copy    lda scratch,x
        sta sample,x
        dex
        bpl copy
        lda commit
        sta sequence
        lda stop
        bne done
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
settle  ldx #80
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

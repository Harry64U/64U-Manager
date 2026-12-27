; SPDX-License-Identifier CC0-1.0
; SYS 36896. CIA1 PA = joystick 2, PB = joystick 1.
; Only DDRA changes. Neither port latch, DDRB nor the IRQ sources are written.
* = $9020
state = $9008
sequence = $9009
sample = $900a
commit = $900c
lease = $900d
stop = $900e
line = $900f
grace = $9010
port = $dc00
ddra = $dc02

        php
        sei
        cld
        lda ddra
        cmp #$ff
        bne refused
        lda $dc03
        bne refused
        lda #0
        sta ddra
        lda #1
        sta state

; Let the former keyboard column drivers float before reading both ports.
loop    jsr delay
        bcs fail
        inc commit
        lda port
        ldy port+1
        sta sample
        sty sample+1
        lda commit
        sta sequence
        lda stop
        bne finish
        dec lease
        bne loop

; Give held controls a bounded release interval before the KERNAL resumes.
; Never wait indefinitely for a stuck switch, even on connection loss.
finish  lda #50
        sta grace
release lda port
        and port+1
        and #$1f
        cmp #$1f
        beq done
        jsr delay
        bcs fail
        dec grace
        bne release
done    ldx #2
        bne restore
fail    ldx #3
restore lda #$ff
        sta ddra
        stx state
        plp
        rts
refused lda #4
        sta state
        plp
        rts

; Same bounded raster cadence as the paired paddle sampler.
delay   ldx #160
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

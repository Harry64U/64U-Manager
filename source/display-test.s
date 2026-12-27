; SPDX-License-Identifier CC0-1.0
; Guarded entry in the standard BASIC SYS page. Only enter the verified
; display engine when the host has backed up and staged its entire image.
* = $9020
        php
        sei
        cld
        lda #$ff
        sta $900c
        sta $900f
        lda #1
        sta $9008
tick    ldx #128
line    ldy #0
        lda $d012
wait    cmp $d012
        bne moved
        dey
        bne wait
        beq timeout
moved   dex
        bne line
        inc $9009
        lda $900b
        bne finish
        dec $900a
        beq timeout
        lda $9012
        beq tick
        jmp $8000
timeout lda #3
        bne done
finish  lda #2
done    sta $9008
        plp
        rts

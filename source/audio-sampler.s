; SPDX-License-Identifier CC0-1.0
; SYS36896, idle Ultimate Audio voice at $df20. 16 signed samples.
; Host provides six (pan, divider high, divider low) steps and volume.
* = $9020
state = $9008
step = $9009
lease = $900a
stop = $900b
ticks = $900c
stall = $900d
voice = $df20
        jmp start
params  .dsb 18,0
level   .byt 0
; $df01..0a immediate swap, $9010 <-> REU zero, 16 bytes, no IRQ.
dma     .byt $92,$10,$90,0,0,0,16,0,0,0
start   php
        sei
        lda voice+1
        cmp #$10
        bne refuse
        lda $df01
        bmi refuse
        ldx #10
save    lda $df00,x
        pha
        dex
        bne save
        jsr swap
        bvc failed
; Program all address, length and repeat registers before enabling.
        lda #0
        ldy #23
zero    sta voice,y
        dey
        bpl zero
        inc state
        lda #1
        sta voice+4
        lda #16
        sta voice+23
        lda level
        sta voice+1
        bne change
refuse  ldy #4
        bne exit
failed  ldy #4
        bne restore
change  lda params,x
        sta voice+2
        lda params+1,x
        sta voice+14
        lda params+2,x
        sta voice+15
        lda #3
        sta voice
        inc step
        lda #60
        sta ticks
; Each step lasts roughly one second. Bound even a stopped VIC raster.
tick    ldy #0
line    lda #0
        sta stall
        lda $d012
wait    cmp $d012
        bne moved
        dec stall
        bne wait
        beq done
moved   dey
        bne line
        lda stop
        bne done
        dec lease
        beq done
        dec ticks
        bne tick
        inx
        inx
        inx
        cpx #18
        bne change
done    lda #0
        sta voice+1
        sta voice
        jsr swap
        ldy #2
        bvs restore
        ldy #5
restore inx
pop     pla
        sta $df00,x
        inx
        cpx #11
        bne pop
exit    sty state
        plp
        rts
swap    ldx #10
copy    lda dma-1,x
        sta $df00,x
        dex
        bne copy
        bit $df00
        rts

; Original cc65 helpers for the documented UCI byte registers.
.export _uci_fast_read, _uci_fast_write, _fast_source
.importzp ptr1, tmp1
.setcpu "6502"

.segment "BSS"
_fast_source: .res 2

.segment "CODE"
.proc _uci_fast_read
    sta ptr1
    stx ptr1+1
    ldx #0
    ldy #0
loop:
    bit $df1c
    bpl done
    lda $df1e
    sta (ptr1),y
    iny
    bne check
    inc ptr1+1
    inx
check:
    cpx #3
    bne loop
    cpy #128
    bne loop
done:
    tya
    rts
.endproc

.proc _uci_fast_write
    sta tmp1
    lda _fast_source
    sta ptr1
    lda _fast_source+1
    sta ptr1+1
    ldy #0
    cpx #0
    beq tail
page:
    lda (ptr1),y
    sta $df1d
    iny
    bne page
    inc ptr1+1
    dex
    bne page
tail:
    cpy tmp1
    beq done
    lda (ptr1),y
    sta $df1d
    iny
    bne tail
done:
    rts
.endproc

/* SPDX-License-Identifier: GPL-2.0-or-later */
; LFN 15 owns secondary 2, opened as "#". Channel 15 carries DOS commands.
; Host handoff only between complete commands. No NEW or implicit retries.
packet = $c6e0
payload = $c700
idx = $c3ee
status0 = $c3ef
status1 = $c3f0
sectorStart
        lda #0
        sta count
        sta count+1
nextSector
        lda #5
        ldx #100
        jsr arm
        lda #2
        sta state
        cli
hostWait lda cancel
        beq poll
        jmp sectorCancel
poll    lda state
        cmp #1
        bne hostWait
        lda packet
        cmp #3
        bne notEnd
        lda #0
        sta $90
        jmp ended
notEnd  cmp #1
        beq readSector
        cmp #2
        beq writeSector
        jmp badBlock
readSector
        jsr sendCommand
        jsr checkDos
        ldx #$62
        jsr startTalk
readLoop
        jsr $ffa5
        ldx idx
        sta payload,x
        inc idx
        beq readDone
        lda $90
        beq readLoop
        jmp failed
readDone
        lda $90
        and #$bf
        beq endRead
        jmp failed
endRead jsr endTalk
        jmp blockDone
writeSector
        ldx #$6f
        jsr startListen
pointerLoop
        ldx idx
        lda pointerCmd,x
        jsr sendByte
        lda idx
        cmp #7
        bne pointerLoop
        jsr endListen
        jsr checkDos
        ldx #$62
        jsr startListen
writeLoop
        ldx idx
        lda payload,x
        jsr sendByte
        lda idx
        bne writeLoop
        jsr endListen
        jsr sendCommand
        jsr checkDos
blockDone
        inc count
        bne noCarry
        inc count+1
noCarry jmp nextSector
pointerCmd .asc "B-P:2 0"
sectorCancel
        lda #$ff
        sta error
        lda phase
        sta fault
        ldx sp0
        txs
        lda #0
        sta $90
        jmp ended
badBlock lda #$fd
        sta error
        lda phase
        sta fault
        ldx sp0
        txs
        lda #0
        sta $90
        jmp ended
sendCommand
        ldx #$6f
        jsr startListen
cmdLoop ldx idx
        lda packet+1,x
        jsr sendByte
        lda idx
        cmp #12
        bne cmdLoop
        jmp endListen
sendByte jsr $ffa8
        inc idx
        jmp checkBus
startListen
        txa
        pha
        lda cancel
        beq doListen
        jmp sectorCancel
doListen lda #2
        ldx #80
        jsr arm
        lda #0
        sta idx
        sta $90
        lda device
        jsr $ffb1
        jsr checkBus
        pla
        jsr $ff93
        jmp checkBus
endListen lda #7
        ldx #30
        jsr arm
        jsr $ffae
        jmp checkEnd
startTalk
        txa
        pha
        lda #3
        ldx #80
        jsr arm
        lda #0
        sta idx
        sta $90
        lda device
        jsr $ffb4
        jsr checkBus
        pla
        jsr $ff96
        jsr checkBus
        lda #4
        ldx #80
        jmp arm
checkBus lda $90
        beq okBus
        ldx sp0
        txs
        jmp failed
okBus   rts
endTalk lda #6
        ldx #30
        jsr arm
        lda #0
        sta $90
        jsr $ffab
checkEnd lda $90
        beq okBus
        ldx sp0
        txs
        jmp unsafe
checkDos
        ldx #$6f
        jsr startTalk
dosLoop jsr $ffa5
        ldx idx
        cpx #2
        bcs moreDos
        sta status0,x
moreDos inc idx
        beq overflow
        lda $90
        beq dosLoop
        cmp #$40
        bne overflow
        jsr endTalk
        lda idx
        cmp #3
        bcc dosError
        lda status0
        cmp #$30
        bne dosError
        lda status1
        cmp #$30
        bne dosError
        rts
dosError jmp badBlock
overflow ldx sp0
        txs
        lda #$fc
        jmp failed

; SPDX-License-Identifier CC0-1.0
; Experimental RESTORE test. Stock KERNAL, idle BASIC, no cartridge or CIA2 users.
* = $9020
state = $9008
stop = $900e
lease = $900d
unknown = $9009
cia2 = $900a
saved = $900b
stall = $900f
ticks = $9010
exitvector = $9011
before = $9013
wait_hi = $9015
vector = $0318

        php
        sei
        cld
        lda $01
        and #7
        cmp #7
        bne reject
        ldx #1
check   lda vector,x
        sta saved,x
        cmp original,x
        bne reject
        lda $fffa,x
        cmp entry,x
        bne reject
        dex
        bpl check
        jmp install
; Only the high byte changes on either transition. SEI cannot mask NMI.
        .dsb $9047-*,0
observe pha
        lda $dd0d
        bmi asserted
        inc unknown
        jmp resume
asserted inc cia2
resume  pla
        rti
original .word $fe47
entry   .word $fe43
stub    .byt $78,$6c,$18,$03
reject  lda #4
        jmp finish
install lda $02a1
        bne reject
        ldx #3
verify  lda $fe43,x
        cmp stub,x
        bne reject
        dex
        bpl verify
; The host stages and verifies a zeroed event mailbox before SYS.
        lda #255
        sta lease
        lda #>observe
        sta vector+1
        lda #1
        sta state
loop    lda vector
        cmp #<observe
        bne conflict
        lda vector+1
        cmp #>observe
        bne conflict
        lda stop
        bne stopped
        inc ticks
        dec lease
        beq expired
        ldx #160
; Same bounded 16-bit raster wait as the matrix scanner.
line    lda $d012
        ldy #0
        sty wait_hi
wait    cmp $d012
        bne moved
        dey
        bne wait
        dec wait_hi
        bne wait
        inc stall
expired lda #3
        bne cleanup
moved   dex
        bne line
        beq loop
stopped lda #2
cleanup ldx vector
        stx before
        cpx #<observe
        bne conflict
        ldx vector+1
        stx before+1
        cpx #>observe
        bne conflict
        ldx #$fe
        stx vector+1
        cpx vector+1
        bne conflict
        ldx #$47
        cpx vector
        beq finish
conflict lda #5
; Publish the state last so the host can read the terminal vector even
; if the CPU has returned to BASIC before the next REST poll.
finish  ldx vector
        stx exitvector
        ldx vector+1
        stx exitvector+1
        sta state
        plp
        rts

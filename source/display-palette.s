; SPDX-License-Identifier CC0-1.0
; Resident display engine. Two bitmap banks, independently leased palette
; snapshot and bounded Control Target transactions. Temporary $fb/$fc are saved and restored.
* = $8000
state = $9008
frame = $9009
lease = $900a
stop = $900b
request = $900c
border = $900d
layout = $900e
ack = $900f
background = $9010
bank = $9011
armed = $9012
uci = $9013
dirty = $9014
fault = $9015
pal = $9016
active = $9017
xpos = $9018
hctrl = $9019
target = $901a
exitcode = $901b
tries = $901c
pending = $901d
scroll = $901e
scrolling = $901f
timing = $8600
period = $863e
vertical = $863f
masks = $8640
saved = $8400
copy = $8500
reply = $84c0
ctrl = $df1c
cmd = $df1d
data = $df1e
status = $df1f
        lda #0
        sta frame
        lda $d020
        sta border
        lda $d021
        sta background
        lda $d016
        sta hctrl
        lda $d018
        sta layout
        lda $dd00
        sta bank
        lda uci
        beq tick
        jsr get
        bcs unavailable
        ldx #47
snapshot lda reply,x
        sta saved,x
        sta copy,x
        dex
        bpl snapshot
        lda #2
        bne known
unavailable lda #3
known   sta uci
; Detect PAL by observing a raster above 275. Wait through a frame
; before reporting timing. NTSC ends at 261/262.
tick    ldx #128
line    ldy #0
        lda $d012
wait    cmp $d012
        bne moved
        dey
        bne wait
        jmp timeout
moved   dex
        bne check
        inc frame
        dec lease
        bne refill
        jmp timeout
refill  ldx #128
check   lda $d012
        bit $d011
        bpl low
        cmp #20
        bcc line
        lda #1
        sta pal
        bne line
low     cmp #13
        bne line
        lda stop
        beq running
        lda #2
        jmp exit
running lda armed
        cmp #2
        beq display
        lda frame
        cmp #4
        bcc line
        lda #2
        sta armed
display lda request
        cmp ack
        bne change
        cmp #$ff
        beq line
        bpl line
        jmp grid
; Command scroll bit 7, palette bits 6..5, bank bit 4, border bits 3..0.
change  lda request
        sta pending
        and #$60
        lsr
        sta target
        asl
        adc target
        sta target
        cmp active
        beq flip
        lda uci
        cmp #2
        bne failed
; Hide the outgoing image during asynchronous palette programming.
        lda #0
        sta $d020
        lda #$0b
        sta $d011
        jsr get
        bcs failed
        ldy active
        jsr compare
        bcs failed
        lda #1
        sta dirty
        jsr apply
        bcs failed
        lda target
        sta active
        bne again
        sta dirty
again   jmp tick
failed  lda #1
        sta fault
        jmp timeout
flip    lda pending
        and #16
        beq first
        lda bank
        eor #1
        jmp switch
first   lda bank
switch  sta $dd00
        lda #$38
        sta $d018
        lda #0
        sta xpos
        bit pending
        bpl stationary
        sta tries
        lda timing
        sta xpos
        jsr fine
        jsr colors
        jmp confirm
stationary lda hctrl
        sta $d016
        jsr colors
        lda #$3b
        sta $d011
confirm lda pending
        sta ack
        jmp tick
colors  lda pending
        and #15
        sta $d021
        sta $d020
        rts
; Each entry encodes the bank phase and VIC fine offset for one frame.
; Park in phase zero only once both bitmaps are back to their initial state.
grid    lda scroll
        bne advance
        lda xpos
        and #48
        bne advance
        lda tries
        bne advance
        lda #0
        sta scrolling
        jmp line
; $ff marks frame zero during wrap. Zero is reserved for parked buffers.
advance ldy scrolling
        cpy #$ff
        bne count
        ldy #0
count   iny
        cpy period
        bcc nextpos
        ldy #0
nextpos tya
        bne savepos
        lda #$ff
savepos sta scrolling
        lda timing,y
        eor xpos
        and #16
        beq samebank
        lda $dd00
        eor #1
        sta $dd00
samebank lda timing,y
        sta xpos
        jsr fine
        jsr prepare
        jmp line
fine    lsr
        and #7
        ldy vertical
        bne down
        sta $d016
        lda #$3b
        sta $d011
        rts
down    ora #$30
        sta $d011
        lda #8
        sta $d016
        rts
timeout lda #3
exit    sta exitcode
        lda dirty
        beq restore
        lda #$0b
        sta $d011
        lda #0
        sta $d020
        sta target
        lda #3
        sta tries
retry   jsr apply
        bcc restored
        dec tries
        bne retry
        lda #2
        sta fault
        bne restore
restored lda #0
        sta dirty
restore lda layout
        sta $d018
        lda bank
        sta $dd00
        lda hctrl
        sta $d016
        lda background
        sta $d021
        lda border
        sta $d020
        lda #$1b
        sta $d011
        lda scrolling
        beq cleaned
; Undo partially completed swaps in both buffers after returning to text.
        lda #48
        sta xpos
undoA   jsr prepare
        lda target
        bne undoA
        sta xpos
undoB   jsr prepare
        lda tries
        bne undoB
cleaned lda exitcode
        sta state
        plp
        rts

; Reject corrupted snapshots. A SET succeeds only after a fresh GET matches
; every byte. Never use RESET_PALETTE, which loses a custom active palette.
apply   ldx #47
safe    lda saved,x
        cmp copy,x
        bne reject
        dex
        bpl safe
        jsr idle
        bcs reject
        lda #4
        sta cmd
        lda #$52
        sta cmd
        ldy target
        ldx #48
send    lda saved,y
        sta cmd
        iny
        dex
        bne send
        jsr push
        bcs reject
        jsr accept
        bcs reject
        jsr get
        bcs reject
        ldy target
compare ldx #0
match   lda reply,x
        cmp saved,y
        bne reject
        iny
        inx
        cpx #48
        bne match
        clc
        rts
reject  sec
        rts

idle    lda cmd
        cmp #$c9
        bne reject
        ldx #0
quiet   lda ctrl
        beq idleok
        dex
        bne quiet
        sec
        rts
idleok  clc
        rts
push    lda #1
        sta ctrl
        ldx #0
        ldy #12
poll    lda ctrl
        and #$30
        cmp #$20
        beq ready
        dex
        bne poll
        dey
        bne poll
        lda #4
        sta ctrl
        sec
        rts
ready   clc
        rts
get     jsr idle
        bcs reject
        lda #4
        sta cmd
        lda #$51
        sta cmd
        jsr push
        bcs reject
        ldx #0
read    bit ctrl
        bpl bad
        lda data
        sta reply,x
        inx
        cpx #48
        bne read
accept  bit ctrl
        bmi bad
        ldx #0
checkok bit ctrl
        bvc bad
        lda status
        cmp ok,x
        bne bad
        inx
        cpx #5
        bne checkok
        bit ctrl
        bvs bad
        lda #2
        sta ctrl
        clc
        rts
bad     lda #2
        sta ctrl
        sec
        rts
ok      .byt "00,OK"

; Apply a reversible vertical-line mask to two hidden tile rows per
; frame. $ff is a complete horizontal line and is never modified.
; target and tries track changed rows, so exit can undo a partial phase.
prepare txa
        pha
        lda $fb
        pha
        lda $fc
        pha
        ldx #0
        lda xpos
        and #16
        bne twice
        ldx #2
twice   jsr row
        jsr row
        pla
        sta $fc
        pla
        sta $fb
        pla
        tax
        rts
row     lda xpos
        and #48
        beq reverse
        cmp #48
        beq reverse
        lda target,x
        ldy vertical
        beq tiles
        cmp #20
        beq done
        bne more
tiles   cmp #25
        beq done
more
        inc target,x
        jmp address
reverse lda target,x
        beq done
        dec target,x
        lda target,x
; Address = bank bitmap base + row * 320.
address ldy vertical
        beq tileaddr
        jmp scanline
tileaddr sta pending
        lsr
        lsr
        clc
        adc pending
        ora #$20
        sta $fc
        lda pending
        ror
        ror
        ror
        and #$c0
        sta $fb
        txa
        pha
        asl
        asl
        asl
        eor ack
        and #16
        beq select
        lda $fc
        ora #$40
        sta $fc
select  cpx #0
        beq tile
        ldx #40
tile    lda masks,x
        beq next
        ldy #7
pixel   lda ($fb),y
        cmp #$ff
        beq solid
        eor masks,x
        sta ($fb),y
solid   dey
        bpl pixel
next    clc
        lda $fb
        adc #8
        sta $fb
        bcc nowrap
        inc $fc
nowrap  inx
        cpx #40
        beq endrow
        cpx #80
        bne tile
endrow  pla
        tax
done    rts

; The loader inserts the palette snapshots and working colors here.
        .dsb $8400-*,0
* = $8530
; Toggle one horizontal line in the hidden bank. Each phase list has
; 20 slots, padded with $ff when fewer scanlines change.
scanline cpx #0
        beq lookup
        clc
        adc #20
lookup  tay
        lda masks,y
        cmp #$ff
        beq skiprow
        pha
        and #7
        sta $fb
        pla
        lsr
        lsr
        lsr
        sta pending
        lsr
        lsr
        clc
        adc pending
        ora #$20
        sta $fc
        lda pending
        ror
        ror
        ror
        and #$c0
        ora $fb
        sta $fb
        txa
        pha
        asl
        asl
        asl
        eor ack
        and #16
        beq startrow
        lda $fc
        ora #$40
        sta $fc
startrow ldx #0
        ldy #0
toggle  lda ($fb),y
        eor masks+40,x
        sta ($fb),y
        tya
        clc
        adc #8
        tay
        bcc within
        inc $fc
within  inx
        cpx #40
        bne toggle
        pla
        tax
skiprow rts

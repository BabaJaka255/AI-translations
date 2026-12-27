; The English creature names and offsets live in the new text banks.
; Reuse their old fixed-bank space for the OAM copy at $DA7B.
;
; Pre-cast hook and bait are an 8 x 12 pair at the same X, with the
; bait four pixels lower. OAM stores Y minus one. If the pair overlaps
; the message box [48,208) x [144,224), hide it for the DMA only.
; Other scenes reuse these slots for actors, fish and other objects.
.segment "TACKLE"
TACKLE_DMA:
        ldx $078D
        cpx #1
        bne @copy
        ldx $07B9
        beq @copy
        ldx $027B
        cpx #41
        bcc @copy
        cpx #208
        bcs @copy
        ldx $0278
        cpx #136
        bcc @copy
        ldy $027C
        cpy #223
        bcs @copy
        lda #$F0
        sta $0278
        sta $027C
        lda #$02
        sta $4014
        stx $0278
        sty $027C
        rts
@copy:  sta $4014          ; A = $02 from the original NMI
        rts

/* SLPM-65008. Enter at the last call of the Stage 1A BENJO loader.
 * Its 0x330-byte model request is still on the stack. Finish placing
 * BENJO, then reuse its directory and cleared fields for the wheel. */
.set noreorder
.text
.globl wheel_load
wheel_load:
    jal 0x23e9d0
    nop
    lui $16,%hi(params)
    addiu $16,$16,%lo(params)
    sw $0,32($16)
    beqz $2,done
    addiu $17,$17,0x1ac
    ld $8,40($16)
    lw $9,48($16)
    sd $8,0x108($sp)
    sw $9,0x110($sp)
    sw $0,0x30c($sp)
    move $4,$17
    lui $5,0x49
    addiu $5,$5,0x4620
    lui $6,0x30
    addiu $6,$6,-0x3e70
    li $7,1
    jal 0x23d740
    move $8,$sp
    beqz $2,done
    move $9,$2
    move $4,$17
    li $5,0x146
    li $6,300
    move $7,$16
    jal 0x23e9d0
    addiu $8,$16,16
    li $2,5
    sw $2,0x170($17)
    li $2,0x4000
    sw $2,0xa4($17)
    sw $0,0xac($17)
    sw $0,0x78($17)
    sw $17,32($16)
done:
    j 0x2fc534
    nop

/* PAL advances 256 per tick. Use 213, 213, 214 at 60 Hz. */
.globl wheel_tick
wheel_tick:
    lui $2,%hi(params)
    addiu $2,$2,%lo(params)
    lw $3,32($2)
    beqz $3,finish
    lw $4,36($2)
    addiu $4,$4,1
    sltiu $5,$4,3
    bnez $5,rotate
    li $6,214
    move $4,$0
rotate:
    sw $4,36($2)
    lw $2,0xac($3)
    subu $6,$6,$5
    addu $2,$2,$6
    sw $2,0xac($3)
finish:
    j 0x2fbca0
    nop

.data
.balign 16
params:
    .float 460.0,8.1,67.0,0.0
    .short 0,0,0,0,0,0,25,15
    .word 0,0
    .asciz "SUISYA.rh0"

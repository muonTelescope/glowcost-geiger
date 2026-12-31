/* Vector table at 0 (mode 3: absolute addresses, entry 0 is the first instruction run after reset). */
    .section .init, "ax"
    .option norvc
    .global _start
vectors:
    j   _start
    .set n, 1
    .rept 63
    .if n == 12
    .word systick_isr
    .elseif n == 30
    .word i2c_ev_isr
    .elseif n == 31
    .word i2c_er_isr
    .elseif n == 45
    .word usb_isr
    .elseif n == 54
    .word tim3_isr
    .else
    .word fault_isr
    .endif
    .set n, n + 1
    .endr
    .option rvc
_start:
    .option push
    .option norelax
    la  gp, __global_pointer$
    .option pop
    la  sp, _stack
    la  a0, _data_load
    la  a1, _data
    la  a2, _edata
1:  bgeu a1, a2, 2f
    lw  t0, 0(a0)
    sw  t0, 0(a1)
    addi a0, a0, 4
    addi a1, a1, 4
    j   1b
2:  la  a1, _bss
    la  a2, _ebss
3:  bgeu a1, a2, 4f
    sw  zero, 0(a1)
    addi a1, a1, 4
    j   3b
4:  la  t0, vectors
    ori t0, t0, 3
    csrw mtvec, t0
    csrw 0x804, zero            /* no hardware stacking, no nesting: every handler is short and compiled to save its own registers */
    call main
fault_isr:                      /* stop the 400 V drive, then wait for the watchdog */
#ifdef DIAG
    csrr a0, mcause
    csrr a1, mepc
    j   fault_c
#endif
    li  t0, 0x40000040
    sw  zero, 0(t0)
    j   .

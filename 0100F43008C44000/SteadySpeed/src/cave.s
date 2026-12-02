    .text
cave:
    bl      GetSystemTick               // real time, 19.2 MHz (x30 is already saved by this function; x0-x18 are free here)
    adrp    x9, STATE
    add     x9, x9, :lo12:STATE
    ldr     x10, [x9, #16]              // remainder (ticks, signed)
    ldr     x12, [x9, #24]              // tick of the previous frame
    str     x0, [x9, #24]
    sub     x12, x0, x12
    add     x10, x10, x12
    mov     w13, #0x4c00
    movk    w13, #0x1d, lsl #16         // never more than 100 ms owed (loading, hitches are not caught up)
    cmp     x10, x13
    csel    x10, x13, x10, hi
    mov     w11, #0xe200
    movk    w11, #0x4, lsl #16          // 320000 ticks = 1/60 s
    sdiv    x8, x10, x11
    sub     x8, x8, #1                  // table index = whole steps - 1
    cmp     w8, w20
    csel    w8, w20, w8, lt             // at least the configured index (1 = 30 fps)
    mov     w12, #4
    cmp     w8, w12
    csel    w8, w12, w8, gt             // the table has 5 entries
    add     w12, w8, #1
    mul     x12, x12, x11               // ticks this frame advances
    sub     x10, x10, x12
    cmn     x10, x11
    csneg   x10, x10, x11, ge           // remainder not below -1/60 s
    str     x10, [x9, #16]
    ldr     w13, [x9]
    add     w13, w13, #1
    str     w13, [x9]                   // frames (for measurement)
    ldr     x13, [x9, #8]
    add     x13, x13, x12
    str     x13, [x9, #8]               // game time advanced, ticks (for measurement)
    mov     w22, w8
    b       RETURN

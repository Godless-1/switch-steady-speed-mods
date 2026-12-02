// Super Smash Bros. Ultimate 13.0.5 (main build id 21450C647B8C5940...): steady game speed.
// The main loop runs V/60 logic steps per pass (V = "update rate" at main+0x523D004, 60 = normal; the step count for the
// pass is computed at main+0x374A0E8 with an exact accumulator). On an emulator the loop does not pass exactly 60 times a
// second (it skips drawing when the GPU is behind, and it slows down when the emulator is slow), so the game runs fast or slow.
// This routine is hooked at main+0x374A0E8, runs once per pass just before the game reads V, measures the real time per
// pass with nn::os::GetSystemTick (19.2 MHz) and writes V = native rate * measured pass time / (1/60 s).
// Registers: x0/x1 are preserved; x2-x12, x16, x17, x30 and the flags are dead at the hook (a call precedes it on every
// path and the following instructions write before they read).
    .text
    .global cave
cave:
    stp     x0, x1, [sp, #-16]!
    bl      GetSystemTick               // x0 = now
    adrp    x1, STATE
    add     x1, x1, :lo12:STATE
    ldr     w2, [x1, #24]               // diagnostics: calls
    add     w2, w2, #1
    str     w2, [x1, #24]
    ldr     x2, [x1]                    // previous tick
    cbz     x2, first
    sub     x3, x0, x2                  // dt in ticks
    str     x0, [x1]
    mov     w4, #0x8800
    movk    w4, #0x13, lsl #16          // 1280000 = 66.7 ms: longer frames (loading, hitches) count as 4 steps at most
    cmp     x3, x4
    csel    x3, x4, x3, hi
    mov     w10, #0xE200
    movk    w10, #0x4, lsl #16          // 320000 = one 60 Hz frame
    ldr     w5, [x1, #8]                // smoothed frame time
    cmp     w5, #0
    csel    w5, w10, w5, eq
    sub     w6, w3, w5
    asr     w6, w6, #3
    add     w5, w5, w6
    str     w5, [x1, #8]
    adrp    x7, VPAGE
    ldr     w8, [x7, #4]                // current update rate
    ldr     w9, [x1, #12]               // what we wrote last
    cmp     w8, w9
    b.eq    1f
    str     w8, [x1, #16]               // the game changed it: that is the new native rate
    str     wzr, [x1, #20]
1:  ldr     w8, [x1, #16]               // native rate N
    cbz     w8, out
    sub     w11, w5, w10
    cmp     w11, #0
    cneg    w11, w11, lt
    mov     w0, w8
    cmp     w11, #2, lsl #12            // 8192 ticks: within 2.56 % of 60 fps the native rate is left alone
    b.lo    write
    ldr     w11, [x1, #20]              // remainder carried from the last frame (keeps the average exact)
    umaddl  x12, w8, w5, x11            // N * frame time + remainder
    udiv    x0, x12, x10
    msub    x11, x0, x10, x12
    str     w11, [x1, #20]
    cmp     w0, #1
    csinc   w0, w0, wzr, hs
write:
    str     w0, [x1, #12]
    str     w0, [x7, #4]
    ldr     w2, [x1, #28]               // diagnostics: passes handled
    add     w2, w2, #1
    str     w2, [x1, #28]
    b       out
first:
    str     x0, [x1]
out:
    ldp     x0, x1, [sp], #16
    adrp    x8, ORIGPAGE                // the instruction the hook replaced
    b       RETURN

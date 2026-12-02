#!/usr/bin/env python3
"""zaspeed.py -> Pokemon Legends Z-A 2.0.2 patches (main build id B1F12FD919EAE86A...).
The game picks a frame-time index per frame in the function at main+0x1B29660: configured index (1 = 30 fps) or, when its
"dynamic" flag is set, the larger of that and an index from the measured frame time (thresholds 16.7/33.3/50/66.7 ms).
The index selects nanoseconds from the table at main+0x3393E20.
  Measure   : counts calls and sums the chosen table value (state at main+0x617A900: +0 calls u32, +8 ns sum u64). Changes nothing else.
  SteadySpeedCoarse : Measure + always use the measured index (mov w22, w8 at main+0x1B296E4), i.e. the game's own dynamic mode forced on.
State lives in the unused bytes after .bss (0x617A608..0x617B000); the routine in the padding after the code section (0x3163F70..0x3164000)."""
import subprocess, struct, os
BID = 'B1F12FD919EAE86AB8A978317677E64BCE443D1F'; CAVE = 0x3163F80; HOOK = 0x1B29738; STATE = 0x617A900
SRC = '''    .text
cave:
    stp     x10, x11, [sp, #-16]!
    adrp    x8, STATE
    add     x8, x8, :lo12:STATE
    ldr     w9, [x8]
    add     w9, w9, #1
    str     w9, [x8]
    adrp    x10, TABLE
    add     x10, x10, :lo12:TABLE
    ldr     x10, [x10, w20, sxtw #3]
    ldr     x11, [x8, #8]
    add     x11, x11, x10
    str     x11, [x8, #8]
    ldp     x10, x11, [sp], #16
    adrp    x8, ORIG                    // the instruction the hook replaced (adrp x8, #0x6131000)
    b       RETURN
'''
tmp = os.environ.get('TMPDIR', '/tmp') + '/zaspeed'; os.makedirs(tmp, exist_ok=True)
open(tmp + '/c.s', 'w').write(SRC)
subprocess.check_call(['aarch64-linux-gnu-as', '-o', tmp + '/c.o', tmp + '/c.s'])
subprocess.check_call(['aarch64-linux-gnu-ld', '-Ttext=%#x' % CAVE, '-e', '0', '-o', tmp + '/c.elf', tmp + '/c.o', '--defsym=STATE=%#x' % STATE,
                       '--defsym=TABLE=0x3393E20', '--defsym=ORIG=0x6131000', '--defsym=RETURN=%#x' % (HOOK + 4)], stderr=subprocess.DEVNULL)
subprocess.check_call(['aarch64-linux-gnu-objcopy', '-O', 'binary', '-j', '.text', tmp + '/c.elf', tmp + '/c.bin'])
code = open(tmp + '/c.bin', 'rb').read(); assert CAVE + len(code) <= 0x3164000
for name, extra in (('Measure', []), ('SteadySpeedCoarse', ['01B296E4 F603082A // mov w22, w8: always use the index from the measured frame time'])):
    L = ['@nsobid-' + BID, '', f'# Pokemon Legends Z-A [0100F43008C44000] v2.0.2 - {name}', '', '@flag print_values', '@flag offset_shift 0x100', '', '@enabled']
    L.append('%08X %s // b routine (counts frames, sums the frame time the game chose)' % (HOOK, struct.pack('<I', 0x14000000 | (((CAVE - HOOK) // 4) & 0x3FFFFFF)).hex().upper()))
    L += ['%08X %s' % (CAVE + i, code[i:i+4].hex().upper()) for i in range(0, len(code), 4)] + extra + ['@stop', '']
    out = os.path.join(os.path.dirname(os.path.abspath(__file__)), '..', '0100F43008C44000', name, 'exefs'); os.makedirs(out, exist_ok=True)
    open(out + '/za-2.0.2.pchtxt', 'w').write('\n'.join(L)); print(name, len(code) // 4, 'instructions')

# ---- SteadySpeed (exact on average): the game's own index choice replaced by one that carries the remainder ----
# Every frame: acc += real frame time (nn::os::GetSystemTick; the game's own measurement under-reports when the emulator is slow); the frame advances the largest whole number
# of 1/60 s steps that fits (at least the configured index, i.e. 1/30 s; at most 5 steps); acc keeps what is left. Average game
# time therefore equals real time, where the game's own dynamic mode rounds every frame up or down by itself (4.6-10.8 % fast).
CAVE2 = 0x3163F70; HOOK2 = 0x1B296E4
SRC2 = '''    .text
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
'''
open(tmp + '/d.s', 'w').write(SRC2)
subprocess.check_call(['aarch64-linux-gnu-as', '-o', tmp + '/d.o', tmp + '/d.s'])
subprocess.check_call(['aarch64-linux-gnu-ld', '-Ttext=%#x' % CAVE2, '-e', '0', '-o', tmp + '/d.elf', tmp + '/d.o', '--defsym=STATE=%#x' % STATE,
                       '--defsym=RETURN=%#x' % (HOOK2 + 4), '--defsym=GetSystemTick=0x3160900'], stderr=subprocess.DEVNULL)
subprocess.check_call(['aarch64-linux-gnu-objcopy', '-O', 'binary', '-j', '.text', tmp + '/d.elf', tmp + '/d.bin'])
code = open(tmp + '/d.bin', 'rb').read(); assert CAVE2 + len(code) <= 0x3164000, len(code)
L = ['@nsobid-' + BID, '', '# Pokemon Legends Z-A [0100F43008C44000] v2.0.2 - Steady game speed', '', '@flag print_values', '@flag offset_shift 0x100', '', '@enabled']
L.append('%08X %s // b routine (replaces the choice of the frame-time index)' % (HOOK2, struct.pack('<I', 0x14000000 | (((CAVE2 - HOOK2) // 4) & 0x3FFFFFF)).hex().upper()))
L += ['%08X %s' % (CAVE2 + i, code[i:i+4].hex().upper()) for i in range(0, len(code), 4)] + ['@stop', '']
out = os.path.join(os.path.dirname(os.path.abspath(__file__)), '..', '0100F43008C44000', 'SteadySpeed'); os.makedirs(out + '/exefs', exist_ok=True); os.makedirs(out + '/src', exist_ok=True)
open(out + '/exefs/za-2.0.2.pchtxt', 'w').write('\n'.join(L)); open(out + '/src/cave.s', 'w').write(SRC2); print('SteadySpeed', len(code) // 4, 'instructions')

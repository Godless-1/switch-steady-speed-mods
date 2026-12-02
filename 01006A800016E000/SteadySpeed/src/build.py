#!/usr/bin/env python3
"""Builds ../exefs/steady-speed-13.0.5.pchtxt from cave.s. Needs aarch64-linux-gnu-as/ld/objcopy."""
import subprocess, struct, os, sys
here = os.path.dirname(os.path.abspath(__file__)); os.chdir(here)
BID = '21450C647B8C5940ED5B68218EA128FD3C5D597D'
CAVE = 0x39C8480        # zero padding after the code section (code ends at 0x39C8440, page ends at 0x39C9000)
HOOK = 0x374A0E8        # adrp x8, #0x523d000 in the main loop, first instruction of the step-count computation
SYMS = dict(GetSystemTick=0x39C07B0,   # import stub of nn::os::GetSystemTick in main
            STATE=0x52A9800,            # unused zero bytes between the end of .data (0x52A9570) and .bss (0x52AA000)
            VPAGE=0x523D000, ORIGPAGE=0x523D000, RETURN=HOOK + 4)
tmp = os.environ.get('TMPDIR', '/tmp') + '/steady-smash'; os.makedirs(tmp, exist_ok=True)
subprocess.check_call(['aarch64-linux-gnu-as', '-o', tmp + '/cave.o', 'cave.s'])
subprocess.check_call(['aarch64-linux-gnu-ld', '-Ttext=%#x' % CAVE, '-e', 'cave', '-o', tmp + '/cave.elf', tmp + '/cave.o'] +
                      ['--defsym=%s=%#x' % kv for kv in SYMS.items()])
subprocess.check_call(['aarch64-linux-gnu-objcopy', '-O', 'binary', '-j', '.text', tmp + '/cave.elf', tmp + '/cave.bin'])
code = open(tmp + '/cave.bin', 'rb').read(); assert len(code) % 4 == 0 and CAVE + len(code) <= 0x39C9000
off = (CAVE - HOOK) // 4; hook = struct.pack('<I', 0x14000000 | (off & 0x3FFFFFF))
lines = ['@nsobid-' + BID, '', '# Super Smash Bros. Ultimate [01006A800016E000] v13.0.5 - Steady game speed (frame skip from measured time)',
         '', '@flag print_values', '@flag offset_shift 0x100', '', '// hook in the main loop + routine in the padding after the code section', '', '@enabled']
lines.append('%08X %s // b routine' % (HOOK, hook.hex().upper()))
# The game's own catch-up (one extra logic step per pass while its vsync counter says it is behind, main+0x374CBEC..)
# overshoots on an emulator (about 64.6 steps a second instead of 60). Skip it: the measured-time rate above replaces it.
NATIVE = 0x374CBF8      # cbz w8, #0x374cd64  ->  b #0x374cd64
lines.append('%08X %s // b 0x374CD64: no native catch-up step' % (NATIVE, struct.pack('<I', 0x14000000 | ((0x374CD64 - NATIVE) // 4)).hex().upper()))
for i in range(0, len(code), 4): lines.append('%08X %s' % (CAVE + i, code[i:i+4].hex().upper()))
lines += ['@stop', '']
open('../exefs/steady-speed-13.0.5.pchtxt', 'w').write('\n'.join(lines))
print(len(code) // 4, 'instructions; hook', hook.hex())
subprocess.call(['aarch64-linux-gnu-objdump', '-d', tmp + '/cave.elf'], stdout=open(tmp + '/cave.lst', 'w'))

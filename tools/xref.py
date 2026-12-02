#!/usr/bin/env python3
"""xref.py <image.bin> <text_size hex> <target addr hex> [ctx]  -> code sites whose adrp page matches and that then use the low 12 bits (ldr/str/add)."""
import sys, struct
from capstone import Cs, CS_ARCH_ARM64, CS_MODE_ARM
img = open(sys.argv[1], 'rb').read(); tsz = int(sys.argv[2], 16); tgt = int(sys.argv[3], 16); ctx = int(sys.argv[4]) if len(sys.argv) > 4 else 8
page, lo = tgt & ~0xfff, tgt & 0xfff
md = Cs(CS_ARCH_ARM64, CS_MODE_ARM)
words = struct.unpack_from('<%dI' % (tsz//4), img, 0)
hits = []
for i, w in enumerate(words):
    if (w & 0x9f000000) == 0x90000000:
        immlo = (w >> 29) & 3; immhi = (w >> 5) & 0x7ffff
        imm = (immhi << 2) | immlo
        if imm & (1 << 20): imm -= 1 << 21
        pc = i*4
        if ((pc & ~0xfff) + (imm << 12)) == page: hits.append(pc)
print(len(hits), 'adrp hits for page', hex(page))
for pc in hits:
    code = img[pc:pc+4*ctx]; ins = list(md.disasm(code, pc)); rd = ins[0].op_str.split(',')[0]
    use = [x for x in ins[1:] if ('#0x%x' % lo) in x.op_str and (rd in x.op_str or True)]
    if not use and lo: continue
    print('---')
    for x in ins: print(f'  {x.address:08x}: {x.mnemonic} {x.op_str}')

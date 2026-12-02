#!/usr/bin/env python3
"""disasm.py <image.bin> <start hex> <count>"""
import sys
from capstone import Cs, CS_ARCH_ARM64, CS_MODE_ARM
img=open(sys.argv[1],'rb').read(); a=int(sys.argv[2],16); n=int(sys.argv[3])
md=Cs(CS_ARCH_ARM64,CS_MODE_ARM); md.skipdata=True
for x in md.disasm(img[a:a+4*n],a): print(f'{x.address:08x}: {x.mnemonic} {x.op_str}')

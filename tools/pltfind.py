#!/usr/bin/env python3
"""pltfind.py <image.bin> <text size hex> <symbol substring> -> import stub address(es) in the module for that symbol"""
import sys, struct, numpy as np
sys.path.insert(0, __import__('os').path.dirname(__file__))
from relocs import parse
img = open(sys.argv[1], 'rb').read(); tsz = int(sys.argv[2], 16) & ~3; want = sys.argv[3]
_, d = parse(img); jr, jsz, sym, strt = d[0x17], d[0x2], d[6], d[5]
w = np.frombuffer(img[:tsz], dtype='<u4').astype(np.int64); pc = np.arange(len(w)) * 4
for i in range(jsz // 24):
    off, info, add = struct.unpack_from('<QQq', img, jr + i*24)
    name = struct.unpack_from('<I', img, sym + (info >> 32)*24)[0]
    s = img[strt+name:img.index(b'\0', strt+name)].decode()
    if want not in s: continue
    ldr = 0xf9400211 | (((off & 0xfff) // 8) << 10); stub = None
    for k in np.where(w == ldr)[0]:
        x = int(w[k-1])
        if (x & 0x9f00001f) == 0x90000010:
            imm = (((x >> 5) & 0x7ffff) << 2) | ((x >> 29) & 3)
            if imm & (1 << 20): imm -= 1 << 21
            if ((int(pc[k-1]) & ~0xfff) + (imm << 12)) == (off & ~0xfff): stub = int(pc[k-1])
    print(s, 'got', hex(off), 'stub', hex(stub) if stub is not None else None)

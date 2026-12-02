#!/usr/bin/env python3
"""relocs.py <image.bin> [lo hex hi hex]  -> RELATIVE relocation slots whose target lies in [lo,hi); with no range: prints the count and the dynamic tags"""
import sys, struct
def parse(img):
    mod = struct.unpack_from('<I', img, 4)[0]
    assert img[mod:mod+4] == b'MOD0'
    dyn = mod + struct.unpack_from('<i', img, mod+4)[0]
    d = {}
    while True:
        tag, val = struct.unpack_from('<qQ', img, dyn); dyn += 16
        if tag == 0: break
        d[tag] = val
    out = []
    if 7 in d:  # DT_RELA
        n = d[8] // 24
        for i in range(n):
            off, info, add = struct.unpack_from('<QQq', img, d[7] + i*24)
            if info & 0xffffffff == 0x403: out.append((off, add))
    return out, d
if __name__ == '__main__':
    img = open(sys.argv[1], 'rb').read(); rel, d = parse(img)
    print(len(rel), 'relative relocs; dyn tags', {hex(k): hex(v) for k, v in d.items()})
    if len(sys.argv) > 3:
        lo, hi = int(sys.argv[2], 16), int(sys.argv[3], 16)
        for off, add in rel:
            if lo <= add < hi: print(f'slot {off:08x} -> {add:08x}')

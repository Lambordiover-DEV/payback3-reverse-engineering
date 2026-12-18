#!/usr/bin/env python3
"""
PBL4 Index Parser for Payback 3 Loading.pack
Parses the shader index to get individual shader sizes for LZA decompression.
"""

import struct
import sys
from typing import List, Tuple


def parse_pbl4(data: bytes) -> List[Tuple[str, int, int]]:
    """
    Parse PBL4 format.
    Returns list of (name, offset, size) entries.
    """
    if data[:4] != b'PBL4':
        raise ValueError("Not a PBL4 file")

    # Header at 0x00-0x5c (96 bytes)
    # 0x04: 0x6020 (string table offset? or count?)
    # 0x08: 0x42505af2 (magic 'ZPB' + 0xf2)
    # 0x0c: 0x00014c53 (version 'SL' + 1)
    # 0x10-0x5c: 20 entries of 4 bytes each (big-endian sizes)

    entries = []

    # Parse the 20 size entries at 0x10-0x5c (big-endian uint32)
    sizes = []
    for i in range(0x10, 0x5c + 1, 4):
        if i + 4 <= len(data):
            size = struct.unpack('>I', data[i:i+4])[0]
            if size > 0:
                sizes.append(size)

    print(f"Found {len(sizes)} size entries in header")
    print(f"Sizes: {sizes}")
    print(f"Sum: {sum(sizes)}")

    # String table starts around 0x60
    # Names are embedded in binary data (SPIR-V reflection)
    # Only clear name: GlyphMaskSet_vert.spv at 0x5e

    # For now, return placeholder entries with sizes
    # Real implementation needs full PBL4 format spec
    offset = 0
    for i, size in enumerate(sizes):
        name = f"shader_{i:03d}"
        if i == 0:
            name = "GlyphMaskSet_vert.spv"
        entries.append((name, offset, size))
        offset += size

    return entries


def main():
    if len(sys.argv) < 2:
        print("Usage: python 45_parse_pbl4.py <Loading.pack>")
        return

    with open(sys.argv[1], 'rb') as f:
        data = f.read()

    entries = parse_pbl4(data)

    print(f"\nParsed {len(entries)} shader entries:")
    for name, offset, size in entries:
        print(f"  {name}: offset=0x{offset:x} ({offset}), size=0x{size:x} ({size})")


if __name__ == '__main__':
    main()
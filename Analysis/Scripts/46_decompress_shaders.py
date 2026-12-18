#!/usr/bin/env python3
"""
Decompress individual shaders from Shaders.pack using PBL4 index sizes.
"""

import struct
import sys
import os
from typing import List, Tuple

# Import LZA decompressor
sys.path.insert(0, os.path.dirname(__file__))
import importlib.util
spec = importlib.util.spec_from_file_location("lza", os.path.join(os.path.dirname(__file__), "44_lza_decompressor.py"))
lza_module = importlib.util.module_from_spec(spec)
spec.loader.exec_module(lza_module)
extract_tables_from_binary = lza_module.extract_tables_from_binary
lza_decompress = lza_module.lza_decompress


def parse_pbl4_sizes(data: bytes) -> List[int]:
    """Extract shader sizes from PBL4 header (big-endian uint32 at 0x10-0x5c)."""
    if data[:4] != b'PBL4':
        raise ValueError("Not a PBL4 file")

    sizes = []
    for i in range(0x10, 0x5c + 1, 4):
        if i + 4 <= len(data):
            size = struct.unpack('>I', data[i:i+4])[0]
            if size > 0:
                sizes.append(size)
    return sizes


def decompress_shaders(lib_path: str, shaders_pack_path: str, loading_pack_path: str, output_dir: str):
    """Decompress all shaders using PBL4 sizes."""
    os.makedirs(output_dir, exist_ok=True)

    # Load tables
    print("Extracting tables from libpayback3.so...")
    main_table, prob_table1, prob_table2, sub_tables = extract_tables_from_binary(lib_path)

    # Load PBL4 sizes
    with open(loading_pack_path, 'rb') as f:
        loading_data = f.read()
    sizes = parse_pbl4_sizes(loading_data)
    print(f"Found {len(sizes)} shader sizes: {sizes}")
    print(f"Total size: {sum(sizes)}")

    # Load Shaders.pack
    with open(shaders_pack_path, 'rb') as f:
        shaders_data = f.read()
    print(f"Shaders.pack size: {len(shaders_data)}")

    # Decompress each shader
    offset = 0
    for i, size in enumerate(sizes):
        if offset >= len(shaders_data):
            print(f"  Shader {i}: OFFSET PAST END")
            break

        chunk = shaders_data[offset:offset + size]
        if len(chunk) < size:
            print(f"  Shader {i}: TRUNCATED (got {len(chunk)}, expected {size})")
            break

        try:
            decompressed = lza_decompress(chunk, size * 4,  # Assume 4x expansion
                                          main_table, prob_table1, prob_table2, sub_tables)
            # Trim to actual output
            # Find last non-zero or use heuristic
            out_path = os.path.join(output_dir, f"shader_{i:03d}.bin")
            with open(out_path, 'wb') as f:
                f.write(decompressed)
            print(f"  Shader {i}: offset=0x{offset:x}, compressed={size}, decompressed={len(decompressed)} -> {out_path}")
        except Exception as e:
            print(f"  Shader {i}: FAILED - {e}")

        offset += size


def main():
    if len(sys.argv) < 5:
        print("Usage: python 46_decompress_shaders.py <libpayback3.so> <Shaders.pack> <Loading.pack> <output_dir>")
        return

    lib_path = sys.argv[1]
    shaders_pack_path = sys.argv[2]
    loading_pack_path = sys.argv[3]
    output_dir = sys.argv[4]

    decompress_shaders(lib_path, shaders_pack_path, loading_pack_path, output_dir)


if __name__ == '__main__':
    main()
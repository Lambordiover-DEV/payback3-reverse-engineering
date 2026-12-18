#!/usr/bin/env python3
"""
LZA Compression Analysis - Payback 3 Android

Analyzes the LZA compressed format used in:
- Shaders.pack (Shaders_SPIRV/)
- MipHints_android.dat
- MipGen_android.dat
- Loading.pack

Decompression function in libpayback3.so: LzaDec_DecodeReal_3
"""

import struct
import os
from pathlib import Path

# File paths
RAW_ASSETS = Path(r"C:\Users\Lambordiover\Downloads\platform-tools-latest-windows\platform-tools\Payback3_Extraction\RawAssets")

FILES = {
    "Shaders.pack": RAW_ASSETS / "Shaders_SPIRV" / "Shaders.pack",
    "MipHints_android.dat": RAW_ASSETS / "Data" / "Additional" / "MipHints_android.dat",
    "MipGen_android.dat": RAW_ASSETS / "Data" / "Additional" / "MipGen_android.dat",
    "Loading.pack": RAW_ASSETS / "Shaders_SPIRV" / "Loading.pack",
}

def analyze_file(name, path):
    if not path.exists():
        print(f"{name}: NOT FOUND at {path}")
        return

    with open(path, 'rb') as f:
        data = f.read()

    print(f"\n{'='*60}")
    print(f"{name}: {len(data):,} bytes")
    print(f"{'='*60}")
    print(f"First 64 bytes: {data[:64].hex()}")
    print(f"First 64 bytes (hex):")
    for i in range(0, min(64, len(data)), 16):
        chunk = data[i:i+16]
        print(f"  {i:04x}: {chunk.hex()}")

    # Try to parse header
    if len(data) >= 16:
        vals = struct.unpack('<IIII', data[:16])
        print(f"\nFirst 4 uint32 (LE): {vals}")
        vals_be = struct.unpack('>IIII', data[:16])
        print(f"First 4 uint32 (BE): {vals_be}")

    # Check for known magic
    magic = data[:4]
    print(f"\nMagic: {magic} = {magic.decode('ascii', errors='ignore')}")

    # Entropy check
    from collections import Counter
    import math
    counts = Counter(data)
    entropy = -sum((c/len(data)) * math.log2(c/len(data)) for c in counts.values())
    print(f"Entropy: {entropy:.2f}/8.00")

    # Look for LZ4/LZMA signatures
    if b'LZ4' in data[:100]:
        print("Contains 'LZ4' signature")
    if data[:4] == b'\x04\x22\x4d\x18':  # LZ4 frame magic
        print("LZ4 frame magic found")
    if data[:6] == b']\x00\x00\x80\x00\xf0':  # Shaders.pack pattern
        print("Shaders.pack header pattern")

    return data

def main():
    print("LZA Compression Analysis")
    print("=" * 60)

    all_data = {}
    for name, path in FILES.items():
        all_data[name] = analyze_file(name, path)

    # Compare headers
    print("\n" + "="*60)
    print("HEADER COMPARISON")
    print("="*60)

    for name, data in all_data.items():
        if data and len(data) >= 16:
            hdr = data[:16].hex()
            print(f"{name:30s}: {hdr}")

    # Check Shaders.pack specifically
    if "Shaders.pack" in all_data:
        data = all_data["Shaders.pack"]
        print("\n" + "="*60)
        print("SHADERS.PACK DEEP ANALYSIS")
        print("="*60)

        # Header structure hypothesis:
        # uint32: flags | compressed_size (high bit = flag)
        # uint32: uncompressed_size
        # uint32: reserved/checksum
        # uint32: version/format

        comp_size_flag = struct.unpack('<I', data[0:4])[0]
        uncompressed = struct.unpack('<I', data[4:8])[0]
        reserved = struct.unpack('<I', data[8:12])[0]
        version = struct.unpack('<I', data[12:16])[0]

        print(f"Word 0: {comp_size_flag:#010x} = {comp_size_flag}")
        print(f"  Flag (bit 31): {(comp_size_flag >> 31) & 1}")
        print(f"  CompSize: {comp_size_flag & 0x7FFFFFFF:#x} = {comp_size_flag & 0x7FFFFFFF}")
        print(f"Word 1 (UncompSize): {uncompressed:#010x} = {uncompressed}")
        print(f"Word 2: {reserved:#010x} = {reserved}")
        print(f"Word 3: {version:#010x} = {version}")

        actual_comp = len(data) - 16
        print(f"\nActual compressed data size: {actual_comp:#x} = {actual_comp}")
        print(f"Header comp_size: {comp_size_flag & 0x7FFFFFFF:#x}")
        print(f"Match: {actual_comp == (comp_size_flag & 0x7FFFFFFF)}")

        # Try decompress from offset 16
        comp_data = data[16:]
        print(f"\nCompressed data (first 32): {comp_data[:32].hex()}")

        # Check for LZ4 block header
        if len(comp_data) >= 4:
            block_size = struct.unpack('<I', comp_data[:4])[0]
            print(f"First 4 bytes of comp_data as size: {block_size:#x} = {block_size}")

        # Look for repeated patterns (dictionary)
        print("\nChecking for dictionary/patterns...")
        # LZ4 typically has literals + match sequences
        # Look for 0x00 0x00 0x00 0x00 (common in LZ4)
        nulls = data[16:].find(b'\x00\x00\x00\x00')
        print(f"First 4-byte null at offset 16+{nulls} = {16+nulls}")

    print("\n" + "="*60)
    print("LIBPAYBACK3.SO SYMBOLS (from strings)")
    print("="*60)
    print("""
Key decompression symbols found in libpayback3.so:
  LzaDec_DecodeReal_3     - LZA decompress (custom LZ4 variant)
  LzmaDec_DecodeReal_3    - LZMA decompress

Related functions:
  AGAPI_BuildShaders_Init()  - Loads Shaders.pack
  _MipGenRegister()          - Loads MipHints_android.dat
  MipEncode / MipChain       - Mipmap generation

LZA is likely a custom LZ4 variant (LZ4 Accelerated?).
Standard LZ4 frame/block decompression fails on these files.
""")

if __name__ == "__main__":
    main()
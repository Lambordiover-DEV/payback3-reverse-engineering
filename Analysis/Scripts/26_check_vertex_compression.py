#!/usr/bin/env python3
"""
Check if vertex data is compressed
"""

import zlib
import lzma
import struct
from pathlib import Path

DATA_DIR = Path(r"C:\Users\Lambordiover\Downloads\platform-tools-latest-windows\platform-tools\Payback3_Extraction\APK_Contents\base\assets\Data\Additional")

def check_compression(filepath, data_offset, expected_uncompressed_size):
    """Try to decompress vertex data"""
    with open(filepath, 'rb') as f:
        f.seek(data_offset)
        data = f.read()

    print(f"\n{filepath.name}:")
    print(f"  Compressed size: {len(data)}")
    print(f"  Expected uncompressed: {expected_uncompressed_size}")
    print(f"  First 16 bytes: {data[:16].hex()}")

    # Check for zlib header (0x78 0x9C, 0x78 0x01, 0x78 0xDA)
    if data[:2] in [b'\x78\x9c', b'\x78\x01', b'\x78\xda']:
        print(f"  Found zlib header")
        try:
            decompressed = zlib.decompress(data)
            print(f"  Decompressed size: {len(decompressed)}")
            print(f"  Match expected? {len(decompressed) == expected_uncompressed_size}")
            print(f"  First 64 bytes: {decompressed[:64].hex()}")
            return decompressed
        except Exception as e:
            print(f"  zlib decompress failed: {e}")

    # Check for raw deflate (no header)
    try:
        decompressed = zlib.decompress(data, -zlib.MAX_WBITS)
        print(f"  Raw deflate decompressed size: {len(decompressed)}")
        print(f"  Match expected? {len(decompressed) == expected_uncompressed_size}")
        return decompressed
    except:
        pass

    # Check for lzma
    if data[:6] == b'\x5d\x00\x00\x80\x00\x00':  # LZMA header
        print(f"  Found LZMA header")
        try:
            decompressed = lzma.decompress(data)
            print(f"  Decompressed size: {len(decompressed)}")
            return decompressed
        except Exception as e:
            print(f"  LZMA decompress failed: {e}")

    # Try lzma raw
    try:
        decompressed = lzma.decompress(data, format=lzma.FORMAT_RAW, filters=[{"id": lzma.FILTER_LZMA1}])
        print(f"  Raw LZMA decompressed size: {len(decompressed)}")
        return decompressed
    except:
        pass

    print(f"  No known compression detected")
    return None

def main():
    print("Checking vertex data compression...")

    # ObjSkinnedVertData: stride=360 bits=45 bytes, verts=292834 -> expected 13,177,530 bytes
    check_compression(DATA_DIR / "ObjSkinnedVertData.dat", 48, 292834 * 45)

    # VehicleVertData: stride=3257 bits=407.125 bytes, verts=3772281 -> expected ~1.5GB (impossible)
    # So stride is not bits. Let's check if data is compressed to 8.9MB
    check_compression(DATA_DIR / "VehicleVertData.dat", 32, 3772281 * 32)  # guess 32 bytes/vert

    # EnvVertData
    check_compression(DATA_DIR / "EnvVertData.dat", 32, 4914717 * 32)

if __name__ == '__main__':
    main()
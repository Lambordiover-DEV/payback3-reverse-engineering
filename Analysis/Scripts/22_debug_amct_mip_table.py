#!/usr/bin/env python3
"""
Debug AMCT mipmap offset table in detail
"""

import struct
from pathlib import Path

ASSETS_DIR = Path(r"C:\Users\Lambordiover\Downloads\platform-tools-latest-windows\platform-tools\Payback3_Extraction\APK_Contents\base\assets")

def parse_amct_header(data):
    """Parse AMCT header and return metadata"""
    if len(data) < 32:
        return None

    magic = struct.unpack('<I', data[0:4])[0]
    print(f"  Magic: 0x{magic:08X} ({'AMCT' if magic == 0x414D4354 else 'TCMA' if magic == 0x414D4354 else 'UNKNOWN'})")

    version = struct.unpack('<H', data[4:6])[0]
    print(f"  Version: {version}")

    # Print first 64 bytes as hex
    print(f"  Header bytes (0-63): {data[:64].hex()}")

    width = struct.unpack('<H', data[0x10:0x12])[0]
    height = struct.unpack('<H', data[0x12:0x14])[0]
    field_14 = struct.unpack('<I', data[0x14:0x18])[0]
    format_val = struct.unpack('<I', data[0x18:0x1C])[0]
    field_1C = struct.unpack('<I', data[0x1C:0x20])[0]

    table_entries = field_14 & 0xFFFF
    field_14_hi = (field_14 >> 16) & 0xFFFF

    print(f"  Width: {width}, Height: {height}")
    print(f"  field_14: 0x{field_14:08X} (lo={table_entries}, hi={field_14_hi})")
    print(f"  Format: 0x{format_val:08X}")
    print(f"  field_1C: 0x{field_1C:08X}")
    print(f"  Table entries: {table_entries}")

    # Mipmap offset table starts at offset 0x20, each entry is uint16
    table_offset = 0x20
    table_size = table_entries * 2
    data_start = table_offset + table_size

    print(f"  Table offset: 0x{table_offset:X}, size: {table_size}, data starts at: 0x{data_start:X}")
    print(f"  Total file size: {len(data)}")

    # Parse mipmap offset table
    mip_offsets = []
    if table_entries > 0 and len(data) >= table_offset + table_size:
        mip_offsets = list(struct.unpack(f'<{table_entries}H', data[table_offset:table_offset + table_size]))
        print(f"  Mip offsets (first 20): {mip_offsets[:20]}")
        if len(mip_offsets) > 20:
            print(f"  Mip offsets (last 10): {mip_offsets[-10:]}")
    else:
        print(f"  WARNING: Table entries={table_entries} but file too small or no entries")

    # The actual texture data starts after the table
    texture_data = data[data_start:]
    print(f"  Texture data size: {len(texture_data)}")

    return {
        'width': width,
        'height': height,
        'format': format_val,
        'version': version,
        'field_14_lo': table_entries,
        'field_14_hi': field_14_hi,
        'field_1C': field_1C,
        'table_entries': table_entries,
        'mip_offsets': mip_offsets,
        'data_start': data_start,
        'texture_data': texture_data,
        'total_size': len(data)
    }

def main():
    # Test with a few files
    test_files = [
        "Caustics000.amct",
        "Detail000.amct",
        "TexGroupNoWrap000.amct",
        "TexGroupWrap000.amct",
        "FE_000.amct",
        "ObjCharacterFemaleBody_000.amct",
        "Sample000.amct",
    ]

    # Also get all AMCT files
    all_files = list(ASSETS_DIR.rglob("*.amct"))
    print(f"Total AMCT files: {len(all_files)}")

    for fname in test_files:
        # Find the file
        found = list(ASSETS_DIR.rglob(fname))
        if not found:
            print(f"\n{fname}: NOT FOUND")
            continue

        filepath = found[0]
        print(f"\n{'='*60}")
        print(f"{fname} ({filepath})")
        print(f"{'='*60}")

        with open(filepath, 'rb') as f:
            data = f.read()

        parse_amct_header(data)

    # Now scan a few more from the actual files found
    print("\n\n=== ADDITIONAL FILES FROM ACTUAL LIST ===")
    for filepath in all_files[:10]:
        print(f"\n{'='*60}")
        print(f"{filepath.name} ({filepath})")
        print(f"{'='*60}")

        with open(filepath, 'rb') as f:
            data = f.read()

        parse_amct_header(data)

if __name__ == '__main__':
    main()
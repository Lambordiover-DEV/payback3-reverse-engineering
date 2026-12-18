#!/usr/bin/env python3
"""
Debug AMCT raw bytes around mipmap table
"""

import struct
from pathlib import Path

ASSETS_DIR = Path(r"C:\Users\Lambordiover\Downloads\platform-tools-latest-windows\platform-tools\Payback3_Extraction\APK_Contents\base\assets")

def debug_file(filepath):
    with open(filepath, 'rb') as f:
        data = f.read()

    print(f"\n{'='*60}")
    print(f"{filepath.name}")
    print(f"{'='*60}")
    print(f"File size: {len(data)}")

    # Print full header (first 128 bytes) with offsets
    print(f"\nFull header (0-127):")
    for i in range(0, min(128, len(data)), 16):
        chunk = data[i:i+16]
        hex_str = ' '.join(f'{b:02X}' for b in chunk)
        ascii_str = ''.join(chr(b) if 32 <= b < 127 else '.' for b in chunk)
        print(f"  0x{i:04X}: {hex_str:<48} {ascii_str}")

    # Parse key fields
    magic = struct.unpack('<I', data[0:4])[0]
    version = struct.unpack('<H', data[4:6])[0]
    width = struct.unpack('<H', data[0x10:0x12])[0]
    height = struct.unpack('<H', data[0x12:0x14])[0]
    field_14 = struct.unpack('<I', data[0x14:0x18])[0]
    format_val = struct.unpack('<I', data[0x18:0x1C])[0]
    field_1C = struct.unpack('<I', data[0x1C:0x20])[0]

    table_entries = field_14 & 0xFFFF
    field_14_hi = (field_14 >> 16) & 0xFFFF

    print(f"\nParsed:")
    print(f"  Magic: 0x{magic:08X}")
    print(f"  Version: {version}")
    print(f"  Width: {width}, Height: {height}")
    print(f"  field_14: 0x{field_14:08X} (lo={table_entries}, hi={field_14_hi})")
    print(f"  Format: 0x{format_val:08X}")
    print(f"  field_1C: 0x{field_1C:08X}")

    # Look at table area in detail
    table_offset = 0x20
    table_size = table_entries * 2
    data_start = table_offset + table_size

    print(f"\nTable at 0x{table_offset:X}, {table_entries} entries, {table_size} bytes")
    print(f"Data starts at 0x{data_start:X}")

    # Show table bytes
    table_data = data[table_offset:table_offset + table_size]
    print(f"\nTable bytes ({len(table_data)} bytes):")
    for i in range(0, len(table_data), 16):
        chunk = table_data[i:i+16]
        hex_str = ' '.join(f'{b:02X}' for b in chunk)
        # Also show as uint16 LE
        uint16_vals = []
        for j in range(0, len(chunk), 2):
            if j+1 < len(chunk):
                val = chunk[j] | (chunk[j+1] << 8)
                uint16_vals.append(f'{val:5d} (0x{val:04X})')
        print(f"  0x{table_offset+i:04X}: {hex_str:<48} | {', '.join(uint16_vals)}")

    # Show first few bytes of texture data
    texture_data = data[data_start:]
    print(f"\nTexture data starts at 0x{data_start:X}, size: {len(texture_data)}")
    print(f"First 32 bytes of texture data:")
    chunk = texture_data[:32]
    hex_str = ' '.join(f'{b:02X}' for b in chunk)
    print(f"  {hex_str}")

    # Try to see if the "offsets" might be something else
    # Check if they could be block indices
    if table_entries > 0:
        offsets = list(struct.unpack(f'<{table_entries}H', table_data))
        print(f"\nFirst 10 offsets as uint16: {offsets[:10]}")
        print(f"Max offset: {max(offsets)}, Min offset: {min(offsets)}")
        print(f"Texture data size: {len(texture_data)}")

        # Are they sorted?
        print(f"Sorted? {offsets == sorted(offsets)}")

        # Could they be block offsets? For ASTC 10x8, block = 16 bytes
        block_offsets = [o * 16 for o in offsets]
        print(f"As block offsets (x16), max: {max(block_offsets)}, data size: {len(texture_data)}")

        # Could the table be at a different location?
        # Check if there's another table later in the file

def main():
    # Test with Caustics000
    filepath = ASSETS_DIR / "Data" / "Additional" / "Caustics000.amct"
    debug_file(filepath)

    # Also check a TexGroup file
    print("\n\n" + "="*60)
    print("LOOKING FOR TEXGROUP FILES")
    print("="*60)
    for f in ASSETS_DIR.rglob("*TexGroup*.amct"):
        debug_file(f)
        break

    # And a Sample file
    print("\n\n" + "="*60)
    print("LOOKING FOR SAMPLE FILES")
    print("="*60)
    for f in ASSETS_DIR.rglob("Sample*.amct"):
        debug_file(f)
        break

if __name__ == '__main__':
    main()
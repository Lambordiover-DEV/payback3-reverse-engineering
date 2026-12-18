#!/usr/bin/env python3
"""
Debug AMCT mipmap table structure
"""
import struct
from pathlib import Path

# Test files
SMALL_FILE = Path(r"C:\Users\Lambordiover\Downloads\platform-tools-latest-windows\platform-tools\Payback3_Extraction\APK_Contents\base\assets\Data\Additional\TexGroupDistantWrapDiffuse_0.amct")
LARGE_FILE = Path(r"C:\Users\Lambordiover\Downloads\platform-tools-latest-windows\platform-tools\Payback3_Extraction\APK_Contents\base\assets\Data\Additional\TexGroupWrapDiffuse_0.amct")

def analyze_file(path, name):
    with open(path, 'rb') as f:
        data = f.read()

    print(f"\n{'='*60}")
    print(f"{name}: {path.name}")
    print(f"File size: {len(data)} bytes")
    print(f"{'='*60}")

    # Parse header
    magic = data[:4]
    print(f"Magic: {magic}")

    unk1 = struct.unpack('<I', data[4:8])[0]
    file_size_minus = struct.unpack('<I', data[8:12])[0]
    ver_fmt = struct.unpack('<H', data[12:14])[0]
    unk2 = struct.unpack('<H', data[14:16])[0]
    width = struct.unpack('<H', data[16:18])[0]
    height = struct.unpack('<H', data[18:20])[0]
    field_14 = struct.unpack('<I', data[20:24])[0]
    fmt = struct.unpack('<I', data[24:28])[0]
    data_offset = struct.unpack('<I', data[28:32])[0]

    print(f"unk1: {unk1} (0x{unk1:X})")
    print(f"file_size_minus: {file_size_minus} (0x{file_size_minus:X})")
    print(f"ver_fmt: 0x{ver_fmt:04X}")
    print(f"unk2: 0x{unk2:04X}")
    print(f"width: {width}")
    print(f"height: {height}")
    print(f"field_14 (mip_count?): {field_14} (0x{field_14:X})")
    print(f"format: 0x{fmt:08X}")
    print(f"data_offset: {data_offset} (0x{data_offset:X})")
    print(f"Actual data size: {len(data) - 32}")

    # Check if field_14 as uint16 + uint16
    field_14_lo = struct.unpack('<H', data[20:22])[0]
    field_14_hi = struct.unpack('<H', data[22:24])[0]
    print(f"field_14 as two uint16: lo=0x{field_14_lo:04X} ({field_14_lo}), hi=0x{field_14_hi:04X} ({field_14_hi})")

    # Dump header + table area
    print(f"\nFull header (0x00-0x80):")
    for i in range(0, min(128, len(data)), 16):
        chunk = data[i:i+16]
        hex_str = ' '.join(f'{b:02X}' for b in chunk)
        print(f"  {i:04X}: {hex_str}")

    # Try to parse mipmap table at offset 0x20
    # Hypothesis: field_14_lo = number of 16-bit entries
    num_entries = field_14_lo
    print(f"\nTrying mipmap table with {num_entries} uint16 entries at offset 0x20:")
    table_start = 32
    table_end = table_start + num_entries * 2
    if table_end <= len(data):
        table_data = data[table_start:table_end]
        entries = struct.unpack(f'<{num_entries}H', table_data)
        print(f"  First 20 entries: {entries[:20]}")
        print(f"  Sum of entries: {sum(entries)}")
        print(f"  Sum * 16 (bytes): {sum(entries) * 16}")
        print(f"  Actual data after table: {len(data) - table_end}")

        # Check if data after table matches expected
        expected_data_size = file_size_minus
        actual_data_size = len(data) - table_end
        print(f"  Expected data size (file_size_minus): {expected_data_size}")
        print(f"  Actual data size after table: {actual_data_size}")

        # Show first few bytes of actual data
        if table_end < len(data):
            sample = data[table_end:table_end+32]
            print(f"  Data at table_end: {' '.join(f'{b:02X}' for b in sample)}")
    else:
        print(f"  Table would exceed file (need {table_end}, have {len(data)})")

    # Also try field_14 as number of 32-bit entries
    num_entries32 = field_14
    print(f"\nTrying mipmap table with {num_entries32} uint32 entries at offset 0x20:")
    table_end32 = table_start + num_entries32 * 4
    if table_end32 <= len(data):
        table_data = data[table_start:table_end32]
        entries = struct.unpack(f'<{num_entries32}I', table_data)
        print(f"  First 10 entries: {entries[:10]}")
        print(f"  Sum: {sum(entries)}")
    else:
        print(f"  Table would exceed file")

analyze_file(SMALL_FILE, "SMALL TEXTURE")
analyze_file(LARGE_FILE, "LARGE TEXTURE")

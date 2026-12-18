#!/usr/bin/env python3
"""
Scan all AMCT files to understand field_14 and table structure
"""
import struct
from pathlib import Path

AMCT_DIR = Path(r"C:\Users\Lambordiover\Downloads\platform-tools-latest-windows\platform-tools\Payback3_Extraction\APK_Contents\base\assets\Data\Additional")

results = []

for amct_file in sorted(AMCT_DIR.glob('*.amct')):
    with open(amct_file, 'rb') as f:
        data = f.read()

    if len(data) < 32 or data[:4] != b'TCMA':
        continue

    unk1 = struct.unpack('<I', data[4:8])[0]
    file_size_minus = struct.unpack('<I', data[8:12])[0]
    ver_fmt = struct.unpack('<H', data[12:14])[0]
    unk2 = struct.unpack('<H', data[14:16])[0]
    width = struct.unpack('<H', data[16:18])[0]
    height = struct.unpack('<H', data[18:20])[0]
    field_14 = struct.unpack('<I', data[20:24])[0]
    fmt = struct.unpack('<I', data[24:28])[0]
    data_offset = struct.unpack('<I', data[28:32])[0]

    field_14_lo = struct.unpack('<H', data[20:22])[0]
    field_14_hi = struct.unpack('<H', data[22:24])[0]

    # Calculate table size and data start
    table_entries = field_14_lo
    table_size = table_entries * 2
    header_table_size = 32 + table_size
    data_start = header_table_size
    actual_data_size = len(data) - data_start

    # Read first few table entries
    table_data = data[32:32+min(10*2, table_size)]
    first_entries = struct.unpack(f'<{min(10, table_entries)}H', table_data)

    results.append({
        'file': amct_file.name,
        'size': len(data),
        'width': width,
        'height': height,
        'field_14': field_14,
        'field_14_lo': field_14_lo,
        'field_14_hi': field_14_hi,
        'format': fmt,
        'data_offset': data_offset,
        'file_size_minus': file_size_minus,
        'table_entries': table_entries,
        'table_size': table_size,
        'data_start': data_start,
        'actual_data_size': actual_data_size,
        'first_entries': first_entries,
    })

# Group by format
from collections import defaultdict
fmt_groups = defaultdict(list)
for r in results:
    fmt_groups[r['format']].append(r)

print(f"Total files: {len(results)}")
print(f"Unique formats: {len(fmt_groups)}")
print()

for fmt, files in sorted(fmt_groups.items(), key=lambda x: -len(x[1])):
    print(f"Format 0x{fmt:08X} ({len(files)} files):")
    for f in files[:5]:
        print(f"  {f['file']}: {f['width']}x{f['height']}, field_14_lo={f['field_14_lo']}, table_entries={f['table_entries']}, data={f['actual_data_size']}, first_entries={f['first_entries'][:5]}")
    print()

# Check correlation between dimensions and table_entries
print("Dimension vs table_entries analysis:")
for r in results:
    max_dim = max(r['width'], r['height'])
    min_dim = min(r['width'], r['height'])
    # Expected mip levels
    import math
    expected_mips = int(math.log2(max_dim)) + 1 if max_dim > 0 else 0
    print(f"  {r['file']}: {r['width']}x{r['height']} -> expected_mips={expected_mips}, table_entries={r['table_entries']}, ratio={r['table_entries']/expected_mips if expected_mips else 'inf':.1f}")

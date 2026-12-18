#!/usr/bin/env python3
"""
Proper AMCT Mipmap Extraction
Parses the mipmap offset table (uint16 entries at offset 0x20, count in field_14_lo at offset 0x14)
to split concatenated mip chain data into individual mip levels for ASTC decompression.
"""

import os
import struct
import subprocess
import sys
from pathlib import Path

# Add parent directory to path for imports
sys.path.insert(0, str(Path(__file__).parent.parent))

ASSETS_DIR = Path(r"C:\Users\Lambordiover\Downloads\platform-tools-latest-windows\platform-tools\Payback3_Extraction\APK_Contents\base\assets")
OUTPUT_DIR = Path(r"C:\Users\Lambordiover\Downloads\platform-tools-latest-windows\platform-tools\Payback3_Extraction\Extracted\AMCT_Mips")
ASTCENC = r"C:\Users\Lambordiover\Downloads\astcenc\astcenc.exe"

OUTPUT_DIR.mkdir(parents=True, exist_ok=True)

# Format to block size mapping (from previous analysis)
FORMAT_BLOCK_SIZE = {
    0x00200001: (4, 4),   # ASTC_4x4 - Sample files
    0x00400001: (10, 8),  # ASTC_10x8 - Caustics, Detail, FE, ObjCharacter
    0x3A200001: (12, 10), # ASTC_12x10 - TexGroupWrap
    0x3D000001: (12, 12), # ASTC_12x12 - TexGroupNoWrap
    0x61A00001: (12, 10), # ASTC_12x10
    0x04000001: (10, 8),  # ASTC_10x8 / 12x10
    0x01B00001: (12, 10), # ASTC_12x10
    0x01D00001: (12, 10), # ASTC_12x10
    0x23C00001: (12, 10), # ASTC_12x10
    0x19500001: (12, 10), # ASTC_12x10
    0x2E440001: (12, 10), # ASTC_12x10
    0x3B800001: (12, 10), # ASTC_12x10
    0x393C0001: (12, 10), # ASTC_12x10
    0x46000001: (12, 10), # ASTC_12x10
    0x34800001: (12, 10), # ASTC_12x10
    0x4A130001: (12, 10), # ASTC_12x10
    0x5D000001: (12, 10), # ASTC_12x10
}

def parse_amct_header(data):
    """Parse AMCT header and return metadata"""
    if len(data) < 32:
        return None

    magic = struct.unpack('<I', data[0:4])[0]
    if magic != 0x414D4354:  # AMCT
        if magic != 0x414D4354:  # AMCT (TCMA reversed)
            # Try TCMA
            if struct.unpack('<I', data[0:4])[0] == 0x414D4354:
                pass
            else:
                return None

    version = struct.unpack('<H', data[4:6])[0]
    width = struct.unpack('<H', data[0x10:0x12])[0]
    height = struct.unpack('<H', data[0x12:0x14])[0]
    field_14 = struct.unpack('<I', data[0x14:0x18])[0]
    format_val = struct.unpack('<I', data[0x18:0x1C])[0]
    field_1C = struct.unpack('<I', data[0x1C:0x20])[0]

    # field_14 is two uint16: lo = mipmap table entries, hi = usually 0
    table_entries = field_14 & 0xFFFF
    field_14_hi = (field_14 >> 16) & 0xFFFF

    # Mipmap offset table starts at offset 0x20, each entry is uint16
    table_offset = 0x20
    table_size = table_entries * 2
    data_start = table_offset + table_size

    # Parse mipmap offset table
    mip_offsets = []
    if table_entries > 0 and len(data) >= table_offset + table_size:
        mip_offsets = list(struct.unpack(f'<{table_entries}H', data[table_offset:table_offset + table_size]))

    # The actual texture data starts after the table
    texture_data = data[data_start:]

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

def extract_mip_levels(meta):
    """Extract individual mip levels from concatenated texture data using offset table"""
    mip_offsets = meta['mip_offsets']
    texture_data = meta['texture_data']

    if not mip_offsets or len(mip_offsets) < 2:
        # No mipmap table or only one level - treat as single mip
        return [texture_data]

    mip_levels = []
    for i in range(len(mip_offsets) - 1):
        start = mip_offsets[i]
        end = mip_offsets[i + 1]
        if start < len(texture_data) and end <= len(texture_data) and end > start:
            mip_levels.append(texture_data[start:end])
        else:
            print(f"  Warning: Invalid mip offset range {start}-{end} (data len={len(texture_data)})")
            break

    # Last mip level goes to end of data
    if mip_offsets and mip_offsets[-1] < len(texture_data):
        mip_levels.append(texture_data[mip_offsets[-1]:])

    return mip_levels

def calculate_mip_dimensions(base_width, base_height, mip_level, block_w, block_h):
    """Calculate dimensions for a specific mip level, accounting for ASTC block alignment"""
    w = max(1, base_width >> mip_level)
    h = max(1, base_height >> mip_level)
    # ASTC dimensions must be aligned to block size
    w = ((w + block_w - 1) // block_w) * block_w
    h = ((h + block_h - 1) // block_h) * block_h
    return w, h

def decompress_mip_level(mip_data, width, height, block_w, block_h, output_path):
    """Decompress a single mip level using astcenc"""
    # Write raw ASTC data to temp file
    temp_astc = output_path.with_suffix('.astc')
    with open(temp_astc, 'wb') as f:
        f.write(mip_data)

    # Run astcenc
    cmd = [
        ASTCENC, '-d', str(temp_astc), str(output_path),
        f'{block_w}x{block_h}', '-c', 'srgb'
    ]
    result = subprocess.run(cmd, capture_output=True, text=True, timeout=60)

    # Clean up temp file
    try:
        temp_astc.unlink()
    except:
        pass

    if result.returncode != 0:
        return False, result.stderr
    return True, None

def process_amct_file(filepath):
    """Process a single AMCT file"""
    with open(filepath, 'rb') as f:
        data = f.read()

    meta = parse_amct_header(data)
    if not meta:
        return False, "Failed to parse header"

    format_val = meta['format']
    if format_val not in FORMAT_BLOCK_SIZE:
        return False, f"Unknown format 0x{format_val:08X}"

    block_w, block_h = FORMAT_BLOCK_SIZE[format_val]

    # Extract mip levels
    mip_levels = extract_mip_levels(meta)
    if not mip_levels:
        return False, "No mip levels extracted"

    base_name = filepath.stem
    success_count = 0

    for mip_idx, mip_data in enumerate(mip_levels):
        mip_w, mip_h = calculate_mip_dimensions(meta['width'], meta['height'], mip_idx, block_w, block_h)

        output_path = OUTPUT_DIR / f"{base_name}_mip{mip_idx}.png"
        success, error = decompress_mip_level(mip_data, mip_w, mip_h, block_w, block_h, output_path)

        if success:
            success_count += 1
        else:
            print(f"  Mip {mip_idx} ({mip_w}x{mip_h}) failed: {error}")

    return success_count > 0, f"Decompressed {success_count}/{len(mip_levels)} mip levels"

def main():
    print("=" * 60)
    print("AMCT Mipmap Extraction with Proper Table Parsing")
    print("=" * 60)

    amct_files = list(ASSETS_DIR.rglob("*.amct"))
    print(f"Found {len(amct_files)} AMCT files")

    # First, identify the failing files from previous run
    failing_patterns = [
        'TexGroup', 'ObjCharacter', 'Caustics', 'Detail', 'FE_'
    ]

    results = {'success': 0, 'failed': 0, 'skipped': 0}

    for i, amct_file in enumerate(amct_files):
        name = amct_file.name
        # Focus on previously failing files
        is_failing = any(p in name for p in failing_patterns)

        if not is_failing:
            results['skipped'] += 1
            continue

        print(f"\n[{i+1}/{len(amct_files)}] {name} {'(TARGET)' if is_failing else ''}")

        success, msg = process_amct_file(amct_file)
        if success:
            results['success'] += 1
            print(f"  SUCCESS: {msg}")
        else:
            results['failed'] += 1
            print(f"  FAILED: {msg}")

    print("\n" + "=" * 60)
    print(f"Results: {results['success']} success, {results['failed']} failed, {results['skipped']} skipped")
    print("=" * 60)

if __name__ == '__main__':
    main()
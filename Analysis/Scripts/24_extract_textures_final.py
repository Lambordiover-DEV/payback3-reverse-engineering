#!/usr/bin/env python3
"""
Final AMCT Texture Extractor
Correctly parses header: texture data starts at offset 0x20 (32 bytes).
The "mipmap table" at 0x20 is actually the first part of the texture data.
Extracts base mip level by calculating expected size from dimensions and block size.
"""

import os
import struct
import subprocess
import sys
from pathlib import Path

ASSETS_DIR = Path(r"C:\Users\Lambordiover\Downloads\platform-tools-latest-windows\platform-tools\Payback3_Extraction\APK_Contents\base\assets")
OUTPUT_DIR = Path(r"C:\Users\Lambordiover\Downloads\platform-tools-latest-windows\platform-tools\Payback3_Extraction\Extracted\Textures_PNG_Final")
ASTCENC = r"C:\Tools\astcenc\astcenc\bin\astcenc-avx2.exe"

OUTPUT_DIR.mkdir(parents=True, exist_ok=True)

# Format to block size mapping (from analysis)
FORMAT_BLOCK_SIZE = {
    0x00200001: (4, 4),   # ASTC_4x4 - Sample files
    0x00400001: (10, 8),  # ASTC_10x8 - Caustics, Detail, FE, ObjCharacter
    0x3A200001: (12, 10), # ASTC_12x10 - TexGroupWrap
    0x3D000001: (12, 12), # ASTC_12x12 - TexGroupNoWrap
    0x61A00001: (12, 10), # ASTC_12x10 - TexGroupAlpha
    0x3B800001: (12, 10), # ASTC_12x10 - TexGroupAlpha
    0x04000001: (10, 8),  # ASTC_10x8 / 12x10
    0x01B00001: (12, 10), # ASTC_12x10
    0x01D00001: (12, 10), # ASTC_12x10
    0x23C00001: (12, 10), # ASTC_12x10
    0x19500001: (12, 10), # ASTC_12x10
    0x2E440001: (12, 10), # ASTC_12x10
    0x393C0001: (12, 10), # ASTC_12x10
    0x46000001: (12, 10), # ASTC_12x10
    0x34800001: (12, 10), # ASTC_12x10
    0x4A130001: (12, 10), # ASTC_12x10
    0x5D000001: (12, 10), # ASTC_12x10
    # Newly discovered from failures
    0x00010001: (4, 4),   # ASTC_4x4 - crt, Light
    0x10000001: (4, 4),   # ASTC_4x4 - DamageMaskMetal, Stars
    0x19A00001: (4, 4),   # ASTC_4x4 - DamageSpecNorm
    0x019C0001: (4, 4),   # ASTC_4x4 - Detail, Water
    0x80000001: (4, 4),   # ASTC_4x4 - FE
    0x02971001: (4, 4),   # ASTC_4x4 - GlassCracks
    0x00040001: (4, 4),   # ASTC_4x4 - Moon, Sun, Vignetting
    0x009CB001: (4, 4),   # ASTC_4x4 - Puddle
    0x01CE4001: (4, 4),   # ASTC_4x4 - SkinPores
    0x02E80001: (4, 4),   # ASTC_4x4 - TexGroupDistantWrapSpecNormal
    0x28800001: (4, 4),   # ASTC_4x4 - TexGroupEnvSpecNormal
    0x06000001: (4, 4),   # ASTC_4x4 - TexGroupHairDirection
    0x03C00001: (4, 4),   # ASTC_4x4 - TexGroupHairMisc
}

def parse_amct_header(data):
    """Parse AMCT header - texture data starts at offset 0x20"""
    if len(data) < 32:
        return None

    magic = struct.unpack('<I', data[0:4])[0]
    if magic != 0x414D4354:  # AMCT (TCMA in little-endian)
        return None

    version = struct.unpack('<H', data[4:6])[0]
    width = struct.unpack('<H', data[0x10:0x12])[0]
    height = struct.unpack('<H', data[0x12:0x14])[0]
    field_14 = struct.unpack('<I', data[0x14:0x18])[0]
    format_val = struct.unpack('<I', data[0x18:0x1C])[0]
    field_1C = struct.unpack('<I', data[0x1C:0x20])[0]

    table_entries = field_14 & 0xFFFF
    field_14_hi = (field_14 >> 16) & 0xFFFF

    # Texture data starts at offset 0x20 (32 bytes)
    texture_data = data[0x20:]

    return {
        'width': width,
        'height': height,
        'format': format_val,
        'version': version,
        'table_entries': table_entries,
        'field_14_hi': field_14_hi,
        'field_1C': field_1C,
        'texture_data': texture_data,
        'total_size': len(data)
    }

def calculate_base_level_size(width, height, block_w, block_h):
    """Calculate expected byte size for base mip level"""
    blocks_x = (width + block_w - 1) // block_w
    blocks_y = (height + block_h - 1) // block_h
    return blocks_x * blocks_y * 16  # 16 bytes per ASTC block

def decompress_base_level(texture_data, width, height, block_w, block_h, output_path):
    """Decompress just the base mip level"""
    base_size = calculate_base_level_size(width, height, block_w, block_h)

    if len(texture_data) < base_size:
        return False, f"Not enough data: need {base_size}, have {len(texture_data)}"

    # Take only the base level data
    base_data = texture_data[:base_size]

    # Write raw ASTC data to temp file
    temp_astc = output_path.with_suffix('.astc')
    with open(temp_astc, 'wb') as f:
        f.write(base_data)

    # Build ASTC header
    import struct
    magic = struct.pack('<I', 0x5CA1AB13)
    block_dims = bytes([block_w, block_h, 1])

    def pack_dim(d):
        return d.to_bytes(3, 'little')

    dim_x = pack_dim(width)
    dim_y = pack_dim(height)
    dim_z = pack_dim(1)

    header = magic + block_dims + dim_x + dim_y + dim_z

    # Prepend header to ASTC file
    with open(temp_astc, 'r+b') as f:
        existing = f.read()
        f.seek(0)
        f.write(header + existing)

    # Run astcenc
    cmd = [ASTCENC, '-ds', str(temp_astc), str(output_path)]
    result = subprocess.run(cmd, capture_output=True, text=True, timeout=60)

    # Clean up temp file
    try:
        temp_astc.unlink()
    except:
        pass

    if result.returncode != 0:
        return False, result.stderr.strip()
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

    base_name = filepath.stem
    output_path = OUTPUT_DIR / f"{base_name}.png"

    success, error = decompress_base_level(meta['texture_data'], meta['width'], meta['height'],
                                           block_w, block_h, output_path)

    if success:
        return True, f"Decompressed base level ({meta['width']}x{meta['height']} {block_w}x{block_h})"
    else:
        return False, error

def main():
    print("=" * 60)
    print("Final AMCT Texture Extraction")
    print("=" * 60)

    amct_files = list(ASSETS_DIR.rglob("*.amct"))
    print(f"Found {len(amct_files)} AMCT files")

    results = {'success': 0, 'failed': 0}

    for i, amct_file in enumerate(amct_files):
        print(f"\n[{i+1}/{len(amct_files)}] {amct_file.name}")

        success, msg = process_amct_file(amct_file)
        if success:
            results['success'] += 1
            print(f"  SUCCESS: {msg}")
        else:
            results['failed'] += 1
            print(f"  FAILED: {msg}")

    print("\n" + "=" * 60)
    print(f"Results: {results['success']} success, {results['failed']} failed")
    print("=" * 60)

if __name__ == '__main__':
    main()
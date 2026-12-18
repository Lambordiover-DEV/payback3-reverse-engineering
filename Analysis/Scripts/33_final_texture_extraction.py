#!/usr/bin/env python3
"""
Final AMCT Texture Extractor - Complete Version
Handles all texture formats with correct data offsets and block sizes.
"""

import os
import struct
import subprocess
import sys
from pathlib import Path

ASSETS_DIR = Path(r"C:\Users\Lambordiover\Downloads\platform-tools-latest-windows\platform-tools\Payback3_Extraction\APK_Contents\base\assets")
OUTPUT_DIR = Path(r"C:\Users\Lambordiover\Downloads\platform-tools-latest-windows\platform-tools\Payback3_Extraction\Extracted\Textures_PNG_Complete")
ASTCENC = r"C:\Tools\astcenc\astcenc\bin\astcenc-avx2.exe"

OUTPUT_DIR.mkdir(parents=True, exist_ok=True)

# Format to block size mapping (from analysis)
# For ambiguous formats, we'll try multiple
FORMAT_BLOCK_SIZES = {
    # 4x4 formats
    0x00010001: [(4, 4)],      # crt, Light
    0x00040001: [(4, 4)],      # Moon, Sun, Vignetting
    0x009CB001: [(4, 4)],      # Puddle
    0x019C0001: [(4, 4)],      # Detail, Water
    0x01CE4001: [(4, 4)],      # SkinPores
    0x02971001: [(4, 4)],      # GlassCracks
    0x03C00001: [(4, 4)],      # TexGroupHairMisc
    0x06000001: [(4, 4)],      # TexGroupHairDirection
    0x10000001: [(4, 4)],      # DamageMaskMetal, Stars
    0x19A00001: [(4, 4)],      # DamageSpecNorm
    0x80000001: [(4, 4)],      # FE
    0x28800001: [(4, 4)],      # TexGroupEnvSpecNormal (but actually 12x10?)
    0x02E80001: [(4, 4)],      # TexGroupDistantWrapSpecNormal

    # 10x8 formats
    0x00400001: [(10, 8)],     # Caustics, Detail, FE, ObjCharacter
    0x04000001: [(10, 8)],     # WaterFoam, Character normals (at mip 1)

    # 12x10 formats
    0x01B00001: [(12, 10)],    #
    0x01D00001: [(12, 10)],    # TexGroupDistantWrap*
    0x02E440001: [(12, 10)],   # TexGroupTerrain (typo in original)
    0x19500001: [(12, 10)],    # TexGroupEnv
    0x23C00001: [(12, 10)],    # TexGroupApparelOpaque
    0x2E440001: [(12, 10)],    # TexGroupTerrain
    0x34800001: [(12, 10)],    # TexGroupPaintAlphaMaskMetal
    0x393C0001: [(12, 10)],    #
    0x3A200001: [(12, 10)],    # TexGroupWrap
    0x3B800001: [(12, 10)],    # TexGroupAlpha
    0x46000001: [(12, 10)],    # TexGroupPaintAlphaDiffuse
    0x4A130001: [(12, 10)],    # TexGroupTerrainSpecNormal
    0x5D000001: [(12, 10)],    # TexGroupWrapSpecNormal

    # 12x12 formats
    0x3D000001: [(12, 12)],    # TexGroupNoWrap
    0x61A00001: [(12, 12), (12, 10)],  # TexGroupNoWrapSpecNormal
}

# Special handling for specific textures
SPECIAL_HANDLING = {
    # Character normal maps: extract mip level 1 (512x512) with 10x8
    'ObjCharacterFemaleNormalBase': {'mip_level': 1, 'block_sizes': [(10, 8)]},
    'ObjCharacterFemaleNormalAgeDiff': {'mip_level': 1, 'block_sizes': [(10, 8)]},
    'ObjCharacterMaleNormalBase': {'mip_level': 1, 'block_sizes': [(10, 8)]},
    'ObjCharacterMaleNormalAgeDiff': {'mip_level': 1, 'block_sizes': [(10, 8)]},
    'ObjCharacterFemaleNormalMuscleDiff': {'mip_level': 1, 'block_sizes': [(10, 8)]},
    'ObjCharacterMaleNormalMuscleDiff': {'mip_level': 1, 'block_sizes': [(10, 8)]},
    'ObjCharacterFemaleSpecMaskAO': {'mip_level': 1, 'block_sizes': [(10, 8)]},
    'ObjCharacterMaleSpecMaskAO': {'mip_level': 1, 'block_sizes': [(10, 8)]},
    # TexGroupNoWrap: calculate effective height from data size
    'TexGroupNoWrapDiffuse_0': {'adjust_height': True, 'block_sizes': [(12, 12)]},
    'TexGroupNoWrapMaskMetal_0': {'adjust_height': True, 'block_sizes': [(12, 12)]},
    'TexGroupNoWrapSpecNormal_0': {'block_sizes': [(12, 12), (12, 10)]},
    # All failing TexGroup textures: use adjust_height (data at 0x20 is base mip with different height)
    'TexGroupAlpha_0': {'adjust_height': True, 'block_sizes': [(12, 10)]},
    'TexGroupApparelOpaqueDiffuse_0': {'adjust_height': True, 'block_sizes': [(12, 10)]},
    'TexGroupApparelOpaqueMaskMetal_0': {'adjust_height': True, 'block_sizes': [(12, 10)]},
    'TexGroupDistantWrapDiffuse_0': {'adjust_height': True, 'block_sizes': [(12, 10)]},
    'TexGroupDistantWrapEmissive_0': {'adjust_height': True, 'block_sizes': [(12, 10)]},
    'TexGroupDistantWrapMaskMetal_0': {'adjust_height': True, 'block_sizes': [(12, 10)]},
    'TexGroupDistantWrapSpecNormal_0': {'adjust_height': True, 'block_sizes': [(4, 4)]},
    'TexGroupEnvDiffuse_0': {'adjust_height': True, 'block_sizes': [(12, 10)]},
    'TexGroupEnvMaskMetal_0': {'adjust_height': True, 'block_sizes': [(12, 10)]},
    'TexGroupEnvSpecNormal_0': {'adjust_height': True, 'block_sizes': [(4, 4)]},
    'TexGroupHairDirection_0': {'adjust_height': True, 'block_sizes': [(4, 4)]},
    'TexGroupHairMisc_0': {'adjust_height': True, 'block_sizes': [(4, 4)]},
    'TexGroupPaintAlphaDiffuse_0': {'adjust_height': True, 'block_sizes': [(12, 10)]},
    'TexGroupPaintAlphaMaskMetal_0': {'adjust_height': True, 'block_sizes': [(12, 10)]},
    'TexGroupTerrainDiffuse_0': {'adjust_height': True, 'block_sizes': [(12, 10)]},
    'TexGroupTerrainMaskMetal_0': {'adjust_height': True, 'block_sizes': [(12, 10)]},
    'TexGroupWrapMaskMetal_0': {'adjust_height': True, 'block_sizes': [(12, 10)]},
    # Small/medium/large 4x4 textures: use adjust_height
    'Light': {'adjust_height': True, 'block_sizes': [(4, 4)]},
    'Moon': {'adjust_height': True, 'block_sizes': [(4, 4)]},
    'Sun': {'adjust_height': True, 'block_sizes': [(4, 4)]},
    'Vignetting': {'adjust_height': True, 'block_sizes': [(4, 4)]},
    'Puddle': {'adjust_height': True, 'block_sizes': [(4, 4)]},
    'GlassCracks': {'adjust_height': True, 'block_sizes': [(4, 4)]},
    'Detail': {'adjust_height': True, 'block_sizes': [(4, 4)]},
    'Water': {'adjust_height': True, 'block_sizes': [(4, 4)]},
    'DamageMaskMetal': {'adjust_height': True, 'block_sizes': [(4, 4)]},
    'DamageSpecNorm': {'adjust_height': True, 'block_sizes': [(4, 4)]},
    'Stars': {'adjust_height': True, 'block_sizes': [(4, 4)]},
    'FE': {'adjust_height': True, 'block_sizes': [(4, 4)]},
    # Tiny textures: infer dimensions (including small widths)
    'crt': {'infer_dimensions': True, 'block_sizes': [(4, 4)]},
    'SkinPores': {'infer_dimensions': True, 'block_sizes': [(4, 4)]},
}

def parse_amct_header(data):
    """Parse AMCT header - texture data starts at offset 0x20 (ignore mipmap table)"""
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

    # Texture data starts at 0x20 (ignore mipmap table - it's corrupted/encrypted)
    data_start = 0x20
    texture_data = data[data_start:]

    return {
        'width': width,
        'height': height,
        'format': format_val,
        'version': version,
        'table_entries': table_entries,
        'field_14_hi': field_14_hi,
        'field_1C': field_1C,
        'texture_data': texture_data,
        'total_size': len(data),
        'data_start': data_start
    }

def calculate_base_level_size(width, height, block_w, block_h):
    """Calculate expected byte size for base mip level"""
    blocks_x = (width + block_w - 1) // block_w
    blocks_y = (height + block_h - 1) // block_h
    return blocks_x * blocks_y * 16

def calculate_mip_level_size(width, height, block_w, block_h, mip_level):
    """Calculate size for a specific mip level"""
    mip_w = max(1, width >> mip_level)
    mip_h = max(1, height >> mip_level)
    blocks_x = (mip_w + block_w - 1) // block_w
    blocks_y = (mip_h + block_h - 1) // block_h
    return blocks_x * blocks_y * 16, mip_w, mip_h

def infer_dimensions_from_data(texture_data, block_w, block_h):
    """Infer width/height from available data assuming base mip level"""
    available_blocks = len(texture_data) // 16
    if available_blocks == 0:
        return None, None

    # Try to find reasonable dimensions
    # Start with common small sizes including very small ones for tiny textures
    for w in [4, 8, 16, 32, 64, 128, 256, 512, 1024, 2048, 4096]:
        blocks_x = (w + block_w - 1) // block_w
        if available_blocks % blocks_x == 0:
            blocks_y = available_blocks // blocks_x
            h = blocks_y * block_h
            # Check if this makes sense (not too extreme aspect ratio)
            if 0.1 <= w/h <= 10:
                return w, h
    return None, None

def decompress_texture(texture_data, width, height, block_w, block_h, output_path,
                       mip_level=0, adjust_height=False, infer_dimensions=False):
    """Decompress texture using astcenc"""
    if infer_dimensions:
        # Infer actual dimensions from data size
        mip_w, mip_h = infer_dimensions_from_data(texture_data, block_w, block_h)
        if mip_w is None:
            return False, "Could not infer dimensions from data"
        base_size = len(texture_data)
        # Use all available data
    elif adjust_height:
        # Calculate effective height from available data
        available_blocks = len(texture_data) // 16
        blocks_x = (width + block_w - 1) // block_w
        blocks_y = available_blocks // blocks_x
        if blocks_y == 0:
            return False, "No blocks fit in data"
        mip_h = blocks_y * block_h
        mip_w = width
        base_size = blocks_x * blocks_y * 16
    else:
        base_size, mip_w, mip_h = calculate_mip_level_size(width, height, block_w, block_h, mip_level)

    if len(texture_data) < base_size:
        return False, f"Not enough data: need {base_size}, have {len(texture_data)}"

    base_data = texture_data[:base_size]

    # Write raw ASTC data to temp file
    temp_astc = output_path.with_suffix('.astc')
    with open(temp_astc, 'wb') as f:
        f.write(base_data)

    # Build ASTC header
    magic = struct.pack('<I', 0x5CA1AB13)
    block_dims = bytes([block_w, block_h, 1])

    def pack_dim(d):
        return d.to_bytes(3, 'little')

    dim_x = pack_dim(mip_w)
    dim_y = pack_dim(mip_h)
    dim_z = pack_dim(1)

    header = magic + block_dims + dim_x + dim_y + dim_z

    # Prepend header to ASTC file
    with open(temp_astc, 'r+b') as f:
        existing = f.read()
        f.seek(0)
        f.write(header + existing)

    # Run astcenc
    cmd = [ASTCENC, '-ds', str(temp_astc), str(output_path)]
    result = subprocess.run(cmd, capture_output=True, text=True, timeout=120)

    # Clean up temp file
    try:
        temp_astc.unlink()
    except:
        pass

    if result.returncode != 0:
        if output_path.exists():
            output_path.unlink()
        return False, result.stderr.strip()
    return True, None

def process_amct_file(filepath):
    """Process a single AMCT file"""
    name = filepath.stem
    with open(filepath, 'rb') as f:
        data = f.read()

    meta = parse_amct_header(data)
    if not meta:
        return False, "Invalid AMCT header"

    format_val = meta['format']
    width = meta['width']
    height = meta['height']
    texture_data = meta['texture_data']

    # Check for special handling
    special = SPECIAL_HANDLING.get(name, {})
    mip_level = special.get('mip_level', 0)
    adjust_height = special.get('adjust_height', False)
    infer_dimensions = special.get('infer_dimensions', False)
    block_sizes = special.get('block_sizes', FORMAT_BLOCK_SIZES.get(format_val, [(4, 4)]))

    # Try each block size
    for block_w, block_h in block_sizes:
        output_path = OUTPUT_DIR / f"{name}.png"
        success, error = decompress_texture(
            texture_data, width, height, block_w, block_h, output_path,
            mip_level=mip_level, adjust_height=adjust_height, infer_dimensions=infer_dimensions
        )
        if success:
            if infer_dimensions:
                return True, f"Decompressed with {block_w}x{block_h} (inferred dimensions)"
            return True, f"Decompressed with {block_w}x{block_h} at mip{mip_level}"
        else:
            # Clean up failed output
            if output_path.exists():
                output_path.unlink()

    return False, f"All block sizes failed for format 0x{format_val:08X}"

def main():
    amct_files = list(ASSETS_DIR.glob("**/*.amct"))
    print(f"Found {len(amct_files)} AMCT files")

    success_count = 0
    fail_count = 0

    for i, amct_file in enumerate(amct_files, 1):
        print(f"[{i}/{len(amct_files)}] {amct_file.name}...", end=" ", flush=True)
        success, msg = process_amct_file(amct_file)
        if success:
            print(f"OK - {msg}")
            success_count += 1
        else:
            print(f"FAILED - {msg}")
            fail_count += 1

    print(f"\n============================================================")
    print(f"Results: {success_count} success, {fail_count} failed")
    print(f"============================================================")

if __name__ == "__main__":
    main()

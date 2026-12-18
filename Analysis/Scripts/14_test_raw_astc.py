#!/usr/bin/env python3
"""
Test decompressing raw ASTC data (after table) as full mip chain
"""
import os
import struct
import subprocess
from pathlib import Path

os.environ["PATH"] += r";C:\Tools\astcenc\astcenc\bin"
ASTCENC_PATH = r"C:\Tools\astcenc\astcenc\bin\astcenc-avx2.exe"

# Format to block size mapping (hypothesis)
FORMAT_BLOCKS = {
    0x00200001: (4, 4),    # Sample* - ASTC_4x4
    0x00400001: (10, 8),   # Caustics* - ASTC_10x8
    0x01D00001: (12, 10),  # TexGroupDistantWrap* - ASTC_12x10
    0x3A200001: (12, 10),  # TexGroupWrap* - ASTC_12x10
    0x3D000001: (12, 12),  # TexGroupNoWrap* - ASTC_12x12
    0x61A00001: (12, 10),  # TexGroupNoWrapSpecNormal - ASTC_12x10
    0x04000001: (10, 8),   # ObjCharacter*Normal* - ASTC_10x8
    0x01B00001: (10, 8),   # ObjCharacter*Diffuse/SpecMask - ASTC_10x8
    0x00040001: (4, 4),    # Moon/Sun/Vignetting - ASTC_4x4
    0x10000001: (12, 10),  # DamageMaskMetal/Stars - ASTC_12x10
    0x019C0001: (10, 8),   # Detail/Water - ASTC_10x8
    0x23C00001: (12, 10),  # TexGroupApparel* - ASTC_12x10
    0x19500001: (12, 10),  # TexGroupEnv* - ASTC_12x10
    0x2E440001: (12, 10),  # TexGroupTerrain* - ASTC_12x10
    0x19A00001: (12, 10),  # DamageSpecNorm - ASTC_12x10
    0x80000001: (12, 10),  # FE - ASTC_12x10
    0x02971001: (10, 8),   # GlassCracks - ASTC_10x8
    0x009CB001: (10, 8),   # Puddle - ASTC_10x8
    0x01CE4001: (10, 8),   # SkinPores - ASTC_10x8
    0x3B800001: (12, 10),  # TexGroupAlpha - ASTC_12x10
    0x393C0001: (12, 10),  # TexGroupApparelOpaqueSpecNormal - ASTC_12x10
    0x02E80001: (12, 10),  # TexGroupDistantWrapSpecNormal - ASTC_12x10
    0x28800001: (12, 10),  # TexGroupEnvSpecNormal - ASTC_12x10
    0x06000001: (12, 10),  # TexGroupHairDirection - ASTC_12x10
    0x03C00001: (12, 10),  # TexGroupHairMisc - ASTC_12x10
    0x46000001: (12, 10),  # TexGroupPaintAlphaDiffuse - ASTC_12x10
    0x34800001: (12, 10),  # TexGroupPaintAlphaMaskMetal - ASTC_12x10
    0x4A130001: (12, 10),  # TexGroupTerrainSpecNormal - ASTC_12x10
    0x5D000001: (12, 10),  # TexGroupWrapSpecNormal - ASTC_12x10
    0x01000001: (4, 4),    # crt - ASTC_4x4
}

def get_block_size(fmt):
    return FORMAT_BLOCKS.get(fmt, (4, 4))

def write_astc_file(raw_data, width, height, block_x, block_y, output_path):
    magic = struct.pack('<I', 0x5CA1AB13)
    block_dims = bytes([block_x, block_y, 1])

    def pack_dim(d):
        return d.to_bytes(3, 'little')

    dim_x = pack_dim(width)
    dim_y = pack_dim(height)
    dim_z = pack_dim(1)

    header = magic + block_dims + dim_x + dim_y + dim_z

    with open(output_path, 'wb') as f:
        f.write(header)
        f.write(raw_data)
    return True

def decompress_astc_to_png(astc_file, png_file):
    try:
        cmd = [ASTCENC_PATH, '-ds', str(astc_file), str(png_file)]
        result = subprocess.run(cmd, capture_output=True, text=True, timeout=120)
        return result.returncode == 0, result.stderr
    except subprocess.TimeoutExpired:
        return False, "Timeout"
    except Exception as e:
        return False, str(e)

def test_file(amct_path, output_dir):
    with open(amct_path, 'rb') as f:
        data = f.read()

    if len(data) < 32 or data[:4] != b'TCMA':
        return False, "Invalid header"

    width = struct.unpack('<H', data[16:18])[0]
    height = struct.unpack('<H', data[18:20])[0]
    field_14_lo = struct.unpack('<H', data[20:22])[0]
    fmt = struct.unpack('<I', data[24:28])[0]

    block_x, block_y = get_block_size(fmt)

    # Skip header (32) + table (field_14_lo * 2)
    table_size = field_14_lo * 2
    data_start = 32 + table_size
    raw_data = data[data_start:]

    print(f"  {amct_path.name}: {width}x{height}, fmt=0x{fmt:08X}, block={block_x}x{block_y}, table_entries={field_14_lo}, raw_data={len(raw_data)} bytes")

    # Expected size for base mip only
    blocks_x = (width + block_x - 1) // block_x
    blocks_y = (height + block_y - 1) // block_y
    base_blocks = blocks_x * blocks_y
    base_bytes = base_blocks * 16

    # Expected size for full mip chain (approximate)
    total_pixels = 0
    w, h = width, height
    while w > 0 and h > 0:
        total_pixels += w * h
        w = max(1, w // 2)
        h = max(1, h // 2)
        if w == 1 and h == 1:
            break

    est_blocks = total_pixels / (block_x * block_y)
    est_bytes = est_blocks * 16

    print(f"    Base mip: {base_bytes} bytes, Full chain est: {est_bytes:.0f} bytes, Actual: {len(raw_data)}")

    # Write ASTC file
    astc_file = output_dir / f"{amct_path.stem}.astc"
    write_astc_file(raw_data, width, height, block_x, block_y, astc_file)

    # Decompress
    png_file = output_dir / f"{amct_path.stem}.png"
    success, err = decompress_astc_to_png(astc_file, png_file)

    if success:
        print(f"    SUCCESS -> {png_file.name}")
    else:
        print(f"    FAILED: {err}")
        # Try alternative block sizes
        for bx, by in [(4,4), (5,4), (5,5), (6,5), (6,6), (8,5), (8,6), (8,8), (10,5), (10,6), (10,8), (10,10), (12,10), (12,12)]:
            if (bx, by) == (block_x, block_y):
                continue
            alt_astc = output_dir / f"{amct_path.stem}_alt{bx}x{by}.astc"
            write_astc_file(raw_data, width, height, bx, by, alt_astc)
            alt_png = output_dir / f"{amct_path.stem}_alt{bx}x{by}.png"
            success2, err2 = decompress_astc_to_png(alt_astc, alt_png)
            if success2:
                print(f"    SUCCESS with {bx}x{by} -> {alt_png.name}")
                success = True
                break

    return success, err

# Test on a few representative files
TEST_FILES = [
    r"C:\Users\Lambordiover\Downloads\platform-tools-latest-windows\platform-tools\Payback3_Extraction\APK_Contents\base\assets\Data\Additional\Caustics000.amct",
    r"C:\Users\Lambordiover\Downloads\platform-tools-latest-windows\platform-tools\Payback3_Extraction\APK_Contents\base\assets\Data\Additional\Sample0.amct",
    r"C:\Users\Lambordiover\Downloads\platform-tools-latest-windows\platform-tools\Payback3_Extraction\APK_Contents\base\assets\Data\Additional\TexGroupDistantWrapDiffuse_0.amct",
    r"C:\Users\Lambordiover\Downloads\platform-tools-latest-windows\platform-tools\Payback3_Extraction\APK_Contents\base\assets\Data\Additional\TexGroupWrapDiffuse_0.amct",
    r"C:\Users\Lambordiover\Downloads\platform-tools-latest-windows\platform-tools\Payback3_Extraction\APK_Contents\base\assets\Data\Additional\TexGroupNoWrapDiffuse_0.amct",
    r"C:\Users\Lambordiover\Downloads\platform-tools-latest-windows\platform-tools\Payback3_Extraction\APK_Contents\base\assets\Data\Additional\Detail.amct",
    r"C:\Users\Lambordiover\Downloads\platform-tools-latest-windows\platform-tools\Payback3_Extraction\APK_Contents\base\assets\Data\Additional\Moon.amct",
]

OUTPUT_DIR = Path(r"C:\Users\Lambordiover\Downloads\platform-tools-latest-windows\platform-tools\Payback3_Extraction\Extracted\Textures_PNG_Test")
OUTPUT_DIR.mkdir(parents=True, exist_ok=True)

for f in TEST_FILES:
    test_file(Path(f), OUTPUT_DIR)

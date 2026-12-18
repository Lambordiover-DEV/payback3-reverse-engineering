#!/usr/bin/env python3
"""
Payback 3 - AMCT Texture Extractor with Mipmap Support
Extracts individual mipmap levels from AMCT containers and decompresses ASTC.
"""
import os
import struct
import subprocess
import sys
from pathlib import Path
from datetime import datetime

# Add astcenc to PATH
os.environ["PATH"] += r";C:\Tools\astcenc\astcenc\bin"

AMCT_DIR = Path(r"C:\Users\Lambordiover\Downloads\platform-tools-latest-windows\platform-tools\Payback3_Extraction\APK_Contents\base\assets\Data\Additional")
EXTRACT_DIR = Path(r"C:\Users\Lambordiover\Downloads\platform-tools-latest-windows\platform-tools\Payback3_Extraction\Extracted\Textures_With_Mips")
OUTPUT_DIR = Path(r"C:\Users\Lambordiover\Downloads\platform-tools-latest-windows\platform-tools\Payback3_Extraction\Extracted\Textures_PNG_Final")
LOG_DIR = Path(r"C:\Users\Lambordiover\Downloads\platform-tools-latest-windows\platform-tools\Payback3_Extraction\Analysis\Logs")

EXTRACT_DIR.mkdir(parents=True, exist_ok=True)
OUTPUT_DIR.mkdir(parents=True, exist_ok=True)
LOG_DIR.mkdir(parents=True, exist_ok=True)

LOG_FILE = LOG_DIR / f"amct_mip_extract_{datetime.now().strftime('%Y%m%d_%H%M%S')}.log"
ASTCENC_PATH = r"C:\Tools\astcenc\astcenc\bin\astcenc-avx2.exe"

def log(msg):
    print(msg)
    with open(LOG_FILE, 'a', encoding='utf-8') as f:
        f.write(msg + '\n')

# ASTC format mapping based on analysis
# Format field in AMCT header encodes block size
ASTC_FORMATS = {
    0x00200001: (4, 4, 1),   # ASTC_4x4 - Sample*, most common
    0x00400001: (10, 8, 1),  # ASTC_10x8 - Caustics, Detail, FE, ObjCharacter (smaller)
    0x00400001: (12, 10, 1), # ASTC_12x10 - Caustics, Detail, ObjCharacter (larger)
    # More formats to be discovered
}

def get_astc_block_size(fmt_val, width, height):
    """Determine ASTC block dimensions from format value and texture size."""
    if fmt_val == 0x00200001:
        return (4, 4, 1)
    elif fmt_val == 0x00400001:
        # 10x8 for smaller, 12x10 for larger
        if width <= 512 and height <= 512:
            return (10, 8, 1)
        else:
            return (12, 10, 1)
    elif fmt_val == 0x3D000001:
        return (12, 10, 1)  # Large TexGroup
    elif fmt_val == 0x61A00001:
        return (12, 10, 1)  # Large TexGroup
    elif fmt_val == 0x00011401:
        return (8, 6, 1)    # Small UI/Detail
    elif fmt_val == 0x00011501:
        return (8, 6, 1)    # Small UI/Detail
    elif fmt_val == 0x3A200001:
        return (12, 10, 1)  # TexGroupWrapDiffuse
    elif fmt_val == 0x00006301:
        return (8, 6, 1)    # Small textures
    elif fmt_val == 0x0000A501:
        return (8, 6, 1)    # Small textures
    else:
        # Default to 4x4 for unknown
        log(f"  WARNING: Unknown format 0x{fmt_val:08X}, defaulting to 4x4")
        return (4, 4, 1)

def parse_amct_header(data):
    """Parse AMCT/TCMA header and return metadata + mipmap table."""
    if len(data) < 32 or data[:4] != b'TCMA':
        return None

    # Main header (32 bytes)
    unk1 = struct.unpack('<I', data[4:8])[0]
    file_size_minus = struct.unpack('<I', data[8:12])[0]
    ver_fmt = struct.unpack('<H', data[12:14])[0]
    unk2 = struct.unpack('<H', data[14:16])[0]
    width = struct.unpack('<H', data[16:18])[0]
    height = struct.unpack('<H', data[18:20])[0]
    mip_count = struct.unpack('<I', data[20:24])[0]
    fmt = struct.unpack('<I', data[24:28])[0]
    data_offset = struct.unpack('<I', data[28:32])[0]

    # Mipmap offset table starts at offset 0x20 (32)
    # Each entry appears to be 8 bytes: offset (4) + size (4)
    mip_entries = []
    table_offset = 32

    for i in range(mip_count):
        entry_offset = table_offset + i * 8
        if entry_offset + 8 <= len(data):
            mip_off = struct.unpack('<I', data[entry_offset:entry_offset+4])[0]
            mip_size = struct.unpack('<I', data[entry_offset+4:entry_offset+8])[0]
            mip_entries.append((mip_off, mip_size))
        else:
            break

    return {
        'unk1': unk1,
        'file_size_minus': file_size_minus,
        'ver_fmt': ver_fmt,
        'unk2': unk2,
        'width': width,
        'height': height,
        'mip_count': mip_count,
        'format': fmt,
        'data_offset': data_offset,
        'mip_entries': mip_entries,
        'header_size': 32 + mip_count * 8,
    }

def write_astc_file(raw_data, width, height, block_x, block_y, block_z, output_path):
    """Write raw ASTC data with proper header to file."""
    import struct
    magic = struct.pack('<I', 0x5CA1AB13)
    block_dims = bytes([block_x, block_y, block_z])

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
    """Decompress ASTC file to PNG using astcenc."""
    try:
        cmd = [ASTCENC_PATH, '-ds', str(astc_file), str(png_file)]
        result = subprocess.run(cmd, capture_output=True, text=True, timeout=120)
        return result.returncode == 0, result.stderr
    except subprocess.TimeoutExpired:
        return False, "Timeout"
    except Exception as e:
        return False, str(e)

def process_amct_file(amct_path, extract_dir, output_dir):
    """Process a single AMCT file - extract mips and decompress."""
    log(f"\nProcessing: {amct_path.name}")

    with open(amct_path, 'rb') as f:
        data = f.read()

    meta = parse_amct_header(data)
    if not meta:
        log(f"  ERROR: Invalid AMCT header")
        return False

    log(f"  Dimensions: {meta['width']}x{meta['height']}")
    log(f"  Mip count: {meta['mip_count']}")
    log(f"  Format: 0x{meta['format']:08X}")
    log(f"  Data offset: 0x{meta['data_offset']:X}")
    log(f"  Header size: {meta['header_size']}")
    log(f"  Mip entries: {len(meta['mip_entries'])}")

    for i, (off, size) in enumerate(meta['mip_entries']):
        log(f"    Mip {i}: offset=0x{off:X}, size={size}")

    # Determine ASTC block size for base mip (mip 0)
    block_x, block_y, block_z = get_astc_block_size(meta['format'], meta['width'], meta['height'])
    log(f"  ASTC block: {block_x}x{block_y}x{block_z}")

    # Extract each mip level
    base_name = amct_path.stem
    success_count = 0

    for mip_idx, (mip_off, mip_size) in enumerate(meta['mip_entries']):
        if mip_off == 0 and mip_size == 0:
            log(f"  Mip {mip_idx}: empty, skipping")
            continue

        # Calculate mip dimensions
        mip_width = max(1, meta['width'] >> mip_idx)
        mip_height = max(1, meta['height'] >> mip_idx)

        # For non-4x4 blocks, mip dimensions might not halve exactly
        # But we'll use standard halving for now

        # Extract mip data
        abs_offset = meta['data_offset'] + mip_off
        if abs_offset + mip_size > len(data):
            log(f"  Mip {mip_idx}: offset/size exceeds file, skipping")
            continue

        mip_data = data[abs_offset:abs_offset + mip_size]

        # Write raw mip data
        raw_file = extract_dir / f"{base_name}_mip{mip_idx}.raw"
        with open(raw_file, 'wb') as f:
            f.write(mip_data)

        # Write metadata
        txt_file = extract_dir / f"{base_name}_mip{mip_idx}.txt"
        with open(txt_file, 'w') as f:
            f.write(f"File: {base_name}_mip{mip_idx}\n")
            f.write(f"Width: {mip_width}\n")
            f.write(f"Height: {mip_height}\n")
            f.write(f"Format: 0x{meta['format']:08X}\n")
            f.write(f"Block: {block_x}x{block_y}x{block_z}\n")
            f.write(f"Mip Index: {mip_idx}\n")
            f.write(f"Data Size: {mip_size}\n")
            f.write(f"Data Offset: 0x{abs_offset:X}\n")

        # Write ASTC file with header
        astc_file = extract_dir / f"{base_name}_mip{mip_idx}.astc"
        write_astc_file(mip_data, mip_width, mip_height, block_x, block_y, block_z, astc_file)

        # Decompress to PNG
        png_file = output_dir / f"{base_name}_mip{mip_idx}.png"
        success, err = decompress_astc_to_png(astc_file, png_file)

        if success:
            log(f"  Mip {mip_idx}: OK -> {png_file.name}")
            success_count += 1
        else:
            log(f"  Mip {mip_idx}: FAILED - {err}")
            # Try with different block sizes if default fails
            for bx, by, bz in [(4,4,1), (5,4,1), (5,5,1), (6,5,1), (6,6,1), (8,5,1), (8,6,1), (8,8,1), (10,8,1), (10,10,1), (12,10,1), (12,12,1)]:
                if (bx, by, bz) == (block_x, block_y, block_z):
                    continue
                alt_astc = extract_dir / f"{base_name}_mip{mip_idx}_alt{bx}x{by}.astc"
                write_astc_file(mip_data, mip_width, mip_height, bx, by, bz, alt_astc)
                alt_png = output_dir / f"{base_name}_mip{mip_idx}_alt{bx}x{by}.png"
                success2, err2 = decompress_astc_to_png(alt_astc, alt_png)
                if success2:
                    log(f"  Mip {mip_idx}: OK with {bx}x{by} -> {alt_png.name}")
                    success_count += 1
                    break
            else:
                log(f"  Mip {mip_idx}: All block sizes failed")

    return success_count > 0

def main():
    log("=" * 60)
    log("AMCT Mipmap Extraction Started")
    log("=" * 60)

    amct_files = sorted(AMCT_DIR.glob('*.amct'))
    log(f"Found {len(amct_files)} AMCT files")

    success = 0
    failed = 0

    for i, amct_file in enumerate(amct_files):
        log(f"\n[{i+1}/{len(amct_files)}] {amct_file.name}")
        if process_amct_file(amct_file, EXTRACT_DIR, OUTPUT_DIR):
            success += 1
        else:
            failed += 1

    log(f"\n" + "=" * 60)
    log(f"Extraction Complete: {success} successful, {failed} failed")
    log(f"Raw/ASTC files: {EXTRACT_DIR}")
    log(f"PNG files: {OUTPUT_DIR}")
    log("=" * 60)

if __name__ == '__main__':
    main()

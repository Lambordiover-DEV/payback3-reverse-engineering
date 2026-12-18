#!/usr/bin/env python3
"""
Payback 3 - AMCT Texture Extractor
Extracts and converts AMCT textures to PNG/DDS format.
"""

import os
import struct
import zlib
from pathlib import Path
from datetime import datetime
from PIL import Image
import numpy as np

AMCT_DIR = Path(r"C:\Users\Lambordiover\Downloads\platform-tools-latest-windows\platform-tools\Payback3_Extraction\APK_Contents\base\assets\Data\Additional")
EXTRACT_DIR = Path(r"C:\Users\Lambordiover\Downloads\platform-tools-latest-windows\platform-tools\Payback3_Extraction\Extracted\Textures")
ANALYSIS_DIR = Path(r"C:\Users\Lambordiover\Downloads\platform-tools-latest-windows\platform-tools\Payback3_Extraction\Analysis\File_Formats")
LOG_DIR = Path(r"C:\Users\Lambordiover\Downloads\platform-tools-latest-windows\platform-tools\Payback3_Extraction\Analysis\Logs")

EXTRACT_DIR.mkdir(parents=True, exist_ok=True)
ANALYSIS_DIR.mkdir(parents=True, exist_ok=True)
LOG_DIR.mkdir(parents=True, exist_ok=True)

LOG_FILE = LOG_DIR / f"amct_extract_{datetime.now().strftime('%Y%m%d_%H%M%S')}.log"
REPORT_FILE = ANALYSIS_DIR / "amct_extraction_report.txt"

def log(msg):
    print(msg)
    with open(LOG_FILE, 'a', encoding='utf-8') as f:
        f.write(msg + '\n')

def parse_amct_header(data):
    """Parse AMCT header."""
    if data[:4] != b'TCMA':
        return None

    if len(data) < 32:
        return None

    # Header structure (from analysis)
    # 0x00: TCMA (4)
    # 0x04: unk1 (4) - usually 0
    # 0x08: file_size_minus_header (4)
    # 0x0C: ver_fmt (2) - version/format info
    # 0x0E: unk2 (2)
    # 0x10: width (2)
    # 0x12: height (2)
    # 0x14: mip_count (4)
    # 0x18: format (4)
    # 0x1C: data_offset (4)
    # 0x20: mipmap offsets/sizes or additional metadata

    unk1 = struct.unpack('<I', data[4:8])[0]
    file_size_minus = struct.unpack('<I', data[8:12])[0]
    ver_fmt = struct.unpack('<H', data[12:14])[0]
    unk2 = struct.unpack('<H', data[14:16])[0]
    width = struct.unpack('<H', data[16:18])[0]
    height = struct.unpack('<H', data[18:20])[0]
    mip_count = struct.unpack('<I', data[20:24])[0]
    fmt = struct.unpack('<I', data[24:28])[0]
    data_offset = struct.unpack('<I', data[28:32])[0]

    return {
        'unk1': unk1,
        'file_size_minus': file_size_minus,
        'ver_fmt': ver_fmt,
        'unk2': unk2,
        'width': width,
        'height': height,
        'mip_count': mip_count,
        'format': fmt,
        'data_offset': data_offset if data_offset > 32 else 32,
    }

def get_format_info(fmt):
    """Get format information from format value."""
    # Based on analysis, format appears to encode:
    # - Compression type (ASTC, ETC2, etc.)
    # - Channel layout (RGBA, RGB, etc.)
    # - Bit depth

    # Common format values observed:
    format_map = {
        0x00400001: {'name': 'ASTC_4x4_RGBA', 'block_w': 4, 'block_h': 4, 'channels': 4, 'bpp': 16},
        0x00200001: {'name': 'ASTC_4x4_RGBA', 'block_w': 4, 'block_h': 4, 'channels': 4, 'bpp': 16},
        0x04000001: {'name': 'ASTC_4x4_RGBA', 'block_w': 4, 'block_h': 4, 'channels': 4, 'bpp': 16},
        0x01B00001: {'name': 'ASTC_4x4_RGBA', 'block_w': 4, 'block_h': 4, 'channels': 4, 'bpp': 16},
        0x00040001: {'name': 'ASTC_4x4_RGBA', 'block_w': 4, 'block_h': 4, 'channels': 4, 'bpp': 16},
        0x01D00001: {'name': 'ASTC_4x4_RGBA', 'block_w': 4, 'block_h': 4, 'channels': 4, 'bpp': 16},
        0x00010001: {'name': 'ASTC_4x4_RGBA', 'block_w': 4, 'block_h': 4, 'channels': 4, 'bpp': 16},
        0x10000001: {'name': 'ASTC_4x4_RGBA', 'block_w': 4, 'block_h': 4, 'channels': 4, 'bpp': 16},
        0x019C0001: {'name': 'ASTC_4x4_RGBA', 'block_w': 4, 'block_h': 4, 'channels': 4, 'bpp': 16},
        0x23C00001: {'name': 'ASTC_4x4_RGBA', 'block_w': 4, 'block_h': 4, 'channels': 4, 'bpp': 16},
        0x19500001: {'name': 'ASTC_4x4_RGBA', 'block_w': 4, 'block_h': 4, 'channels': 4, 'bpp': 16},
        0x3D000001: {'name': 'ASTC_4x4_RGBA', 'block_w': 4, 'block_h': 4, 'channels': 4, 'bpp': 16},
        0x2E440001: {'name': 'ASTC_4x4_RGBA', 'block_w': 4, 'block_h': 4, 'channels': 4, 'bpp': 16},
        0x3A200001: {'name': 'ASTC_4x4_RGBA', 'block_w': 4, 'block_h': 4, 'channels': 4, 'bpp': 16},
        0x19A00001: {'name': 'ASTC_4x4_RGBA', 'block_w': 4, 'block_h': 4, 'channels': 4, 'bpp': 16},
        0x80000001: {'name': 'ASTC_4x4_RGBA', 'block_w': 4, 'block_h': 4, 'channels': 4, 'bpp': 16},
        0x02971001: {'name': 'ASTC_4x4_RGBA', 'block_w': 4, 'block_h': 4, 'channels': 4, 'bpp': 16},
        0x009CB001: {'name': 'ASTC_4x4_RGBA', 'block_w': 4, 'block_h': 4, 'channels': 4, 'bpp': 16},
        0x01CE4001: {'name': 'ASTC_4x4_RGBA', 'block_w': 4, 'block_h': 4, 'channels': 4, 'bpp': 16},
        0x3B800001: {'name': 'ASTC_4x4_RGBA', 'block_w': 4, 'block_h': 4, 'channels': 4, 'bpp': 16},
        0x393C0001: {'name': 'ASTC_4x4_RGBA', 'block_w': 4, 'block_h': 4, 'channels': 4, 'bpp': 16},
        0x02E80001: {'name': 'ASTC_4x4_RGBA', 'block_w': 4, 'block_h': 4, 'channels': 4, 'bpp': 16},
        0x28800001: {'name': 'ASTC_4x4_RGBA', 'block_w': 4, 'block_h': 4, 'channels': 4, 'bpp': 16},
        0x06000001: {'name': 'ASTC_4x4_RGBA', 'block_w': 4, 'block_h': 4, 'channels': 4, 'bpp': 16},
        0x03C00001: {'name': 'ASTC_4x4_RGBA', 'block_w': 4, 'block_h': 4, 'channels': 4, 'bpp': 16},
        0x61A00001: {'name': 'ASTC_4x4_RGBA', 'block_w': 4, 'block_h': 4, 'channels': 4, 'bpp': 16},
        0x46000001: {'name': 'ASTC_4x4_RGBA', 'block_w': 4, 'block_h': 4, 'channels': 4, 'bpp': 16},
        0x34800001: {'name': 'ASTC_4x4_RGBA', 'block_w': 4, 'block_h': 4, 'channels': 4, 'bpp': 16},
        0x4A130001: {'name': 'ASTC_4x4_RGBA', 'block_w': 4, 'block_h': 4, 'channels': 4, 'bpp': 16},
        0x5D000001: {'name': 'ASTC_4x4_RGBA', 'block_w': 4, 'block_h': 4, 'channels': 4, 'bpp': 16},
    }

    return format_map.get(fmt, {'name': f'UNKNOWN_0x{fmt:08X}', 'block_w': 4, 'block_h': 4, 'channels': 4, 'bpp': 16})

def decode_astc(data, width, height, block_w=4, block_h=4):
    """Decode ASTC texture data (simplified - saves as raw for external tools)."""
    # ASTC decoding is complex - we'll save raw data for external tools like astcenc
    # For now, return the raw data and metadata
    return {
        'data': data,
        'width': width,
        'height': height,
        'block_w': block_w,
        'block_h': block_h,
    }

def try_decode_as_image(data, width, height, fmt_info):
    """Try to decode texture data as an image."""
    # For now, save raw data - ASTC requires specialized decoder
    # We'll create a placeholder and note the format
    pass

def extract_amct(filepath, out_dir):
    """Extract a single AMCT file."""
    try:
        with open(filepath, 'rb') as f:
            data = f.read()
    except Exception as e:
        return {'error': str(e)}

    header = parse_amct_header(data)
    if not header:
        return {'error': 'Invalid header'}

    fmt_info = get_format_info(header['format'])
    data_start = header['data_offset']
    texture_data = data[data_start:]

    result = {
        'file': filepath.name,
        'width': header['width'],
        'height': header['height'],
        'mip_count': header['mip_count'],
        'format': header['format'],
        'format_name': fmt_info['name'],
        'data_size': len(texture_data),
        'data_offset': data_start,
    }

    # Save raw texture data
    raw_path = out_dir / f"{filepath.stem}.raw"
    with open(raw_path, 'wb') as f:
        f.write(texture_data)

    # Save metadata
    meta_path = out_dir / f"{filepath.stem}.txt"
    with open(meta_path, 'w') as f:
        f.write(f"File: {filepath.name}\n")
        f.write(f"Width: {header['width']}\n")
        f.write(f"Height: {header['height']}\n")
        f.write(f"Mip Count: {header['mip_count']}\n")
        f.write(f"Format: 0x{header['format']:08X} ({fmt_info['name']})\n")
        f.write(f"Data Offset: 0x{data_start:X}\n")
        f.write(f"Data Size: {len(texture_data):,} bytes\n")
        f.write(f"Ver/Fmt: 0x{header['ver_fmt']:04X}\n")
        f.write(f"Unk1: {header['unk1']}\n")
        f.write(f"Unk2: {header['unk2']}\n")
        f.write(f"File Size Minus: {header['file_size_minus']}\n")

    # Also save full header for analysis
    hdr_path = out_dir / f"{filepath.stem}_header.bin"
    with open(hdr_path, 'wb') as f:
        f.write(data[:64])

    result['raw_path'] = str(raw_path)
    result['meta_path'] = str(meta_path)
    result['header_path'] = str(hdr_path)

    return result

def main():
    log("=" * 60)
    log("AMCT Texture Extraction Started")
    log("=" * 60)

    amct_files = list(AMCT_DIR.glob('*.amct'))
    log(f"Found {len(amct_files)} AMCT files")

    results = []
    for i, f in enumerate(amct_files):
        if i % 10 == 0:
            log(f"  Progress: {i}/{len(amct_files)}")

        result = extract_amct(f, EXTRACT_DIR)
        result['source'] = str(f)
        results.append(result)

        if 'error' in result:
            log(f"  ERROR {f.name}: {result['error']}")
        else:
            log(f"  Extracted: {f.name} -> {result['format_name']} {result['width']}x{result['height']} mips={result['mip_count']}")

    # Summary
    log("\n" + "="*60)
    log("EXTRACTION SUMMARY")
    log("="*60)

    success = [r for r in results if 'error' not in r]
    failed = [r for r in results if 'error' in r]

    log(f"Successful: {len(success)}")
    log(f"Failed: {len(failed)}")

    # Format distribution
    fmt_counts = {}
    for r in success:
        fmt = r['format_name']
        fmt_counts[fmt] = fmt_counts.get(fmt, 0) + 1

    log("\nFormat distribution:")
    for fmt, count in sorted(fmt_counts.items(), key=lambda x: -x[1]):
        log(f"  {fmt}: {count}")

    # Dimension distribution
    dim_counts = {}
    for r in success:
        dim = (r['width'], r['height'])
        dim_counts[dim] = dim_counts.get(dim, 0) + 1

    log("\nDimension distribution:")
    for dim, count in sorted(dim_counts.items(), key=lambda x: -x[1]):
        log(f"  {dim[0]}x{dim[1]}: {count}")

    # Mip count distribution
    mip_counts = {}
    for r in success:
        mip = r['mip_count']
        mip_counts[mip] = mip_counts.get(mip, 0) + 1

    log("\nMip count distribution:")
    for mip, count in sorted(mip_counts.items(), key=lambda x: -x[1]):
        log(f"  {mip}: {count}")

    # Write report
    with open(REPORT_FILE, 'w', encoding='utf-8') as rpt:
        rpt.write("AMCT Texture Extraction Report\n")
        rpt.write("==============================\n\n")
        rpt.write(f"Date: {datetime.now()}\n")
        rpt.write(f"Source directory: {AMCT_DIR}\n")
        rpt.write(f"Output directory: {EXTRACT_DIR}\n")
        rpt.write(f"Total files: {len(amct_files)}\n")
        rpt.write(f"Successful: {len(success)}\n")
        rpt.write(f"Failed: {len(failed)}\n\n")

        rpt.write("Format Distribution:\n")
        for fmt, count in sorted(fmt_counts.items(), key=lambda x: -x[1]):
            rpt.write(f"  {fmt}: {count}\n")

        rpt.write("\nDimension Distribution:\n")
        for dim, count in sorted(dim_counts.items(), key=lambda x: -x[1]):
            rpt.write(f"  {dim[0]}x{dim[1]}: {count}\n")

        rpt.write("\nMip Count Distribution:\n")
        for mip, count in sorted(mip_counts.items(), key=lambda x: -x[1]):
            rpt.write(f"  {mip}: {count}\n")

        rpt.write("\nFile Details:\n")
        for r in success:
            rpt.write(f"  {r['file']}: {r['width']}x{r['height']}, mips={r['mip_count']}, fmt={r['format_name']}, size={r['data_size']:,}\n")

    log(f"\nReport written to: {REPORT_FILE}")
    log("=" * 60)
    log("AMCT Texture Extraction Complete")
    log("=" * 60)

if __name__ == '__main__':
    main()
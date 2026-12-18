#!/usr/bin/env python3
"""
Payback 3 - AMCT Texture Format Analysis
Analyzes the TCMA/AMCT texture container format.
"""

import os
import struct
import csv
from pathlib import Path
from datetime import datetime

AMCT_DIR = Path(r"C:\Users\Lambordiover\Downloads\platform-tools-latest-windows\platform-tools\Payback3_Extraction\APK_Contents\base\assets\Data\Additional")
ANALYSIS_DIR = Path(r"C:\Users\Lambordiover\Downloads\platform-tools-latest-windows\platform-tools\Payback3_Extraction\Analysis\File_Formats")
LOG_DIR = Path(r"C:\Users\Lambordiover\Downloads\platform-tools-latest-windows\platform-tools\Payback3_Extraction\Analysis\Logs")
EXTRACT_DIR = Path(r"C:\Users\Lambordiover\Downloads\platform-tools-latest-windows\platform-tools\Payback3_Extraction\Extracted\Textures")

ANALYSIS_DIR.mkdir(parents=True, exist_ok=True)
LOG_DIR.mkdir(parents=True, exist_ok=True)
EXTRACT_DIR.mkdir(parents=True, exist_ok=True)

LOG_FILE = LOG_DIR / f"amct_format_{datetime.now().strftime('%Y%m%d_%H%M%S')}.log"
REPORT_FILE = ANALYSIS_DIR / "amct_format_analysis.txt"
ENTRIES_CSV = ANALYSIS_DIR / "amct_format_entries.csv"

def log(msg):
    print(msg)
    with open(LOG_FILE, 'a', encoding='utf-8') as f:
        f.write(msg + '\n')

def analyze_amct_file(filepath):
    """Analyze a single AMCT file."""
    try:
        with open(filepath, 'rb') as f:
            data = f.read()
    except Exception as e:
        return {'error': str(e), 'filepath': str(filepath)}

    if len(data) < 4:
        return {'error': 'File too small', 'filepath': str(filepath)}

    # Check magic - TCMA (AMCT reversed)
    magic = data[:4]
    if magic != b'TCMA':
        return {'error': f'Invalid magic: {magic.hex()}', 'filepath': str(filepath)}

    if len(data) < 32:
        return {'error': 'Header too small', 'filepath': str(filepath)}

    # Parse header (from Vehicle_Pipeline_Report.csv we know the structure)
    # Offset 0x00: Magic (4) = TCMA
    # Offset 0x04: Unknown (4) = usually 0
    # Offset 0x08: File size minus header? (4)
    # Offset 0x0C: Version/format? (2) + unknown (2)
    # Offset 0x10: Width (2) + Height (2)
    # Offset 0x14: Mipmap count? (4)
    # Offset 0x18: Format? (4)
    # Offset 0x1C: Data offset? (4)
    # Then mipmap data...

    # Based on the report:
    # TexGroupWrapDiffuse_0.amct: 54 43 4D 41 00 00 00 00 2F 62 1F 00 05 07 00 01 80 0F 00 0F E5 00 00 00 01 00 20 3A 00 00 00 00 00 7F 00 08 0C C4 0C 08 0B 44 0C 84 09 14 0E 4C 0D 08 08 18 0C 8C 0B 90 0C 10 0B 08 0E D0 0D A8
    # Width=0x0F80=3968, Height=0x000F=15? No wait...
    # Let me parse properly:
    # 54 43 4D 41 = TCMA
    # 00 00 00 00 = unknown
    # 2F 62 1F 00 = 0x001F622F = 2060847 (file size minus header?)
    # 05 07 = version? format?
    # 00 01 = ?
    # 80 0F = width = 3968?
    # 00 0F = height = 15?
    # E5 00 00 00 = mipmap count? = 229
    # 01 00 20 3A = format? = 0x3A200001
    # 00 00 00 00 = ?
    # 7F 00 08 0C = ?

    # Let's try different parsing
    unk1 = struct.unpack('<I', data[4:8])[0]
    file_size_minus = struct.unpack('<I', data[8:12])[0]
    ver_fmt = struct.unpack('<H', data[12:14])[0]
    unk2 = struct.unpack('<H', data[14:16])[0]
    width = struct.unpack('<H', data[16:18])[0]
    height = struct.unpack('<H', data[18:20])[0]
    mip_count = struct.unpack('<I', data[20:24])[0]
    fmt = struct.unpack('<I', data[24:28])[0]
    data_offset = struct.unpack('<I', data[28:32])[0]

    # Check if dimensions make sense
    # If width=3968, height=15 that's weird for a texture
    # Maybe it's height=3968, width=15? Or different offsets

    # Try alternative: width at 18, height at 16
    width_alt = struct.unpack('<H', data[18:20])[0]
    height_alt = struct.unpack('<H', data[16:18])[0]

    return {
        'file': filepath.name,
        'filepath': str(filepath),
        'file_size': len(data),
        'magic': magic.hex(),
        'unk1': unk1,
        'file_size_minus': file_size_minus,
        'ver_fmt': ver_fmt,
        'unk2': unk2,
        'width': width,
        'height': height,
        'width_alt': width_alt,
        'height_alt': height_alt,
        'mip_count': mip_count,
        'format': fmt,
        'data_offset': data_offset,
        'data_size': len(data) - 32,
    }

def analyze_all_amct():
    """Analyze all AMCT files in the directory."""
    log(f"Scanning {AMCT_DIR} for AMCT files...")

    amct_files = list(AMCT_DIR.glob('*.amct'))
    log(f"Found {len(amct_files)} AMCT files")

    results = []
    for f in amct_files:
        result = analyze_amct_file(f)
        results.append(result)

    # Write CSV
    if results:
        fieldnames = ['file', 'filepath', 'file_size', 'magic', 'unk1', 'file_size_minus',
                      'ver_fmt', 'unk2', 'width', 'height', 'width_alt', 'height_alt',
                      'mip_count', 'format', 'data_offset', 'data_size', 'error']
        with open(ENTRIES_CSV, 'w', newline='', encoding='utf-8') as csvfile:
            writer = csv.DictWriter(csvfile, fieldnames=fieldnames)
            writer.writeheader()
            for r in results:
                row = {k: r.get(k, '') for k in fieldnames}
                writer.writerow(row)
        log(f"CSV written to: {ENTRIES_CSV}")

    # Analyze patterns
    log("\n" + "="*60)
    log("PATTERN ANALYSIS")
    log("="*60)

    valid = [r for r in results if 'error' not in r]
    log(f"Valid files: {len(valid)}")

    # Group by format value
    fmt_groups = {}
    for r in valid:
        fmt = r['format']
        if fmt not in fmt_groups:
            fmt_groups[fmt] = []
        fmt_groups[fmt].append(r)

    log(f"\nFormat values found: {len(fmt_groups)}")
    for fmt, files in sorted(fmt_groups.items(), key=lambda x: -len(x[1])):
        log(f"  Format 0x{fmt:08X} ({fmt}): {len(files)} files")
        for f in files[:3]:
            log(f"    {f['file']}: {f['width']}x{f['height']} (alt: {f['width_alt']}x{f['height_alt']}), mips={f['mip_count']}, data_off=0x{f['data_offset']:X}")

    # Group by dimensions
    dim_groups = {}
    for r in valid:
        dim = (r['width'], r['height'])
        if dim not in dim_groups:
            dim_groups[dim] = []
        dim_groups[dim].append(r)

    log(f"\nDimension groups: {len(dim_groups)}")
    for dim, files in sorted(dim_groups.items(), key=lambda x: -len(x[1]))[:20]:
        log(f"  {dim[0]}x{dim[1]}: {len(files)} files")

    # Detailed analysis of a few representative files
    log("\n" + "="*60)
    log("DETAILED FILE ANALYSIS")
    log("="*60)

    # Pick one from each format group
    test_files = []
    for fmt, files in fmt_groups.items():
        test_files.append(files[0])
        if len(test_files) >= 10:
            break

    for tf in test_files:
        log(f"\n--- {tf['file']} ---")
        log(f"  Size: {tf['file_size']:,} bytes")
        log(f"  Dimensions: {tf['width']}x{tf['height']} (alt: {tf['width_alt']}x{tf['height_alt']})")
        log(f"  Mip count: {tf['mip_count']}")
        log(f"  Format: 0x{tf['format']:08X}")
        log(f"  Data offset: 0x{tf['data_offset']:X}")

        # Read full header
        with open(tf['filepath'], 'rb') as f:
            hdr = f.read(128)
        log(f"  Header (128 bytes):")
        for i in range(0, min(128, len(hdr)), 16):
            chunk = hdr[i:i+16]
            hex_str = ' '.join(f'{b:02X}' for b in chunk)
            log(f"    {i:04X}: {hex_str}")

        # Check data after header
        data_start = tf['data_offset'] if tf['data_offset'] > 32 else 32
        with open(tf['filepath'], 'rb') as f:
            f.seek(data_start)
            sample = f.read(64)
        log(f"  Data at offset {data_start}: {' '.join(f'{b:02X}' for b in sample[:32])}...")

    # Write report
    with open(REPORT_FILE, 'w', encoding='utf-8') as rpt:
        rpt.write("AMCT Texture Format Analysis Report\n")
        rpt.write("===================================\n\n")
        rpt.write(f"Date: {datetime.now()}\n")
        rpt.write(f"Directory: {AMCT_DIR}\n")
        rpt.write(f"Total files: {len(amct_files)}\n")
        rpt.write(f"Valid files: {len(valid)}\n\n")

        rpt.write("Header Structure (hypothesis):\n")
        rpt.write("  Offset 0x00: Magic (4 bytes) = TCMA (AMCT reversed)\n")
        rpt.write("  Offset 0x04: Unknown (4 bytes) = usually 0\n")
        rpt.write("  Offset 0x08: File size minus header? (4 bytes, LE)\n")
        rpt.write("  Offset 0x0C: Version/Format info (2 bytes)\n")
        rpt.write("  Offset 0x0E: Unknown (2 bytes)\n")
        rpt.write("  Offset 0x10: Width (2 bytes, LE)\n")
        rpt.write("  Offset 0x12: Height (2 bytes, LE)\n")
        rpt.write("  Offset 0x14: Mipmap count (4 bytes, LE)\n")
        rpt.write("  Offset 0x18: Pixel format (4 bytes, LE)\n")
        rpt.write("  Offset 0x1C: Data offset (4 bytes, LE)\n")
        rpt.write("  Offset 0x20: Additional metadata / mipmap offsets\n\n")

        rpt.write("Format Values:\n")
        for fmt, files in sorted(fmt_groups.items(), key=lambda x: -len(x[1])):
            rpt.write(f"  0x{fmt:08X}: {len(files)} files\n")
            for f in files[:5]:
                rpt.write(f"    {f['file']}: {f['width']}x{f['height']}, mips={f['mip_count']}\n")

        rpt.write("\nDimension Distribution:\n")
        for dim, files in sorted(dim_groups.items(), key=lambda x: -len(x[1])):
            rpt.write(f"  {dim[0]}x{dim[1]}: {len(files)} files\n")

    log(f"\nReport written to: {REPORT_FILE}")

if __name__ == '__main__':
    log("=" * 60)
    log("AMCT Texture Format Analysis Started")
    log("=" * 60)
    analyze_all_amct()
    log("=" * 60)
    log("AMCT Format Analysis Complete")
    log("=" * 60)
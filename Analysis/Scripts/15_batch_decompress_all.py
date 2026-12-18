#!/usr/bin/env python3
"""
Batch decompress all AMCT textures to PNG
Tries multiple block sizes per format to find working ones
"""
import os
import struct
import subprocess
import sys
from pathlib import Path
from datetime import datetime

os.environ["PATH"] += r";C:\Tools\astcenc\astcenc\bin"
ASTCENC_PATH = r"C:\Tools\astcenc\astcenc\bin\astcenc-avx2.exe"

AMCT_DIR = Path(r"C:\Users\Lambordiover\Downloads\platform-tools-latest-windows\platform-tools\Payback3_Extraction\APK_Contents\base\assets\Data\Additional")
OUTPUT_DIR = Path(r"C:\Users\Lambordiover\Downloads\platform-tools-latest-windows\platform-tools\Payback3_Extraction\Extracted\Textures_PNG_Final")
LOG_DIR = Path(r"C:\Users\Lambordiover\Downloads\platform-tools-latest-windows\platform-tools\Payback3_Extraction\Analysis\Logs")

OUTPUT_DIR.mkdir(parents=True, exist_ok=True)
LOG_DIR.mkdir(parents=True, exist_ok=True)

LOG_FILE = LOG_DIR / f"batch_decompress_{datetime.now().strftime('%Y%m%d_%H%M%S')}.log"

# All standard ASTC block sizes to try
ASTC_BLOCK_SIZES = [
    (4, 4), (5, 4), (5, 5), (6, 5), (6, 6),
    (8, 5), (8, 6), (8, 8), (10, 5), (10, 6),
    (10, 8), (10, 10), (12, 10), (12, 12)
]

# Preferred block size per format (from analysis)
FORMAT_PREFERRED = {
    0x00200001: [(4, 4)],
    0x00400001: [(10, 8), (12, 10), (8, 8)],
    0x01D00001: [(12, 10), (10, 8), (12, 12)],
    0x3A200001: [(12, 10)],
    0x3D000001: [(12, 12), (12, 10)],
    0x61A00001: [(12, 10), (12, 12)],
    0x04000001: [(10, 8), (12, 10)],
    0x01B00001: [(10, 8), (12, 10)],
    0x00040001: [(10, 8), (4, 4), (8, 8)],  # Moon/Sun worked with 10x8
    0x10000001: [(12, 10)],
    0x019C0001: [(10, 8)],
    0x23C00001: [(12, 10)],
    0x19500001: [(12, 10)],
    0x2E440001: [(12, 10)],
    0x19A00001: [(12, 10)],
    0x80000001: [(12, 10)],
    0x02971001: [(10, 8)],
    0x009CB001: [(10, 8)],
    0x01CE4001: [(10, 8)],
    0x3B800001: [(12, 10)],
    0x393C0001: [(12, 10)],
    0x02E80001: [(12, 10)],
    0x28800001: [(12, 10)],
    0x06000001: [(12, 10)],
    0x03C00001: [(12, 10)],
    0x46000001: [(12, 10)],
    0x34800001: [(12, 10)],
    0x4A130001: [(12, 10)],
    0x5D000001: [(12, 10)],
    0x01000001: [(4, 4)],
    0x00010001: [(4, 4)],
    0x02E80001: [(12, 10)],
    0x03C00001: [(12, 10)],
}

def log(msg):
    print(msg)
    with open(LOG_FILE, 'a', encoding='utf-8') as f:
        f.write(msg + '\n')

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
        result = subprocess.run(cmd, capture_output=True, text=True, timeout=180)
        return result.returncode == 0, result.stderr
    except subprocess.TimeoutExpired:
        return False, "Timeout"
    except Exception as e:
        return False, str(e)

def try_decompress(raw_data, width, height, block_sizes, base_name, output_dir):
    """Try decompressing with multiple block sizes."""
    for block_x, block_y in block_sizes:
        astc_file = output_dir / f"{base_name}_astc_{block_x}x{block_y}.astc"
        png_file = output_dir / f"{base_name}_{block_x}x{block_y}.png"

        write_astc_file(raw_data, width, height, block_x, block_y, astc_file)
        success, err = decompress_astc_to_png(astc_file, png_file)

        # Clean up ASTC file
        if astc_file.exists():
            astc_file.unlink()

        if success:
            # Rename to final name
            final_png = output_dir / f"{base_name}.png"
            if png_file != final_png:
                if final_png.exists():
                    final_png.unlink()
                png_file.rename(final_png)
            return True, (block_x, block_y), final_png

        # Clean up failed PNG
        if png_file.exists():
            png_file.unlink()

    return False, None, None

def process_amct(amct_path):
    with open(amct_path, 'rb') as f:
        data = f.read()

    if len(data) < 32 or data[:4] != b'TCMA':
        return False, "Invalid header", None

    width = struct.unpack('<H', data[16:18])[0]
    height = struct.unpack('<H', data[18:20])[0]
    field_14_lo = struct.unpack('<H', data[20:22])[0]
    fmt = struct.unpack('<I', data[24:28])[0]

    # Skip header (32) + table (field_14_lo * 2)
    table_size = field_14_lo * 2
    data_start = 32 + table_size
    raw_data = data[data_start:]

    if len(raw_data) == 0:
        return False, "No data after table", None

    # Get preferred block sizes for this format
    preferred = FORMAT_PREFERRED.get(fmt, [])
    # Add all other block sizes as fallback
    all_sizes = preferred + [bs for bs in ASTC_BLOCK_SIZES if bs not in preferred]

    base_name = amct_path.stem
    success, used_block, png_file = try_decompress(raw_data, width, height, all_sizes, base_name, OUTPUT_DIR)

    if success:
        return True, f"block={used_block[0]}x{used_block[1]}", png_file
    else:
        return False, "All block sizes failed", None

def main():
    log("=" * 60)
    log("Batch AMCT Decompression Started")
    log("=" * 60)

    amct_files = sorted(AMCT_DIR.glob('*.amct'))
    log(f"Found {len(amct_files)} AMCT files")

    success = 0
    failed = 0
    results = []

    for i, amct_file in enumerate(amct_files):
        log(f"\n[{i+1}/{len(amct_files)}] {amct_file.name}")
        ok, info, png = process_amct(amct_file)
        results.append((amct_file.name, ok, info))

        if ok:
            log(f"  SUCCESS: {info} -> {png.name}")
            success += 1
        else:
            log(f"  FAILED: {info}")
            failed += 1

    # Summary
    log(f"\n{'='*60}")
    log(f"DECOMPRESSION COMPLETE: {success} successful, {failed} failed")
    log(f"Output directory: {OUTPUT_DIR}")
    log(f"{'='*60}")

    # Write summary CSV
    csv_file = OUTPUT_DIR / "decompression_summary.csv"
    with open(csv_file, 'w') as f:
        f.write("file,success,info\n")
        for name, ok, info in results:
            f.write(f"{name},{ok},{info}\n")
    log(f"Summary written to: {csv_file}")

if __name__ == '__main__':
    main()

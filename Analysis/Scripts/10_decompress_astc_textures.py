#!/usr/bin/env python3
"""
Batch decompress ASTC textures to PNG using astcenc
"""
import os
import subprocess
import sys
from pathlib import Path

# Add astcenc to PATH
os.environ["PATH"] += r";C:\Tools\astcenc\astcenc\bin"

INPUT_DIR = Path(r"C:\Users\Lambordiover\Downloads\platform-tools-latest-windows\platform-tools\Payback3_Extraction\Extracted\Textures")
OUTPUT_DIR = Path(r"C:\Users\Lambordiover\Downloads\platform-tools-latest-windows\platform-tools\Payback3_Extraction\Extracted\Textures_PNG")
OUTPUT_DIR.mkdir(parents=True, exist_ok=True)

def decompress_astc(raw_file: Path, output_file: Path) -> bool:
    """Decompress ASTC raw data to PNG using astcenc"""
    try:
        # astcenc expects .astc extension for decompression input
        # Write temp file to output directory to avoid path issues
        temp_astc = output_file.with_suffix('.astc')

        # Read raw data and write as .astc (ASTC files have a small header)
        # The raw data from AMCT extraction is the pure ASTC compressed data
        # We need to add the ASTC header
        with open(raw_file, 'rb') as f:
            raw_data = f.read()

        # ASTC header: 16 bytes
        # Magic: 0x13, 0xAB, 0xA1, 0x5C (little endian: 0x5CA1AB13)
        # block_x, block_y, block_z (each 1 byte)
        # dim_x, dim_y, dim_z (each 3 bytes little endian)
        # We need to get dimensions from the .txt metadata file
        txt_file = raw_file.with_suffix('.txt')
        if not txt_file.exists():
            print(f"  No metadata file for {raw_file.name}")
            return False

        # Parse metadata
        metadata = {}
        with open(txt_file, 'r') as f:
            for line in f:
                if ':' in line:
                    key, value = line.strip().split(':', 1)
                    metadata[key.strip()] = value.strip()

        # Extract dimensions and format
        width_str = metadata.get('Width', '').strip()
        height_str = metadata.get('Height', '').strip()
        if not width_str or not height_str:
            print(f"  Could not parse dimensions: Width={width_str}, Height={height_str}")
            return False
        width = int(width_str)
        height = int(height_str)

        format_str = metadata.get('Format', '').strip()
        # All are ASTC_4x4_RGBA based on our analysis
        block_x, block_y, block_z = 4, 4, 1

        # Build ASTC header
        import struct
        magic = struct.pack('<I', 0x5CA1AB13)
        block_dims = bytes([block_x, block_y, block_z])

        # dims are 3 bytes each, little endian
        def pack_dim(d):
            return d.to_bytes(3, 'little')

        dim_x = pack_dim(width)
        dim_y = pack_dim(height)
        dim_z = pack_dim(1)  # 2D texture

        header = magic + block_dims + dim_x + dim_y + dim_z

        # Write ASTC file
        with open(temp_astc, 'wb') as f:
            f.write(header)
            f.write(raw_data)
            f.flush()
            os.fsync(f.fileno())

        # Verify file was written
        if not temp_astc.exists() or temp_astc.stat().st_size == 0:
            print(f"  Failed to write temp ASTC file")
            return False

        print(f"  Temp file: {temp_astc} (size: {temp_astc.stat().st_size})")

        # Decompress using astcenc
        # -ds = decompress sRGB (LDR)
        astcenc_path = r"C:\Tools\astcenc\astcenc\bin\astcenc-avx2.exe"
        cmd = [astcenc_path, '-ds', str(temp_astc), str(output_file)]
        print(f"  Running: {' '.join(cmd)}")
        result = subprocess.run(cmd, capture_output=True, text=True, timeout=60)

        # Clean up temp file
        if temp_astc.exists():
            temp_astc.unlink()

        if result.returncode != 0:
            print(f"  astcenc error: {result.stderr}")
            return False

        return True

    except Exception as e:
        print(f"  Error decompressing {raw_file.name}: {e}")
        return False

def main():
    raw_files = sorted(INPUT_DIR.glob('*.raw'))
    print(f"Found {len(raw_files)} raw ASTC files to decompress")

    success = 0
    failed = 0

    for i, raw_file in enumerate(raw_files):
        output_file = OUTPUT_DIR / raw_file.with_suffix('.png').name
        print(f"  [{i+1}/{len(raw_files)}] {raw_file.name} -> {output_file.name}", end=' ')

        if decompress_astc(raw_file, output_file):
            print("OK")
            success += 1
        else:
            print("FAILED")
            failed += 1

    print(f"\nDecompression complete: {success} successful, {failed} failed")
    print(f"Output directory: {OUTPUT_DIR}")

if __name__ == '__main__':
    main()
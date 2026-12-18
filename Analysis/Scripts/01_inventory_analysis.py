#!/usr/bin/env python3
"""
Payback 3 - Comprehensive File Inventory and Signature Analysis
Analyzes all files in the extracted APK contents, identifies signatures,
and produces a detailed inventory CSV.
"""

import os
import csv
import struct
import hashlib
from pathlib import Path
from datetime import datetime

BASE_PATH = Path(r"C:\Users\Lambordiover\Downloads\platform-tools-latest-windows\platform-tools\Payback3_Extraction\APK_Contents\base\assets")
OUTPUT_PATH = Path(r"C:\Users\Lambordiover\Downloads\platform-tools-latest-windows\platform-tools\Payback3_Extraction\Inventories")
LOG_PATH = Path(r"C:\Users\Lambordiover\Downloads\platform-tools-latest-windows\platform-tools\Payback3_Extraction\Analysis\Logs")

OUTPUT_PATH.mkdir(parents=True, exist_ok=True)
LOG_PATH.mkdir(parents=True, exist_ok=True)

LOG_FILE = LOG_PATH / f"inventory_{datetime.now().strftime('%Y%m%d_%H%M%S')}.log"
INVENTORY_CSV = OUTPUT_PATH / "complete_inventory.csv"
SIGNATURES_CSV = OUTPUT_PATH / "file_signatures.csv"

KNOWN_SIGNATURES = {
    b'PBSP': 'Speech.pack container',
    b'PBL4': 'Shader pack (Loading.pack)',
    b'GCV1': 'Geometry Vertex Data (GCV1)',
    b'GCR1': 'Geometry Morph Data (GCR1)',
    b'GCM1': 'Geometry Morph Data (GCM1)',
    b'GCL1': 'Geometry LOD Data (GCL1)',
    b'TCMA': 'AMCT Texture Container (TCMA = AMCT reversed)',
    b'D4768E4B': 'AMA Audio Container (D4 76 8E 4B)',
    b'RIFF': 'WAV/RIFF audio',
    b'OggS': 'OGG audio',
    b'fLaC': 'FLAC audio',
    b'ID3': 'MP3 audio',
    b'\x89PNG': 'PNG image',
    b'GIF8': 'GIF image',
    b'\xFF\xD8\xFF': 'JPEG image',
    b'DDS ': 'DDS texture',
    b'PK\x03\x04': 'ZIP archive',
    b'PK\x05\x06': 'ZIP archive (empty)',
    b'PK\x07\x08': 'ZIP archive (spanned)',
    b'7z\xBC\xAF\x27\x1C': '7-Zip archive',
    b'Rar!': 'RAR archive',
    b'ELF': 'ELF binary',
    b'#!/': 'Script',
    b'<?xml': 'XML file',
    b'{': 'JSON/text',
    b'GCV': 'Geometry data variant',
}

def get_hex_signature(filepath, max_bytes=32):
    """Read first bytes of file and return hex signature."""
    try:
        with open(filepath, 'rb') as f:
            data = f.read(max_bytes)
        hex_sig = ' '.join(f'{b:02X}' for b in data[:16])
        ascii_sig = ''.join(chr(b) if 32 <= b < 127 else '.' for b in data[:16])
        return hex_sig, ascii_sig, data
    except Exception as e:
        return f"ERROR: {e}", "", b""

def identify_type(sig_bytes, filepath):
    """Identify file type based on signature and extension."""
    ext = filepath.suffix.lower()

    # Check known signatures
    for sig, desc in KNOWN_SIGNATURES.items():
        if isinstance(sig, bytes):
            if sig_bytes.startswith(sig):
                return desc
        else:
            # hex string signature
            sig_bytes_hex = bytes.fromhex(sig.replace(' ', ''))
            if sig_bytes.startswith(sig_bytes_hex):
                return desc

    # Extension-based fallback
    ext_map = {
        '.pack': 'Pack archive (unknown format)',
        '.dat': 'Binary data',
        '.amct': 'AMCT texture container',
        '.ama': 'AMA audio container',
        '.so': 'Shared library (ELF)',
        '.txt': 'Text file',
        '.csv': 'CSV data',
        '.dat': 'Binary data',
        '.js': 'JavaScript',
        '.html': 'HTML',
        '.svg': 'SVG image',
        '.prof': 'Profile data',
        '.profm': 'Profile metadata',
        '.zip': 'ZIP archive',
    }

    return ext_map.get(ext, 'Unknown')

def analyze_file(filepath):
    """Analyze a single file."""
    rel_path = filepath.relative_to(BASE_PATH)
    stat = filepath.stat()
    size = stat.st_size

    hex_sig, ascii_sig, raw_sig = get_hex_signature(filepath)
    file_type = identify_type(raw_sig, filepath)

    # Compute hash for first 1KB for duplicate detection
    try:
        with open(filepath, 'rb') as f:
            sample = f.read(1024)
        file_hash = hashlib.md5(sample).hexdigest()[:16]
    except:
        file_hash = "ERROR"

    return {
        'relative_path': str(rel_path),
        'name': filepath.name,
        'extension': filepath.suffix.lower(),
        'size_bytes': size,
        'size_mb': round(size / (1024*1024), 3),
        'hex_signature': hex_sig,
        'ascii_signature': ascii_sig,
        'identified_type': file_type,
        'sample_hash': file_hash,
        'analysis_status': 'Pending',
        'extraction_possible': 'Unknown',
    }

def main():
    print(f"Scanning {BASE_PATH}...")

    all_files = []
    for root, dirs, files in os.walk(BASE_PATH):
        for f in files:
            filepath = Path(root) / f
            all_files.append(filepath)

    print(f"Found {len(all_files)} files. Analyzing...")

    results = []
    for i, filepath in enumerate(all_files):
        if i % 50 == 0:
            print(f"  Progress: {i}/{len(all_files)}")
        result = analyze_file(filepath)
        results.append(result)

    # Write complete inventory
    fieldnames = ['relative_path', 'name', 'extension', 'size_bytes', 'size_mb',
                  'hex_signature', 'ascii_signature', 'identified_type',
                  'sample_hash', 'analysis_status', 'extraction_possible']

    with open(INVENTORY_CSV, 'w', newline='', encoding='utf-8') as f:
        writer = csv.DictWriter(f, fieldnames=fieldnames)
        writer.writeheader()
        writer.writerows(results)

    # Write signatures summary
    sig_counts = {}
    for r in results:
        sig = r['hex_signature'][:20]  # First 20 chars of hex sig
        if sig not in sig_counts:
            sig_counts[sig] = {'count': 0, 'type': r['identified_type'], 'example': r['relative_path']}
        sig_counts[sig]['count'] += 1

    with open(SIGNATURES_CSV, 'w', newline='', encoding='utf-8') as f:
        writer = csv.writer(f)
        writer.writerow(['hex_signature_prefix', 'count', 'identified_type', 'example_file'])
        for sig, info in sorted(sig_counts.items(), key=lambda x: -x[1]['count']):
            writer.writerow([sig, info['count'], info['type'], info['example']])

    print(f"\nComplete! Results written to:")
    print(f"  {INVENTORY_CSV}")
    print(f"  {SIGNATURES_CSV}")

    # Print summary
    ext_counts = {}
    type_counts = {}
    for r in results:
        ext_counts[r['extension']] = ext_counts.get(r['extension'], 0) + 1
        type_counts[r['identified_type']] = type_counts.get(r['identified_type'], 0) + 1

    print(f"\nExtension distribution:")
    for ext, count in sorted(ext_counts.items(), key=lambda x: -x[1]):
        print(f"  {ext or '(no ext)'}: {count}")

    print(f"\nType distribution:")
    for typ, count in sorted(type_counts.items(), key=lambda x: -x[1]):
        print(f"  {typ}: {count}")

if __name__ == '__main__':
    main()
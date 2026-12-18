#!/usr/bin/env python3
"""
Payback 3 - AMA Audio Format Analysis
Analyzes the AMA container format used for all audio files.
"""

import os
import struct
import csv
from pathlib import Path
from datetime import datetime

SPEECH_DIR = Path(r"C:\Users\Lambordiover\Downloads\platform-tools-latest-windows\platform-tools\Payback3_Extraction\Extracted\Speech")
MUSIC_DIR = Path(r"C:\Users\Lambordiover\Downloads\platform-tools-latest-windows\platform-tools\Payback3_Extraction\APK_Contents\base\assets\Data\Music")
AMBIENT_DIR = Path(r"C:\Users\Lambordiover\Downloads\platform-tools-latest-windows\platform-tools\Payback3_Extraction\APK_Contents\base\assets\Data\Ambient")
ANALYSIS_DIR = Path(r"C:\Users\Lambordiover\Downloads\platform-tools-latest-windows\platform-tools\Payback3_Extraction\Analysis\File_Formats")
LOG_DIR = Path(r"C:\Users\Lambordiover\Downloads\platform-tools-latest-windows\platform-tools\Payback3_Extraction\Analysis\Logs")

ANALYSIS_DIR.mkdir(parents=True, exist_ok=True)
LOG_DIR.mkdir(parents=True, exist_ok=True)

LOG_FILE = LOG_DIR / f"ama_format_{datetime.now().strftime('%Y%m%d_%H%M%S')}.log"
REPORT_FILE = ANALYSIS_DIR / "ama_format_analysis.txt"
ENTRIES_CSV = ANALYSIS_DIR / "ama_format_entries.csv"

def log(msg):
    print(msg)
    with open(LOG_FILE, 'a', encoding='utf-8') as f:
        f.write(msg + '\n')

def analyze_ama_file(filepath):
    """Analyze a single AMA file."""
    try:
        with open(filepath, 'rb') as f:
            data = f.read()
    except Exception as e:
        return {'error': str(e)}

    if len(data) < 4:
        return {'error': 'File too small'}

    # Check magic
    magic = data[:4]
    if magic != b'\xD4\x76\x8E\x4B':
        return {'error': f'Invalid magic: {magic.hex()}'}

    # Parse header - appears to be:
    # 4 bytes magic (D4 76 8E 4B)
    # 4 bytes version/flags (03 00 00 00)
    # 4 bytes sample rate? (80 BB 00 00 = 48000)
    # 4 bytes channels/format? (00 00 00 00 or similar)
    # 4 bytes data size?
    # 4 bytes unknown
    # 4 bytes unknown
    # 4 bytes unknown
    # Then audio data

    if len(data) < 32:
        return {'error': 'Header too small'}

    # Parse header fields (little endian)
    version = struct.unpack('<I', data[4:8])[0]
    sample_rate = struct.unpack('<I', data[8:12])[0]
    field3 = struct.unpack('<I', data[12:16])[0]
    data_size = struct.unpack('<I', data[16:20])[0]
    field5 = struct.unpack('<I', data[20:24])[0]
    field6 = struct.unpack('<I', data[24:28])[0]
    field7 = struct.unpack('<I', data[28:32])[0]

    audio_data = data[32:]

    return {
        'file': filepath.name,
        'file_size': len(data),
        'magic': magic.hex(),
        'version': version,
        'sample_rate': sample_rate,
        'field3': field3,
        'data_size': data_size,
        'field5': field5,
        'field6': field6,
        'field7': field7,
        'audio_data_size': len(audio_data),
        'header_size': 32,
    }

def analyze_ama_directory(directory, label):
    """Analyze all AMA files in a directory."""
    log(f"\n{'='*60}")
    log(f"Analyzing {label}: {directory}")
    log(f"{'='*60}")

    ama_files = list(directory.glob('*.ama'))
    log(f"Found {len(ama_files)} AMA files")

    results = []
    sample_rates = set()
    versions = set()

    for f in ama_files:
        result = analyze_ama_file(f)
        result['source'] = label
        results.append(result)

        if 'sample_rate' in result:
            sample_rates.add(result['sample_rate'])
        if 'version' in result:
            versions.add(result['version'])

    # Summary
    log(f"\nSample rates found: {sorted(sample_rates)}")
    log(f"Versions found: {sorted(versions)}")

    # Check consistency
    if results:
        first = results[0]
        log(f"\nFirst file header (hex):")
        first_path = ama_files[0]
        with open(first_path, 'rb') as fp:
            hdr = fp.read(64)
        log(f"  {' '.join(f'{b:02X}' for b in hdr)}")

    return results

def main():
    log("=" * 60)
    log("AMA Audio Format Analysis Started")
    log("=" * 60)

    all_results = []

    # Analyze Speech AMA files (sample first 20)
    speech_files = list(SPEECH_DIR.glob('*.ama'))[:20]
    log(f"\nAnalyzing first 20 Speech AMA files...")
    for f in speech_files:
        result = analyze_ama_file(f)
        result['source'] = 'Speech'
        all_results.append(result)

    # Analyze Music AMA files
    music_results = analyze_ama_directory(MUSIC_DIR, "Music")
    all_results.extend(music_results)

    # Analyze Ambient AMA files
    ambient_results = analyze_ama_directory(AMBIENT_DIR, "Ambient")
    all_results.extend(ambient_results)

    # Write CSV
    if all_results:
        fieldnames = ['source', 'file', 'file_size', 'magic', 'version', 'sample_rate',
                      'field3', 'data_size', 'field5', 'field6', 'field7',
                      'audio_data_size', 'header_size', 'error']
        with open(ENTRIES_CSV, 'w', newline='', encoding='utf-8') as f:
            writer = csv.DictWriter(f, fieldnames=fieldnames)
            writer.writeheader()
            for r in all_results:
                row = {k: r.get(k, '') for k in fieldnames}
                writer.writerow(row)
        log(f"\nCSV written to: {ENTRIES_CSV}")

    # Detailed analysis of header structure
    log("\n" + "="*60)
    log("DETAILED HEADER ANALYSIS")
    log("="*60)

    # Look at a few files in detail
    test_files = [
        SPEECH_DIR / "ARR01.ama",
        MUSIC_DIR / "A Little Green.ama",
        AMBIENT_DIR / "Barren.ama",
    ]

    for tf in test_files:
        if tf.exists():
            log(f"\n--- {tf.name} ---")
            with open(tf, 'rb') as f:
                data = f.read()

            # Full hex dump of header
            log(f"Full header (first 128 bytes):")
            for i in range(0, min(128, len(data)), 16):
                chunk = data[i:i+16]
                hex_str = ' '.join(f'{b:02X}' for b in chunk)
                ascii_str = ''.join(chr(b) if 32 <= b < 127 else '.' for b in chunk)
                log(f"  {i:04X}: {hex_str:<48} {ascii_str}")

            # Try to interpret as ADPCM or other formats
            audio_data = data[32:]
            log(f"Audio data size: {len(audio_data)} bytes")
            log(f"First 32 bytes of audio: {' '.join(f'{b:02X}' for b in audio_data[:32])}")

            # Check for common ADPCM signatures
            if audio_data[:4] == b'\x00\x00\x00\x00':
                log("  Starts with zeros - possible ADPCM block header")

    # Write report
    with open(REPORT_FILE, 'w', encoding='utf-8') as rpt:
        rpt.write("AMA Audio Format Analysis Report\n")
        rpt.write("================================\n\n")
        rpt.write(f"Date: {datetime.now()}\n\n")
        rpt.write("Header Structure (hypothesis):\n")
        rpt.write("  Offset 0x00: Magic (4 bytes) = D4 76 8E 4B\n")
        rpt.write("  Offset 0x04: Version (4 bytes, LE) = typically 3\n")
        rpt.write("  Offset 0x08: Sample Rate (4 bytes, LE) = typically 48000 (0xBB80)\n")
        rpt.write("  Offset 0x0C: Unknown (4 bytes) = often 0\n")
        rpt.write("  Offset 0x10: Data Size (4 bytes, LE) = size of audio data\n")
        rpt.write("  Offset 0x14: Unknown (4 bytes)\n")
        rpt.write("  Offset 0x18: Unknown (4 bytes)\n")
        rpt.write("  Offset 0x1C: Unknown (4 bytes)\n")
        rpt.write("  Offset 0x20: Audio Data starts\n\n")
        rpt.write(f"Total files analyzed: {len(all_results)}\n")

        # Stats
        valid = [r for r in all_results if 'error' not in r]
        if valid:
            sizes = [r['file_size'] for r in valid]
            data_sizes = [r['audio_data_size'] for r in valid]
            rpt.write(f"Valid files: {len(valid)}\n")
            rpt.write(f"File size range: {min(sizes):,} - {max(sizes):,} bytes\n")
            rpt.write(f"Audio data size range: {min(data_sizes):,} - {max(data_sizes):,} bytes\n")
            rpt.write(f"Sample rates: {sorted(set(r['sample_rate'] for r in valid))}\n")
            rpt.write(f"Versions: {sorted(set(r['version'] for r in valid))}\n")

    log(f"\nReport written to: {REPORT_FILE}")
    log("=" * 60)
    log("AMA Format Analysis Complete")
    log("=" * 60)

if __name__ == '__main__':
    main()
#!/usr/bin/env python3
"""
Payback 3 - Speech.pack Analysis and Extraction
Analyzes the PBSP container format and extracts audio entries.
"""

import os
import struct
import csv
from pathlib import Path
from datetime import datetime

SPEECH_PACK_PATH = Path(r"C:\Users\Lambordiover\Downloads\platform-tools-latest-windows\platform-tools\Payback3_Extraction\APK_Contents\base\assets\Data\Speech.pack")
OUTPUT_DIR = Path(r"C:\Users\Lambordiover\Downloads\platform-tools-latest-windows\platform-tools\Payback3_Extraction\Extracted\Speech")
ANALYSIS_DIR = Path(r"C:\Users\Lambordiover\Downloads\platform-tools-latest-windows\platform-tools\Payback3_Extraction\Analysis\File_Formats")
LOG_DIR = Path(r"C:\Users\Lambordiover\Downloads\platform-tools-latest-windows\platform-tools\Payback3_Extraction\Analysis\Logs")

OUTPUT_DIR.mkdir(parents=True, exist_ok=True)
ANALYSIS_DIR.mkdir(parents=True, exist_ok=True)
LOG_DIR.mkdir(parents=True, exist_ok=True)

LOG_FILE = LOG_DIR / f"speech_pack_{datetime.now().strftime('%Y%m%d_%H%M%S')}.log"
REPORT_FILE = ANALYSIS_DIR / "speech_pack_analysis.txt"
ENTRIES_CSV = ANALYSIS_DIR / "speech_pack_entries.csv"

def log(msg):
    print(msg)
    with open(LOG_FILE, 'a', encoding='utf-8') as f:
        f.write(msg + '\n')

def read_header(f):
    """Read and parse the Speech.pack header."""
    # Read first 12 bytes: magic (4) + version (4) + num_entries (4)
    header = f.read(12)
    if len(header) < 12:
        return None

    magic, version, num_entries = struct.unpack('<I I I', header)
    return {
        'magic': magic,
        'magic_bytes': struct.pack('<I', magic),
        'version': version,
        'num_entries': num_entries,
    }

def read_entry(f, entry_size=36):
    """Read a single directory entry."""
    data = f.read(entry_size)
    if len(data) < entry_size:
        return None

    # Hypothesis: 28 bytes name + 4 bytes offset + 4 bytes size
    name_bytes = data[:28]
    offset = struct.unpack('<I', data[28:32])[0]
    size = struct.unpack('<I', data[32:36])[0]

    # Clean name (null-terminated)
    name = name_bytes.split(b'\x00')[0].decode('ascii', errors='ignore')

    return {
        'raw_name': name_bytes,
        'name': name,
        'offset': offset,
        'size': size,
    }

def analyze_speech_pack():
    log(f"Analyzing Speech.pack: {SPEECH_PACK_PATH}")
    log(f"File size: {SPEECH_PACK_PATH.stat().st_size:,} bytes")

    with open(SPEECH_PACK_PATH, 'rb') as f:
        # Read header
        header = read_header(f)
        if not header:
            log("ERROR: Could not read header")
            return

        log(f"Header: Magic={header['magic_bytes']} (0x{header['magic']:08X}), Version={header['version']}, Entries={header['num_entries']}")

        # Verify magic is PBSP
        if header['magic_bytes'] != b'PBSP':
            log(f"WARNING: Unexpected magic: {header['magic_bytes']}")

        # Read all entries
        entries = []
        for i in range(header['num_entries']):
            entry = read_entry(f)
            if not entry:
                log(f"ERROR: Could not read entry {i}")
                break
            entries.append(entry)

            if i < 10:  # Log first 10 entries
                log(f"  Entry {i}: name='{entry['name']}', offset={entry['offset']:,}, size={entry['size']:,}")

        log(f"Read {len(entries)} entries")

        # Validate entries
        log("\nValidating entries...")
        issues = []
        data_start = 12 + header['num_entries'] * 36
        log(f"Expected data start offset: {data_start:,} (0x{data_start:X})")

        prev_end = data_start
        for i, entry in enumerate(entries):
            # Check offset alignment
            if entry['offset'] < data_start:
                issues.append(f"Entry {i} '{entry['name']}': offset {entry['offset']} before data start {data_start}")

            # Check for overlaps
            if entry['offset'] < prev_end:
                issues.append(f"Entry {i} '{entry['name']}': offset {entry['offset']} overlaps previous entry (ended at {prev_end})")

            # Check size
            if entry['size'] == 0:
                issues.append(f"Entry {i} '{entry['name']}': zero size")

            # Check if offset + size exceeds file size
            file_size = SPEECH_PACK_PATH.stat().st_size
            if entry['offset'] + entry['size'] > file_size:
                issues.append(f"Entry {i} '{entry['name']}': extends beyond file (offset+size={entry['offset']+entry['size']:,} > {file_size:,})")

            prev_end = max(prev_end, entry['offset'] + entry['size'])

        # Check gaps
        sorted_entries = sorted(entries, key=lambda e: e['offset'])
        for i in range(len(sorted_entries) - 1):
            gap = sorted_entries[i+1]['offset'] - (sorted_entries[i]['offset'] + sorted_entries[i]['size'])
            if gap > 0:
                log(f"  Gap of {gap} bytes between '{sorted_entries[i]['name']}' and '{sorted_entries[i+1]['name']}'")

        if issues:
            log(f"\nFound {len(issues)} issues:")
            for issue in issues[:20]:
                log(f"  {issue}")
            if len(issues) > 20:
                log(f"  ... and {len(issues) - 20} more")
        else:
            log("No issues found - all entries valid!")

        # Analyze entry names for patterns
        log("\nEntry name analysis:")
        name_lengths = [len(e['name']) for e in entries]
        log(f"  Name length: min={min(name_lengths)}, max={max(name_lengths)}, avg={sum(name_lengths)/len(name_lengths):.1f}")

        # Check extensions in names
        ext_counts = {}
        for e in entries:
            if '.' in e['name']:
                ext = e['name'].split('.')[-1].lower()
                ext_counts[ext] = ext_counts.get(ext, 0) + 1
        log(f"  Extensions found: {ext_counts}")

        # Sample audio data from first few entries
        log("\nSampling audio data from first 5 entries...")
        for i, entry in enumerate(entries[:5]):
            f.seek(entry['offset'])
            sample = f.read(min(64, entry['size']))
            hex_sample = ' '.join(f'{b:02X}' for b in sample[:32])
            log(f"  Entry {i} '{entry['name']}': {hex_sample}...")

            # Check for known audio signatures
            if sample.startswith(b'RIFF'):
                log(f"    -> RIFF/WAV header detected")
            elif sample.startswith(b'OggS'):
                log(f"    -> OGG header detected")
            elif sample.startswith(b'fLaC'):
                log(f"    -> FLAC header detected")
            elif sample.startswith(b'ID3') or sample[0:2] == b'\xFF\xFB' or sample[0:2] == b'\xFF\xF3':
                log(f"    -> MP3 header detected")
            elif sample[:4] == b'D4\x76\x8E\x4B':
                log(f"    -> AMA container detected (D4 76 8E 4B)")
            else:
                log(f"    -> Unknown audio format")

        # Write entries CSV
        with open(ENTRIES_CSV, 'w', newline='', encoding='utf-8') as csvfile:
            writer = csv.writer(csvfile)
            writer.writerow(['index', 'name', 'offset', 'size', 'offset_hex', 'size_hex'])
            for i, entry in enumerate(entries):
                writer.writerow([i, entry['name'], entry['offset'], entry['size'],
                               f"0x{entry['offset']:X}", f"0x{entry['size']:X}"])

        log(f"\nEntries CSV written to: {ENTRIES_CSV}")

        # Write detailed report
        with open(REPORT_FILE, 'w', encoding='utf-8') as rpt:
            rpt.write(f"Speech.pack Analysis Report\n")
            rpt.write(f"============================\n\n")
            rpt.write(f"File: {SPEECH_PACK_PATH}\n")
            rpt.write(f"Size: {SPEECH_PACK_PATH.stat().st_size:,} bytes\n")
            rpt.write(f"Date: {datetime.now()}\n\n")
            rpt.write(f"Header:\n")
            rpt.write(f"  Magic: {header['magic_bytes']} (0x{header['magic']:08X})\n")
            rpt.write(f"  Version: {header['version']}\n")
            rpt.write(f"  Num Entries: {header['num_entries']}\n")
            rpt.write(f"  Header Size: 12 bytes\n")
            rpt.write(f"  Entry Size: 36 bytes\n")
            rpt.write(f"  Directory Size: {header['num_entries'] * 36:,} bytes\n")
            rpt.write(f"  Data Start Offset: {data_start:,} (0x{data_start:X})\n\n")
            rpt.write(f"Validation:\n")
            rpt.write(f"  Issues Found: {len(issues)}\n")
            for issue in issues:
                rpt.write(f"  - {issue}\n")
            rpt.write(f"\nEntry Name Stats:\n")
            rpt.write(f"  Min Length: {min(name_lengths)}\n")
            rpt.write(f"  Max Length: {max(name_lengths)}\n")
            rpt.write(f"  Avg Length: {sum(name_lengths)/len(name_lengths):.1f}\n")
            rpt.write(f"  Extensions: {ext_counts}\n")

        log(f"Report written to: {REPORT_FILE}")

        return entries, data_start

def extract_entries(entries, data_start):
    """Extract all entries to individual files."""
    log("\nExtracting entries...")
    extracted = 0
    failed = 0

    with open(SPEECH_PACK_PATH, 'rb') as f:
        for i, entry in enumerate(entries):
            if entry['size'] == 0:
                log(f"  Skipping entry {i} '{entry['name']}': zero size")
                continue

            if entry['offset'] + entry['size'] > SPEECH_PACK_PATH.stat().st_size:
                log(f"  Skipping entry {i} '{entry['name']}': exceeds file bounds")
                failed += 1
                continue

            f.seek(entry['offset'])
            data = f.read(entry['size'])

            if len(data) != entry['size']:
                log(f"  ERROR: Entry {i} '{entry['name']}': read {len(data)} bytes, expected {entry['size']}")
                failed += 1
                continue

            # Determine output filename
            safe_name = entry['name'].replace('/', '_').replace('\\', '_')
            if not safe_name:
                safe_name = f"entry_{i:04d}"

            out_path = OUTPUT_DIR / safe_name

            # Handle duplicates
            counter = 1
            original_out = out_path
            while out_path.exists():
                stem = original_out.stem
                suffix = original_out.suffix
                out_path = OUTPUT_DIR / f"{stem}_{counter}{suffix}"
                counter += 1

            try:
                with open(out_path, 'wb') as out:
                    out.write(data)
                extracted += 1

                if extracted <= 10 or extracted % 500 == 0:
                    log(f"  Extracted: {out_path.name} ({entry['size']:,} bytes)")
            except Exception as e:
                log(f"  ERROR writing {out_path}: {e}")
                failed += 1

    log(f"\nExtraction complete: {extracted} extracted, {failed} failed")
    return extracted, failed

def identify_audio_formats():
    """Identify audio formats in extracted files."""
    log("\nIdentifying audio formats in extracted files...")

    format_counts = {}
    for f in OUTPUT_DIR.iterdir():
        if f.is_file():
            with open(f, 'rb') as fp:
                sample = fp.read(16)

            fmt = "Unknown"
            if sample.startswith(b'RIFF'):
                fmt = "WAV/RIFF"
            elif sample.startswith(b'OggS'):
                fmt = "OGG"
            elif sample.startswith(b'fLaC'):
                fmt = "FLAC"
            elif sample.startswith(b'ID3') or sample[0:2] in (b'\xFF\xFB', b'\xFF\xF3'):
                fmt = "MP3"
            elif sample[:4] == b'\xD4\x76\x8E\x4B':
                fmt = "AMA"
            elif sample[:4] == b'PBSP':
                fmt = "PBSP (nested?)"

            format_counts[fmt] = format_counts.get(fmt, 0) + 1

            if format_counts[fmt] <= 3:
                log(f"  {f.name}: {fmt} - {' '.join(f'{b:02X}' for b in sample[:16])}")

    log(f"\nFormat distribution:")
    for fmt, count in sorted(format_counts.items(), key=lambda x: -x[1]):
        log(f"  {fmt}: {count}")

if __name__ == '__main__':
    log("=" * 60)
    log("Speech.pack Analysis Started")
    log("=" * 60)

    entries, data_start = analyze_speech_pack()

    if entries:
        extract_entries(entries, data_start)
        identify_audio_formats()

    log("=" * 60)
    log("Speech.pack Analysis Complete")
    log("=" * 60)
#!/usr/bin/env python3
"""
Payback 3 - Shader Pack Analysis (Shaders.pack, Loading.pack)
Analyzes the shader archive formats.
"""

import os
import struct
import csv
from pathlib import Path
from datetime import datetime

SHADER_DIR = Path(r"C:\Users\Lambordiover\Downloads\platform-tools-latest-windows\platform-tools\Payback3_Extraction\APK_Contents\base\assets\Shaders_SPIRV")
ANALYSIS_DIR = Path(r"C:\Users\Lambordiover\Downloads\platform-tools-latest-windows\platform-tools\Payback3_Extraction\Analysis\File_Formats")
LOG_DIR = Path(r"C:\Users\Lambordiover\Downloads\platform-tools-latest-windows\platform-tools\Payback3_Extraction\Analysis\Logs")
EXTRACT_DIR = Path(r"C:\Users\Lambordiover\Downloads\platform-tools-latest-windows\platform-tools\Payback3_Extraction\Extracted\Shaders")

ANALYSIS_DIR.mkdir(parents=True, exist_ok=True)
LOG_DIR.mkdir(parents=True, exist_ok=True)
EXTRACT_DIR.mkdir(parents=True, exist_ok=True)

LOG_FILE = LOG_DIR / f"shader_packs_{datetime.now().strftime('%Y%m%d_%H%M%S')}.log"
REPORT_FILE = ANALYSIS_DIR / "shader_packs_analysis.txt"

def log(msg):
    print(msg)
    with open(LOG_FILE, 'a', encoding='utf-8') as f:
        f.write(msg + '\n')

def analyze_loading_pack(filepath):
    """Analyze Loading.pack (PBL4 signature)."""
    try:
        with open(filepath, 'rb') as f:
            data = f.read()
    except Exception as e:
        return {'error': str(e)}

    log(f"\n--- {filepath.name} ---")
    log(f"Size: {len(data):,} bytes")
    log(f"First 128 bytes:")
    for i in range(0, min(128, len(data)), 16):
        chunk = data[i:i+16]
        hex_str = ' '.join(f'{b:02X}' for b in chunk)
        ascii_str = ''.join(chr(b) if 32 <= b < 127 else '.' for b in chunk)
        log(f"  {i:04X}: {hex_str:<48} {ascii_str}")

    # PBL4 signature at offset 0
    if data[:4] == b'PBL4':
        log("Magic: PBL4 confirmed")

        # Try to parse structure
        # PBL4 + version + count + entries?
        if len(data) >= 12:
            version = struct.unpack('<I', data[4:8])[0]
            count = struct.unpack('<I', data[8:12])[0]
            log(f"Version: {version}, Count: {count}")

            # Check for entries at offset 12
            entry_ptr = 12
            for i in range(min(count, 10)):
                if entry_ptr + 16 <= len(data):
                    entry = data[entry_ptr:entry_ptr+16]
                    name_ptr = struct.unpack('<I', entry[0:4])[0]
                    offset = struct.unpack('<I', entry[4:8])[0]
                    size = struct.unpack('<I', entry[8:12])[0]
                    flags = struct.unpack('<I', entry[12:16])[0]
                    log(f"  Entry {i}: name_ptr=0x{name_ptr:X}, offset={offset}, size={size}, flags=0x{flags:X}")
                    entry_ptr += 16
                else:
                    break

    # Search for SPIR-V magic (0x07230203)
    spirv_magic = b'\x03\x02\x23\x07'  # little endian
    positions = []
    for i in range(len(data) - 4):
        if data[i:i+4] == spirv_magic:
            positions.append(i)

    if positions:
        log(f"\nSPIR-V modules found at {len(positions)} positions:")
        for pos in positions[:20]:
            # Read SPIR-V header
            if pos + 20 <= len(data):
                hdr = data[pos:pos+20]
                magic = struct.unpack('<I', hdr[0:4])[0]
                version = struct.unpack('<I', hdr[4:8])[0]
                generator = struct.unpack('<I', hdr[8:12])[0]
                bound = struct.unpack('<I', hdr[12:16])[0]
                schema = struct.unpack('<I', hdr[16:20])[0]
                log(f"  0x{pos:X}: magic=0x{magic:08X}, version=0x{version:08X}, generator=0x{generator:08X}, bound={bound}, schema=0x{schema:08X}")
    else:
        log("\nNo SPIR-V magic (0x07230203) found in file")

    # Search for other common shader signatures
    for sig, name in [
        (b'\x07\x23\x02\x03', 'SPIR-V (BE)'),
        (b'VK_', 'Vulkan'),
        (b'GLSL', 'GLSL'),
        (b'#version', 'GLSL version'),
        (b'precision', 'GLSL precision'),
        (b'attribute', 'GLSL attribute'),
        (b'varying', 'GLSL varying'),
        (b'uniform', 'GLSL uniform'),
    ]:
        pos = data.find(sig)
        if pos >= 0:
            log(f"Found {name} at offset 0x{pos:X}")

    return {'file': filepath.name, 'size': len(data)}

def analyze_shaders_pack(filepath):
    """Analyze Shaders.pack (unknown signature 5D 00 00 80)."""
    try:
        with open(filepath, 'rb') as f:
            data = f.read()
    except Exception as e:
        return {'error': str(e)}

    log(f"\n--- {filepath.name} ---")
    log(f"Size: {len(data):,} bytes")
    log(f"First 256 bytes:")
    for i in range(0, min(256, len(data)), 16):
        chunk = data[i:i+16]
        hex_str = ' '.join(f'{b:02X}' for b in chunk)
        ascii_str = ''.join(chr(b) if 32 <= b < 127 else '.' for b in chunk)
        log(f"  {i:04X}: {hex_str:<48} {ascii_str}")

    # Signature: 5D 00 00 80
    log(f"Magic: {data[:4].hex()}")

    # Try parsing as archive
    # 5D 00 00 80 = 0x8000005D (little endian) or 0x5D000080 (big endian)
    magic_le = struct.unpack('<I', data[:4])[0]
    magic_be = struct.unpack('>I', data[:4])[0]
    log(f"Magic LE: 0x{magic_le:08X}, BE: 0x{magic_be:08X}")

    # Search for SPIR-V
    spirv_magic = b'\x03\x02\x23\x07'
    positions = []
    for i in range(len(data) - 4):
        if data[i:i+4] == spirv_magic:
            positions.append(i)

    if positions:
        log(f"\nSPIR-V modules found at {len(positions)} positions:")
        for pos in positions[:30]:
            if pos + 20 <= len(data):
                hdr = data[pos:pos+20]
                magic = struct.unpack('<I', hdr[0:4])[0]
                version = struct.unpack('<I', hdr[4:8])[0]
                generator = struct.unpack('<I', hdr[8:12])[0]
                bound = struct.unpack('<I', hdr[12:16])[0]
                schema = struct.unpack('<I', hdr[16:20])[0]
                log(f"  0x{pos:X}: magic=0x{magic:08X}, version=0x{version:08X}, generator=0x{generator:08X}, bound={bound}")
    else:
        log("\nNo SPIR-V magic found")

    # Search for PBL4 or other pack signatures inside
    for sig, name in [(b'PBL4', 'PBL4'), (b'PBSP', 'PBSP'), (b'TCMA', 'TCMA')]:
        pos = data.find(sig)
        if pos >= 0:
            log(f"Found {sig.decode()} at offset 0x{pos:X}")

    # Try to find string table or names
    # Look for null-terminated strings
    strings = []
    i = 0
    while i < min(len(data), 10000):
        if 32 <= data[i] < 127:
            start = i
            while i < len(data) and 32 <= data[i] < 127:
                i += 1
            if i < len(data) and data[i] == 0:
                s = data[start:i].decode('ascii')
                if len(s) > 3:
                    strings.append((start, s))
                i += 1
            else:
                i = start + 1
        else:
            i += 1

    if strings:
        log(f"\nFound {len(strings)} potential strings (first 20):")
        for offset, s in strings[:20]:
            log(f"  0x{offset:X}: {s}")

    return {'file': filepath.name, 'size': len(data)}

def main():
    log("=" * 60)
    log("Shader Pack Analysis Started")
    log("=" * 60)

    loading_pack = SHADER_DIR / "Loading.pack"
    shaders_pack = SHADER_DIR / "Shaders.pack"

    if loading_pack.exists():
        analyze_loading_pack(loading_pack)
    else:
        log(f"NOT FOUND: {loading_pack}")

    if shaders_pack.exists():
        analyze_shaders_pack(shaders_pack)
    else:
        log(f"NOT FOUND: {shaders_pack}")

    log("=" * 60)
    log("Shader Pack Analysis Complete")
    log("=" * 60)

if __name__ == '__main__':
    main()
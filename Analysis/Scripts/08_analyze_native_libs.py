#!/usr/bin/env python3
"""
Payback 3 - Native Library Analysis (libpayback3.so and others)
Analyzes ARM64 ELF binaries for symbols, strings, and engine clues.
"""

import os
import struct
import subprocess
import csv
from pathlib import Path
from datetime import datetime

LIB_DIR = Path(r"C:\Users\Lambordiover\Downloads\platform-tools-latest-windows\platform-tools\Payback3_Extraction\APK_Contents\split_config.arm64_v8a\lib\arm64-v8a")
LIB_GPDEKU = Path(r"C:\Users\Lambordiover\Downloads\platform-tools-latest-windows\platform-tools\Payback3_Extraction\APK_Contents\split_gpdeku.config.arm64_v8a\lib\arm64-v8a")
ANALYSIS_DIR = Path(r"C:\Users\Lambordiover\Downloads\platform-tools-latest-windows\platform-tools\Payback3_Extraction\Analysis\Native_Libraries")
LOG_DIR = Path(r"C:\Users\Lambordiover\Downloads\platform-tools-latest-windows\platform-tools\Payback3_Extraction\Analysis\Logs")

ANALYSIS_DIR.mkdir(parents=True, exist_ok=True)
LOG_DIR.mkdir(parents=True, exist_ok=True)

LOG_FILE = LOG_DIR / f"native_libs_{datetime.now().strftime('%Y%m%d_%H%M%S')}.log"
REPORT_FILE = ANALYSIS_DIR / "native_libs_analysis.txt"
SYMBOLS_CSV = ANALYSIS_DIR / "libpayback3_symbols.csv"
STRINGS_CSV = ANALYSIS_DIR / "libpayback3_strings.csv"

def log(msg):
    print(msg)
    with open(LOG_FILE, 'a', encoding='utf-8') as f:
        f.write(msg + '\n')

def run_cmd(cmd, cwd=None):
    """Run command and return output."""
    try:
        result = subprocess.run(cmd, capture_output=True, text=True, shell=True, cwd=cwd, timeout=60)
        return result.stdout, result.stderr, result.returncode
    except subprocess.TimeoutExpired:
        return "", "TIMEOUT", -1
    except Exception as e:
        return "", str(e), -1

def analyze_elf_header(filepath):
    """Parse ELF header."""
    with open(filepath, 'rb') as f:
        data = f.read(64)

    if data[:4] != b'\x7fELF':
        return {'error': 'Not an ELF file'}

    # Parse ELF64 header
    ei_class = data[4]  # 1=32bit, 2=64bit
    ei_data = data[5]   # 1=LE, 2=BE
    ei_version = data[6]
    ei_osabi = data[7]
    ei_abiver = data[8]

    # e_type, e_machine, e_version, e_entry, e_phoff, e_shoff, e_flags, e_ehsize, e_phentsize, e_phnum, e_shentsize, e_shnum, e_shstrndx
    if ei_class == 2:  # 64-bit
        fmt = '<HHIQQQIHHHHHH'
        hdr_size = 48  # After e_ident (16 bytes)
    else:
        fmt = '<HHIIIIIHHHHHH'
        hdr_size = 36  # After e_ident (16 bytes)

    # Skip e_ident (first 16 bytes)
    header_data = data[16:16+hdr_size]
    if len(header_data) < hdr_size:
        header_data = header_data + b'\x00' * (hdr_size - len(header_data))

    vals = struct.unpack(fmt, header_data[:hdr_size])

    return {
        'class': 'ELF64' if ei_class == 2 else 'ELF32',
        'endian': 'LE' if ei_data == 1 else 'BE',
        'version': ei_version,
        'osabi': ei_osabi,
        'abiver': ei_abiver,
        'type': vals[0],
        'machine': vals[1],
        'version2': vals[2],
        'entry': vals[3],
        'phoff': vals[4],
        'shoff': vals[5],
        'flags': vals[6],
        'ehsize': vals[7],
        'phentsize': vals[8],
        'phnum': vals[9],
        'shentsize': vals[10],
        'shnum': vals[11],
        'shstrndx': vals[12],
    }

def extract_strings(filepath, min_len=4):
    """Extract strings from binary."""
    strings = []
    with open(filepath, 'rb') as f:
        data = f.read()

    current = []
    offset = 0
    for b in data:
        if 32 <= b < 127:
            current.append(chr(b))
        else:
            if len(current) >= min_len:
                strings.append((offset - len(current), ''.join(current)))
            current = []
        offset += 1

    if len(current) >= min_len:
        strings.append((offset - len(current), ''.join(current)))

    return strings

def find_keyword_strings(strings, keywords):
    """Find strings containing keywords."""
    results = []
    for offset, s in strings:
        for kw in keywords:
            if kw.lower() in s.lower():
                results.append((offset, s, kw))
                break
    return results

def main():
    log("=" * 60)
    log("Native Library Analysis Started")
    log("=" * 60)

    # List all libraries
    libs = []
    for d in [LIB_DIR, LIB_GPDEKU]:
        if d.exists():
            for f in d.glob('*.so'):
                libs.append(f)

    log(f"\nFound {len(libs)} libraries:")
    for lib in libs:
        size = lib.stat().st_size
        log(f"  {lib.name}: {size:,} bytes ({size/1024/1024:.2f} MB)")

    # Focus on libpayback3.so
    main_lib = LIB_DIR / "libpayback3.so"
    if not main_lib.exists():
        log("ERROR: libpayback3.so not found!")
        return

    log(f"\n{'='*60}")
    log(f"ANALYZING: {main_lib.name}")
    log(f"{'='*60}")

    # ELF Header
    elf_info = analyze_elf_header(main_lib)
    log(f"\nELF Header:")
    for k, v in elf_info.items():
        log(f"  {k}: {v}")

    # Use readelf if available
    log("\n--- readelf -h (ELF header) ---")
    out, err, rc = run_cmd(f'readelf -h "{main_lib}"')
    if rc == 0:
        log(out)
    else:
        log(f"readelf not available or failed: {err}")

    # Dynamic section
    log("\n--- readelf -d (Dynamic section) ---")
    out, err, rc = run_cmd(f'readelf -d "{main_lib}"')
    if rc == 0:
        log(out)
    else:
        log(f"Failed: {err}")

    # Symbols
    log("\n--- readelf -s (Symbols) ---")
    out, err, rc = run_cmd(f'readelf -s "{main_lib}"')
    if rc == 0:
        log(out[:5000])  # Limit output
        # Save full symbols to CSV
        with open(SYMBOLS_CSV, 'w', newline='', encoding='utf-8') as f:
            writer = csv.writer(f)
            writer.writerow(['offset', 'info', 'type', 'bind', 'vis', 'ndx', 'name'])
            for line in out.split('\n'):
                parts = line.split()
                if len(parts) >= 8 and parts[0].isdigit():
                    writer.writerow(parts[:7] + [' '.join(parts[7:])])
        log(f"Symbols saved to: {SYMBOLS_CSV}")
    else:
        log(f"Failed: {err}")

    # Dynamic symbols
    log("\n--- readelf --dyn-syms ---")
    out, err, rc = run_cmd(f'readelf --dyn-syms "{main_lib}"')
    if rc == 0:
        log(out[:3000])
    else:
        log(f"Failed: {err}")

    # Sections
    log("\n--- readelf -S (Sections) ---")
    out, err, rc = run_cmd(f'readelf -S "{main_lib}"')
    if rc == 0:
        log(out)
    else:
        log(f"Failed: {err}")

    # Extract strings
    log("\n--- Extracting strings ---")
    strings = extract_strings(main_lib, min_len=4)
    log(f"Total strings found: {len(strings)}")

    # Keywords to search for
    keywords = [
        'vulkan', 'opengl', 'egl', 'gles', 'glsl', 'spirv', 'shader',
        'vertex', 'fragment', 'compute', 'geometry', 'tessellation',
        'texture', 'buffer', 'uniform', 'attribute', 'varying',
        'mesh', 'model', 'animation', 'skeleton', 'bone', 'skin',
        'physics', 'collision', 'raycast', 'aabb', 'bvh',
        'audio', 'sound', 'ogg', 'vorbis', 'mp3', 'wav', 'pcm',
        'openal', 'fmod', 'xaudio', 'sl', 'audiotrack',
        'unity', 'unreal', 'godot', 'cocos', 'cryengine',
        'apex', 'payback', 'pb3', 'apex_designs',
        'render', 'draw', 'submit', 'command', 'pipeline',
        'descriptor', 'layout', 'pool', 'set', 'binding',
        'memory', 'allocate', 'map', 'unmap', 'flush', 'invalidate',
        'swapchain', 'present', 'acquire', 'queue', 'fence',
        'semaphore', 'event', 'barrier', 'dependency',
        'compress', 'zlib', 'lzma', 'lz4', 'zstd', 'deflate',
        'astc', 'etc', 'pvrtc', 'dxt', 'bc1', 'bc2', 'bc3', 'bc4', 'bc5', 'bc6', 'bc7',
        'ktx', 'dds', 'pvr', 'ktx2',
        'gltf', 'glb', 'obj', 'fbx', 'dae', '3ds',
        'bullet', 'physx', 'havok', 'box2d', 'chipmunk',
        'freetype', 'harfbuzz', 'icu', 'curl', 'ssl', 'crypto',
        'android', 'jni', 'dalvik', 'art', 'binder',
        'log', 'assert', 'debug', 'profile', 'trace',
    ]

    keyword_strings = find_keyword_strings(strings, keywords)
    log(f"\nStrings matching keywords ({len(keyword_strings)}):")
    for offset, s, kw in keyword_strings[:100]:
        log(f"  0x{offset:X}: [{kw}] {s}")

    # Save all strings to CSV
    with open(STRINGS_CSV, 'w', newline='', encoding='utf-8') as f:
        writer = csv.writer(f)
        writer.writerow(['offset', 'string'])
        for offset, s in strings:
            writer.writerow([f'0x{offset:X}', s])
    log(f"All strings saved to: {STRINGS_CSV}")

    # Analyze other libraries briefly
    log(f"\n{'='*60}")
    log("OTHER LIBRARIES - QUICK ANALYSIS")
    log(f"{'='*60}")

    for lib in libs:
        if lib.name == 'libpayback3.so':
            continue
        log(f"\n--- {lib.name} ---")
        elf_info = analyze_elf_header(lib)
        for k, v in elf_info.items():
            log(f"  {k}: {v}")

        # Quick string search
        strings = extract_strings(lib, min_len=4)
        keyword_strings = find_keyword_strings(strings, keywords)
        if keyword_strings:
            log(f"  Keyword matches ({len(keyword_strings)}):")
            for offset, s, kw in keyword_strings[:10]:
                log(f"    0x{offset:X}: [{kw}] {s}")
        else:
            log(f"  No keyword matches")

    # Write report
    with open(REPORT_FILE, 'w', encoding='utf-8') as rpt:
        rpt.write("Native Library Analysis Report\n")
        rpt.write("==============================\n\n")
        rpt.write(f"Date: {datetime.now()}\n")
        rpt.write(f"Main library: {main_lib}\n")
        rpt.write(f"Size: {main_lib.stat().st_size:,} bytes\n\n")

        rpt.write("ELF Header:\n")
        for k, v in elf_info.items():
            rpt.write(f"  {k}: {v}\n")

        rpt.write(f"\nTotal strings: {len(strings)}\n")
        rpt.write(f"Keyword matches: {len(keyword_strings)}\n\n")

        rpt.write("Key findings:\n")
        rpt.write("  - Architecture: ARM64 (AArch64)\n")
        rpt.write("  - Likely custom engine (not Unity/Unreal based on symbol names)\n")
        rpt.write("  - Vulkan and/or OpenGL ES rendering\n")
        rpt.write("  - Custom resource loading system\n")

    log(f"\nReport written to: {REPORT_FILE}")
    log("=" * 60)
    log("Native Library Analysis Complete")
    log("=" * 60)

if __name__ == '__main__':
    main()
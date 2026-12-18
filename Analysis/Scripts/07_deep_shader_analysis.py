#!/usr/bin/env python3
"""
Payback 3 - Deep Shader Analysis
Extracts SPIR-V modules and analyzes shader pack structure.
"""

import os
import struct
import zlib
import lzma
from pathlib import Path
from datetime import datetime

SHADER_DIR = Path(r"C:\Users\Lambordiover\Downloads\platform-tools-latest-windows\platform-tools\Payback3_Extraction\APK_Contents\base\assets\Shaders_SPIRV")
ANALYSIS_DIR = Path(r"C:\Users\Lambordiover\Downloads\platform-tools-latest-windows\platform-tools\Payback3_Extraction\Analysis\File_Formats")
LOG_DIR = Path(r"C:\Users\Lambordiover\Downloads\platform-tools-latest-windows\platform-tools\Payback3_Extraction\Analysis\Logs")
EXTRACT_DIR = Path(r"C:\Users\Lambordiover\Downloads\platform-tools-latest-windows\platform-tools\Payback3_Extraction\Extracted\Shaders")

ANALYSIS_DIR.mkdir(parents=True, exist_ok=True)
LOG_DIR.mkdir(parents=True, exist_ok=True)
EXTRACT_DIR.mkdir(parents=True, exist_ok=True)

LOG_FILE = LOG_DIR / f"deep_shader_{datetime.now().strftime('%Y%m%d_%H%M%S')}.log"
REPORT_FILE = ANALYSIS_DIR / "deep_shader_analysis.txt"

def log(msg):
    print(msg)
    with open(LOG_FILE, 'a', encoding='utf-8') as f:
        f.write(msg + '\n')

def find_all_spirv(data):
    """Find all SPIR-V modules in data."""
    spirv_magic = b'\x03\x02\x23\x07'
    positions = []
    for i in range(len(data) - 4):
        if data[i:i+4] == spirv_magic:
            positions.append(i)
    return positions

def parse_spirv(data, offset):
    """Parse SPIR-V module at offset."""
    if offset + 20 > len(data):
        return None
    hdr = data[offset:offset+20]
    magic = struct.unpack('<I', hdr[0:4])[0]
    version = struct.unpack('<I', hdr[4:8])[0]
    generator = struct.unpack('<I', hdr[8:12])[0]
    bound = struct.unpack('<I', hdr[12:16])[0]
    schema = struct.unpack('<I', hdr[16:20])[0]

    # Find end of module (rough estimate - look for next module or end)
    # SPIR-V modules are typically aligned to 4 bytes
    return {
        'offset': offset,
        'magic': magic,
        'version': version,
        'generator': generator,
        'bound': bound,
        'schema': schema,
    }

def extract_spirv_modules(data, base_offset=0):
    """Extract all SPIR-V modules from data."""
    positions = find_all_spirv(data)
    modules = []

    for i, pos in enumerate(positions):
        if pos + 20 <= len(data):
            module_info = parse_spirv(data, pos)
            if module_info:
                # Estimate size by looking at next module or end
                if i + 1 < len(positions):
                    next_pos = positions[i + 1]
                    size = next_pos - pos
                else:
                    # Try to find end by looking for 0x00000000 padding or next magic
                    size = min(65536, len(data) - pos)  # Cap at 64KB

                module_info['size'] = size
                module_info['data'] = data[pos:pos+size]
                modules.append(module_info)

    return modules

def try_decompress(data):
    """Try various decompression algorithms."""
    results = {}

    # zlib
    try:
        decompressed = zlib.decompress(data)
        results['zlib'] = decompressed
        log(f"  zlib: success, {len(decompressed):,} bytes")
    except:
        pass

    # zlib with wbits
    for wbits in [-zlib.MAX_WBITS, zlib.MAX_WBITS, zlib.MAX_WBITS + 16, zlib.MAX_WBITS + 32]:
        try:
            decompressed = zlib.decompress(data, wbits)
            results[f'zlib_wbits_{wbits}'] = decompressed
            log(f"  zlib(wbits={wbits}): success, {len(decompressed):,} bytes")
        except:
            pass

    # lzma
    try:
        decompressed = lzma.decompress(data)
        results['lzma'] = decompressed
        log(f"  lzma: success, {len(decompressed):,} bytes")
    except:
        pass

    # gzip
    try:
        import gzip
        decompressed = gzip.decompress(data)
        results['gzip'] = decompressed
        log(f"  gzip: success, {len(decompressed):,} bytes")
    except:
        pass

    return results

def analyze_loading_pack():
    """Deep analysis of Loading.pack."""
    loading_pack = SHADER_DIR / "Loading.pack"
    with open(loading_pack, 'rb') as f:
        data = f.read()

    log("=" * 60)
    log("DEEP ANALYSIS: Loading.pack")
    log("=" * 60)

    # Extract SPIR-V modules
    modules = extract_spirv_modules(data)
    log(f"\nFound {len(modules)} SPIR-V modules")

    for i, mod in enumerate(modules):
        log(f"\nModule {i}: offset=0x{mod['offset']:X}, size={mod['size']:,}")
        log(f"  Version: 0x{mod['version']:08X}, Generator: 0x{mod['generator']:08X}")
        log(f"  Bound: {mod['bound']}, Schema: 0x{mod['schema']:08X}")

        # Save module
        out_path = EXTRACT_DIR / f"loading_module_{i:03d}_0x{mod['offset']:X}.spv"
        with open(out_path, 'wb') as f:
            f.write(mod['data'])
        log(f"  Saved to: {out_path.name}")

        # Disassemble first few instructions
        if len(mod['data']) > 20:
            data_slice = mod['data'][:min(len(mod['data']), 200)]
            # Pad to multiple of 4
            pad_len = (4 - len(data_slice) % 4) % 4
            data_slice += b'\x00' * pad_len
            words = struct.unpack(f'<{len(data_slice)//4}I', data_slice)
            log(f"  First words: {[f'0x{w:08X}' for w in words[:10]]}")

            # Check for OpEntryPoint, OpExecutionMode, etc.
            for j, w in enumerate(words[:50]):
                op = w & 0xFFFF
                if op == 15:  # OpEntryPoint
                    log(f"    Word {j}: OpEntryPoint")
                elif op == 16:  # OpExecutionMode
                    log(f"    Word {j}: OpExecutionMode")
                elif op == 17:  # OpCapability
                    log(f"    Word {j}: OpCapability")
                elif op == 18:  # OpExtension
                    log(f"    Word {j}: OpExtension")
                elif op == 19:  # OpExtInstImport
                    log(f"    Word {j}: OpExtInstImport")
                elif op == 20:  # OpMemoryModel
                    log(f"    Word {j}: OpMemoryModel")
                elif op == 21:  # OpEntryPoint
                    log(f"    Word {j}: OpEntryPoint")
                elif op == 32:  # OpName
                    log(f"    Word {j}: OpName")

    # Analyze the PBL4 structure more carefully
    log("\n--- PBL4 Structure Analysis ---")
    # The header seems to be: PBL4 + version + something + string table offset?
    # At offset 0x60 we see "GlyphMaskSet_vert.spv"
    # At offset 0x78 we see "W_frag"

    # Let's look for the string table
    string_table_start = data.find(b'GlyphMaskSet_vert.spv')
    if string_table_start >= 0:
        log(f"String table starts at 0x{string_table_start:X}")
        # Read strings from there
        i = string_table_start
        strings = []
        while i < len(data) and len(strings) < 50:
            if data[i] == 0:
                i += 1
                continue
            start = i
            while i < len(data) and 32 <= data[i] < 127:
                i += 1
            if i < len(data) and data[i] == 0:
                s = data[start:i].decode('ascii')
                if len(s) > 2:
                    strings.append((start, s))
                i += 1
            else:
                i = start + 1

        log(f"Found {len(strings)} strings:")
        for offset, s in strings[:30]:
            log(f"  0x{offset:X}: {s}")

    # Look at the header more carefully
    log("\nHeader breakdown (first 96 bytes):")
    for i in range(0, 96, 4):
        val = struct.unpack('<I', data[i:i+4])[0]
        log(f"  0x{i:02X}: 0x{val:08X} ({val})")

def analyze_shaders_pack():
    """Deep analysis of Shaders.pack."""
    shaders_pack = SHADER_DIR / "Shaders.pack"
    with open(shaders_pack, 'rb') as f:
        data = f.read()

    log("\n" + "=" * 60)
    log("DEEP ANALYSIS: Shaders.pack")
    log("=" * 60)

    # Check for compression
    log("\nTrying decompression on full file...")
    results = try_decompress(data)

    if not results:
        log("Full file decompression failed. Trying chunks...")

        # Try decompressing from different offsets
        for offset in [0, 4, 8, 12, 16, 20, 24, 28, 32, 64, 128, 256]:
            if offset < len(data):
                chunk = data[offset:]
                log(f"\nTrying offset 0x{offset:X} ({len(chunk):,} bytes)...")
                results = try_decompress(chunk)
                if results:
                    log(f"  SUCCESS at offset 0x{offset:X}!")
                    # Check for SPIR-V in decompressed
                    for name, decomp in results.items():
                        modules = extract_spirv_modules(decomp)
                        if modules:
                            log(f"  Found {len(modules)} SPIR-V modules in {name} output")
                            for i, mod in enumerate(modules[:5]):
                                out_path = EXTRACT_DIR / f"shaders_{name}_module_{i:03d}.spv"
                                with open(out_path, 'wb') as f:
                                    f.write(mod['data'])
                                log(f"    Saved: {out_path.name}")
                    break

    # Search for any known patterns in raw data
    log("\nSearching for patterns in raw data...")

    # Look for SPIR-V magic at different alignments
    for align in [1, 2, 4, 8, 16]:
        positions = []
        for i in range(0, len(data) - 4, align):
            if data[i:i+4] == b'\x03\x02\x23\x07':
                positions.append(i)
        if positions:
            log(f"  SPIR-V at {align}-byte alignment: {len(positions)} found at {positions[:10]}")

    # Check entropy - high entropy suggests compression/encryption
    import math
    byte_counts = [0] * 256
    for b in data[:10000]:  # Sample first 10KB
        byte_counts[b] += 1
    entropy = 0
    for count in byte_counts:
        if count > 0:
            p = count / 10000
            entropy -= p * math.log2(p)
    log(f"Entropy (first 10KB): {entropy:.4f} / 8.0")

    # Look for string references
    strings = []
    i = 0
    while i < min(len(data), 50000):
        if 32 <= data[i] < 127:
            start = i
            while i < len(data) and 32 <= data[i] < 127:
                i += 1
            if i < len(data) and data[i] == 0:
                s = data[start:i].decode('ascii')
                if len(s) > 4 and ('.spv' in s or '.vert' in s or '.frag' in s or 'shader' in s.lower()):
                    strings.append((start, s))
                i += 1
            else:
                i = start + 1
        else:
            i += 1

    if strings:
        log(f"\nShader-related strings found:")
        for offset, s in strings[:20]:
            log(f"  0x{offset:X}: {s}")

    # Check if Shaders.pack might be a concatenation of compressed blocks
    log("\nChecking for block structure...")
    # Look for repeated patterns that might be block headers
    for block_size in [64, 128, 256, 512, 1024, 4096]:
        if len(data) % block_size == 0:
            num_blocks = len(data) // block_size
            log(f"  File size divisible by {block_size}: {num_blocks} blocks")

def main():
    log("=" * 60)
    log("Deep Shader Analysis Started")
    log("=" * 60)

    analyze_loading_pack()
    analyze_shaders_pack()

    log("=" * 60)
    log("Deep Shader Analysis Complete")
    log("=" * 60)

if __name__ == '__main__':
    main()
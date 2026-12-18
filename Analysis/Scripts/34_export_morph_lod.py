#!/usr/bin/env python3
"""
Export Morph Targets (GCR1/GCM1) and LOD Data (GCL1) to JSON/GLTF
"""

import os
import struct
import json
from pathlib import Path

ASSETS_DIR = Path(r"C:\Users\Lambordiover\Downloads\platform-tools-latest-windows\platform-tools\Payback3_Extraction\APK_Contents\base\assets")
OUTPUT_DIR = Path(r"C:\Users\Lambordiover\Downloads\platform-tools-latest-windows\platform-tools\Payback3_Extraction\Extracted\Morph_LOD")
OUTPUT_DIR.mkdir(parents=True, exist_ok=True)

def parse_gcr1_gcm1(filepath):
    """Parse GCR1 (ObjMorphData) or GCM1 (VehicleMorphData)"""
    with open(filepath, 'rb') as f:
        data = f.read()

    if len(data) < 48:
        return None

    # Header: 48 bytes (12 uint32s)
    hdr = data[:48]
    vals = [struct.unpack('<I', hdr[i:i+4])[0] for i in range(0, 48, 4)]

    magic = vals[0]
    version = vals[1]
    count = vals[2]  # Number of morph vertices/deltas

    # Remaining fields (layout differs from GCV1/GCS1)
    field_3 = vals[3]
    field_4 = vals[4]
    field_5 = vals[5]
    field_6 = vals[6]
    field_7 = vals[7]
    field_8 = vals[8]
    field_9 = vals[9]
    field_10 = vals[10]
    field_11 = vals[11]  # Possibly data size or flags

    morph_data = data[48:]

    return {
        'magic': f'{magic:08X}',
        'magic_str': ''.join(chr((magic >> (8*i)) & 0xFF) for i in range(4)),
        'version': version,
        'count': count,
        'field_3': field_3,
        'field_4': field_4,
        'field_5': field_5,
        'field_6': field_6,
        'field_7': field_7,
        'field_8': field_8,
        'field_9': field_9,
        'field_10': field_10,
        'field_11': field_11,
        'data_size': len(morph_data),
        'bytes_per_vert': len(morph_data) / count if count > 0 else 0
    }

def parse_gcl1(filepath):
    """Parse GCL1 (ReducedLodData)"""
    with open(filepath, 'rb') as f:
        data = f.read()

    if len(data) < 48:
        return None

    hdr = data[:48]
    vals = [struct.unpack('<I', hdr[i:i+4])[0] for i in range(0, 48, 4)]

    magic = vals[0]
    version = vals[1]
    num_entries = vals[2]  # 61 LOD entries
    field_3 = vals[3]
    field_4 = vals[4]
    field_5 = vals[5]
    field_6 = vals[6]
    field_7 = vals[7]
    field_8 = vals[8]
    field_9 = vals[9]
    field_10 = vals[10]
    field_11 = vals[11]

    lod_data = data[48:]

    # Parse entry table: 61 entries of 24 bytes (6 uint32s each)
    entries = []
    entry_size = 24
    for i in range(num_entries):
        offset = i * entry_size
        if offset + entry_size <= len(lod_data):
            entry_vals = [struct.unpack('<I', lod_data[offset+j:offset+j+4])[0] for j in range(0, entry_size, 4)]
            entries.append({
                'index': i,
                'field_0': entry_vals[0],  # Vertex data offset
                'field_1': entry_vals[1],  # Index data offset?
                'field_2': entry_vals[2],  # Unknown
                'field_3': entry_vals[3],  # Unknown
                'field_4': entry_vals[4],  # LOD level / triangle count
                'field_5': entry_vals[5],  # Data block offset
            })

    entry_table_size = num_entries * entry_size
    data_blocks = lod_data[entry_table_size:]

    return {
        'magic': f'{magic:08X}',
        'magic_str': ''.join(chr((magic >> (8*i)) & 0xFF) for i in range(4)),
        'version': version,
        'num_entries': num_entries,
        'field_3': field_3,
        'field_4': field_4,
        'field_5': field_5,
        'field_6': field_6,
        'field_7': field_7,
        'field_8': field_8,
        'field_9': field_9,
        'field_10': field_10,
        'field_11': field_11,
        'entry_table_size': entry_table_size,
        'data_blocks_size': len(data_blocks),
        'entries': entries
    }

def analyze_morph_data(morph_data, count):
    """Analyze morph data format (quantized deltas)"""
    # Try different interpretations
    as_int8 = [struct.unpack('b', bytes([b]))[0] for b in morph_data[:min(256, len(morph_data))]]
    as_uint8 = [b for b in morph_data[:min(256, len(morph_data))]]
    as_int16 = [struct.unpack('<h', morph_data[i:i+2])[0] for i in range(0, min(256, len(morph_data)), 2)]
    as_uint16 = [struct.unpack('<H', morph_data[i:i+2])[0] for i in range(0, min(256, len(morph_data)), 2)]

    return {
        'first_256_int8': as_int8,
        'first_256_uint8': as_uint8,
        'first_128_int16': as_int16,
        'first_128_uint16': as_uint16,
        'min_int8': min(as_int8) if as_int8 else 0,
        'max_int8': max(as_int8) if as_int8 else 0,
        'min_int16': min(as_int16) if as_int16 else 0,
        'max_int16': max(as_int16) if as_int16 else 0,
    }

def main():
    print("=== Exporting Morph Targets and LOD Data ===\n")

    # GCR1 - ObjMorphData.dat
    print("Parsing ObjMorphData.dat (GCR1)...")
    gcr1 = parse_gcr1_gcm1(ASSETS_DIR / 'Data/Additional/ObjMorphData.dat')
    if gcr1:
        with open(OUTPUT_DIR / 'ObjMorphData.json', 'w') as f:
            json.dump(gcr1, f, indent=2)

        # Analyze morph data
        with open(ASSETS_DIR / 'Data/Additional/ObjMorphData.dat', 'rb') as f:
            data = f.read()
        morph_analysis = analyze_morph_data(data[48:], gcr1['count'])
        gcr1['morph_analysis'] = morph_analysis

        print(f"  Magic: {gcr1['magic_str']} (0x{gcr1['magic']})")
        print(f"  Version: {gcr1['version']}")
        print(f"  Count: {gcr1['count']:,}")
        print(f"  Data size: {gcr1['data_size']:,} bytes")
        print(f"  Bytes/vert: {gcr1['bytes_per_vert']:.2f}")
        print(f"  Int8 range: [{morph_analysis['min_int8']}, {morph_analysis['max_int8']}]")
        print(f"  Int16 range: [{morph_analysis['min_int16']}, {morph_analysis['max_int16']}]")

    # GCM1 - VehicleMorphData.dat
    print("\nParsing VehicleMorphData.dat (GCM1)...")
    gcm1 = parse_gcr1_gcm1(ASSETS_DIR / 'Data/Additional/VehicleMorphData.dat')
    if gcm1:
        with open(OUTPUT_DIR / 'VehicleMorphData.json', 'w') as f:
            json.dump(gcm1, f, indent=2)

        with open(ASSETS_DIR / 'Data/Additional/VehicleMorphData.dat', 'rb') as f:
            data = f.read()
        morph_analysis = analyze_morph_data(data[48:], gcm1['count'])
        gcm1['morph_analysis'] = morph_analysis

        print(f"  Magic: {gcm1['magic_str']} (0x{gcm1['magic']})")
        print(f"  Version: {gcm1['version']}")
        print(f"  Count: {gcm1['count']:,}")
        print(f"  Data size: {gcm1['data_size']:,} bytes")
        print(f"  Bytes/vert: {gcm1['bytes_per_vert']:.2f}")
        print(f"  Int8 range: [{morph_analysis['min_int8']}, {morph_analysis['max_int8']}]")
        print(f"  Int16 range: [{morph_analysis['min_int16']}, {morph_analysis['max_int16']}]")

    # GCL1 - ReducedLodData.dat
    print("\nParsing ReducedLodData.dat (GCL1)...")
    gcl1 = parse_gcl1(ASSETS_DIR / 'Data/Additional/ReducedLodData.dat')
    if gcl1:
        with open(OUTPUT_DIR / 'ReducedLodData.json', 'w') as f:
            json.dump(gcl1, f, indent=2)

        print(f"  Magic: {gcl1['magic_str']} (0x{gcl1['magic']})")
        print(f"  Version: {gcl1['version']}")
        print(f"  Num entries: {gcl1['num_entries']}")
        print(f"  Entry table size: {gcl1['entry_table_size']:,} bytes")
        print(f"  Data blocks size: {gcl1['data_blocks_size']:,} bytes")

        # Print first few entries
        print("\n  First 10 entries:")
        for e in gcl1['entries'][:10]:
            print(f"    {e['index']:2d}: v_off={e['field_0']:>8}, i_off={e['field_1']:>8}, "
                  f"unk2={e['field_2']:>8}, unk3={e['field_3']:>8}, "
                  f"lod={e['field_4']:>5}, data_off={e['field_5']:>8}")

    print("\n=== Export complete ===")

if __name__ == "__main__":
    main()
#!/usr/bin/env python3
"""
Parse animation files (ObjCharacterAnim*.dat, VehicleAnimData.dat)
and structure files (ObjStructureSkinned.dat, ObjMeshEnvParts.dat).
"""

import os
import struct
import json
import numpy as np
from pathlib import Path

ASSETS_DIR = Path(r"C:\Users\Lambordiover\Downloads\platform-tools-latest-windows\platform-tools\Payback3_Extraction\APK_Contents\base\assets")
OUTPUT_DIR = Path(r"C:\Users\Lambordiover\Downloads\platform-tools-latest-windows\platform-tools\Payback3_Extraction\Extracted\GLTF_Complete")
OUTPUT_DIR.mkdir(parents=True, exist_ok=True)

def parse_animation_file(filepath):
    """Parse animation file format: uint32 count + 0x60000000 magic + int16 data."""
    with open(filepath, 'rb') as f:
        data = f.read()

    if len(data) < 8:
        return None

    # First 8 bytes: count + magic
    count = struct.unpack('<I', data[0:4])[0]
    magic = struct.unpack('<I', data[4:8])[0]

    print(f"  {filepath.name}: count={count}, magic={hex(magic)} ({magic})")

    # Remaining data is int16
    anim_data = data[8:]
    if len(anim_data) % 2 != 0:
        print(f"  WARNING: Odd data size ({len(anim_data)}), truncating last byte")
        anim_data = anim_data[:-1]

    num_int16 = len(anim_data) // 2
    values = struct.unpack(f'<{num_int16}h', anim_data)

    print(f"  Data size: {len(anim_data)} bytes, {num_int16} int16 values")
    print(f"  Value range: {min(values)} to {max(values)}")

    # Try to interpret as frames × bones × components
    # Common formats:
    # - Quaternion (4) + Position (3) = 7 per bone per frame
    # - Matrix (12) per bone per frame
    # - Euler (3) + Position (3) = 6 per bone per frame

    # Try to find reasonable bone/frame counts
    for bones in [57, 56, 55, 50, 48, 45, 40, 35, 30, 28, 25, 20]:
        for components in [7, 6, 8, 12, 16]:
            if num_int16 % (bones * components) == 0:
                frames = num_int16 // (bones * components)
                if 1 <= frames <= 10000:
                    print(f"    Possible: {frames} frames × {bones} bones × {components} components")

    # Also check if first few values look like frame counts or bone counts
    print(f"  First 32 values: {values[:32]}")

    return {
        'count': count,
        'magic': magic,
        'num_values': num_int16,
        'values': values[:1000],  # Store first 1000 for analysis
        'value_range': (min(values), max(values)),
    }

def parse_structure_file(filepath, entry_size=30):
    """Parse structure file: 5-dword header + N×entry_size uint32 entries."""
    with open(filepath, 'rb') as f:
        data = f.read()

    if len(data) < 20:
        return None

    header = [struct.unpack('<I', data[i:i+4])[0] for i in range(0, 20, 4)]
    remaining = data[20:]
    entry_bytes = entry_size * 4

    if len(remaining) % entry_bytes != 0:
        print(f"  WARNING: Remaining data not multiple of {entry_bytes}")
        return None

    entry_count = len(remaining) // entry_bytes
    entries = []
    for i in range(entry_count):
        offset = i * entry_bytes
        entry = [struct.unpack('<I', remaining[offset+j:offset+j+4])[0] for j in range(0, entry_bytes, 4)]
        entries.append(entry)

    print(f"  {filepath.name}: header={header}")
    print(f"  Entries: {entry_count} × {entry_size} uint32")
    print(f"  First 3 entries:")
    for j, e in enumerate(entries[:3]):
        print(f"    [{j}]: {e}")

    # Analyze entry fields
    if entries:
        print(f"  Field ranges:")
        for f in range(entry_size):
            vals = [e[f] for e in entries]
            print(f"    Field {f}: {min(vals)} - {max(vals)} (unique: {len(set(vals))})")

    return {
        'header': header,
        'entry_count': entry_count,
        'entry_size': entry_size,
        'entries': entries,
    }

def parse_obj_structure_skinned(filepath):
    """Parse ObjStructureSkinned.dat - 8 uint32 per entry."""
    return parse_structure_file(filepath, entry_size=8)

def main():
    print("=== Parsing Animation and Structure Files ===\n")

    # 1. Animation files
    print("1. Animation Files:")
    anim_files = [
        'ObjCharacterAnimFemale.dat',
        'ObjCharacterAnimMale.dat',
        'VehicleAnimData.dat',
    ]

    animations = {}
    for fname in anim_files:
        fpath = ASSETS_DIR / 'Data/Additional' / fname
        if fpath.exists():
            print(f"\n  {fname}:")
            animations[fname] = parse_animation_file(fpath)
        else:
            print(f"  {fname}: NOT FOUND")

    # 2. Structure files
    print("\n\n2. Structure Files:")
    struct_files = [
        ('ObjStructureSkinned.dat', 8),
        ('ObjMeshEnvParts.dat', 30),
    ]

    structures = {}
    for fname, entry_size in struct_files:
        fpath = ASSETS_DIR / 'Data/Additional' / fname
        if fpath.exists():
            print(f"\n  {fname}:")
            structures[fname] = parse_structure_file(fpath, entry_size)
        else:
            print(f"  {fname}: NOT FOUND")

    # 3. Save analysis
    analysis = {
        'animations': {},
        'structures': {},
    }

    for name, data in animations.items():
        if data:
            analysis['animations'][name] = {
                'count': data['count'],
                'magic': data['magic'],
                'num_values': data['num_values'],
                'value_range': data['value_range'],
                'first_100_values': data['values'][:100],
            }

    for name, data in structures.items():
        if data:
            analysis['structures'][name] = {
                'header': data['header'],
                'entry_count': data['entry_count'],
                'entry_size': data['entry_size'],
                'first_10_entries': data['entries'][:10],
            }

    with open(OUTPUT_DIR / 'Animation_Structure_Analysis.json', 'w') as f:
        json.dump(analysis, f, indent=2)

    print(f"\n\nSaved analysis to {OUTPUT_DIR / 'Animation_Structure_Analysis.json'}")
    print("\n=== Parsing Complete ===")

if __name__ == '__main__':
    main()
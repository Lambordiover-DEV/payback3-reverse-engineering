#!/usr/bin/env python3
"""
Parse ObjStructure*.dat scene graph files and ObjCharacterAnim*.dat / VehicleAnimData.dat animation files.
"""

import struct
import json
import os

BASE_PATH = r"C:/Users/Lambordiover/Downloads/platform-tools-latest-windows/platform-tools/Payback3_Extraction/APK_Contents/base/assets/Data/Additional"
OUTPUT_DIR = r"C:/Users/Lambordiover/Downloads/platform-tools-latest-windows/platform-tools/Payback3_Extraction/Extracted/GLTF_Complete"

def parse_structure_file(filepath, name):
    """Parse a structure file with 5-dword header + N×30 uint32 entries."""
    with open(filepath, 'rb') as f:
        data = f.read()

    if len(data) < 20:
        return None

    # 5-dword header
    header = [struct.unpack('<I', data[i:i+4])[0] for i in range(0, 20, 4)]
    remaining = data[20:]

    # Check if remaining divides by 120 (30 uint32)
    if len(remaining) % 120 == 0:
        entry_count = len(remaining) // 120
        entry_size = 30
    elif len(remaining) % 32 == 0:
        entry_count = len(remaining) // 32
        entry_size = 8
    elif len(remaining) % 16 == 0:
        entry_count = len(remaining) // 16
        entry_size = 4
    else:
        entry_count = 0
        entry_size = 0

    entries = []
    for i in range(entry_count):
        offset = i * entry_size * 4
        entry = [struct.unpack('<I', remaining[offset+j:offset+j+4])[0] for j in range(0, entry_size*4, 4)]
        entries.append(entry)

    result = {
        'name': name,
        'header': {
            'dword0': header[0],
            'dword1': header[1],
            'dword2': header[2],
            'dword3': header[3],
            'dword4': header[4],
        },
        'entry_count': entry_count,
        'entry_size': entry_size,
        'entries': entries
    }

    return result

def parse_animation_file(filepath, name):
    """Parse animation file format."""
    with open(filepath, 'rb') as f:
        data = f.read()

    if len(data) < 4:
        return None

    count = struct.unpack('<I', data[0:4])[0]

    # Parse as int16 array after the first uint32
    int16_data = []
    remaining_bytes = len(data) - 4
    # Handle odd byte count
    for i in range(0, remaining_bytes - (remaining_bytes % 2), 2):
        int16_data.append(struct.unpack('<h', data[4+i:4+i+2])[0])
    if remaining_bytes % 2 == 1:
        print(f"  WARNING: Odd byte count ({remaining_bytes}), ignoring last byte")

    # Check for the 0,0,0,24576 pattern at int16 indices 2,3,4,5
    has_magic = False
    if len(int16_data) >= 6:
        if int16_data[2] == 0 and int16_data[3] == 0 and int16_data[4] == 0 and int16_data[5] == 24576:
            has_magic = True

    result = {
        'name': name,
        'file_size': len(data),
        'count': count,
        'int16_count': len(int16_data),
        'has_magic_pattern': has_magic,
        'first_12_int16': int16_data[:12] if len(int16_data) >= 12 else int16_data,
    }

    # Try to find frame/bone structure
    # If count is frame count, check divisibility
    data_int16 = len(int16_data)
    if count > 0:
        per_frame = data_int16 // count
        rem = data_int16 % count
        result['per_frame_int16'] = per_frame
        result['remainder'] = rem

        # Check common bone transform sizes
        for bones in [57, 56, 127, 108, 96, 72, 64, 48, 32, 28, 24, 16, 14, 12, 10, 8]:
            for per_bone in [7, 8, 9, 10, 11, 12]:
                if per_frame == bones * per_bone:
                    result.setdefault('possible_formats', []).append({
                        'bones': bones,
                        'int16_per_bone': per_bone,
                        'frames': count
                    })

    return result

def main():
    os.makedirs(OUTPUT_DIR, exist_ok=True)

    # Parse structure files
    structure_files = [
        'ObjStructure.dat',
        'ObjStructureSkinned.dat',
        'ObjStructureMap.dat',
        'ObjStructureEnv.dat',
        'ObjMeshEnvParts.dat',
    ]

    print("=== Parsing Structure Files ===")
    structures = {}
    for fname in structure_files:
        fpath = os.path.join(BASE_PATH, fname)
        if os.path.exists(fpath):
            print(f"Parsing {fname}...")
            result = parse_structure_file(fpath, fname)
            if result:
                structures[fname] = result
                print(f"  Header: {result['header']}")
                print(f"  Entries: {result['entry_count']} x {result['entry_size']} uint32")
            else:
                print(f"  Failed to parse")
        else:
            print(f"  File not found: {fname}")

    # Save structure data
    with open(os.path.join(OUTPUT_DIR, 'Structure_Files.json'), 'w') as f:
        json.dump(structures, f, indent=2)
    print(f"\nSaved Structure_Files.json")

    # Parse animation files
    anim_files = [
        'ObjCharacterAnimFemale.dat',
        'ObjCharacterAnimMale.dat',
        'VehicleAnimData.dat',
    ]

    print("\n=== Parsing Animation Files ===")
    animations = {}
    for fname in anim_files:
        fpath = os.path.join(BASE_PATH, fname)
        if os.path.exists(fpath):
            print(f"Parsing {fname}...")
            result = parse_animation_file(fpath, fname)
            if result:
                animations[fname] = result
                print(f"  Count: {result['count']}")
                print(f"  Int16 count: {result['int16_count']}")
                print(f"  Has magic pattern: {result['has_magic_pattern']}")
                print(f"  First 12 int16: {result['first_12_int16']}")
                if 'possible_formats' in result:
                    for fmt in result['possible_formats']:
                        print(f"  Possible: {fmt['frames']} frames x {fmt['bones']} bones x {fmt['int16_per_bone']} int16")
            else:
                print(f"  Failed to parse")
        else:
            print(f"  File not found: {fname}")

    # Save animation data
    with open(os.path.join(OUTPUT_DIR, 'Animation_Files.json'), 'w') as f:
        json.dump(animations, f, indent=2)
    print(f"\nSaved Animation_Files.json")

    # Analyze ObjMeshEnvParts.dat entries in detail (matches 30 uint32 format)
    if 'ObjMeshEnvParts.dat' in structures:
        env_parts = structures['ObjMeshEnvParts.dat']
        print(f"\n=== ObjMeshEnvParts.dat Analysis ===")
        print(f"Entry count: {env_parts['entry_count']}")
        print(f"First entry: {env_parts['entries'][0]}")
        print(f"Last entry: {env_parts['entries'][-1]}")

        # Check if entries reference vertex/index offsets
        # Each entry has 30 uint32 - could be transform + references
        for i, entry in enumerate(env_parts['entries'][:5]):
            print(f"  Entry {i}: {entry}")

if __name__ == '__main__':
    main()
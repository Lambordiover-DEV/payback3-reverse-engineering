#!/usr/bin/env python3
"""
Parse ObjMeshEnvParts.dat (969 entries × 30 uint32) for scene graph reconstruction.
Also parse ObjStructureSkinned.dat (884 entries × 8 uint32).
"""

import os
import struct
import json
import numpy as np
from pathlib import Path

ASSETS_DIR = Path(r"C:\Users\Lambordiover\Downloads\platform-tools-latest-windows\platform-tools\Payback3_Extraction\APK_Contents\base\assets")
OUTPUT_DIR = Path(r"C:\Users\Lambordiover\Downloads\platform-tools-latest-windows\platform-tools\Payback3_Extraction\Extracted\GLTF_Complete")

def parse_structure_file(filepath, entry_size, name):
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

    print(f"\n{name}:")
    print(f"  Header: {header}")
    print(f"  Magic: {hex(header[0])} = {chr(header[0]&0xFF)}{chr((header[0]>>8)&0xFF)}{chr((header[0]>>16)&0xFF)}{chr((header[0]>>24)&0xFF)}")
    print(f"  Entries: {entry_count} × {entry_size} uint32")

    # Analyze field ranges
    if entries:
        entries_arr = np.array(entries, dtype=np.uint32)
        print(f"  Field analysis:")
        for f in range(entry_size):
            vals = entries_arr[:, f]
            unique = len(np.unique(vals))
            print(f"    Field {f:2d}: min={vals.min():10d} max={vals.max():10d} unique={unique:4d} "
                  f"({100*unique/entry_count:.1f}% unique)")

    return {
        'header': header,
        'entry_count': entry_count,
        'entry_size': entry_size,
        'entries': entries,
    }

def analyze_objmesh_env_parts(data):
    """Deep analysis of ObjMeshEnvParts.dat entries."""
    entries = data['entries']
    entries_arr = np.array(entries, dtype=np.uint32)

    print("\n=== ObjMeshEnvParts Deep Analysis ===")

    # Field 0-2: Often mesh indices or pointers
    # Field 3-5: Often transform indices
    # Field 6-8: Often material indices
    # Field 9-11: Could be LOD indices
    # etc.

    # Check for patterns: many fields have full 32-bit range
    # This suggests they are indices/pointers into other tables

    # Look for fields that might be mesh references (smaller range)
    print("\nFields with limited range (likely indices):")
    for f in range(30):
        vals = entries_arr[:, f]
        unique = len(np.unique(vals))
        if unique < 5000:  # Less than ~5K unique = likely index table
            print(f"  Field {f}: {unique} unique values, range [{vals.min()}, {vals.max()}]")

    # Check for fields that might be flags (very few unique)
    print("\nFields with very few unique values (likely flags/enums):")
    for f in range(30):
        vals = entries_arr[:, f]
        unique = len(np.unique(vals))
        if unique < 50:
            print(f"  Field {f}: {unique} unique values = {sorted(np.unique(vals))[:20]}")

    # Check for hierarchical structure (parent/child)
    # Field 0 and 1 often form pairs
    print("\nField 0 vs Field 1 correlation (parent/child?):")
    pairs = list(zip(entries_arr[:100, 0], entries_arr[:100, 1]))
    for p in pairs[:10]:
        print(f"  {p[0]:10d} -> {p[1]:10d}")

    # Look at first 20 entries in detail
    print("\nFirst 20 entries (all 30 fields):")
    for i in range(min(20, len(entries))):
        e = entries[i]
        print(f"  [{i:3d}]: " + " ".join(f"{v:10d}" for v in e))

def analyze_objstructure_skinned(data):
    """Deep analysis of ObjStructureSkinned.dat entries."""
    entries = data['entries']
    entries_arr = np.array(entries, dtype=np.uint32)

    print("\n=== ObjStructureSkinned Deep Analysis ===")
    print(f"Entries: {len(entries)} × 8 fields")

    for f in range(8):
        vals = entries_arr[:, f]
        unique = len(np.unique(vals))
        print(f"  Field {f}: min={vals.min():10d} max={vals.max():10d} unique={unique:4d}")

    # Check if these reference ObjSkinnedVertData meshes (37,508 vertices)
    # Or reference ObjMeshEnvParts entries (969)

    print("\nFirst 20 entries:")
    for i in range(min(20, len(entries))):
        e = entries[i]
        print(f"  [{i:3d}]: " + " ".join(f"{v:10d}" for v in e))

def build_scene_graph(env_parts_data, struct_skinned_data):
    """Attempt to build scene hierarchy from both files."""
    print("\n=== Building Scene Graph ===")

    env_entries = np.array(env_parts_data['entries'], dtype=np.uint32)
    struct_entries = np.array(struct_skinned_data['entries'], dtype=np.uint32)

    # Hypothesis:
    # ObjMeshEnvParts = environment mesh instances (969)
    # ObjStructureSkinned = skinned mesh instances (884)
    # Both reference the same transform/material tables

    # Look for common index ranges
    print("Common index ranges between files:")
    for f_env in range(30):
        env_vals = set(env_entries[:, f_env])
        for f_struct in range(8):
            struct_vals = set(struct_entries[:, f_struct])
            intersection = env_vals & struct_vals
            if len(intersection) > 10:
                print(f"  Env field {f_env} ∩ Struct field {f_struct} = {len(intersection)} common values")
                print(f"    Sample: {sorted(list(intersection))[:10]}")

def main():
    print("=== Parsing Scene Graph Files ===\n")

    # Parse both files
    env_parts = parse_structure_file(
        ASSETS_DIR / 'Data/Additional/ObjMeshEnvParts.dat',
        30, 'ObjMeshEnvParts.dat')

    struct_skinned = parse_structure_file(
        ASSETS_DIR / 'Data/Additional/ObjStructureSkinned.dat',
        8, 'ObjStructureSkinned.dat')

    # Deep analysis
    if env_parts:
        analyze_objmesh_env_parts(env_parts)

    if struct_skinned:
        analyze_objstructure_skinned(struct_skinned)

    # Cross-reference
    if env_parts and struct_skinned:
        build_scene_graph(env_parts, struct_skinned)

    # Save analysis
    output = {}
    if env_parts:
        output['ObjMeshEnvParts'] = {
            'header': env_parts['header'],
            'entry_count': env_parts['entry_count'],
            'entry_size': env_parts['entry_size'],
            'first_10_entries': env_parts['entries'][:10],
        }
    if struct_skinned:
        output['ObjStructureSkinned'] = {
            'header': struct_skinned['header'],
            'entry_count': struct_skinned['entry_count'],
            'entry_size': struct_skinned['entry_size'],
            'first_10_entries': struct_skinned['entries'][:10],
        }

    with open(OUTPUT_DIR / 'Scene_Graph_Analysis.json', 'w') as f:
        json.dump(output, f, indent=2)

    print(f"\n\nSaved analysis to Scene_Graph_Analysis.json")
    print("=== Scene Graph Parse Complete ===")

if __name__ == '__main__':
    main()
#!/usr/bin/env python3
"""
Build scene graph from ObjMeshEnvParts.dat and ObjStructureSkinned.dat
by correlating pointer fields with known mesh/transform/material tables.

This script analyzes the static structure files and attempts to reconstruct
the scene hierarchy by matching pointer values to known data ranges.
"""

import os
import struct
import json
import numpy as np
from pathlib import Path

# Paths
APK_ASSETS = Path(r"C:\Users\Lambordiover\Downloads\platform-tools-latest-windows\platform-tools\Payback3_Extraction\APK_Contents\base\assets")
OUTPUT_DIR = Path(r"C:\Users\Lambordiover\Downloads\platform-tools-latest-windows\platform-tools\Payback3_Extraction\Extracted\GLTF_Complete")

# Known data ranges from previous analysis
# Vertex counts for mesh types
MESH_VERTEX_COUNTS = {
    'ObjSkinnedVertData': 37508,  # From GCS1
    'ObjEnvVertData': 3548057,    # Approx from field 0 min
}

# Triangle data files and their vertex counts (for modulo wrapping)
TRI_DATA_FILES = {
    'ObjEnvTriData': 3548057,      # Field 0 min in ObjMeshEnvParts
    'ObjCharacterTriData': 37508,  # Skinned mesh vertex count
}

# Structure file formats
STRUCTURES = {
    'ObjMeshEnvParts.dat': {
        'entry_size': 30,
        'expected_count': 969,
        'description': 'Environment mesh instances (static geometry)',
    },
    'ObjStructureSkinned.dat': {
        'entry_size': 8,
        'expected_count': 884,
        'description': 'Skinned mesh instances (characters/vehicles)',
    },
    'ObjStructureEnvProps.dat': {
        'entry_size': 8,  # Guessed
        'description': 'Environment props',
    },
    'ObjStructureListEnvParts.dat': {
        'entry_size': 8,  # Guessed
        'description': 'List of environment parts',
    },
    'ObjStructurePropPieces.dat': {
        'entry_size': 8,
        'description': 'Prop pieces',
    },
    'ObjStructurePerson.dat': {
        'entry_size': 8,
        'description': 'Person/character structures',
    },
    'ObjStructureWeapon.dat': {
        'entry_size': 8,
        'description': 'Weapon structures',
    },
    'ObjStructureTitles.dat': {
        'entry_size': 8,
        'description': 'Title structures',
    },
    'ObjStructureAutoturret.dat': {
        'entry_size': 8,
        'description': 'Autoturret structures',
    },
}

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
    print(f"  Header: {[hex(h) for h in header]}")
    print(f"  Magic: {hex(header[0])}")
    print(f"  Entries: {entry_count} × {entry_size} uint32")

    return {
        'header': header,
        'entry_count': entry_count,
        'entry_size': entry_size,
        'entries': entries,
    }

def analyze_pointer_fields(entries, entry_size, name):
    """Analyze pointer fields to identify likely references."""
    entries_arr = np.array(entries, dtype=np.uint32)

    print(f"\n=== {name} Pointer Field Analysis ===")

    # Categorize fields by value range
    for f in range(entry_size):
        vals = entries_arr[:, f]
        unique = len(np.unique(vals))
        min_v = vals.min()
        max_v = vals.max()

        # Categorize
        category = 'unknown'
        if max_v > 0x80000000:
            category = 'high_pointer'
        elif max_v > 0x1000000:
            category = 'medium_pointer'
        elif max_v > 100000:
            category = 'index_large'
        elif max_v > 10000:
            category = 'index_medium'
        else:
            category = 'index_small'

        # Check for zero values (null pointers)
        zero_count = np.sum(vals == 0)
        zero_pct = 100 * zero_count / len(vals)

        print(f"  Field {f:2d}: {category:15s} min={min_v:10d} max={max_v:10d} "
              f"unique={unique:4d} zeros={zero_count:3d} ({zero_pct:.1f}%)")

    return entries_arr

def find_common_references(env_arr, skinned_arr):
    """Find common values between environment and skinned structure fields."""
    print("\n=== Cross-Reference Analysis ===")

    common_found = False
    for f_env in range(env_arr.shape[1]):
        env_vals = set(env_arr[:, f_env])
        for f_sk in range(skinned_arr.shape[1]):
            sk_vals = set(skinned_arr[:, f_sk])
            intersection = env_vals & sk_vals
            if len(intersection) > 0:
                common_found = True
                print(f"  Env field {f_env:2d} ∩ Skinned field {f_sk:2d} = {len(intersection)} common values")
                if len(intersection) <= 20:
                    print(f"    Values: {sorted(intersection)}")
                else:
                    print(f"    Sample: {sorted(list(intersection))[:10]} ...")

    if not common_found:
        print("  No common values found between ObjMeshEnvParts and ObjStructureSkinned")
        print("  This suggests they reference separate table namespaces")

def correlate_with_mesh_data(env_arr, skinned_arr):
    """Correlate structure fields with known mesh data ranges."""
    print("\n=== Mesh Data Correlation ===")

    # Known vertex counts from geometry analysis
    # ObjSkinnedVertData (GCS1): 37,508 vertices
    # ObjEnvVertData: ~3.5M vertices (from field 0 min)

    skinned_vertex_count = 37508
    env_vertex_count = 3548057  # Approximate

    print(f"Known mesh vertex counts:")
    print(f"  Skinned (ObjSkinnedVertData): {skinned_vertex_count}")
    print(f"  Environment (ObjEnvVertData): {env_vertex_count}")

    # Check ObjStructureSkinned fields for indices into skinned mesh data
    print(f"\nObjStructureSkinned fields vs skinned vertex count ({skinned_vertex_count}):")
    for f in range(skinned_arr.shape[1]):
        vals = skinned_arr[:, f]
        # Count values that could be vertex indices (0 to vertex_count-1)
        valid_indices = np.sum((vals >= 0) & (vals < skinned_vertex_count))
        if valid_indices > 0:
            print(f"  Field {f}: {valid_indices}/{len(vals)} values in vertex index range")

    # Check ObjMeshEnvParts fields for indices into env mesh data
    print(f"\nObjMeshEnvParts fields vs env vertex count ({env_vertex_count}):")
    for f in range(env_arr.shape[1]):
        vals = env_arr[:, f]
        valid_indices = np.sum((vals >= 0) & (vals < env_vertex_count))
        if valid_indices > 0:
            print(f"  Field {f}: {valid_indices}/{len(vals)} values in vertex index range")

    # Check for triangle index ranges (with modulo wrapping)
    # Triangle indices are uint16, modulo vertex_count
    print(f"\nTriangle index correlation (uint16 modulo vertex_count):")
    tri_max = 65535
    for f in range(env_arr.shape[1]):
        vals = env_arr[:, f]
        # Values that could be triangle indices (0-65535)
        tri_indices = np.sum((vals >= 0) & (vals <= tri_max))
        if tri_indices > len(vals) * 0.1:  # At least 10% look like tri indices
            print(f"  Env Field {f}: {tri_indices}/{len(vals)} values in uint16 range")

def build_hierarchy_hypothesis(env_arr, skinned_arr):
    """Build hypothesis about scene hierarchy from field patterns."""
    print("\n=== Scene Graph Hypothesis ===")

    # Hypothesis: ObjMeshEnvParts entries represent placed environment meshes
    # Each entry has 30 fields, likely:
    # - Fields 0-2: Mesh reference (3 parts? LODs?)
    # - Fields 3-5: Transform reference (position/rotation/scale)
    # - Fields 6-8: Material reference
    # - Fields 9-11: LOD references
    # - Fields 12-14: Collision/physics
    # - Fields 15-17: Lighting/probes
    # - Fields 18-20: Visibility/culling
    # - Fields 21-23: Animation/state
    # - Fields 24-29: Extended data

    # ObjStructureSkinned entries represent placed skinned meshes
    # 8 fields likely:
    # - Field 0: Mesh reference (ObjSkinnedVertData index)
    # - Field 1: Skeleton/armature reference
    # - Field 2: Transform reference
    # - Field 3: Material reference
    # - Field 4: Animation controller
    # - Field 5: LOD reference
    # - Field 6: Physics/collision
    # - Field 7: Flags/state

    print("Hypothesized field mappings:")
    print("\nObjMeshEnvParts (30 fields):")
    hypothesized_env = {
        0: 'MeshRef_LOD0', 1: 'MeshRef_LOD1', 2: 'MeshRef_LOD2',
        3: 'TransformRef', 4: 'TransformRef_Prev', 5: 'TransformRef_Next',
        6: 'MaterialRef', 7: 'MaterialRef_2', 8: 'MaterialRef_3',
        9: 'LOD_Ref0', 10: 'LOD_Ref1', 11: 'LOD_Ref2',
        12: 'CollisionRef', 13: 'PhysicsRef', 14: 'NavMeshRef',
        15: 'LightProbeRef', 16: 'ReflectionProbeRef', 17: 'ShadowRef',
        18: 'VisibilityRef', 19: 'CullingRef', 20: 'LayerRef',
        21: 'AnimationRef', 22: 'StateRef', 23: 'EventRef',
        24: 'Ext0', 25: 'Ext1', 26: 'Ext2', 27: 'Ext3', 28: 'Ext4', 29: 'Ext5',
    }
    for f, name in hypothesized_env.items():
        if f < env_arr.shape[1]:
            vals = env_arr[:, f]
            print(f"  Field {f:2d} ({name:20s}): range [{vals.min():10d}, {vals.max():10d}] unique={len(np.unique(vals))}")

    print("\nObjStructureSkinned (8 fields):")
    hypothesized_sk = {
        0: 'SkinnedMeshRef', 1: 'SkeletonRef', 2: 'TransformRef',
        3: 'MaterialRef', 4: 'AnimControllerRef', 5: 'LODRef',
        6: 'CollisionRef', 7: 'Flags',
    }
    for f, name in hypothesized_sk.items():
        if f < skinned_arr.shape[1]:
            vals = skinned_arr[:, f]
            print(f"  Field {f:2d} ({name:20s}): range [{vals.min():10d}, {vals.max():10d}] unique={len(np.unique(vals))}")

def export_for_runtime_hook(env_data, skinned_data):
    """Export structure data in format suitable for Frida runtime hook."""
    output = {
        'ObjMeshEnvParts': {
            'header': env_data['header'],
            'entry_count': env_data['entry_count'],
            'entry_size': env_data['entry_size'],
            'entries': env_data['entries'][:100],  # First 100 for reference
        },
        'ObjStructureSkinned': {
            'header': skinned_data['header'],
            'entry_count': skinned_data['entry_count'],
            'entry_size': skinned_data['entry_size'],
            'entries': skinned_data['entries'][:100],
        },
        'field_hypothesis': {
            'ObjMeshEnvParts': {
                0: 'MeshRef_LOD0', 1: 'MeshRef_LOD1', 2: 'MeshRef_LOD2',
                3: 'TransformRef', 4: 'TransformRef_Prev', 5: 'TransformRef_Next',
                6: 'MaterialRef', 7: 'MaterialRef_2', 8: 'MaterialRef_3',
                9: 'LOD_Ref0', 10: 'LOD_Ref1', 11: 'LOD_Ref2',
                12: 'CollisionRef', 13: 'PhysicsRef', 14: 'NavMeshRef',
                15: 'LightProbeRef', 16: 'ReflectionProbeRef', 17: 'ShadowRef',
                18: 'VisibilityRef', 19: 'CullingRef', 20: 'LayerRef',
                21: 'AnimationRef', 22: 'StateRef', 23: 'EventRef',
                24: 'Ext0', 25: 'Ext1', 26: 'Ext2', 27: 'Ext3', 28: 'Ext4', 29: 'Ext5',
            },
            'ObjStructureSkinned': {
                0: 'SkinnedMeshRef', 1: 'SkeletonRef', 2: 'TransformRef',
                3: 'MaterialRef', 4: 'AnimControllerRef', 5: 'LODRef',
                6: 'CollisionRef', 7: 'Flags',
            }
        }
    }

    out_path = OUTPUT_DIR / 'Scene_Graph_Structure_Data.json'
    with open(out_path, 'w') as f:
        json.dump(output, f, indent=2)
    print(f"\nExported structure data to {out_path}")

def main():
    print("=== Building Scene Graph from Structure Files ===\n")

    # Parse both main structure files
    env_parts = parse_structure_file(
        APK_ASSETS / 'Data/Additional/ObjMeshEnvParts.dat',
        30, 'ObjMeshEnvParts.dat')

    struct_skinned = parse_structure_file(
        APK_ASSETS / 'Data/Additional/ObjStructureSkinned.dat',
        8, 'ObjStructureSkinned.dat')

    if not env_parts or not struct_skinned:
        print("Failed to parse structure files")
        return

    # Convert to numpy arrays
    env_arr = np.array(env_parts['entries'], dtype=np.uint32)
    skinned_arr = np.array(struct_skinned['entries'], dtype=np.uint32)

    # Analyze pointer fields
    analyze_pointer_fields(env_parts['entries'], 30, 'ObjMeshEnvParts')
    analyze_pointer_fields(struct_skinned['entries'], 8, 'ObjStructureSkinned')

    # Cross-reference
    find_common_references(env_arr, skinned_arr)

    # Correlate with mesh data
    correlate_with_mesh_data(env_arr, skinned_arr)

    # Build hierarchy hypothesis
    build_hierarchy_hypothesis(env_arr, skinned_arr)

    # Export for runtime hook
    export_for_runtime_hook(env_parts, struct_skinned)

    print("\n=== Scene Graph Build Complete ===")
    print("\nNext steps:")
    print("1. Run Frida hook (scene_graph_hook.js) on device/emulator")
    print("2. Load a level in-game to trigger structure parsing")
    print("3. Correlate runtime pointers with static structure data")
    print("4. Build transform/material table mappings")

if __name__ == '__main__':
    main()
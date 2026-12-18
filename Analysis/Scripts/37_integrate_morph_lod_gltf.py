#!/usr/bin/env python3
"""
Integrate morph targets (GCR1/GCM1) and LOD hierarchy (GCL1) into GLTF export.
Also parse ObjMeshEnvParts.dat for scene graph structure.
"""

import os
import struct
import json
import numpy as np
from pathlib import Path

ASSETS_DIR = Path(r"C:\Users\Lambordiover\Downloads\platform-tools-latest-windows\platform-tools\Payback3_Extraction\APK_Contents\base\assets")
OUTPUT_DIR = Path(r"C:\Users\Lambordiover\Downloads\platform-tools-latest-windows\platform-tools\Payback3_Extraction\Extracted\GLTF_Complete")
OUTPUT_DIR.mkdir(parents=True, exist_ok=True)

def read_gcr1_gcm1(filepath):
    """Read GCR1/GCM1 morph target data."""
    with open(filepath, 'rb') as f:
        data = f.read()

    if len(data) < 48:
        return None

    hdr = data[:48]
    vals = [struct.unpack('<I', hdr[i:i+4])[0] for i in range(0, 48, 4)]

    magic = vals[0]
    version = vals[1]
    count = vals[2]

    morph_data = data[48:]

    return {
        'magic': magic,
        'version': version,
        'count': count,
        'fields': vals[3:],
        'data': morph_data,
        'data_size': len(morph_data)
    }

def read_gcl1(filepath):
    """Read GCL1 LOD data."""
    with open(filepath, 'rb') as f:
        data = f.read()

    if len(data) < 48:
        return None

    hdr = data[:48]
    vals = [struct.unpack('<I', hdr[i:i+4])[0] for i in range(0, 48, 4)]

    magic = vals[0]
    version = vals[1]
    num_entries = vals[2]

    lod_data = data[48:]

    # Parse entry table: 24 bytes per entry (6 uint32)
    entries = []
    entry_size = 24
    for i in range(num_entries):
        offset = i * entry_size
        if offset + entry_size <= len(lod_data):
            entry_vals = [struct.unpack('<I', lod_data[offset+j:offset+j+4])[0] for j in range(0, entry_size, 4)]
            entries.append({
                'vert_off': entry_vals[0],
                'idx_off': entry_vals[1],
                'unk2': entry_vals[2],
                'unk3': entry_vals[3],
                'lod_level': entry_vals[4],
                'data_off': entry_vals[5],
            })

    entry_table_size = num_entries * entry_size
    data_blocks = lod_data[entry_table_size:]

    return {
        'magic': magic,
        'version': version,
        'num_entries': num_entries,
        'fields': vals[3:],
        'entries': entries,
        'data_blocks': data_blocks,
        'data_blocks_size': len(data_blocks)
    }

def parse_morph_deltas(morph_data, count, bytes_per_vert):
    """Parse morph target deltas from raw data."""
    # Based on analysis: ~1.09 bytes/vert for GCR1, ~0.46 for GCM1
    # Likely quantized int8 or int16 deltas

    if bytes_per_vert < 1.5:
        # int8 deltas (3 components = 3 bytes, but packed)
        # Try int8
        deltas = []
        for i in range(0, min(len(morph_data), count * 3), 3):
            if i + 2 < len(morph_data):
                dx = struct.unpack('b', bytes([morph_data[i]]))[0]
                dy = struct.unpack('b', bytes([morph_data[i+1]]))[0]
                dz = struct.unpack('b', bytes([morph_data[i+2]]))[0]
                deltas.append([dx, dy, dz])
        return np.array(deltas, dtype=np.int8)
    else:
        # int16 deltas
        deltas = []
        for i in range(0, min(len(morph_data), count * 6), 6):
            if i + 5 < len(morph_data):
                dx = struct.unpack('<h', morph_data[i:i+2])[0]
                dy = struct.unpack('<h', morph_data[i+2:i+4])[0]
                dz = struct.unpack('<h', morph_data[i+4:i+6])[0]
                deltas.append([dx, dy, dz])
        return np.array(deltas, dtype=np.int16)

def parse_objmesh_env_parts(filepath):
    """Parse ObjMeshEnvParts.dat - 5 dword header + N*30 uint32 entries."""
    with open(filepath, 'rb') as f:
        data = f.read()

    if len(data) < 20:
        return None

    header = [struct.unpack('<I', data[i:i+4])[0] for i in range(0, 20, 4)]
    remaining = data[20:]

    if len(remaining) % 120 != 0:
        return None

    entry_count = len(remaining) // 120
    entries = []
    for i in range(entry_count):
        offset = i * 120
        entry = [struct.unpack('<I', remaining[offset+j:offset+j+4])[0] for j in range(0, 120, 4)]
        entries.append(entry)

    return {
        'header': header,
        'entry_count': entry_count,
        'entries': entries
    }

def load_gltf_mesh(gltf_path, bin_path):
    """Load GLTF mesh data (positions, normals, uvs, etc.)."""
    with open(gltf_path, 'r') as f:
        gltf = json.load(f)

    with open(bin_path, 'rb') as f:
        bin_data = f.read()

    # Find position accessor
    pos_accessor = None
    pos_bv = None
    for i, acc in enumerate(gltf.get('accessors', [])):
        if acc.get('type') == 'VEC3' and acc.get('componentType') == 5126:  # FLOAT
            pos_accessor = (i, acc)
            pos_bv = gltf['bufferViews'][acc['bufferView']]
            break

    if not pos_accessor:
        return None

    idx, acc = pos_accessor
    byte_offset = pos_bv.get('byteOffset', 0) + acc.get('byteOffset', 0)
    count = acc['count']
    stride = pos_bv.get('byteStride', 12)

    positions = []
    for i in range(count):
        off = byte_offset + i * stride
        if off + 12 <= len(bin_data):
            x, y, z = struct.unpack('<fff', bin_data[off:off+12])
            positions.append([x, y, z])

    return {
        'gltf': gltf,
        'bin_data': bin_data,
        'positions': np.array(positions, dtype=np.float32),
        'pos_accessor_idx': idx,
        'pos_buffer_view': pos_bv,
        'pos_byte_offset': byte_offset,
        'pos_stride': stride
    }

def apply_morph_targets(base_positions, morph_deltas, morph_indices=None):
    """Apply morph target deltas to base positions."""
    if morph_indices is None:
        # Apply to first N vertices
        n = min(len(base_positions), len(morph_deltas))
        morphed = base_positions.copy()
        morphed[:n] = base_positions[:n] + morph_deltas[:n].astype(np.float32) * 0.01  # Scale factor
        return morphed
    else:
        morphed = base_positions.copy()
        for idx, delta in zip(morph_indices, morph_deltas):
            if idx < len(morphed):
                morphed[idx] += delta.astype(np.float32) * 0.01
        return morphed

def export_gltf_with_morphs(base_name, base_mesh, morph_deltas, output_path):
    """Export GLTF with morph targets."""
    # This is a simplified version - full implementation would add morph targets to GLTF
    pass

def main():
    print("=== Integrating Morph Targets and LODs into GLTF ===\n")

    # 1. Parse morph targets
    print("1. Parsing morph targets...")
    gcr1 = read_gcr1_gcm1(ASSETS_DIR / 'Data/Additional/ObjMorphData.dat')
    gcm1 = read_gcr1_gcm1(ASSETS_DIR / 'Data/Additional/VehicleMorphData.dat')

    if gcr1:
        print(f"   ObjMorphData (GCR1): {gcr1['count']:,} vertices, {gcr1['data_size']:,} bytes, {gcr1['data_size']/gcr1['count']:.3f} bytes/vert")
        # Parse deltas
        deltas = parse_morph_deltas(gcr1['data'], gcr1['count'], gcr1['data_size']/gcr1['count'])
        print(f"   Parsed {len(deltas)} morph deltas (int8)")
        print(f"   Delta range: [{deltas.min()}, {deltas.max()}]")
        gcr1['deltas'] = deltas

    if gcm1:
        print(f"   VehicleMorphData (GCM1): {gcm1['count']:,} vertices, {gcm1['data_size']:,} bytes, {gcm1['data_size']/gcm1['count']:.3f} bytes/vert")
        deltas = parse_morph_deltas(gcm1['data'], gcm1['count'], gcm1['data_size']/gcm1['count'])
        print(f"   Parsed {len(deltas)} morph deltas")
        print(f"   Delta range: [{deltas.min()}, {deltas.max()}]")
        gcm1['deltas'] = deltas

    # 2. Parse LOD data
    print("\n2. Parsing LOD hierarchy...")
    gcl1 = read_gcl1(ASSETS_DIR / 'Data/Additional/ReducedLodData.dat')
    if gcl1:
        print(f"   ReducedLodData (GCL1): {gcl1['num_entries']} entries")
        print(f"   Entry table: {gcl1['num_entries'] * 24} bytes")
        print(f"   Data blocks: {gcl1['data_blocks_size']:,} bytes")

        # Analyze LOD levels
        lod_levels = {}
        for e in gcl1['entries']:
            level = e['lod_level']
            lod_levels[level] = lod_levels.get(level, 0) + 1
        print(f"   LOD level distribution: {sorted(lod_levels.items())}")

        # Print first few entries
        print("   First 10 entries:")
        for e in gcl1['entries'][:10]:
            print(f"     LOD {e['lod_level']:3d}: vert_off={e['vert_off']:>10}, idx_off={e['idx_off']:>10}, data_off={e['data_off']:>10}")

    # 3. Parse scene graph (ObjMeshEnvParts.dat)
    print("\n3. Parsing scene graph (ObjMeshEnvParts.dat)...")
    env_parts = parse_objmesh_env_parts(ASSETS_DIR / 'Data/Additional/ObjMeshEnvParts.dat')
    if env_parts:
        print(f"   Header: {env_parts['header']}")
        print(f"   Entries: {env_parts['entry_count']} x 30 uint32")
        print("   First 3 entries:")
        for i, e in enumerate(env_parts['entries'][:3]):
            print(f"     Entry {i}: {e}")

    # 4. Load base meshes
    print("\n4. Loading base meshes...")
    meshes = {}
    for name in ['ObjSkinnedVertData', 'VehicleVertData', 'EnvVertData']:
        gltf_path = OUTPUT_DIR / f'{name}.gltf'
        bin_path = OUTPUT_DIR / f'{name}.bin'
        if gltf_path.exists() and bin_path.exists():
            mesh = load_gltf_mesh(gltf_path, bin_path)
            if mesh:
                meshes[name] = mesh
                print(f"   {name}: {len(mesh['positions'])} vertices")

    # 5. Apply morph targets to ObjSkinnedVertData (matches ObjMorphData count ~3M)
    print("\n5. Applying morph targets...")
    if 'ObjSkinnedVertData' in meshes and gcr1 and 'deltas' in gcr1:
        base_pos = meshes['ObjSkinnedVertData']['positions']
        morph_deltas = gcr1['deltas']

        print(f"   Base mesh: {len(base_pos)} vertices")
        print(f"   Morph deltas: {len(morph_deltas)} vertices")

        # The morph count (3M) is much larger than base mesh (37K)
        # Morph data likely covers multiple meshes or is indexed
        # For now, create a morphed version for the first N vertices
        n = min(len(base_pos), len(morph_deltas))
        morphed_pos = base_pos.copy()
        morphed_pos[:n] = base_pos[:n] + morph_deltas[:n].astype(np.float32) * 0.001

        print(f"   Applied morph to first {n} vertices")
        print(f"   Position change range: [{np.min(morphed_pos[:n] - base_pos[:n]):.6f}, {np.max(morphed_pos[:n] - base_pos[:n]):.6f}]")

        # Save morphed positions for inspection
        np.save(OUTPUT_DIR / 'ObjSkinnedVertData_morphed_positions.npy', morphed_pos)
        print(f"   Saved morphed positions to .npy")

    # 6. Export enhanced GLTF with morph targets (placeholder - would need full GLTF writer)
    print("\n6. Exporting analysis results...")

    # Save parsed data for further processing
    analysis = {
        'morph_targets': {
            'ObjMorphData': {
                'count': gcr1['count'] if gcr1 else 0,
                'data_size': gcr1['data_size'] if gcr1 else 0,
                'bytes_per_vert': gcr1['data_size']/gcr1['count'] if gcr1 else 0,
                'delta_count': len(gcr1['deltas']) if gcr1 and 'deltas' in gcr1 else 0,
                'delta_range': [int(gcr1['deltas'].min()), int(gcr1['deltas'].max())] if gcr1 and 'deltas' in gcr1 else [0,0]
            } if gcr1 else None,
            'VehicleMorphData': {
                'count': gcm1['count'] if gcm1 else 0,
                'data_size': gcm1['data_size'] if gcm1 else 0,
                'bytes_per_vert': gcm1['data_size']/gcm1['count'] if gcm1 else 0,
                'delta_count': len(gcm1['deltas']) if gcm1 and 'deltas' in gcm1 else 0,
                'delta_range': [int(gcm1['deltas'].min()), int(gcm1['deltas'].max())] if gcm1 and 'deltas' in gcm1 else [0,0]
            } if gcm1 else None
        },
        'lod_hierarchy': {
            'num_entries': gcl1['num_entries'] if gcl1 else 0,
            'data_blocks_size': gcl1['data_blocks_size'] if gcl1 else 0,
            'lod_distribution': lod_levels if gcl1 else {},
            'entries': gcl1['entries'][:20] if gcl1 else []  # First 20
        } if gcl1 else None,
        'scene_graph': {
            'env_parts_header': env_parts['header'] if env_parts else None,
            'env_parts_entry_count': env_parts['entry_count'] if env_parts else 0,
            'env_parts_first_entry': env_parts['entries'][0] if env_parts and env_parts['entries'] else None
        } if env_parts else None
    }

    with open(OUTPUT_DIR / 'Morph_LOD_SceneGraph_Analysis.json', 'w') as f:
        json.dump(analysis, f, indent=2)

    print(f"   Saved analysis to Morph_LOD_SceneGraph_Analysis.json")
    print("\n=== Integration analysis complete ===")

if __name__ == '__main__':
    main()
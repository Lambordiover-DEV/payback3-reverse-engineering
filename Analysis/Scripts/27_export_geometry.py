#!/usr/bin/env python3
"""
Geometry Exporter for Payback 3
Exports GCV1, GCS1, GCR1, GCM1, GCL1 formats to OBJ and glTF 2.0
"""

import struct
import json
import os
from pathlib import Path
import numpy as np

DATA_DIR = Path(r"C:\Users\Lambordiover\Downloads\platform-tools-latest-windows\platform-tools\Payback3_Extraction\APK_Contents\base\assets\Data\Additional")
OUTPUT_DIR = Path(r"C:\Users\Lambordiover\Downloads\platform-tools-latest-windows\platform-tools\Payback3_Extraction\Extracted\Models")
OUTPUT_DIR.mkdir(parents=True, exist_ok=True)

# ============================================================
# PARSERS
# ============================================================

def parse_gcv1(filepath):
    """Parse GCV1 vertex format"""
    with open(filepath, 'rb') as f:
        data = f.read()

    if len(data) < 32:
        return None

    magic = struct.unpack('<I', data[0:4])[0]
    if magic != 0x31564347:  # GCV1
        return None

    version = struct.unpack('<I', data[4:8])[0]
    num_verts = struct.unpack('<I', data[8:12])[0]
    stride = struct.unpack('<I', data[12:16])[0]
    data_size = struct.unpack('<I', data[16:20])[0]
    unk1 = struct.unpack('<I', data[20:24])[0]
    unk2 = struct.unpack('<I', data[24:28])[0]
    unk3 = struct.unpack('<I', data[28:32])[0]

    vertex_data = data[32:]

    return {
        'version': version,
        'num_verts': num_verts,
        'stride': stride,
        'data_size': data_size,
        'vertex_data': vertex_data,
        'unk': [unk1, unk2, unk3],
        'name': filepath.stem
    }

def parse_gcs1(filepath):
    """Parse GCS1 skinned vertex format"""
    with open(filepath, 'rb') as f:
        data = f.read()

    if len(data) < 48:
        return None

    magic = struct.unpack('<I', data[0:4])[0]
    if magic != 0x31534347:  # GCS1
        return None

    version = struct.unpack('<I', data[4:8])[0]
    num_verts = struct.unpack('<I', data[8:12])[0]
    stride = struct.unpack('<I', data[12:16])[0]
    unk = [struct.unpack('<I', data[i:i+4])[0] for i in range(16, 48, 4)]

    vertex_data = data[48:]

    return {
        'version': version,
        'num_verts': num_verts,
        'stride': stride,
        'vertex_data': vertex_data,
        'unk': unk,
        'name': filepath.stem
    }

def parse_gcr1(filepath):
    """Parse GCR1 morph format"""
    with open(filepath, 'rb') as f:
        data = f.read()

    if len(data) < 16:
        return None

    magic = struct.unpack('<I', data[0:4])[0]
    if magic != 0x31524347:  # GCR1
        return None

    version = struct.unpack('<I', data[4:8])[0]
    num_morphs = struct.unpack('<I', data[8:12])[0]
    data_size = struct.unpack('<I', data[12:16])[0]

    morph_data = data[16:]

    return {
        'version': version,
        'num_morphs': num_morphs,
        'data_size': data_size,
        'morph_data': morph_data,
        'name': filepath.stem
    }

def parse_gcm1(filepath):
    """Parse GCM1 vehicle morph format"""
    with open(filepath, 'rb') as f:
        data = f.read()

    if len(data) < 16:
        return None

    magic = struct.unpack('<I', data[0:4])[0]
    if magic != 0x314D4347:  # GCM1
        return None

    version = struct.unpack('<I', data[4:8])[0]
    num_morphs = struct.unpack('<I', data[8:12])[0]
    data_size = struct.unpack('<I', data[12:16])[0]

    morph_data = data[16:]

    return {
        'version': version,
        'num_morphs': num_morphs,
        'data_size': data_size,
        'morph_data': morph_data,
        'name': filepath.stem
    }

def parse_gcl1(filepath):
    """Parse GCL1 LOD format"""
    with open(filepath, 'rb') as f:
        data = f.read()

    if len(data) < 28:
        return None

    version = struct.unpack('<I', data[0:4])[0]
    unk = [struct.unpack('<I', data[i:i+4])[0] for i in range(4, 28, 4)]
    lod_data = data[28:]

    return {
        'version': version,
        'unk': unk,
        'lod_data': lod_data,
        'name': filepath.stem
    }

def parse_triangle_indices(filepath):
    """Parse triangle index files"""
    with open(filepath, 'rb') as f:
        data = f.read()

    if len(data) < 16:
        return None

    count = struct.unpack('<I', data[0:4])[0]
    hash_val = struct.unpack('<I', data[4:8])[0]
    zero = struct.unpack('<I', data[8:12])[0]
    flags = struct.unpack('<I', data[12:16])[0]

    index_data = data[16:]

    # Determine index format - try 16-bit first, then 32-bit
    indices_16 = None
    indices_32 = None

    if len(index_data) % 2 == 0:
        indices_16 = list(struct.unpack(f'<{len(index_data)//2}H', index_data))

    if len(index_data) % 4 == 0:
        indices_32 = list(struct.unpack(f'<{len(index_data)//4}I', index_data))

    return {
        'count': count,
        'hash': hash_val,
        'flags': flags,
        'index_data': index_data,
        'indices_16': indices_16,
        'indices_32': indices_32,
        'name': filepath.stem
    }

# ============================================================
# VERTEX DECODING
# ============================================================

def decode_gcv1_vertices(data, num_verts, stride):
    """
    Decode GCV1 vertex data.
    Stride analysis suggests: positions are at start, but stride is in bits or custom.
    Based on data size vs vert count, actual stored vertices << header count.
    """
    verts = []

    # Try different stride interpretations
    # VehicleVertData: stride=3257, data=8.9MB, header_verts=3.7M
    # 8.9MB / 3.7M = 2.4 bytes/vert -> not matching
    # 8.9MB / (3257/8) = 8.9MB / 407 = ~22K verts -> more reasonable

    byte_stride = stride // 8 if stride % 8 == 0 else stride

    # Calculate actual vertex count from data size
    actual_verts = len(data) // byte_stride if byte_stride > 0 else 0
    actual_verts = min(actual_verts, num_verts)

    print(f"  GCV1 decode: header_verts={num_verts:,}, stride={stride}, byte_stride={byte_stride}, data_size={len(data):,}, actual_verts={actual_verts:,}")

    for i in range(actual_verts):
        offset = i * byte_stride
        if offset + 12 <= len(data):
            # Try to read position as 3 floats (12 bytes)
            try:
                x, y, z = struct.unpack('<fff', data[offset:offset+12])
                # Filter out garbage
                if all(abs(v) < 10000 for v in [x, y, z]):
                    verts.append([x, y, z])
            except:
                pass

    return verts

def decode_gcs1_vertices(data, num_verts, stride):
    """
    Decode GCS1 skinned vertex data.
    Stride = 360 bits = 45 bytes.
    Expected layout (45 bytes):
    - Position: float3 (12B)
    - Normal: float3 (12B)
    - Tangent: float4 (16B) or packed
    - UV: float2 (8B) or half2 (4B)
    - Bone indices: uint8[4] (4B)
    - Bone weights: float4 (16B) or half4 (8B)
    Total ~68B -> packed to 45B
    """
    verts = []
    byte_stride = stride // 8 if stride % 8 == 0 else stride

    actual_verts = len(data) // byte_stride if byte_stride > 0 else 0
    actual_verts = min(actual_verts, num_verts)

    print(f"  GCS1 decode: header_verts={num_verts:,}, stride={stride}, byte_stride={byte_stride}, actual_verts={actual_verts:,}")

    for i in range(actual_verts):
        offset = i * byte_stride
        if offset + 12 <= len(data):
            try:
                x, y, z = struct.unpack('<fff', data[offset:offset+12])
                if all(abs(v) < 10000 for v in [x, y, z]):
                    verts.append([x, y, z])
            except:
                pass

    return verts

# ============================================================
# EXPORTERS
# ============================================================

def export_obj(vertices, indices, filepath, name="mesh"):
    """Export to OBJ format"""
    with open(filepath, 'w') as f:
        f.write(f"# {name}\n")
        f.write(f"# Vertices: {len(vertices)}\n")
        f.write(f"# Faces: {len(indices)//3 if indices else 0}\n\n")

        for v in vertices:
            f.write(f"v {v[0]:.6f} {v[1]:.6f} {v[2]:.6f}\n")

        f.write("\n")

        if indices:
            for i in range(0, len(indices), 3):
                if i + 2 < len(indices):
                    # OBJ is 1-indexed
                    a, b, c = indices[i] + 1, indices[i+1] + 1, indices[i+2] + 1
                    f.write(f"f {a} {b} {c}\n")

def export_gltf(vertices, indices, filepath, name="mesh"):
    """Export to glTF 2.0 format (JSON + binary)"""
    # Create binary buffer
    vert_bytes = b''
    for v in vertices:
        vert_bytes += struct.pack('<fff', v[0], v[1], v[2])

    idx_bytes = b''
    if indices:
        for idx in indices:
            idx_bytes += struct.pack('<I', idx)

    buffer_data = vert_bytes + idx_bytes

    # Align to 4 bytes
    padding = (4 - (len(buffer_data) % 4)) % 4
    buffer_data += b'\x00' * padding

    bin_path = filepath.with_suffix('.bin')
    with open(bin_path, 'wb') as f:
        f.write(buffer_data)

    # Calculate accessor info
    vert_count = len(vertices)
    idx_count = len(indices) if indices else 0

    # Min/max for position
    if vertices:
        verts_arr = np.array(vertices, dtype=np.float32)
        min_vals = verts_arr.min(axis=0).tolist()
        max_vals = verts_arr.max(axis=0).tolist()
    else:
        min_vals = [0, 0, 0]
        max_vals = [0, 0, 0]

    gltf = {
        "asset": {"version": "2.0", "generator": "Payback3 Geometry Exporter"},
        "scene": 0,
        "scenes": [{"nodes": [0], "name": name}],
        "nodes": [{"mesh": 0, "name": name}],
        "meshes": [{
            "name": name,
            "primitives": [{
                "attributes": {"POSITION": 0},
                "indices": 1 if idx_count > 0 else None,
                "mode": 4  # TRIANGLES
            }]
        }],
        "buffers": [{
            "uri": bin_path.name,
            "byteLength": len(buffer_data)
        }],
        "bufferViews": [
            {
                "buffer": 0,
                "byteOffset": 0,
                "byteLength": len(vert_bytes),
                "target": 34962  # ARRAY_BUFFER
            },
            {
                "buffer": 0,
                "byteOffset": len(vert_bytes) + padding,
                "byteLength": len(idx_bytes),
                "target": 34963  # ELEMENT_ARRAY_BUFFER
            } if idx_count > 0 else None
        ],
        "accessors": [
            {
                "bufferView": 0,
                "byteOffset": 0,
                "componentType": 5126,  # FLOAT
                "count": vert_count,
                "type": "VEC3",
                "min": min_vals,
                "max": max_vals
            },
            {
                "bufferView": 1,
                "byteOffset": 0,
                "componentType": 5125,  # UNSIGNED_INT
                "count": idx_count,
                "type": "SCALAR"
            } if idx_count > 0 else None
        ]
    }

    # Remove None entries
    gltf["bufferViews"] = [bv for bv in gltf["bufferViews"] if bv]
    gltf["accessors"] = [a for a in gltf["accessors"] if a]
    if idx_count == 0:
        gltf["meshes"][0]["primitives"][0].pop("indices", None)

    with open(filepath, 'w') as f:
        json.dump(gltf, f, indent=2)

# ============================================================
# MAIN EXPORT FUNCTIONS
# ============================================================

def export_gcv1(obj_data, tri_data=None):
    """Export GCV1 to OBJ/glTF"""
    print(f"\nExporting {obj_data['name']} (GCV1)...")

    vertices = decode_gcv1_vertices(obj_data['vertex_data'], obj_data['num_verts'], obj_data['stride'])
    print(f"  Decoded {len(vertices)} valid vertices")

    indices = None
    if tri_data and tri_data['indices_16']:
        # Use 16-bit indices if available and valid
        indices = tri_data['indices_16']
        print(f"  Using {len(indices)} 16-bit indices")
    elif tri_data and tri_data['indices_32']:
        indices = tri_data['indices_32']
        print(f"  Using {len(indices)} 32-bit indices")

    if vertices:
        obj_path = OUTPUT_DIR / f"{obj_data['name']}.obj"
        gltf_path = OUTPUT_DIR / f"{obj_data['name']}.gltf"

        export_obj(vertices, indices, obj_path, obj_data['name'])
        export_gltf(vertices, indices, gltf_path, obj_data['name'])
        print(f"  Exported: {obj_path.name}, {gltf_path.name}")

def export_gcs1(obj_data, tri_data=None):
    """Export GCS1 to OBJ/glTF"""
    print(f"\nExporting {obj_data['name']} (GCS1)...")

    vertices = decode_gcs1_vertices(obj_data['vertex_data'], obj_data['num_verts'], obj_data['stride'])
    print(f"  Decoded {len(vertices)} valid vertices")

    indices = None
    if tri_data and tri_data['indices_16']:
        indices = tri_data['indices_16']
        print(f"  Using {len(indices)} 16-bit indices")
    elif tri_data and tri_data['indices_32']:
        indices = tri_data['indices_32']
        print(f"  Using {len(indices)} 32-bit indices")

    if vertices:
        obj_path = OUTPUT_DIR / f"{obj_data['name']}.obj"
        gltf_path = OUTPUT_DIR / f"{obj_data['name']}.gltf"

        export_obj(vertices, indices, obj_path, obj_data['name'])
        export_gltf(vertices, indices, gltf_path, obj_data['name'])
        print(f"  Exported: {obj_path.name}, {gltf_path.name}")

def export_morphs(gcr1_data, gcm1_data):
    """Export morph target data as JSON for reference"""
    print(f"\nExporting morph data...")

    for data in [gcr1_data, gcm1_data]:
        if not data:
            continue

        # Morph data structure analysis
        morph_info = {
            'name': data['name'],
            'version': data['version'],
            'num_morphs': data['num_morphs'],
            'data_size': data['data_size'],
            'raw_data_sample': data['morph_data'][:256].hex() if len(data['morph_data']) >= 256 else data['morph_data'].hex()
        }

        json_path = OUTPUT_DIR / f"{data['name']}_morphs.json"
        with open(json_path, 'w') as f:
            json.dump(morph_info, f, indent=2)
        print(f"  Exported: {json_path.name}")

# ============================================================
# MAIN
# ============================================================

def main():
    print("=" * 60)
    print("Payback 3 Geometry Exporter")
    print("=" * 60)

    # Parse all geometry files
    print("\nParsing geometry files...")

    # GCV1
    vehicle_vert = parse_gcv1(DATA_DIR / "VehicleVertData.dat")
    env_vert = parse_gcv1(DATA_DIR / "EnvVertData.dat")

    # GCS1
    obj_skinned_vert = parse_gcs1(DATA_DIR / "ObjSkinnedVertData.dat")

    # Morph
    obj_morph = parse_gcr1(DATA_DIR / "ObjMorphData.dat")
    vehicle_morph = parse_gcm1(DATA_DIR / "VehicleMorphData.dat")

    # LOD
    reduced_lod = parse_gcl1(DATA_DIR / "ReducedLodData.dat")

    # Triangle indices
    vehicle_tri = parse_triangle_indices(DATA_DIR / "VehicleTriData.dat")
    env_tri = parse_triangle_indices(DATA_DIR / "EnvTriData.dat")
    obj_skinned_tri = parse_triangle_indices(DATA_DIR / "ObjSkinnedTriData.dat")
    obj_tri = parse_triangle_indices(DATA_DIR / "ObjTriData.dat")

    # Export
    if vehicle_vert:
        export_gcv1(vehicle_vert, vehicle_tri)

    if env_vert:
        export_gcv1(env_vert, env_tri)

    if obj_skinned_vert:
        export_gcs1(obj_skinned_vert, obj_skinned_tri)

    export_morphs(obj_morph, vehicle_morph)

    if reduced_lod:
        json_path = OUTPUT_DIR / f"{reduced_lod['name']}_lod.json"
        with open(json_path, 'w') as f:
            json.dump({
                'name': reduced_lod['name'],
                'version': reduced_lod['version'],
                'unk': reduced_lod['unk'],
                'data_size': len(reduced_lod['lod_data']),
                'data_sample': reduced_lod['lod_data'][:256].hex()
            }, f, indent=2)
        print(f"\nExported LOD: {json_path.name}")

    print("\n" + "=" * 60)
    print("Export complete!")
    print(f"Output: {OUTPUT_DIR}")
    print("=" * 60)

if __name__ == '__main__':
    main()
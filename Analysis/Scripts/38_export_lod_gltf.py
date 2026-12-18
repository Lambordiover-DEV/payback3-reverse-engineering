#!/usr/bin/env python3
"""
Export LOD hierarchy from GCL1 (ReducedLodData.dat) as separate GLTF files.
Each LOD level gets a GLTF with vertices/indices sliced from the combined buffers.

Buffer concatenation order: ObjSkinned → Vehicle → Env (for both vertices and indices)
"""

import os
import struct
import json
import numpy as np
from pathlib import Path

ASSETS_DIR = Path(r"C:\Users\Lambordiover\Downloads\platform-tools-latest-windows\platform-tools\Payback3_Extraction\APK_Contents\base\assets")
OUTPUT_DIR = Path(r"C:\Users\Lambordiover\Downloads\platform-tools-latest-windows\platform-tools\Payback3_Extraction\Extracted\GLTF_LOD")
OUTPUT_DIR.mkdir(parents=True, exist_ok=True)

def decode_fp16(bits):
    """Decode IEEE 754 half-precision float (16-bit)."""
    sign = -1 if (bits & 0x8000) else 1
    exp = (bits >> 10) & 0x1F
    mant = bits & 0x3FF

    if exp == 0:
        if mant == 0:
            return 0.0 * sign
        return sign * mant * 2**-24
    elif exp == 31:
        if mant == 0:
            return sign * 65504.0  # Max half float
        return 0.0
    else:
        return sign * (1 + mant / 1024.0) * 2**(exp - 15)

def read_gcs1_vertices(filepath):
    """Read GCS1 format (ObjSkinnedVertData) - 360 bits = 45 bytes per vertex."""
    with open(filepath, 'rb') as f:
        data = f.read()

    # Skip 48-byte header
    vertex_data = data[48:]
    stride_bytes = 45
    num_verts = len(vertex_data) // stride_bytes

    positions = []
    normals = []
    tangents = []
    uvs = []
    bone_indices = []
    bone_weights = []

    for i in range(num_verts):
        vert_data = vertex_data[i*stride_bytes:(i+1)*stride_bytes]
        if len(vert_data) < stride_bytes:
            break

        # Convert to bit array (little-endian bit order)
        bits = int.from_bytes(vert_data, 'little')

        # Position: bits 0-47 (3x half-float)
        pos = []
        for c in range(3):
            half_bits = (bits >> (c * 16)) & 0xFFFF
            pos.append(decode_fp16(half_bits))
        positions.append(pos)

        # Tangent: bits 48-77 (3x int10)
        tangent = []
        for c in range(3):
            val = (bits >> (48 + c * 10)) & 0x3FF
            if val & 0x200:
                val -= 0x400
            tangent.append(val / 511.0)
        tangents.append(tangent)

        # UV: bits 78-97 (2x uint10)
        uv = []
        for c in range(2):
            val = (bits >> (78 + c * 10)) & 0x3FF
            uv.append(val / 1023.0)
        uvs.append(uv)

        # Bone indices: bits 98-129 (4x uint8)
        bone_idx = []
        for c in range(4):
            val = (bits >> (98 + c * 8)) & 0xFF
            bone_idx.append(val)
        bone_indices.append(bone_idx)

        # Bone weights: bits 160-199 (4x uint10)
        bone_wt = []
        for c in range(4):
            val = (bits >> (160 + c * 10)) & 0x3FF
            bone_wt.append(val / 1023.0)

        # Renormalize bone weights
        wt_sum = sum(bone_wt)
        if wt_sum > 0:
            bone_wt = [w / wt_sum for w in bone_wt]
        bone_weights.append(bone_wt)

        # Normal: bits 218-247 (3x int10)
        normal = []
        for c in range(3):
            val = (bits >> (218 + c * 10)) & 0x3FF
            if val & 0x200:
                val -= 0x400
            normal.append(val / 511.0)
        normals.append(normal)

    return {
        'positions': np.array(positions, dtype=np.float32),
        'normals': np.array(normals, dtype=np.float32),
        'tangents': np.array(tangents, dtype=np.float32),
        'uvs': np.array(uvs, dtype=np.float32),
        'bone_indices': np.array(bone_indices, dtype=np.uint16),
        'bone_weights': np.array(bone_weights, dtype=np.float32),
        'count': num_verts,
        'stride_bytes': stride_bytes,
    }

def read_gcv1_vertices(filepath):
    """Read GCV1 format (VehicleVertData, EnvVertData) - 33 bits per vertex = 3x 11-bit quantized."""
    with open(filepath, 'rb') as f:
        data = f.read()

    header = data[:48]
    vals = [struct.unpack('<I', header[i:i+4])[0] for i in range(0, 48, 4)]
    data_size = vals[2]  # Vertex buffer size in bytes
    stride_bits = vals[4]

    vertex_data = data[48:48+data_size]
    total_bits = len(vertex_data) * 8
    num_verts = total_bits // stride_bits

    positions = []
    bit_pos = 0

    for i in range(num_verts):
        if bit_pos + stride_bits > total_bits:
            break

        # Read 3x 11-bit components
        coords = []
        for c in range(3):
            byte_idx = bit_pos // 8
            bit_offset = bit_pos % 8

            # Read 32 bits from byte_idx
            if byte_idx + 4 <= len(vertex_data):
                word = struct.unpack('<I', vertex_data[byte_idx:byte_idx+4])[0]
                val = (word >> bit_offset) & 0x7FF
            else:
                # Handle end of buffer
                val = 0
            coords.append(val)
            bit_pos += 11

        positions.append(coords)

    positions = np.array(positions, dtype=np.uint16)

    # Dequantize: 11-bit (0-2047) -> float
    # Need to determine the quantization range from the data
    # For now, normalize to [-1, 1] range
    pos_min = positions.min(axis=0)
    pos_max = positions.max(axis=0)
    pos_range = pos_max - pos_min
    pos_range[pos_range == 0] = 1

    positions_float = (positions.astype(np.float32) - pos_min) / pos_range * 2 - 1

    return {
        'positions': positions_float,
        'raw_positions': positions,
        'count': num_verts,
        'stride_bits': stride_bits,
        'data_size': data_size,
        'pos_min': pos_min,
        'pos_max': pos_max,
    }

def read_index_buffer(filepath):
    """Read index buffer (uint16)."""
    with open(filepath, 'rb') as f:
        data = f.read()

    header = data[:48]
    vals = [struct.unpack('<I', header[i:i+4])[0] for i in range(0, 48, 4)]
    data_size = vals[2] if vals[2] > 0 else len(data) - 48

    index_data = data[48:48+data_size]
    indices = []
    for i in range(0, len(index_data), 2):
        if i + 1 < len(index_data):
            idx = struct.unpack('<H', index_data[i:i+2])[0]
            indices.append(idx)

    return np.array(indices, dtype=np.uint32)

def read_gcl1_lod_entries():
    """Read GCL1 LOD entries from ReducedLodData.dat."""
    fpath = ASSETS_DIR / 'Data/Additional/ReducedLodData.dat'
    with open(fpath, 'rb') as f:
        data = f.read()

    hdr = data[:48]
    vals = [struct.unpack('<I', hdr[i:i+4])[0] for i in range(0, 48, 4)]
    num_entries = vals[2]

    lod_data = data[48:]
    entries = []
    for i in range(num_entries):
        offset = i * 24
        if offset + 24 <= len(lod_data):
            entry_vals = [struct.unpack('<I', lod_data[offset+j:offset+j+4])[0] for j in range(0, 24, 4)]
            entries.append({
                'vert_off': entry_vals[0],
                'idx_off': entry_vals[1],
                'lod_level': entry_vals[2],
                'data_off': entry_vals[3],
                'data_size': entry_vals[4],
                'unk': entry_vals[5],
            })

    # Sort by lod_level (distance threshold)
    entries.sort(key=lambda e: e['lod_level'])
    return entries

def build_combined_buffers():
    """Build combined vertex and index buffers in order: ObjSkinned → Vehicle → Env."""
    print("Loading vertex buffers...")

    # Load ObjSkinned vertices (GCS1)
    obj_skinned = read_gcs1_vertices(ASSETS_DIR / 'Data/Additional/ObjSkinnedVertData.dat')
    print(f"  ObjSkinnedVertData: {obj_skinned['count']} vertices, stride={obj_skinned['stride_bytes']} bytes")

    # Load Vehicle vertices (GCV1)
    vehicle = read_gcv1_vertices(ASSETS_DIR / 'Data/Additional/VehicleVertData.dat')
    print(f"  VehicleVertData: {vehicle['count']} vertices, stride={vehicle['stride_bits']} bits")

    # Load Env vertices (GCV1)
    env = read_gcv1_vertices(ASSETS_DIR / 'Data/Additional/EnvVertData.dat')
    print(f"  EnvVertData: {env['count']} vertices, stride={env['stride_bits']} bits")

    # Combine positions
    all_positions = np.vstack([
        obj_skinned['positions'],
        vehicle['positions'],
        env['positions']
    ])

    # For ObjSkinned, we have full attributes; for others, create defaults
    all_normals = np.vstack([
        obj_skinned['normals'],
        np.tile([[0, 0, 1]], (vehicle['count'], 1)),
        np.tile([[0, 0, 1]], (env['count'], 1)),
    ])

    all_tangents = np.vstack([
        obj_skinned['tangents'],
        np.tile([[1, 0, 0]], (vehicle['count'], 1)),
        np.tile([[1, 0, 0]], (env['count'], 1)),
    ])

    all_uvs = np.vstack([
        obj_skinned['uvs'],
        np.tile([[0, 0]], (vehicle['count'], 1)),
        np.tile([[0, 0]], (env['count'], 1)),
    ])

    all_bone_idx = np.vstack([
        obj_skinned['bone_indices'],
        np.tile([[0, 0, 0, 0]], (vehicle['count'], 1)),
        np.tile([[0, 0, 0, 0]], (env['count'], 1)),
    ])

    all_bone_wt = np.vstack([
        obj_skinned['bone_weights'],
        np.tile([[1, 0, 0, 0]], (vehicle['count'], 1)),
        np.tile([[1, 0, 0, 0]], (env['count'], 1)),
    ])

    obj_skinned_count = obj_skinned['count']
    vehicle_count = vehicle['count']
    env_count = env['count']

    print(f"Combined vertices: {len(all_positions)} (ObjSkinned:{obj_skinned_count}, Vehicle:{vehicle_count}, Env:{env_count})")

    # Load index buffers
    print("Loading index buffers...")
    obj_skinned_idx = read_index_buffer(ASSETS_DIR / 'Data/Additional/ObjSkinnedTriData.dat')
    vehicle_idx = read_index_buffer(ASSETS_DIR / 'Data/Additional/VehicleTriData.dat')
    env_idx = read_index_buffer(ASSETS_DIR / 'Data/Additional/EnvTriData.dat')

    print(f"  ObjSkinnedTriData: {len(obj_skinned_idx)} indices")
    print(f"  VehicleTriData: {len(vehicle_idx)} indices")
    print(f"  EnvTriData: {len(env_idx)} indices")

    all_indices = np.concatenate([obj_skinned_idx, vehicle_idx, env_idx])
    print(f"Combined indices: {len(all_indices)}")

    return {
        'positions': all_positions,
        'normals': all_normals,
        'tangents': all_tangents,
        'uvs': all_uvs,
        'bone_indices': all_bone_idx,
        'bone_weights': all_bone_wt,
        'indices': all_indices,
        'vertex_offsets': {
            'ObjSkinned': (0, obj_skinned_count),
            'Vehicle': (obj_skinned_count, obj_skinned_count + vehicle_count),
            'Env': (obj_skinned_count + vehicle_count, obj_skinned_count + vehicle_count + env_count),
        },
        'index_offsets': {
            'ObjSkinned': (0, len(obj_skinned_idx)),
            'Vehicle': (len(obj_skinned_idx), len(obj_skinned_idx) + len(vehicle_idx)),
            'Env': (len(obj_skinned_idx) + len(vehicle_idx), len(all_indices)),
        },
        'vertex_byte_offsets': {
            'ObjSkinned': (0, obj_skinned_count * 45),
            'Vehicle': (obj_skinned_count * 45, obj_skinned_count * 45 + vehicle['data_size']),
            'Env': (obj_skinned_count * 45 + vehicle['data_size'], obj_skinned_count * 45 + vehicle['data_size'] + env['data_size']),
        },
    }

def export_lod_gltf(lod_entries, buffers, max_lods=None):
    """Export LOD GLTF files."""
    if max_lods is None:
        max_lods = len(lod_entries)

    # Calculate vertex byte offsets for each buffer
    obj_skinned_byte_start = 0
    obj_skinned_byte_end = buffers['vertex_byte_offsets']['ObjSkinned'][1]
    vehicle_byte_start = obj_skinned_byte_end
    vehicle_byte_end = buffers['vertex_byte_offsets']['Vehicle'][1]
    env_byte_start = vehicle_byte_end
    env_byte_end = buffers['vertex_byte_offsets']['Env'][1]

    # Index byte offsets (2 bytes per index)
    obj_skinned_idx_byte_start = 0
    obj_skinned_idx_byte_end = buffers['index_offsets']['ObjSkinned'][1] * 2
    vehicle_idx_byte_start = obj_skinned_idx_byte_end
    vehicle_idx_byte_end = buffers['index_offsets']['Vehicle'][1] * 2
    env_idx_byte_start = vehicle_idx_byte_end
    env_idx_byte_end = buffers['index_offsets']['Env'][1] * 2

    print(f"\nVertex byte ranges:")
    print(f"  ObjSkinned: {obj_skinned_byte_start} - {obj_skinned_byte_end}")
    print(f"  Vehicle: {vehicle_byte_start} - {vehicle_byte_end}")
    print(f"  Env: {env_byte_start} - {env_byte_end}")
    print(f"\nIndex byte ranges:")
    print(f"  ObjSkinned: {obj_skinned_idx_byte_start} - {obj_skinned_idx_byte_end}")
    print(f"  Vehicle: {vehicle_idx_byte_start} - {vehicle_idx_byte_end}")
    print(f"  Env: {env_idx_byte_start} - {env_idx_byte_end}")

    for lod_idx in range(min(max_lods, len(lod_entries))):
        entry = lod_entries[lod_idx]
        vert_off = entry['vert_off']
        idx_off = entry['idx_off']
        lod_level = entry['lod_level']

        # Determine end offsets (next LOD or buffer end)
        if lod_idx + 1 < len(lod_entries):
            next_vert_off = lod_entries[lod_idx + 1]['vert_off']
            next_idx_off = lod_entries[lod_idx + 1]['idx_off']
        else:
            next_vert_off = env_byte_end
            next_idx_off = env_idx_byte_end

        print(f"\nLOD {lod_idx} (level {lod_level}): vert_off={vert_off}-{next_vert_off}, idx_off={idx_off}-{next_idx_off}")

        # Convert byte offsets to vertex/index indices
        # Need to handle mixed strides
        vert_start_idx, vert_end_idx = byte_offset_to_vertex_index(vert_off, next_vert_off, buffers)
        idx_start_idx, idx_end_idx = idx_off // 2, next_idx_off // 2

        print(f"  Vertex indices: {vert_start_idx} - {vert_end_idx} ({vert_end_idx - vert_start_idx} verts)")
        print(f"  Index indices: {idx_start_idx} - {idx_end_idx} ({idx_end_idx - idx_start_idx} indices)")

        if vert_end_idx <= vert_start_idx or idx_end_idx <= idx_start_idx:
            print(f"  Skipping (empty range)")
            continue

        # Slice buffers
        lod_positions = buffers['positions'][vert_start_idx:vert_end_idx]
        lod_normals = buffers['normals'][vert_start_idx:vert_end_idx]
        lod_tangents = buffers['tangents'][vert_start_idx:vert_end_idx]
        lod_uvs = buffers['uvs'][vert_start_idx:vert_end_idx]
        lod_bone_idx = buffers['bone_indices'][vert_start_idx:vert_end_idx]
        lod_bone_wt = buffers['bone_weights'][vert_start_idx:vert_end_idx]
        lod_indices = buffers['indices'][idx_start_idx:idx_end_idx]

        # Rebase indices to start at 0
        lod_indices = lod_indices - lod_indices.min()

        # Write GLTF
        write_gltf(OUTPUT_DIR / f'LOD_{lod_idx:03d}_level_{lod_level}.gltf',
                   lod_positions, lod_normals, lod_tangents, lod_uvs,
                   lod_bone_idx, lod_bone_wt, lod_indices,
                   lod_level, lod_idx)

def byte_offset_to_vertex_index(vert_off, next_vert_off, buffers):
    """Convert byte offsets in combined buffer to vertex indices."""
    # Combined buffer layout:
    # ObjSkinned: 45 bytes/vert
    # Vehicle: 4.125 bytes/vert (33 bits)
    # Env: 4.125 bytes/vert

    obj_skinned_bytes = buffers['vertex_byte_offsets']['ObjSkinned'][1] - buffers['vertex_byte_offsets']['ObjSkinned'][0]
    vehicle_bytes = buffers['vertex_byte_offsets']['Vehicle'][1] - buffers['vertex_byte_offsets']['Vehicle'][0]

    def byte_off_to_idx(off):
        if off < obj_skinned_bytes:
            # In ObjSkinned region
            return off // 45
        elif off < obj_skinned_bytes + vehicle_bytes:
            # In Vehicle region
            obj_skinned_count = buffers['vertex_offsets']['ObjSkinned'][1]
            vehicle_off = off - obj_skinned_bytes
            return obj_skinned_count + int(vehicle_off / 4.125)
        else:
            # In Env region
            obj_skinned_count = buffers['vertex_offsets']['ObjSkinned'][1]
            vehicle_count = buffers['vertex_offsets']['Vehicle'][1] - buffers['vertex_offsets']['Vehicle'][0]
            env_off = off - obj_skinned_bytes - vehicle_bytes
            return obj_skinned_count + vehicle_count + int(env_off / 4.125)

    start_idx = byte_off_to_idx(vert_off)
    end_idx = byte_off_to_idx(next_vert_off)
    return start_idx, end_idx

def write_gltf(filepath, positions, normals, tangents, uvs, bone_indices, bone_weights, indices, lod_level, lod_idx):
    """Write GLTF file with mesh data."""
    import base64

    # Pack binary data
    bin_data = bytearray()
    buffer_views = []
    accessors = []

    def add_accessor(data, data_type, component_type, count, name, normalized=False):
        """Add buffer view and accessor, return accessor index."""
        nonlocal bin_data, buffer_views, accessors

        byte_offset = len(bin_data)
        bin_data.extend(data.tobytes())
        byte_length = len(data.tobytes())

        bv_idx = len(buffer_views)
        buffer_views.append({
            'buffer': 0,
            'byteOffset': byte_offset,
            'byteLength': byte_length,
            'byteStride': data.dtype.itemsize * (data.shape[1] if len(data.shape) > 1 else 1) if data_type != 'SCALAR' else 0,
        })

        # Calculate min/max
        if data_type in ('VEC3', 'VEC2') and component_type == 5126:  # FLOAT
            min_vals = data.min(axis=0).tolist()
            max_vals = data.max(axis=0).tolist()
        else:
            min_vals = None
            max_vals = None

        acc_idx = len(accessors)
        accessor = {
            'bufferView': bv_idx,
            'byteOffset': 0,
            'componentType': component_type,
            'count': count,
            'type': data_type,
            'name': name,
        }
        if min_vals is not None:
            accessor['min'] = min_vals
            accessor['max'] = max_vals
        if normalized:
            accessor['normalized'] = True
        accessors.append(accessor)

        return acc_idx

    # Convert data to appropriate types
    pos_data = positions.astype(np.float32)
    norm_data = normals.astype(np.float32)
    tan_data = tangents.astype(np.float32)
    uv_data = uvs.astype(np.float32)
    bone_idx_data = bone_indices.astype(np.uint16)
    bone_wt_data = bone_weights.astype(np.float32)
    idx_data = indices.astype(np.uint16)

    # Add accessors
    pos_acc = add_accessor(pos_data, 'VEC3', 5126, len(pos_data), 'POSITION')
    norm_acc = add_accessor(norm_data, 'VEC3', 5126, len(norm_data), 'NORMAL')
    tan_acc = add_accessor(tan_data, 'VEC3', 5126, len(tan_data), 'TANGENT')
    uv_acc = add_accessor(uv_data, 'VEC2', 5126, len(uv_data), 'TEXCOORD_0')
    joint_acc = add_accessor(bone_idx_data, 'VEC4', 5123, len(bone_idx_data), 'JOINTS_0', normalized=False)
    weight_acc = add_accessor(bone_wt_data, 'VEC4', 5126, len(bone_wt_data), 'WEIGHTS_0')
    idx_acc = add_accessor(idx_data, 'SCALAR', 5123, len(idx_data), 'indices')

    # Build GLTF
    gltf = {
        'asset': {'version': '2.0', 'generator': 'Payback3 LOD Exporter'},
        'scene': 0,
        'scenes': [{'nodes': [0], 'name': f'LOD_{lod_idx}_level_{lod_level}'}],
        'nodes': [{
            'mesh': 0,
            'name': f'LOD_{lod_idx}',
        }],
        'meshes': [{
            'name': f'LOD_{lod_idx}_mesh',
            'primitives': [{
                'attributes': {
                    'POSITION': pos_acc,
                    'NORMAL': norm_acc,
                    'TANGENT': tan_acc,
                    'TEXCOORD_0': uv_acc,
                    'JOINTS_0': joint_acc,
                    'WEIGHTS_0': weight_acc,
                },
                'indices': idx_acc,
                'mode': 4,  # TRIANGLES
            }],
        }],
        'buffers': [{
            'byteLength': len(bin_data),
            'uri': f'{filepath.stem}.bin',
        }],
        'bufferViews': buffer_views,
        'accessors': accessors,
    }

    # Write GLTF
    with open(filepath, 'w') as f:
        json.dump(gltf, f, indent=2)

    # Write binary
    bin_path = filepath.with_suffix('.bin')
    with open(bin_path, 'wb') as f:
        f.write(bin_data)

    print(f"  Exported: {filepath.name} ({len(positions)} verts, {len(indices)} indices)")

def main():
    print("=== Exporting LOD Hierarchy as GLTF ===\n")

    # Read LOD entries
    print("1. Reading GCL1 LOD entries...")
    lod_entries = read_gcl1_lod_entries()
    print(f"   Found {len(lod_entries)} LOD levels")

    # Build combined buffers
    print("\n2. Building combined vertex/index buffers...")
    buffers = build_combined_buffers()

    # Export ALL LOD GLTFs
    print("\n3. Exporting ALL LOD GLTFs...")
    export_lod_gltf(lod_entries, buffers, max_lods=len(lod_entries))

    print("\n=== LOD Export Complete ===")

if __name__ == '__main__':
    main()
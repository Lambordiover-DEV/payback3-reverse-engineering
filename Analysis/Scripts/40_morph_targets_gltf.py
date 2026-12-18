#!/usr/bin/env python3
"""
Integrate GCR1/GCM1 morph targets as GLTF morph targets.
Apply to base meshes (ObjSkinnedVertData, VehicleVertData).
"""

import os
import struct
import json
import numpy as np
from pathlib import Path

ASSETS_DIR = Path(r"C:\Users\Lambordiover\Downloads\platform-tools-latest-windows\platform-tools\Payback3_Extraction\APK_Contents\base\assets")
OUTPUT_DIR = Path(r"C:\Users\Lambordiover\Downloads\platform-tools-latest-windows\platform-tools\Payback3_Extraction\Extracted\GLTF_Complete")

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
        return sign * 65504.0 if mant == 0 else 0.0
    else:
        return sign * (1 + mant / 1024.0) * 2**(exp - 15)

def read_gcs1_vertices(filepath):
    """Read GCS1 format - returns dict with positions and full attributes."""
    with open(filepath, 'rb') as f:
        data = f.read()
    vertex_data = data[48:]
    stride_bytes = 45
    num_verts = len(vertex_data) // stride_bytes

    positions = []
    for i in range(num_verts):
        vert_data = vertex_data[i*stride_bytes:(i+1)*stride_bytes]
        if len(vert_data) < stride_bytes:
            break
        bits = int.from_bytes(vert_data, 'little')
        pos = []
        for c in range(3):
            half_bits = (bits >> (c * 16)) & 0xFFFF
            pos.append(decode_fp16(half_bits))
        positions.append(pos)
    return np.array(positions, dtype=np.float32)

def read_gcv1_vertices(filepath):
    """Read GCV1 format - 33 bits per vertex (3x 11-bit quantized)."""
    with open(filepath, 'rb') as f:
        data = f.read()
    header = data[:48]
    vals = [struct.unpack('<I', header[i:i+4])[0] for i in range(0, 48, 4)]
    data_size = vals[2]
    stride_bits = vals[4]
    vertex_data = data[48:48+data_size]
    total_bits = len(vertex_data) * 8
    num_verts = total_bits // stride_bits

    positions = []
    bit_pos = 0
    raw_positions = []
    for i in range(num_verts):
        if bit_pos + stride_bits > total_bits:
            break
        coords = []
        for c in range(3):
            byte_idx = bit_pos // 8
            bit_offset = bit_pos % 8
            if byte_idx + 4 <= len(vertex_data):
                word = struct.unpack('<I', vertex_data[byte_idx:byte_idx+4])[0]
                val = (word >> bit_offset) & 0x7FF
            else:
                val = 0
            coords.append(val)
            raw_positions.append(val)
            bit_pos += 11
        positions.append(coords)
    positions = np.array(positions, dtype=np.uint16)
    raw_positions = np.array(raw_positions, dtype=np.uint16).reshape(-1, 3)

    # Dequantize
    pos_min = positions.min(axis=0)
    pos_max = positions.max(axis=0)
    pos_range = pos_max - pos_min
    pos_range[pos_range == 0] = 1
    positions_float = (positions.astype(np.float32) - pos_min) / pos_range * 2 - 1

    return positions_float, raw_positions, pos_min, pos_max

def parse_gcr1_morph_deltas(filepath):
    """Parse GCR1 morph target deltas."""
    with open(filepath, 'rb') as f:
        data = f.read()
    header = data[:48]
    vals = [struct.unpack('<I', header[i:i+4])[0] for i in range(0, 48, 4)]
    count = vals[2]
    morph_data = data[48:]

    # Skip 12-byte sub-header (observed: 0, 0x5d0000, 0x3a06400c)
    actual_data = morph_data[12:]
    print(f"  GCR1: {count} vertices, {len(actual_data)} bytes data ({len(actual_data)/count:.4f} bytes/vert)")

    # Data is ~1.09 bytes/vert for 3 components = ~0.36 bytes/component
    # This suggests heavy compression - likely quantized int8 with variable bit packing
    # Let's try: 3 components packed into variable bits
    # Or: single byte index into a palette per vertex?

    # Try interpreting as int8 deltas (3 bytes per vertex would be 9MB, we have 3.2MB)
    # So it's ~1 byte per vertex total
    # Could be: 1 byte = packed 3x 2-bit? Or 1 byte index + shared palette?

    # Check first bytes for patterns
    data_bytes = np.frombuffer(actual_data, dtype=np.uint8)
    print(f"  Byte range: {data_bytes.min()}-{data_bytes.max()}, unique: {len(np.unique(data_bytes))}")

    # Try: each byte = 3 components with 2-3 bits each
    # 2 bits = 4 values (-1,0,1,2?), 3 bits = 8 values
    # 3*3 = 9 bits > 8, so not uniform
    # Maybe: 3,3,2 bits = 8 bits

    # Let's try decoding as 3,3,2 bit packing
    deltas = []
    bit_pos = 0
    total_bits = len(actual_data) * 8

    while bit_pos + 8 <= total_bits and len(deltas) < count:
        byte_idx = bit_pos // 8
        bit_offset = bit_pos % 8
        if byte_idx < len(actual_data):
            byte_val = actual_data[byte_idx]
            # Extract 3,3,2 bits
            dx = (byte_val >> 5) & 0x7      # 3 bits: 0-7
            dy = (byte_val >> 2) & 0x7      # 3 bits: 0-7
            dz = byte_val & 0x3             # 2 bits: 0-3
            # Convert to signed: 3-bit signed (-4 to 3), 2-bit signed (-2 to 1)
            def to_signed_3(v): return v - 8 if v & 4 else v
            def to_signed_2(v): return v - 4 if v & 2 else v
            deltas.append([to_signed_3(dx), to_signed_3(dy), to_signed_2(dz)])
            bit_pos += 8
        else:
            break

    deltas = np.array(deltas, dtype=np.int8)
    print(f"  Decoded {len(deltas)} deltas (3,3,2 bit packing)")
    print(f"  Delta ranges: X[{deltas[:,0].min()},{deltas[:,0].max()}], Y[{deltas[:,1].min()},{deltas[:,1].max()}], Z[{deltas[:,2].min()},{deltas[:,2].max()}]")

    return deltas

def parse_gcm1_morph_deltas(filepath):
    """Parse GCM1 morph target deltas."""
    with open(filepath, 'rb') as f:
        data = f.read()
    header = data[:48]
    vals = [struct.unpack('<I', header[i:i+4])[0] for i in range(0, 48, 4)]
    count = vals[2]
    morph_data = data[48:]

    # Skip 12-byte sub-header
    actual_data = morph_data[12:]
    print(f"  GCM1: {count} vertices, {len(actual_data)} bytes data ({len(actual_data)/count:.4f} bytes/vert)")

    # 0.458 bytes/vert = 3.66 bits/vert = 1.22 bits/component
    # Very compressed - likely 1 bit per component (sign) + shared magnitude table
    # Or RLE / delta encoding

    data_bytes = np.frombuffer(actual_data, dtype=np.uint8)
    print(f"  Byte range: {data_bytes.min()}-{data_bytes.max()}, unique: {len(np.unique(data_bytes))}")

    # Try: 4,2,2 bit packing = 8 bits for 3 components
    deltas = []
    for byte_val in actual_data:
        if len(deltas) >= count:
            break
        dx = (byte_val >> 4) & 0xF      # 4 bits: 0-15
        dy = (byte_val >> 2) & 0x3      # 2 bits: 0-3
        dz = byte_val & 0x3             # 2 bits: 0-3
        def to_signed_4(v): return v - 16 if v & 8 else v
        def to_signed_2(v): return v - 4 if v & 2 else v
        deltas.append([to_signed_4(dx), to_signed_2(dy), to_signed_2(dz)])

    deltas = np.array(deltas, dtype=np.int8)
    print(f"  Decoded {len(deltas)} deltas (4,2,2 bit packing)")
    print(f"  Delta ranges: X[{deltas[:,0].min()},{deltas[:,0].max()}], Y[{deltas[:,1].min()},{deltas[:,1].max()}], Z[{deltas[:,2].min()},{deltas[:,2].max()}]")

    return deltas

def add_morph_targets_to_gltf(base_gltf_path, base_bin_path, morph_deltas, output_gltf_path, output_bin_path, target_name="morphTarget"):
    """Add morph target to existing GLTF."""
    with open(base_gltf_path, 'r') as f:
        gltf = json.load(f)
    with open(base_bin_path, 'rb') as f:
        bin_data = bytearray(f.read())

    # Find position accessor
    pos_accessor_idx = None
    pos_bv = None
    for i, acc in enumerate(gltf['accessors']):
        if acc.get('type') == 'VEC3' and acc.get('componentType') == 5126:
            pos_accessor_idx = i
            pos_bv = gltf['bufferViews'][acc['bufferView']]
            break

    if pos_accessor_idx is None:
        print("  ERROR: No position accessor found")
        return

    byte_offset = pos_bv.get('byteOffset', 0) + gltf['accessors'][pos_accessor_idx].get('byteOffset', 0)
    count = gltf['accessors'][pos_accessor_idx]['count']
    stride = pos_bv.get('byteStride', 12)

    print(f"  Base mesh: {count} vertices, stride={stride}")
    print(f"  Morph deltas: {len(morph_deltas)} vertices")

    # Apply morph to first N vertices (or all if morph has fewer)
    n = min(count, len(morph_deltas))

    # Scale factor for morph deltas (they're small integers)
    scale = 0.01  # 1 unit = 0.01 world units

    # Create morphed positions
    morphed_positions = np.zeros((n, 3), dtype=np.float32)
    for i in range(n):
        # Read original position
        off = byte_offset + i * stride
        if off + 12 <= len(bin_data):
            x, y, z = struct.unpack('<fff', bin_data[off:off+12])
            morphed_positions[i] = [x + morph_deltas[i,0] * scale,
                                   y + morph_deltas[i,1] * scale,
                                   z + morph_deltas[i,2] * scale]

    # Add new buffer view and accessor for morph target
    morph_bin_offset = len(bin_data)
    morph_bin_data = morphed_positions.tobytes()
    bin_data.extend(morph_bin_data)

    morph_bv_idx = len(gltf['bufferViews'])
    gltf['bufferViews'].append({
        'buffer': 0,
        'byteOffset': morph_bin_offset,
        'byteLength': len(morph_bin_data),
        'byteStride': 12,
    })

    morph_acc_idx = len(gltf['accessors'])
    min_vals = morphed_positions.min(axis=0).tolist()
    max_vals = morphed_positions.max(axis=0).tolist()
    gltf['accessors'].append({
        'bufferView': morph_bv_idx,
        'byteOffset': 0,
        'componentType': 5126,
        'count': n,
        'type': 'VEC3',
        'min': min_vals,
        'max': max_vals,
        'name': target_name,
    })

    # Add morph target to primitive
    for mesh in gltf['meshes']:
        for prim in mesh['primitives']:
            if 'targets' not in prim:
                prim['targets'] = []
            prim['targets'].append({'POSITION': morph_acc_idx})

    # Update buffer byteLength
    gltf['buffers'][0]['byteLength'] = len(bin_data)

    # Write output
    with open(output_gltf_path, 'w') as f:
        json.dump(gltf, f, indent=2)
    with open(output_bin_path, 'wb') as f:
        f.write(bin_data)

    print(f"  Added morph target '{target_name}' to {output_gltf_path.name}")

def main():
    print("=== Integrating Morph Targets into GLTF ===\n")

    # 1. Parse morph deltas
    print("1. Parsing GCR1 morph deltas (ObjMorphData)...")
    gcr1_deltas = parse_gcr1_morph_deltas(ASSETS_DIR / 'Data/Additional/ObjMorphData.dat')

    print("\n2. Parsing GCM1 morph deltas (VehicleMorphData)...")
    gcm1_deltas = parse_gcm1_morph_deltas(ASSETS_DIR / 'Data/Additional/VehicleMorphData.dat')

    # 2. Load base meshes
    print("\n3. Loading base meshes...")
    obj_skinned_pos = read_gcs1_vertices(ASSETS_DIR / 'Data/Additional/ObjSkinnedVertData.dat')
    print(f"   ObjSkinnedVertData: {len(obj_skinned_pos)} vertices")

    vehicle_pos, vehicle_raw, vmin, vmax = read_gcv1_vertices(ASSETS_DIR / 'Data/Additional/VehicleVertData.dat')
    print(f"   VehicleVertData: {len(vehicle_pos)} vertices")

    env_pos, env_raw, emin, emax = read_gcv1_vertices(ASSETS_DIR / 'Data/Additional/EnvVertData.dat')
    print(f"   EnvVertData: {len(env_pos)} vertices")

    # 3. Apply morph targets
    print("\n4. Applying morph targets to GLTF...")

    # ObjSkinned: GCR1 has 3.01M deltas, but base mesh has 37,508
    # GCR1 likely covers multiple meshes or is indexed
    # Apply to ObjSkinnedVertData
    add_morph_targets_to_gltf(
        OUTPUT_DIR / 'ObjSkinnedVertData.gltf',
        OUTPUT_DIR / 'ObjSkinnedVertData.bin',
        gcr1_deltas,
        OUTPUT_DIR / 'ObjSkinnedVertData_morph.gltf',
        OUTPUT_DIR / 'ObjSkinnedVertData_morph.bin',
        'GCR1_Morph'
    )

    # Vehicle: GCM1 has 2.26M deltas, base has 21,853
    # GCM1 count (2.26M) >> VehicleVertData (21,853) + EnvVertData (1,296) combined
    # So morph data likely spans multiple meshes
    # Try applying to VehicleVertData
    add_morph_targets_to_gltf(
        OUTPUT_DIR / 'VehicleVertData.gltf',
        OUTPUT_DIR / 'VehicleVertData.bin',
        gcm1_deltas,
        OUTPUT_DIR / 'VehicleVertData_morph.gltf',
        OUTPUT_DIR / 'VehicleVertData_morph.bin',
        'GCM1_Morph'
    )

    print("\n=== Morph Target Integration Complete ===")

if __name__ == '__main__':
    main()
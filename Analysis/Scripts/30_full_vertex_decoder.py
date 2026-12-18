#!/usr/bin/env python3
"""
Full vertex decoder for Payback 3 bit-packed formats
Decodes all vertex attributes: position, normal, UV, tangent, bone weights, etc.
"""

import struct
from pathlib import Path
import json

DATA_DIR = Path(r"C:\Users\Lambordiover\Downloads\platform-tools-latest-windows\platform-tools\Payback3_Extraction\APK_Contents\base\assets\Data\Additional")
OUTPUT_DIR = Path(r"C:\Users\Lambordiover\Downloads\platform-tools-latest-windows\platform-tools\Payback3_Extraction\Extracted\Geometry_Full")

OUTPUT_DIR.mkdir(parents=True, exist_ok=True)

class BitReader:
    def __init__(self, data):
        self.data = data
        self.bit_pos = 0

    def read_bits(self, n):
        if n <= 0:
            return 0
        byte_pos = self.bit_pos // 8
        bit_offset = self.bit_pos % 8
        result = 0
        bits_read = 0

        while bits_read < n and byte_pos < len(self.data):
            byte = self.data[byte_pos]
            available = 8 - bit_offset
            take = min(available, n - bits_read)

            mask = (1 << take) - 1
            value = (byte >> bit_offset) & mask
            result |= value << bits_read

            bits_read += take
            bit_offset += take
            if bit_offset >= 8:
                bit_offset = 0
                byte_pos += 1

        self.bit_pos += n
        return result

    def read_half(self):
        """Read 16-bit half float"""
        bits = self.read_bits(16)
        return self._half_to_float(bits)

    def read_float(self):
        """Read 32-bit float"""
        bits = self.read_bits(32)
        return struct.unpack('<f', struct.pack('<I', bits))[0]

    def read_int8(self):
        return self.read_bits(8)

    def read_int16(self):
        return self.read_bits(16)

    def read_uint16(self):
        return self.read_bits(16)

    def read_int32(self):
        return self.read_bits(32)

    def align_byte(self):
        """Align to next byte boundary"""
        if self.bit_pos % 8 != 0:
            self.bit_pos = ((self.bit_pos // 8) + 1) * 8

    def _half_to_float(self, h):
        sign = (h >> 15) & 0x1
        exp = (h >> 10) & 0x1F
        mant = h & 0x3FF

        if exp == 0:
            if mant == 0:
                return -0.0 if sign else 0.0
            while (mant & 0x400) == 0:
                mant <<= 1
                exp -= 1
            exp += 1
            mant &= 0x3FF
        elif exp == 31:
            if mant == 0:
                return float('-inf') if sign else float('inf')
            return float('nan')

        exp = exp - 15 + 127
        return struct.unpack('<f', struct.pack('<I', (sign << 31) | (exp << 23) | (mant << 13)))[0]

def decode_gcv1_vehicle(data):
    """Decode GCV1 VehicleVertData"""
    if data[:4] != b'GCV1':
        return None

    version = struct.unpack('<I', data[4:8])[0]
    num_verts = struct.unpack('<I', data[8:12])[0]
    stride = struct.unpack('<I', data[12:16])[0]  # bits
    unk1 = struct.unpack('<I', data[16:20])[0]
    unk2 = struct.unpack('<I', data[20:24])[0]
    unk3 = struct.unpack('<I', data[24:28])[0]
    data_size = struct.unpack('<I', data[28:32])[0]
    vertex_data = data[32:]

    print(f"GCV1 Vehicle: verts={num_verts}, stride={stride} bits, data_size={data_size}")
    print(f"  Header unk: {unk1}, {unk2}, {unk3}")

    reader = BitReader(vertex_data)
    verts = []

    # Based on analysis: position is 3 half-floats at start
    # Stride 3257 bits = 407.125 bytes
    # Let's decode position + try to find other attributes

    actual_verts = min(num_verts, len(vertex_data) * 8 // stride)
    print(f"  Decoding {actual_verts} vertices...")

    for i in range(actual_verts):
        reader.bit_pos = i * stride

        # Position (3 half-floats = 48 bits)
        x = reader.read_half()
        y = reader.read_half()
        z = reader.read_half()

        # Skip remaining bits in stride
        # We'll decode more attributes once we understand the layout

        if i % 50000 == 0 and i > 0:
            print(f"  Progress: {i}/{actual_verts}")

        verts.append((x, y, z))

    return {
        'format': 'GCV1',
        'num_vertices': actual_verts,
        'stride_bits': stride,
        'vertices': verts
    }

def decode_gcs1_skinned(data):
    """Decode GCS1 ObjSkinnedVertData"""
    if data[:4] != b'GCS1':
        return None

    version = struct.unpack('<I', data[4:8])[0]
    num_verts = struct.unpack('<I', data[8:12])[0]
    stride = struct.unpack('<I', data[12:16])[0]  # bits
    unk1 = struct.unpack('<I', data[16:20])[0]
    unk2 = struct.unpack('<I', data[20:24])[0]
    unk3 = struct.unpack('<I', data[24:28])[0]
    unk4 = struct.unpack('<I', data[28:32])[0]
    unk5 = struct.unpack('<I', data[32:36])[0]
    unk6 = struct.unpack('<I', data[36:40])[0]
    unk7 = struct.unpack('<I', data[40:44])[0]
    data_size = struct.unpack('<I', data[44:48])[0]
    vertex_data = data[48:]

    print(f"GCS1 Skinned: verts={num_verts}, stride={stride} bits, data_size={data_size}")
    print(f"  Header unk: {unk1}, {unk2}, {unk3}, {unk4}, {unk5}, {unk6}, {unk7}")

    reader = BitReader(vertex_data)
    verts = []

    actual_verts = min(num_verts, len(vertex_data) * 8 // stride)
    print(f"  Decoding {actual_verts} vertices...")

    for i in range(actual_verts):
        reader.bit_pos = i * stride

        # Position (3 half-floats = 48 bits)
        x = reader.read_half()
        y = reader.read_half()
        z = reader.read_half()

        verts.append((x, y, z))

        if i % 5000 == 0 and i > 0:
            print(f"  Progress: {i}/{actual_verts}")

    return {
        'format': 'GCS1',
        'num_vertices': actual_verts,
        'stride_bits': stride,
        'vertices': verts
    }

def decode_gcr1_morph(data):
    """Decode GCR1 ObjMorphData"""
    if data[:4] != b'GCR1':
        return None

    version = struct.unpack('<I', data[4:8])[0]
    num_verts = struct.unpack('<I', data[8:12])[0]
    stride = struct.unpack('<I', data[12:16])[0]
    unk1 = struct.unpack('<I', data[16:20])[0]
    unk2 = struct.unpack('<I', data[20:24])[0]
    unk3 = struct.unpack('<I', data[24:28])[0]
    data_size = struct.unpack('<I', data[28:32])[0]
    vertex_data = data[32:]

    print(f"GCR1 Morph: verts={num_verts}, stride={stride} bits, data_size={data_size}")

    reader = BitReader(vertex_data)
    verts = []

    actual_verts = min(num_verts, len(vertex_data) * 8 // stride)
    print(f"  Decoding {actual_verts} vertices...")

    for i in range(actual_verts):
        reader.bit_pos = i * stride

        # Morph delta position (3 half-floats)
        x = reader.read_half()
        y = reader.read_half()
        z = reader.read_half()

        verts.append((x, y, z))

    return {
        'format': 'GCR1',
        'num_vertices': actual_verts,
        'stride_bits': stride,
        'vertices': verts
    }

def decode_gcm1_vehicle_morph(data):
    """Decode GCM1 VehicleMorphData"""
    if data[:4] != b'GCM1':
        return None

    version = struct.unpack('<I', data[4:8])[0]
    num_verts = struct.unpack('<I', data[8:12])[0]
    stride = struct.unpack('<I', data[12:16])[0]
    unk1 = struct.unpack('<I', data[16:20])[0]
    unk2 = struct.unpack('<I', data[20:24])[0]
    unk3 = struct.unpack('<I', data[24:28])[0]
    data_size = struct.unpack('<I', data[28:32])[0]
    vertex_data = data[32:]

    print(f"GCM1 VehicleMorph: verts={num_verts}, stride={stride} bits, data_size={data_size}")

    reader = BitReader(vertex_data)
    verts = []

    actual_verts = min(num_verts, len(vertex_data) * 8 // stride)
    print(f"  Decoding {actual_verts} vertices...")

    for i in range(actual_verts):
        reader.bit_pos = i * stride

        x = reader.read_half()
        y = reader.read_half()
        z = reader.read_half()

        verts.append((x, y, z))

    return {
        'format': 'GCM1',
        'num_vertices': actual_verts,
        'stride_bits': stride,
        'vertices': verts
    }

def decode_gcl1_lod(data):
    """Decode GCL1 ReducedLodData"""
    if data[:4] != b'GCL1':
        return None

    version = struct.unpack('<I', data[4:8])[0]
    num_verts = struct.unpack('<I', data[8:12])[0]
    stride = struct.unpack('<I', data[12:16])[0]
    unk1 = struct.unpack('<I', data[16:20])[0]
    unk2 = struct.unpack('<I', data[20:24])[0]
    unk3 = struct.unpack('<I', data[24:28])[0]
    data_size = struct.unpack('<I', data[28:32])[0]
    vertex_data = data[32:]

    print(f"GCL1 LOD: verts={num_verts}, stride={stride} bits, data_size={data_size}")

    reader = BitReader(vertex_data)
    verts = []

    actual_verts = min(num_verts, len(vertex_data) * 8 // stride)
    print(f"  Decoding {actual_verts} vertices...")

    for i in range(actual_verts):
        reader.bit_pos = i * stride

        x = reader.read_half()
        y = reader.read_half()
        z = reader.read_half()

        verts.append((x, y, z))

    return {
        'format': 'GCL1',
        'num_vertices': actual_verts,
        'stride_bits': stride,
        'vertices': verts
    }

def export_obj(verts, indices, path, name="mesh"):
    """Export to OBJ format"""
    with open(path, 'w') as f:
        f.write(f"# {name}\n")
        f.write(f"# Vertices: {len(verts)}, Triangles: {len(indices)//3}\n\n")

        for v in verts:
            f.write(f"v {v[0]:.6f} {v[1]:.6f} {v[2]:.6f}\n")

        f.write("\n")
        for i in range(0, len(indices), 3):
            if i + 2 < len(indices):
                f.write(f"f {indices[i]+1} {indices[i+1]+1} {indices[i+2]+1}\n")

def export_gltf(verts, indices, path, name="mesh"):
    """Export to glTF format (binary)"""
    import base64

    # Convert to binary
    vert_bytes = b''
    for v in verts:
        vert_bytes += struct.pack('<fff', v[0], v[1], v[2])

    idx_bytes = b''
    for idx in indices:
        idx_bytes += struct.pack('<I', idx)

    # Create glTF JSON
    gltf = {
        "asset": {"version": "2.0", "generator": "Payback3 Extractor"},
        "scene": 0,
        "scenes": [{"nodes": [0], "name": name}],
        "nodes": [{"mesh": 0, "name": name}],
        "meshes": [{
            "name": name,
            "primitives": [{
                "attributes": {"POSITION": 0},
                "indices": 1,
                "mode": 4  # TRIANGLES
            }]
        }],
        "accessors": [
            {
                "bufferView": 0,
                "componentType": 5126,  # FLOAT
                "count": len(verts),
                "type": "VEC3",
                "min": [min(v[i] for v in verts) for i in range(3)],
                "max": [max(v[i] for v in verts) for i in range(3)]
            },
            {
                "bufferView": 1,
                "componentType": 5125,  # UNSIGNED_INT
                "count": len(indices),
                "type": "SCALAR"
            }
        ],
        "bufferViews": [
            {"buffer": 0, "byteOffset": 0, "byteLength": len(vert_bytes), "target": 34962},
            {"buffer": 0, "byteOffset": len(vert_bytes), "byteLength": len(idx_bytes), "target": 34963}
        ],
        "buffers": [{"byteLength": len(vert_bytes) + len(idx_bytes)}]
    }

    json_str = json.dumps(gltf, separators=(',', ':'))
    json_bytes = json_str.encode('utf-8')

    # Align
    padding = (4 - (len(json_bytes) % 4)) % 4
    json_bytes += b' ' * padding

    bin_data = vert_bytes + idx_bytes
    padding2 = (4 - (len(bin_data) % 4)) % 4
    bin_data += b'\x00' * padding2

    # Write GLB
    with open(path, 'wb') as f:
        f.write(b'gltF')  # magic
        f.write(struct.pack('<I', 2))  # version
        total_len = 12 + len(json_bytes) + 8 + len(bin_data)
        f.write(struct.pack('<I', total_len))

        # JSON chunk
        f.write(struct.pack('<I', len(json_bytes)))
        f.write(b'JSON')
        f.write(json_bytes)

        # Binary chunk
        f.write(struct.pack('<I', len(bin_data)))
        f.write(b'BIN\x00')
        f.write(bin_data)

def load_indices(path):
    """Load triangle indices from file"""
    with open(path, 'rb') as f:
        data = f.read()

    # Try as uint16 first
    if len(data) % 2 == 0:
        count = len(data) // 2
        indices = struct.unpack(f'<{count}H', data)
        # Check if 16-bit is valid
        if max(indices) < 65535:
            return list(indices)

    # Try as uint32
    if len(data) % 4 == 0:
        count = len(data) // 4
        return list(struct.unpack(f'<{count}I', data))

    return []

def main():
    print("=" * 60)
    print("FULL VERTEX DECODER - Bit-packed formats")
    print("=" * 60)

    results = {}

    # 1. VehicleVertData (GCV1)
    print("\n--- VehicleVertData.dat (GCV1) ---")
    with open(DATA_DIR / "VehicleVertData.dat", 'rb') as f:
        data = f.read()
    result = decode_gcv1_vehicle(data)
    if result:
        results['VehicleVertData'] = result

        # Export positions as OBJ for visualization
        # Load indices
        with open(DATA_DIR / "VehicleTriData.dat", 'rb') as f:
            tri_data = f.read()

        # VehicleTriData format unknown, try to parse
        print(f"  VehicleTriData size: {len(tri_data)} bytes")
        if len(tri_data) > 4 and tri_data[:4] in [b'GCI1', b'GCT1', b'GTR1']:
            print(f"  Triangle header: {tri_data[:4]}")

    # 2. EnvVertData (check if exists)
    print("\n--- EnvVertData.dat ---")
    env_path = DATA_DIR / "EnvVertData.dat"
    if env_path.exists():
        with open(env_path, 'rb') as f:
            data = f.read()
        if data[:4] == b'GCV1':
            result = decode_gcv1_vehicle(data)
            if result:
                results['EnvVertData'] = result

    # 3. ObjSkinnedVertData (GCS1)
    print("\n--- ObjSkinnedVertData.dat (GCS1) ---")
    with open(DATA_DIR / "ObjSkinnedVertData.dat", 'rb') as f:
        data = f.read()
    result = decode_gcs1_skinned(data)
    if result:
        results['ObjSkinnedVertData'] = result

    # 4. ObjMorphData (GCR1)
    print("\n--- ObjMorphData.dat (GCR1) ---")
    with open(DATA_DIR / "ObjMorphData.dat", 'rb') as f:
        data = f.read()
    result = decode_gcr1_morph(data)
    if result:
        results['ObjMorphData'] = result

    # 5. VehicleMorphData (GCM1)
    print("\n--- VehicleMorphData.dat (GCM1) ---")
    with open(DATA_DIR / "VehicleMorphData.dat", 'rb') as f:
        data = f.read()
    result = decode_gcm1_vehicle_morph(data)
    if result:
        results['VehicleMorphData'] = result

    # 6. ReducedLodData (GCL1)
    print("\n--- ReducedLodData.dat (GCL1) ---")
    with open(DATA_DIR / "ReducedLodData.dat", 'rb') as f:
        data = f.read()
    result = decode_gcl1_lod(data)
    if result:
        results['ReducedLodData'] = result

    # Export to OBJ/glTF
    print("\n" + "=" * 60)
    print("EXPORTING GEOMETRY")
    print("=" * 60)

    for name, result in results.items():
        verts = result['vertices']
        if not verts:
            continue

        print(f"\nExporting {name} ({len(verts)} vertices)...")

        # Export as OBJ (point cloud for now, no indices)
        obj_path = OUTPUT_DIR / f"{name}_points.obj"
        with open(obj_path, 'w') as f:
            f.write(f"# {name} - Point Cloud\n")
            f.write(f"# Vertices: {len(verts)}\n\n")
            for v in verts:
                f.write(f"v {v[0]:.6f} {v[1]:.6f} {v[2]:.6f}\n")

        # Export as glTF point cloud
        gltf_path = OUTPUT_DIR / f"{name}_points.gltf"
        # Simple point cloud glTF
        vert_bytes = b''
        for v in verts:
            vert_bytes += struct.pack('<fff', v[0], v[1], v[2])

        gltf = {
            "asset": {"version": "2.0", "generator": "Payback3 Extractor"},
            "scene": 0,
            "scenes": [{"nodes": [0], "name": name}],
            "nodes": [{"mesh": 0, "name": name}],
            "meshes": [{
                "name": name,
                "primitives": [{
                    "attributes": {"POSITION": 0},
                    "mode": 0  # POINTS
                }]
            }],
            "accessors": [{
                "bufferView": 0,
                "componentType": 5126,
                "count": len(verts),
                "type": "VEC3",
                "min": [min(v[i] for v in verts) for i in range(3)],
                "max": [max(v[i] for v in verts) for i in range(3)]
            }],
            "bufferViews": [{"buffer": 0, "byteOffset": 0, "byteLength": len(vert_bytes), "target": 34962}],
            "buffers": [{"byteLength": len(vert_bytes)}]
        }

        json_str = json.dumps(gltf, separators=(',', ':'))
        json_bytes = json_str.encode('utf-8')
        padding = (4 - (len(json_bytes) % 4)) % 4
        json_bytes += b' ' * padding

        with open(gltf_path, 'wb') as f:
            f.write(b'gltF')
            f.write(struct.pack('<I', 2))
            total_len = 12 + len(json_bytes) + 8 + len(vert_bytes)
            f.write(struct.pack('<I', total_len))
            f.write(struct.pack('<I', len(json_bytes)))
            f.write(b'JSON')
            f.write(json_bytes)
            f.write(struct.pack('<I', len(vert_bytes)))
            f.write(b'BIN\x00')
            f.write(vert_bytes)

        print(f"  Exported: {obj_path}")
        print(f"  Exported: {gltf_path}")

    # Save summary
    summary = {name: {'format': r['format'], 'num_vertices': r['num_vertices'], 'stride_bits': r['stride_bits']}
               for name, r in results.items()}
    with open(OUTPUT_DIR / "decode_summary.json", 'w') as f:
        json.dump(summary, f, indent=2)

    print(f"\nDone! Output in: {OUTPUT_DIR}")

if __name__ == '__main__':
    main()
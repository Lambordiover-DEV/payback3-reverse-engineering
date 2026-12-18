#!/usr/bin/env python3
"""
Fast geometry exporter for Payback 3 bit-packed formats
Uses numpy for performance, exports to OBJ and glTF
"""

import struct
import json
from pathlib import Path
import sys

try:
    import numpy as np
    HAS_NUMPY = True
except ImportError:
    HAS_NUMPY = False
    print("NumPy not available, using pure Python (slower)")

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
        bits = self.read_bits(16)
        return self._half_to_float(bits)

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

def decode_vertices_bitpacked(vertex_data, num_verts, stride_bits):
    """Decode positions from bit-packed vertex data (3 half-floats = 48 bits per vertex)"""
    # Use pure Python version (more reliable for bit-packed data)
    return decode_vertices_python(vertex_data, num_verts, stride_bits)

def decode_vertices_python(vertex_data, num_verts, stride_bits):
    reader = BitReader(vertex_data)
    verts = []
    actual_verts = min(num_verts, len(vertex_data) * 8 // stride_bits)

    for i in range(actual_verts):
        reader.bit_pos = i * stride_bits
        x = reader.read_half()
        y = reader.read_half()
        z = reader.read_half()
        verts.append((x, y, z))

        if i % 50000 == 0 and i > 0:
            print(f"  Progress: {i}/{actual_verts}")

    return verts

def decode_vertices_numpy(vertex_data, num_verts, stride_bits):
    """Vectorized numpy decoder"""
    byte_data = np.frombuffer(vertex_data, dtype=np.uint8)
    actual_verts = min(num_verts, len(byte_data) * 8 // stride_bits)
    verts = np.zeros((actual_verts, 3), dtype=np.float32)

    # Process in chunks for memory efficiency
    chunk_size = 10000
    for chunk_start in range(0, actual_verts, chunk_size):
        chunk_end = min(chunk_start + chunk_size, actual_verts)
        chunk_verts = chunk_end - chunk_start

        # For each vertex in chunk, read 3 half-floats
        for i in range(chunk_verts):
            vert_idx = chunk_start + i
            bit_offset = vert_idx * stride_bits
            byte_offset = bit_offset // 8
            bit_pos = bit_offset % 8

            # Read 48 bits (3 half-floats) starting from bit_offset
            # We need to extract 6 bytes (48 bits) but handle bit alignment
            bits_needed = 48
            val = 0
            bits_read = 0
            b = byte_offset
            bp = bit_pos

            while bits_read < bits_needed and b < len(byte_data):
                available = 8 - bp
                take = min(available, bits_needed - bits_read)
                mask = (1 << take) - 1
                v = (byte_data[b] >> bp) & mask
                val |= v << bits_read
                bits_read += take
                bp += take
                if bp >= 8:
                    bp = 0
                    b += 1

            # Now val has 48 bits = 3 x 16-bit half-floats
            for j in range(3):
                h = (val >> (j * 16)) & 0xFFFF
                verts[vert_idx, j] = half_to_float_numpy(h)

        if chunk_end % 50000 == 0:
            print(f"  Progress: {chunk_end}/{actual_verts}")

    return [tuple(v) for v in verts]

def half_to_float_numpy(h):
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
            return -np.inf if sign else np.inf
        return np.nan
    exp = exp - 15 + 127
    return struct.unpack('<f', struct.pack('<I', (sign << 31) | (exp << 23) | (mant << 13)))[0]

def load_triangles(tri_path):
    """Load triangle indices from file"""
    with open(tri_path, 'rb') as f:
        data = f.read()

    if len(data) < 4:
        return []

    header = struct.unpack('<I', data[:4])[0]
    idx_data = data[4:]

    # Try to find correct offset (some files have extra byte after header)
    for skip in [0, 1, 2, 3]:
        test_data = idx_data[skip:]
        if len(test_data) % 2 == 0:
            count = len(test_data) // 2
            indices = struct.unpack(f'<{count}H', test_data)
            # Check if reasonable (max index should be within vertex count range)
            if max(indices) < 100000:  # reasonable max
                # Check if triangle list (count % 3 == 0) or has 0xFFFF separators
                if count % 3 == 0 or 65535 in indices:
                    print(f"  Triangle header: {header}, skip: {skip}, indices: {count}, max: {max(indices)}")
                    return list(indices), skip

    # Default: skip 0
    if len(idx_data) % 2 == 0:
        count = len(idx_data) // 2
        indices = struct.unpack(f'<{count}H', idx_data)
        print(f"  Triangle header: {header}, skip: 0, indices: {count}, max: {max(indices)}")
        return list(indices), 0

    return [], 0

def apply_base_vertex(indices, vertex_count):
    """Apply base vertex correction: indices >= vertex_count have base_vertex = vertex_count subtracted"""
    base = vertex_count
    return [idx - base if idx >= base else idx for idx in indices]

def process_triangles(indices, skip_value=0):
    """Convert raw indices to triangle list, handling 0xFFFF as primitive restart"""
    triangles = []

    if 65535 in indices:
        # Triangle strips with 0xFFFF restart
        strip = []
        for idx in indices:
            if idx == 65535:
                # Convert strip to triangles
                for i in range(len(strip) - 2):
                    if i % 2 == 0:
                        triangles.append((strip[i], strip[i+1], strip[i+2]))
                    else:
                        triangles.append((strip[i], strip[i+2], strip[i+1]))
                strip = []
            else:
                strip.append(idx)
        # Final strip
        for i in range(len(strip) - 2):
            if i % 2 == 0:
                triangles.append((strip[i], strip[i+1], strip[i+2]))
            else:
                triangles.append((strip[i], strip[i+2], strip[i+1]))
    else:
        # Triangle list (groups of 3)
        for i in range(0, len(indices) - 2, 3):
            triangles.append((indices[i], indices[i+1], indices[i+2]))

    return triangles

def export_obj(verts, triangles, path, name="mesh"):
    with open(path, 'w') as f:
        f.write(f"# {name}\n")
        f.write(f"# Vertices: {len(verts)}, Triangles: {len(triangles)}\n\n")
        for v in verts:
            f.write(f"v {v[0]:.6f} {v[1]:.6f} {v[2]:.6f}\n")
        f.write("\n")
        for tri in triangles:
            f.write(f"f {tri[0]+1} {tri[1]+1} {tri[2]+1}\n")

def export_gltf(verts, triangles, path, name="mesh"):
    vert_bytes = b''
    for v in verts:
        vert_bytes += struct.pack('<fff', v[0], v[1], v[2])

    idx_bytes = b''
    for tri in triangles:
        for idx in tri:
            idx_bytes += struct.pack('<I', idx)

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
                "mode": 4
            }]
        }],
        "accessors": [
            {
                "bufferView": 0,
                "componentType": 5126,
                "count": len(verts),
                "type": "VEC3",
                "min": [min(v[i] for v in verts) for i in range(3)],
                "max": [max(v[i] for v in verts) for i in range(3)]
            },
            {
                "bufferView": 1,
                "componentType": 5125,
                "count": len(triangles) * 3,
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
    padding = (4 - (len(json_bytes) % 4)) % 4
    json_bytes += b' ' * padding

    bin_data = vert_bytes + idx_bytes
    padding2 = (4 - (len(bin_data) % 4)) % 4
    bin_data += b'\x00' * padding2

    with open(path, 'wb') as f:
        f.write(b'gltF')
        f.write(struct.pack('<I', 2))
        # Header (12) + Chunk1 header (8) + json + Chunk2 header (8) + bin
        total_len = 12 + 8 + len(json_bytes) + 8 + len(bin_data)
        f.write(struct.pack('<I', total_len))
        f.write(struct.pack('<I', len(json_bytes)))
        f.write(b'JSON')
        f.write(json_bytes)
        f.write(struct.pack('<I', len(bin_data)))
        f.write(b'BIN\x00')
        f.write(bin_data)

def decode_gcv1(filepath, name):
    """Decode GCV1 format (VehicleVertData, EnvVertData)"""
    with open(filepath, 'rb') as f:
        data = f.read()

    if data[:4] != b'GCV1':
        return None

    version = struct.unpack('<I', data[4:8])[0]
    num_verts = struct.unpack('<I', data[8:12])[0]
    stride = struct.unpack('<I', data[12:16])[0]
    vertex_data = data[32:]

    print(f"{name} (GCV1): header_verts={num_verts}, stride={stride} bits, data_size={len(vertex_data)}")

    verts = decode_vertices_bitpacked(vertex_data, num_verts, stride)
    print(f"  Decoded {len(verts)} vertices")

    return {
        'name': name,
        'format': 'GCV1',
        'vertices': verts,
        'header_verts': num_verts,
        'stride_bits': stride
    }

def decode_gcs1(filepath, name):
    """Decode GCS1 format (ObjSkinnedVertData)"""
    with open(filepath, 'rb') as f:
        data = f.read()

    if data[:4] != b'GCS1':
        return None

    version = struct.unpack('<I', data[4:8])[0]
    num_verts = struct.unpack('<I', data[8:12])[0]
    stride = struct.unpack('<I', data[12:16])[0]
    vertex_data = data[48:]

    print(f"{name} (GCS1): header_verts={num_verts}, stride={stride} bits, data_size={len(vertex_data)}")

    verts = decode_vertices_bitpacked(vertex_data, num_verts, stride)
    print(f"  Decoded {len(verts)} vertices")

    return {
        'name': name,
        'format': 'GCS1',
        'vertices': verts,
        'header_verts': num_verts,
        'stride_bits': stride
    }

def main():
    print("=" * 60)
    print("PAYBACK 3 GEOMETRY EXPORTER")
    print("=" * 60)

    meshes = []

    # 1. VehicleVertData + VehicleTriData
    print("\n--- VehicleVertData ---")
    vehicle = decode_gcv1(DATA_DIR / "VehicleVertData.dat", "VehicleVertData")
    if vehicle:
        print("  Loading VehicleTriData...")
        indices, skip = load_triangles(DATA_DIR / "VehicleTriData.dat")
        triangles = process_triangles(indices)
        print(f"  Triangles: {len(triangles)}")

        # Filter triangles to valid vertex range
        valid_tris = [t for t in triangles if all(v < len(vehicle['vertices']) for v in t)]
        print(f"  Valid triangles: {len(valid_tris)}")

        export_obj(vehicle['vertices'], valid_tris, OUTPUT_DIR / "VehicleVertData.obj", "VehicleVertData")
        export_gltf(vehicle['vertices'], valid_tris, OUTPUT_DIR / "VehicleVertData.glb", "VehicleVertData")
        print(f"  Exported to {OUTPUT_DIR}/VehicleVertData.obj/.glb")
        meshes.append(vehicle)

    # 2. EnvVertData + EnvTriData
    print("\n--- EnvVertData ---")
    if (DATA_DIR / "EnvVertData.dat").exists():
        env = decode_gcv1(DATA_DIR / "EnvVertData.dat", "EnvVertData")
        if env:
            print("  Loading EnvTriData...")
            indices, skip = load_triangles(DATA_DIR / "EnvTriData.dat")
            triangles = process_triangles(indices)
            print(f"  Triangles: {len(triangles)}")

            valid_tris = [t for t in triangles if all(v < len(env['vertices']) for v in t)]
            print(f"  Valid triangles: {len(valid_tris)}")

            export_obj(env['vertices'], valid_tris, OUTPUT_DIR / "EnvVertData.obj", "EnvVertData")
            export_gltf(env['vertices'], valid_tris, OUTPUT_DIR / "EnvVertData.glb", "EnvVertData")
            print(f"  Exported to {OUTPUT_DIR}/EnvVertData.obj/.glb")
            meshes.append(env)

    # 3. ObjSkinnedVertData + ObjSkinnedTriData
    print("\n--- ObjSkinnedVertData ---")
    skinned = decode_gcs1(DATA_DIR / "ObjSkinnedVertData.dat", "ObjSkinnedVertData")
    if skinned:
        print("  Loading ObjSkinnedTriData...")
        indices, skip = load_triangles(DATA_DIR / "ObjSkinnedTriData.dat")
        # Apply base vertex correction: indices >= vertex_count have base subtracted
        vertex_count = len(skinned['vertices'])
        indices = apply_base_vertex(indices, vertex_count)
        triangles = process_triangles(indices)
        print(f"  Triangles: {len(triangles)}")

        valid_tris = [t for t in triangles if all(v < len(skinned['vertices']) for v in t)]
        print(f"  Valid triangles: {len(valid_tris)}")

        export_obj(skinned['vertices'], valid_tris, OUTPUT_DIR / "ObjSkinnedVertData.obj", "ObjSkinnedVertData")
        export_gltf(skinned['vertices'], valid_tris, OUTPUT_DIR / "ObjSkinnedVertData.glb", "ObjSkinnedVertData")
        print(f"  Exported to {OUTPUT_DIR}/ObjSkinnedVertData.obj/.glb")
        meshes.append(skinned)

    # 4. ObjVertData + ObjTriData (if exists)
    print("\n--- ObjVertData ---")
    if (DATA_DIR / "ObjVertData.dat").exists():
        obj = decode_gcv1(DATA_DIR / "ObjVertData.dat", "ObjVertData")
        if obj:
            print("  Loading ObjTriData...")
            indices, skip = load_triangles(DATA_DIR / "ObjTriData.dat")
            triangles = process_triangles(indices)
            print(f"  Triangles: {len(triangles)}")

            valid_tris = [t for t in triangles if all(v < len(obj['vertices']) for v in t)]
            print(f"  Valid triangles: {len(valid_tris)}")

            export_obj(obj['vertices'], valid_tris, OUTPUT_DIR / "ObjVertData.obj", "ObjVertData")
            export_gltf(obj['vertices'], valid_tris, OUTPUT_DIR / "ObjVertData.glb", "ObjVertData")
            print(f"  Exported to {OUTPUT_DIR}/ObjVertData.obj/.glb")
            meshes.append(obj)

    # Save summary
    summary = {m['name']: {'format': m['format'], 'num_vertices': len(m['vertices']), 'stride_bits': m['stride_bits']} for m in meshes}
    with open(OUTPUT_DIR / "export_summary.json", 'w') as f:
        json.dump(summary, f, indent=2)

    print(f"\n{'='*60}")
    print("EXPORT COMPLETE")
    print(f"{'='*60}")
    print(f"Output directory: {OUTPUT_DIR}")
    for m in meshes:
        print(f"  {m['name']}: {len(m['vertices'])} verts, {m['format']}, stride={m['stride_bits']} bits")

if __name__ == '__main__':
    main()
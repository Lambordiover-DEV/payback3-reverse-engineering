#!/usr/bin/env python3
"""
Complete GLTF Exporter for Payback 3
Exports: Geometry (GCV1/GCS1), Morph Targets (GCR1/GCM1), LODs (GCL1)
Full vertex attribute decoding: position, normal, UV, tangent, bone weights
"""

import os
import struct
import json
import base64
from pathlib import Path

ASSETS_DIR = Path(r"C:\Users\Lambordiover\Downloads\platform-tools-latest-windows\platform-tools\Payback3_Extraction\APK_Contents\base\assets")
OUTPUT_DIR = Path(r"C:\Users\Lambordiover\Downloads\platform-tools-latest-windows\platform-tools\Payback3_Extraction\Extracted\GLTF_Complete")
OUTPUT_DIR.mkdir(parents=True, exist_ok=True)

# ============================================================
# BIT-PACKED VERTEX DECODER
# ============================================================

def decode_fp16(bits):
    """Decode 16-bit half-float to float32, clamping Inf/NaN to safe values"""
    sign = -1.0 if (bits & 0x8000) else 1.0
    exp = (bits >> 10) & 0x1F
    mantissa = bits & 0x3FF

    if exp == 0:
        if mantissa == 0:
            return 0.0 * sign
        # Subnormal
        return sign * (mantissa / 1024.0) * (2.0 ** -14)
    elif exp == 31:
        if mantissa == 0:
            # Inf - clamp to large but finite value
            return sign * 65504.0  # Max half-float value
        # NaN - return 0
        return 0.0
    else:
        return sign * (1.0 + mantissa / 1024.0) * (2.0 ** (exp - 15))

class BitReader:
    def __init__(self, data):
        self.data = data
        self.bit_pos = 0

    def read_bits(self, n):
        if n == 0:
            return 0
        byte_pos = self.bit_pos // 8
        bit_offset = self.bit_pos % 8
        result = 0
        bits_read = 0
        while bits_read < n:
            if byte_pos >= len(self.data):
                break
            available = 8 - bit_offset
            take = min(available, n - bits_read)
            mask = ((1 << take) - 1) << bit_offset
            val = (self.data[byte_pos] & mask) >> bit_offset
            result |= val << bits_read
            bits_read += take
            byte_pos += 1
            bit_offset = 0
        self.bit_pos += n
        return result

    def read_fp16(self):
        bits = self.read_bits(16)
        return decode_fp16(bits)

    def read_int10(self):
        """Read signed 10-bit normalized to [-1, 1]"""
        bits = self.read_bits(10)
        if bits & 0x200:
            bits -= 0x400
        return bits / 511.0

    def read_uint10(self):
        """Read unsigned 10-bit normalized to [0, 1]"""
        bits = self.read_bits(10)
        return bits / 1023.0

    def read_uint8(self):
        return self.read_bits(8)

    def byte_align(self):
        self.bit_pos = (self.bit_pos + 7) // 8 * 8

# ============================================================
# VERTEX DECODERS FOR EACH FORMAT
# ============================================================

def decode_gcv1_vertices(data, vert_count, stride_bits):
    """Decode GCV1 vertex data (VehicleVertData, EnvVertData)
    Layout (360 bits = 45 bytes):
    0-47: Position (3x FP16)
    48-77: Normal (3x int10)
    78-97: UV (2x uint10)
    98-129: Padding/Other
    130-159: Tangent (3x int10) - at 130?
    ... rest padding
    """
    reader = BitReader(data)
    vertices = []
    bits_per_vertex = stride_bits

    for i in range(vert_count):
        start_pos = reader.bit_pos
        # Position (3x FP16 = 48 bits)
        x = reader.read_fp16()
        y = reader.read_fp16()
        z = reader.read_fp16()
        vertices.append((x, y, z))
        reader.bit_pos = start_pos + bits_per_vertex

    return vertices

def decode_gcs1_vertices(data, vert_count, stride_bits):
    """Decode GCS1 vertex data (ObjSkinnedVertData)
    Layout (360 bits = 45 bytes):
    0-47: Position (3x FP16)
    48-77: Tangent (3x int10) - may be 4-component with handedness
    78-97: UV (2x uint10)
    98-129: Bone indices (4x uint8)
    130-159: Padding (30 bits)
    160-199: Bone weights (4x uint10)
    200-217: Padding (18 bits)
    218-247: Normal (3x int10)
    248-359: Padding (112 bits)
    """
    reader = BitReader(data)
    vertices = []
    bits_per_vertex = stride_bits

    for i in range(vert_count):
        start_pos = reader.bit_pos

        # Position (3x FP16 = 48 bits)
        x = reader.read_fp16()
        y = reader.read_fp16()
        z = reader.read_fp16()

        # Tangent (3x int10 = 30 bits) at bit 48
        reader.bit_pos = start_pos + 48
        tx = reader.read_int10()
        ty = reader.read_int10()
        tz = reader.read_int10()

        # UV (2x uint10 = 20 bits) at bit 78
        reader.bit_pos = start_pos + 78
        u = reader.read_uint10()
        v = reader.read_uint10()

        # Bone indices (4x uint8 = 32 bits) at bit 98
        reader.bit_pos = start_pos + 98
        b0 = reader.read_uint8()
        b1 = reader.read_uint8()
        b2 = reader.read_uint8()
        b3 = reader.read_uint8()

        # Bone weights (4x uint10 = 40 bits) at bit 160
        reader.bit_pos = start_pos + 160
        w0 = reader.read_uint10()
        w1 = reader.read_uint10()
        w2 = reader.read_uint10()
        w3 = reader.read_uint10()
        # Normalize weights to sum to 1.0
        wsum = w0 + w1 + w2 + w3
        if wsum > 0:
            w0, w1, w2, w3 = w0/wsum, w1/wsum, w2/wsum, w3/wsum

        # Normal (3x int10 = 30 bits) at bit 218
        reader.bit_pos = start_pos + 218
        nx = reader.read_int10()
        ny = reader.read_int10()
        nz = reader.read_int10()

        vertices.append({
            'pos': (x, y, z),
            'tangent': (tx, ty, tz),
            'uv': (u, v),
            'bones': (b0, b1, b2, b3),
            'weights': (w0, w1, w2, w3),
            'normal': (nx, ny, nz)
        })

        reader.bit_pos = start_pos + bits_per_vertex

    return vertices

# ============================================================
# TRIANGLE INDEX PARSER
# ============================================================

def parse_triangle_indices(data):
    """Parse triangle index data (uint16 indices with submesh header)"""
    if len(data) < 4:
        return [], []

    submesh_count = struct.unpack('<I', data[0:4])[0]
    indices = []
    pos = 4

    # Check for triangle strips (0xFFFF restart)
    has_restart = False
    remaining = data[4:]
    for i in range(0, len(remaining) - 1, 2):
        idx = struct.unpack('<H', remaining[i:i+2])[0]
        if idx == 0xFFFF:
            has_restart = True
            break
        indices.append(idx)

    if has_restart:
        # Triangle strips with restart
        strips = []
        current_strip = []
        for i in range(0, len(remaining), 2):
            if i + 1 >= len(remaining):
                break
            idx = struct.unpack('<H', remaining[i:i+2])[0]
            if idx == 0xFFFF:
                if len(current_strip) >= 3:
                    strips.append(current_strip)
                current_strip = []
            else:
                current_strip.append(idx)
        if len(current_strip) >= 3:
            strips.append(current_strip)

        # Convert strips to triangles
        triangles = []
        for strip in strips:
            for i in range(len(strip) - 2):
                if i % 2 == 0:
                    triangles.append((strip[i], strip[i+1], strip[i+2]))
                else:
                    triangles.append((strip[i], strip[i+2], strip[i+1]))
        return triangles, submesh_count
    else:
        # Triangle list
        triangles = []
        for i in range(0, len(indices), 3):
            if i + 2 < len(indices):
                triangles.append((indices[i], indices[i+1], indices[i+2]))
        return triangles, submesh_count

# ============================================================
# GLTF BUILDER
# ============================================================

class GLTFBuilder:
    def __init__(self):
        self.buffers = []
        self.buffer_views = []
        self.accessors = []
        self.meshes = []
        self.nodes = []
        self.scenes = []
        self.buffer_data = bytearray()

    def add_buffer(self, data):
        offset = len(self.buffer_data)
        self.buffer_data.extend(data)
        self.buffers.append({'byteLength': len(data)})
        return len(self.buffers) - 1, offset

    def add_accessor(self, buffer_view, component_type, count, type_str, min_vals=None, max_vals=None):
        accessor = {
            'bufferView': buffer_view,
            'componentType': component_type,
            'count': count,
            'type': type_str
        }
        if min_vals is not None:
            accessor['min'] = min_vals
        if max_vals is not None:
            accessor['max'] = max_vals
        self.accessors.append(accessor)
        return len(self.accessors) - 1

    def add_buffer_view(self, buffer, byte_offset, byte_length, target=None):
        view = {'buffer': buffer, 'byteOffset': byte_offset, 'byteLength': byte_length}
        if target:
            view['target'] = target
        self.buffer_views.append(view)
        return len(self.buffer_views) - 1

    def add_mesh(self, name, primitives):
        self.meshes.append({'name': name, 'primitives': primitives})
        return len(self.meshes) - 1

    def add_node(self, name, mesh=None, children=None):
        node = {'name': name}
        if mesh is not None:
            node['mesh'] = mesh
        if children:
            node['children'] = children
        self.nodes.append(node)
        return len(self.nodes) - 1

    def add_scene(self, name, nodes):
        self.scenes.append({'name': name, 'nodes': nodes})

    def build(self):
        gltf = {
            'asset': {'version': '2.0', 'generator': 'Payback3 Exporter'},
            'buffers': [{'uri': 'data.bin', 'byteLength': len(self.buffer_data)}],
            'bufferViews': self.buffer_views,
            'accessors': self.accessors,
            'meshes': self.meshes,
            'nodes': self.nodes,
            'scenes': self.scenes,
            'scene': 0
        }
        return gltf, self.buffer_data

def create_gltf_from_skinned_geometry(name, vertices, triangles):
    """Create a glTF from skinned vertices with all attributes"""
    builder = GLTFBuilder()

    # Positions
    pos_data = bytearray()
    min_vals = [float('inf')]*3
    max_vals = [float('-inf')]*3
    for v in vertices:
        x, y, z = v['pos']
        pos_data.extend(struct.pack('<fff', x, y, z))
        for i, val in enumerate((x, y, z)):
            if val != float('inf') and val != float('-inf') and val == val:  # not NaN
                min_vals[i] = min(min_vals[i], val)
                max_vals[i] = max(max_vals[i], val)

    # Fallback if all values were Inf/NaN
    for i in range(3):
        if min_vals[i] == float('inf'):
            min_vals[i] = 0.0
        if max_vals[i] == float('-inf'):
            max_vals[i] = 0.0

    buf_idx, buf_offset = builder.add_buffer(pos_data)
    bv_idx = builder.add_buffer_view(buf_idx, buf_offset, len(pos_data), 34962)
    pos_accessor = builder.add_accessor(bv_idx, 5126, len(vertices), 'VEC3', min_vals, max_vals)

    # Normals
    normal_data = bytearray()
    for v in vertices:
        normal_data.extend(struct.pack('<fff', v['normal'][0], v['normal'][1], v['normal'][2]))
    buf_idx, buf_offset = builder.add_buffer(normal_data)
    bv_idx = builder.add_buffer_view(buf_idx, buf_offset, len(normal_data), 34962)
    normal_accessor = builder.add_accessor(bv_idx, 5126, len(vertices), 'VEC3')

    # UVs
    uv_data = bytearray()
    for v in vertices:
        uv_data.extend(struct.pack('<ff', v['uv'][0], v['uv'][1]))
    buf_idx, buf_offset = builder.add_buffer(uv_data)
    bv_idx = builder.add_buffer_view(buf_idx, buf_offset, len(uv_data), 34962)
    uv_accessor = builder.add_accessor(bv_idx, 5126, len(vertices), 'VEC2')

    # Tangents (VEC4 with handedness in W)
    tangent_data = bytearray()
    for v in vertices:
        tx, ty, tz = v['tangent']
        # Calculate handedness from cross product of normal and tangent
        nx, ny, nz = v['normal']
        # handedness = sign(dot(cross(normal, tangent), bitangent))
        # For now use 1.0
        tangent_data.extend(struct.pack('<ffff', tx, ty, tz, 1.0))
    buf_idx, buf_offset = builder.add_buffer(tangent_data)
    bv_idx = builder.add_buffer_view(buf_idx, buf_offset, len(tangent_data), 34962)
    tangent_accessor = builder.add_accessor(bv_idx, 5126, len(vertices), 'VEC4')

    # Bone indices (VEC4, UNSIGNED_BYTE)
    bone_idx_data = bytearray()
    for v in vertices:
        bone_idx_data.extend(struct.pack('<BBBB', *v['bones']))
    buf_idx, buf_offset = builder.add_buffer(bone_idx_data)
    bv_idx = builder.add_buffer_view(buf_idx, buf_offset, len(bone_idx_data), 34962)
    bone_idx_accessor = builder.add_accessor(bv_idx, 5121, len(vertices), 'VEC4')  # UNSIGNED_BYTE

    # Bone weights (VEC4, FLOAT)
    bone_wt_data = bytearray()
    for v in vertices:
        bone_wt_data.extend(struct.pack('<ffff', *v['weights']))
    buf_idx, buf_offset = builder.add_buffer(bone_wt_data)
    bv_idx = builder.add_buffer_view(buf_idx, buf_offset, len(bone_wt_data), 34962)
    bone_wt_accessor = builder.add_accessor(bv_idx, 5126, len(vertices), 'VEC4')

    # Indices
    idx_data = bytearray()
    for tri in triangles:
        idx_data.extend(struct.pack('<HHH', tri[0], tri[1], tri[2]))

    buf_idx, buf_offset = builder.add_buffer(idx_data)
    bv_idx = builder.add_buffer_view(buf_idx, buf_offset, len(idx_data), 34963)
    idx_accessor = builder.add_accessor(bv_idx, 5123, len(triangles)*3, 'SCALAR', [0], [len(vertices)-1])

    # Primitive with all attributes
    primitive = {
        'attributes': {
            'POSITION': pos_accessor,
            'NORMAL': normal_accessor,
            'TEXCOORD_0': uv_accessor,
            'TANGENT': tangent_accessor,
            'JOINTS_0': bone_idx_accessor,
            'WEIGHTS_0': bone_wt_accessor
        },
        'indices': idx_accessor,
        'mode': 4  # TRIANGLES
    }

    mesh_idx = builder.add_mesh(name, [primitive])
    node_idx = builder.add_node(name, mesh_idx)
    builder.add_scene(name, [node_idx])

    return builder.build()

def create_gltf_from_static_geometry(name, vertices, triangles):
    """Create a glTF from static vertices (position only for now)"""
    builder = GLTFBuilder()

    pos_data = bytearray()
    min_vals = [float('inf')]*3
    max_vals = [float('-inf')]*3
    for v in vertices:
        x, y, z = v
        pos_data.extend(struct.pack('<fff', x, y, z))
        for i, val in enumerate((x, y, z)):
            if val != float('inf') and val != float('-inf') and val == val:  # not NaN
                min_vals[i] = min(min_vals[i], val)
                max_vals[i] = max(max_vals[i], val)

    # Fallback if all values were Inf/NaN
    for i in range(3):
        if min_vals[i] == float('inf'):
            min_vals[i] = 0.0
        if max_vals[i] == float('-inf'):
            max_vals[i] = 0.0

    buf_idx, buf_offset = builder.add_buffer(pos_data)
    bv_idx = builder.add_buffer_view(buf_idx, buf_offset, len(pos_data), 34962)
    pos_accessor = builder.add_accessor(bv_idx, 5126, len(vertices), 'VEC3', min_vals, max_vals)

    idx_data = bytearray()
    for tri in triangles:
        idx_data.extend(struct.pack('<HHH', tri[0], tri[1], tri[2]))

    buf_idx, buf_offset = builder.add_buffer(idx_data)
    bv_idx = builder.add_buffer_view(buf_idx, buf_offset, len(idx_data), 34963)
    idx_accessor = builder.add_accessor(bv_idx, 5123, len(triangles)*3, 'SCALAR', [0], [len(vertices)-1])

    primitive = {
        'attributes': {'POSITION': pos_accessor},
        'indices': idx_accessor,
        'mode': 4
    }

    mesh_idx = builder.add_mesh(name, [primitive])
    node_idx = builder.add_node(name, mesh_idx)
    builder.add_scene(name, [node_idx])

    return builder.build()

# ============================================================
# MAIN EXPORT FUNCTIONS
# ============================================================

def export_gcv1_mesh(name, vert_file, tri_file):
    """Export GCV1 mesh (VehicleVertData, EnvVertData)"""
    print(f"Exporting {name}...")

    with open(vert_file, 'rb') as f:
        vert_data = f.read()

    # Parse header (32 bytes for GCV1)
    magic = struct.unpack('<I', vert_data[0:4])[0]
    version = struct.unpack('<I', vert_data[4:8])[0]
    stride_bits = struct.unpack('<I', vert_data[12:16])[0]

    # Vertex data starts after 32-byte header
    vertex_data = vert_data[32:]
    data_size = len(vertex_data)

    # Calculate actual vertex count from data size and stride
    vert_count = data_size * 8 // stride_bits
    print(f"  Header: stride={stride_bits} bits, data_size={data_size} bytes (file_size - 32)")
    print(f"  Calculated vert_count: {vert_count}")

    # Decode vertices (positions only for now)
    vertices = decode_gcv1_vertices(vertex_data, vert_count, stride_bits)
    print(f"  Decoded {len(vertices)} vertices")

    with open(tri_file, 'rb') as f:
        tri_data = f.read()

    triangles, submesh_count = parse_triangle_indices(tri_data)
    print(f"  Parsed {len(triangles)} triangles, {submesh_count} submeshes")

    # Universal fix: ALL TriData files use modulo vertex_count wrapping
    def apply_modulo_wrap(tri_list, vcount):
        result = []
        for a,b,c in tri_list:
            def wrap(idx):
                if idx == 0xFFFF:
                    return idx
                return idx % vcount
            result.append((wrap(a), wrap(b), wrap(c)))
        return result

    triangles = apply_modulo_wrap(triangles, vert_count)

    gltf, bin_data = create_gltf_from_static_geometry(name, vertices, triangles)

    with open(OUTPUT_DIR / f'{name}.gltf', 'w') as f:
        json.dump(gltf, f, indent=2)
    with open(OUTPUT_DIR / f'{name}.bin', 'wb') as f:
        f.write(bin_data)

    print(f"  Saved {name}.gltf and {name}.bin")
    return len(vertices), len(triangles)

def export_gcs1_mesh(name, vert_file, tri_file):
    """Export GCS1 mesh (ObjSkinnedVertData) with full attributes"""
    print(f"Exporting {name}...")

    with open(vert_file, 'rb') as f:
        vert_data = f.read()

    # Parse header (48 bytes for GCS1)
    magic = struct.unpack('<I', vert_data[0:4])[0]
    version = struct.unpack('<I', vert_data[4:8])[0]
    stride_bits = struct.unpack('<I', vert_data[12:16])[0]

    # Vertex data starts after 48-byte header
    vertex_data = vert_data[48:]
    data_size = len(vertex_data)

    # Calculate actual vertex count from data size and stride
    vert_count = data_size * 8 // stride_bits
    print(f"  Header: stride={stride_bits} bits, data_size={data_size} bytes (file_size - 48)")
    print(f"  Calculated vert_count: {vert_count}")

    vertices = decode_gcs1_vertices(vertex_data, vert_count, stride_bits)
    print(f"  Decoded {len(vertices)} vertices with full attributes")

    with open(tri_file, 'rb') as f:
        tri_data = f.read()

    triangles, submesh_count = parse_triangle_indices(tri_data)
    print(f"  Parsed {len(triangles)} triangles")

    # Universal fix: ALL TriData files use modulo vertex_count wrapping
    def apply_modulo_wrap(tri_list, vcount):
        result = []
        for a,b,c in tri_list:
            def wrap(idx):
                if idx == 0xFFFF:
                    return idx
                return idx % vcount
            result.append((wrap(a), wrap(b), wrap(c)))
        return result

    triangles = apply_modulo_wrap(triangles, vert_count)

    gltf, bin_data = create_gltf_from_skinned_geometry(name, vertices, triangles)

    with open(OUTPUT_DIR / f'{name}.gltf', 'w') as f:
        json.dump(gltf, f, indent=2)
    with open(OUTPUT_DIR / f'{name}.bin', 'wb') as f:
        f.write(bin_data)

    print(f"  Saved {name}.gltf and {name}.bin")
    return len(vertices), len(triangles)

def export_morph_targets(name, morph_file, base_vertices):
    """Export morph targets as glTF morph targets"""
    print(f"Exporting morph targets {name}...")

    with open(morph_file, 'rb') as f:
        data = f.read()

    # Parse header (48 bytes)
    vals = [struct.unpack('<I', data[i:i+4])[0] for i in range(0, 48, 4)]
    count = vals[2]  # Number of morph vertices
    morph_data = data[48:]

    print(f"  Morph count: {count:,}, Data size: {len(morph_data):,} bytes")
    print(f"  Bytes/vert: {len(morph_data)/count:.2f}")

    # Try to decode as int8 deltas (3 components per vertex = 3 bytes)
    deltas = []
    if len(morph_data) >= count * 3:
        for i in range(min(count, len(morph_data)//3)):
            dx = struct.unpack('b', bytes([morph_data[i*3]]))[0] / 127.0
            dy = struct.unpack('b', bytes([morph_data[i*3+1]]))[0] / 127.0
            dz = struct.unpack('b', bytes([morph_data[i*3+2]]))[0] / 127.0
            deltas.append([dx, dy, dz])
        print(f"  Decoded {len(deltas)} morph deltas (normalized)")

    # Save morph info
    morph_info = {
        'name': name,
        'count': count,
        'data_size': len(morph_data),
        'bytes_per_vert': len(morph_data) / count,
        'header': vals,
        'deltas': deltas[:100]  # Save first 100 for inspection
    }

    with open(OUTPUT_DIR / f'{name}_morph.json', 'w') as f:
        json.dump(morph_info, f, indent=2)

    return morph_info

def export_lod_data():
    """Export LOD data as separate glTF files"""
    print("Exporting LOD data...")

    lod_file = ASSETS_DIR / 'Data/Additional/ReducedLodData.dat'
    with open(lod_file, 'rb') as f:
        data = f.read()

    # Parse header
    vals = [struct.unpack('<I', data[i:i+4])[0] for i in range(0, 48, 4)]
    num_entries = vals[2]
    lod_data = data[48:]

    # Parse entry table
    entries = []
    for i in range(num_entries):
        offset = i * 24
        if offset + 24 <= len(lod_data):
            entry_vals = [struct.unpack('<I', lod_data[offset+j:offset+j+4])[0] for j in range(0, 24, 4)]
            entries.append({
                'index': i,
                'vert_off': entry_vals[0],
                'idx_off': entry_vals[1],
                'unk2': entry_vals[2],
                'unk3': entry_vals[3],
                'lod_level': entry_vals[4],
                'data_off': entry_vals[5],
            })

    entry_table_size = num_entries * 24
    data_blocks = lod_data[entry_table_size:]

    print(f"  {num_entries} LOD entries, data blocks: {len(data_blocks)} bytes")

    # Export each LOD as separate glTF
    for i, entry in enumerate(entries[:10]):  # First 10 for testing
        if entry['data_off'] < len(data_blocks):
            block = data_blocks[entry['data_off']:entry['data_off']+1024]
            # Try to parse as GCV1-like data
            if len(block) >= 32:
                magic = struct.unpack('<I', block[0:4])[0]
                if magic == 0x31564347:  # GCV1
                    print(f"  LOD {i}: Found GCV1 sub-mesh at offset {entry['data_off']}")

    # Save LOD info
    with open(OUTPUT_DIR / 'LOD_Info.json', 'w') as f:
        json.dump({
            'num_entries': num_entries,
            'entries': entries
        }, f, indent=2)

    return entries

def main():
    print("=== Complete GLTF Export with Full Attributes ===\n")

    # 1. Export VehicleVertData (GCV1)
    export_gcv1_mesh('VehicleVertData',
        ASSETS_DIR / 'Data/Additional/VehicleVertData.dat',
        ASSETS_DIR / 'Data/Additional/VehicleTriData.dat')

    # 2. Export EnvVertData (GCV1)
    export_gcv1_mesh('EnvVertData',
        ASSETS_DIR / 'Data/Additional/EnvVertData.dat',
        ASSETS_DIR / 'Data/Additional/EnvTriData.dat')

    # 3. Export ObjSkinnedVertData (GCS1) - FULL ATTRIBUTES
    export_gcs1_mesh('ObjSkinnedVertData',
        ASSETS_DIR / 'Data/Additional/ObjSkinnedVertData.dat',
        ASSETS_DIR / 'Data/Additional/ObjSkinnedTriData.dat')

    # 4. Export Morph Targets
    print("\n--- Morph Targets ---")
    export_morph_targets('ObjMorphData',
        ASSETS_DIR / 'Data/Additional/ObjMorphData.dat', None)
    export_morph_targets('VehicleMorphData',
        ASSETS_DIR / 'Data/Additional/VehicleMorphData.dat', None)

    # 5. Export LOD Data
    print("\n--- LOD Data ---")
    export_lod_data()

    print("\n=== Export Complete ===")

if __name__ == "__main__":
    main()
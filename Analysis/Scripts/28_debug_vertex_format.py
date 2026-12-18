#!/usr/bin/env python3
"""
Debug vertex format in detail to find position/normal/uv layout
"""

import struct
from pathlib import Path

DATA_DIR = Path(r"C:\Users\Lambordiover\Downloads\platform-tools-latest-windows\platform-tools\Payback3_Extraction\APK_Contents\base\assets\Data\Additional")

def debug_vertex_format(name, data, stride, num_verts):
    """Debug vertex format by examining multiple vertices at different offsets"""
    print(f"\n{'='*60}")
    print(f"{name}: stride={stride}, verts={num_verts}, data={len(data)}")
    print(f"{'='*60}")

    byte_stride = stride if stride < 1000 else stride // 8
    actual_verts = len(data) // byte_stride

    print(f"Byte stride: {byte_stride}, Actual verts: {actual_verts}")

    # Examine first 10 vertices at different offsets
    for vert_idx in [0, 1, 2, 3, 4, 10, 100, 1000]:
        if vert_idx >= actual_verts:
            continue
        offset = vert_idx * byte_stride
        if offset + 64 > len(data):
            continue

        vert_data = data[offset:offset+64]
        print(f"\n  Vertex {vert_idx} (offset {offset}):")
        print(f"    Raw: {vert_data[:48].hex()}")

        # Try different float interpretations at different offsets
        for test_offset in range(0, min(48, byte_stride), 4):
            if test_offset + 12 <= len(vert_data):
                try:
                    x, y, z = struct.unpack('<fff', vert_data[test_offset:test_offset+12])
                    if all(abs(v) < 10000 for v in [x, y, z]) and not (x == 0 and y == 0 and z == 0):
                        print(f"    Offset {test_offset}: pos=({x:.3f}, {y:.3f}, {z:.3f})")
                except:
                    pass

def find_position_offset(data, byte_stride, max_verts=1000):
    """Find which offset in the vertex struct contains valid positions"""
    actual_verts = min(len(data) // byte_stride, max_verts)

    # Score each possible offset by how many valid non-zero positions it produces
    offset_scores = {}

    for test_offset in range(0, byte_stride - 12, 4):
        valid_count = 0
        zero_count = 0
        reasonable_count = 0

        for i in range(actual_verts):
            offset = i * byte_stride + test_offset
            if offset + 12 <= len(data):
                try:
                    x, y, z = struct.unpack('<fff', data[offset:offset+12])
                    if x == 0 and y == 0 and z == 0:
                        zero_count += 1
                    elif all(abs(v) < 10000 for v in [x, y, z]):
                        reasonable_count += 1
                        valid_count += 1
                    else:
                        valid_count += 1
                except:
                    pass

        if reasonable_count > 0:
            offset_scores[test_offset] = {
                'reasonable': reasonable_count,
                'zero': zero_count,
                'total': valid_count,
                'ratio': reasonable_count / max(1, valid_count)
            }

    # Sort by ratio of reasonable positions
    sorted_offsets = sorted(offset_scores.items(), key=lambda x: -x[1]['ratio'])

    print(f"\n  Best position offsets:")
    for offset, score in sorted_offsets[:10]:
        print(f"    Offset {offset}: reasonable={score['reasonable']}, zero={score['zero']}, ratio={score['ratio']:.2%}")

def main():
    print("Debugging vertex formats...")

    # VehicleVertData
    with open(DATA_DIR / "VehicleVertData.dat", 'rb') as f:
        data = f.read()

    if data[:4] == b'GCV1':
        version = struct.unpack('<I', data[4:8])[0]
        num_verts = struct.unpack('<I', data[8:12])[0]
        stride = struct.unpack('<I', data[12:16])[0]
        vertex_data = data[32:]

        debug_vertex_format("VehicleVertData", vertex_data, stride, num_verts)
        find_position_offset(vertex_data, stride if stride < 1000 else stride // 8)

    # EnvVertData
    with open(DATA_DIR / "EnvVertData.dat", 'rb') as f:
        data = f.read()

    if data[:4] == b'GCV1':
        version = struct.unpack('<I', data[4:8])[0]
        num_verts = struct.unpack('<I', data[8:12])[0]
        stride = struct.unpack('<I', data[12:16])[0]
        vertex_data = data[32:]

        debug_vertex_format("EnvVertData", vertex_data, stride, num_verts)
        find_position_offset(vertex_data, stride if stride < 1000 else stride // 8)

    # ObjSkinnedVertData
    with open(DATA_DIR / "ObjSkinnedVertData.dat", 'rb') as f:
        data = f.read()

    if data[:4] == b'GCS1':
        version = struct.unpack('<I', data[4:8])[0]
        num_verts = struct.unpack('<I', data[8:12])[0]
        stride = struct.unpack('<I', data[12:16])[0]
        vertex_data = data[48:]

        debug_vertex_format("ObjSkinnedVertData", vertex_data, stride, num_verts)
        find_position_offset(vertex_data, stride // 8 if stride % 8 == 0 else stride)

if __name__ == '__main__':
    main()
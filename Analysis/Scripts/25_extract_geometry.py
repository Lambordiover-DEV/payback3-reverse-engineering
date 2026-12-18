#!/usr/bin/env python3
"""
Geometry Extractor for Payback 3
Extracts GCV1, GCS1, GCR1, GCM1, GCL1 formats to OBJ/glTF
"""

import struct
import os
from pathlib import Path
import json

DATA_DIR = Path(r"C:\Users\Lambordiover\Downloads\platform-tools-latest-windows\platform-tools\Payback3_Extraction\APK_Contents\base\assets\Data\Additional")
OUTPUT_DIR = Path(r"C:\Users\Lambordiover\Downloads\platform-tools-latest-windows\platform-tools\Payback3_Extraction\Extracted\Models")
OUTPUT_DIR.mkdir(parents=True, exist_ok=True)

def parse_gcv1(filepath):
    """Parse GCV1 vertex format (VehicleVertData.dat, EnvVertData.dat)"""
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

    print(f"  GCV1: v{version}, verts={num_verts:,}, stride={stride}, data={len(vertex_data):,}")
    print(f"  Header unk: {unk1:#x}, {unk2:#x}, {unk3:#x}")

    # Stride 3257 for VehicleVertData - very unusual (not multiple of 4)
    # Stride 30872 for EnvVertData - also unusual
    # This suggests the stride might be in BITS not bytes, or it's a different structure

    # Let's examine the vertex data
    if len(vertex_data) >= 64:
        print(f"  First 64 bytes: {vertex_data[:64].hex()}")

    return {
        'version': version,
        'num_verts': num_verts,
        'stride': stride,
        'data_size': data_size,
        'vertex_data': vertex_data,
        'unk': [unk1, unk2, unk3]
    }

def parse_gcs1(filepath):
    """Parse GCS1 skinned vertex format (ObjSkinnedVertData.dat)"""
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
    unk1 = struct.unpack('<I', data[16:20])[0]
    unk2 = struct.unpack('<I', data[20:24])[0]
    unk3 = struct.unpack('<I', data[24:28])[0]
    unk4 = struct.unpack('<I', data[28:32])[0]
    unk5 = struct.unpack('<I', data[32:36])[0]
    unk6 = struct.unpack('<I', data[36:40])[0]
    unk7 = struct.unpack('<I', data[40:44])[0]
    unk8 = struct.unpack('<I', data[44:48])[0]

    vertex_data = data[48:]

    print(f"  GCS1: v{version}, verts={num_verts:,}, stride={stride}, data={len(vertex_data):,}")
    print(f"  Header unk: {[hex(u) for u in [unk1,unk2,unk3,unk4,unk5,unk6,unk7,unk8]]}")

    if len(vertex_data) >= 64:
        print(f"  First 64 bytes: {vertex_data[:64].hex()}")

    return {
        'version': version,
        'num_verts': num_verts,
        'stride': stride,
        'vertex_data': vertex_data,
        'unk': [unk1, unk2, unk3, unk4, unk5, unk6, unk7, unk8]
    }

def parse_gcr1(filepath):
    """Parse GCR1 morph format (ObjMorphData.dat)"""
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

    print(f"  GCR1: v{version}, morphs={num_morphs:,}, data={len(morph_data):,}")

    if len(morph_data) >= 64:
        print(f"  First 64 bytes: {morph_data[:64].hex()}")

    return {
        'version': version,
        'num_morphs': num_morphs,
        'data_size': data_size,
        'morph_data': morph_data
    }

def parse_gcm1(filepath):
    """Parse GCM1 morph format (VehicleMorphData.dat)"""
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

    print(f"  GCM1: v{version}, morphs={num_morphs:,}, data={len(morph_data):,}")

    if len(morph_data) >= 64:
        print(f"  First 64 bytes: {morph_data[:64].hex()}")

    return {
        'version': version,
        'num_morphs': num_morphs,
        'data_size': data_size,
        'morph_data': morph_data
    }

def parse_gcl1(filepath):
    """Parse GCL1 LOD format (ReducedLodData.dat)"""
    with open(filepath, 'rb') as f:
        data = f.read()

    if len(data) < 28:
        return None

    magic = struct.unpack('<I', data[0:4])[0]
    if magic != 0x314C4347:  # GCL1
        # Might not have magic, check version
        pass

    version = struct.unpack('<I', data[0:4])[0]
    unk1 = struct.unpack('<I', data[4:8])[0]
    unk2 = struct.unpack('<I', data[8:12])[0]
    unk3 = struct.unpack('<I', data[12:16])[0]
    unk4 = struct.unpack('<I', data[16:20])[0]
    unk5 = struct.unpack('<I', data[20:24])[0]
    unk6 = struct.unpack('<I', data[24:28])[0]

    lod_data = data[28:]

    print(f"  GCL1: v{version}, unk={unk1},{unk2},{unk3},{unk4},{unk5},{unk6}, data={len(lod_data):,}")

    if len(lod_data) >= 64:
        print(f"  First 64 bytes: {lod_data[:64].hex()}")

    return {
        'version': version,
        'unk': [unk1, unk2, unk3, unk4, unk5, unk6],
        'lod_data': lod_data
    }

def parse_triangle_indices(filepath):
    """Parse triangle index files"""
    with open(filepath, 'rb') as f:
        data = f.read()

    if len(data) < 16:
        return None

    # These files don't have a standard magic
    # First 4 bytes seem to be a count or flag
    first = struct.unpack('<I', data[0:4])[0]
    second = struct.unpack('<I', data[4:8])[0]
    third = struct.unpack('<I', data[8:12])[0]
    fourth = struct.unpack('<I', data[12:16])[0]

    index_data = data[16:]

    print(f"  TriIndices: first={first:#x}, second={second:#x}, third={third:#x}, fourth={fourth:#x}, data={len(index_data):,}")

    if len(index_data) >= 64:
        print(f"  First 64 bytes: {index_data[:64].hex()}")

    return {
        'first': first,
        'second': second,
        'third': third,
        'fourth': fourth,
        'index_data': index_data
    }

def analyze_vertex_stride(vertex_data, stride, num_verts):
    """Analyze vertex data to understand stride structure"""
    print(f"\n  Analyzing vertex structure (stride={stride}, verts={num_verts}):")

    # Try to find position data (usually 3 floats = 12 bytes)
    # Look for patterns in first few vertices
    for v in range(min(3, num_verts)):
        offset = v * stride
        if offset + 48 <= len(vertex_data):
            vert_bytes = vertex_data[offset:offset+48]
            # Try to interpret as floats
            floats = []
            for i in range(0, min(48, stride), 4):
                if offset + i + 4 <= len(vertex_data):
                    f = struct.unpack('<f', vert_bytes[i:i+4])[0]
                    floats.append(f)
            print(f"    Vert {v} (first 12 floats): {[f'{f:.4f}' for f in floats[:12]]}")

    # Check if stride might be in bits
    if stride % 8 == 0:
        byte_stride = stride // 8
        print(f"  Stride in bits? {stride} -> {byte_stride} bytes")
        # Re-analyze with byte stride
        for v in range(min(3, num_verts)):
            offset = v * byte_stride
            if offset + 48 <= len(vertex_data):
                vert_bytes = vertex_data[offset:offset+48]
                floats = []
                for i in range(0, min(48, byte_stride), 4):
                    if offset + i + 4 <= len(vertex_data):
                        f = struct.unpack('<f', vert_bytes[i:i+4])[0]
                        floats.append(f)
                print(f"    Vert {v} (byte stride, first 12 floats): {[f'{f:.4f}' for f in floats[:12]]}")

def main():
    print("=" * 60)
    print("Geometry Format Analysis & Extraction")
    print("=" * 60)

    # GCV1 files
    print("\n--- GCV1 Vertex Files ---")
    for name in ["VehicleVertData.dat", "EnvVertData.dat"]:
        filepath = DATA_DIR / name
        if filepath.exists():
            print(f"\n{name}:")
            result = parse_gcv1(filepath)
            if result:
                analyze_vertex_stride(result['vertex_data'], result['stride'], result['num_verts'])

    # GCS1 files
    print("\n--- GCS1 Skinned Vertex Files ---")
    for name in ["ObjSkinnedVertData.dat"]:
        filepath = DATA_DIR / name
        if filepath.exists():
            print(f"\n{name}:")
            result = parse_gcs1(filepath)
            if result:
                analyze_vertex_stride(result['vertex_data'], result['stride'], result['num_verts'])

    # GCR1/GCM1 files
    print("\n--- GCR1/GCM1 Morph Files ---")
    for name in ["ObjMorphData.dat", "VehicleMorphData.dat"]:
        filepath = DATA_DIR / name
        if filepath.exists():
            print(f"\n{name}:")
            if name.startswith("Obj"):
                parse_gcr1(filepath)
            else:
                parse_gcm1(filepath)

    # GCL1 files
    print("\n--- GCL1 LOD Files ---")
    for name in ["ReducedLodData.dat"]:
        filepath = DATA_DIR / name
        if filepath.exists():
            print(f"\n{name}:")
            parse_gcl1(filepath)

    # Triangle index files
    print("\n--- Triangle Index Files ---")
    tri_files = [
        "VehicleTriData.dat", "EnvTriData.dat", "EnvHullTriData.dat",
        "EnvHullTriMat.dat", "ObjTriData.dat", "ObjSkinnedTriData.dat",
        "ObjHullTriData.dat", "ObjHullEdgeData.dat", "LightVolumeTriData.dat",
        "SkinBaseHullTriData.dat", "SkinBaseHullEdgeData.dat"
    ]
    for name in tri_files:
        filepath = DATA_DIR / name
        if filepath.exists():
            print(f"\n{name}:")
            parse_triangle_indices(filepath)

if __name__ == '__main__':
    main()
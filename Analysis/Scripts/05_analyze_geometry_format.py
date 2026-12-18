#!/usr/bin/env python3
"""
Payback 3 - Geometry Format Analysis (GCV1, GCR1, GCM1, GCL1)
Analyzes the geometry data files for vertices, triangles, morphs, LOD.
"""

import os
import struct
import csv
from pathlib import Path
from datetime import datetime

GEOM_DIR = Path(r"C:\Users\Lambordiover\Downloads\platform-tools-latest-windows\platform-tools\Payback3_Extraction\APK_Contents\base\assets\Data\Additional")
ANALYSIS_DIR = Path(r"C:\Users\Lambordiover\Downloads\platform-tools-latest-windows\platform-tools\Payback3_Extraction\Analysis\File_Formats")
LOG_DIR = Path(r"C:\Users\Lambordiover\Downloads\platform-tools-latest-windows\platform-tools\Payback3_Extraction\Analysis\Logs")
EXTRACT_DIR = Path(r"C:\Users\Lambordiover\Downloads\platform-tools-latest-windows\platform-tools\Payback3_Extraction\Extracted\Models")

ANALYSIS_DIR.mkdir(parents=True, exist_ok=True)
LOG_DIR.mkdir(parents=True, exist_ok=True)
EXTRACT_DIR.mkdir(parents=True, exist_ok=True)

LOG_FILE = LOG_DIR / f"geometry_format_{datetime.now().strftime('%Y%m%d_%H%M%S')}.log"
REPORT_FILE = ANALYSIS_DIR / "geometry_format_analysis.txt"

def log(msg):
    print(msg)
    with open(LOG_FILE, 'a', encoding='utf-8') as f:
        f.write(msg + '\n')

def analyze_gcv1(filepath):
    """Analyze GCV1 geometry vertex data file."""
    try:
        with open(filepath, 'rb') as f:
            data = f.read()
    except Exception as e:
        return {'error': str(e), 'filepath': str(filepath)}

    if len(data) < 4:
        return {'error': 'File too small', 'filepath': str(filepath)}

    magic = data[:4]
    if magic != b'GCV1':
        return {'error': f'Invalid magic: {magic.hex()}', 'filepath': str(filepath)}

    if len(data) < 32:
        return {'error': 'Header too small', 'filepath': str(filepath)}

    # Parse header based on Vehicle_Pipeline_Report.csv
    # VehicleVertData.dat: 47 43 56 31 03 00 00 00 79 8F 39 00 B9 0C 00 00 21 00 00 00 01 00 00 00 14 00 00 00 6B EE 3F 00 E7 69 11 00...
    # GCV1 + version(3) + num_vertices? + stride? + ...

    version = struct.unpack('<I', data[4:8])[0]
    num_vertices = struct.unpack('<I', data[8:12])[0]
    stride = struct.unpack('<I', data[12:16])[0]
    unk1 = struct.unpack('<I', data[16:20])[0]
    unk2 = struct.unpack('<I', data[20:24])[0]
    unk3 = struct.unpack('<I', data[24:28])[0]
    unk4 = struct.unpack('<I', data[28:32])[0]

    # Vertex data starts at offset 32
    vertex_data = data[32:]
    expected_size = num_vertices * stride

    return {
        'file': filepath.name,
        'filepath': str(filepath),
        'file_size': len(data),
        'magic': magic.decode('ascii'),
        'version': version,
        'num_vertices': num_vertices,
        'stride': stride,
        'unk1': unk1,
        'unk2': unk2,
        'unk3': unk3,
        'unk4': unk4,
        'vertex_data_size': len(vertex_data),
        'expected_size': expected_size,
        'match': len(vertex_data) == expected_size,
    }

def analyze_gcr1(filepath):
    """Analyze GCR1/GCM1 geometry morph data file."""
    try:
        with open(filepath, 'rb') as f:
            data = f.read()
    except Exception as e:
        return {'error': str(e), 'filepath': str(filepath)}

    if len(data) < 4:
        return {'error': 'File too small', 'filepath': str(filepath)}

    magic = data[:4]
    if magic not in (b'GCR1', b'GCM1'):
        return {'error': f'Invalid magic: {magic.hex()}', 'filepath': str(filepath)}

    if len(data) < 32:
        return {'error': 'Header too small', 'filepath': str(filepath)}

    # ObjMorphData.dat: 47 43 52 31 01 00 00 00 2C 83 22 00 2B 01 00 00 8A 06 00 00 1B 05 00 00 D2 7E 0E 00 D9 25 00 00 24 45 78 00...
    # VehicleMorphData.dat: 47 43 4D 31 02 00 00 00 2C 83 22 00 2B 01 00 00 8A 06 00 00 1B 05 00 00 D2 7E 0E 00 D9 25 00 00 24 45 78 00...

    version = struct.unpack('<I', data[4:8])[0]
    num_morphs = struct.unpack('<I', data[8:12])[0]
    unk1 = struct.unpack('<I', data[12:16])[0]
    unk2 = struct.unpack('<I', data[16:20])[0]
    unk3 = struct.unpack('<I', data[20:24])[0]
    unk4 = struct.unpack('<I', data[24:28])[0]
    unk5 = struct.unpack('<I', data[28:32])[0]

    morph_data = data[32:]

    return {
        'file': filepath.name,
        'filepath': str(filepath),
        'file_size': len(data),
        'magic': magic.decode('ascii'),
        'version': version,
        'num_morphs': num_morphs,
        'unk1': unk1,
        'unk2': unk2,
        'unk3': unk3,
        'unk4': unk4,
        'unk5': unk5,
        'morph_data_size': len(morph_data),
    }

def analyze_gcl1(filepath):
    """Analyze GCL1 geometry LOD data file."""
    try:
        with open(filepath, 'rb') as f:
            data = f.read()
    except Exception as e:
        return {'error': str(e), 'filepath': str(filepath)}

    if len(data) < 4:
        return {'error': 'File too small', 'filepath': str(filepath)}

    magic = data[:4]
    if magic != b'GCL1':
        return {'error': f'Invalid magic: {magic.hex()}', 'filepath': str(filepath)}

    if len(data) < 32:
        return {'error': 'Header too small', 'filepath': str(filepath)}

    # ReducedLodData.dat: 47 43 4C 31 01 00 00 00 3D 00 00 00 06 00 00 00 3F 06 00 00 BD 04 00 00 C5 D8 45 00...

    version = struct.unpack('<I', data[4:8])[0]
    unk1 = struct.unpack('<I', data[8:12])[0]
    unk2 = struct.unpack('<I', data[12:16])[0]
    unk3 = struct.unpack('<I', data[16:20])[0]
    unk4 = struct.unpack('<I', data[20:24])[0]
    unk5 = struct.unpack('<I', data[24:28])[0]
    unk6 = struct.unpack('<I', data[28:32])[0]

    lod_data = data[32:]

    return {
        'file': filepath.name,
        'filepath': str(filepath),
        'file_size': len(data),
        'magic': magic.decode('ascii'),
        'version': version,
        'unk1': unk1,
        'unk2': unk2,
        'unk3': unk3,
        'unk4': unk4,
        'unk5': unk5,
        'unk6': unk6,
        'lod_data_size': len(lod_data),
    }

def analyze_tri_data(filepath):
    """Analyze triangle index data files (no magic header)."""
    try:
        with open(filepath, 'rb') as f:
            data = f.read()
    except Exception as e:
        return {'error': str(e), 'filepath': str(filepath)}

    # These files don't have a clear magic header
    # VehicleTriData.dat starts with: 06 00 00 00 01 C3 BB 3C...
    # Likely: num_indices (4) + index data

    if len(data) < 4:
        return {'error': 'File too small', 'filepath': str(filepath)}

    num_indices = struct.unpack('<I', data[0:4])[0]
    index_data = data[4:]

    # Check if 16-bit or 32-bit indices
    expected_16 = num_indices * 2
    expected_32 = num_indices * 4

    return {
        'file': filepath.name,
        'filepath': str(filepath),
        'file_size': len(data),
        'num_indices': num_indices,
        'index_data_size': len(index_data),
        'expected_16': expected_16,
        'expected_32': expected_32,
        'is_16bit': len(index_data) == expected_16,
        'is_32bit': len(index_data) == expected_32,
    }

def analyze_other_dat(filepath):
    """Analyze other .dat files without clear magic."""
    try:
        with open(filepath, 'rb') as f:
            data = f.read(64)
    except Exception as e:
        return {'error': str(e), 'filepath': str(filepath)}

    return {
        'file': filepath.name,
        'filepath': str(filepath),
        'file_size': Path(filepath).stat().st_size,
        'header_hex': ' '.join(f'{b:02X}' for b in data),
    }

def main():
    log("=" * 60)
    log("Geometry Format Analysis Started")
    log("=" * 60)

    # GCV1 files
    gcv1_files = [
        'VehicleVertData.dat',
        'EnvVertData.dat',
        'VehicleEmissiveVertData.dat',
        'EnvEmissiveVertData.dat',
        'EnvSimpleVertData.dat',
        'EnvWorldVertData.dat',
        'ObjNewVertData.dat',
        'ObjSimpleVertData.dat',
        'ObjVertData.dat',
        'LightVolumeVertData.dat',
        'SkinBaseHullVertData.dat',
    ]

    log("\n" + "="*60)
    log("GCV1 VERTEX FILES")
    log("="*60)

    for fname in gcv1_files:
        fpath = GEOM_DIR / fname
        if fpath.exists():
            result = analyze_gcv1(fpath)
            if 'error' in result:
                log(f"  {fname}: ERROR - {result['error']}")
            else:
                log(f"  {fname}: v{result['version']}, verts={result['num_vertices']:,}, stride={result['stride']}, data={result['vertex_data_size']:,}, match={result['match']}")
                # Dump first 64 bytes of vertex data
                with open(fpath, 'rb') as f:
                    f.seek(32)
                    sample = f.read(64)
                log(f"    Vertex data sample: {' '.join(f'{b:02X}' for b in sample[:32])}...")
        else:
            log(f"  {fname}: NOT FOUND")

    # GCR1/GCM1 files
    morph_files = [
        'ObjMorphData.dat',
        'VehicleMorphData.dat',
    ]

    log("\n" + "="*60)
    log("GCR1/GCM1 MORPH FILES")
    log("="*60)

    for fname in morph_files:
        fpath = GEOM_DIR / fname
        if fpath.exists():
            result = analyze_gcr1(fpath)
            if 'error' in result:
                log(f"  {fname}: ERROR - {result['error']}")
            else:
                log(f"  {fname}: magic={result['magic']}, v{result['version']}, morphs={result['num_morphs']:,}, data={result['morph_data_size']:,}")
                with open(fpath, 'rb') as f:
                    f.seek(32)
                    sample = f.read(64)
                log(f"    Morph data sample: {' '.join(f'{b:02X}' for b in sample[:32])}...")
        else:
            log(f"  {fname}: NOT FOUND")

    # GCL1 files
    lod_files = [
        'ReducedLodData.dat',
    ]

    log("\n" + "="*60)
    log("GCL1 LOD FILES")
    log("="*60)

    for fname in lod_files:
        fpath = GEOM_DIR / fname
        if fpath.exists():
            result = analyze_gcl1(fpath)
            if 'error' in result:
                log(f"  {fname}: ERROR - {result['error']}")
            else:
                log(f"  {fname}: v{result['version']}, unk={result['unk1']},{result['unk2']},{result['unk3']},{result['unk4']},{result['unk5']},{result['unk6']}, data={result['lod_data_size']:,}")
                with open(fpath, 'rb') as f:
                    f.seek(32)
                    sample = f.read(64)
                log(f"    LOD data sample: {' '.join(f'{b:02X}' for b in sample[:32])}...")
        else:
            log(f"  {fname}: NOT FOUND")

    # Triangle index files
    tri_files = [
        'VehicleTriData.dat',
        'EnvTriData.dat',
        'EnvHullTriData.dat',
        'EnvHullTriMat.dat',
        'ObjTriData.dat',
        'ObjSkinnedTriData.dat',
        'ObjHullTriData.dat',
        'ObjHullEdgeData.dat',
        'LightVolumeTriData.dat',
        'SkinBaseHullTriData.dat',
        'SkinBaseHullEdgeData.dat',
    ]

    log("\n" + "="*60)
    log("TRIANGLE INDEX FILES")
    log("="*60)

    for fname in tri_files:
        fpath = GEOM_DIR / fname
        if fpath.exists():
            result = analyze_tri_data(fpath)
            if 'error' in result:
                log(f"  {fname}: ERROR - {result['error']}")
            else:
                bit_type = "16-bit" if result['is_16bit'] else ("32-bit" if result['is_32bit'] else "unknown")
                log(f"  {fname}: indices={result['num_indices']:,}, data={result['index_data_size']:,}, type={bit_type}")
                with open(fpath, 'rb') as f:
                    f.seek(4)
                    sample = f.read(32)
                log(f"    Index data sample: {' '.join(f'{b:02X}' for b in sample[:32])}...")
        else:
            log(f"  {fname}: NOT FOUND")

    # Other .dat files
    other_dat = [
        'EnvGeoData.dat',
        'ObjGeoData.dat',
        'ObjHelperData.dat',
        'EnvHelperData.dat',
        'ObjMeshEnvParts.dat',
        'ObjStructureVehicle.dat',
        'ObjStructureVehicleRotatingParts.dat',
        'ObjStructurePerson.dat',
        'ObjStructurePieces.dat',
        'ObjStructurePropPieces.dat',
        'ObjStructureSkinned.dat',
        'ObjStructureTitles.dat',
        'ObjStructureWeapon.dat',
        'ObjStructureEnvProps.dat',
        'ObjStructureLightVolumes.dat',
        'ObjStructureListEnvParts.dat',
        'ObjStructureAutoturret.dat',
        'ObjLightingDiffData.dat',
        'VehicleAnimData.dat',
        'ObjCharacterAnimFemale.dat',
        'ObjCharacterAnimMale.dat',
        'SkinGeoData.dat',
        'TerrainDetail.dat',
        'HeightTexData.dat',
        'MipGen_android.dat',
        'MipHints_android.dat',
        'MaterialsWrap.dat',
        'MaterialsDistantWrap.dat',
        'MaterialsTerrain.dat',
        'DynamicTexData.dat',
        'LightVolumeData.dat',
        'Phrases_data.dat',
        'Phrases_main.dat',
        'charPresets.dat',
        'FE.dat',
        'SoundData.dat',
    ]

    log("\n" + "="*60)
    log("OTHER .DAT FILES (header analysis)")
    log("="*60)

    for fname in other_dat:
        fpath = GEOM_DIR / fname
        if fpath.exists():
            result = analyze_other_dat(fpath)
            if 'error' in result:
                log(f"  {fname}: ERROR - {result['error']}")
            else:
                log(f"  {fname}: {result['file_size']:,} bytes, header: {result['header_hex'][:80]}...")
        else:
            log(f"  {fname}: NOT FOUND")

    # Skinned vertex data
    skinned_files = [
        'ObjSkinnedVertData.dat',
    ]

    log("\n" + "="*60)
    log("SKINNED VERTEX FILES (GCS1)")
    log("="*60)

    for fname in skinned_files:
        fpath = GEOM_DIR / fname
        if fpath.exists():
            try:
                with open(fpath, 'rb') as f:
                    data = f.read(64)
                magic = data[:4]
                if magic == b'GCS1':
                    version = struct.unpack('<I', data[4:8])[0]
                    num_verts = struct.unpack('<I', data[8:12])[0]
                    stride = struct.unpack('<I', data[12:16])[0]
                    log(f"  {fname}: GCS1, v{version}, verts={num_verts:,}, stride={stride}")
                    log(f"    Header: {' '.join(f'{b:02X}' for b in data[:48])}")
                else:
                    log(f"  {fname}: Magic={magic.hex()}, header: {' '.join(f'{b:02X}' for b in data[:32])}")
            except Exception as e:
                log(f"  {fname}: ERROR - {e}")
        else:
            log(f"  {fname}: NOT FOUND")

    log("=" * 60)
    log("Geometry Format Analysis Complete")
    log("=" * 60)

if __name__ == '__main__':
    main()
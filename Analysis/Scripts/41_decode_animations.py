#!/usr/bin/env python3
"""
Decode animation format: ObjCharacterAnimFemale.dat, ObjCharacterAnimMale.dat, VehicleAnimData.dat

Format observed:
- uint32 count (number of animations)
- uint32 magic (varies per file)
- int16[] data

Male has 4 segments separated by 0x6000 markers at indices 3, 21098, 34625, 43314
Segment sizes: 21095, 13527, 8689, 6275 values
Female has 1 segment (only 1 marker at index 3)
Vehicle has 1 segment (only 1 marker at index 3)

Each animation likely has: frame count + bone data per frame
Common bone counts: 57 (matches count), or fewer
Components per bone: 7 (quat4 + pos3), 6 (euler3 + pos3), 8 (dual quat), 12 (matrix)
"""

import os
import struct
import json
import numpy as np
from pathlib import Path

ASSETS_DIR = Path(r"C:\Users\Lambordiover\Downloads\platform-tools-latest-windows\platform-tools\Payback3_Extraction\APK_Contents\base\assets")
OUTPUT_DIR = Path(r"C:\Users\Lambordiover\Downloads\platform-tools-latest-windows\platform-tools\Payback3_Extraction\Extracted\GLTF_Complete")

def parse_animation_file(filepath):
    """Parse animation file and return structured data."""
    with open(filepath, 'rb') as f:
        data = f.read()

    count = struct.unpack('<I', data[0:4])[0]
    magic = struct.unpack('<I', data[4:8])[0]
    anim_data = data[8:]

    if len(anim_data) % 2 == 1:
        anim_data = anim_data[:-1]

    values = np.array(struct.unpack(f'<{len(anim_data)//2}h', anim_data), dtype=np.int16)

    # Find 0x6000 markers (24576)
    markers = np.where(values == 24576)[0]

    segments = []
    if len(markers) > 0:
        for i in range(len(markers)):
            start = markers[i]
            end = markers[i+1] if i+1 < len(markers) else len(values)
            segments.append((start, end, values[start:end]))
    else:
        segments.append((0, len(values), values))

    return {
        'count': count,
        'magic': magic,
        'total_values': len(values),
        'markers': markers.tolist(),
        'segments': segments,
        'values': values,
    }

def analyze_segment(seg_values, anim_name, seg_idx):
    """Analyze a segment to determine frame/bone structure."""
    n = len(seg_values)
    print(f"\n  Segment {seg_idx}: {n} values")
    print(f"    First 30: {seg_values[:30]}")

    # Skip first value (0x6000 marker)
    data = seg_values[1:] if seg_values[0] == 24576 else seg_values
    print(f"    Data values (excl marker): {len(data)}")

    # The first value is NOT a frame count - it's animation data
    # Try to find exact frame/bone/component structure
    # Try various bone counts (56-58)
    for bones in [56, 57, 58]:
        # Try components = 7 (quat4 + pos3), 6 (rot3 + pos3), 8 (mat4?), 12 (mat3x4?)
        for components in [7, 6, 8, 12]:
            # Check if there's a per-frame header (0-3 values per frame)
            for header in range(0, 4):
                for frames in range(1, 500):
                    expected = frames * (bones * components + header)
                    if expected == len(data):
                        print(f"      EXACT: {frames} frames × {bones} bones × {components} comp + {header} header")
                        return {'frames': frames, 'bones': bones, 'components': components, 'header': header, 'data': data}

    # If no exact match, find nearest
    print("    No exact match found. Nearest candidates:")
    best = None
    best_diff = float('inf')
    for bones in [56, 57, 58]:
        for components in [7, 6, 8, 12]:
            for header in range(0, 4):
                for frames in range(1, 200):
                    expected = frames * (bones * components + header)
                    diff = abs(expected - len(data))
                    if diff < best_diff:
                        best_diff = diff
                        best = (frames, bones, components, header, diff)
    if best:
        frames, bones, components, header, diff = best
        print(f"      Best: {frames} frames × {bones} bones × {components} comp + {header} header = {frames * (bones * components + header)} (diff {diff})")

    # Check value ranges
    print(f"    Value range: {data.min()} to {data.max()}")
    high_vals = np.sum(np.abs(data) > 30000)
    mid_vals = np.sum((np.abs(data) > 10000) & (np.abs(data) <= 30000))
    low_vals = np.sum(np.abs(data) <= 10000)
    print(f"    Value distribution: >30k:{high_vals}, 10k-30k:{mid_vals}, <10k:{low_vals}")

    # Try to decode with best candidate even if not exact
    if best and best_diff <= 20:
        frames, bones, components, header, diff = best
        print(f"    -> Attempting decode with best candidate (diff={diff})...")
        # Try with and without initial padding
        for skip in range(0, min(diff + 3, 10)):
            test_data = data[skip:]
            if len(test_data) >= frames * (bones * components + header):
                test_data = test_data[:frames * (bones * components + header)]
                result = try_decode_structure(test_data, frames, bones, components, header)
                if result:
                    return {'frames': frames, 'bones': bones, 'components': components, 'header': header, 'data': test_data, 'skip': skip, 'decoded': result}

        # If best candidate didn't work, try nearby candidates
        print(f"    -> Best candidate failed, trying nearby...")
        for frames in range(max(1, best[0]-10), best[0]+10):
            for bones in [56, 57, 58]:
                for components in [7, 6, 8, 12]:
                    for header in range(0, 8):  # Extended header range
                        expected = frames * (bones * components + header)
                        diff = abs(expected - len(data))
                        if diff <= 20:
                            for skip in range(0, min(diff + 3, 10)):
                                test_data = data[skip:]
                                if len(test_data) >= frames * (bones * components + header):
                                    test_data = test_data[:frames * (bones * components + header)]
                                    result = try_decode_structure(test_data, frames, bones, components, header)
                                    if result:
                                        print(f"      FOUND: {frames} frames × {bones} bones × {components} comp + {header} header (skip={skip})")
                                        return {'frames': frames, 'bones': bones, 'components': components, 'header': header, 'data': test_data, 'skip': skip, 'decoded': result}

        # Also try exact matches with initial skip (no per-frame header)
        print(f"    -> Trying exact match with initial skip...")
        for bones in [56, 57, 58]:
            for components in [7, 6, 8, 12]:
                for frames in range(1, 200):
                    expected = frames * bones * components
                    if expected <= len(data):
                        for skip in range(0, min(len(data) - expected + 1, 20)):
                            test_data = data[skip:skip+expected]
                            result = try_decode_structure(test_data, frames, bones, components, 0)
                            if result:
                                print(f"      FOUND (no header): {frames} frames × {bones} bones × {components} comp (skip={skip})")
                                return {'frames': frames, 'bones': bones, 'components': components, 'header': 0, 'data': test_data, 'skip': skip, 'decoded': result}

    return {'data': data, 'frames': None, 'bones': 57, 'components': None}


def try_decode_structure(data, frames, bones, components, header):
    """Try to decode animation data with given structure."""
    try:
        per_frame = bones * components + header
        reshaped = data.reshape(frames, per_frame)
        if header > 0:
            anim_data = reshaped[:, header:]  # Skip header values
        else:
            anim_data = reshaped
        anim_data = anim_data.reshape(frames, bones, components)

        if components == 7:
            # Split quat (4) and pos (3)
            quats = anim_data[:, :, :4].astype(np.float32) / 32767.0
            poss = anim_data[:, :, 4:].astype(np.float32) / 100.0

            # Check quaternion validity
            quat_norms = np.sqrt(np.sum(quats**2, axis=2))
            qmin, qmax, qmean = quat_norms.min(), quat_norms.max(), quat_norms.mean()
            print(f"      Quaternion norms: min={qmin:.4f}, max={qmax:.4f}, mean={qmean:.4f}")
            print(f"      Position range: {poss.min():.2f} to {poss.max():.2f}")

            # Valid quaternions should have norm close to 1.0
            if 0.5 < qmean < 2.0 and qmax < 3.0:
                print(f"      VALID quaternions!")
                return {'quats': quats, 'positions': poss, 'anim_data': anim_data}
        elif components == 6:
            eulers = anim_data[:, :, :3].astype(np.float32) / 32767.0 * np.pi
            poss = anim_data[:, :, 3:].astype(np.float32) / 100.0
            print(f"      Euler range: {eulers.min():.2f} to {eulers.max():.2f}")
            print(f"      Position range: {poss.min():.2f} to {poss.max():.2f}")
            # Euler angles should be in reasonable range
            if eulers.min() > -10 and eulers.max() < 10:
                print(f"      VALID eulers!")
                return {'eulers': eulers, 'positions': poss, 'anim_data': anim_data}
        elif components == 12:
            # 3x4 matrix per bone
            mats = anim_data.reshape(frames, bones, 3, 4)
            print(f"      Matrix range: {mats.min():.2f} to {mats.max():.2f}")
            return {'matrices': mats, 'anim_data': anim_data}
        elif components == 8:
            # Could be quat4+pos3+pad or dual quat
            quats = anim_data[:, :, :4].astype(np.float32) / 32767.0
            poss = anim_data[:, :, 4:7].astype(np.float32) / 100.0
            quat_norms = np.sqrt(np.sum(quats**2, axis=2))
            qmin, qmax, qmean = quat_norms.min(), quat_norms.max(), quat_norms.mean()
            print(f"      Quaternion norms: min={qmin:.4f}, max={qmax:.4f}, mean={qmean:.4f}")
            print(f"      Position range: {poss.min():.2f} to {poss.max():.2f}")
            if 0.5 < qmean < 2.0 and qmax < 3.0:
                print(f"      VALID quaternions (8 comp)!")
                return {'quats': quats, 'positions': poss, 'anim_data': anim_data}
    except Exception as e:
        print(f"      Error: {e}")
        pass
    return None

def try_decode_as_quat_pos(data, bones, components, frame_count):
    """Try to decode as quaternion + position per bone per frame."""
    if components != 7:
        return None

    expected = frame_count * bones * 7
    if len(data) != expected:
        return None

    # Reshape: [frame, bone, 7]
    anim_data = data.reshape(frame_count, bones, 7)

    # Split quat (4) and pos (3)
    quats = anim_data[:, :, :4].astype(np.float32) / 32767.0  # Normalize to [-1, 1]
    poss = anim_data[:, :, 4:].astype(np.float32) / 100.0  # Scale positions

    # Check quaternion validity (should be normalized)
    quat_norms = np.sqrt(np.sum(quats**2, axis=2))
    print(f"      Quaternion norms: min={quat_norms.min():.4f}, max={quat_norms.max():.4f}, mean={quat_norms.mean():.4f}")

    return {
        'quats': quats,
        'positions': poss,
        'frame_count': frame_count,
        'bone_count': bones,
    }

def main():
    print("=== Decoding Animation Files ===\n")

    anim_files = [
        'ObjCharacterAnimFemale.dat',
        'ObjCharacterAnimMale.dat',
        'VehicleAnimData.dat',
    ]

    all_results = {}

    for fname in anim_files:
        fpath = ASSETS_DIR / 'Data/Additional' / fname
        if not fpath.exists():
            print(f"{fname}: NOT FOUND")
            continue

        print(f"\n{'='*60}")
        print(f"Parsing {fname}")
        print(f"{'='*60}")

        result = parse_animation_file(fpath)
        all_results[fname] = result

        print(f"Count: {result['count']}, Magic: {hex(result['magic'])}")
        print(f"Total values: {result['total_values']}")
        print(f"Markers (0x6000): {result['markers']}")
        print(f"Segments: {len(result['segments'])}")

        for i, (start, end, seg_vals) in enumerate(result['segments']):
            seg_info = analyze_segment(seg_vals, fname, i)

            if seg_info['frames'] is not None:
                frames = seg_info['frames']
                bones = seg_info['bones']
                components = seg_info['components']
                header = seg_info.get('header', 0)

                print(f"    -> Decoded: {frames} frames, {bones} bones, {components} components")

                # Use pre-decoded data if available
                if 'decoded' in seg_info:
                    decoded = seg_info['decoded']
                    for key, val in decoded.items():
                        seg_info[key] = val
                    anim_data = decoded['anim_data']
                else:
                    # Fallback: decode manually
                    data = seg_info['data']
                    if header > 0:
                        per_frame = bones * components + header
                        reshaped = data.reshape(frames, per_frame)
                        anim_data = reshaped[:, header:].reshape(frames, bones, components)
                    else:
                        anim_data = data.reshape(frames, bones, components)

                print(f"    -> Reshaped to: {anim_data.shape}")
                seg_info['anim_data'] = anim_data

                # Store decoded animation
                if 'decoded_segments' not in result:
                    result['decoded_segments'] = []
                result['decoded_segments'].append(seg_info)

    # Save decoded animation data as numpy files
    decoded_dir = OUTPUT_DIR / 'Decoded_Animations'
    decoded_dir.mkdir(exist_ok=True)

    for fname, result in all_results.items():
        if 'decoded_segments' in result:
            base_name = fname.replace('.dat', '')
            for seg_idx, seg_info in enumerate(result['decoded_segments']):
                seg_name = f"{base_name}_seg{seg_idx}"

                # Save quaternions
                if 'quats' in seg_info:
                    np.save(decoded_dir / f"{seg_name}_quats.npy", seg_info['quats'])
                    print(f"  Saved {seg_name}_quats.npy: {seg_info['quats'].shape}")

                # Save positions
                if 'positions' in seg_info:
                    np.save(decoded_dir / f"{seg_name}_positions.npy", seg_info['positions'])
                    print(f"  Saved {seg_name}_positions.npy: {seg_info['positions'].shape}")

                # Save eulers
                if 'eulers' in seg_info:
                    np.save(decoded_dir / f"{seg_name}_eulers.npy", seg_info['eulers'])
                    print(f"  Saved {seg_name}_eulers.npy: {seg_info['eulers'].shape}")

                # Save matrices
                if 'matrices' in seg_info:
                    np.save(decoded_dir / f"{seg_name}_matrices.npy", seg_info['matrices'])
                    print(f"  Saved {seg_name}_matrices.npy: {seg_info['matrices'].shape}")

                # Save metadata
                meta = {
                    'frames': int(seg_info['frames']),
                    'bones': int(seg_info['bones']),
                    'components': int(seg_info['components']),
                    'header': int(seg_info.get('header', 0)),
                    'source_file': fname,
                    'segment_index': seg_idx,
                }
                with open(decoded_dir / f"{seg_name}_meta.json", 'w') as f:
                    json.dump(meta, f, indent=2)
                print(f"  Saved {seg_name}_meta.json")

    # Save raw analysis
    def convert(obj):
        if isinstance(obj, (np.integer, np.int64, np.int32)):
            return int(obj)
        if isinstance(obj, (np.floating, np.float64, np.float32)):
            return float(obj)
        if isinstance(obj, np.ndarray):
            return obj.tolist()
        if isinstance(obj, dict):
            return {k: convert(v) for k, v in obj.items()}
        if isinstance(obj, list):
            return [convert(v) for v in obj]
        return obj

    output = {}
    for fname, result in all_results.items():
        output[fname] = {
            'count': int(result['count']),
            'magic': int(result['magic']),
            'total_values': int(result['total_values']),
            'markers': [int(x) for x in result['markers']],
            'segment_sizes': [int(end-start) for start,end,_ in result['segments']],
            'segment_data_sizes': [int(len(seg)-1) for _,_,seg in result['segments']],
            'first_segment_preview': [int(x) for x in result['segments'][0][2][:100]] if result['segments'] else [],
        }

    with open(OUTPUT_DIR / 'Animation_Decode_Analysis.json', 'w') as f:
        json.dump(convert(output), f, indent=2)

    print(f"\n\nSaved analysis to Animation_Decode_Analysis.json")
    print(f"Saved decoded animations to {decoded_dir}")
    print("=== Animation Decode Complete ===")

if __name__ == '__main__':
    main()
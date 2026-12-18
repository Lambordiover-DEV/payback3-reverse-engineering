#!/usr/bin/env python3
"""
Export decoded animations to GLTF format with animation tracks.
"""

import json
import numpy as np
from pathlib import Path
import struct

DECODED_DIR = Path(__file__).parent.parent.parent / 'Extracted' / 'GLTF_Complete' / 'Decoded_Animations'
OUTPUT_DIR = Path(__file__).parent.parent.parent / 'Extracted' / 'GLTF_Complete' / 'Animations'
OUTPUT_DIR.mkdir(parents=True, exist_ok=True)

def quat_to_gltf(q):
    """Convert quaternion from (x,y,z,w) to GLTF format (x,y,z,w). Already correct."""
    # Normalize
    norm = np.linalg.norm(q)
    if norm > 0:
        q = q / norm
    # Ensure w is positive (shorter path)
    if q[3] < 0:
        q = -q
    return q

def euler_to_quat(euler):
    """Convert Euler angles (XYZ) to quaternion."""
    x, y, z = euler
    cx, sx = np.cos(x * 0.5), np.sin(x * 0.5)
    cy, sy = np.cos(y * 0.5), np.sin(y * 0.5)
    cz, sz = np.cos(z * 0.5), np.sin(z * 0.5)

    w = cx * cy * cz + sx * sy * sz
    x = sx * cy * cz - cx * sy * sz
    y = cx * sy * cz + sx * cy * sz
    z = cx * cy * sz - sx * sy * cz
    return np.array([x, y, z, w])

def mat3x4_to_trs(mat):
    """Decompose 3x4 matrix into translation, rotation (quat), scale."""
    # Translation is last column
    trans = mat[:, 3].copy()

    # Upper 3x3 is rotation * scale
    rot_scale = mat[:, :3].copy()

    # Extract scale
    scale = np.linalg.norm(rot_scale, axis=0)

    # Normalize to get rotation
    rot = rot_scale / scale

    # Convert rotation matrix to quaternion
    # Using the trace method
    trace = rot[0,0] + rot[1,1] + rot[2,2]
    if trace > 0:
        s = np.sqrt(trace + 1.0) * 2
        w = 0.25 * s
        x = (rot[2,1] - rot[1,2]) / s
        y = (rot[0,2] - rot[2,0]) / s
        z = (rot[1,0] - rot[0,1]) / s
    elif rot[0,0] > rot[1,1] and rot[0,0] > rot[2,2]:
        s = np.sqrt(1.0 + rot[0,0] - rot[1,1] - rot[2,2]) * 2
        w = (rot[2,1] - rot[1,2]) / s
        x = 0.25 * s
        y = (rot[0,1] + rot[1,0]) / s
        z = (rot[0,2] + rot[2,0]) / s
    elif rot[1,1] > rot[2,2]:
        s = np.sqrt(1.0 + rot[1,1] - rot[0,0] - rot[2,2]) * 2
        w = (rot[0,2] - rot[2,0]) / s
        x = (rot[0,1] + rot[1,0]) / s
        y = 0.25 * s
        z = (rot[1,2] + rot[2,1]) / s
    else:
        s = np.sqrt(1.0 + rot[2,2] - rot[0,0] - rot[1,1]) * 2
        w = (rot[1,0] - rot[0,1]) / s
        x = (rot[0,2] + rot[2,0]) / s
        y = (rot[1,2] + rot[2,1]) / s
        z = 0.25 * s

    quat = np.array([x, y, z, w])
    quat = quat_to_gltf(quat)

    return trans, quat, scale

def create_gltf_animation(name, bone_count, frame_times, translations, rotations, scales=None):
    """Create a GLTF animation for a single animation clip."""

    # GLTF structure
    gltf = {
        "asset": {"version": "2.0", "generator": "Payback3 Animation Exporter"},
        "scene": 0,
        "scenes": [{"nodes": list(range(bone_count))}],
        "nodes": [{"name": f"Bone_{i}", "children": []} for i in range(bone_count)],
        "animations": [{
            "name": name,
            "samplers": [],
            "channels": []
        }],
        "buffers": [{"byteLength": 0, "uri": f"{name}.bin"}],
        "bufferViews": [],
        "accessors": []
    }

    # We'll build the binary data
    bin_data = bytearray()
    buffer_view_offset = 0
    accessor_idx = 0
    sampler_idx = 0

    # For each bone, create translation, rotation, scale tracks
    for bone_idx in range(bone_count):
        # Time accessor (shared)
        if bone_idx == 0:
            # Write time data
            time_data = struct.pack(f'{len(frame_times)}f', *frame_times)
            time_offset = len(bin_data)
            bin_data += time_data

            gltf["bufferViews"].append({
                "buffer": 0,
                "byteOffset": time_offset,
                "byteLength": len(time_data),
                "target": 34962  # ARRAY_BUFFER
            })
            gltf["accessors"].append({
                "bufferView": len(gltf["bufferViews"]) - 1,
                "componentType": 5126,  # FLOAT
                "count": len(frame_times),
                "type": "SCALAR",
                "min": [float(frame_times[0])],
                "max": [float(frame_times[-1])]
            })
            time_accessor = accessor_idx
            accessor_idx += 1

        # Translation track
        trans_data = translations[:, bone_idx, :].astype(np.float32).tobytes()
        trans_offset = len(bin_data)
        bin_data += trans_data

        gltf["bufferViews"].append({
            "buffer": 0,
            "byteOffset": trans_offset,
            "byteLength": len(trans_data),
            "target": 34962
        })
        trans_min = np.min(translations[:, bone_idx, :], axis=0).tolist()
        trans_max = np.max(translations[:, bone_idx, :], axis=0).tolist()
        gltf["accessors"].append({
            "bufferView": len(gltf["bufferViews"]) - 1,
            "componentType": 5126,
            "count": len(frame_times),
            "type": "VEC3",
            "min": trans_min,
            "max": trans_max
        })
        trans_accessor = accessor_idx
        accessor_idx += 1

        # Rotation track
        rot_data = rotations[:, bone_idx, :].astype(np.float32).tobytes()
        rot_offset = len(bin_data)
        bin_data += rot_data

        gltf["bufferViews"].append({
            "buffer": 0,
            "byteOffset": rot_offset,
            "byteLength": len(rot_data),
            "target": 34962
        })
        rot_min = np.min(rotations[:, bone_idx, :], axis=0).tolist()
        rot_max = np.max(rotations[:, bone_idx, :], axis=0).tolist()
        gltf["accessors"].append({
            "bufferView": len(gltf["bufferViews"]) - 1,
            "componentType": 5126,
            "count": len(frame_times),
            "type": "VEC4",
            "min": rot_min,
            "max": rot_max
        })
        rot_accessor = accessor_idx
        accessor_idx += 1

        # Samplers
        gltf["animations"][0]["samplers"].append({
            "input": time_accessor,
            "output": trans_accessor,
            "interpolation": "LINEAR"
        })
        trans_sampler = sampler_idx
        sampler_idx += 1

        gltf["animations"][0]["samplers"].append({
            "input": time_accessor,
            "output": rot_accessor,
            "interpolation": "LINEAR"
        })
        rot_sampler = sampler_idx
        sampler_idx += 1

        # Channels
        gltf["animations"][0]["channels"].append({
            "sampler": trans_sampler,
            "target": {"node": bone_idx, "path": "translation"}
        })
        gltf["animations"][0]["channels"].append({
            "sampler": rot_sampler,
            "target": {"node": bone_idx, "path": "rotation"}
        })

        # Scale track (if provided)
        if scales is not None:
            scale_data = scales[:, bone_idx, :].astype(np.float32).tobytes()
            scale_offset = len(bin_data)
            bin_data += scale_data

            gltf["bufferViews"].append({
                "buffer": 0,
                "byteOffset": scale_offset,
                "byteLength": len(scale_data),
                "target": 34962
            })
            scale_min = np.min(scales[:, bone_idx, :], axis=0).tolist()
            scale_max = np.max(scales[:, bone_idx, :], axis=0).tolist()
            gltf["accessors"].append({
                "bufferView": len(gltf["bufferViews"]) - 1,
                "componentType": 5126,
                "count": len(frame_times),
                "type": "VEC3",
                "min": scale_min,
                "max": scale_max
            })
            scale_accessor = accessor_idx
            accessor_idx += 1

            gltf["animations"][0]["samplers"].append({
                "input": time_accessor,
                "output": scale_accessor,
                "interpolation": "LINEAR"
            })
            scale_sampler = sampler_idx
            sampler_idx += 1

            gltf["animations"][0]["channels"].append({
                "sampler": scale_sampler,
                "target": {"node": bone_idx, "path": "scale"}
            })

    # Update buffer byteLength
    gltf["buffers"][0]["byteLength"] = len(bin_data)

    return gltf, bin_data

def export_animation(seg_name):
    """Export a single animation segment to GLTF."""
    meta_path = DECODED_DIR / f"{seg_name}_meta.json"
    if not meta_path.exists():
        print(f"Meta not found: {meta_path}")
        return

    with open(meta_path) as f:
        meta = json.load(f)

    frames = meta['frames']
    bones = meta['bones']
    components = meta['components']

    # Frame times (assume 30 fps)
    frame_times = np.arange(frames) / 30.0

    translations = None
    rotations = None
    scales = None

    # Load data based on what's available
    quats_path = DECODED_DIR / f"{seg_name}_quats.npy"
    pos_path = DECODED_DIR / f"{seg_name}_positions.npy"
    eulers_path = DECODED_DIR / f"{seg_name}_eulers.npy"
    mats_path = DECODED_DIR / f"{seg_name}_matrices.npy"

    if quats_path.exists() and pos_path.exists():
        # Quat + Pos format
        quats = np.load(quats_path)  # (frames, bones, 4)
        positions = np.load(pos_path)  # (frames, bones, 3)

        # Normalize quaternions
        for f in range(frames):
            for b in range(bones):
                quats[f, b] = quat_to_gltf(quats[f, b])

        rotations = quats
        translations = positions

    elif eulers_path.exists() and pos_path.exists():
        # Euler + Pos format
        eulers = np.load(eulers_path)  # (frames, bones, 3)
        positions = np.load(pos_path)  # (frames, bones, 3)

        # Convert eulers to quaternions
        rotations = np.zeros((frames, bones, 4), dtype=np.float32)
        for f in range(frames):
            for b in range(bones):
                rotations[f, b] = euler_to_quat(eulers[f, b])

        translations = positions

    elif mats_path.exists():
        # Matrix format
        mats = np.load(mats_path)  # (frames, bones, 3, 4)

        translations = np.zeros((frames, bones, 3), dtype=np.float32)
        rotations = np.zeros((frames, bones, 4), dtype=np.float32)
        scales = np.zeros((frames, bones, 3), dtype=np.float32)

        for f in range(frames):
            for b in range(bones):
                trans, quat, scale = mat3x4_to_trs(mats[f, b])
                translations[f, b] = trans
                rotations[f, b] = quat
                scales[f, b] = scale
    else:
        print(f"No data found for {seg_name}")
        return

    # Create GLTF
    gltf, bin_data = create_gltf_animation(seg_name, bones, frame_times, translations, rotations, scales)

    # Save
    gltf_path = OUTPUT_DIR / f"{seg_name}.gltf"
    bin_path = OUTPUT_DIR / f"{seg_name}.bin"

    with open(gltf_path, 'w') as f:
        json.dump(gltf, f, indent=2)
    with open(bin_path, 'wb') as f:
        f.write(bin_data)

    print(f"Exported {seg_name}: {frames} frames, {bones} bones -> {gltf_path}")

def main():
    print("=== Exporting Animations to GLTF ===\n")

    # Find all meta files
    meta_files = list(DECODED_DIR.glob("*_meta.json"))

    for meta_path in meta_files:
        seg_name = meta_path.stem.replace('_meta', '')
        export_animation(seg_name)

    print(f"\nAll animations exported to {OUTPUT_DIR}")
    print("=== Export Complete ===")

if __name__ == '__main__':
    main()
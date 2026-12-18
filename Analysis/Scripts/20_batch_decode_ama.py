#!/usr/bin/env python3
"""
Batch decode all AMA audio files to WAV
Using stereo ADPCM with 102-byte frames (47 bytes data per channel = 94 samples)
"""
import os
import struct
import wave
from pathlib import Path
from datetime import datetime

SPEECH_DIR = Path(r"C:\Users\Lambordiover\Downloads\platform-tools-latest-windows\platform-tools\Payback3_Extraction\Extracted\Speech")
OUTPUT_DIR = Path(r"C:\Users\Lambordiover\Downloads\platform-tools-latest-windows\platform-tools\Payback3_Extraction\Extracted\Audio_WAV")
LOG_DIR = Path(r"C:\Users\Lambordiover\Downloads\platform-tools-latest-windows\platform-tools\Payback3_Extraction\Analysis\Logs")

OUTPUT_DIR.mkdir(parents=True, exist_ok=True)
LOG_DIR.mkdir(parents=True, exist_ok=True)

LOG_FILE = LOG_DIR / f"ama_batch_decode_{datetime.now().strftime('%Y%m%d_%H%M%S')}.log"

# IMA ADPCM step table
IMA_STEP_TABLE = [
    7, 8, 9, 10, 11, 12, 13, 14, 16, 17, 19, 21, 23, 25, 28, 31,
    34, 37, 41, 45, 50, 55, 60, 66, 73, 80, 88, 97, 107, 118, 130, 143,
    157, 173, 190, 209, 230, 253, 279, 307, 337, 371, 408, 449, 494, 544, 598, 658,
    724, 796, 876, 963, 1060, 1166, 1282, 1411, 1552, 1707, 1878, 2066, 2272, 2499, 2749, 3024,
    3327, 3660, 4026, 4428, 4871, 5358, 5894, 6484, 7132, 7845, 8630, 9493, 10442, 11487, 12635, 13899,
    15289, 16818, 18500, 20350, 22385, 24623, 27086, 29794, 32767
]

IMA_INDEX_TABLE = [
    -1, -1, -1, -1, 2, 4, 6, 8,
    -1, -1, -1, -1, 2, 4, 6, 8
]

def log(msg):
    print(msg)
    with open(LOG_FILE, 'a', encoding='utf-8') as f:
        f.write(msg + '\n')

def decode_ima_adpcm_block(data, predictor, step_index):
    """Decode a single IMA ADPCM block (nibbles)."""
    output = []
    # Clamp step_index to valid range
    if step_index < 0:
        step_index = 0
    elif step_index > 88:
        step_index = 88
    step = IMA_STEP_TABLE[step_index]

    for byte in data:
        for nibble in [byte & 0xF, byte >> 4]:
            # IMA ADPCM decoding
            diff = step >> 3
            if nibble & 4:
                diff += step
            if nibble & 2:
                diff += step >> 1
            if nibble & 1:
                diff += step >> 2

            if nibble & 8:
                predictor -= diff
            else:
                predictor += diff

            # Clamp
            if predictor > 32767:
                predictor = 32767
            elif predictor < -32768:
                predictor = -32768

            output.append(predictor)

            # Update step index
            step_index += IMA_INDEX_TABLE[nibble]
            if step_index < 0:
                step_index = 0
            elif step_index > 88:
                step_index = 88
            step = IMA_STEP_TABLE[step_index]

    return output, predictor, step_index

def decode_ama_file(filepath):
    """Decode a single AMA file to stereo WAV."""
    with open(filepath, 'rb') as f:
        data = f.read()

    if len(data) < 32 or data[:4] != b'\xD4\x76\x8E\x4B':
        return False, "Invalid header"

    header = data[:32]
    audio = data[32:]

    ver, unk1 = struct.unpack('<HH', header[4:8])
    sr = struct.unpack('<I', header[8:12])[0]
    codec_info = struct.unpack('<I', header[12:16])[0]
    num_frames = struct.unpack('<I', header[16:20])[0]

    # Frame structure (102 bytes per frame for stereo):
    # Channel 0: predictor(2) + index(1) + reserved(1) + data(47) = 51 bytes
    # Channel 1: predictor(2) + index(1) + reserved(1) + data(47) = 51 bytes
    # Total: 102 bytes
    bytes_per_channel_data = 47  # 94 nibbles = 94 samples
    frame_header_size = 4
    expected_frame_size = 2 * (frame_header_size + bytes_per_channel_data)  # 102

    # Verify frame size matches
    actual_avg = len(audio) / num_frames if num_frames > 0 else 0
    if abs(actual_avg - expected_frame_size) > 2:
        # Try mono
        expected_frame_size = frame_header_size + bytes_per_channel_data  # 51
        if abs(actual_avg - expected_frame_size) > 2:
            log(f"  WARNING: Frame size mismatch: expected ~{expected_frame_size}, got {actual_avg:.1f}")

    left_samples = []
    right_samples = []
    left_predictor = 0
    right_predictor = 0
    left_index = 0
    right_index = 0

    offset = 0
    frames_decoded = 0
    is_stereo = (expected_frame_size == 102)

    for frame in range(num_frames):
        if offset + expected_frame_size > len(audio):
            break

        frame_data = audio[offset:offset + expected_frame_size]

        # Channel 0 (left)
        ch0_header = frame_data[0:frame_header_size]
        ch0_data = frame_data[frame_header_size:frame_header_size + bytes_per_channel_data]
        left_predictor = struct.unpack('<h', ch0_header[0:2])[0]
        left_index = ch0_header[2]

        if is_stereo:
            # Channel 1 (right)
            ch1_start = frame_header_size + bytes_per_channel_data
            ch1_header = frame_data[ch1_start:ch1_start + frame_header_size]
            ch1_data = frame_data[ch1_start + frame_header_size:ch1_start + frame_header_size + bytes_per_channel_data]
            right_predictor = struct.unpack('<h', ch1_header[0:2])[0]
            right_index = ch1_header[2]

        # Decode
        left_out, left_predictor, left_index = decode_ima_adpcm_block(ch0_data, left_predictor, left_index)
        left_samples.extend(left_out)

        if is_stereo:
            right_out, right_predictor, right_index = decode_ima_adpcm_block(ch1_data, right_predictor, right_index)
            right_samples.extend(right_out)

        offset += expected_frame_size
        frames_decoded += 1

    if frames_decoded == 0:
        return False, "No frames decoded"

    # Write WAV
    wav_path = OUTPUT_DIR / f"{filepath.stem}.wav"
    with wave.open(str(wav_path), 'wb') as wav:
        wav.setnchannels(2 if is_stereo else 1)
        wav.setsampwidth(2)  # 16-bit
        wav.setframerate(sr)

        if is_stereo:
            interleaved = bytearray()
            for l, r in zip(left_samples, right_samples):
                interleaved.extend(struct.pack('<hh', l, r))
            wav.writeframes(interleaved)
        else:
            wav.writeframes(struct.pack(f'<{len(left_samples)}h', *left_samples))

    return True, f"{'stereo' if is_stereo else 'mono'}, {frames_decoded} frames, {len(left_samples)} samples/ch"

def main():
    log("=" * 60)
    log("Batch AMA Audio Decoding Started")
    log("=" * 60)

    ama_files = sorted(SPEECH_DIR.glob('*.ama'))
    log(f"Found {len(ama_files)} AMA files")

    success = 0
    failed = 0

    for i, ama_file in enumerate(ama_files):
        if i % 100 == 0:
            log(f"\nProgress: {i}/{len(ama_files)}")

        ok, info = decode_ama_file(ama_file)
        if ok:
            success += 1
            if i < 10 or i % 500 == 0:
                log(f"  [{i+1}] {ama_file.name}: {info}")
        else:
            failed += 1
            log(f"  [{i+1}] {ama_file.name}: FAILED - {info}")

    log(f"\n{'='*60}")
    log(f"DECODING COMPLETE: {success} successful, {failed} failed")
    log(f"Output directory: {OUTPUT_DIR}")
    log(f"{'='*60}")

if __name__ == '__main__':
    main()

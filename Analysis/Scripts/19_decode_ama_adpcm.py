#!/usr/bin/env python3
"""
Attempt to decode AMA audio as IMA ADPCM
"""
import struct
import wave
from pathlib import Path

SPEECH_DIR = Path(r"C:\Users\Lambordiover\Downloads\platform-tools-latest-windows\platform-tools\Payback3_Extraction\Extracted\Speech")
OUTPUT_DIR = Path(r"C:\Users\Lambordiover\Downloads\platform-tools-latest-windows\platform-tools\Payback3_Extraction\Extracted\Audio_WAV")
OUTPUT_DIR.mkdir(parents=True, exist_ok=True)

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

def try_decode_ama(filepath, output_dir):
    """Try to decode AMA file as stereo IMA ADPCM."""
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

    codec_hi = codec_info >> 16
    codec_lo = codec_info & 0xFFFF

    print(f"  {filepath.name}: sr={sr}, frames={num_frames}, codec=0x{codec_hi:04X}/{codec_lo:04X}, audio={len(audio)} bytes")

    # Try stereo IMA ADPCM: each frame = 2 channels * (4 byte header + 48 bytes data) = ~104 bytes
    # 48 bytes data = 96 nibbles = 96 samples per channel
    # At 48kHz, 96 samples = 2ms per frame. 48 frames = 96ms. Matches!

    samples_per_channel_per_frame = 96  # 48 bytes * 2 nibbles
    bytes_per_channel_data = 48
    frame_header_size = 4  # predictor(2) + index(1) + reserved(1) per channel
    expected_frame_size = 2 * (frame_header_size + bytes_per_channel_data)  # stereo

    print(f"  Expected frame size: {expected_frame_size}, actual avg: {len(audio)/num_frames:.1f}")

    # Try decoding
    left_samples = []
    right_samples = []
    left_predictor = 0
    right_predictor = 0
    left_index = 0
    right_index = 0

    offset = 0
    frames_decoded = 0

    for frame in range(num_frames):
        if offset + expected_frame_size > len(audio):
            break

        frame_data = audio[offset:offset + expected_frame_size]

        # Channel 0 (left)
        ch0_header = frame_data[0:4]
        ch0_data = frame_data[4:4+bytes_per_channel_data]
        left_predictor = struct.unpack('<h', ch0_header[0:2])[0]
        left_index = ch0_header[2]
        # ch0_header[3] is reserved

        # Channel 1 (right)
        ch1_header = frame_data[4+bytes_per_channel_data:4+bytes_per_channel_data+4]
        ch1_data = frame_data[4+bytes_per_channel_data+4:4+bytes_per_channel_data+4+bytes_per_channel_data]
        right_predictor = struct.unpack('<h', ch1_header[0:2])[0]
        right_index = ch1_header[2]

        # Decode
        left_out, left_predictor, left_index = decode_ima_adpcm_block(ch0_data, left_predictor, left_index)
        right_out, right_predictor, right_index = decode_ima_adpcm_block(ch1_data, right_predictor, right_index)

        left_samples.extend(left_out)
        right_samples.extend(right_out)

        offset += expected_frame_size
        frames_decoded += 1

    print(f"  Decoded {frames_decoded} frames, {len(left_samples)} samples per channel")

    if frames_decoded > 0:
        # Write as WAV (stereo)
        wav_path = output_dir / f"{filepath.stem}_ima.wav"
        with wave.open(str(wav_path), 'wb') as wav:
            wav.setnchannels(2)
            wav.setsampwidth(2)  # 16-bit
            wav.setframerate(sr)
            # Interleave stereo
            interleaved = bytearray()
            for l, r in zip(left_samples, right_samples):
                interleaved.extend(struct.pack('<hh', l, r))
            wav.writeframes(interleaved)
        print(f"  Written: {wav_path.name}")
        return True, f"IMA ADPCM stereo, {frames_decoded} frames"

    return False, "No frames decoded"

# Test on first few files
for i, ama_file in enumerate(sorted(SPEECH_DIR.glob('*.ama'))[:5]):
    print(f"\n[{i+1}] {ama_file.name}")
    try_decode_ama(ama_file, OUTPUT_DIR)

#!/usr/bin/env python3
"""
Analyze AMA audio data for frame structure
"""
import struct
from pathlib import Path

SPEECH_DIR = Path(r"C:\Users\Lambordiover\Downloads\platform-tools-latest-windows\platform-tools\Payback3_Extraction\Extracted\Speech")

# Analyze ARR01 in detail
ama_file = SPEECH_DIR / "ARR01.ama"
with open(ama_file, 'rb') as f:
    data = f.read()

header = data[:32]
audio = data[32:]

print(f"File: {ama_file.name}")
print(f"Audio data: {len(audio)} bytes")

# Header parsing
ver, unk1 = struct.unpack('<HH', header[4:8])
sr = struct.unpack('<I', header[8:12])[0]
codec_info = struct.unpack('<I', header[12:16])[0]
num_frames = struct.unpack('<I', header[16:20])[0]
reserved = struct.unpack('<I', header[20:24])[0]
hash1 = struct.unpack('<I', header[24:28])[0]
hash2 = struct.unpack('<I', header[28:32])[0]

print(f"Version: {ver}, Unk1: {unk1}")
print(f"Sample rate: {sr}")
print(f"Codec info: 0x{codec_info:08X} (hi=0x{codec_info>>16:04X}, lo=0x{codec_info&0xFFFF:04X})")
print(f"Num frames: {num_frames}")
print(f"Reserved: 0x{reserved:08X}")
print(f"Hash1: 0x{hash1:08X}")
print(f"Hash2: 0x{hash2:08X}")

# Expected frame size
frame_size_est = len(audio) / num_frames
print(f"Estimated frame size: {frame_size_est:.2f} bytes")

# Look for frame boundaries - check every ~102 bytes for patterns
print(f"\nScanning for frame headers (every {int(frame_size_est)} bytes):")
for i in range(0, min(len(audio), 2000), int(frame_size_est)):
    chunk = audio[i:i+16]
    hex_str = ' '.join(f'{b:02X}' for b in chunk)
    print(f"  Offset {i:4d}: {hex_str}")

# Check if frames have a consistent start pattern
# Look at first byte of each potential frame
print(f"\nFirst byte of each potential frame:")
for i in range(0, min(len(audio), num_frames * int(frame_size_est) + 100), int(frame_size_est)):
    if i < len(audio):
        print(f"  Frame {i//int(frame_size_est)}: offset {i}, byte=0x{audio[i]:02X}")

# Check for IMA ADPCM frame header pattern (first byte = predictor/index)
# IMA ADPCM: first byte = (index << 4) | predictor (or similar)
print(f"\nChecking for IMA ADPCM pattern (nibble analysis):")
for i in range(0, min(len(audio), 500), int(frame_size_est)):
    if i < len(audio):
        b = audio[i]
        predictor = b & 0xF
        index = (b >> 4) & 0xF
        print(f"  Frame at {i}: predictor={predictor}, index={index}")

# Try to parse as IMA ADPCM blocks
# IMA ADPCM block: 4-byte header (predictor[2], index[1], reserved[1]) + data
# But block size varies

# Let's look at the audio data more carefully
print(f"\nAudio data hex dump (first 512 bytes):")
for i in range(0, min(512, len(audio)), 32):
    chunk = audio[i:i+32]
    hex_str = ' '.join(f'{b:02X}' for b in chunk)
    ascii_str = ''.join(chr(b) if 32 <= b < 127 else '.' for b in chunk)
    print(f"  {i:04X}: {hex_str}  {ascii_str}")

# Check if there are any repeating patterns every ~102 bytes
print(f"\nSearching for frame sync pattern...")
# Look for a byte value that appears regularly every ~102 bytes
for candidate in range(256):
    positions = [i for i, b in enumerate(audio) if b == candidate]
    if len(positions) >= num_frames * 0.8:  # Appears in most frames
        # Check if positions are regularly spaced
        diffs = [positions[i+1] - positions[i] for i in range(len(positions)-1)]
        avg_diff = sum(diffs) / len(diffs) if diffs else 0
        if 90 < avg_diff < 120:
            print(f"  Candidate 0x{candidate:02X}: {len(positions)} occurrences, avg spacing {avg_diff:.1f}")

# Also check nibble patterns
print(f"\nNibble analysis (first 1000 bytes):")
nibbles = []
for b in audio[:1000]:
    nibbles.append(b & 0xF)
    nibbles.append(b >> 4)

# Count nibble frequencies
from collections import Counter
nibble_counts = Counter(nibbles)
print(f"  Nibble frequencies:")
for nib in range(16):
    count = nibble_counts.get(nib, 0)
    print(f"    {nib}: {count} ({count/len(nibbles)*100:.1f}%)")

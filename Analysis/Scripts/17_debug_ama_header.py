#!/usr/bin/env python3
"""
Debug AMA header structure - parse raw header bytes correctly
"""
import struct
from pathlib import Path

SPEECH_DIR = Path(r"C:\Users\Lambordiover\Downloads\platform-tools-latest-windows\platform-tools\Payback3_Extraction\Extracted\Speech")

# Check first few files
for i, ama_file in enumerate(sorted(SPEECH_DIR.glob('*.ama'))[:10]):
    with open(ama_file, 'rb') as f:
        data = f.read()

    print(f"\n{'='*60}")
    print(f"{ama_file.name} ({len(data)} bytes)")
    print(f"{'='*60}")

    # Full header (32 bytes)
    header = data[:32]
    print(f"Header (32 bytes):")
    for j in range(0, 32, 16):
        chunk = header[j:j+16]
        hex_str = ' '.join(f'{b:02X}' for b in chunk)
        print(f"  {j:04X}: {hex_str}")

    # Try different parsing approaches
    magic = header[:4]
    print(f"Magic: {magic.hex()} = {magic}")

    # Parse as: version(2), unk1(2), sample_rate(4), then various
    # Offset 4: version (2), unk1 (2)
    ver, unk1 = struct.unpack('<HH', header[4:8])
    print(f"Offset 4-7: version=0x{ver:04X} ({ver}), unk1=0x{unk1:04X} ({unk1})")

    # Offset 8: sample_rate (4)
    sr = struct.unpack('<I', header[8:12])[0]
    print(f"Offset 8-11: sample_rate={sr} (0x{sr:X})")

    # Offset 12: 4 bytes - could be channels(2) + bits(2) or data_size(4)
    off12 = struct.unpack('<I', header[12:16])[0]
    ch, bits = struct.unpack('<HH', header[12:16])
    print(f"Offset 12-15: as uint32=0x{off12:08X} ({off12}), as ch/bits: ch={ch}, bits={bits}")

    # Offset 16: 4 bytes
    off16 = struct.unpack('<I', header[16:20])[0]
    print(f"Offset 16-19: 0x{off16:08X} ({off16})")

    # Offset 20: 4 bytes
    off20 = struct.unpack('<I', header[20:24])[0]
    print(f"Offset 20-23: 0x{off20:08X} ({off20})")

    # Offset 24: 4 bytes
    off24 = struct.unpack('<I', header[24:28])[0]
    print(f"Offset 24-27: 0x{off24:08X} ({off24})")

    # Offset 28: 4 bytes
    off28 = struct.unpack('<I', header[28:32])[0]
    print(f"Offset 28-31: 0x{off28:08X} ({off28})")

    # Audio data starts at 32
    audio = data[32:]
    print(f"Audio data: {len(audio)} bytes")
    print(f"  First 32 bytes: {audio[:32].hex()}")

    # Check if audio data size matches any header field
    print(f"  Audio data size matches:")
    print(f"    off12 (as size): {off12 == len(audio)}")
    print(f"    off16: {off16 == len(audio)}")
    print(f"    off20: {off20 == len(audio)}")
    print(f"    off24: {off24 == len(audio)}")
    print(f"    off28: {off28 == len(audio)}")

    # Expected duration from audio data size
    # If 1 channel, 16-bit: bytes = samples * 2
    # samples = bytes / 2
    # duration = samples / 48000
    if sr == 48000:
        for ch_guess in [1, 2]:
            for bits_guess in [8, 16]:
                bytes_per_sample = bits_guess // 8
                samples = len(audio) // (ch_guess * bytes_per_sample)
                duration = samples / sr
                print(f"  If {ch_guess}ch/{bits_guess}bit: {samples} samples, {duration:.2f}s")

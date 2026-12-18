#!/usr/bin/env python3
"""
Payback 3 - AMA Audio Format Analysis and Decoder
Analyzes the AMA container format and attempts to decode audio data.
"""
import os
import struct
import wave
from pathlib import Path
from datetime import datetime

SPEECH_DIR = Path(r"C:\Users\Lambordiover\Downloads\platform-tools-latest-windows\platform-tools\Payback3_Extraction\Extracted\Speech")
ANALYSIS_DIR = Path(r"C:\Users\Lambordiover\Downloads\platform-tools-latest-windows\platform-tools\Payback3_Extraction\Analysis\File_Formats")
OUTPUT_DIR = Path(r"C:\Users\Lambordiover\Downloads\platform-tools-latest-windows\platform-tools\Payback3_Extraction\Extracted\Audio_WAV")
LOG_DIR = Path(r"C:\Users\Lambordiover\Downloads\platform-tools-latest-windows\platform-tools\Payback3_Extraction\Analysis\Logs")

ANALYSIS_DIR.mkdir(parents=True, exist_ok=True)
OUTPUT_DIR.mkdir(parents=True, exist_ok=True)
LOG_DIR.mkdir(parents=True, exist_ok=True)

LOG_FILE = LOG_DIR / f"ama_audio_{datetime.now().strftime('%Y%m%d_%H%M%S')}.log"

def log(msg):
    print(msg)
    with open(LOG_FILE, 'a', encoding='utf-8') as f:
        f.write(msg + '\n')

def analyze_ama_file(filepath):
    """Analyze a single AMA file."""
    with open(filepath, 'rb') as f:
        data = f.read()

    if len(data) < 32:
        return {'error': 'File too small', 'filepath': str(filepath)}

    # AMA header: magic D4 76 8E 4B (little endian: 0x4B8E76D4)
    magic = data[:4]
    if magic != b'\xD4\x76\x8E\x4B':
        return {'error': f'Invalid magic: {magic.hex()}', 'filepath': str(filepath)}

    # Parse header (32 bytes based on previous analysis)
    # Offset 0x00: Magic (4) = D4 76 8E 4B
    # Offset 0x04: Version (2) + unk (2) - seen 0x0003, 0x0001, 0xFFFF
    # Offset 0x08: Sample rate (4) - 0xBB80 = 48000
    # Offset 0x0C: Channels? (2) + bits? (2)
    # Offset 0x10: Data size? (4)
    # Offset 0x14: Total samples? (4)
    # Offset 0x18: Block size? (4)
    # Offset 0x1C: Unk (4)

    ver_unk = struct.unpack('<HH', data[4:8])
    sample_rate = struct.unpack('<I', data[8:12])[0]
    ch_bits = struct.unpack('<HH', data[12:16])
    data_size = struct.unpack('<I', data[16:20])[0]
    total_samples = struct.unpack('<I', data[20:24])[0]
    block_size = struct.unpack('<I', data[24:28])[0]
    unk4 = struct.unpack('<I', data[28:32])[0]

    audio_data = data[32:]

    return {
        'file': filepath.name,
        'filepath': str(filepath),
        'file_size': len(data),
        'magic': magic.hex(),
        'version': ver_unk[0],
        'unk1': ver_unk[1],
        'sample_rate': sample_rate,
        'channels': ch_bits[0],
        'bits': ch_bits[1],
        'data_size': data_size,
        'total_samples': total_samples,
        'block_size': block_size,
        'unk4': unk4,
        'audio_data_size': len(audio_data),
        'audio_data': audio_data,
    }

def try_decode_as_adpcm(audio_data, sample_rate, channels, bits, block_size):
    """Try to decode as various ADPCM formats."""
    # This is a placeholder - actual ADPCM decoding would need specific implementation
    # For now, we'll try to write as raw PCM and see if it's playable
    pass

def write_wav(audio_data, sample_rate, channels, bits, output_path):
    """Write audio data as WAV file."""
    try:
        with wave.open(str(output_path), 'wb') as wav:
            wav.setnchannels(channels)
            wav.setsampwidth(bits // 8)
            wav.setframerate(sample_rate)
            wav.writeframes(audio_data)
        return True
    except Exception as e:
        log(f"  WAV write error: {e}")
        return False

def analyze_all_ama():
    """Analyze all AMA files in the Speech directory."""
    log(f"Scanning {SPEECH_DIR} for AMA files...")

    ama_files = list(SPEECH_DIR.glob('*.ama'))
    log(f"Found {len(ama_files)} AMA files")

    results = []
    for f in ama_files[:50]:  # Analyze first 50 for patterns
        result = analyze_ama_file(f)
        results.append(result)

    # Group by version
    ver_groups = {}
    for r in results:
        if 'error' not in r:
            ver = r['version']
            if ver not in ver_groups:
                ver_groups[ver] = []
            ver_groups[ver].append(r)

    log(f"\nVersion groups: {len(ver_groups)}")
    for ver, files in sorted(ver_groups.items()):
        log(f"  Version 0x{ver:04X} ({ver}): {len(files)} files")
        for f in files[:3]:
            log(f"    {f['file']}: sr={f['sample_rate']}, ch={f['channels']}, bits={f['bits']}, "
                f"data_sz={f['data_size']}, samples={f['total_samples']}, blk={f['block_size']}, "
                f"audio_sz={f['audio_data_size']}")

    # Check channel/bits combinations
    ch_bits_groups = {}
    for r in results:
        if 'error' not in r:
            key = (r['channels'], r['bits'])
            if key not in ch_bits_groups:
                ch_bits_groups[key] = []
            ch_bits_groups[key].append(r)

    log(f"\nChannel/Bits combinations:")
    for (ch, bits), files in sorted(ch_bits_groups.items()):
        log(f"  {ch}ch/{bits}bit: {len(files)} files")

    # Check block_size values
    blk_groups = {}
    for r in results:
        if 'error' not in r:
            blk = r['block_size']
            if blk not in blk_groups:
                blk_groups[blk] = []
            blk_groups[blk].append(r)

    log(f"\nBlock sizes:")
    for blk, files in sorted(blk_groups.items(), key=lambda x: -len(x[1])):
        log(f"  {blk} (0x{blk:X}): {len(files)} files")

    # Detailed analysis of first few files
    log("\n" + "="*60)
    log("DETAILED AUDIO DATA ANALYSIS")
    log("="*60)

    for r in results[:10]:
        if 'error' in r:
            continue
        log(f"\n--- {r['file']} ---")
        log(f"  Sample rate: {r['sample_rate']} Hz")
        log(f"  Channels: {r['channels']}")
        log(f"  Bits: {r['bits']}")
        log(f"  Data size (header): {r['data_size']}")
        log(f"  Total samples: {r['total_samples']}")
        log(f"  Block size: {r['block_size']} (0x{r['block_size']:X})")
        log(f"  Actual audio data: {r['audio_data_size']} bytes")

        # Analyze audio data entropy/patterns
        ad = r['audio_data']
        if len(ad) > 0:
            # First 64 bytes
            log(f"  First 64 bytes: {ad[:64].hex()}")

            # Check for silence (all zeros)
            if all(b == 0 for b in ad):
                log(f"  DATA: ALL ZEROS (silence)")
            elif all(b == ad[0] for b in ad):
                log(f"  DATA: ALL SAME BYTE (0x{ad[0]:02X})")
            else:
                unique_bytes = len(set(ad))
                log(f"  Unique bytes: {unique_bytes}/256")

                # Check for ADPCM-like patterns (nibbles)
                nibbles = []
                for b in ad[:1000]:
                    nibbles.append(b & 0xF)
                    nibbles.append(b >> 4)
                unique_nibbles = len(set(nibbles))
                log(f"  Unique nibbles (first 1000 bytes): {unique_nibbles}/16")

                # Try to interpret as 16-bit PCM little-endian
                if r['bits'] == 16 and len(ad) >= 4:
                    samples = struct.unpack(f'<{len(ad)//2}h', ad[:len(ad)//2*2])
                    max_sample = max(abs(s) for s in samples)
                    log(f"  As 16-bit PCM LE: max amplitude = {max_sample} ({max_sample/32768*100:.1f}%)")

                # Try as 8-bit unsigned PCM
                if r['bits'] == 8:
                    samples = [b - 128 for b in ad[:1000]]
                    max_sample = max(abs(s) for s in samples)
                    log(f"  As 8-bit PCM: max amplitude = {max_sample} ({max_sample/128*100:.1f}%)")

    # Try to write a few as WAV to test
    log("\n" + "="*60)
    log("ATTEMPTING WAV CONVERSION (raw PCM assumption)")
    log("="*60)

    for r in results[:5]:
        if 'error' in r:
            continue
        wav_path = OUTPUT_DIR / f"{r['file'].replace('.ama', '.wav')}"
        # Try as raw PCM with header params
        ch = max(1, r['channels'])
        bits = r['bits'] if r['bits'] in (8, 16, 24, 32) else 16
        sr = r['sample_rate'] if r['sample_rate'] > 0 else 48000

        log(f"\nTrying {r['file']} as {ch}ch/{bits}bit/{sr}Hz...")
        if write_wav(r['audio_data'], sr, ch, bits, wav_path):
            log(f"  Written: {wav_path.name} ({wav_path.stat().st_size} bytes)")
        else:
            log(f"  Failed")

if __name__ == '__main__':
    log("=" * 60)
    log("AMA Audio Format Analysis Started")
    log("=" * 60)
    analyze_all_ama()
    log("=" * 60)
    log("AMA Analysis Complete")
    log("=" * 60)

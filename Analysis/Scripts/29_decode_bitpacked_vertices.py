#!/usr/bin/env python3
"""
Decode bit-packed vertex data from Payback 3
Stride is in bits, data is bit-packed
"""

import struct
from pathlib import Path

DATA_DIR = Path(r"C:\Users\Lambordiover\Downloads\platform-tools-latest-windows\platform-tools\Payback3_Extraction\APK_Contents\base\assets\Data\Additional")

class BitReader:
    def __init__(self, data):
        self.data = data
        self.bit_pos = 0

    def read_bits(self, n):
        """Read n bits as unsigned integer"""
        if n <= 0:
            return 0
        byte_pos = self.bit_pos // 8
        bit_offset = self.bit_pos % 8
        result = 0
        bits_read = 0

        while bits_read < n and byte_pos < len(self.data):
            byte = self.data[byte_pos]
            available = 8 - bit_offset
            take = min(available, n - bits_read)

            mask = (1 << take) - 1
            value = (byte >> bit_offset) & mask
            result |= value << bits_read

            bits_read += take
            bit_offset += take
            if bit_offset >= 8:
                bit_offset = 0
                byte_pos += 1

        self.bit_pos += n
        return result

    def read_float16(self):
        """Read 16-bit half float"""
        bits = self.read_bits(16)
        return self._half_to_float(bits)

    def read_float32(self):
        """Read 32-bit float"""
        bits = self.read_bits(32)
        return struct.unpack('<f', struct.pack('<I', bits))[0]

    def read_int8(self):
        return self.read_bits(8)

    def read_int16(self):
        return self.read_bits(16)

    def read_int32(self):
        return self.read_bits(32)

    def _half_to_float(self, h):
        """Convert 16-bit half float to 32-bit float"""
        sign = (h >> 15) & 0x1
        exp = (h >> 10) & 0x1F
        mant = h & 0x3FF

        if exp == 0:
            if mant == 0:
                return -0.0 if sign else 0.0
            # Subnormal
            while (mant & 0x400) == 0:
                mant <<= 1
                exp -= 1
            exp += 1
            mant &= 0x3FF
        elif exp == 31:
            if mant == 0:
                return float('-inf') if sign else float('inf')
            return float('nan')

        exp = exp - 15 + 127
        return struct.unpack('<f', struct.pack('<I', (sign << 31) | (exp << 23) | (mant << 13)))[0]

def decode_bitpacked_vertices(data, num_verts, stride_bits):
    """Decode bit-packed vertices"""
    reader = BitReader(data)
    verts = []

    # Try to decode a few vertices to understand format
    # We'll try common game vertex formats

    actual_verts = min(num_verts, len(data) * 8 // stride_bits)
    print(f"  Expected vertices: {actual_verts} (stride={stride_bits} bits)")

    # Test different formats by trying to decode
    for vert_idx in range(min(20, actual_verts)):
        reader.bit_pos = vert_idx * stride_bits

        # Try format: pos(3x16) + normal(3x16) + uv(2x16) + ...
        pos = None
        try:
            # Try half-float position (3x16 = 48 bits)
            x = reader.read_float16()
            y = reader.read_float16()
            z = reader.read_float16()
            if all(abs(v) < 10000 for v in [x, y, z]):
                pos = (x, y, z)
        except:
            pass

        if pos:
            verts.append(pos)
            print(f"  Vert {vert_idx}: pos=({pos[0]:.3f}, {pos[1]:.3f}, {pos[2]:.3f}) half-float")
        else:
            # Try float32 position (3x32 = 96 bits)
            reader.bit_pos = vert_idx * stride_bits
            try:
                x = reader.read_float32()
                y = reader.read_float32()
                z = reader.read_float32()
                if all(abs(v) < 10000 for v in [x, y, z]):
                    pos = (x, y, z)
                    verts.append(pos)
                    print(f"  Vert {vert_idx}: pos=({pos[0]:.3f}, {pos[1]:.3f}, {pos[2]:.3f}) float32")
            except:
                pass

    return verts

def try_fixed_point_decode(data, num_verts, stride_bits):
    """Try fixed-point decoding (common in mobile games)"""
    reader = BitReader(data)
    verts = []
    actual_verts = min(num_verts, len(data) * 8 // stride_bits)

    for vert_idx in range(min(20, actual_verts)):
        reader.bit_pos = vert_idx * stride_bits

        # Try 16-bit fixed point (4.12 or similar)
        try:
            x_raw = reader.read_int16()
            y_raw = reader.read_int16()
            z_raw = reader.read_int16()

            # Try different scales
            for scale in [1/4096.0, 1/1024.0, 1/256.0, 1/65536.0, 1.0]:
                x = x_raw * scale
                y = y_raw * scale
                z = z_raw * scale
                if all(abs(v) < 10000 for v in [x, y, z]) and not (x == 0 and y == 0 and z == 0):
                    verts.append((x, y, z))
                    print(f"  Vert {vert_idx}: pos=({x:.3f}, {y:.3f}, {z:.3f}) fixed({scale})")
                    break
        except:
            pass

    return verts

def analyze_bit_stream(data, stride_bits, num_samples=5):
    """Analyze bit stream to find patterns"""
    print(f"\nBit stream analysis (stride={stride_bits} bits):")

    for sample in range(num_samples):
        bit_offset = sample * stride_bits
        if bit_offset + stride_bits > len(data) * 8:
            break

        print(f"\n  Vertex {sample} (bit offset {bit_offset}):")

        # Print first 128 bits as hex groups
        bytes_start = bit_offset // 8
        bytes_end = min(bytes_start + 32, len(data))
        chunk = data[bytes_start:bytes_end]
        bit_start = bit_offset % 8

        # Print as 32-bit words
        for i in range(0, len(chunk), 4):
            if i + 4 <= len(chunk):
                word = struct.unpack('<I', chunk[i:i+4])[0]
                print(f"    Word {i//4}: 0x{word:08X} ({word})")

                # Try as float
                f = struct.unpack('<f', chunk[i:i+4])[0]
                print(f"      as float: {f}")

def main():
    print("Decoding bit-packed vertex data...")

    # VehicleVertData
    with open(DATA_DIR / "VehicleVertData.dat", 'rb') as f:
        data = f.read()

    if data[:4] == b'GCV1':
        version = struct.unpack('<I', data[4:8])[0]
        num_verts = struct.unpack('<I', data[8:12])[0]
        stride = struct.unpack('<I', data[12:16])[0]
        vertex_data = data[32:]

        print(f"\n{'='*60}")
        print(f"VehicleVertData: verts={num_verts}, stride={stride} bits")
        print(f"{'='*60}")

        analyze_bit_stream(vertex_data, stride)

        print("\nTrying half-float decode...")
        decode_bitpacked_vertices(vertex_data, num_verts, stride)

        print("\nTrying fixed-point decode...")
        try_fixed_point_decode(vertex_data, num_verts, stride)

    # ObjSkinnedVertData
    with open(DATA_DIR / "ObjSkinnedVertData.dat", 'rb') as f:
        data = f.read()

    if data[:4] == b'GCS1':
        version = struct.unpack('<I', data[4:8])[0]
        num_verts = struct.unpack('<I', data[8:12])[0]
        stride = struct.unpack('<I', data[12:16])[0]
        vertex_data = data[48:]

        print(f"\n{'='*60}")
        print(f"ObjSkinnedVertData: verts={num_verts}, stride={stride} bits")
        print(f"{'='*60}")

        analyze_bit_stream(vertex_data, stride)

        print("\nTrying half-float decode...")
        decode_bitpacked_vertices(vertex_data, num_verts, stride)

        print("\nTrying fixed-point decode...")
        try_fixed_point_decode(vertex_data, num_verts, stride)

if __name__ == '__main__':
    main()
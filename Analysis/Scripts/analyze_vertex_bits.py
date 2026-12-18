import struct

class BitReader:
    def __init__(self, data):
        self.data = data
        self.bit_pos = 0

    def read_bits(self, n):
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

    def read_half(self):
        bits = self.read_bits(16)
        return self._half_to_float(bits)

    def read_int10(self):
        bits = self.read_bits(10)
        if bits & 0x200:
            bits -= 0x400
        return bits / 511.0

    def read_uint10(self):
        bits = self.read_bits(10)
        return bits / 1023.0

    def read_int8(self):
        bits = self.read_bits(8)
        if bits & 0x80:
            bits -= 0x100
        return bits

    def read_uint8(self):
        return self.read_bits(8)

    def read_uint16(self):
        return self.read_bits(16)

    def _half_to_float(self, h):
        sign = (h >> 15) & 0x1
        exp = (h >> 10) & 0x1F
        mant = h & 0x3FF

        if exp == 0:
            if mant == 0:
                return -0.0 if sign else 0.0
            while (mant & 0x400) == 0:
                mant <<= 1
                exp -= 1
            exp += 1
            mant &= 0x3FF
        elif exp == 31:
            return float('-inf') if sign else float('inf') if mant == 0 else float('nan')

        exp = exp - 15 + 127
        return struct.unpack('<f', struct.pack('<I', (sign << 31) | (exp << 23) | (mant << 13)))[0]

# Analyze ObjSkinnedVertData
f = open(r'C:\Users\Lambordiover\Downloads\platform-tools-latest-windows\platform-tools\Payback3_Extraction\APK_Contents\base\assets\Data\Additional\ObjSkinnedVertData.dat', 'rb')
data = f.read()
f.close()

# Read actual stride from header
import struct
stride = struct.unpack('<I', data[12:16])[0]
vert_count = 37508
vertex_data = data[48:]

print(f"Actual stride from header: {stride} bits ({stride/8:.3f} bytes)")
print(f"Vertex data size: {len(vertex_data)} bytes")
print(f"Expected vertices from data: {len(vertex_data) * 8 // stride}")

reader = BitReader(vertex_data)

# Test hypothesized layout:
# 0-47: Position (3 half)
# 48-77: Tangent (3 int10)
# 78-97: UV (2 uint10)
# 98-129: Bone indices (4 uint8)
# 130-159: Padding (30)
# 160-199: Bone weights (4 uint10)
# 200-217: Padding (18)
# 218-247: Normal (3 int10)
# 248-359: Padding (112)

print("=== Testing complete layout ===")
for v in range(20):
    reader.bit_pos = v * stride

    # Position (3 half)
    x = reader.read_half(); y = reader.read_half(); z = reader.read_half()

    # Tangent (3 int10) at bit 48
    reader.bit_pos = v * stride + 48
    tx = reader.read_int10(); ty = reader.read_int10(); tz = reader.read_int10()
    tlen = (tx*tx + ty*ty + tz*tz)**0.5

    # UV (2 uint10) at bit 78
    reader.bit_pos = v * stride + 78
    u = reader.read_uint10(); v_coord = reader.read_uint10()

    # Bone indices (4 uint8) at bit 98
    reader.bit_pos = v * stride + 98
    b0 = reader.read_uint8(); b1 = reader.read_uint8(); b2 = reader.read_uint8(); b3 = reader.read_uint8()

    # Bone weights (4 uint10) at bit 160
    reader.bit_pos = v * stride + 160
    w0 = reader.read_uint10(); w1 = reader.read_uint10(); w2 = reader.read_uint10(); w3 = reader.read_uint10()
    wsum = w0 + w1 + w2 + w3

    # Normal (3 int10) at bit 218
    reader.bit_pos = v * stride + 218
    nx = reader.read_int10(); ny = reader.read_int10(); nz = reader.read_int10()
    nlen = (nx*nx + ny*ny + nz*nz)**0.5

    print(f'  Vert {v:2d}: pos=({x:8.2f},{y:8.2f},{z:8.2f}) '
          f't=({tx:6.3f},{ty:6.3f},{tz:6.3f}) len={tlen:.3f} '
          f'uv=({u:.3f},{v_coord:.3f}) '
          f'bones=({b0:3d},{b1:3d},{b2:3d},{b3:3d}) '
          f'w=({w0:.3f},{w1:.3f},{w2:.3f},{w3:.3f}) sum={wsum:.3f} '
          f'n=({nx:6.3f},{ny:6.3f},{nz:6.3f}) len={nlen:.3f}')

# Also check if tangent is 4-component (int10 x4) at bit 48
print("\n=== Testing tangent as 4-component int10 ===")
for v in range(10):
    reader.bit_pos = v * stride + 48
    tx = reader.read_int10(); ty = reader.read_int10(); tz = reader.read_int10(); tw = reader.read_int10()
    tlen = (tx*tx + ty*ty + tz*tz)**0.5
    print(f'  Vert {v}: tangent=({tx:6.3f},{ty:6.3f},{tz:6.3f},{tw:6.3f}) len={tlen:.3f}')

# Check UV at different offsets
print("\n=== Testing UV at different offsets ===")
for v in [0, 1, 2, 5, 10]:
    for offset in [78, 88, 98, 108, 118, 128, 138]:
        reader.bit_pos = v * stride + offset
        u = reader.read_uint10(); v_coord = reader.read_uint10()
        if 0 <= u <= 1.5 and 0 <= v_coord <= 1.5:
            print(f'  Vert {v}, offset {offset}: UV=({u:.3f},{v_coord:.3f})')

# Check bone indices at different offsets
print("\n=== Testing bone indices at different offsets ===")
for v in [0, 1, 2, 5, 10]:
    for offset in [98, 108, 118, 128, 138, 148, 158]:
        reader.bit_pos = v * stride + offset
        b0 = reader.read_uint8(); b1 = reader.read_uint8(); b2 = reader.read_uint8(); b3 = reader.read_uint8()
        # Check if reasonable bone indices (0-255, typically < 100 for mobile)
        if all(b < 200 for b in [b0, b1, b2, b3]):
            print(f'  Vert {v}, offset {offset}: bones=({b0},{b1},{b2},{b3})')

# Test bone weights with different encodings
print("\n=== Testing bone weights as uint8/255 ===")
for v in range(20):
    reader.bit_pos = v * stride + 160
    w0 = reader.read_bits(8) / 255.0
    w1 = reader.read_bits(8) / 255.0
    w2 = reader.read_bits(8) / 255.0
    w3 = reader.read_bits(8) / 255.0
    wsum = w0 + w1 + w2 + w3
    reader.bit_pos = v * stride + 218
    nx = reader.read_int10(); ny = reader.read_int10(); nz = reader.read_int10()
    nlen = (nx*nx + ny*ny + nz*nz)**0.5
    print(f'  Vert {v:2d}: w=({w0:.3f},{w1:.3f},{w2:.3f},{w3:.3f}) sum={wsum:.3f} n=({nx:6.3f},{ny:6.3f},{nz:6.3f}) len={nlen:.3f}')

# Test bone weights at bit 152 (4*uint8 = 32 bits before normal)
print("\n=== Testing bone weights at bit 152 (uint8) ===")
for v in range(20):
    reader.bit_pos = v * stride + 152
    w0 = reader.read_bits(8) / 255.0
    w1 = reader.read_bits(8) / 255.0
    w2 = reader.read_bits(8) / 255.0
    w3 = reader.read_bits(8) / 255.0
    wsum = w0 + w1 + w2 + w3
    reader.bit_pos = v * stride + 218
    nx = reader.read_int10(); ny = reader.read_int10(); nz = reader.read_int10()
    nlen = (nx*nx + ny*ny + nz*nz)**0.5
    print(f'  Vert {v:2d}: w=({w0:.3f},{w1:.3f},{w2:.3f},{w3:.3f}) sum={wsum:.3f} n=({nx:6.3f},{ny:6.3f},{nz:6.3f}) len={nlen:.3f}')

# Test normal at different offsets with int10/511
print("\n=== Testing normal at different offsets ===")
for v in [0, 1, 5, 6, 7, 10, 11, 12, 14]:
    for offset in [200, 208, 210, 212, 214, 216, 218, 220, 228, 238]:
        reader.bit_pos = v * stride + offset
        nx = reader.read_int10(); ny = reader.read_int10(); nz = reader.read_int10()
        nlen = (nx*nx + ny*ny + nz*nz)**0.5
        if 0.95 < nlen < 1.05:
            print(f'  Vert {v}, offset {offset}: n=({nx:6.3f},{ny:6.3f},{nz:6.3f}) len={nlen:.3f} *** GOOD ***')

# Check vertices with non-trivial positions
print("\n=== Vertices with significant positions ===")
for v in range(min(1000, vert_count)):
    reader.bit_pos = v * stride
    x = reader.read_half(); y = reader.read_half(); z = reader.read_half()
    if abs(x) > 1.0 or abs(y) > 1.0 or abs(z) > 1.0:
        reader.bit_pos = v * stride + 78
        u = reader.read_uint10(); v_coord = reader.read_uint10()
        reader.bit_pos = v * stride + 98
        b0 = reader.read_uint8(); b1 = reader.read_uint8(); b2 = reader.read_uint8(); b3 = reader.read_uint8()
        reader.bit_pos = v * stride + 160
        w0 = reader.read_uint10(); w1 = reader.read_uint10(); w2 = reader.read_uint10(); w3 = reader.read_uint10()
        wsum = w0 + w1 + w2 + w3
        reader.bit_pos = v * stride + 218
        nx = reader.read_int10(); ny = reader.read_int10(); nz = reader.read_int10()
        nlen = (nx*nx + ny*ny + nz*nz)**0.5
        print(f'  Vert {v}: pos=({x:8.2f},{y:8.2f},{z:8.2f}) uv=({u:.3f},{v_coord:.3f}) bones=({b0},{b1},{b2},{b3}) wsum={wsum:.3f} nlen={nlen:.3f}')
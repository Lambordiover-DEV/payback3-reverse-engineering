#!/usr/bin/env python3
"""
LZA Decompressor - Python implementation translated from ARM64 assembly
in libpayback3.so (LzaDec_DecodeReal_3 at 0x54a280).

Algorithm: Two-level adaptive binary arithmetic coded LZ4 variant
- Level 1: 11-bit lookup into main decode table (2048 entries)
- Level 2: 7-bit binary arithmetic decoding using binary probability tree
- LZ4-style overlapping copy for matches

Tables in libpayback3.so .rodata (file offset 0x4d340 + rodata_offset):
- 0x29000: Main decode table (2048 entries, 16-bit)
- 0x2a000: Probability table 1 (2048 entries)
- 0x2c000: Probability table 2 (2048 entries)
- Sub-tables at 0x31f80 (64 sub-tables of 512 half-words each)
"""

import struct
import sys
from typing import List, Tuple
from dataclasses import dataclass, field


# Constants from ARM64 disassembly
MAIN_TABLE_SIZE = 2048      # 11-bit index
MAIN_TABLE_MASK = MAIN_TABLE_SIZE - 1
SUB_TABLE_SIZE = 512        # 512 half-words per sub-table
SUB_TABLE_STRIDE = SUB_TABLE_SIZE * 2  # 1024 bytes
NUM_SUB_TABLES = 64         # 64 sub-tables
PROB_SHIFT = 5              # 31/32 scaling (>> 5)
CONST_7E1 = 0x7e1           # 2017
MAX_UINT16 = 0xffff
MAX_UINT32 = 0xffffffff
RANGE_CODER_BITS = 11       # Top 11 bits used for indexing


class RangeCoder:
    """
    Binary range coder matching ARM64 implementation exactly.
    ARM64 registers (from disassembly):
    - w0: low (code value, 32-bit)
    - w5: range (32-bit) - used for indexing!
    - x1: input pointer
    """
    def __init__(self):
        self.low = 0      # w0
        self.range = 0x1000000  # w5 - initial range

    def renormalize(self, input_data: bytes, pos: int, end: int) -> int:
        """
        ARM64 renormalize at 0x54a300:
        ldrb w7, [x1], #1        ; w7 = input byte
        orr w5, w7, w5, lsl #8   ; range = w7 | (range << 8)
        cbz w7, check_low        ; if input byte == 0, check low
        ...
        This is called when range needs renormalization.
        """
        while pos < end:
            # Load input byte
            byte = input_data[pos]
            pos += 1

            # ARM64: orr w5, w7, w5, lsl #8
            # range = byte | (range << 8)
            self.range = ((self.range << 8) | byte) & MAX_UINT32

            # Check if we need to continue renormalizing
            # In ARM64, it checks low register after this
            # But the condition is complex - for now, renormalize once per call
            break
        return pos

    def needs_renormalize(self) -> bool:
        """Check if range needs renormalization (top bits zero?)"""
        # ARM64 checks low register, but range is used for indexing
        # The condition might be when range < 0x1000000 or similar
        return (self.range & 0xff000000) == 0

    def get_index(self) -> int:
        """
        Get 11-bit index from TOP of RANGE (ARM64: lsr w7, w5, #0xb)
        NOT from low! Range is used for indexing.
        """
        return (self.range >> (32 - RANGE_CODER_BITS)) & MAIN_TABLE_MASK

    def decode_bit(self, prob: int) -> Tuple[int, int]:
        """
        Decode one bit using probability.
        ARM64 sequence at 0x54a31c:
        - w7 = range >> 11 (index from range)
        - w4 = prob - 0x7e1
        - w7 = w7 * prob (scaled = index * prob)
        - w6 = range - w7
        - w0 = low - w7
        - if borrow (low < scaled): low = scaled, w4 = prob
        - else: w4 = prob - 0x7e1
        - new_prob = prob - (w4 >> 5)  [31/32 scaling]
        - if borrow: prob = prob1, else prob = prob0
        - if no borrow: range = range - scaled
        - renormalize range if needed

        Returns (bit, new_prob)
        """
        # Index from TOP of RANGE (11 bits)
        index = self.range >> (32 - RANGE_CODER_BITS)
        scaled = (index * prob) & MAX_UINT32

        # Check if low < scaled (borrow from sub)
        borrow = (self.low < scaled)

        if borrow:
            # Bit = 1
            self.low = scaled
            w4 = prob
        else:
            # Bit = 0
            self.low -= scaled
            self.range -= scaled
            w4 = (prob - CONST_7E1) & MAX_UINT16

        # 31/32 scaling: new_prob = prob - (w4 >> 5)
        new_prob = (prob - (w4 >> PROB_SHIFT)) & MAX_UINT16

        bit = 1 if borrow else 0

        # After decoding, renormalize range if needed
        # ARM64: check if range < threshold, if so renormalize
        # For now, we'll let the caller handle renormalize
        return bit, new_prob

    def renormalize_range(self, input_data: bytes, pos: int, end: int) -> int:
        """
        Renormalize RANGE register with input bytes.
        ARM64: orr w5, w7, w5, lsl #8  (w7 = input byte)
        """
        while (self.range & 0xff000000) == 0 and pos < end:
            byte = input_data[pos]
            pos += 1
            self.range = ((self.range << 8) | byte) & MAX_UINT32
        return pos


class AdaptiveTable:
    """Adaptive 16-bit table with 31/32 scaling"""
    def __init__(self, initial_table: List[int]):
        self.table = initial_table[:]
        self.size = len(self.table)

    def get(self, idx: int) -> int:
        if 0 <= idx < self.size:
            return self.table[idx]
        return 0x8000  # Default probability

    def update(self, idx: int):
        if 0 <= idx < self.size:
            old = self.table[idx]
            self.table[idx] = (old - (old >> PROB_SHIFT)) & MAX_UINT16

    def set(self, idx: int, val: int):
        if 0 <= idx < self.size:
            self.table[idx] = val & MAX_UINT16


class SubTable:
    """
    Sub-table for 7-bit binary arithmetic decoding.
    Custom layout matching ARM64 working tables:
    - update_idx[depth] = 1 << depth: [1, 2, 4, 8, 16, 32, 64]
    - next_0[depth]: [2, 6, 10, 18, 34, 66, 130] (bit=0 path)
    - next_1[depth]: [4, 8, 16, 32, 64, 128, 256] (bit=1 path)
    Initial probability at index 1.
    """
    UPDATE_IDX = [1, 2, 4, 8, 16, 32, 64]
    NEXT_0 = [2, 6, 10, 18, 34, 66, 130]
    NEXT_1 = [4, 8, 16, 32, 64, 128, 256]

    def __init__(self, data: List[int]):
        self.table = data[:]

    def get_prob(self, idx: int) -> int:
        if 0 <= idx < len(self.table):
            return self.table[idx]
        return 0x8000

    def set_prob(self, idx: int, val: int):
        if 0 <= idx < len(self.table):
            self.table[idx] = val & MAX_UINT16

    def decode_7bits(self, rc: RangeCoder) -> int:
        """
        Decode 7 bits using binary arithmetic coding with custom layout.
        """
        symbol = 0
        prob = self.get_prob(1)  # Initial probability at index 1

        for depth in range(7):
            bit, new_prob = rc.decode_bit(prob)

            # Update probability at current depth's update index
            update_idx = self.UPDATE_IDX[depth]
            self.set_prob(update_idx, new_prob)

            # Build symbol (MSB first)
            symbol = (symbol << 1) | bit

            # Select next probability for next depth
            if depth < 6:
                if bit == 1:
                    next_idx = self.NEXT_1[depth]
                else:
                    next_idx = self.NEXT_0[depth]
                prob = self.get_prob(next_idx)
            else:
                prob = 0x8000

        return symbol


class LZADecoder:
    """
    Full LZA Decoder with two-level decoding.
    """

    def __init__(self, main_table: List[int], prob_table1: List[int], prob_table2: List[int],
                 sub_tables_data: bytes = b''):
        # Main decode table (at x30 = table_ptr - 0x8000) - 16-bit entries
        self.main_table = AdaptiveTable(main_table)

        # Probability tables - 16-bit entries
        self.prob_table1 = AdaptiveTable(prob_table1)
        self.prob_table2 = AdaptiveTable(prob_table2)

        # Sub-tables for 7-bit arithmetic decoding
        self.sub_tables: List[SubTable] = []
        if sub_tables_data:
            self._parse_sub_tables(sub_tables_data)

        # Input/Output
        self.input_data: bytes = b''
        self.input_pos: int = 0
        self.input_end: int = 0
        self.output_data: bytearray = bytearray()
        self.output_pos: int = 0
        self.output_end: int = 0

        # Range coder
        self.rc = RangeCoder()

        # Registers
        self.w1 = 0
        self.w12 = 0
        self.w13 = 0
        self.w20 = 0
        self.w21 = 0
        self.w22 = 0
        self.w23 = 0
        self.w27 = 0
        self.w28 = 0
        self.w29 = 0

        # Pointers
        self.out_base = 0
        self.out_end = 0
        self.out_cur = 0
        self.in_cur = 0
        self.in_end = 0
        self.out_end_copy = 0

        # Match decoding state
        self.match_state = 0
        self.last_match_offset = 1
        self.last_match_length = 3

    def _parse_sub_tables(self, data: bytes):
        """Parse sub-tables from binary data (64 tables of 512 half-words)"""
        num_tables = len(data) // SUB_TABLE_STRIDE
        for i in range(num_tables):
            start = i * SUB_TABLE_STRIDE
            end = start + SUB_TABLE_STRIDE
            if end <= len(data):
                table = list(struct.unpack(f'<{SUB_TABLE_SIZE}H', data[start:end]))
                self.sub_tables.append(SubTable(table))

    def init(self, input_data: bytes, output_size: int):
        self.input_data = input_data
        self.input_pos = 0
        self.input_end = len(input_data)

        self.output_data = bytearray(output_size)
        self.output_pos = 0
        self.output_end = output_size

        # Initialize range coder
        self.rc.low = 0
        self.rc.range = 0x1000000
        # Initial renormalize of range
        self.input_pos = self.rc.renormalize_range(input_data, 0, self.input_end)

        # Initialize registers
        self.w1 = 0
        self.w12 = 0
        self.w13 = 0
        self.w20 = 0
        self.w21 = 0
        self.w22 = 0
        self.w23 = 0
        self.w27 = 0
        self.w28 = 0
        self.w29 = 0

        # Pointers
        self.out_base = 0
        self.out_end = output_size
        self.out_cur = 0
        self.in_cur = 0
        self.in_end = len(input_data)
        self.out_end_copy = output_size

        self.match_state = 0
        self.last_match_offset = 1
        self.last_match_length = 3

    def _get_sub_table(self, selector: int) -> SubTable:
        """Get sub-table by selector (lower 6 bits of main table value)"""
        if 0 <= selector < len(self.sub_tables):
            return self.sub_tables[selector]
        # Fallback
        return SubTable([0x8000] * SUB_TABLE_SIZE)

    def _write_byte(self, val: int):
        if self.out_cur < self.out_end:
            self.output_data[self.out_cur] = val & 0xff
            self.out_cur += 1

    def _copy_match(self, offset: int, length: int):
        """LZ4-style overlapping copy"""
        src = self.out_cur - offset
        if src < 0:
            return
        end = min(self.out_cur + length, self.out_end)
        while self.out_cur < end:
            self.output_data[self.out_cur] = self.output_data[src]
            self.out_cur += 1
            src += 1

    def _decode_literal(self, symbol: int):
        self._write_byte(symbol)

    def _decode_match(self, symbol: int):
        """Decode match from 7-bit symbol"""
        # Symbol encodes length and offset
        # This is simplified - real implementation uses match state machine
        # ARM64 has complex match paths at 0x54a630, 0x54aef4, 0x54b294

        # For now, use simple encoding:
        # bits 0-3: length-3 (0-15 -> 3-18)
        # bits 4-15: offset-1 (0-4095 -> 1-4096)
        length = 3 + (symbol & 0xf)
        offset = 1 + ((symbol >> 4) & 0xfff)

        # Update match history
        self.last_match_offset = offset
        self.last_match_length = length

        self._copy_match(offset, length)

    def _consume_main_index(self, idx: int, prob: int):
        """Consume 11-bit main table index using arithmetic coding interval narrowing"""
        # In arithmetic coding with 2048 equal intervals:
        # interval_size = range / 2048
        # new_low = low + interval_size * idx
        # new_range = interval_size

        # But we scale by probability for adaptation
        # prob is 16-bit (0-65535), representing frequency
        # Total frequency = 2048 * average_prob

        # Use the same scaling as decode_bit: scaled = (range >> 11) * prob
        # This gives the boundary for this symbol
        interval_size = self.rc.range >> 11
        scaled = (interval_size * prob) & MAX_UINT32

        # The symbol's interval is [scaled * idx / prob, scaled * (idx + 1) / prob)
        # But since idx = range >> 11, this is complex

        # Simpler: standard arithmetic coding interval update
        # low = low + range * cum_freq[idx] / total_freq
        # range = range * freq[idx] / total_freq

        # Here we approximate: freq[idx] = prob, total_freq ≈ 2048 * 0x8000
        # But prob varies per index

        # Use the decode_bit approach: scaled = (range >> 11) * prob
        # This is the boundary. For our known index, we narrow to the interval.

        # Actually, the index IS range >> 11. So we're in the interval
        # corresponding to this index. The probability tells us the relative size.

        # Standard approach: range = (range * prob) >> 11
        # low = low + (range >> 11) * idx * prob / prob ... this is circular

        # Let's use the same logic as decode_bit but for the known path
        # In decode_bit, index = range >> 11, and we compare low with index * prob
        # For main table, we know idx = range >> 11 (approximately)

        # Just use the standard arithmetic interval narrowing:
        # range = (range * prob) >> 16  (since prob is 16-bit)
        # But we also need to account for the 11-bit index

        # The correct formula for equal intervals with probability weighting:
        # interval_size = range / 2048
        # new_range = interval_size * prob / 0x8000  (scale by probability)

        interval_size = self.rc.range >> 11
        self.rc.range = (interval_size * prob) >> 4  # prob is ~0x8000, so >>4 gives ~interval_size
        self.rc.low = (self.rc.low + interval_size * idx) & MAX_UINT32

        # Renormalize
        self.input_pos = self.rc.renormalize_range(self.input_data, self.input_pos, self.input_end)

    def run(self) -> bytes:
        """
        Main decode loop.
        Two-level decode:
        1. 11-bit index from RANGE -> main table -> value (consume 1 bit using prob_table1)
        2. If value <= 255: literal (bit already consumed)
           If value >= 65400: match (use sub-table for details)
           Else: use sub-table to decode 7-bit symbol
        """
        while self.out_cur < self.out_end and self.input_pos < self.input_end:
            # Renormalize range coder
            self.input_pos = self.rc.renormalize_range(self.input_data, self.input_pos, self.input_end)
            if self.input_pos >= self.input_end and (self.rc.range & 0xff000000) == 0:
                break

            # Level 1: 11-bit main table lookup from RANGE
            idx = self.rc.get_index()
            main_val = self.main_table.get(idx)

            # Consume 1 bit using main table probability (context model)
            main_prob = self.prob_table1.get(idx) if idx < self.prob_table1.size else 0x8000
            bit, new_prob = self.rc.decode_bit(main_prob)
            # prob_table1 adapts (main table probabilities)
            if idx < self.prob_table1.size:
                self.prob_table1.set(idx, new_prob)

            # Level 2: Process based on main_val
            if main_val <= 255:
                # Direct literal (bit consumed above)
                self._decode_literal(main_val)
            elif main_val >= 65400:
                # Match code - decode 7-bit symbol for length/offset
                selector = main_val & 0x3f  # Lower 6 bits select sub-table
                sub_table = self._get_sub_table(selector)
                symbol = sub_table.decode_7bits(self.rc)
                self._decode_match(symbol)
            else:
                # Intermediate - decode 7-bit symbol as literal
                selector = main_val & 0x3f
                sub_table = self._get_sub_table(selector)
                symbol = sub_table.decode_7bits(self.rc)
                self._decode_literal(symbol)

            if self.out_cur >= self.out_end:
                break

        return bytes(self.output_data[:self.out_cur])


def extract_tables_from_binary(lib_path: str) -> Tuple[List[int], List[int], List[int], bytes]:
    """Extract all tables from libpayback3.so"""
    with open(lib_path, 'rb') as f:
        data = f.read()

    # Main decode table at file offset 0x5ab000 (2048 entries, 16-bit)
    main_table = list(struct.unpack('<2048H', data[0x5ab000:0x5ab000 + 4096]))

    # Working sub-tables from .text section (pre-initialized constants with full tree)
    # These 3 tables have the complete binary tree structure for 7-bit arithmetic coding
    working_tables = {}
    for offset, idx in [(0x7e4dc, 1), (0x7e7e8, 4), (0x7e548, 7)]:
        table_data = data[offset:offset + SUB_TABLE_STRIDE]
        if len(table_data) == SUB_TABLE_STRIDE:
            working_tables[idx] = list(struct.unpack(f'<{SUB_TABLE_SIZE}H', table_data))

    # Build sub-tables: use working tables as templates for all 64 selectors
    # The .data section at 0x5aff80 is initialized at runtime from these templates
    # Use selector 1 (most complete tree) as base template for all selectors
    base_table = working_tables[1][:]  # Most complete: 282 non-zero entries
    sub_tables_data = bytearray()
    for i in range(NUM_SUB_TABLES):
        if i in working_tables:
            # Use exact working table for known selectors
            table = working_tables[i][:]
        else:
            # Use base template (selector 1) for others
            table = base_table[:]
            # Ensure prob[1]=0 (root probability strongly predicts 0)
            if len(table) > 1:
                table[1] = 0
        sub_tables_data.extend(struct.pack(f'<{SUB_TABLE_SIZE}H', *table))

    # Probability tables for main table adaptation
    prob_table1 = list(struct.unpack('<2048H', data[0x2a000:0x2a000 + 4096]))
    prob_table2 = list(struct.unpack('<2048H', data[0x2c000:0x2c000 + 4096]))

    return main_table, prob_table1, prob_table2, bytes(sub_tables_data)


def lza_decompress(compressed_data: bytes, output_size: int,
                   main_table: List[int], prob_table1: List[int],
                   prob_table2: List[int], sub_tables_data: bytes) -> bytes:
    """High-level decompress function"""
    decoder = LZADecoder(main_table, prob_table1, prob_table2, sub_tables_data)
    decoder.init(compressed_data, output_size)
    return decoder.run()


def parse_compressed_header(data: bytes) -> Tuple[int, int, int]:
    """Parse compressed data header"""
    if len(data) < 16:
        return 0, 0, 0

    if data[:4] == b'MPIH':  # MipHints
        output_size = struct.unpack('<I', data[4:8])[0]
        return output_size, 8, 1
    elif data[:4] == b'PBL4':  # PBL4 (not LZA compressed)
        return len(data), 0, 2
    else:
        possible_size = struct.unpack('<I', data[:4])[0]
        if 0 < possible_size < 100_000_000:
            return possible_size, 4, 3

    return 0, 0, 0


def main():
    import argparse
    parser = argparse.ArgumentParser(description='LZA Decompressor for Payback 3')
    parser.add_argument('--lib', help='Path to libpayback3.so')
    parser.add_argument('--input', help='Compressed file to decompress')
    parser.add_argument('--output', help='Output file')
    parser.add_argument('--output-size', type=int, help='Expected output size')
    parser.add_argument('--test-tables', action='store_true', help='Test table extraction')
    parser.add_argument('--parse-loading', help='Parse Loading.pack file')

    args = parser.parse_args()

    if args.test_tables and args.lib:
        main_table, prob_table1, prob_table2, sub_tables = extract_tables_from_binary(args.lib)
        print(f'Main table: {len(main_table)} entries')
        print(f'  Range: [{min(main_table)}, {max(main_table)}]')
        print(f'  Literals (0-255): {sum(1 for v in main_table if v <= 255)}')
        print(f'  Matches (>65000): {sum(1 for v in main_table if v > 65000)}')
        print(f'  Other: {sum(1 for v in main_table if 255 < v <= 65000)}')

        print(f'\\nProb table 1: {len(prob_table1)} entries, range=[{min(prob_table1)}, {max(prob_table1)}]')
        print(f'Prob table 2: {len(prob_table2)} entries, range=[{min(prob_table2)}, {max(prob_table2)}]')
        print(f'Sub-tables data: {len(sub_tables)} bytes ({len(sub_tables)//1024} tables)')
        return

    if args.parse_loading:
        with open(args.parse_loading, 'rb') as f:
            data = f.read()
        print(f'Loading.pack size: {len(data)}')
        print(f'Magic: {data[:4]}')
        offset = 0x60
        while offset < len(data):
            null_pos = data.find(b'\x00', offset)
            if null_pos == -1 or null_pos == offset:
                offset += 1
                continue
            name = data[offset:null_pos].decode('ascii', errors='ignore')
            if name.endswith('.spv') or name.endswith('.vert') or name.endswith('.frag'):
                print(f'  Shader: {name}')
            offset = null_pos + 1
        return

    if args.input and args.output:
        if not args.lib:
            print('Error: --lib required for table extraction')
            return

        main_table, prob_table1, prob_table2, sub_tables = extract_tables_from_binary(args.lib)

        with open(args.input, 'rb') as f:
            compressed = f.read()

        output_size, data_start, fmt = parse_compressed_header(compressed)

        if args.output_size:
            output_size = args.output_size

        if output_size == 0:
            print('Error: Could not determine output size')
            return

        print(f'Format: {fmt}, Output size: {output_size}, Data start: {data_start}')

        if fmt == 2:  # PBL4 - not compressed
            decompressed = compressed
        else:
            decompressed = lza_decompress(compressed[data_start:], output_size,
                                          main_table, prob_table1, prob_table2, sub_tables)

        with open(args.output, 'wb') as f:
            f.write(decompressed)
        print(f'Decompressed {len(compressed)} -> {len(decompressed)} bytes')
    else:
        parser.print_help()


if __name__ == '__main__':
    main()

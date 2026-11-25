"""验证帧协议：RLE 往返、最坏大小、坏包被拒、切条和变化区域。"""

import random
import struct
import unittest

from PIL import Image

from cue_proto import (ACK, MAX_PAYLOAD, MAX_RECT_PIXELS, NAK, Decoder, bands,
                       frame_packets, packet, rgb565, rle_decode, rle_encode, T_PING)
from cue_render import device_frame, render
from cue_state import VARIANTS
from scenarios import SCENARIOS, demo


def worst_case(n):
    return n * 2 + (n + 127) // 128


class RleTests(unittest.TestCase):
    def test_round_trip(self):
        rng = random.Random(7)
        cases = [[], [5], [5, 5], [1, 2, 3], [9] * 300, list(range(400)),
                 [rng.choice((0, 0xFFFF, 0x1234)) for _ in range(5000)],
                 [rng.randrange(65536) for _ in range(5000)]]
        for pixels in cases:
            with self.subTest(n=len(pixels)):
                encoded = rle_encode(pixels)
                self.assertEqual(rle_decode(encoded, len(pixels)), pixels)
                self.assertLessEqual(len(encoded), worst_case(len(pixels)))

    def test_flat_runs_compress(self):
        self.assertEqual(len(rle_encode([0] * 240 * 34)), 3 * 64)

    def test_wrong_count_rejected(self):
        with self.assertRaises(ValueError):
            rle_decode(rle_encode([1, 2, 3]), 4)


class PacketTests(unittest.TestCase):
    def test_bad_crc_and_garbage(self):
        decoder = Decoder(240, 240, mono=False)
        good = packet(T_PING)
        bad = bytearray(good)
        bad[-1] ^= 0xFF
        decoder.feed(b"noise\xC5" + bytes(bad) + good)
        self.assertEqual(decoder.events, [NAK, ACK])

    def test_bands_respect_limit(self):
        for box in ((0, 0, 240, 320), (3, 5, 9, 300), (0, 0, 1, 1)):
            parts = list(bands(box))
            self.assertEqual(sum((b[2] - b[0]) * (b[3] - b[1]) for b in parts),
                             (box[2] - box[0]) * (box[3] - box[1]))
            for left, top, right, bottom in parts:
                self.assertLessEqual((right - left) * (bottom - top), MAX_RECT_PIXELS)

    def test_worst_case_fits_payload(self):
        rng = random.Random(3)
        noise = Image.new("RGB", (240, 320))
        noise.putdata([(rng.randrange(256), rng.randrange(256), rng.randrange(256))
                       for _ in range(240 * 320)])
        packets = frame_packets(noise)
        for item in packets:
            self.assertLessEqual(len(item) - 11, MAX_PAYLOAD)
        decoder = Decoder(240, 320, mono=False)
        for item in packets:
            decoder.feed(item)
        self.assertEqual(decoder.events, [ACK] * len(packets))
        self.assertEqual(decoder.frame, rgb565(noise))


class FrameTests(unittest.TestCase):
    def play(self, variant, states):
        mono = variant["pixel_color"] is not None
        decoder = Decoder(variant["width"], variant["height"], mono)
        previous = None
        for seconds, state in states:
            frame = device_frame(render(state, variant, seconds), variant)
            for item in frame_packets(frame, previous):
                decoder.feed(item)
            previous = frame
            if mono:
                expected = [1 if value else 0 for value in frame.convert("L").tobytes()]
            else:
                expected = rgb565(frame)
            self.assertEqual(decoder.frame, expected)
        self.assertNotIn(NAK, decoder.events)
        return decoder

    def test_every_variant_through_demo(self):
        states = [(t / 2, demo(t / 2)) for t in range(0, 32, 3)]
        for key, variant in VARIANTS.items():
            with self.subTest(variant=key):
                self.play(variant, states)

    def test_unchanged_frame_sends_nothing(self):
        for key, variant in VARIANTS.items():
            frame = device_frame(render(SCENARIOS["working"], variant, 0), variant)
            self.assertEqual(frame_packets(frame, frame.copy()), [])

    def test_small_change_sends_small_rect(self):
        variant = VARIANTS["plus"]
        first = render(SCENARIOS["working"], variant, 0)
        second = first.copy()
        second.putpixel((100, 200), (255, 0, 0))
        (only,) = frame_packets(second, first)
        x, y, w, h = struct.unpack_from("<4H", only, 7)
        self.assertEqual((x, y, w, h), (100, 200, 1, 1))


if __name__ == "__main__":
    unittest.main(verbosity=2)

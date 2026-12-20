import os
import struct
import tempfile
import unittest

import numpy as np

from pycozmo import anim_encoder, anim_renderer
from pycozmo.audiokinetic.resolver import EventResolver


def base_params(parent: int) -> bytes:
    # Override parent FX, no effects, override attachment params, override bus ID, parent ID.
    return struct.pack("<BBBII", 0, 0, 0, 0, parent)


def sound(file_id: int, parent: int) -> bytes:
    # Vorbis plugin, embedded, source ID, media size, source bits.
    return struct.pack("<IBIIB", 0x00040001, 0, file_id, 4, 0) + base_params(parent)


def hirc_obj(obj_type: int, oid: int, data: bytes) -> bytes:
    return struct.pack("<BII", obj_type, len(data) + 4, oid) + data


def chunk(name: bytes, data: bytes) -> bytes:
    return name + struct.pack("<I", len(data)) + data


def make_bank() -> bytes:
    objs = [
        hirc_obj(5, 100, base_params(0) + b"\0" * 8),          # random container
        hirc_obj(2, 201, sound(11, 100)),
        hirc_obj(2, 202, sound(12, 100)),
        hirc_obj(3, 300, struct.pack("<BBIB", 3, 4, 100, 0)),  # play action on the container
        hirc_obj(4, 400, struct.pack("<II", 1, 300)),          # event
    ]
    didx = struct.pack("<III", 11, 0, 4) + struct.pack("<III", 12, 4, 4)
    return (chunk(b"BKHD", struct.pack("<II", 120, 1) + b"\0" * 8) + chunk(b"DIDX", didx) +
            chunk(b"DATA", b"aaaabbbb") + chunk(b"HIRC", struct.pack("<I", len(objs)) + b"".join(objs)))


class TestEventResolver(unittest.TestCase):

    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        with open(os.path.join(self.tmp.name, "Test.bnk"), "wb") as f:
            f.write(make_bank())
        self.resolver = EventResolver(self.tmp.name)

    def tearDown(self):
        self.tmp.cleanup()

    def test_resolve_container_children(self):
        options = self.resolver.resolve(400)
        self.assertEqual(sorted(opt[0].file_id for opt in options), [11, 12])
        data = {opt[0].file_id: opt[0].read() for opt in options}
        self.assertEqual(data, {11: b"aaaa", 12: b"bbbb"})

    def test_unknown_event(self):
        self.assertEqual(self.resolver.resolve(12345), [])
        # Not an event.
        self.assertEqual(self.resolver.resolve(100), [])

    def test_render_audio(self):
        clip = anim_encoder.AnimClip("test", [
            anim_encoder.AnimRobotAudio(trigger_time_ms=500, audio_event_ids=[400], probabilities=[1.0]),
            anim_encoder.AnimBackpackLights(trigger_time_ms=0, duration_ms=1000),
        ])

        def decode(data: bytes) -> tuple[np.ndarray, int]:
            return np.ones(100, dtype=np.float32), 1000

        track = anim_renderer.render_audio(clip, self.resolver, decode, sample_rate=1000)
        self.assertEqual(len(track), 1001)
        self.assertFalse(track[:500].any())
        self.assertTrue(track[500:600].all())
        self.assertFalse(track[600:].any())

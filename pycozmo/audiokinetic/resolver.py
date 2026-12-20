"""

Resolves AudioKinetic WWise event IDs, as used by animation audio keyframes, to the audio files they play.

Only what is needed to preview Cozmo animations is modelled: Play actions on sounds and on random/sequence,
switch and layer containers. Container children are found through each node's parent ID.

"""

from collections.abc import Iterator
from dataclasses import dataclass
import os
import pathlib
import shutil
import struct
import subprocess
import tempfile
import wave

import numpy as np


__all__ = [
    "AudioSource",
    "EventResolver",
    "find_vgmstream",
    "decode_wem",
]


# HIRC object types.
HIRC_SOUND = 2
HIRC_ACTION = 3
HIRC_EVENT = 4
HIRC_RANSEQ_CONTAINER = 5
HIRC_SWITCH_CONTAINER = 6
HIRC_ACTOR_MIXER = 7
HIRC_LAYER_CONTAINER = 9

ACTION_PLAY = 4

# Offset of NodeBaseParams in a sound object: plugin ID (4), stream type (1), source ID (4), media size (4),
# source bits (1).
SOUND_BASE_PARAMS_OFFSET = 14


@dataclass(frozen=True)
class AudioSource:
    """ A WEM file, either a file on disk or embedded in a SoundBank. """
    file_id: int
    path: str
    offset: int = 0
    length: int = -1

    def read(self) -> bytes:
        with open(self.path, "rb") as f:
            f.seek(self.offset)
            return f.read(self.length)


def _chunks(data: bytes) -> Iterator[tuple[bytes, int, int]]:
    pos = 0
    while pos + 8 <= len(data):
        name = data[pos:pos + 4]
        size = struct.unpack_from("<I", data, pos + 4)[0]
        yield name, pos + 8, size
        pos += 8 + size


def _parent_id(data: bytes, offset: int) -> int:
    """ DirectParentID from NodeBaseParams at offset. """
    num_fx = data[offset + 1]
    pos = offset + 3
    if num_fx:
        # FX bypass bits, then per effect: index (1), FX ID (4), is share set (1), is rendered (1).
        pos += 1 + 7 * num_fx
    # Skip override bus ID.
    return int(struct.unpack_from("<I", data, pos + 4)[0])


class EventResolver:
    """ Maps WWise event IDs to playback options. """

    def __init__(self, sound_dir: str | pathlib.Path) -> None:
        self.sound_dir = pathlib.Path(sound_dir)
        # Object ID -> (type, data).
        self.objs: dict[int, tuple[int, bytes]] = {}
        self.children: dict[int, list[int]] = {}
        self.sources: dict[int, AudioSource] = {}
        self._load()

    def _load(self) -> None:
        for fspec in sorted(self.sound_dir.rglob("*.wem")):
            file_id = int(fspec.stem) if fspec.stem.isdigit() else None
            if file_id is not None:
                self.sources[file_id] = AudioSource(file_id, str(fspec))
        for fspec in sorted(self.sound_dir.rglob("*.bnk")):
            self._load_bank(fspec)
        for oid, (obj_type, data) in self.objs.items():
            try:
                if obj_type == HIRC_SOUND:
                    parent = _parent_id(data, SOUND_BASE_PARAMS_OFFSET)
                elif obj_type in (HIRC_RANSEQ_CONTAINER, HIRC_SWITCH_CONTAINER, HIRC_ACTOR_MIXER,
                                  HIRC_LAYER_CONTAINER):
                    parent = _parent_id(data, 0)
                else:
                    continue
            except (IndexError, struct.error):
                continue
            if parent:
                self.children.setdefault(parent, []).append(oid)

    def _load_bank(self, fspec: pathlib.Path) -> None:
        data = fspec.read_bytes()
        data_offset = None
        index: list[tuple[int, int, int]] = []
        for name, pos, size in _chunks(data):
            if name == b"HIRC":
                num = struct.unpack_from("<I", data, pos)[0]
                p = pos + 4
                for _ in range(num):
                    obj_type, length, oid = struct.unpack_from("<BII", data, p)
                    self.objs[oid] = (obj_type, data[p + 9:p + 5 + length])
                    p += 5 + length
            elif name == b"DIDX":
                index = [struct.unpack_from("<III", data, pos + i) for i in range(0, size, 12)]
            elif name == b"DATA":
                data_offset = pos
        if data_offset is not None:
            for file_id, offset, length in index:
                # Prefer embedded copies only when there is no loose file.
                self.sources.setdefault(file_id, AudioSource(file_id, str(fspec), data_offset + offset, length))

    def _options(self, oid: int, depth: int = 0) -> list[list[AudioSource]]:
        """ Alternatives an object can play; each alternative is a list of sources played together. """
        if depth > 16 or oid not in self.objs:
            return []
        obj_type, data = self.objs[oid]
        if obj_type == HIRC_SOUND:
            file_id = struct.unpack_from("<I", data, 5)[0]
            source = self.sources.get(file_id)
            return [[source]] if source else []
        children = self.children.get(oid, [])
        if obj_type == HIRC_LAYER_CONTAINER:
            layered = [opts[0] for opts in (self._options(c, depth + 1) for c in children) if opts]
            return [[s for layer in layered for s in layer]] if layered else []
        if obj_type in (HIRC_RANSEQ_CONTAINER, HIRC_SWITCH_CONTAINER, HIRC_ACTOR_MIXER):
            return [opt for c in children for opt in self._options(c, depth + 1)]
        return []

    def resolve(self, event_id: int) -> list[list[AudioSource]]:
        """ Playback alternatives for an event ID (empty if unknown or not a play event). """
        obj = self.objs.get(event_id)
        if not obj or obj[0] != HIRC_EVENT:
            return []
        data = obj[1]
        num_actions = struct.unpack_from("<I", data, 0)[0]
        options: list[list[AudioSource]] = []
        for i in range(num_actions):
            action = self.objs.get(struct.unpack_from("<I", data, 4 + 4 * i)[0])
            if not action or action[0] != HIRC_ACTION:
                continue
            act_type, ref_id = action[1][1], struct.unpack_from("<I", action[1], 2)[0]
            if act_type == ACTION_PLAY:
                options.extend(self._options(ref_id))
        return options


def find_vgmstream() -> str | None:
    """ vgmstream-cli executable from PYCOZMO_VGMSTREAM or the PATH. """
    exe = os.environ.get("PYCOZMO_VGMSTREAM")
    if exe and os.path.exists(exe):
        return exe
    return shutil.which("vgmstream-cli")


def decode_wem(data: bytes, vgmstream: str) -> tuple[np.ndarray, int]:
    """ Decode WEM data with vgmstream-cli to mono float32 samples in [-1, 1] and the sample rate. """
    with tempfile.TemporaryDirectory() as tmp:
        src = os.path.join(tmp, "in.wem")
        dst = os.path.join(tmp, "out.wav")
        with open(src, "wb") as f:
            f.write(data)
        subprocess.run([vgmstream, "-o", dst, src], check=True, capture_output=True)
        with wave.open(dst, "rb") as w:
            rate = w.getframerate()
            channels = w.getnchannels()
            width = w.getsampwidth()
            raw = w.readframes(w.getnframes())
    if width != 2:
        raise ValueError(f"Unexpected sample width {width}.")
    samples = np.frombuffer(raw, dtype="<i2").astype(np.float32) / 32768.0
    if channels > 1:
        samples = samples.reshape(-1, channels).mean(axis=1)
    return samples, rate

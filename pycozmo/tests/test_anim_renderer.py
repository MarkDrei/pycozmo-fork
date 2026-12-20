import unittest

import numpy as np

from pycozmo import anim, anim_encoder, anim_renderer, procedural_face, protocol_encoder, robot


def face_kf(t: int, center_x: float = 0.0) -> anim_encoder.AnimProceduralFace:
    eye = list(procedural_face.ProceduralFace().params[5:24])
    return anim_encoder.AnimProceduralFace(trigger_time_ms=t, center_x=center_x, left_eye=eye, right_eye=eye)


class TestClipRenderer(unittest.TestCase):

    def test_duration_and_frames(self):
        clip = anim_encoder.AnimClip("test", [
            face_kf(0),
            anim_encoder.AnimHeadAngle(trigger_time_ms=500, duration_ms=500, angle_deg=40),
        ])
        renderer = anim_renderer.ClipRenderer(clip)
        self.assertEqual(renderer.duration_ms, 1000)
        self.assertEqual(renderer.num_frames, robot.FRAME_RATE + 1)
        states = list(renderer)
        self.assertEqual(len(states), renderer.num_frames)
        self.assertEqual(states[0].face.size, (128, 64))

    def test_face_interpolation(self):
        clip = anim_encoder.AnimClip("test", [face_kf(0, -20.0), face_kf(1000, 20.0)])
        mid = np.array(anim_renderer.ClipRenderer(clip).face_at(500))
        center = np.array(anim_renderer.render_face_params(anim_renderer._face_params(face_kf(0, 0.0))))
        self.assertTrue(np.array_equal(mid, center))
        # Without interpolation, the first keyframe is held.
        held = np.array(anim_renderer.ClipRenderer(clip, interpolate=False).face_at(500))
        self.assertFalse(np.array_equal(held, center))

    def test_head_and_lift_tracks(self):
        clip = anim_encoder.AnimClip("test", [
            anim_encoder.AnimHeadAngle(trigger_time_ms=0, duration_ms=1000, angle_deg=40),
            anim_encoder.AnimLiftHeight(trigger_time_ms=0, duration_ms=0, height_mm=0),
        ])
        renderer = anim_renderer.ClipRenderer(clip)
        self.assertAlmostEqual(renderer.state_at(500).head_angle_deg, 20.0)
        self.assertAlmostEqual(renderer.state_at(1000).head_angle_deg, 40.0)
        # Lift height is clamped to the physical range.
        self.assertAlmostEqual(renderer.state_at(100).lift_height_mm, robot.MIN_LIFT_HEIGHT.mm)

    def test_backpack_lights(self):
        red = anim_encoder.AnimLight(red=255)
        clip = anim_encoder.AnimClip("test", [
            anim_encoder.AnimBackpackLights(trigger_time_ms=100, duration_ms=200, middle=red),
        ])
        renderer = anim_renderer.ClipRenderer(clip)
        self.assertEqual(renderer.state_at(0).backpack[2], (0, 0, 0))
        self.assertEqual(renderer.state_at(200).backpack[2], (255, 0, 0))
        self.assertEqual(renderer.state_at(300).backpack[2], (0, 0, 0))

    def test_to_display_interlaces(self):
        face = anim_renderer.render_face_params(np.array(procedural_face.ProceduralFace().params))
        display = np.array(anim_renderer.to_display(face))
        self.assertFalse(display[1::2].any())
        self.assertTrue(display[::2].any())


class TestPreprocessedClip(unittest.TestCase):

    def test_frames_keep_timing(self):
        # Keyframes 33 ms apart must play on consecutive display frames.
        lights = [anim_encoder.AnimBackpackLights(trigger_time_ms=t, duration_ms=33) for t in (0, 33, 66, 100)]
        ppclip = anim.PreprocessedClip.from_anim_clip(anim_encoder.AnimClip("test", lights))
        frames = ppclip.frames()
        self.assertEqual(len(frames), 5)
        self.assertTrue(all(frames))

    def test_face_interpolation_frames(self):
        clip = anim_encoder.AnimClip("test", [face_kf(0, -20.0), face_kf(1000, 20.0)])
        images = [pkt for actions in anim.PreprocessedClip.from_anim_clip(clip).frames() for pkt in actions
                  if isinstance(pkt, protocol_encoder.DisplayImage)]
        self.assertGreater(len(images), 2)
        plain = anim.PreprocessedClip.from_anim_clip(clip, interpolate=False)
        images = [pkt for actions in plain.frames() for pkt in actions
                  if isinstance(pkt, protocol_encoder.DisplayImage)]
        self.assertEqual(len(images), 2)

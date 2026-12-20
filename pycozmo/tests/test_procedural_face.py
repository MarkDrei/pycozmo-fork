import unittest

from pycozmo import procedural_face


class TestProceduralFaceRender(unittest.TestCase):

    def test_negative_lid_bend_renders(self):
        params = list(procedural_face.ProceduralFace().params)
        # Left eye upper lid: y, angle, bend (offsets 5 + 13..15).
        params[5 + 13] = 0.3
        params[5 + 15] = -0.5
        im = procedural_face.ProceduralFace(params).render()
        self.assertEqual(im.size, (128, 64))

    def test_very_narrow_eye_renders(self):
        params = list(procedural_face.ProceduralFace().params)
        # Left eye scale_x (offset 5 + 2) close to zero.
        params[5 + 2] = 0.01
        im = procedural_face.ProceduralFace(params).render()
        self.assertEqual(im.size, (128, 64))

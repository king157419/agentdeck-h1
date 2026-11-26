"""氛围画面：每个场景在每块屏、每个状态下都能画，同一时刻结果一致，屏上不出现命令原文。"""

import re
import unittest
from unittest import mock

import cue_render
import cue_scenes
from cue_state import VARIANTS, Pending, Session, State
from scenarios import SCENARIOS

ALL_STATUS = State(tuple(Session(f"s{i}", agent, "标题", "proj", status, "Bash", "git push --force", 40)
                         for i, (agent, status) in enumerate(
    (("claude", "RUN"), ("codex", "ASK"), ("deepseek", "DONE"), ("other", "ERR"), ("claude", "IDLE"),
     ("codex", "RUN"), ("deepseek", "RUN")))), Pending("s1", "git push --force origin main", "HIGH", "Bash"))


class SceneTests(unittest.TestCase):
    def test_every_scene_variant_state(self):
        states = {**SCENARIOS, "all": ALL_STATUS}
        for key, variant in VARIANTS.items():
            for scene in cue_scenes.scenes_for(variant):
                for name, state in states.items():
                    for t in (0, 0.5, 1.75):
                        with self.subTest(variant=key, scene=scene, state=name, t=t):
                            overflows = []
                            frame = cue_render.render(state, variant, t, scene=scene, overflows=overflows)
                            self.assertEqual(frame.size, (variant["width"], variant["height"]))
                            self.assertEqual(overflows, [])
                            self.assertTrue(any(a != b for a, b in frame.convert("RGB").getextrema()))

    def test_deterministic_and_animated(self):
        for key in ("square", "mono", "nano", "holo"):
            variant = VARIANTS[key]
            a = cue_render.render(SCENARIOS["mixed"], variant, 1.25, scene=cue_scenes.DEFAULT_SCENE).tobytes()
            b = cue_render.render(SCENARIOS["mixed"], variant, 1.25, scene=cue_scenes.DEFAULT_SCENE).tobytes()
            self.assertEqual(a, b)
            c = cue_render.render(SCENARIOS["mixed"], variant, 1.5, scene=cue_scenes.DEFAULT_SCENE).tobytes()
            self.assertNotEqual(a, c)

    def test_color_screens_are_not_black(self):
        for key in ("square", "plus", "round"):
            frame = cue_render.render(SCENARIOS["mixed"], VARIANTS[key], 0, scene=cue_scenes.DEFAULT_SCENE).convert("L")
            self.assertGreater(frame.getpixel((120, 5)), 20)

    def test_scenes_never_show_raw_commands(self):
        drawn = []
        original = cue_render.Canvas.text

        def spy(canvas, value, *args, **kwargs):
            drawn.append(str(value))
            return original(canvas, value, *args, **kwargs)

        with mock.patch.object(cue_render.Canvas, "text", spy):
            for variant in VARIANTS.values():
                for scene in cue_scenes.scenes_for(variant):
                    for state in (*SCENARIOS.values(), ALL_STATUS):
                        cue_render.render(state, variant, 0, scene=scene)
        raw = {text for text in drawn if re.search(r"git|--force|pytest|\.exe|st7789|origin|Bash", text)}
        self.assertEqual(raw, set())
        self.assertTrue(any("想强制推送代码" in text for text in drawn))


if __name__ == "__main__":
    unittest.main(verbosity=2)

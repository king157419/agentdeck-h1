"""验证原生像素、布局边界、镜像和中枢适配。"""

import json
import math
import unittest

from PIL import Image, ImageOps

from cue_render import Canvas, device_frame, render
from cue_state import VARIANTS, Pending, Session, State, from_hub_state
from scenarios import DEMO_SECONDS, SCENARIOS, demo


class RenderTests(unittest.TestCase):
    def check_frame(self, state, variant, seconds):
        overflows = []
        frame = render(state, variant, seconds, overflows=overflows)
        mode = "1" if variant["pixel_color"] else "RGB"
        self.assertEqual(frame.size, (variant["width"], variant["height"]))
        self.assertEqual(frame.mode, mode)
        self.assertEqual(overflows, [])
        self.assertTrue(any(low != high for low, high in frame.convert("RGB").getextrema()))
        if mode == "1":
            self.assertEqual({value for _, value in frame.getcolors()}, {0, 255})
        if variant["shape"] == "round":
            for x, y in ((0, 0), (239, 0), (0, 239), (239, 239)):
                self.assertEqual(frame.getpixel((x, y)), (0, 0, 0))
        return frame

    def test_static_scenes(self):
        for key, variant in VARIANTS.items():
            for name, state in SCENARIOS.items():
                with self.subTest(variant=key, scene=name):
                    self.check_frame(state, variant, 0)

    def test_overflow_is_reported(self):
        overflows = []
        canvas = Canvas(VARIANTS["square"], "#000000", overflows)
        with self.assertLogs("cue_render", level="WARNING"):
            canvas.text("Cue", (4, 4, 45, 5), size=16)
        self.assertEqual(len(overflows), 1)

    def test_demo(self):
        times = (0, 2.25, 5, 5.5, 6, 9.2, 12.5, 14.75, DEMO_SECONDS)
        for key, variant in VARIANTS.items():
            for seconds in times:
                with self.subTest(variant=key, seconds=seconds):
                    self.check_frame(demo(seconds), variant, seconds)
        self.assertEqual(demo(DEMO_SECONDS), demo(0))

    def test_long_approval(self):
        state = State((Session("cx", "codex", "审批", "", "ASK"),),
                      Pending("cx", ("很长的命令 abcdefghijklmnopqrstuvwxyz " * 30).strip(), "LOW"))
        for key, variant in VARIANTS.items():
            with self.subTest(variant=key):
                self.check_frame(state, variant, 0)

    def test_high_risk_flashes(self):
        for key in ("square", "plus", "holo", "round"):
            with self.subTest(variant=key):
                variant = VARIANTS[key]
                state = SCENARIOS["approval"]
                self.assertNotEqual(render(state, variant, 0).tobytes(),
                                    render(state, variant, .5).tobytes())

    def test_transparent_screens_stay_dark(self):
        # 透明屏（glass 的不亮像素、holo 棱镜里的黑色）要大部分保持“透明”。
        times = [index * 0.5 for index in range(DEMO_SECONDS * 2)]
        for key in ("glass", "holo"):
            variant = VARIANTS[key]
            states = [(name, state, 0) for name, state in SCENARIOS.items()]
            states += [(f"demo@{t}", demo(t), t) for t in times]
            for name, state, seconds in states:
                with self.subTest(variant=key, scene=name):
                    frame = render(state, variant, seconds).convert("L")
                    lit = sum(1 for value in frame.tobytes() if value > 8)
                    self.assertLess(lit / (frame.width * frame.height), 0.35)

    def test_device_mirror(self):
        for key, variant in VARIANTS.items():
            with self.subTest(variant=key):
                frame = render(SCENARIOS["working"], variant, 0)
                expected = ImageOps.mirror(frame) if key == "holo" else frame
                self.assertEqual(device_frame(frame, variant).tobytes(), expected.tobytes())
                if key == "holo":
                    self.assertNotEqual(frame.tobytes(), expected.tobytes())
                    self.assertEqual(frame.getpixel((0, 0)), (0, 0, 0))

    def test_physical_dimensions(self):
        for key, variant in VARIANTS.items():
            with self.subTest(variant=key):
                # 可视区来自卖家尺寸图，标称尺寸（1.54 寸之类）是四舍五入的，差 0.05 寸以内算对得上。
                area = variant["active_area_mm"]
                actual = area["width"] if key == "round" else math.hypot(area["width"], area["height"])
                self.assertLess(abs(actual / 25.4 - variant["size_in"]), 0.05)
                self.assertAlmostEqual(area["width"] * variant["ppi"] / 25.4,
                                       variant["width"], delta=.01)


class HubAdapterTests(unittest.TestCase):
    def test_focus_activity_and_displayed_approval(self):
        payload = {
            "sessions": [
                {"agent": "cc", "session_id": "same", "slot": 1, "state": "tool",
                 "activity": "Edit auth.py", "cwd": r"D:\工作台\项目", "last_updated": 95},
                {"agent": "cx", "session_id": "same", "slot": 2, "state": "wait", "title": "发布"},
            ],
            "selected_slot": 2,
            "pending": [
                {"id": "r1", "agent": "cc", "session_id": "same", "risk": "low", "summary": "ls"},
                {"id": "r2", "agent": "cx", "session_id": "same", "risk": "high", "summary": "git push"},
            ],
            "displayed_request_id": "r2",
        }
        state = from_hub_state(json.dumps(payload), now=100)
        claude, codex = state.sessions
        self.assertEqual((claude.agent, claude.status, claude.project, claude.tool, claude.detail, claude.elapsed),
                         ("claude", "RUN", "项目", "Edit", "auth.py", 5))
        self.assertFalse(claude.focused)
        self.assertTrue(codex.focused)
        self.assertEqual(state.pending, Pending(codex.id, "git push", "HIGH"))
        self.assertNotEqual(claude.id, codex.id)

    def test_empty_hub(self):
        self.assertEqual(from_hub_state({"sessions": []}), State())


if __name__ == "__main__":
    unittest.main(verbosity=2)

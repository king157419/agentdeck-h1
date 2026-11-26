"""屏上只出现大致状态：hook 给的命令原文先在电脑上归类，再画到屏上。"""

import re
import unittest
from unittest import mock

import cue_render
from cue_brief import brief, brief_request, short_label
from cue_state import VARIANTS
from scenarios import SCENARIOS

CASES = [
    (("Bash", "git push --force origin main"), "强制推送代码"),
    (("Bash", "git push origin master"), "推送代码"),
    (("Bash", "cd /d/desk/hardware/h1 && git status --short"), "看改动"),
    (("Bash", r"git -C D:\desk\hardware\h1 revert 1493211"), "回退提交"),
    (("Bash", "git add -A && git commit -m 'fix'"), "提交代码"),
    (("Bash", "git reset --hard HEAD~1"), "丢弃改动"),
    (("PowerShell", r"D:\conda\miniconda3\python.exe -m pytest pc -q"), "跑测试"),
    (("Bash", "python mini/pc/test_render.py"), "跑测试"),
    (("PowerShell", r"& 'D:\desk\hardware\.pio-venv\Scripts\pio.exe' run -e square_sim"), "编译"),
    (("Bash", "pio run -e square -t upload"), "烧录固件"),
    (("Bash", "D:/conda/miniconda3/python.exe pc/upload.py"), "烧录固件"),
    (("Bash", "pip install -r requirements.txt"), "装依赖"),
    (("Bash", "uv pip install ezdxf"), "装依赖"),
    (("Bash", "npm run dev"), "启动服务"),
    (("Bash", "npx vitest run"), "跑测试"),
    (("Bash", "npm run build"), "编译"),
    (("PowerShell", "Remove-Item -Recurse -Force build"), "删除文件"),
    (("Bash", "rm -rf dist && npm run build"), "删除文件"),
    (("PowerShell", "Get-ChildItem -Recurse | Select-String foo"), "搜索文件"),
    (("Bash", "ls -la && cat README.md"), "看文件"),
    (("Bash", "curl -s https://pypi.org/pypi/x/json"), "访问网络"),
    (("Bash", 'bash -c "cd x && pytest -q"'), "跑测试"),
    (("PowerShell", r"powershell -NoProfile -File tools\deploy.ps1"), "运行脚本"),
    (("Bash", "blender -b -P render.py"), "跑 Blender"),
    (("Bash", "gh pr create --fill"), "开 PR"),
    (("Bash", "pio device monitor -b 115200"), "看串口"),
    (("Bash", "echo done"), "运行命令"),
    (("Bash", "some-unknown-tool --flag"), "运行命令"),
    (("exec_command", "cargo test"), "跑测试"),
    (("Edit", r"D:\work\cue\auth.py"), "改 auth.py"),
    (("Write", "/home/u/proj/src/app.tsx"), "改 app.tsx"),
    (("Edit", ""), "改代码"),
    (("apply_patch", "*** Update File: src/main.rs"), "改 main.rs"),
    (("Read", "mini/pc/focus.py"), "看 focus.py"),
    (("Grep", "def render"), "搜索文件"),
    (("WebSearch", "esp32 st7789 offset"), "查资料"),
    (("Task", "find all callers"), "派子任务"),
    (("TodoWrite", ""), "列计划"),
    (("mcp__blender__execute_blender_code", "import bpy"), "用 Blender"),
    (("mcp__1a59c906-04da__batch", ""), "调用工具"),
    (("Think", ""), "思考中"),
    (("", "思考中"), "思考中"),
    (("Mystery", "something long in english"), "处理中"),
]


class BriefTests(unittest.TestCase):
    def test_cases(self):
        for (tool, detail), expected in CASES:
            with self.subTest(tool=tool, detail=detail):
                self.assertEqual(brief(tool, detail), expected)

    def test_requests(self):
        self.assertEqual(brief_request("git push --force origin main"), "想强制推送代码")
        self.assertEqual(brief_request("rm -rf /tmp/x", "Bash"), "想删除文件")
        self.assertEqual(brief_request("src/app.py", "Edit"), "想改 app.py")

    def test_short_label(self):
        self.assertEqual(short_label("等你确认"), "等你确认")
        self.assertEqual(short_label("出错：API Error 529 overloaded"), "")
        self.assertEqual(short_label("waiting"), "")


class ScreenTests(unittest.TestCase):
    def test_screens_never_show_raw_commands(self):
        drawn = []
        original = cue_render.Canvas.text

        def spy(canvas, value, *args, **kwargs):
            drawn.append(str(value))
            return original(canvas, value, *args, **kwargs)

        with mock.patch.object(cue_render.Canvas, "text", spy):
            for variant in VARIANTS.values():
                for state in SCENARIOS.values():
                    cue_render.render(state, variant, 0, scene="panel")
        self.assertTrue(drawn)
        raw = sorted({text for text in drawn
                      if re.search(r"git push|--force|pytest|pio\.exe|st7789|\.exe|origin main", text)})
        self.assertEqual(raw, [])
        self.assertIn("想强制推送代码", drawn)
        self.assertIn("跑测试", drawn)


if __name__ == "__main__":
    unittest.main(verbosity=2)

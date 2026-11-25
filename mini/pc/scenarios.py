"""离线对照场景及循环演示。"""

from bisect import bisect_right

from cue_state import Pending, Session, State

DEMO_SECONDS = 16

SCENARIOS = {
    "idle": State(),
    "working": State((
        Session("cc", "claude", "修复登录流程", "cue", "RUN", "Edit", "auth.py", 24, True),
        Session("cx", "codex", "检查会话同步", "agentdeck", "RUN", "Think", "思考中", 12),
        Session("ds", "deepseek", "整理接口文档", "docs", "IDLE"),
    )),
    "approval": State((
        Session("cx", "codex", "发布主分支", "agentdeck", "ASK", "Shell", "等待批准", 8, True),
        Session("cc", "claude", "修复登录流程", "cue", "RUN", "Edit", "auth.py", 32),
    ), Pending("cx", "git push --force origin main", "HIGH")),
    "done_error": State((
        Session("cc", "claude", "登录流程已修复", "cue", "DONE", elapsed=36),
        Session("cx", "codex", "同步测试失败", "agentdeck", "ERR", detail="测试失败", elapsed=18, focused=True),
        Session("ds", "deepseek", "整理接口文档", "docs", "RUN", "Read", "api.md", 15),
    )),
    "busy": State((
        Session("cc1", "claude", "检查窗口跟随", "agentdeck", "RUN", "Read", "focus.py", 26),
        Session("cx1", "codex", "等待确认变更", "cue", "ASK", detail="等你确认", elapsed=10, focused=True),
        Session("ds1", "deepseek", "构建索引", "docs", "RUN", "Index", elapsed=51),
        Session("cc2", "claude", "整理测试报告", "checks", "DONE", elapsed=72),
        Session("cx2", "codex", "解析配置失败", "settings", "ERR", elapsed=9),
        Session("ds2", "deepseek", "生成接口示例", "api", "IDLE"),
        Session("ot1", "other", "读取运行日志", "logs", "RUN", "Read", elapsed=7),
    )),
    "long_title": State((
        Session("cc", "claude", "检查非常长的中文会话标题在不同尺寸的显示器上能否正确截断并且保持字形清晰",
                r"D:\工作台\正在维护的项目\跨设备同步流程的回归测试\这是一条很长的中文项目路径",
                "RUN", "Edit", "修订多语言文本在会话列表里的布局和省略规则", 121, True),
        Session("ds", "deepseek", "等待确认另一条特意写得很长的会话标题", "文档", "IDLE"),
    )),
}

_DEMO_STARTS = (0, 2, 5, 9, 12, 14)
_DEMO_SCENES = tuple(SCENARIOS.values())


def demo(seconds):
    """用秒数定位一帧，每十六秒循环。"""
    return _DEMO_SCENES[bisect_right(_DEMO_STARTS, seconds % DEMO_SECONDS) - 1]

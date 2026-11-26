"""把 agent 正在做的事压成一句大致状态，命令原文不上屏。

各家 harness 的 hook 给的是原始工具名和参数（命令全文、文件路径）。这里在电脑上按规则归类，
屏幕只拿到“跑测试”“改 auth.py”“想强制推送代码”这样的短句。规则是固定的，不调用模型，不联网。
"""

from pathlib import PureWindowsPath
import re

# 工具名（小写）→ 类别。Claude Code、Codex 和常见编辑器 agent 的叫法都收在这里。
TOOL_KINDS = {
    **dict.fromkeys(("bash", "powershell", "shell", "local_shell", "exec_command", "exec", "terminal",
                     "run_command", "run_terminal_cmd", "cmd", "command"), "shell"),
    **dict.fromkeys(("edit", "write", "multiedit", "notebookedit", "apply_patch", "str_replace_editor",
                     "str_replace_based_edit_tool", "create_file", "write_file", "edit_file", "replace"), "edit"),
    **dict.fromkeys(("read", "view", "read_file", "notebookread", "view_image", "open_file"), "read"),
    **dict.fromkeys(("grep", "glob", "ls", "search", "find", "list_dir", "list_directory", "codebase_search",
                     "file_search", "grep_search"), "search"),
    **dict.fromkeys(("webfetch", "websearch", "web_search", "fetch", "web_fetch", "browser"), "web"),
    **dict.fromkeys(("task", "agent", "spawn_agent", "subagent"), "agent"),
    **dict.fromkeys(("todowrite", "update_plan", "exitplanmode", "enterplanmode", "taskcreate",
                     "taskupdate", "plan"), "plan"),
    **dict.fromkeys(("askuserquestion", "ask_user", "request_user_input"), "ask"),
    **dict.fromkeys(("think", "thinking", "reasoning"), "think"),
    **dict.fromkeys(("skill", "slashcommand"), "skill"),
}
KIND_WORDS = {"search": "搜索文件", "web": "查资料", "agent": "派子任务", "plan": "列计划",
              "ask": "有问题问你", "think": "思考中", "skill": "用技能"}
MCP_WORDS = {"blender": "用 Blender", "claude_browser": "操作浏览器", "claude-in-chrome": "操作浏览器",
             "chrome": "操作浏览器", "playwright": "操作浏览器", "puppeteer": "操作浏览器",
             "computer-use": "操作电脑", "github": "看 GitHub", "tavily-mcp": "查资料", "tavily": "查资料",
             "exa": "查资料", "context7": "查文档", "filesystem": "看文件"}

# 命令类别 → (优先级, 短句)。一条命令里有好几段时，取优先级最高的那段。
COMMAND_WORDS = {
    "force_push": (100, "强制推送代码"), "discard": (96, "丢弃改动"), "delete": (92, "删除文件"),
    "push": (88, "推送代码"), "flash": (84, "烧录固件"), "merge_pr": (82, "合并 PR"),
    "commit": (80, "提交代码"), "open_pr": (78, "开 PR"), "merge": (76, "合并代码"),
    "revert": (74, "回退提交"), "test": (70, "跑测试"), "build": (66, "编译"),
    "install": (62, "装依赖"), "uninstall": (61, "卸载依赖"), "pull": (58, "拉取代码"),
    "branch": (54, "切分支"), "stash": (52, "暂存改动"), "ci": (50, "看 CI"),
    "github": (48, "用 GitHub"), "serve": (46, "启动服务"), "ssh": (45, "连远程机器"),
    "network": (44, "访问网络"), "blender": (42, "跑 Blender"), "docker": (41, "操作 Docker"),
    "kill": (40, "结束进程"), "launch": (38, "启动程序"), "script": (36, "运行脚本"),
    "organize": (30, "整理文件"), "monitor": (24, "看串口"), "git_view": (22, "看改动"),
    "search": (18, "搜索文件"),
    "look": (14, "看文件"), "run": (6, "运行命令"), "noop": (0, "运行命令"),
}
HEADS = {
    **dict.fromkeys(("pytest", "jest", "vitest", "mocha", "tox", "nox", "ctest"), "test"),
    **dict.fromkeys(("make", "cmake", "ninja", "msbuild", "tsc", "gradle", "gradlew", "mvn", "webpack",
                     "pyinstaller", "idf.py", "arduino-cli"), "build"),
    **dict.fromkeys(("esptool", "esptool.py", "mpremote", "ampy", "rshell", "upload.py"), "flash"),
    **dict.fromkeys(("rm", "rmdir", "del", "erase", "remove-item", "ri", "rd", "unlink", "shred"), "delete"),
    **dict.fromkeys(("cp", "copy", "copy-item", "xcopy", "robocopy", "mv", "move", "move-item", "ren",
                     "rename-item", "mkdir", "md", "new-item", "ni", "touch", "tar", "unzip", "7z",
                     "expand-archive", "compress-archive"), "organize"),
    **dict.fromkeys(("curl", "wget", "invoke-webrequest", "iwr", "invoke-restmethod", "irm"), "network"),
    **dict.fromkeys(("ssh", "scp", "rsync"), "ssh"),
    **dict.fromkeys(("start-process", "saps", "start", "invoke-item", "ii", "explorer"), "launch"),
    **dict.fromkeys(("stop-process", "kill", "taskkill", "pkill", "killall", "spps"), "kill"),
    **dict.fromkeys(("grep", "rg", "findstr", "select-string", "sls", "find", "fd", "where", "ag", "ack",
                     "which", "get-command"), "search"),
    **dict.fromkeys(("ls", "dir", "get-childitem", "gci", "tree", "cat", "type", "get-content", "gc", "head",
                     "tail", "less", "more", "wc", "sed", "awk", "stat", "test-path", "get-item", "du", "jq",
                     "file", "measure-object", "get-filehash", "format-hex", "xxd", "od"), "look"),
    **dict.fromkeys(("echo", "write-output", "write-host", "printf", "sleep", "start-sleep", "clear", "cls",
                     "true", "exit", "pwd", "get-location", "cd", "set-location", "pushd", "popd", "chdir",
                     "export", "set", "source", "conda", "activate", "deactivate"), "noop"),
    **dict.fromkeys(("docker", "docker-compose", "podman", "kubectl", "helm"), "docker"),
    "blender": "blender",
}
PREFIXES = {"sudo", "time", "env", "npx", "pnpx", "bunx", "call", "&", ".", "nohup", "exec", "command"}
SHELLS = {"powershell", "pwsh", "cmd", "bash", "sh", "zsh", "wsl"}
SCRIPT_EXT = (".py", ".js", ".mjs", ".cjs", ".ts", ".rb", ".pl", ".sh", ".ps1", ".bat", ".cmd", ".lua")
CJK = re.compile(r"[㐀-鿿]")
FILE = re.compile(r"[^\s\"'<>|*?]+\.[A-Za-z0-9]{1,8}")


def brief(tool, detail=""):
    """一个工具调用的大致状态，例如 ("Bash", "pytest -q") → "跑测试"。"""
    name = str(tool or "").strip()
    key = name.lower()
    detail = " ".join(str(detail or "").split())
    if key.startswith("mcp__"):
        server = key.split("__")[1]
        return MCP_WORDS.get(server, "调用工具")
    kind = TOOL_KINDS.get(key)
    if kind == "shell":
        return command_brief(detail)
    if kind == "edit":
        return _with_file("改", detail, "改代码")
    if kind == "read":
        return _with_file("看", detail, "看代码")
    if kind:
        return KIND_WORDS[kind]
    if not key and detail and not CJK.search(detail):
        return command_brief(detail)
    if CJK.search(detail) and len(detail) <= 10:
        return detail
    return "处理中"


def brief_request(command, tool=""):
    """一条待批准请求的大致内容，例如 "git push --force" → "想强制推送代码"。"""
    return "想" + brief(tool or "Bash", command)


def short_label(text, limit=8):
    """中枢给的中文短标签（"等你确认""测试失败"）能直接上屏；长的或英文的不用。"""
    text = " ".join(str(text or "").split())
    return text if text and len(text) <= limit and CJK.search(text) else ""


def _with_file(verb, detail, fallback):
    match = None
    for match in FILE.finditer(detail):
        pass
    if not match:
        return fallback
    return f"{verb} {PureWindowsPath(match.group(0)).name}"


def command_brief(command):
    return COMMAND_WORDS[_classify(command)][1]


def _classify(command):
    best = "noop"
    for segment in re.split(r"&&|\|\||[;|\n]", command or ""):
        category = _segment(_tokens(segment))
        if COMMAND_WORDS[category][0] > COMMAND_WORDS[best][0]:
            best = category
    return best


def _tokens(segment):
    return [token.strip("\"'") for token in re.findall(r'"[^"]*"|\'[^\']*\'|\S+', segment.strip())]


def _head(token):
    name = PureWindowsPath(token).name.lower()
    for ext in (".exe", ".cmd", ".bat", ".com"):
        if name.endswith(ext) and name != ext:
            name = name[: -len(ext)]
    return re.sub(r"^(python|pip)\d+(\.\d+)*$", r"\1", name)


def _segment(tokens):
    while tokens and (tokens[0].lower() in PREFIXES or re.match(r"^\$env:|^[A-Za-z_]\w*=", tokens[0])):
        tokens = tokens[1:]
    if not tokens:
        return "noop"
    head, args = _head(tokens[0]), tokens[1:]
    low = [arg.lower() for arg in args]
    if head in SHELLS:
        inner = [arg for arg in args if arg.lower() not in ("-c", "/c", "-command", "-noprofile", "-nologo",
                                                             "-executionpolicy", "bypass", "-file", "/k")]
        return _classify(" ".join(inner)) if inner else "run"
    if head == "git":
        return _git(args)
    if head == "gh":
        if low[:2] == ["pr", "create"]:
            return "open_pr"
        if low[:2] == ["pr", "merge"]:
            return "merge_pr"
        return "ci" if low[:1] == ["run"] or low[:2] == ["pr", "checks"] else "github"
    if head in ("python", "py", "pythonw", "uv", "uvx") and "-m" in low:
        module = low[low.index("-m") + 1] if low.index("-m") + 1 < len(low) else ""
        if module in ("pytest", "unittest"):
            return "test"
        if module == "pip":
            return _installer(low[low.index("-m") + 2:])
        if module in ("http.server", "uvicorn", "flask"):
            return "serve"
        if module == "platformio":
            return _pio(low[low.index("-m") + 2:])
        return "script"
    if head in ("python", "py", "pythonw", "node", "deno", "ruby", "perl", "lua", "ts-node", "tsx"):
        script = next((PureWindowsPath(arg).name.lower() for arg in args if arg.lower().endswith(SCRIPT_EXT)), "")
        return _script(script) if script else "script"
    if head in ("npm", "pnpm", "yarn", "bun"):
        return _package_runner(low)
    if head in ("pio", "platformio"):
        return _pio(low)
    if head in ("cargo", "go", "dotnet", "swift"):
        sub = next((arg for arg in low if not arg.startswith("-")), "")
        return {"test": "test", "build": "build", "run": "script", "install": "install",
                "add": "install", "get": "install"}.get(sub, "run")
    if head in ("pip", "conda", "mamba", "winget", "choco", "scoop", "brew", "apt", "apt-get", "uv"):
        return _installer(low)
    if head in HEADS:
        return HEADS[head]
    if head.endswith(SCRIPT_EXT):
        return _script(head)
    return "run"


def _git(args):
    low, sub, skip = [arg.lower() for arg in args], "", False
    for arg in low:
        if skip:
            skip = False
        elif arg in ("-c", "--git-dir", "--work-tree"):
            skip = True
        elif not arg.startswith("-"):
            sub = arg
            break
    if sub == "push":
        return "force_push" if any(a in ("-f", "--force") or a.startswith("--force") for a in low) else "push"
    if sub == "reset":
        return "discard" if "--hard" in low else "stash"
    if sub in ("clean", "restore") or (sub == "checkout" and "--" in low):
        return "discard"
    table = {"commit": "commit", "merge": "merge", "rebase": "merge", "cherry-pick": "merge",
             "revert": "revert", "pull": "pull", "fetch": "pull", "clone": "pull", "checkout": "branch",
             "switch": "branch", "stash": "stash", "add": "stash", "rm": "delete", "tag": "commit",
             "status": "git_view", "diff": "git_view", "log": "git_view", "show": "git_view",
             "blame": "git_view", "branch": "git_view", "remote": "git_view", "grep": "search"}
    return table.get(sub, "git_view")


def _installer(low):
    sub = next((arg for arg in low if not arg.startswith("-")), "")
    if sub == "pip":
        return _installer(low[low.index("pip") + 1:])
    if sub in ("install", "add", "i", "sync", "update", "upgrade", "create", "env"):
        return "install"
    if sub in ("uninstall", "remove", "rm"):
        return "uninstall"
    if sub in ("activate", "deactivate", "run"):
        return "noop" if sub != "run" else "script"
    return "look" if sub in ("list", "show", "info", "search") else "run"


def _package_runner(low):
    sub = next((arg for arg in low if not arg.startswith("-")), "")
    if sub in ("install", "i", "ci", "add"):
        return "install"
    if sub in ("uninstall", "remove", "rm"):
        return "uninstall"
    if sub in ("test", "t"):
        return "test"
    target = low[low.index(sub) + 1] if sub == "run" and low.index(sub) + 1 < len(low) else sub
    if "test" in target:
        return "test"
    if "build" in target:
        return "build"
    if target in ("dev", "start", "serve", "preview"):
        return "serve"
    return "script"


def _pio(low):
    if any(arg in ("upload", "uploadfs") for arg in low):
        return "flash"
    sub = next((arg for arg in low if not arg.startswith("-")), "")
    return {"run": "build", "test": "test", "pkg": "install", "lib": "install", "device": "monitor",
            "ci": "build"}.get(sub, "run")


def _script(name):
    stem = name.rsplit(".", 1)[0]
    if stem.startswith("test_") or stem.endswith("_test") or stem in ("tests", "test"):
        return "test"
    if "upload" in stem or "flash" in stem:
        return "flash"
    if "serve" in stem:
        return "serve"
    return "script"

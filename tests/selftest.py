#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
tests/selftest.py —— 不联网、不花钱的回归测试

在临时目录里把四个脚本各拷一份，跑完整流程：
    生成 45 个演示文件 → 离线 agent 整理 → 外部复核数字 → 清空
顺带测 chat.py 里那些纯函数（key.txt 解析、思考档位、PATH 拼装、配置合并）。

    python tests/selftest.py

任何一条挂了都返回非 0，可以直接挂到 CI 或提交前的检查里。
"""

import contextlib
import importlib.util
import io
import os
import shutil
import subprocess
import sys
import tempfile
import zipfile

if sys.platform == "win32":
    try:
        sys.stdout.reconfigure(encoding="utf-8")
    except Exception:
        pass

HERE = os.path.dirname(os.path.abspath(__file__))
PROJ = os.path.dirname(HERE)
PY = sys.executable

# 假 CLI：按 Pi 的 --mode json 格式吐一串事件，用来测渲染逻辑（不联网、不花钱）
# 工具返回特意做成 ls -la 的形状：前两行是 "total N" 和 "." / ".." 这类装饰行。
# 普通模式过去只打第一行，等于把 46 行观测藏成一行 "total 24"，
# 观众看到模型报文件名和字节数，会以为它在编。
LS_OUT = (
    "total 24\n"
    "drwxr-xr-x 1 a b 0 Dec  7 22:10 .\n"
    "drwxr-xr-x 1 a b 0 Dec  7 22:10 ..\n"
    "-rw-r--r-- 1 a b 3438 Dec  7 21:24 发票2024.pdf\n"
    "-rw-r--r-- 1 a b 12000 Dec  7 21:24 Setup_Chrome_v127.exe\n"
    "-rw-r--r-- 1 a b 0 Dec  7 21:24 ~$课件.docx\n"
    "-rw-r--r-- 1 a b 89000 Dec  7 21:24 备份_旧版.bak\n"
    "-rw-r--r-- 1 a b 340000 Dec  7 21:24 下载失败.tmp\n"
)

FAKE_EVENTS = r'''
import json

def emit(**kw):
    print(json.dumps(kw, ensure_ascii=False), flush=True)

emit(type="session", cwd=".")
print("noise: 启动自检已跳过", flush=True)

emit(type="message_update", assistantMessageEvent={"type": "thinking_start"})
emit(type="message_update",
     assistantMessageEvent={"type": "thinking_delta", "delta": "先数一遍文件。"})
emit(type="message_update", assistantMessageEvent={"type": "thinking_end"})

emit(type="tool_execution_start", toolName="bash",
     args={"command": "cd stage && find . -type f | wc -l"})
emit(type="tool_execution_end", isError=False, durationMs=878,
     result={"structuredContent": {"output": __LS__}})

emit(type="message_update", assistantMessageEvent={"type": "text_delta", "delta": "整理完成"})
emit(type="message_end", message={"role": "assistant",
     "content": [{"type": "text", "text": "整理完成"}]})
'''

FAILS = []
COUNT = [0]


def check(name, cond, detail=""):
    COUNT[0] += 1
    mark = "PASS" if cond else "FAIL"
    line = f"  [{mark}] {name}"
    if not cond and detail:
        line += f"\n         {detail}"
    print(line)
    if not cond:
        FAILS.append(name)
    return cond


def run(args, cwd, stdin_text=None):
    return subprocess.run([PY] + args, cwd=cwd, input=stdin_text,
                          capture_output=True, text=True,
                          encoding="utf-8", errors="replace")


def count_files(root):
    n = 0
    for _, _, files in os.walk(root):
        n += len(files)
    return n


def find_file(root, name):
    for base, _, files in os.walk(root):
        if name in files:
            return os.path.join(base, name)
    return None


def load_mod(path, name):
    spec = importlib.util.spec_from_file_location(name, path)
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return mod


def main():
    sandbox = tempfile.mkdtemp(prefix="harness-selftest-")
    ws = os.path.join(sandbox, "stage", "workspace")
    try:
        for f in ("make_mess.py", "clear.py", "folder_agent.py", "chat.py"):
            shutil.copy2(os.path.join(PROJ, f), sandbox)

        # ── 1. 路径守卫 ──────────────────────────────────────────
        print("\n1. 路径守卫")
        mm = load_mod(os.path.join(sandbox, "make_mess.py"), "probe_mm")
        inside = os.path.join(sandbox, "stage", "workspace")
        sibling = os.path.join(sandbox, "stage", "workspace2")
        check("workspace 内部判为内部", mm._inside(inside, inside))
        check("同前缀的 workspace2 不算内部", not mm._inside(sibling, inside),
              "startswith 写法在这里会误判为 True")
        check("父目录不算内部", not mm._inside(os.path.join(sandbox, "stage"), inside))

        # ── 2. 生成演示数据 ──────────────────────────────────────
        print("\n2. 生成演示数据")
        r = run(["make_mess.py"], sandbox)
        check("make_mess 正常退出", r.returncode == 0, r.stderr[-400:])
        check("45 个文件", count_files(ws) == 45, f"实际 {count_files(ws)}")

        docx = find_file(ws, "个人简历v3.docx")
        ok = False
        names = []
        if docx:
            try:
                with zipfile.ZipFile(docx) as z:
                    names = z.namelist()
                    ok = "word/document.xml" in names and z.testzip() is None
            except Exception as e:
                names = [f"{type(e).__name__}: {e}"]
        check("docx 是真能解压的 OOXML", ok, f"entries={names}")

        xlsx = find_file(ws, "成绩汇总.xlsx")
        ok = False
        if xlsx:
            try:
                with zipfile.ZipFile(xlsx) as z:
                    ok = "xl/worksheets/sheet1.xml" in z.namelist()
            except Exception:
                ok = False
        check("xlsx 是真能解压的 OOXML", ok)

        fake = find_file(ws, "发票2024.pdf")
        head = b""
        if fake:
            with open(fake, "rb") as f:
                head = f.read(4)
        check("发票2024.pdf 内容其实是 PNG", head == b"\x89PNG",
              f"head={head.hex()}")

        zero = find_file(ws, "~$课件.docx")
        check("~$课件.docx 是 0 字节", zero is not None and os.path.getsize(zero) == 0)

        # ── 3. 离线 agent 整理 ───────────────────────────────────
        print("\n3. 离线 agent 整理")
        r = run(["folder_agent.py"], sandbox)
        out = r.stdout or ""
        check("folder_agent 正常退出", r.returncode == 0, r.stderr[-400:])
        check("报告里前后数字一致", "45 → 45" in out, out[-300:])
        check("外部复核通过", "✓" in out)
        check("整理后文件数仍是 45", count_files(ws) == 45, f"实际 {count_files(ws)}")
        check("揪出了后缀造假的 pdf", "发票2024.pdf" in out and "后缀造假" in out)
        moved = find_file(os.path.join(ws, "图片"), "发票2024.pdf")
        check("假 pdf 按内容进了 图片/", moved is not None)
        todo = find_file(os.path.join(ws, "待确认"), "~$课件.docx")
        check("0 字节文件进了 待确认/", todo is not None)

        # ── 4. 已经整理过再跑一遍 ────────────────────────────────
        print("\n4. 重复运行")
        r = run(["folder_agent.py"], sandbox)
        check("第二次运行不炸", r.returncode == 0, (r.stdout or "")[-300:] + r.stderr[-300:])
        check("第二次仍保持 45 个文件", count_files(ws) == 45)

        # ── 5. 清空 ──────────────────────────────────────────────
        print("\n5. 清空待整理区")
        r = run(["clear.py"], sandbox, stdin_text="n\n")
        check("回答 n 时不删", count_files(ws) == 45, f"实际 {count_files(ws)}")
        r = run(["clear.py"], sandbox, stdin_text="y\n")
        check("回答 y 后清空", r.returncode == 0 and count_files(ws) == 0,
              f"实际 {count_files(ws)}")

        # ── 6. chat.py 的纯函数 ──────────────────────────────────
        print("\n6. chat.py 纯函数")
        chat = load_mod(os.path.join(sandbox, "chat.py"), "probe_chat")
        keyfile = os.path.join(sandbox, "key.txt")

        with open(keyfile, "w", encoding="utf-8-sig") as f:      # 带 BOM，模拟记事本
            f.write("# 注释\nprovider=myprov\nmodel=m1\nkey=sk-test\n"
                    "thinking=high\nbase_url=https://api.example.com/v1\n")
        cfg = chat.load_cfg()
        check("带 BOM 的 key.txt 能解析", cfg["provider"] == "myprov" and cfg["key"] == "sk-test",
              str(cfg))
        check("thinking 读出来了", chat.thinking_level(cfg) == "high")
        check("调试模式强制开思考", chat.thinking_level({"thinking": "off"}, force=True) == "medium")

        with open(keyfile, "wb") as f:                            # GBK，模拟老记事本
            f.write("provider=gbkprov\nkey=sk-gbk\n".encode("gbk"))
        check("GBK 的 key.txt 能解析", chat.load_cfg()["key"] == "sk-gbk")

        # key.txt 的四种编码 + 各种手滑写法。
        # 这一组专门防"我明明填了 key，它却说 key= 是空的"：
        # 老记事本存 UTF-16 时，字节在 UTF-8 下"刚好合法"，解出来夹着 NUL，
        # 字段一个都认不出，旧代码就报"空"——这是最容易把人劝退的一种报错。
        def key_of(raw):
            with open(keyfile, "wb") as f:
                f.write(raw)
            return chat.load_cfg()

        good = "provider=p1\nkey=sk-abc123\n"
        for label, raw in [
            ("UTF-16 LE 带 BOM", b"\xff\xfe" + good.encode("utf-16-le")),
            ("UTF-16 BE 带 BOM", b"\xfe\xff" + good.encode("utf-16-be")),
            ("UTF-16 LE 无 BOM", good.encode("utf-16-le")),
            ("全角等号 key＝", "key＝sk-abc123\n".encode()),
            ("冒号写法 key:", b"key: sk-abc123\n"),
            ("中文冒号", "key：sk-abc123\n".encode()),
            ("中文别名 密钥=", "密钥=sk-abc123\n".encode()),
            ("引号包裹", b'key="sk-abc123"\n'),
            ("零宽字符尾巴", "key=sk-abc123\u200b\n".encode()),
            ("等号两边一堆空格", b"   key  =   sk-abc123  \n"),
        ]:
            c = key_of(raw)
            check(f"{label} 也能读到 key", c["key"] == "sk-abc123", repr(raw))

        # 诊断必须说准是哪一种"空"，否则用户按提示去改也改不对
        msg = " ".join(chat.key_trouble_lines(key_of(b"key=\n")))
        check("空 key= 时点明是等号后面空", "等号后面" in msg, msg)
        msg = " ".join(chat.key_trouble_lines(key_of(b"# key=sk-abc\n")))
        check("整行被注释时提醒去掉 #", "注释" in msg, msg)
        msg = " ".join(chat.key_trouble_lines(key_of(b"")))
        check("0 字节时说填完没保存", "空文件" in msg, msg)
        msg = " ".join(chat.key_trouble_lines(key_of(b"key=sk-xxxxx\n")))
        check("占位符没换会被点出来", "占位" in msg, msg)

        # 资源管理器隐藏扩展名，用户以为存的是 key.txt，实际是 key.txt.txt
        twin = os.path.join(sandbox, "key.txt.txt")
        with open(twin, "wb") as f:
            f.write(b"key=sk-twin\n")
        c = key_of(b"key=\n")
        check("能认出误存成 key.txt.txt 的真件", c["key"] == "sk-twin",
              str(c.get("_diag", {}).get("adopted")))
        os.remove(twin)

        check("关掉思考就不带参数", chat.thinking_level({"thinking": "off"}) == "")
        check("thinking 写错时不硬塞给 Pi", chat.thinking_level({"thinking": "ultra"}) == "")

        check("brief 去掉 cd 前缀",
              chat.brief("bash", {"command": "cd /x/stage && find . -type f | wc -l"})
              == "find . -type f | wc -l")
        check("text_of 认识 structuredContent",
              chat.text_of({"structuredContent": {"output": "hi"}}) == "hi")
        check("text_of 认识 content 数组",
              chat.text_of({"content": [{"text": "a"}, {"text": "b"}]}) == "ab")
        check("api_key_env 名字合法", chat.api_key_env("api-goto.com") == "API_GOTO_COM_API_KEY")

        # bash 有两种落点：git/bin 和 git/usr/bin，两种都要能补上 usr/bin
        fake_git = os.path.join(sandbox, "_git")
        os.makedirs(os.path.join(fake_git, "bin"))
        os.makedirs(os.path.join(fake_git, "usr", "bin"))
        open(os.path.join(fake_git, "bin", "bash.exe"), "wb").close()
        dirs = [os.path.normcase(p) for p in chat.bash_dirs(os.path.join(fake_git, "bin", "bash.exe"))]
        check("bash 在 bin/ 时补上 usr/bin",
              os.path.normcase(os.path.join(fake_git, "usr", "bin")) in dirs, str(dirs))
        dirs2 = [os.path.normcase(p) for p in chat.bash_dirs(os.path.join(fake_git, "usr", "bin", "bash.exe"))]
        check("bash 在 usr/bin 时不重复加", len(dirs2) == 1, str(dirs2))

        # models.json 要合并，不能把别人手写的 provider 抹掉
        agent_dir = os.path.join(sandbox, ".pi-agent")
        os.makedirs(agent_dir, exist_ok=True)
        models = os.path.join(agent_dir, "models.json")
        with open(models, "w", encoding="utf-8") as f:
            f.write('{"providers": {"handwritten": {"baseUrl": "http://x", '
                    '"api": "openai-completions", "models": [{"id": "m"}]}}}')
        chat.ensure_agent_dir({"provider": "newprov", "model": "nm",
                               "key": "sk", "thinking": "", "base_url": "http://y/v1"}, None)
        import json
        with open(models, encoding="utf-8") as f:
            data = json.load(f)
        check("models.json 保留原有 provider", "handwritten" in data["providers"], str(data))
        check("models.json 写入新 provider", "newprov" in data["providers"])
        check("apiKey 指向环境变量",
              data["providers"]["newprov"]["apiKey"] == "$NEWPROV_API_KEY")

        # 越界写文件必须被拦
        fa = load_mod(os.path.join(sandbox, "folder_agent.py"), "probe_fa")
        blocked = False
        try:
            fa.safe("../../escape.txt")
        except ValueError:
            blocked = True
        check("folder_agent 拦住越界路径", blocked)

        # ── 7. 事件流渲染（用假 CLI，不联网） ────────────────────
        print("\n7. 事件流渲染（假 CLI）")
        os.makedirs(chat.STAGE, exist_ok=True)
        chat.NODE = PY            # 让 node 位子上坐 python，跑下面这个假 CLI
        chat.BASH = None
        cfgx = {"provider": "p", "model": "m", "key": "k",
                "thinking": "minimal", "base_url": "http://x/v1"}

        fake = os.path.join(sandbox, "_fake_cli.py")
        with open(fake, "w", encoding="utf-8") as f:
            f.write(FAKE_EVENTS.replace("__LS__", repr(LS_OUT)))
        chat.CLI = fake

        out = io.StringIO()
        with contextlib.redirect_stdout(out):
            ans = chat.ask("整理", cfgx, "sid-quiet", verbose=False)
        s = out.getvalue()
        check("普通模式拿到回答", ans == "整理完成", repr(ans))
        check("普通模式打出工具动作", "▸ 执行 find . -type f | wc -l" in s, s)
        check("普通模式不回显思考", "思考" not in s, s)
        check("普通模式回答只打一遍", s.count("整理完成") == 1, s)
        check("有回答时不打无关噪声", "noise" not in s, s)
        # 这一条是核心：不能只打 "total 24" 就了事，否则模型报文件名像在编
        check("普通模式显示的是实质行，不是 total", "发票2024.pdf" in s, s)
        check("装饰行 total / . / .. 被跳过", "total 24" not in s, s)
        check("截断时说清一共返回了多少行", "返回 8 行" in s, s)

        out = io.StringIO()
        with contextlib.redirect_stdout(out):
            ans = chat.ask("整理", cfgx, "sid-debug", verbose=True)
        s = out.getvalue()
        check("调试模式有思考块", "┌─ 思考" in s, s)
        check("调试模式有编号与耗时", "[1] 调用 执行" in s and "878 ms" in s, s)
        check("调试模式统计工具次数", "本轮共 1 次工具调用" in s, s)
        check("调试模式回答不重复打印", s.count("整理完成") == 1, s)

        # 只有报错、没有事件时，不能一声不吭
        err_cli = os.path.join(sandbox, "_err_cli.py")
        with open(err_cli, "w", encoding="utf-8") as f:
            f.write('import sys\n'
                    'print(\'Error: Unknown provider "apigoto".\', flush=True)\n')
        chat.CLI = err_cli
        out = io.StringIO()
        with contextlib.redirect_stdout(out):
            ans = chat.ask("整理", cfgx, "sid-err", verbose=False)
        s = out.getvalue()
        check("Pi 只吐报错时不会静默", "没拿到回答" in s and "Unknown provider" in s, s)

    finally:
        shutil.rmtree(sandbox, ignore_errors=True)

    total = COUNT[0]
    print("\n" + "─" * 56)
    if FAILS:
        print(f"  {total - len(FAILS)}/{total} 通过，{len(FAILS)} 条失败：")
        for f in FAILS:
            print(f"    - {f}")
        return 1
    print(f"  {total}/{total} 全部通过")
    return 0


if __name__ == "__main__":
    sys.exit(main())

#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
folder_agent.py —— 把 Pi 拆开之后，剩下的那点东西

Pi 的 agent 循环是 418 行 TypeScript。这个文件用 12 行 Python 复现它的骨架：
工具、循环、把结果回传、事后核对。仅此四样。

    python folder_agent.py

离线版：决策由内置规则给出，行为和真模型一致，断网也能演示。
真模型请用 Pi（双击 3_chat.cmd）。

一个刻意的约束：mock 那个"模型"不许直接摸硬盘。它能看到的东西，
只有工具返回的那几段文本——清单、魔数、计数，和真模型看到的完全一样。
这条约束是这份代码的重点：决策必须建立在观测上，而不是偷偷读全局状态。
"""

import os
import re
import shutil
import sys

if sys.platform == "win32":
    try:
        sys.stdout.reconfigure(encoding="utf-8")
    except Exception:
        pass

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.join(HERE, "stage", "workspace")

BUCKET = {".jpg": "图片", ".jpeg": "图片", ".png": "图片", ".gif": "图片",
          ".pdf": "文档", ".docx": "文档", ".pptx": "文档", ".xlsx": "文档", ".txt": "文档",
          ".exe": "安装包", ".msi": "安装包", ".zip": "安装包", ".7z": "安装包",
          ".dmg": "安装包", ".bak": "其它",
          ".mp4": "视频", ".mp3": "音频", ".wav": "音频"}

# 建目录的顺序固定下来，保证每次演示的目录顺序一致
DIRS = ["图片", "文档", "安装包", "视频", "音频", "其它", "待确认"]


def _inside(path, root):
    """路径必须真的落在 root 里面（startswith 会把 workspace2 当成 workspace）。"""
    p = os.path.normcase(os.path.abspath(path))
    r = os.path.normcase(os.path.abspath(root))
    try:
        return os.path.commonpath([p, r]) == r
    except ValueError:              # 不同盘符
        return False


def safe(p):
    """所有路径都必须落在 workspace 里面。这是硬边界。"""
    full = os.path.abspath(os.path.join(ROOT, p))
    if not _inside(full, ROOT):
        raise ValueError("越界：" + p)
    return full


def count_num():
    files = dirs = 0
    for _, dn, fn in os.walk(ROOT):
        dirs += len(dn)
        files += len(fn)
    return files, dirs


# ───────────────────── 工具：模型能碰到的世界（它的"手"） ─────────────────────
def t_ls(_=""):
    items = sorted(os.listdir(ROOT))
    lines, nf, nd = [], 0, 0
    for n in items:
        p = safe(n)
        if os.path.isdir(p):
            nd += 1
            lines.append(f"  {n}/")
        else:
            nf += 1
            lines.append(f"  {n}\t{os.path.getsize(p)}")      # 名字 + 字节数，制表符分隔
    return f"{len(items)} 个条目（文件 {nf}、目录 {nd}）：\n" + "\n".join(lines)


def t_head(path, n=4):
    with open(safe(path), "rb") as f:
        b = f.read(n)
    return f"{path} 前 {n} 字节：{' '.join(f'{x:02X}' for x in b)}"


def t_mkdir(name):
    os.makedirs(safe(name), exist_ok=True)
    return f"已创建 {name}/"


def t_mv_many(plan):
    done, renamed, failed = 0, [], []
    for target, names in plan.items():
        os.makedirs(safe(target), exist_ok=True)
        for n in names:
            src = safe(n)
            dst = os.path.join(safe(target), os.path.basename(n))
            try:
                if os.path.exists(dst):
                    stem, ext = os.path.splitext(os.path.basename(n))
                    i = 2
                    while os.path.exists(dst):
                        dst = os.path.join(safe(target), f"{stem}_{i}{ext}")
                        i += 1
                    renamed.append(os.path.basename(dst))
                shutil.move(src, dst)
                done += 1
            except Exception as e:
                failed.append(f"{n}({type(e).__name__})")
    msg = f"移动 {done} 个"
    if renamed:
        msg += f"；{len(renamed)} 个重名改名为 {', '.join(renamed)}"
    if failed:
        msg += f"；失败 {len(failed)} 个：{'、'.join(failed)}"
    return msg


def t_count(_=""):
    f, d = count_num()
    return f"{f} 个文件，{d} 个目录"


TOOLS = {"ls": t_ls, "head": t_head, "mkdir": t_mkdir, "mv_many": t_mv_many, "count": t_count}


# ══════════════════ 核心：这就是 harness，12 行，Pi 做的也是这件事 ══════════════════
def loop(task, llm, max_steps=24):
    msgs = [{"role": "user", "content": task}]
    for _ in range(max_steps):
        act = llm(msgs)                                   # ① 问模型下一步
        if act["name"] == "finish":                       # ② 它说完了
            return act["args"]["report"], msgs
        try:
            obs = TOOLS[act["name"]](**act["args"])       # ③ 替它动手
        except Exception as e:
            obs = f"ERROR: {type(e).__name__}: {e}"       # ④ 出错也是信息，不是终点
        msgs.append({"role": "tool", "name": act["name"], "content": obs})  # ⑤ 把世界还给它
    return "步数用尽", msgs
# ══════════════════════════════════════════════════════════════════════════════════


# ───────────────────── 下面才是"模型"：它只能读观测 ─────────────────────
def parse_ls(text):
    """把 ls 的输出还原成 [(名字, 字节数)]；目录的字节数是 None。"""
    out = []
    for line in text.splitlines()[1:]:          # 第一行是汇总
        s = line.strip()
        if not s:
            continue
        if s.endswith("/"):
            out.append((s[:-1], None))
        elif "\t" in s:
            name, _, size = s.rpartition("\t")
            try:
                out.append((name, int(size)))
            except ValueError:
                out.append((name, None))
    return out


def parse_head(text):
    """'发票2024.pdf 前 4 字节：89 50 4E 47' -> ('发票2024.pdf', '89 50 4E 47')"""
    path, sep, rest = text.partition(" 前 ")
    if not sep:
        return None, ""
    return path, rest.partition("：")[2].strip()


def parse_count(text):
    m = re.search(r"(\d+) 个文件，(\d+) 个目录", text)
    return (int(m.group(1)), int(m.group(2))) if m else (None, None)


_state = {}          # mock 自己的记忆：计划、已经核过的魔数、建目录的进度


def mock_llm(msgs):
    """离线替身。它做的每个决定，都只依赖它真正看到过的东西。

    注意这里没有任何 os.listdir / getsize / open：文件系统里的东西
    必须先从工具结果里读出来。真模型也是这个约束。
    """
    seen = [m for m in msgs if m["role"] == "tool"]
    did = [m["name"] for m in seen]
    last_of = {}
    for m in seen:                     # 同名工具只留最后一次结果
        last_of[m["name"]] = m["content"]

    heads = {}
    for m in seen:
        if m["name"] == "head":
            path, magic = parse_head(m["content"])
            if path:
                heads[path] = magic

    if "ls" not in did:
        return {"name": "ls", "args": {}}

    entries = parse_ls(last_of.get("ls", ""))
    files = [(n, s) for n, s in entries if s is not None]
    dirs = [n for n, s in entries if s is None]

    if "count" not in did:                                   # 动手前先数一遍
        return {"name": "count", "args": {}}

    # 只核对后缀声称自己是 pdf 的文件——这正是演示里那个假 pdf 的破绽所在
    todo = [n for n, s in files if s and n.lower().endswith(".pdf") and n not in heads]
    if todo:
        return {"name": "head", "args": {"path": todo[0]}}

    if "plan" not in _state:
        fake = {n for n, magic in heads.items() if magic.startswith("89 50 4E 47")}
        _state["plan"] = build_plan(files, fake)
        _state["fake"] = fake
        _state["heads"] = heads
        _state["before"] = parse_count(last_of.get("count", ""))[0]
        _state["subdirs"] = dirs
        _state["order"] = [d for d in DIRS
                           if d in _state["plan"] and d not in dirs]
        _state["i"] = 0

    if _state["i"] < len(_state["order"]):
        name = _state["order"][_state["i"]]
        _state["i"] += 1
        return {"name": "mkdir", "args": {"name": name}}

    if "mv_many" not in did:
        return {"name": "mv_many", "args": {"plan": _state["plan"]}}

    if did.count("count") == 1:                              # 动完再数一遍
        return {"name": "count", "args": {}}

    after = parse_count(last_of.get("count", ""))[0]
    return {"name": "finish", "args": {"report": report_text(after)}}


def build_plan(files, fake):
    """这里其实是模型该干的活：看清单、定规则、分批搬。

    files 是 ls 报上来的 (名字, 字节数)，fake 是魔数核对出来后缀造假的集合。
    """
    plan = {}
    for n, size in files:
        if size == 0:                                       # 0 字节残留，别硬猜
            plan.setdefault("待确认", []).append(n)
            continue
        ext = os.path.splitext(n)[1].lower()
        bucket = "图片" if n in fake else BUCKET.get(ext, "其它")
        plan.setdefault(bucket, []).append(n)
    return plan


def report_text(after):
    plan, before = _state["plan"], _state["before"]
    moved = sum(len(v) for v in plan.values())
    same = before == after
    parts = [f"整理完成。移动 {moved} 个文件，前后 {before} → {after}"
             + ("，对得上。" if same else "，对不上，已停下。")]
    if _state["heads"]:
        n_fake = len(_state["fake"])
        parts.append(f"核对了 {len(_state['heads'])} 个 pdf 的魔数，"
                     + (f"其中 {n_fake} 个后缀造假（{'、'.join(sorted(_state['fake']))}），"
                        f"按内容放进了 图片/。" if n_fake else "没有造假的。"))
    if plan.get("待确认"):
        parts.append(f"{('、'.join(plan['待确认']))} 是 0 字节，没猜它是什么，"
                     f"单独放进了 待确认/。")
    if _state["subdirs"]:
        parts.append(f"原有子目录 {('、'.join(_state['subdirs']))} 保持原样。")
    return "".join(parts)


def run():
    before = count_num()[0]
    print("═" * 64)
    print(f" 整理前：workspace/ 里有 {before} 个文件")
    print("═" * 64)

    report, msgs = loop("把 workspace/ 整理好，按类型分类归档。", mock_llm)

    for m in msgs:
        if m["role"] != "tool":
            continue
        lines = [x for x in m["content"].strip().splitlines() if x.strip()]
        first = lines[0] if lines else "(无输出)"
        print(f"  {m['name']:<8} -> {first[:58]}")

    after = count_num()[0]
    print("═" * 64)
    print(" " + report)
    print(f" 外部复核：{before} -> {after}" + ("  ✓" if before == after else "  ✗ 对不上"))


if __name__ == "__main__":
    run()

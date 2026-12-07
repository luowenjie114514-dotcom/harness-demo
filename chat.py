#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
chat.py —— 和 agent 对话

你输入一句话，它去做。它做的每一步都显示出来，最后把它说的话原样给你。
没有旁白，没有总结，没有"下面让我们看看"。

    python chat.py                    交互模式（启动时问要不要调试）
    python chat.py --debug            直接进调试模式，不问
    python chat.py --once "指令"       跑一轮就退出，适合脚本/录屏
    python chat.py --selfcheck        只体检环境，不调模型、不花钱

整个文件夹可以原样拷到别的 Windows 机器上跑：node / Git Bash / Python
都放在 runtime\\ 里，provider 配置由本文件按 key.txt 生成在 .pi-agent\\。

────────────────────────────────────────────────────────────
来源：本项目修改自 Pi（https://github.com/earendil-works/pi，MIT 协议）。
      本文件不改 Pi 源码，只调用它的 CLI（--mode json 事件流）。
      开发过程中有 DeepSeek 参与辅助，详见 NOTICE.md。
────────────────────────────────────────────────────────────
"""

import argparse
import codecs
import glob
import json
import os
import re
import shutil
import subprocess
import sys
import time
import unicodedata

if sys.platform == "win32":
    try:
        sys.stdout.reconfigure(encoding="utf-8")      # 管道/重定向时同样有效
    except Exception:
        pass

HERE = os.path.dirname(os.path.abspath(__file__))
STAGE = os.path.join(HERE, "stage")
CLI = os.path.join(HERE, "node_modules", "@earendil-works", "pi-coding-agent",
                   "dist", "bundle", "cli.js")

# 随包携带的运行时。有这个文件夹就不用管目标机装没装 node / Git / Python。
RUNTIME = os.path.join(HERE, "runtime")

# Pi 的配置目录（models.json / settings.json / 会话记录）。
# 放在包内，整套东西自给自足，不碰目标机的 ~/.pi。
AGENT_DIR = os.path.join(HERE, ".pi-agent")

TOOL = {"bash": "执行", "read": "读", "write": "写", "edit": "改",
        "grep": "搜", "glob": "找", "ls": "列", "todo": "计划"}

# Pi 只认这几个思考档位，写错了会直接报错，所以在本地先挡一道。
VALID_THINKING = ("off", "minimal", "low", "medium", "high", "xhigh", "max")

# 运行时路径。第一次用到时才去找（find_bash 要实跑一句 bash，不算便宜，
# 而且 import 本模块的测试/工具不该顺带启动子进程）。
NODE = None
BASH = None


def resolve_runtime():
    """把 node / bash 找出来，只找一次。"""
    global NODE, BASH
    if NODE is None:
        NODE = find_node()
    if BASH is None:
        BASH = find_bash()
    return NODE, BASH


def find_node():
    """node 不一定在系统 PATH 里，自己找一遍。

    顺序：包内 runtime\\node 优先，其次系统 PATH，最后各种常见安装位置。
    包内自带的那份能保证换台机器照样跑。
    """
    for cand in (os.path.join(RUNTIME, "node", "node.exe"),
                 os.path.join(RUNTIME, "node.exe")):
        if os.path.isfile(cand):
            return cand
    p = shutil.which("node")
    if p:
        return p
    pats = [
        os.path.expanduser(r"~\.workbuddy\binaries\node\versions\*\node.exe"),
        r"C:\Program Files\nodejs\node.exe",
        r"C:\Program Files (x86)\nodejs\node.exe",
        os.path.expanduser(r"~\AppData\Roaming\nvm\v*\node.exe"),
        os.path.expanduser(r"~\scoop\apps\nodejs\current\node.exe"),
    ]
    for pat in pats:
        hits = sorted(glob.glob(pat))
        if hits:
            return hits[-1]
    return None


def is_wsl_bash(path):
    """Windows 自带的 System32\\bash.exe 只是 WSL 的启动器，不是 Git Bash。

    WSL 没装好的机器上它会直接甩一句
    "execvpe(/bin/bash) failed: No such file or directory"，
    Pi 又把它当成"找不到 shell"，于是每条命令都失败。
    """
    if not path:
        return False
    p = os.path.normpath(path).lower()
    root = os.environ.get("SystemRoot", r"C:\Windows").lower()
    if p in (os.path.join(root, "system32", "bash.exe"),
             os.path.join(root, "sysnative", "bash.exe")):
        return True
    return p.endswith(os.path.join("microsoft", "windowsapps", "bash.exe"))


def bash_works(path):
    """光看文件存在不算数，真跑一句才知道能不能用。"""
    try:
        r = subprocess.run([path, "-c", "echo __BASH_OK__"],
                           stdout=subprocess.PIPE, stderr=subprocess.STDOUT,
                           timeout=20, text=True, encoding="utf-8", errors="replace")
        return r.returncode == 0 and "__BASH_OK__" in (r.stdout or "")
    except Exception:
        return False


def find_bash():
    """找一台真能用的 bash。

    包内 runtime\\git 优先。PATH 里第一个 bash.exe 很可能是 WSL 启动器
    （这台机器的 WSL 走不通），所以不能见到就返回，得挑出 Git Bash 并实跑一句验证。
    """
    cands = [
        os.path.join(RUNTIME, "git", "bin", "bash.exe"),
        os.path.join(RUNTIME, "git", "usr", "bin", "bash.exe"),
        os.path.join(RUNTIME, "bash.exe"),
    ]
    p = shutil.which("bash")
    if p:
        cands.append(p)
    for pat in [
        os.path.expanduser(r"~\.workbuddy\binaries\PortableGit\versions\*\bin\bash.exe"),
        r"C:\Program Files\Git\bin\bash.exe",
        r"C:\Program Files (x86)\Git\bin\bash.exe",
        os.path.expanduser(r"~\scoop\apps\git\current\bin\bash.exe"),
        os.path.expanduser(r"~\AppData\Local\Programs\Git\bin\bash.exe"),
    ]:
        cands.extend(sorted(glob.glob(pat), reverse=True))
    seen = set()
    for c in cands:
        if not os.path.isfile(c):
            continue
        k = os.path.normcase(os.path.abspath(c))
        if k in seen or is_wsl_bash(c):
            continue
        seen.add(k)
        if bash_works(c):
            return os.path.abspath(c)
    return None


def bash_dirs(bash):
    """bash 旁边那些 coreutils 也得进 PATH，否则 find/wc 全找不到。

    不能按固定层数往上拼路径：bash 可能落在 git\\bin，也可能落在 git\\usr\\bin，
    两种情况下 coreutils 都在 <git>\\usr\\bin。所以往上找到第一个含 usr\\bin
    的目录为止。
    """
    if not bash:
        return []
    d = os.path.dirname(os.path.abspath(bash))
    out = [d]
    cur = d
    for _ in range(4):
        usrbin = os.path.join(cur, "usr", "bin")
        if os.path.isdir(usrbin):
            if os.path.normcase(usrbin) != os.path.normcase(d):
                out.append(usrbin)
            break
        parent = os.path.dirname(cur)
        if parent == cur:
            break
        cur = parent
    return out


# ────────────────────────── key.txt 与 Pi 配置 ──────────────────────────
CFG_FIELDS = ("provider", "model", "key", "thinking", "base_url")

# 从网页/公众号复制 key 时经常夹带这些不可见字符，肉眼看不出来，
# 粘进 key.txt 后请求会 401，报错却只说"key 无效"。
INVISIBLE = "\u200b\u200c\u200d\u2060\ufeff\u00a0\u3000\t"

# 占位符特征。教程里的示例值是 sk-xxx / 你的key 这种，别当成真 key。
PLACEHOLDER_HINT = re.compile(r"(xxx|你的|请填|your.?key|<.*>|\.{3}|…)", re.I)


def read_text_smart(path):
    """读文本，返回 (文本, 编码名)。读不出来返回 (None, 原因)。

    记事本有四种存法：UTF-8、UTF-8 带 BOM、ANSI(GBK)、Unicode(UTF-16)。
    原来只试 utf-8-sig 和 gbk，而 **UTF-16 的字节在 UTF-8 下刚好"合法"**：
    解出来是 k\\0e\\0y\\0=\\0s\\0k... 这种夹着 NUL 的字符串，不抛异常，
    于是字段一个都认不出，最后报"key= 是空的"——填了 key 却说空，就是这里。
    所以先看 BOM，再看 NUL 分布，最后才猜 UTF-8 / GBK。
    """
    try:
        with open(path, "rb") as f:
            raw = f.read()
    except OSError as e:
        return None, f"读不了（{e.strerror or e}）"
    if not raw:
        return "", "空文件"

    def try_decode(enc):
        try:
            return raw.decode(enc)
        except (UnicodeDecodeError, LookupError):
            return None

    if raw.startswith(codecs.BOM_UTF16_LE) or raw.startswith(codecs.BOM_UTF16_BE):
        endian = "LE" if raw.startswith(codecs.BOM_UTF16_LE) else "BE"
        return try_decode("utf-16"), f"UTF-16 {endian}（带 BOM）"
    if raw.startswith(codecs.BOM_UTF8):
        return try_decode("utf-8-sig"), "UTF-8（带 BOM）"

    # 没有 BOM 但含 NUL：几乎必然是 UTF-16。按奇偶位置判小端/大端。
    if b"\x00" in raw:
        even = raw[0::2].count(0)
        odd = raw[1::2].count(0)
        enc = "utf-16-le" if odd >= even else "utf-16-be"
        return try_decode(enc), f"UTF-16（无 BOM，按{ '小端' if enc=='utf-16-le' else '大端'}猜）"

    text = try_decode("utf-8")
    if text is not None:
        return text, "UTF-8"
    text = try_decode("gbk")
    if text is not None:
        return text, "GBK"
    return None, "编码认不出来"


def clean_value(v):
    """值：剥成对引号、去不可见字符、全角转半角。"""
    v = unicodedata.normalize("NFKC", v)          # ＝ " ： 全角空格一并归一
    for ch in INVISIBLE:
        v = v.replace(ch, "")
    v = v.strip()
    for q in ('"', "'", "`"):
        if len(v) >= 2 and v[0] == q and v[-1] == q:
            v = v[1:-1].strip()
    return v


# 字段名支持等号/冒号两种分隔，全角也算——中文输入法下 `key＝sk-…`
# 比 `key=sk-…` 更容易打出来，而手滑一次就变成"填了 key 却说空"。
FIELD_RE = re.compile(r"^([A-Za-z_\u4e00-\u9fff][A-Za-z0-9_\u4e00-\u9fff]*)\s*[=:＝：]\s*(.*)$")

# 常见别名，免得用户写"密钥"就白填。
FIELD_ALIAS = {"apikey": "key", "api_key": "key", "sk_key": "key", "密钥": "key",
               "url": "base_url", "baseurl": "base_url", "base": "base_url",
               "思考": "thinking", "模型": "model", "供应商": "provider"}


def parse_cfg_text(text):
    """把 key.txt 的文本解析成 cfg，同时记录"没认出来的行"用于诊断。

    注意：整行不做 NFKC 归一——那会把注释里的中文逗号 `，` 变成 `,`，
    报错时回显原文就失真了。只在取到字段名和值之后分别归一。
    """
    cfg = {k: "" for k in CFG_FIELDS}
    diag = {"total": 0, "comments": 0, "unknown": [], "keyish": [],
            "key_lines": 0, "key_blank": False}
    for no, raw in enumerate(text.splitlines(), 1):
        line = raw
        for ch in INVISIBLE:
            line = line.replace(ch, "")
        line = line.strip()
        if not line:
            continue
        diag["total"] += 1
        if line.startswith(("#", ";", "//")):
            diag["comments"] += 1
            # 只盯"被注释掉的赋值行"（# key=...）。注释里的说明文字
            # 也常写着 key=，那不叫手滑，报出来只会干扰人。
            if re.match(r"^[#;/]+\s*(export\s+)?key\s*[=:＝：]", line, re.I):
                diag["keyish"].append((no, line))
            continue
        body = re.sub(r"^(export|set)\s+", "", line, flags=re.I)
        # 分隔符左边必须是纯字段名，否则 base_url 的值里那个 https: 会被切一刀。
        m = FIELD_RE.match(body)
        if not m:
            if re.search(r"key", line, re.I):
                diag["keyish"].append((no, line))
            else:
                diag["unknown"].append((no, line))
            continue
        k = unicodedata.normalize("NFKC", m.group(1)).strip().lower()
        k = FIELD_ALIAS.get(k, k)
        v = clean_value(m.group(2))
        if k == "key":
            diag["key_lines"] += 1
            if not v:
                diag["key_blank"] = True
        if k in cfg:
            cfg[k] = v
        elif "key" in k:
            # 比如 my_key= / apikey= / key2=，猜得到意图
            if not cfg["key"]:
                cfg["key"] = v
            diag["keyish"].append((no, line))
        else:
            diag["unknown"].append((no, line))       # 多余字段：忽略，不算错
    return cfg, diag


def sibling_key_files():
    """同目录下那些"看着像 key.txt 但不是"的文件。

    最常见的一种：资源管理器默认隐藏扩展名，用户新建了 key.txt，
    系统实际存成 key.txt.txt，于是 key.txt 一直是空模板。这个坑要主动找出来。
    """
    out = []
    try:
        names = os.listdir(HERE)
    except OSError:
        return out
    for n in names:
        low = n.lower()
        if low in ("key.txt", "key.txt.example") or not low.endswith(".txt"):
            continue
        stem = low[:-4]
        looks_like = (
            stem in ("key.txt", "key.txt (1)", "key.txt(1)") or
            stem.startswith("key.txt") or
            (stem.startswith("key") and (stem.endswith("副本") or "copy" in stem))
        )
        if looks_like:
            out.append(n)
    return sorted(out)


def find_key_elsewhere():
    """在孪生文件里找能用的 key。返回 (文件名, key) 或 (None, "")。

    只认"扩展名重复/副本"这类明显是误存的文件；.example 之类是模板，
    里面的 sk-xxx 是占位文本，读了只会拿 401 误导人，所以不碰。
    """
    for n in sibling_key_files():
        text, enc = read_text_smart(os.path.join(HERE, n))
        if not text:
            continue
        cfg, _ = parse_cfg_text(text)
        k = cfg["key"]
        if k and not PLACEHOLDER_HINT.search(k):
            return n, k
    return None, ""


def load_cfg():
    """读 key.txt：

        provider=apigoto
        model=deepseek-flash
        key=sk-...
        thinking=minimal
        base_url=https://api.apigoto.com/v1

    只有 key= 是必需的，其余留空就用默认值。
    解析细节放进 cfg["_diag"]，给 --selfcheck 和报错文案用。
    """
    cfg = {k: "" for k in CFG_FIELDS}
    p = os.path.join(HERE, "key.txt")
    diag = {"path": p, "exists": os.path.exists(p), "encoding": "", "bytes": 0,
            "total": 0, "comments": 0, "unknown": [], "keyish": [],
            "adopted": None, "note": ""}

    if diag["exists"]:
        diag["bytes"] = os.path.getsize(p)
        text, enc = read_text_smart(p)
        diag["encoding"] = enc or ""
        if text is not None:
            cfg, parsed = parse_cfg_text(text)
            diag.update(parsed)
        else:
            diag["note"] = f"读不出来：{enc}"
    else:
        diag["note"] = "没有 key.txt"

    # 兜底：key.txt 空着（甚至根本没有），但同目录有个误存成 key.txt.txt 的真件。
    if not cfg["key"]:
        name, k = find_key_elsewhere()
        if name:
            cfg["key"] = k
            diag["adopted"] = name
            # 只补 key；provider/model 之类照旧（误存文件里通常也有一份，但不覆盖更安全）
            other_text, _ = read_text_smart(os.path.join(HERE, name))
            other_cfg, _ = parse_cfg_text(other_text or "")
            for f in CFG_FIELDS:
                if f != "key" and not cfg[f] and other_cfg.get(f):
                    cfg[f] = other_cfg[f]

    cfg["_diag"] = diag
    return cfg


def mask_key(k):
    """报错时展示 key 的形态，但不泄露内容。"""
    if not k:
        return "（空）"
    if PLACEHOLDER_HINT.search(k):
        return f"「{k}」—— 这是教程里的占位示例，不是真 key"
    if len(k) <= 12:
        return f"{k[:4]}…{k[-2:]}（{len(k)} 字符）"
    return f"{k[:6]}…{k[-4:]}（{len(k)} 字符）"


def key_trouble_lines(cfg):
    """key 为空/可疑时，说清楚到底是哪一种，别再笼统地说"是空的"。"""
    d = cfg.get("_diag") or {}
    out = []

    if not d.get("exists", True):
        out.append("没有 key.txt。把同目录的「APIKEY配置教程.txt」改名成 key.txt，")
        out.append("在 key= 后面填上你自己的 API key，保存后重新运行。")
        return out

    enc, size = d.get("encoding", ""), d.get("bytes", 0)
    head = f"key.txt 已读到（{size} 字节，{enc or '编码未知'}）"
    key_lines = d.get("key_lines", 0)

    if size == 0:
        out.append(head + "，是个空文件 —— 说明填完没保存，或者编辑器根本没写进去。")
        out.append("  用记事本打开它，加一行 key=你的key，Ctrl+S 保存后再试。")
    elif d.get("total", 0) == 0:
        out.append(head + "，但里面全是注释，没有一个字段行。")
        out.append("  在文件末尾新加一行：key=你的key")
    elif key_lines and d.get("key_blank"):
        out.append(head + "，key= 这一行是空的（等号后面什么都没有）。")
        out.append("  打开它，在 key= 后面直接粘上你的 key，不要换行、不要加空格，保存。")
    elif key_lines == 0:
        out.append(head + "，但整个文件里没有 key= 这一行。")
        out.append("  在末尾新加一行：key=你的key")
        out.append("  注意别把这一行写进 # 注释里——以 # 开头的行整行都会被忽略。")
    elif not cfg.get("key"):
        out.append(head + "，有 %d 行字段，但 key 仍然是空。" % key_lines)
    else:
        # 有值了，只是像占位符
        out.append(f"key.txt 里的 key 看着不像真 key：{mask_key(cfg['key'])}")
        out.append("  把示例文本换成你自己的 API key（教程里的 sk-xxx 是占位符）。")

    for no, line in (d.get("keyish") or [])[:3]:
        out.append(f"  第 {no} 行：{line[:70]}")
        out.append("    ↑ 这行以 # 开头（注释），或被写成了别的样子，所以不算数")
    for no, line in (d.get("unknown") or [])[:3]:
        out.append(f"  第 {no} 行认不出来：{line[:70]}")

    if d.get("encoding", "").startswith("UTF-16"):
        out.append("提示：这个文件是 UTF-16（记事本「另存为」里的 Unicode）。")
        out.append("      现在能读了；如果还有问题，另存为 UTF-8 最稳。")

    sib = sibling_key_files()
    if d.get("adopted"):
        out.append(f"注意：key.txt 本身是空的，我用了同目录的「{d['adopted']}」里的 key。")
        out.append("      这是资源管理器隐藏扩展名常见的坑，建议把它改名回 key.txt。")
    elif sib:
        out.append("另外发现这些文件，可能才是你真正填过的那份：")
        for n in sib[:4]:
            out.append(f"  {n}")
        out.append("      把内容并进 key.txt（或直接改名）即可。")

    out.append("不想跟记事本的编码较劲的话，双击同目录的「4_setkey.cmd」，")
    out.append("或者命令行执行 python chat.py --set-key，粘进去就写好了。")
    out.append("字段含义见同目录的「APIKEY配置教程.txt」。")
    return out


def set_key_interactive():
    """把 key 直接写进 key.txt，绕开记事本。

    用户用记事本填 key 会踩三种坑，这里一次全避开：
    另存成 UTF-16（读不出来）、中文输入法打出全角等号、隐藏扩展名存成 key.txt.txt。
    provider / model 等其它字段原样保留，只改 key= 这一行，统一写成 UTF-8。
    """
    p = os.path.join(HERE, "key.txt")
    cur = load_cfg()
    print(f"当前 key：{mask_key(cur.get('key'))}")
    print("把 API key 粘进来，回车确认。不会回显，也不会留在命令行历史里。")
    try:
        k = input("key = ")
    except (EOFError, KeyboardInterrupt):
        print("\n已取消，什么都没改。")
        return 1

    k = k.strip()
    for ch in INVISIBLE:
        k = k.replace(ch, "")
    for q in ('"', "'", "`"):
        if len(k) >= 2 and k[0] == q and k[-1] == q:
            k = k[1:-1].strip()
    if not k:
        print("没输入内容，什么都没改。")
        return 1
    if PLACEHOLDER_HINT.search(k):
        print(f"这看着像教程里的占位符（{k}），不写入。请粘你自己的 key。")
        return 1

    # 就地替换 key= 那一行，别把字段顺序打乱——用户打开文件看时还是原来那五行。
    old = []
    if os.path.exists(p):
        text, _ = read_text_smart(p)
        old = [raw.rstrip() for raw in (text or "").splitlines()]
    else:
        old = ["# provider 留空就用 apigoto，见同目录「APIKEY配置教程.txt」。"]

    lines, placed = [], False
    for raw in old:
        if re.match(r"^\s*(export\s+)?key\s*[=:＝：]", raw, re.I):
            if not placed:
                lines.append("key=" + k)
                placed = True
            continue                          # 多出来的旧 key 行直接丢掉
        lines.append(raw)
    if not placed:
        lines.append("key=" + k)

    with open(p, "w", encoding="utf-8", newline="\r\n") as f:
        f.write("\n".join(lines) + "\n")

    back = load_cfg()
    same = back.get("key") == k
    print(f"\n已写入 {p}（UTF-8）")
    print(f"  key = {mask_key(k)}")
    print("  复查：" + ("读回来了 ✓ 现在可以双击 3_chat.cmd" if same
                       else "读回来不一致 ✗ 把上面的输出发给开发者"))
    return 0 if same else 1


def provider_of(cfg):
    return (cfg.get("provider") or "apigoto").strip()


def model_of(cfg):
    return (cfg.get("model") or "deepseek-flash").strip()


def api_key_env(provider):
    """provider 名 -> 环境变量名。api.apigoto.com 看的是 APIGOTO_API_KEY。"""
    return re.sub(r"[^A-Z0-9]", "_", provider.upper()) + "_API_KEY"


def thinking_level(cfg, force=False):
    """决定这一轮带不带 --thinking、带哪一档。

    普通模式尊重 key.txt；留空或 off 就不带这个参数。
    调试模式强制开着——要演示"它在想什么"，没有思考块就没东西可看。
    """
    want = (cfg.get("thinking") or "").strip().lower()
    if want and want not in VALID_THINKING:
        print(f"  [!] key.txt 里的 thinking={want} 不认识，这一轮先忽略。"
              f"可选：{' / '.join(VALID_THINKING)}")
        want = ""
    if force:
        return want if want and want != "off" else "medium"
    return "" if want in ("", "off") else want


def ensure_agent_dir(cfg, bash):
    """在包内建一个 Pi 的配置目录，顺便写好 models.json 和 settings.json。

    这一步是"换台机器也能跑"的关键：Pi 认 provider 全靠 models.json，
    而 apigoto 这类自定义 provider 不在它的内置列表里。没有这个文件，
    换台机器一启动就是 Unknown provider。

    注意是"合并"而不是"重写"：只覆盖 key.txt 里这一个 provider，
    原来 models.json 里手动加的其他 provider 留着。
    """
    os.makedirs(AGENT_DIR, exist_ok=True)

    provider = provider_of(cfg)
    model = model_of(cfg)
    base_url = (cfg.get("base_url") or "https://api.apigoto.com/v1").strip()

    mp = os.path.join(AGENT_DIR, "models.json")
    models = {}
    if os.path.exists(mp):
        try:
            with open(mp, encoding="utf-8") as f:
                models = json.load(f)
            if not isinstance(models, dict):
                models = {}
        except Exception:
            models = {}
    providers = models.setdefault("providers", {})
    if not isinstance(providers, dict):
        providers = models["providers"] = {}
    providers[provider] = {
        "baseUrl": base_url,
        "api": "openai-completions",
        "apiKey": "$" + api_key_env(provider),
        "models": [{"id": model, "name": model}],
    }
    with open(mp, "w", encoding="utf-8") as f:
        json.dump(models, f, ensure_ascii=False, indent=2)

    # Pi 只会去 PATH 里找第一个 bash.exe，而 Windows 自带的那个是 WSL 启动器。
    # shellPath 优先级最高，直接写死成本机真正能跑的那一个。
    sp = os.path.join(AGENT_DIR, "settings.json")
    data = {}
    if os.path.exists(sp):
        try:
            with open(sp, encoding="utf-8") as f:
                data = json.load(f)
            if not isinstance(data, dict):
                data = {}
        except Exception:
            data = {}
    if bash:
        data["shellPath"] = bash
    with open(sp, "w", encoding="utf-8") as f:
        json.dump(data, f, ensure_ascii=False, indent=2)


def build_env(cfg):
    """Pi 子进程的环境：配置目录、key、PATH 上的 coreutils。"""
    provider = provider_of(cfg)
    env = dict(os.environ, NO_COLOR="1", FORCE_COLOR="0")
    env["PI_CODING_AGENT_DIR"] = AGENT_DIR
    env["PI_SKIP_VERSION_CHECK"] = "1"
    env[api_key_env(provider)] = cfg["key"]
    if BASH:
        env["PATH"] = os.pathsep.join(bash_dirs(BASH) + [env.get("PATH", "")])
        env["SHELL"] = BASH
    return env


def build_cmd(prompt, cfg, sid, verbose):
    cmd = [NODE, CLI, "-p", "--mode", "json", "--session-id", sid,
           "--provider", provider_of(cfg), "--model", model_of(cfg)]
    level = thinking_level(cfg, force=verbose)
    if level:
        cmd += ["--thinking", level]
    cmd.append(prompt)
    return cmd


# ────────────────────────── 事件流 → 人看的输出 ──────────────────────────
def brief(name, args):
    """把一次工具调用压成一行。命令里的 cd 前缀省掉——每轮都在 stage/ 里。"""
    if name == "bash":
        cmd = (args.get("command") or "").replace("\n", " ")
        cmd = re.sub(r"^\s*cd\s+\S+\s*&&\s*", "", cmd)      # 去掉冗长的 cd 前缀
        cmd = re.sub(r"^cd\s+\S+\s+", "", cmd)
        return cmd.strip()
    return args.get("path") or ""


def text_of(res):
    """工具返回值有好几种形状，统一抠出字符串。"""
    try:
        sc = res.get("structuredContent")
        if isinstance(sc, dict) and isinstance(sc.get("output"), str):
            return sc["output"]
        if isinstance(sc, str):
            return sc
        parts = res.get("content") or []
        if isinstance(parts, list):
            return "".join(c.get("text", "") for c in parts if isinstance(c, dict))
    except Exception:
        pass
    return ""


def _content_text(msg):
    """message.content 可能是字符串，也可能是 [{type:text,text}] 数组。"""
    c = msg.get("content")
    if isinstance(c, list):
        return "".join(x.get("text", "") for x in c
                       if isinstance(x, dict) and x.get("type") == "text")
    return c if isinstance(c, str) else ""


def noise_line(s):
    """ls -la 里的"total N"和 "." / ".." 行没有信息量。

    普通模式只给工具结果留几行位置，被这些装饰行占掉就等于什么都没显示——
    观众只看到 "total 24"，然后模型开始叨叨文件名和字节数，看着就像在编。
    """
    if re.match(r"^total\s+\d+$", s):
        return True
    return bool(re.search(r"\s\.{1,2}$", s))      # 行尾是 . 或 ..


def ask(prompt, cfg, sid, verbose=False):
    """跑一轮：把 prompt 交给 Pi，边跑边把事件翻译成人话，返回最终回答。

    verbose=False 只看动作和结论；verbose=True 连思考、完整命令、完整返回一起摊开。
    """
    if not NODE:
        print("  [!] 找不到 node.exe，没法启动 agent。")
        return ""
    if not os.path.isfile(CLI):
        print(f"  [!] 找不到 Pi 的 CLI：{CLI}")
        print("      先在项目目录里执行一次 npm install。")
        return ""

    cmd = build_cmd(prompt, cfg, sid, verbose)
    try:
        proc = subprocess.Popen(cmd, cwd=STAGE, env=build_env(cfg),
                                stdin=subprocess.DEVNULL,
                                stdout=subprocess.PIPE, stderr=subprocess.STDOUT,
                                text=True, encoding="utf-8", errors="replace",
                                bufsize=1)
    except (FileNotFoundError, OSError) as e:
        print(f"  [!] 起不来：{e}")
        print(f"      node = {NODE}")
        return ""

    answer = ""
    streamed = []            # 最后一段流式正文，用来判断还要不要再打一遍
    in_think = False
    in_text = False
    n_tool = 0
    stray = []               # 不是 JSON 的行（Pi 的报错、崩溃栈）不能扔

    # 逐行读 stdout。子进程异常退出时迭代器会自然结束，不会抛错。
    for raw in proc.stdout:
        line = raw.rstrip("\r\n")
        if not line.strip().startswith("{"):
            if line.strip():
                stray.append(line.strip())
            continue
        try:
            ev = json.loads(line)
        except Exception:
            stray.append(line.strip())
            continue
        kind = ev.get("type")

        # ── 流式内容：思考 / 正文（只有调试模式打正文，普通模式最后统一打）──
        if kind == "message_update" and verbose:
            ame = ev.get("assistantMessageEvent") or {}
            t = ame.get("type")
            if t == "thinking_start":
                print("\n  ┌─ 思考 " + "─" * 52)
                print("  │ ", end="", flush=True)
                in_think = True
            elif t == "thinking_delta" and in_think:
                print(str(ame.get("delta", "")).replace("\n", "\n  │ "),
                      end="", flush=True)
            elif t == "thinking_end":
                if in_think:
                    print()
                    print("  └" + "─" * 58)
                    in_think = False
            elif t == "text_delta":
                if not in_text:
                    print("\n  ┌─ 回复 " + "─" * 52)
                    print("  │ ", end="", flush=True)
                    in_text = True
                d = str(ame.get("delta", ""))
                streamed.append(d)
                print(d.replace("\n", "\n  │ "), end="", flush=True)

        # ── 工具调用开始 ──────────────────────────────────
        elif kind == "tool_execution_start":
            if in_text:
                print()
                print("  └" + "─" * 58)
                in_text = False
                streamed = []        # 新的工具调用打断了上一段正文
            n_tool += 1
            name = ev.get("toolName", "")
            args = ev.get("args", {}) or {}
            if verbose:
                print(f"\n  ▸ [{n_tool}] 调用 {TOOL.get(name, name)} ({name})")
                if name == "bash":
                    print("  │ $ " + str(args.get("command", "")).replace("\n", "\n  │   "))
                else:
                    for k, v in args.items():
                        body = str(v).replace("\n", "\n  │     ")
                        print(f"  │ {k}: {body[:800]}")
            else:
                print(f"\n  ▸ {TOOL.get(name, name)} {brief(name, args)[:64]}")

        # ── 工具调用结束 ──────────────────────────────────
        elif kind == "tool_execution_end":
            out = text_of(ev.get("result", {}))
            bad = ev.get("isError")
            if verbose:
                dur = ev.get("durationMs")
                flag = "失败" if bad else "完成"
                if dur is not None:
                    flag += f" · {dur} ms"
                print(f"  ◂ [{n_tool}] {flag}")
                lines = out.splitlines()
                for ln in lines[:24]:
                    print("  │ " + ln[:160])
                if len(lines) > 24:
                    print(f"  │ …（还有 {len(lines) - 24} 行，已省略）")
            else:
                lines = [x.strip() for x in out.splitlines() if x.strip()]
                if bad:
                    print(f"    ✗ {lines[0][:76] if lines else '失败'}")
                elif lines:
                    # 只打第一行等于没打：ls 的第一行永远是 "total N"。
                    # 挑掉装饰行，让人看得出"它确实看到了东西"——否则模型说
                    # 什么都像是在编，而这恰好是这套 demo 要证明的反面。
                    core = [l for l in lines if not noise_line(l)] or lines
                    for ln in core[:3]:
                        print(f"    {ln[:76]}")
                    if len(core) > 3:
                        print(f"    …（返回 {len(lines)} 行，这里只列开头几条；"
                              f"调试模式可看全部）")

        # ── 最终回答 ──────────────────────────────────────
        elif kind == "message_end":
            msg = ev.get("message", {})
            if msg.get("role") != "assistant":
                continue
            c = _content_text(msg)
            if c.strip():
                answer = c

    if in_text or in_think:
        print()
        print("  └" + "─" * 58)

    try:
        proc.wait(timeout=15)
    except subprocess.TimeoutExpired:
        print("\n  [!] agent 进程没有按时退出，强制结束本次任务。")
        proc.kill()
        proc.wait()

    if verbose:
        print(f"\n  ── 本轮共 {n_tool} 次工具调用 ──")

    if answer.strip():
        # 调试模式已经把正文流式打过了，就别再原样重复一遍
        if not (verbose and "".join(streamed).strip() == answer.strip()):
            print("\n" + answer.strip() + "\n")
    elif stray:
        print("\n  [!] 这一轮没拿到回答。Pi 的原始输出（最后几行）：")
        for s in stray[-6:]:
            print("  │ " + s[:160])
        print("      常见原因：provider 或 model 名写错、key 失效、网络不通。")
    return answer


# ────────────────────────── 入口 ──────────────────────────
def choose_mode():
    """启动前问一句：要不要进调试模式。

    直接回车或者 EOF（比如管道喂进来的）都当"否"，不会卡住演示。
    """
    print("要进入调试模式吗？")
    print("  是 —— 显示模型的思考过程、每一次工具调用和完整命令")
    print("  否 —— 只看它做了什么，最后给结论")
    try:
        ans = input("输入 Y 进入调试模式，直接回车跳过：").strip().lower()
    except (EOFError, KeyboardInterrupt):
        print()
        return False
    return ans in ("y", "yes", "是")


def selfcheck():
    """体检：三件事齐不齐、key 有没有填、配置能不能写。不联网、不花钱。"""
    ok = True
    print("环境体检")
    print("─" * 56)
    print(f"  python   {sys.version.split()[0]}  ({sys.executable})")
    print(f"  node     {NODE or '未找到'}")
    ok &= bool(NODE)
    print(f"  bash     {BASH or '未找到'}")
    if BASH:
        print(f"           coreutils PATH: {os.pathsep.join(bash_dirs(BASH))}")
    ok &= bool(BASH)
    print(f"  Pi CLI   {'找到' if os.path.isfile(CLI) else '未找到：' + CLI}")
    ok &= os.path.isfile(CLI)

    cfg = load_cfg()
    cd = cfg.get("_diag") or {}
    has_key = bool(cfg["key"]) and not PLACEHOLDER_HINT.search(cfg["key"])
    print(f"  key.txt  {'已填 key ' + mask_key(cfg['key']) if has_key else '缺 key（3_chat 会拦下来）'}"
          f"   provider={provider_of(cfg)}  model={model_of(cfg)}")
    if cd.get("exists") is not None:
        extra = f"{cd.get('bytes', 0)} 字节，{cd.get('encoding') or '编码未知'}"
        if cd.get("unknown"):
            extra += f"，{len(cd['unknown'])} 行没认出来"
        print(f"           来源 {os.path.basename(cd.get('path', '')) or '？'}（{extra}）")
    if cd.get("adopted"):
        print(f"           注意：key.txt 是空的，实际读的是「{cd['adopted']}」")
    print(f"  配置目录 {'可写' if os.access(HERE, os.W_OK) else '不可写'}")
    print("─" * 56)
    print("  结论：" + ("可以开始演示" if ok and has_key else
                       "缺组件，见上面标'未找到'的行" if not ok else
                       "缺 key：双击 4_setkey.cmd 粘一遍（比手改记事本稳）"))
    return 0 if (ok and has_key) else 1


def main(argv=None):
    ap = argparse.ArgumentParser(description="和 harness 里的 agent 对话")
    ap.add_argument("-d", "--debug", action="store_true", help="直接进调试模式，不问 Y/N")
    ap.add_argument("-q", "--once", metavar="PROMPT", help="只跑这一句就退出")
    ap.add_argument("-s", "--session", metavar="ID", help="固定会话 id（默认每次新建）")
    ap.add_argument("--selfcheck", action="store_true", help="只体检环境")
    ap.add_argument("--set-key", action="store_true", help="交互式写入 key.txt（推荐）")
    args = ap.parse_args(argv)
    try:
        return _main(args)
    except KeyboardInterrupt:
        print("\n\n已中断。")
        return 130
    except Exception as e:
        # 真出了没预料到的错，也不能让窗口一闪就关——把现场留给人看。
        print("\n[!] 程序出错了，但没有直接闪退：")
        print(f"    {type(e).__name__}: {e}")
        print("    把上面这段发给开发者，或者对照 README 的常见问题排查。")
        return 1


def _main(args):
    resolve_runtime()
    if args.set_key:
        return set_key_interactive()
    if args.selfcheck:
        return selfcheck()

    if not NODE:
        print("找不到 node.exe。装一个 Node.js，或者把它的目录加到 PATH 里。")
        return 1
    if not BASH:
        print("找不到 bash.exe。装一个 Git for Windows 就行。")
        return 1
    if not os.path.isfile(CLI):
        print(f"找不到 Pi 的 CLI：{CLI}")
        print("先在项目目录里执行一次 npm install。")
        return 1
    cfg = load_cfg()
    diag = cfg.get("_diag") or {}
    if not cfg["key"] or PLACEHOLDER_HINT.search(cfg["key"]):
        for line in key_trouble_lines(cfg):
            print(line)
        return 1
    if diag.get("adopted"):
        print(f"  [i] key.txt 本身是空的，这次用了同目录「{diag['adopted']}」里的 key。")
        print("      建议把那个文件改名回 key.txt，免得下次又踩同一个坑。")
    try:
        ensure_agent_dir(cfg, BASH)
    except OSError as e:
        print(f"写配置失败（磁盘满？目录只读？）：{e}")
        return 1

    sid = args.session or f"demo{int(time.time())}"    # 默认每次启动都是全新对话

    if args.once is not None:
        ask(args.once, cfg, sid, verbose=args.debug)
        return 0

    debug = args.debug or choose_mode()
    print()
    print("和 agent 对话。输入 quit 退出。")
    print(f"  provider = {provider_of(cfg)}   model = {model_of(cfg)}")
    print(f"  会话 = {sid}（全新，不带上一轮的记忆）")
    print(f"  模式 = {'调试（显示思考与全部工具细节）' if debug else '普通（只看动作和结论）'}\n")

    while True:
        try:
            q = input("> ").strip()
        except (EOFError, KeyboardInterrupt):
            print()
            break
        if not q:
            continue
        if q.lower() in ("quit", "exit", "q"):
            break
        print()
        try:
            ask(q, cfg, sid, verbose=debug)
        except Exception as e:
            print(f"\n  [!] 这一轮出错了：{type(e).__name__}: {e}")
            print("  可以继续输入下一句，或输入 quit 退出。")
        print()
    return 0


if __name__ == "__main__":
    sys.exit(main())

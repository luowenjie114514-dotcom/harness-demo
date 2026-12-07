#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
clear.py —— 清空待整理区

只动 stage/workspace 这一个目录，外面的东西一概不碰。
"""

import os
import shutil
import sys

if sys.platform == "win32":
    sys.stdout.reconfigure(encoding="utf-8")

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.join(HERE, "stage", "workspace")


def count():
    return sum(len(f) for _, _, f in os.walk(ROOT))


def _inside(path, root):
    """路径必须真的落在 root 里面。

    以前是 assert + startswith：assert 在 python -O 下整条消失，
    startswith 又会把 .../workspace2 当成 .../workspace 里面。
    """
    p = os.path.normcase(os.path.abspath(path))
    r = os.path.normcase(os.path.abspath(root))
    try:
        return os.path.commonpath([p, r]) == r
    except ValueError:          # 不同盘符
        return False


def main():
    if not os.path.isdir(ROOT):
        print("待整理区不存在，什么都不用做。")
        return 0

    if not _inside(ROOT, os.path.join(HERE, "stage")):
        print(f"待整理区不在预期位置，拒绝操作：{ROOT}")
        return 1

    n = count()
    if n == 0:
        print("待整理区已经是空的。")
        return 0

    print(f"待整理区里有 {n} 个文件。")
    try:
        ans = input("全部删掉？输入 y 确认：").strip().lower()
    except (EOFError, KeyboardInterrupt):
        print("\n没动。")
        return 0

    if ans != "y":
        print("没动。")
        return 0

    shutil.rmtree(ROOT)
    os.makedirs(ROOT)
    print(f"已清空，删掉 {n} 个文件。")
    return 0


if __name__ == "__main__":
    sys.exit(main())

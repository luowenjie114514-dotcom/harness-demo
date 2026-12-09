# harness-demo

一个能自己整理文件夹的 agent 演示。

模型不靠猜——它用 shell 去看、去数、去核对，最后给一句话报告。
用来讲 harness 是什么：**工具 + 循环 + 回传 + 核对**。

## 三步跑起来

| 双击 | 做什么 |
|---|---|
| `4_setkey.cmd` | 粘上 API key（只改 `key.txt` 里一行） |
| `1_make.cmd` | 往 `stage/workspace/` 铺 45 个乱文件 |
| `3_chat.cmd` | 输入 `这个文件夹有点乱，根据用途分类` |

用完双击 `2_clear.cmd` 清场。

发行包（`harness-demo-*-test.zip`）里带着 node、Git Bash、Python，目标机什么都不用装。

## 它守的五条规矩

写在 `stage/AGENTS.md`，每轮自动读：

1. 不许删，只能移。
2. 移动前先看目标有没有同名，有就停下报告。永远不覆盖。
3. 动手前后各数一次文件，对不上就停。
4. 后缀不等于内容。看不准的放进 `待确认/`，并说明理由。
5. 最后用一句话报告：移了多少、现在多少、哪几个没动、为什么。

演示数据里的文件不是随便造的：有后缀和内容不符的，有 0 字节的残留，有同名的冲突，
都是刻意的。它会自己发现，并在报告里说出来。

## 文件

```
1_make.cmd  2_clear.cmd  3_chat.cmd  4_setkey.cmd   双击入口
chat.py          对话外壳，驱动 Pi 的 --mode json 事件流
make_mess.py     生成演示数据（45 个文件 + 2 个子目录）
clear.py         清空待整理区
folder_agent.py  另写的 12 行 harness，离线复现同一套循环
tests/selftest.py  64 条断言，不联网、不花钱
stage/AGENTS.md    五条规矩
stage/workspace/   待整理区，唯一允许改动的目录
```

## 许可

本项目以 **MIT** 发布，全文见 `LICENSE`。

基于 [Pi](https://github.com/earendil-works/pi)（MIT，© 2026 Earendil Inc.）构建，调用其 CLI，不修改源码。
发行包内含 Git for Windows（GPL-2.0）、Node.js（MIT）、Python（PSF-2.0）的副本；
第三方组件与各自许可证的位置见 `THIRD-PARTY-NOTICES.md`。

改动记录见 `OPTIMIZATION.md`，完整用法见 `使用说明.md`。

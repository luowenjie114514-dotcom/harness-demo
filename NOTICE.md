# 来源说明 / NOTICE

本项目自身以 **MIT** 许可证发布，全文见同目录 `LICENSE`。
随附的第三方组件及其许可证见 `THIRD-PARTY-NOTICES.md`。

## 本项目修改自 Pi

Harness 驱动的 Agent（《人工智能通识》课程综合设计 · 小组作业）
在 Pi 的基础上构建。

**上游项目**：Pi（pi-coding-agent）
**仓库**：https://github.com/earendil-works/pi
**包名**：@earendil-works/pi-coding-agent
**许可证**：MIT License

本项目**没有修改 Pi 的源码**，只是调用它的 CLI 接口
（`node node_modules/@earendil-works/pi-coding-agent/dist/bundle/cli.js`），
在它外面加了一层中文对话外壳、调试模式、可移植运行时和演示数据。

Pi 的 MIT 许可证全文见 `node_modules/@earendil-works/pi-coding-agent/LICENSE`
（发行包中位置相同）。

---

## DeepSeek 参与开发

本项目在开发过程中使用 DeepSeek 模型辅助，范围包括：

- 代码实现与重构（`chat.py` 的调试模式、shell 解析修复、provider 配置生成）
- 问题排查（WSL bash 误用、Git Bash shim 机制、GitHub API 空仓库限制）
- 文档撰写（README、演示稿指导、素材指导、原理图规格）

人类成员负责：需求定义、方案决策、实机验证、内容审核与最终定稿。

论文/答辩引用时请如实说明 AI 参与的边界。

---

## 第三方组件

| 组件 | 用途 | 许可证 |
|---|---|---|
| Pi / pi-coding-agent | agent 循环与工具系统 | MIT（© 2026 Earendil Inc.） |
| Node.js | 运行时 | MIT |
| Git for Windows（PortableGit） | Git Bash 与 coreutils | GPL-2.0 |
| Python（embeddable） | 脚本运行时 | PSF-2.0 |
| 其余 npm 依赖（127 个） | 间接依赖 | 全部为宽松协议，无 copyleft |

发行包内含上述运行时的二进制副本。各组件许可证全文的位置、以及 127 个 npm 依赖的逐项
清单，见 **`THIRD-PARTY-NOTICES.md`**；运行时自身的许可证文件随副本保留在：

```
runtime/git/LICENSE.txt        GPL-2.0（Git for Windows）
runtime/node/LICENSE           MIT（Node.js）
runtime/python/LICENSE.txt     PSF-2.0（Python）
```

关于 Git for Windows 的 GPL-2.0：本项目是用 `subprocess` **启动** `bash.exe`，
不链接、不修改它的源码，属于 GPLv2 第 2 条末段的单纯聚合（mere aggregation），
不构成衍生作品，因此不会使本项目受 GPL 约束。说明见 `THIRD-PARTY-NOTICES.md` 第一节。
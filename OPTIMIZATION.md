# 优化说明（v1.0 → v1.1）

这次只动代码和配置，**没有改演示设计**：`AGENTS.md` 的五条规矩、12 行 loop、三个 `.cmd` 入口、演示数据里埋的四个坑，全部原样保留。改的是"壳"里那些会在演示当天咬人的地方。

验证方式：新增的 `tests/selftest.py` 46 条断言全过（临时目录里跑完整 生成→整理→清空 流程，并用假 CLI 测事件流渲染），真实 workspace 上手工跑通一遍。**未验证**：真实模型调用——这份代码没有 `node_modules/` 也没有 key，所以 `chat.py` 的联网路径是用假 CLI 按 Pi 的 `--mode json` 协议喂事件测的，换到有 key 的机器上仍建议先跑一次 `3_chat.cmd`。

---

## 一、修掉的真问题（按"会怎么坏事"排序）

### 1. Pi 的报错被静默吞掉

```python
if not raw.startswith("{"):
    continue          # ← 旧代码
```

`--mode json` 只保证"事件行是 JSON"，不保证"全是 JSON"。provider 写错、key 失效、崩溃栈，都是裸文本。旧代码把这行直接 `continue` 掉，于是普通模式下 API 报错时**屏幕上一个字都没有**，用户看到的是"每轮都很慢"或"卡死"。`stderr` 也被 `STDOUT` 合并进同一个管道，一起被丢掉。

现在非 JSON 行收进 `stray`，这一轮没拿到回答时回放最后 6 行并给排查方向；有回答时不打印（不污染演示画面）。

### 2. 调试模式把最终回答打两遍

`ask_debug()` 流式打完 `┌─ 回复` 之后，`_main()` 又把 `ans` 原样打印一次。演示时最显眼的那个结论会重复出现两遍。

现在记录最后一段流式正文，和 `message_end` 里的文本比对，相同就不再打。

### 3. `folder_agent.py` 的 mock 在作弊

文件开头的注释写"它做的每个决定，都只依赖它真正看到过的东西"，但 `build_plan()` 实际是：

```python
for n in sorted(os.listdir(ROOT)):      # 直接摸硬盘
    if os.path.getsize(safe(n)) == 0:   # 直接摸硬盘
```

这等于把"观测驱动"这个论点自己拆了。如果这段代码是拿来讲 harness 的，那它讲的恰恰是反面。

现在 mock 只能读 `ls` / `head` / `count` 三个工具返回的文本：`parse_ls()` 把清单还原成 `(名字, 字节数)`，`parse_head()` 从 `发票2024.pdf 前 4 字节：89 50 4E 47` 里认出 PNG，`parse_count()` 拿到前后两次计数。整条决策链上没有一处 `os.listdir` / `open` / `getsize`。

顺手修掉的两处行为：

- 0 字节的 `~$课件.docx` 以前是"静默跳过"，现在按 `AGENTS.md` 第 4 条放进 `待确认/`，并在报告里说明理由——离线版和真 agent 的行为终于一致了
- 报告里"动了多少 / 前后多少 / 哪些没动"三个数字，改成从 `count` 观测里取，不再自己重算；`.mp3` 也从"视频"改归"音频"

### 4. 路径守卫两处都不牢

```python
assert os.path.abspath(ROOT).startswith(HERE), "拒绝操作..."
```

两个问题：`assert` 在 `python -O` 下整条消失（这条检查原本是"绝不能删错目录"的最后一道闸）；`startswith` 是纯字符串比较，`.../workspace2` 会被判成"在 `.../workspace` 里面"。

三个脚本统一换成 `normcase + commonpath` 比较，不再用 `assert` 做安全判断。

### 5. 两份 90% 相同的事件循环

`ask_debug()` 和 `ask_quiet()` 各自复制了一遍 `Popen`、环境变量拼装、逐行解析、`message_end` 提取。536 行里大概 90 行是重复的，改一处（比如事件类型判断）很容易漏另一处。

合并成 `ask(prompt, cfg, sid, verbose=False)`，`verbose` 只控制"多打多少"，解析只走一遍；`build_env()` / `build_cmd()` 也各自抽出来一份。

### 6. `models.json` 每次启动被整体覆盖

旧版 `ensure_agent_dir()` 无条件 `json.dump(models)`，把用户手工加进 `models.json` 的其它 provider 全抹掉。改成读出来、只覆盖 `key.txt` 里那一个 provider 再写回。

### 7. `bash_dirs()` 的路径推算靠层数硬猜

```python
gitroot = os.path.dirname(os.path.dirname(d))   # ...\git\bin -> ...\git   ✅
                                                # ...\git\usr\bin -> ...\git\usr  ❌
```

`find_bash()` 的候选里两种落点都有（`git\bin\bash.exe` 和 `git\usr\bin\bash.exe`），后一种会算出 `git\usr\usr\bin` 这个不存在的目录，`find` / `wc` / `md5sum` 就找不到。改成往上找到第一个含 `usr\bin` 的目录，两种落点都对；且不重复添加已在 PATH 里的目录。

### 8. `.gitignore` 编码损坏

文件里混着 UTF-8 和 GBK 字节，末尾还有 U+FFFD 替换字符和一段乱码注释——大概是某次编码往返写坏的。文件本身仍然能用（git 只认模式行），但中文注释在编辑器里是乱码。重写成干净的 UTF-8。

### 9. `package.json` 还是脚手架默认值

`main: index.js`（不存在）、`license: ISC`（上游是 MIT）、`test` 直接 `exit 1`。改成真实脚本：`npm run make / clear / chat / selfcheck / offline / test`，`private: true`，`engines.node >= 18`。

### 10. docx / xlsx / pptx / zip 解不开（README 自己列的已知限制）

旧版 `MAGIC` 只写 `PK\x03\x04` 四个字节，`unzip` 必然失败——agent 一解压就报错，可能顺手把整个"文档"塞进 `待确认`，演示结论就歪了。

现在用 `zipfile` 生成最小合法容器（`word/document.xml`、`xl/worksheets/sheet1.xml`、`ppt/slides/slide1.xml`、包内 `数据说明.txt`），**时间戳固定**，同一文件每次生成的字节完全一致，`md5sum` 找重复演示可以复现。实测 11 个容器全部 `testzip()` 通过。

`.bak` 仍然是故意损坏的 gzip 流——那是坑，不是 bug，没动。

### 11. `thinking` 档位写错会直接砸到 Pi 脸上

`tag=minimal` 之类的手误会被原样拼进 `--thinking`，Pi 报错，用户看到一行 traceback。现在本地白名单校验（`off/minimal/low/medium/high/xhigh/max`），不认识就提示并略过这一档。

---

## 二、结构性改进

**运行时路径懒加载。** 旧版 `import chat` 会立刻执行 `find_node()` + `find_bash()`，而 `find_bash()` 要真的启动一次 `bash -c "echo __BASH_OK__"` 来验证。副作用：任何想复用其中纯函数的代码（测试、脚本、未来的 GUI 壳）都得先付一次子进程开销。改成 `resolve_runtime()` 在 `main()` 里显式调用。

**新增 `tests/selftest.py`（313 行，纯标准库）。** 它把四个脚本拷进临时目录再跑——因为所有路径都相对脚本位置算，拷过去就能在隔离环境里完整验证：

1. 路径守卫（含 `workspace2` 误判这个具体回归点）
2. 生成 45 个文件、docx/xlsx 真能解压、假 PDF 头是 PNG、0 字节存在
3. 离线 agent 整理后总数不变、假 PDF 进了 `图片/`、0 字节进了 `待确认/`
4. 重复运行不炸、不清空
5. `clear.py` 答 n 不删、答 y 清空
6. key.txt 的 BOM / GBK 解析、思考档位、`brief`、`text_of`、`bash_dirs` 两种落点、`models.json` 合并
7. 用假 CLI 按真实事件协议喂 `ask()`：普通/调试两种输出、回答不重复、只有报错时不静默

**新增命令行参数**：`--selfcheck`（只体检环境，不联网不花钱）、`--debug`（跳过 Y/N）、`--once "指令"`（录屏/脚本用）、`--session ID`。交互行为一字未改，双击 `3_chat.cmd` 还是老样子。

**新增 `.gitattributes`**：标注二进制、屏蔽三个大目录。**没有**加 `* text=auto eol=lf`——那会把全仓库文件重新归一化，diff 全是换行噪音，和这次的功能改动混在一起没法看。要统一换行请单独做一次 `git add --renormalize .` 并单独提交。

---

## 三、有意没动的

| 东西 | 为什么不动 |
|---|---|
| `stage/AGENTS.md` 五条规矩 | 整个演示的核心，改一个字行为就变，是要留给做对比实验的 |
| `folder_agent.py` 的 12 行 `loop()` | 教学卖点，行数就是论点。只加了 `max_steps`（24，因为多核对了 5 个 pdf 的步骤） |
| 三个 `.cmd` | 纯 ASCII、`chcp 65001`、`%~dp0` 这些坑都踩过了，动它没收益 |
| 演示数据里四个坑 | 假 PDF、0 字节、损坏 gzip、同名不同内容——这是演示素材 |
| `runtime/` 打包方案 | 286MB 便携包是交付形态，不在代码优化范围 |

---

## 四、文件清单

| 文件 | 变化 |
|---|---|
| `chat.py` | 534 → 968 行。合并两份事件循环、修重复打印、修报错吞没、懒加载、配置合并、`bash_dirs`、白名单、CLI 参数、`--selfcheck`、key 读取重写、`--set-key` |
| `folder_agent.py` | 187 → 298 行。mock 改为纯观测驱动、路径守卫、0 字节进待确认、音频桶、报告取观测数字 |
| `make_mess.py` | 175 → 324 行。真实 OOXML/ZIP 容器、固定时间戳、路径守卫、去掉未使用的 `PNG_1PX`、`seed` 收进 `build()` |
| `clear.py` | 54 → 70 行。路径守卫 |
| `tests/selftest.py` | 新增，357 行，61 条断言 |
| `4_setkey.cmd` | 新增。交互式填 key，免开记事本 |
| `.gitignore` | 重写（编码修复） |
| `.gitattributes` | 新增 |
| `package.json` | 元数据与脚本 |
| `README.md` / `使用说明.md` / `APIKEY配置教程.txt` / `key.txt` | 同步改动：已知限制、目录结构、命令行参数、自测入口、填 key 的新入口 |

---

## 四点五、"填了 key 却说 key= 是空的"

这是分发出去之后收到的最典型反馈，根子在 `load_cfg()` 的读法：

```python
for enc in ("utf-8-sig", "gbk"):     # 旧
```

记事本「另存为」选 Unicode 会把文件存成 **UTF-16**，而 UTF-16 的字节在 UTF-8 下"刚好合法"
（ASCII 字符后面跟一个 `\x00`，`\x00` 是合法的 UTF-8 字符），所以 `utf-8-sig` **解码成功、不抛异常**，
拿到的是 `k\0e\0y\0=\0…` 这样的字符串。字段名永远匹配不上，最后落到 `cfg["key"] == ""`，
于是报"key= 是空的"。用户按提示反复打开、反复保存，怎么都填不进去。

同一类坑还有四种，之前都表现为同一句误导性报错：

| 用户怎么填的 | 旧行为 | 现在 |
|---|---|---|
| 记事本存成 UTF-16（带/不带 BOM） | 静默解成乱码 → 报"空" | 按 BOM / NUL 分布判定 UTF-16 LE/BE，正确读出 |
| 中文输入法把 `=` 打成全角 `＝` | 认不出 `key＝sk-…` | NFKC 归一半角；`key:`、`key：` 也认 |
| 资源管理器隐藏扩展名，存成 `key.txt.txt` | 报"空"（真件就在旁边） | 自动改用那份，并提示改名 |
| 整行前面多了 `#`，变成注释 | 报"空"，不说是哪行 | 报错时点名行号和内容 |
| 从网页复制带进零宽字符 / 全角空格 | key 带脏字符 → 401 | 写入与读取时都清掉 |
| 留着教程里的 `key=sk-xxx` 没换 | 拿占位符去请求 → 401 | 识别占位符，报"这不是真 key" |

配套做了两件事：

1. **报错从"一句笼统"变成"分五种情况说清"**。现在会明确告诉你是"文件 0 字节（没保存）"、
   "key= 这一行是空的"、"整个文件没有 key= 这一行"、"这行被注释掉了"，还是"填的是占位符"，
   并附上读到的字节数、判定的编码。`--selfcheck` 里也多了 `来源 key.txt（285 字节，UTF-8）` 这一行。
2. **加了 `4_setkey.cmd`（`python chat.py --set-key`）**：把 key 粘进去回车就写好，
   只改 `key=` 那一行、统一存 UTF-8。编码问题从源头上不再发生。

`tests/selftest.py` 里新增 15 条断言专门盯这一组（UTF-16 LE/BE 带不带 BOM、全角等号、冒号、
中文别名 `密钥=`、引号、零宽字符、空格、注释、0 字节、占位符、`key.txt.txt` 兜底）。

---

## 四点六、"它怎么会知道文件内容？这不是提示词污染吗"

一个真实反馈：刚启动、只说了句 `hi`，agent 就报出"3438 字节的 pdf/png 很可能是同一张图"、
"12000 字节的 exe 也可能是假的"，还点名 `~$课件.docx`、`下载失败.tmp`、`备份_旧版.bak`。
而界面上只显示了 `total 24`。

**不是污染，是显示问题。** 那几个数字在磁盘上一一对得上：

| agent 说的 | 磁盘上的事实 |
|---|---|
| 3438 字节的 pdf/png 是同一张图 | 磁盘上有 **7 个** 3438 字节文件，全是同一张 PNG；`发票2024.pdf` 的内容其实是 PNG（`make_mess.py` 埋的坑） |
| 12000 字节的 exe 是假的 | `Setup_Chrome_v127.exe`、`python-3.12.4-amd64.exe` 都是 12000 字节 |
| 三个"怪东西" | 三个文件都真实存在 |

它执行了 `ls -la workspace | head -50`，**返回 46 行，它全看到了**。而普通模式的渲染是：

```python
print(f"    {lines[0][:76]}")      # 只打第一行
```

`ls -la` 的第一行永远是 `total N`。于是"它看到 46 行"在界面上变成了"它看到 1 行"，
模型后面说的每一句都失去依据，看起来就是幻觉或提示词污染。对一个要证明
"每个决定只依赖观测到的东西"的 demo 来说，这是**致命**的自我拆台。

修法：

1. 普通模式跳过装饰行（`total N`、行尾是 `.` / `..` 的目录行），显示开头 3 条实质内容，
   并标明 `…（返回 46 行，这里只列开头几条；调试模式可看全部）`。调试模式仍显示全部原始输出。
2. 启动时多打一行 `会话 = demo1765…（全新，不带上一轮的记忆）`。`demo` 后面是启动时间戳，
   每次不同；配合"每轮只自动读 `stage/AGENTS.md`"这条说明，"有没有前置记忆"当场就能排除。

顺带核实过：`stage/AGENTS.md` 只有五条行为规矩，没有演示数据细节；`.pi-agent/` 里没有
`sessions/` 目录（无历史录像）；`~/.pi/AGENTS.md` 和 `~/AGENTS.md` 都不存在。
也就是说除了那五条规矩，没有别的东西被注入。

`tests/selftest.py` 里新增 3 条断言，把假 CLI 的返回改成 `ls -la` 的形状（前两行是
`total N` 和 `.` / `..`），确保"实质行能显示""装饰行被跳过""截断时标出总行数"不回归。

---

## 四点七、演示包里为什么把文档全删了

顺着上一条继续追：模型那些"先验知识"如果真存在，最可能的来源不是 `AGENTS.md`，是**包里的文档**。
`stage/` 的上一级就是项目根，agent 有 bash，`cat ../README.md` 一次就够。而实测统计：

| 文件 | 写着答案的行数 |
|---|---|
| `README.md` | 13 处（含"`发票2024.pdf` 的内容是一张合法的 1024×768 PNG"、"`~$课件.docx` 0 字节"、"`备份_旧版.bak` 内容损坏的 gzip"） |
| `OPTIMIZATION.md` | 9 处（含"磁盘上有 7 个 3438 字节文件，全是同一张 PNG"） |
| `tests/selftest.py` | 13 处（假 CLI 的样例输出直接用了 3438 / `发票2024.pdf`） |
| `使用说明.md` | 2 处 |
| `APIKEY配置教程.txt` / `NOTICE.md` / `chat.py` / `clear.py` / 四个 `.cmd` | 0 |

所以演示包（`*-test.zip`）改成只放跑得起来的东西，自有文件从 24 个降到 58 个文件里的 12 个源码/脚本 + 45 个演示数据 + `AGENTS.md`：

**删掉**：`README.md`、`使用说明.md`、`OPTIMIZATION.md`、`素材指导.md`、`HTML演示稿指导.md`、`原理图规格.md`、`slides.html`、`tests/`、`folder_agent.py`、`key.txt.example`、`package-lock.json`、`.gitignore`、`.gitattributes`

**留下**：四个 `.cmd`、`chat.py`、`make_mess.py`、`clear.py`、`stage/AGENTS.md`、`stage/workspace/`（预生成 45 个，解压即可演示）、`runtime/`、`node_modules/`、`key.txt`、`APIKEY配置教程.txt`、`NOTICE.md`（MIT 要求保留声明）、`package.json`、`怎么开始.txt`（新写的三行说明）

完整文档和测试仍打包在 `*-src.zip` 里，给老师和改代码的人。

**没解决的一个点**：`make_mess.py` 必须留（`1_make.cmd` 调它），而它就是答案生成器——里面写着每个文件的大小和假 PNG 的来源。模型没有动机去读它，但理论上能读。要彻底切断只有一条路：把 `stage/` 挪到一个干净的临时根目录再启动，让项目根从 agent 的可见树里消失。那会改动目录结构、`.pi-agent` 位置和所有路径解析，属于另一个工程，这次没做。

---

## 五、怎么复验

```bash
python tests/selftest.py      # 64 条，约 2 秒，不联网
python chat.py --selfcheck    # 环境体检（含 key 来源与编码）
python chat.py --set-key      # 交互式填 key
python make_mess.py           # 重建 45 个演示文件
python folder_agent.py        # 离线跑一遍整理
```

最后一条的期望输出：

```
整理完成。移动 41 个文件，前后 45 → 45，对得上。核对了 6 个 pdf 的魔数，
其中 1 个后缀造假（发票2024.pdf），按内容放进了 图片/。~$课件.docx 是 0 字节，
没猜它是什么，单独放进了 待确认/。原有子目录 2024备份、课程资料 保持原样。
外部复核：45 -> 45  ✓
```

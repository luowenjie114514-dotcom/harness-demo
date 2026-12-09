# 第三方组件说明 / THIRD-PARTY NOTICES

本项目自身以 **MIT** 许可证发布，全文见同目录 `LICENSE`。

本文件说明发行包（`harness-demo-*-test.zip`）与源码中**随附分发的第三方作品**及其许可证。
分发本项目时请一并保留本文件。

---

## 一、随发行包分发的运行时

发行包为了免安装，把三套运行时打进了 `runtime/`。它们不是本项目的代码，版权归各自作者，
发行包里保留了各自的许可证全文。

| 组件 | 构成 | 许可证 | 许可证文本 | 源码 |
|---|---|---|---|---|
| Git for Windows（PortableGit） | bash、coreutils 等 | **GPL-2.0** | `runtime/git/LICENSE.txt` | https://github.com/git-for-windows/git |
| Node.js | node.exe | **MIT** | `runtime/node/LICENSE` | https://github.com/nodejs/node |
| Python | 3.12 embeddable（含标准库、OpenSSL、SQLite 等） | **PSF-2.0** | `runtime/python/LICENSE.txt` | https://www.python.org/ |

### 关于 GPL-2.0 的 Git for Windows

`runtime/git/` 是 Git for Windows 的二进制副本，以 **GPL-2.0** 分发。
这**不会**让本项目变成 GPL：`chat.py` 用 `subprocess` **启动** `bash.exe` 作为外部进程，
没有链接、没有修改源码、没有编译进本项目产物。按 GPLv2 第 2 条末段，这属于
*mere aggregation*（单纯聚合分发），不构成衍生作品。本项目因此可以独立地以 MIT 授权。

分发时须履行 GPL-2.0 义务：随附许可证全文（已在 `runtime/git/LICENSE.txt`），
并声明源码获取方式（上面的仓库地址，Git for Windows 每个版本都发布对应源码包）。

**如果你不想承担这项义务**：删掉 `runtime/git/` 即可。`chat.py` 在包内找不到 bash 时
会自动回退到系统 PATH 里的 bash（需要目标机已安装 Git for Windows）。

---

## 二、上游项目 Pi

本项目在 Pi 之上构建：调用它的 CLI，不修改其源码。

- **项目**：Pi（`@earendil-works/pi-coding-agent` 等，v1.5.2）
- **仓库**：https://github.com/earendil-works/pi
- **许可证**：MIT
- **版权**：Copyright (c) 2026 Earendil Inc.

npm 发布包内未附 LICENSE 文件，故在此附全文：

```
MIT License

Copyright (c) 2026 Earendil Inc.

Permission is hereby granted, free of charge, to any person obtaining a copy
of this software and associated documentation files (the "Software"), to deal
in the Software without restriction, including without limitation the rights
to use, copy, modify, merge, publish, distribute, sublicense, and/or sell
copies of the Software, and to permit persons to whom the Software is
furnished to do so, subject to the following conditions:

The above copyright notice and this permission notice shall be included in all
copies or substantial portions of the Software.

THE SOFTWARE IS PROVIDED "AS IS", WITHOUT WARRANTY OF ANY KIND, EXPRESS OR
IMPLIED, INCLUDING BUT NOT LIMITED TO THE WARRANTIES OF MERCHANTABILITY,
FITNESS FOR A PARTICULAR PURPOSE AND NONINFRINGEMENT. IN NO EVENT SHALL THE
AUTHORS OR COPYRIGHT HOLDERS BE LIABLE FOR ANY CLAIM, DAMAGES OR OTHER
LIABILITY, WHETHER IN AN ACTION OF CONTRACT, TORT OR OTHERWISE, ARISING FROM,
OUT OF OR IN CONNECTION WITH THE SOFTWARE OR THE USE OR OTHER DEALINGS IN THE
SOFTWARE.
```

---

## 三、npm 依赖

`node_modules/` 共 **127** 个包，许可证分布：

| 许可证 | 包数 |
|---|---|
| MIT | 52 |
| Apache-2.0 | 38 |
| BSD-3-Clause | 13 |
| MIT (Pi) | 12 |
| ISC | 6 |
| BlueOak-1.0.0 | 4 |
| Unlicense | 1 |
| 0BSD | 1 |

全部为宽松型许可证，**没有 GPL、AGPL 或任何 copyleft 依赖**，与本项目的 MIT 不冲突。

其中 **108** 个包自带许可证文件，完整文本随包保留在
`node_modules/<包名>/LICENSE*` 或 `COPYING*`，分发时请勿删除。

### 3.1 未随包附许可证文本的组件（19 个）

这些包的发布物里没有 LICENSE 文件，在此补录：

| 包 | 版本 | 许可证 |
|---|---|---|
| `@aws-sdk/credential-provider-http` | 3.972.86 | Apache-2.0 |
| `@aws-sdk/credential-provider-login` | 3.972.92 | Apache-2.0 |
| `@aws-sdk/nested-clients` | 3.998.3 | Apache-2.0 |
| `@earendil-works/pi-agent-core` | 1.5.2 | MIT (Pi) |
| `@earendil-works/pi-ai` | 1.5.2 | MIT (Pi) |
| `@earendil-works/pi-codemode` | 1.5.2 | MIT (Pi) |
| `@earendil-works/pi-coding-agent` | 1.5.2 | MIT (Pi) |
| `@earendil-works/pi-mcp` | 1.5.2 | MIT (Pi) |
| `@earendil-works/pi-schema` | 1.5.2 | MIT (Pi) |
| `@earendil-works/pi-telemetry` | 1.5.2 | MIT (Pi) |
| `@earendil-works/pi-tui` | 1.5.2 | MIT (Pi) |
| `bignumber.js` | 9.3.1 | MIT |
| `data-uri-to-buffer` | 4.0.1 | MIT |
| `pi-extension-custom-provider-anthropic` | 1.5.2 | MIT (Pi) |
| `pi-extension-custom-provider-gitlab-duo` | 1.5.2 | MIT (Pi) |
| `pi-extension-gondolin` | 1.5.2 | MIT (Pi) |
| `pi-extension-with-deps` | 1.5.2 | MIT (Pi) |
| `proxy-agent-negotiate` | 1.1.0 | MIT |
| `standardwebhooks` | 1.1.1 | MIT |

- **3 个 `@aws-sdk/*`**：Apache-2.0，全文 https://www.apache.org/licenses/LICENSE-2.0 。
  aws-sdk-js-v3 未随包提供 `NOTICE`，故不产生 Apache-2.0 第 4(d) 条的传递义务。
- **12 个 Pi 相关包**：MIT，全文见上一节。
  其中 `pi-extension-*` 的 `package.json` 未写 `license` 字段，但它们与 Pi 同版本（1.5.2）、
  同仓库，按上游 MIT 处理；如要用于商业分发，建议向上游确认。
- **4 个其它包**：MIT，文本同上节，版权行替换为各自作者
  （`bignumber.js` — MikeMcl；`data-uri-to-buffer`、`proxy-agent-negotiate` — Nathan Rajlich；
  `standardwebhooks` — Standard Webhooks 项目）。

### 3.2 完整清单

| 包 | 版本 | 许可证 |
|---|---|---|
| `@anthropic-ai/sdk` | 0.129.0 | MIT |
| `@aws-sdk/client-bedrock-runtime` | 3.1127.0 | Apache-2.0 |
| `@aws-sdk/core` | 3.981.0 | Apache-2.0 |
| `@aws-sdk/credential-provider-env` | 3.972.84 | Apache-2.0 |
| `@aws-sdk/credential-provider-http` | 3.972.86 | Apache-2.0 |
| `@aws-sdk/credential-provider-ini` | 3.973.30 | Apache-2.0 |
| `@aws-sdk/credential-provider-login` | 3.972.92 | Apache-2.0 |
| `@aws-sdk/credential-provider-node` | 3.972.97 | Apache-2.0 |
| `@aws-sdk/credential-provider-process` | 3.972.84 | Apache-2.0 |
| `@aws-sdk/credential-provider-sso` | 3.973.28 | Apache-2.0 |
| `@aws-sdk/credential-provider-web-identity` | 3.972.90 | Apache-2.0 |
| `@aws-sdk/eventstream-handler-node` | 3.972.42 | Apache-2.0 |
| `@aws-sdk/middleware-eventstream` | 3.972.38 | Apache-2.0 |
| `@aws-sdk/middleware-websocket` | 3.972.66 | Apache-2.0 |
| `@aws-sdk/nested-clients` | 3.998.3 | Apache-2.0 |
| `@aws-sdk/signature-v4-multi-region` | 3.996.52 | Apache-2.0 |
| `@aws-sdk/token-providers` | 3.1166.0 | Apache-2.0 |
| `@aws-sdk/token-providers` | 3.1127.0 | Apache-2.0 |
| `@aws-sdk/types` | 3.975.1 | Apache-2.0 |
| `@aws-sdk/xml-builder` | 3.972.43 | Apache-2.0 |
| `@aws/lambda-invoke-store` | 0.3.0 | Apache-2.0 |
| `@babel/runtime` | 7.29.14 | MIT |
| `@earendil-works/pi-agent-core` | 1.5.2 | MIT (Pi) |
| `@earendil-works/pi-ai` | 1.5.2 | MIT (Pi) |
| `@earendil-works/pi-codemode` | 1.5.2 | MIT (Pi) |
| `@earendil-works/pi-coding-agent` | 1.5.2 | MIT (Pi) |
| `@earendil-works/pi-mcp` | 1.5.2 | MIT (Pi) |
| `@earendil-works/pi-schema` | 1.5.2 | MIT (Pi) |
| `@earendil-works/pi-telemetry` | 1.5.2 | MIT (Pi) |
| `@earendil-works/pi-tui` | 1.5.2 | MIT (Pi) |
| `@google/genai` | 2.21.0 | Apache-2.0 |
| `@isaacs/nonrecursive-glob-match` | 1.1.0 | BlueOak-1.0.0 |
| `@protobufjs/aspromise` | 1.1.2 | BSD-3-Clause |
| `@protobufjs/base64` | 1.1.2 | BSD-3-Clause |
| `@protobufjs/codegen` | 2.0.5 | BSD-3-Clause |
| `@protobufjs/eventemitter` | 1.1.1 | BSD-3-Clause |
| `@protobufjs/fetch` | 1.1.1 | BSD-3-Clause |
| `@protobufjs/float` | 1.0.2 | BSD-3-Clause |
| `@protobufjs/path` | 1.1.2 | BSD-3-Clause |
| `@protobufjs/pool` | 1.1.0 | BSD-3-Clause |
| `@protobufjs/utf8` | 1.1.2 | BSD-3-Clause |
| `@silvia-odwyer/photon-node` | 0.3.4 | Apache-2.0 |
| `@smithy/core` | 3.40.0 | Apache-2.0 |
| `@smithy/credential-provider-imds` | 4.5.2 | Apache-2.0 |
| `@smithy/fetch-http-handler` | 5.8.1 | Apache-2.0 |
| `@smithy/node-http-handler` | 4.14.2 | Apache-2.0 |
| `@smithy/node-http-handler` | 4.14.2 | Apache-2.0 |
| `@smithy/node-http-handler` | 4.12.1 | Apache-2.0 |
| `@smithy/signature-v4` | 5.7.5 | Apache-2.0 |
| `@smithy/types` | 4.20.0 | Apache-2.0 |
| `@stablelib/base64` | 1.0.1 | MIT |
| `@types/node` | 26.6.6 | MIT |
| `@types/retry` | 0.12.0 | MIT |
| `agent-base` | 9.0.0 | MIT |
| `agent-base` | 7.1.4 | MIT |
| `balanced-match` | 4.0.4 | MIT |
| `base64-js` | 1.5.1 | MIT |
| `bignumber.js` | 9.3.1 | MIT |
| `bowser` | 2.15.0 | MIT |
| `brace-expansion` | 5.0.12 | MIT |
| `buffer-equal-constant-time` | 1.0.1 | BSD-3-Clause |
| `chalk` | 6.0.0 | MIT |
| `cross-spawn` | 7.0.6 | MIT |
| `data-uri-to-buffer` | 4.0.1 | MIT |
| `debug` | 4.4.3 | MIT |
| `diff` | 8.0.4 | BSD-3-Clause |
| `ecdsa-sig-formatter` | 1.0.11 | Apache-2.0 |
| `extend` | 3.0.2 | MIT |
| `fast-sha256` | 1.3.0 | Unlicense |
| `fetch-blob` | 3.2.0 | MIT |
| `formdata-polyfill` | 4.0.10 | MIT |
| `gaxios` | 7.3.1 | Apache-2.0 |
| `gcp-metadata` | 8.1.2 | Apache-2.0 |
| `get-east-asian-width` | 1.6.0 | MIT |
| `google-auth-library` | 10.9.1 | Apache-2.0 |
| `google-logging-utils` | 1.1.3 | Apache-2.0 |
| `graceful-fs` | 4.2.12 | BlueOak-1.0.0 |
| `highlight.js` | 10.7.3 | BSD-3-Clause |
| `hosted-git-info` | 9.0.3 | ISC |
| `http-proxy-agent` | 9.1.0 | MIT |
| `https-proxy-agent` | 7.0.6 | MIT |
| `https-proxy-agent` | 9.1.0 | MIT |
| `ignore` | 7.0.8 | MIT |
| `isexe` | 2.0.0 | ISC |
| `jiti` | 2.7.0 | MIT |
| `json-bigint` | 1.0.0 | MIT |
| `json-schema-to-ts` | 3.1.1 | MIT |
| `jwa` | 2.0.1 | MIT |
| `jws` | 4.0.1 | MIT |
| `long` | 5.3.2 | Apache-2.0 |
| `lovely-mermaid` | 0.3.3 | Apache-2.0 |
| `lru-cache` | 11.5.3 | BlueOak-1.0.0 |
| `marked` | 18.0.11 | MIT |
| `marked-cjk-friendly` | 0.1.2 | MIT |
| `minimatch` | 11.0.3 | BlueOak-1.0.0 |
| `ms` | 2.1.3 | MIT |
| `node-domexception` | 1.0.0 | MIT |
| `node-fetch` | 3.3.2 | MIT |
| `openai` | 7.19.0 | Apache-2.0 |
| `p-retry` | 4.6.2 | MIT |
| `partial-json` | 0.1.7 | MIT |
| `path-key` | 3.1.1 | MIT |
| `pi-extension-custom-provider-anthropic` | 1.5.2 | MIT (Pi) |
| `pi-extension-custom-provider-gitlab-duo` | 1.5.2 | MIT (Pi) |
| `pi-extension-gondolin` | 1.5.2 | MIT (Pi) |
| `pi-extension-with-deps` | 1.5.2 | MIT (Pi) |
| `proper-lockfile` | 4.1.2 | MIT |
| `protobufjs` | 7.6.6 | BSD-3-Clause |
| `proxy-agent-negotiate` | 1.1.0 | MIT |
| `quickjs-wasi` | 3.6.2 | MIT |
| `retry` | 0.12.0 | MIT |
| `retry` | 0.13.1 | MIT |
| `safe-buffer` | 5.2.1 | MIT |
| `semver` | 7.8.5 | ISC |
| `shebang-command` | 2.0.0 | MIT |
| `shebang-regex` | 3.0.0 | MIT |
| `signal-exit` | 3.0.7 | ISC |
| `standardwebhooks` | 1.1.1 | MIT |
| `ts-algebra` | 2.0.0 | MIT |
| `tslib` | 2.9.1 | 0BSD |
| `typebox` | 1.3.27 | MIT |
| `undici` | 8.12.3 | MIT |
| `undici-types` | 8.9.0 | MIT |
| `web-streams-polyfill` | 3.3.3 | MIT |
| `which` | 2.0.2 | ISC |
| `ws` | 8.23.0 | MIT |
| `yaml` | 2.9.0 | ISC |

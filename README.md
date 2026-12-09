# Audio Memory

当前发布版本：**`0.1.0-beta.11`**。仅支持 macOS Apple Silicon，属于小范围 Beta，请保留原始音频。

[下载 Beta 11 发布包](https://github.com/xiaoluxin5566/audio-memory/releases/download/v0.1.0-beta.11/audio-memory-v0.1.0-beta.11-macos-arm64.tar.gz) · [版本变化](CHANGELOG.md) · [隐私说明](PRIVACY.md)

Audio Memory 是面向 macOS Apple Silicon 的音频记忆 Demo。本机保存音频、转写和报告；正常产品转写使用火山引擎豆包录音文件识别 2.0，画像与洞察使用应用中配置的分析模型，按需补充公开资料。云端处理涉及音频和文字传输，具体边界见下方说明。

## Beta 10 · RRC-2（响应速度优化）

打开「内容回溯」，选择录制时间并上传逐字稿。索引就绪后直接提问，默认由 RRC-2（响应速度优化）使用 V4 阅读策略作答；需要更多线索时，页面会等待你的回复，再继续原问题。展开答案的原文引用即可核对。替换或删除逐字稿后，旧版本退出检索。

回溯需要访问公司模型网关，并在 macOS 钥匙串中配置通用密码，服务为 `Audio Memory`，账户为 `recall:corporate:volcengine-deepseek-v4_1-flash`。密码为获授权的公司网关凭据。导入和查询时，模型服务会处理逐字稿、问题、对话和相关证据。运行提示词见 [RRC 源码](backend/src/audio_memory/recall/rrc)。

## 用户画像与每日洞察

在「信息流」上传 MP3、AAC 或带录音日期的 TXT、Markdown 逐字稿。音频完成转写后进入同一流程。没有录音日期的音频按本机上传日归档。

1. 按日生成或更新五章用户画像。用户可以在「用户画像」中查看历史版本及条目变更。
2. 主编通读当日逐字稿和同版画像，选出值得关注的事项。
3. 作者逐卡读取相关画像、原文与可用的公开资料，给出场景回顾、核心洞察和建议方案。

音频中的未确认说话人不会标为佩戴者。旧报告仍可阅读，正在处理的旧任务可按原有版本恢复。

## 运行环境

- macOS，Apple Silicon（M 系列）
- 发布包自带 `ffmpeg`、`ffprobe` 和 `uv`，无需预先安装 Homebrew、Python、uv、Node.js 或 npm
- 安装器会准备应用私有的 Python 环境及随版本要求的依赖；安装与云端处理需要网络

## 安装与启动

从 [Beta 11 发布页](https://github.com/xiaoluxin5566/audio-memory/releases/tag/v0.1.0-beta.11) 下载以下两个文件，放在同一目录：

- `audio-memory-v0.1.0-beta.11-macos-arm64.tar.gz`
- `audio-memory-v0.1.0-beta.11-macos-arm64.tar.gz.sha256`

在该目录中先验证校验值；只有校验成功后才继续解压和安装：

```bash
shasum -a 256 -c audio-memory-v0.1.0-beta.11-macos-arm64.tar.gz.sha256
```

```bash
tar -xzf audio-memory-v0.1.0-beta.11-macos-arm64.tar.gz
cd audio-memory-v0.1.0-beta.11
./scripts/install-release.sh
export PATH="$HOME/.local/bin:$PATH"
audio-memory start
```

安装器将程序放到 `~/Library/Application Support/AudioMemory/app`，升级前备份数据库，并保留历史音频、转写、报告、Prompt、反馈和 Keychain 配置。

首次使用需在应用中配置并校验 DeepSeek 内容分析 API 和火山语音 API；用户无需自行配置 OSS。正常产品转写只走豆包云端识别，不启动 Whisper。

常用命令：

```bash
audio-memory start
audio-memory stop
audio-memory status
audio-memory doctor
audio-memory logs
audio-memory version
```

默认只监听 `127.0.0.1:8765`。诊断仅读，不打印 API Key 或厂商原始响应。

## 模型配置与隐私

- **音频转写**：音频会通过托管上传服务进入云端对象存储，供火山引擎豆包录音文件识别 2.0 读取和转写。
- **画像与洞察**：逐字稿、画像和写作所需的上下文文字发送给当前配置的分析模型。
- **按需搜索**：配置公开搜索能力后，应用仅在需要核实公开问题时发送通过去标识化检查的搜索词。
- **本机保存**：音频、转写、报告、Prompt、反馈和运行数据默认位于 `~/Library/Application Support/AudioMemory`。
- **凭据保护**：API Key 保存在 macOS Keychain，数据库、日志、反馈文件和发布包不应包含明文 Key。

音频和相关文字会离开本机，因此应在上传前确认适合交由上述服务处理。完整说明见 [PRIVACY.md](PRIVACY.md)。

## 源码开发与发布验收

源码开发环境需要 Python 3.12、`uv`、Node.js、npm 和音频处理组件，可运行 `./scripts/install.sh` 和 `./scripts/start.sh`。该安装脚本仍包含本地模型准备步骤；Beta 11 正常产品转写使用豆包云端识别。

开发与发布流程以 [AGENTS.md](AGENTS.md) 和统一脚本为准。发布验收包括后端、前端、浏览器、运行环境隔离，以及对同一归档执行固定 MP3 + AAC 的真实转写和报告流程；真实流程会调用外部服务。Beta 10 的实际验证结果和归档校验值见 [发布记录](https://github.com/xiaoluxin5566/audio-memory/releases/tag/v0.1.0-beta.10)。

旧版离线 Prompt 样例门禁仍可用于对应契约回归，正式发布仍以当前版本的门禁与真实音频验证为准。历史第一阶段验收说明见 [docs/qa/phase-1-acceptance.md](docs/qa/phase-1-acceptance.md)。

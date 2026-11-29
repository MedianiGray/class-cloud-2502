# 第三方资源署名与合规说明（sanoTTS）

本目录是班级云库门户站点内自托管的 sanoTTS 浏览器端 TTS 运行时与中文音色，供主站桌宠「本地神经音」与 `ai-lab/tts.html` 实验页在浏览器内离线合成语音使用。页面只在浏览器侧按 `assetBase` / `voiceBase` 指向本站相对路径加载这些文件，未改动包内逻辑。

## 上游与版本

- 包名 / 版本：`sanotts-web@0.3.0`（npm，ESM 入口 `dist/index.js`）
- 上游仓库：<https://github.com/Ampixa/sanoTTS>（npm 包位于仓库 `npmpkg/` 目录）
- 权重来源：Hugging Face 模型库 `ampixa/sanoTTS`，路径 `web/voices/chinese/`
- 在线演示：<https://tts.ampixa.com/sanoTTS>

## 许可证

- 本包许可证：**GPL-3.0-or-later**（上游 `package.json` `license` 字段；上游 README 标注 GPL-3.0）。
- 下游构建基础：[piper1-gpl](https://github.com/OHF-Voice/piper1-gpl) 与 [espeak-ng](https://github.com/espeak-ng/espeak-ng)，两者均为 GPLv3。
- 运行时产物（ESM / WASM / g2p 数据）与中文音色权重随本站仓库一并分发。按 GPL-3.0-or-later 的对应源码可得性要求：本包源码可从上游 GitHub 仓库 `npmpkg/` 目录或 npm 包 `sanotts-web@0.3.0` 获取；音色权重及其 `meta.json` 可从上述 HF 仓库获取。许可证全文见上游仓库 LICENSE。

## 目录与文件清单

### `dist/` — 运行时（来自 npm 包 `sanotts-web@0.3.0/dist/`）

| 文件 | 字节数 | 用途 |
|---|---:|---|
| `index.js` | 21528 | ESM 入口（SanoTTS 类） |
| `snt_g2p.js` | 70136 | espeak-ng G2P 音素化 WASM 胶水 |
| `snt_g2p.wasm` | 322974 | G2P WASM 模块 |
| `snt_g2p.data` | 2132172 | espeak-ng 音素表数据 |
| `snt_voice.js` | 10406 | 普通语音 WASM 胶水 |
| `snt_voice.wasm` | 40787 | 普通语音 WASM 模块 |
| `snt_nano_heart.js` | 11137 | nano `heart` 运行时胶水（备用，chinese 音色未走 nano） |
| `snt_nano_heart.wasm` | 42552 | nano `heart` WASM 模块 |
| `snt_nano_heartnano.js` | 11157 | nano `heartnano` 运行时胶水（备用） |
| `snt_nano_heartnano.wasm` | 50349 | nano `heartnano` WASM 模块 |
| `trellis_frontend.js` | 20026 | nano 前端文本归一化（备用） |

### `voices/chinese/` — 中文普通话语色（来自 HF `ampixa/sanoTTS`，`web/voices/chinese/`）

| 文件 | 字节数 | 用途 |
|---|---:|---|
| `meta.json` | 1230 | 音色元数据：espeak 语音 `cmn`、音素槽位 7、采样率 22050、长度比 1.0、权重字节数 |
| `front_f32.bin` | 3438220 | duration + acoustic 前向权重（fp32） |
| `dec_f32.bin` | 2560816 | decoder 权重（fp32） |

当前仅接入 `chinese` 单音色；上游包内 `chinese-xiaoya` 在 0.3.0 契约下音素配置为 null、运行时不可用，暂未收录。

## 页面侧接线口径

- 实验页 `ai-lab/tts.html`（位于 `ai-lab/`）：`assetBase = tts-assets/sano/dist/`，`voiceBase = tts-assets/sano/`（包内再拼 `voices/chinese/`），importmap `sanotts-web` 指向 `tts-assets/sano/dist/index.js`。
- 主站 `index.html`（位于仓库根）：`assetBase = ai-lab/tts-assets/sano/dist/`，`voiceBase = ai-lab/tts-assets/sano/`，动态 `import()` 指向 `ai-lab/tts-assets/sano/dist/index.js`。
- WASM 运行时需要 `'wasm-unsafe-eval'` 脚本指令；GitHub Pages 未设 CSP 头，不阻塞。

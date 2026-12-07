# HA-MiniApp-Creator · Cherry Studio 小程序通用开发技能

<div align="center">

[![License: MIT](https://img.shields.io/badge/License-MIT-blue.svg)](https://opensource.org/licenses/MIT)
[![Zero Build](https://img.shields.io/badge/Build-Zero_Dependencies-emerald.svg)]()
[![Single File](https://img.shields.io/badge/Architecture-Single_HTML-purple.svg)]()
[![Serverless](https://img.shields.io/badge/Deploy-GitHub_Pages-cyan.svg)]()

<p align="center">
  <b>Cherry Studio 桌面端「生成式小程序（Generative Mini Apps）」端到端开发与免服务分发技能</b><br>
  覆盖需求研判 → 单文件前端架构 → 静态合规体检 → <code>.miniapp</code> 防错打包 → GitHub Pages 一键发布全流程。
</p>

</div>

---

## 💡 为什么需要这个技能？

开发一个可长期在线安装、可自动升级的 **Cherry Studio 生成式小程序**，通常容易踩中四大暗坑：
1. **包结构与自引用陷阱**：右键压缩多套一层目录导致白屏；外层 `manifest.json` 的 `package` 字段误打进压缩包导致自引用递归；
2. **`Package hash mismatch`**：修改代码后忘了重算 `.miniapp` 与 `icon.png` 的 SHA-256 和精确字节数，客户端拒绝升级；
3. **CDN Gzip 负压缩膨胀**：未对 PNG 图标采用 `ZIP_STORED` 分流打包，经过 GitHub Pages / Fastly CDN 二次压缩后体积反增，触发 `Package advertises ... more than the declared ...`；
4. **字段超限与宿主白名单报错**：`description` 超出 200 字符报 `too_big`，或声明了不被识别的 `theme.*` 权限导致无法安装。

**HA-MiniApp-Creator** 把这些实战踩坑经验固化为可执行的 Agent Skill + Python 工具链，开箱即可用于开发并发布到任何你自己的 GitHub 仓库与 GitHub Pages。

---

## ✨ 核心能力

| 模块 | 文件 | 作用说明 |
|---|---|---|
| **技能主规范** | [`SKILL.md`](./SKILL.md) | 三阶推演工作流：适宜性研判 → 四大防御架构规划 → 打包与分发交付 |
| **原生 API 字典** | [`references/cherry_api_spec.md`](./references/cherry_api_spec.md) | `window.cherry.ai.chat`（双参数流式签名）、`storage.*`、`clipboard.*`、`notification.show`、`shell.openExternal` |
| **清单字典** | [`references/manifest_schema.md`](./references/manifest_schema.md) | `manifest.json` 必填字段、反向域名 `id` 正则、长度硬上限、裸域名 `network` 白名单 |
| **踩坑防御清单** | [`references/pitfall_checklist.md`](./references/pitfall_checklist.md) | 8 大典型上线故障定位与根因防御策略 |
| **GitHub Pages 分发指南** | [`references/free_distribution_guide.md`](./references/free_distribution_guide.md) | 通用仓库目录结构与免服务器全球分发三步法 |
| **单文件前端骨架** | [`assets/templates/single_file_starter.html`](./assets/templates/single_file_starter.html) | 内置双轨环境检测（宿主 / 纯浏览器仿真）、明暗自适应、跑秒流水线与松散 JSON 自愈解析 |
| **清单模板** | [`assets/templates/template_manifest.json`](./assets/templates/template_manifest.json) | 通用 `manifest.json` 起步模板（无任何硬编码个人账号） |
| **合规体检脚本** | [`scripts/validate_miniapp.py`](./scripts/validate_miniapp.py) | 交付前静态扫描清单长度、`id` 规则、权限白名单、外链资源与双轨防御 |
| **安全打包脚本** | [`scripts/package_miniapp.py`](./scripts/package_miniapp.py) | 扁平压缩、自动剥离包内 `package` 字段、PNG `ZIP_STORED` 防膨胀、自动同步 SHA-256 与 `releases/<version>/` |

---

## 🚀 快速上手

### 1. 作为 Agent Skill 安装使用

将本仓库克隆或下载解压到你的 AI 客户端技能目录（支持 Cherry Studio、WorkBuddy、Claude Code、Cursor 等）：

```bash
git clone <your-repo-url> .agents/skills/ha-miniapp-creator
```

之后直接在对话中向 AI 描述你想做的小程序，例如：
> “请使用 `HA-miniapp-creator` 技能，帮我设计并开发一个桌面端思维推演小程序，并生成打包和 GitHub Pages 发布配置。”

### 2. 两步式交付输出：先本地单文件使用，再按需分享到 GitHub

依赖环境：**仅需 Python 3.8+ 标准库，零第三方依赖**。

#### 第一步（最直接的输出）：生成 `.miniapp` 单文件包，本地直接加载

```bash
# 1. 对小程序目录做静态安全与规范体检
python scripts/validate_miniapp.py path/to/your-miniapp

# 2. 打出一个可直接在 Cherry Studio 加载的 .miniapp 单文件包
python scripts/package_miniapp.py path/to/your-miniapp
```

生成单个 `<app_name>.miniapp` 文件后，在 Cherry Studio 客户端打开 **小程序 → 添加小程序 → 本地小程序**，直接选择该 `.miniapp` 文件加载即可使用，**无需注册或配置任何远程服务**。

#### 第二步（可选分享）：如果想公开分享，再推到自己的 GitHub

如果你对成品满意、希望分享给别人一键安装或支持后续在线升级：

```bash
# 生成带 releases/<version>/ 归档与 SHA-256 校验信息的分发包
python scripts/package_miniapp.py path/to/your-miniapp --release

# 发布前可再核验一次清单与包内哈希一致性
python scripts/package_miniapp.py path/to/your-miniapp --check-only
```

1. 在你自己的 GitHub 账号下新建公开仓库（如 `<your-username>/<repo-name>`）；
2. 将小程序 `index.html`、`icon.png`、`manifest.json` 与 `releases/` 推到仓库根目录；
3. 在仓库 **Settings → Pages** 开启从 `main` 分支根目录部署；
4. 把你的在线清单链接发给朋友（在 Cherry Studio **从网址安装** 填入即可安装与自动更新）：
   ```text
   https://<your-username>.github.io/<repo-name>/manifest.json
   ```

---

## 🌐 English Summary

**HA-MiniApp-Creator** is a zero-dependency, production-ready Agent Skill and CLI toolkit for building, auditing, packaging, and serverlessly distributing **Cherry Studio Generative Mini Apps** via GitHub Pages.

- **Single-File Vanilla Architecture** (`assets/templates/single_file_starter.html`): Dual-track runtime detection (`window.cherry` vs browser fallback), dark/light theme support, streaming progress pipeline, and self-healing JSON parser.
- **Static Compliance Auditor** (`scripts/validate_miniapp.py`): Checks `manifest.json` schema constraints, length limits, reverse-domain `id` rules, host permission allowlists, and offline safety.
- **Tamper-Proof Packager** (`scripts/package_miniapp.py`): Generates flat `.miniapp` archives, strips self-referential `package` fields inside the archive, avoids CDN gzip negative-compression bloat via `ZIP_STORED` for images, and auto-syncs SHA-256 checksums and file sizes.

## 📄 License

[MIT License](./LICENSE)

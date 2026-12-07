---
name: HA-miniapp-creator
description: Cherry Studio 小程序（MiniApp）端到端开发专家。当用户想要开发 Cherry Studio 小程序、评估某个需求是否适合做成小程序、寻求 MiniApp 架构设计与踩坑防御建议、编写单文件 index.html 与 manifest.json、排查 Package hash mismatch 升级报错、执行合规体检或一键免服务分发打包时使用此技能。
---

# HA-miniapp-creator · Cherry Studio 小程序全流程智造专家

本技能专门用于指导、评估、架构、编码、体检、打包与免服务分发 **Cherry Studio 桌面端小程序（MiniApp）**。

Cherry Studio 小程序运行于 Electron 沙箱内，通过全局注入的 `window.cherry` 对象直接调用宿主的大模型、持久存储与剪贴板能力。本技能将协助用户在整个生命周期中实现“零构建、高颜值、抗脆弱、免服务分发”。

---

## 一、标准工作流（三阶推演法则）

### 阶段一：适宜性研判（是否适合做 MiniApp？）

当用户抛出一个想法或业务场景时，**首先运行适宜性三维研判矩阵**，主动帮用户把关：

| 需求特征 | 推荐载体 | 判定逻辑与给用户的建议 |
| :--- | :--- | :--- |
| **纯提示词问答、文本处理、思维流引导** | **Agent Skill / Prompt** | 劝退做小程序。建议直接做成 Skill 或提示词，开发维护成本更低。 |
| **富交互 UI、多步骤向导、数据可视化、仪表盘、离线工具** | **Cherry MiniApp ★** | **绝配！** 借力 Cherry 宿主配置的顶尖大模型算力，加上精美前端交互，体验绝佳。 |
| **强依赖微信生态、移动端手机脱机运行** | **微信小程序** | 明确告知 Cherry Studio 仅支持桌面端（Win/Mac/Linux），手机端需求应导向微信原生小程序。 |
| **多用户协同、重型中心化数据库、复杂后台** | **独立 Web / SaaS** | 告知 MiniApp 属于 Local-First 本地单机应用，不适合重型 SaaS。 |

---

### 阶段二：技术与架构规划（具体怎么做？）

确认适合开发后，向用户输出规范的《技术与架构设计方案》，包含：

1. **核心权限规划**：
   - AI 算力：`"ai.chat"`（直接使用宿主模型，免去用户配 Key 烦恼）
   - 持久存储：`"storage.*"`（本地 KV 数据库）
   - 剪贴板与通知：`"clipboard.*"`, `"notification.show"`
   - 外部网络：`network` 白名单（**铁律：必须裸域名如 `openrouter.ai`，禁止带协议头或路径**）
2. **交互风格与现代极简设计**：
   - 采用“现代暗黑极光风（Dark Aurora）”或自适应主题 CSS 变量（通过 `prefers-color-scheme` 与内置明暗切换开关自适应，勿在 `manifest.json` 声明不存在的 `theme.*` 权限）。
3. **四大高健壮防御范式（硬核必做）**：
   - **单文件原生架构（Single-file Vanilla）**：CSS、HTML、JS 全内联于 `index.html`，零构建依赖，杜绝静态资源打包相对路径丢失。
   - **双轨运行环境感知（Dual-track）**：代码必须检测 `if (typeof window.cherry !== 'undefined')`，在纯浏览器打开时降级为离线仿真轨，防止报错白屏。
   - **防焦虑推演流水线**：AI 调用往往需要 5~30s，必须配备“毫秒级跑秒计时器”+“具象步骤指示灯”+“取消推演按钮”。
   - **自愈式松散 JSON 解析器**：防御大模型吐出 Markdown 标记或多余尾部逗号，使用正则抽取清洗后再解析。

---

### 阶段三：端到端搭建与两步交付输出

协助用户生成全部源码并按**「先本地用起来，再决定要不要公开分享」**的两步输出交付：

#### 1. 源码生成与静态合规体检（前置准备）
1. **生成 `manifest.json`**：严格遵照反向域名 ID、多语言对象规范。
2. **生成单文件 `index.html`**：直接输出完整内联源码。
3. **提供 256x256 图标设计建议**（可选，推荐 ≤30KB PNG）。
4. **运行静态合规体检**：
   ```bash
   python scripts/validate_miniapp.py <app_dir>
   ```

#### 2. 输出第一步（必达）：直接打出一个可加载的 `.miniapp` 单文件包
> **目标**：让用户不用折腾 GitHub、服务器或任何复杂配置，拿到**一个文件**就能在自己电脑的 Cherry Studio 里直接装上运行。

执行基础打包命令：
```bash
python scripts/package_miniapp.py <app_dir>
```
*该脚本将自动打出扁平单文件 `<app_name>.miniapp`（确保根层直出 `manifest.json` 与 `index.html`，杜绝多层嵌套或白屏），并同步算好 `icon.sha256` 与包指纹。*

交付话术指导用户本地加载：
> “你的小程序已经打包成一个单文件 `<app_name>.miniapp`。打开 Cherry Studio → **小程序 → 添加小程序 → 本地小程序**，直接选择加载这个 `.miniapp` 文件就能在本地立刻使用。”

#### 3. 输出第二步（可选进阶）：有志分享时，再引导推到自己的 GitHub
> **目标**：当用户用顺手后想把作品分享给朋友、团队或全网，再引导其上传到自己的 GitHub 仓库开启 Pages，变成可一键在线安装、可自动升级的公开链接。

当用户表达“我想分享给别人”时，引导执行以下三步：
1. **带发布归档重新打包**：
   ```bash
   python scripts/package_miniapp.py <app_dir> --release
   ```
   *自动生成 `releases/<version>/<app_name>.miniapp`，并将真实 `sha256`、`size` 与在线地址反填进外层 `manifest.json`，彻底杜绝 `Package hash mismatch` 报错。*
2. **推送到用户自己的 GitHub 仓库**：将 `index.html`、`icon.png`、`manifest.json` 与 `releases/` 推入用户自己的公开仓库（详见 `references/free_distribution_guide.md`）。
3. **开启 GitHub Pages 生成分享链接**：在仓库 **Settings → Pages** 选择 `main` 分支根目录，即可得到所有人都能一键安装的分享地址：
   `https://<your-username>.github.io/<repo-name>/manifest.json`

---

## 二、关键排错宝典（Package hash mismatch）

当用户或客户端提示：
`Package hash mismatch: expected xxxxx, got yyyyy`

**标准诊断与修复话术：**
> “这是 Cherry Studio 客户端的**安全防篡改三段式校验机制**生效的结果。客户端在升级时对比了 `manifest.json` 中声明的 `package.sha256` 与实际下载到的 `.miniapp` 文件的哈希值，发现两者不一致，从而拒绝更新。
> **修复方法**：在小程序根目录直接运行打包工具：
> `python scripts/package_miniapp.py . --release`
> 脚本会自动重新打包并把真实的 SHA-256 和 size 写回 `manifest.json`，推送到 GitHub 即可彻底解决。”

---

## 三、配套资源引用

在执行指导过程中，智能体可查阅以下内置参考与模板：
- API 规范：`references/cherry_api_spec.md`
- 清单规范：`references/manifest_schema.md`
- 踩坑清单：`references/pitfall_checklist.md`
- 免服务分发指南：`references/free_distribution_guide.md`
- 单文件骨架模板：`assets/templates/single_file_starter.html`
- 打包与安全同步工具：`scripts/package_miniapp.py`
- 静态体检工具：`scripts/validate_miniapp.py`

# 本地交付与 GitHub Pages 分享分发手册

本技能的交付遵循**「先本地用起来，再按需分享」**两步模式：
- **第一步（本地直接用）**：通过 `python scripts/package_miniapp.py <app_dir>` 输出一个 `<app_name>.miniapp` 单文件包，用户在 Cherry Studio 中直接选择加载文件即可使用，不需要任何 GitHub 配置；
- **第二步（公开分享）**：当用户希望把作品分享给他人并支持在线自动升级时，再按本手册推送到自己的 GitHub 仓库并开启 GitHub Pages，实现 0 成本、免运维的全球分发。

---

## 1. 推荐的仓库根目录架构

在你的 MiniApp 项目 GitHub 仓库中，开启 Settings -> Pages (Source: Deploy from a branch -> main / root)。

构建完成后的文件目录结构应为：

```text
my-miniapp-repo/
├── index.html                  # 小程序主源码 (单文件)
├── icon.png                    # 256x256 高清应用图标
├── manifest.json               # 主清单（根目录在线入口）
├── my-app.miniapp              # 当前版本的离线安装包
├── README.md                   # 仓库使用与介绍文档
└── releases/
    ├── 1.0.0/
    │   └── my-app.miniapp      # 1.0.0 版本归档包
    └── 1.0.1/
        └── my-app.miniapp      # 1.0.1 版本归档包
```

---

## 2. 根目录 `manifest.json` 的关键分发配置

根目录的 `manifest.json` 必须包含完整的 `package` 配置项：

```json
{
  "id": "com.yourname.myapp",
  "name": { "zh_CN": "我的微应用", "en_US": "My MiniApp" },
  "version": "1.0.1",
  "entry": "index.html",
  "icon": {
    "path": "icon.png",
    "sha256": "<真实的 icon.png sha256>"
  },
  "permissions": ["ai.chat", "storage.*"],
  "package": {
    "url": "https://<your-username>.github.io/<repo-name>/releases/1.0.1/my-app.miniapp",
    "iconUrl": "https://<your-username>.github.io/<repo-name>/icon.png",
    "sha256": "<真实的 releases/1.0.1/my-app.miniapp sha256>",
    "size": 25600
  }
}
```

---

## 3. 标准发布与更新三步法（绝对杜绝 Hash Mismatch）

每当你修改了代码或准备发布新版本时：

### 第一步：修改版本号
在 `manifest.json` 中将 `version` 递增（如 `1.0.0` -> `1.0.1`），并更新 `package.url` 中的版本目录路径。

### 第二步：运行一键安全打包命令
在项目根目录运行：
```bash
python scripts/package_miniapp.py . --release
```
**脚本将全自动完成以下四件事：**
1. 压缩生成最新的 `my-app.miniapp`；
2. 计算其实际 SHA-256 和真实字节大小；
3. 自动将这两个真实值写回 `manifest.json` 的 `package.sha256` 和 `package.size`；
4. 自动创建 `releases/1.0.1/` 并复制安装包到该目录下。

### 第三步：提交并推送到 GitHub
```bash
git add .
git commit -m "release: v1.0.1 update"
git push origin main
```
推送成功后，GitHub Pages 会在数十秒内自动同步。

---

## 4. 用户安装与客户端升级体验

- **用户首次安装**：
  用户在 Cherry Studio -> 小程序市场 -> 点击右上角“从 URL 安装”，输入：
  `https://<your-username>.github.io/<repo-name>/manifest.json`
  即可秒级下载、安装并启动应用。

- **用户升级更新**：
  当用户打开应用或在市场点击“检查更新”时，Cherry Studio 会对比本地与远端的 `version`。发现新版后，自动通过安全的 SHA-256 三段校验下载新包并无缝完成升级！

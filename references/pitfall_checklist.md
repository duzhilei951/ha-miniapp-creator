# Cherry Studio MiniApp 实战踩坑与硬核防御清单

在开发与发布 Cherry Studio 小程序的过程中，必须时刻坚守以下 5 大硬核防御准则：

---

## 陷阱 1：在线升级 "Package hash mismatch" 阻断崩溃

### 现象：
在客户端点击“检查更新”时，Cherry Studio 执行的是**安全完整性三段式校验**：
1. 下载并读取远端 `manifest.json`；
2. 提取清单中声明的 `package.sha256`；
3. 下载远程安装包 `.miniapp`，并计算其实际 SHA-256 哈希值。
如果两者不一致，客户端出于防篡改安全机制，将直接拒绝升级并弹窗报错：
`Package hash mismatch: expected 847e42..., got c865c1...`

### 根因：
更新代码重新打包后，生成了新的 `.miniapp` 安装包，其实际哈希和文件字节大小改变，但开发者忘记或手动写错了 `manifest.json` 中 `package.sha256` 与 `package.size`。

### 防御方案：
**绝对禁止手动计算和修改哈希！**
必须通过技能配套脚本 `python scripts/package_miniapp.py <app_dir> --release` 自动化执行：
1. 自动压缩 `.miniapp`；
2. 自动计算安装包真实 SHA-256 与真实 Size 字节数；
3. 自动反填更新 `manifest.json`；
4. 自动归档同步至 `releases/<version>/` 目录。

---

## 陷阱 1·补：包内清单误带 `package` 字段（最隐蔽的自引用违规）

### 现象：
外层哈希、尺寸全部对得上，`--check-only` 一片绿，但包本身是不合规的。装上能跑，升级/审查时才炸。

### 根因：
官方规范原文：

> **`package` lives only here, never inside the archive** — Its `sha256` is the hash of the archive that would contain it.

即：`package.sha256` 描述的是「装着它的那个压缩包」的哈希。若把它也打进压缩包里，就形成了**自引用递归**——包内那个哈希值永远指向上一版，永远不可能正确。

**触发条件**：打包脚本若直接取磁盘上的外层 `manifest.json` 塞进压缩包，就会踩中。尤其是「先写回 package 字段、再打包」的顺序，必然把过期哈希封进去。

### 附带伤害（同一根因）：
内存中更新的字段（如刚算出的 `icon.sha256`）如果只更新在内存、没落盘就打包，包内清单会带着**空值或旧值**，而客户端的图标校验是拿包内 `icon.sha256` 去比 `icon.png` 实际字节的 —— 直接安装失败。

### 防御方案：
1. **打包时写入「内层清单」**：从内存清单中剔除 `package` 字段后再写入压缩包，绝不读磁盘上的外层清单；
2. **其余资源照常从磁盘打入**，但跳过 `manifest.json` 避免覆盖；
3. **打包后回读自检**（三重断言）：包内无 `package` 字段 / `icon.sha256` 与最新图标一致 / 版本号一致；
4. `--check-only` 诊断模式也必须校验包内清单，不能只看外层哈希。

> 本技能配套的 `package_miniapp.py` 已内置以上全部防御；此坑由 2026-09-12 构建「六帽推演厅」时实测发现并修复。

---

## 陷阱 1·补二：`.miniapp` 哈希不可复现（重建即变）

### 现象：
源码一字未改，重新打包两次，得到的 SHA-256 不一样（字节数可能相同）。

### 根因：
Zip 格式会为每个条目记录**文件修改时间（DOS time）**。两次打包的时间戳不同 → 压缩包字节流不同 → 哈希不同。因此 `.miniapp` **不是可复现构建**。

### 防御方案：
- **永远「打包」与「上传」成对执行**：不要手工上传包、再用别处算的哈希填清单；
- 每次重新打包后，必须把**新的包**和**新的清单**一起推送，不能只推其中一个；
- 想校验线上包是否正确，只能**下载线上的包重新算哈希**，不能拿本地旧包比对。

---

## 陷阱 2：压缩包顶层目录嵌套陷阱（Zero-level Zip）

### 现象：
本地打包导入时，Cherry Studio 静默提示安装失败或安装后内容白屏，无法启动。

### 根因：
开发者使用操作系统压缩工具直接右键“压缩文件夹”，导致 zip 包内部第一层是一个包含文件夹（如 `think-prism/index.html`），而不是直接平铺 `manifest.json`、`index.html`。Cherry Studio 解压后在根层找不到 `manifest.json`。

### 防御方案：
必须确保进入源码目录内部全选压缩，或直接使用 `package_miniapp.py`，脚本内部强制以相对根路径写入 `arcname`。

---

## 陷阱 3：大模型回复中的 JSON 解析暴死

### 现象：
通过 `window.cherry.ai.chat` 要求模型输出结构化 JSON 时，`JSON.parse()` 频繁报语法错误。

### 根因：
大模型经常返回 ` ```json ... ``` ` Markdown 块，或者在首尾带有寒暄解释词，甚至在数组末尾带有逗号。

### 防御方案：
**采用“自愈式松散 JSON 解析器”：**
```javascript
function safeParseAIJson(rawText, fallback = {}) {
  if (!rawText) return fallback;
  try {
    return JSON.parse(rawText);
  } catch (e) {
    // 正则提取首个 { 或 [ 到最后一个 } 或 ]
    const match = rawText.match(/(\{|\[)([\s\S]*)(\}|\])/);
    if (match) {
      let candidate = match[0].trim();
      // 容错移除末尾多余逗号等
      candidate = candidate.replace(/,\s*([\}\]])/g, '$1');
      try {
        return JSON.parse(candidate);
      } catch (err2) {
        console.error("二级 JSON 自愈解析依然失败:", err2, candidate);
      }
    }
  }
  return fallback;
}
```

---

## 陷阱 4：AI 等待焦虑与黑盒卡死感

### 现象：
AI 推演耗时较长（5~30秒），如果仅展示静态旋转图标，用户极易产生“卡死”、“无响应”误判，甚至反复点击造成重复请求或退出。

### 防御方案（ThinkPrism 升级标准范式）：
1. **毫秒级跑秒计时器**：推演开始立即启动计时器，实时更新已耗时（如 `已推演: 4.2s`）；
2. **多阶段流水线指示灯**：将推演切分为具象阶段（如：`① 解析需求 → ② 矩阵评分 → ③ 生成报告`），点亮对应阶段；
3. **推演中止/取消控制**：提供明显的“取消推演”按钮，随时给用户掌控权。

---

## 陷阱 5：本地脱机/开发白屏与沙箱网络阻断

### 现象：
双击 HTML 本地开发预览时，直接报错 `window.cherry is undefined` 导致整页脚本中断；或配置了 API 抓取但控制台报网络拒绝。

### 防御方案：
1. **双轨环境检测（Dual-track）**：
```javascript
const isCherry = typeof window.cherry !== 'undefined';
if (!isCherry) {
  console.warn("当前处于纯浏览器脱机预览模式，已切换至本地仿真数据轨。");
}
```
2. **严格遵守网络白名单**：
manifest 中 `network` 必须写纯裸域名（如 `openrouter.ai`），绝对禁止写 `https://openrouter.ai` 或带路由后缀。

---

## 陷阱 6：manifest 字段超长 —— 装都装不上（too_big）

### 现象：
从网络安装时直接失败，客户端报：

```
无法获取 manifest:[{"origin":"string","code":"too_big",
  "maximum":200,"inclusive":true,"path":["description","en"],
  "message":"Invalid input"}]
```

注意：这不是安装包的问题，是**清单本身没通过宿主的 schema 校验**，装载阶段就被挡在门外。

### 根因：
`manifest.json` 的每个字段都有长度硬上限，超出即被 zod 校验拒绝。**中英文是分别计数的**——常见翻车场景就是中文写得克制、英文翻译展开后超了。

### 官方字段上限（逐条背下来）：

| 字段 | 上限 | 备注 |
| :--- | :--- | :--- |
| `name` | **64 字符** / 每个语言值 | |
| `description` | **200 字符** / 每个语言值 | 显示在授权卡片上，最常超的就是它 |
| `releaseNotes` | **500 字符** / 每个语言值 | 纯文本 |
| `version` | **32 字符**，且必须合法 semver | 非递增版本客户端不认更新 |
| `permissions` | **32 项** | |
| `network` | **20 个**，唯一，裸主机名 | |
| `id` | **120 字符** | 见下方 id 规则 |

**id 反向域名规则**（官方正则）：
```
^(?:[a-z0-9]|[a-z0-9][a-z0-9-]*[a-z0-9])(?:\.(?:[a-z0-9]|[a-z0-9][a-z0-9-]*[a-z0-9]))*$
```
- 仅小写字母 / 数字 / `.` / `-`，**不得有下划线**，不得首尾连字符；
- 首段不得是 Windows 设备名（`con`/`prn`/`aux`/`nul`/`com0-9`/`lpt0-9`），否则无法创建安装目录；
- `com.cherrystudio.*` 为官方保留，第三方用了会被拒。

### 多语言文本规则：
- 必须是字符串，或形如 `{ "en": "...", "zh": "..." }` 的对象；
- **至少含 `en` 或 `zh` 之一**，最多 20 个语言键；
- 解析顺序：精确 locale（`zh-TW`）→ 语言子标签（`zh`）→ `en` → `zh`。

### 防御方案：
1. **写清单时先数字符**，英文描述留 200 以内、建议 ≤190 留余量；
2. **交付前跑体检测试**：`validate_miniapp.py` 已内置上述全部上限与 id 规则的硬校验，超限直接判为阻断性错误；
3. **中英文分开数**，不要只检查中文。

> 此坑由 2026-09-12 发布「六帽推演厅」v1.0.0 时实测踩中：英文描述 216 字符，超限 16 个，导致在线安装直接失败。v1.0.1 修正。同期 `validate_miniapp.py` 补齐了字段长度校验——**在此之前它对超长清单是放行的**，属工具盲区。

---

## 陷阱 7：仓库配置文件混入安装包

### 现象：
包内出现 `.gitattributes` / `.gitignore` / `.editorconfig` 等文件。不报错，但包体无谓膨胀，且属明显的打包卫生问题。

### 防御方案：
打包脚本已默认排除：常见仓库文档（`README.md` / `LICENSE` / `CHANGELOG.md`）+ **所有隐藏文件**（以 `.` 开头）。

**验收标准**：一个标准小程序的包内应当只有
`manifest.json` / `index.html` / `icon.png`（+ 应用自身真正加载的资源）。多出别的文件就该查。

---

## 陷阱 8：CDN Gzip 负压缩膨胀导致 "Package advertises ... more than the declared ..."

### 现象：
在线安装或升级时报错：
`Package advertises <X> bytes, more than the declared <Y>`（X 比 Y 大十几到几十字节）！

### 根因：
Cherry 客户端使用 Electron 的 `net.fetch` 请求安装包时，默认自动带有 `Accept-Encoding: gzip` 请求头。
当托管在 GitHub Pages 等由 CDN（Fastly）分发的站点时，CDN 会尝试对 `.miniapp` 进行二次 gzip 压缩。
如果 `.miniapp` 内包含大体积已预压缩二进制（例如 70KB+ 的 PNG 图片），二次 gzip 会产生**“负压缩膨胀”**（加上 gzip 文件头与元数据后反而变大了 28 字节）！
CDN 把膨胀后的尺寸（X）写在 `Content-Length` 中，Cherry 握手校验发现 `advertised > declared`，立刻判定包体积异常而拒绝安装！

### 防御方案：
1. **图片资源优化**：`icon.png` 使用 256 色量化调色板（Palette 8-bit），尺寸控制在 30KB 以下；
2. **打包策略分流**：打包工具对图片等二进制采用 `ZIP_STORED`（不重复压制），对文本采用 `ZIP_DEFLATED`，为整包二次压缩留出差额；
3. **打包工具内置防爆断言**：`package_miniapp.py` 打包后自动模拟 `gzip.compress`，强制校验 `sim_gz_size <= real_pkg_size`，存在膨胀风险时直接告警！

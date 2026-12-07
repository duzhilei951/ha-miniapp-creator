# Cherry Studio MiniApp manifest.json 完整规范字典

`manifest.json` 是小程序的身份证，定义了元数据、安全权限与在线分发指引。

---

## 1. 规范示例

```json
{
  "id": "com.yourname.myapp",
  "name": {
    "zh_CN": "应用中文名",
    "en_US": "App English Name"
  },
  "version": "1.0.0",
  "description": {
    "zh_CN": "一句话介绍应用的核心价值与功能",
    "en_US": "One-line description of the app's core purpose"
  },
  "author": {
    "name": "开发者名称",
    "email": "dev@example.com",
    "url": "https://github.com/yourname"
  },
  "homepage": "https://github.com/yourname/myapp",
  "entry": "index.html",
  "icon": {
    "path": "icon.png",
    "sha256": "e3b0c44298fc1c149afbf4c8996fb92427ae41e4649b934ca495991b7852b855"
  },
  "permissions": [
    "ai.chat",
    "storage.*",
    "clipboard.write"
  ],
  "network": [
    "openrouter.ai",
    "api.deepseek.com"
  ],
  "package": {
    "url": "https://yourname.github.io/myapp/releases/1.0.0/myapp.miniapp",
    "iconUrl": "https://yourname.github.io/myapp/icon.png",
    "sha256": "4b227777d4dd1fc61c6f884f48641d02b4d121d3fd328cb08b5531fcacdabf8a",
    "size": 25600
  }
}
```

---

## 2. 字段详细约束

| 字段 | 类型 | 必填 | 约束与规范要求 |
| :--- | :--- | :--- | :--- |
| `id` | string | 是 | 反向域名格式，全局唯一且不可变更。 |
| `name` | string / object | 是 | 显示名称。建议多语言对象。 |
| `version` | string | 是 | 语义化版本号，如 `1.0.0`。更新时必须严格递增。 |
| `description` | string / object | 是 | 应用简介，显示在授权卡片上。建议多语言对象。 |
| `author` | object | 否 | 开发者信息：包含 `name`, `email`, `url`。 |
| `entry` | string | 是 | 入口文件相对路径，强烈推荐为单文件 `index.html`。 |
| `icon` | object | 否 | 包含 `path`（建议 `icon.png`, 256x256 无边距）与 `sha256`；两者要么都给、要么都不给。 |
| `permissions` | array | 否 | 必需权限清单，默认 `[]`。必须遵循权限最小化原则。 |
| `optionalPermissions` | array | 否 | 可选权限，安装卡片默认勾选、用户可取消。与 `permissions` 展平后不得重叠。 |
| `network` | array | 否 | **外部网络域名白名单**。**铁律：必须为裸域名（如 `api.deepseek.com`），绝对禁止包含 `http://`、`https://` 或 URL 路径！** |
| `releaseNotes` | string / object | 否 | 本版本变更说明，更新时显示在权限差异下方。纯文本。 |
| `update` | object | 否 | `{ url, urlCn? }`，客户端检查更新的地址。 |
| `package` | object | **分发必选** | 在线分发描述：`url`、`iconUrl`、`sha256`、`size`。**绝对禁止出现在包内清单中！** |

### ⚠️ 长度硬上限（超出会被宿主 schema 直接拒绝，报 `too_big`，装都装不上）

| 字段 | 上限 | 说明 |
| :--- | :--- | :--- |
| `name` | **64 字符** / 每个语言值 | |
| `description` | **200 字符** / 每个语言值 | **最常翻车的字段**，中英文分别计数 |
| `releaseNotes` | **500 字符** / 每个语言值 | |
| `version` | **32 字符** + 合法 semver | 非递增版本客户端不认为有更新 |
| `permissions` | **32 项** | 展平后计数 |
| `network` | **20 个**，唯一，裸主机名 | |
| `id` | **120 字符** | 同时用作安装目录名 |

> **英文描述千万不要贴着 200 写**，建议控制在 190 以内留余量——翻译时展开两三个词就超了。

### id 官方规则
```
^(?:[a-z0-9]|[a-z0-9][a-z0-9-]*[a-z0-9])(?:\.(?:[a-z0-9]|[a-z0-9][a-z0-9-]*[a-z0-9]))*$
```
- 仅小写字母 / 数字 / `.` / `-`；**不得含下划线**；不得以 `-` 开头或结尾；
- 首段不得为 Windows 设备名（`con`/`prn`/`aux`/`nul`/`com0`–`com9`/`lpt0`–`lpt9`）——否则 Windows 上建不了目录；
- `com.cherrystudio.*` 为官方保留，第三方包使用会被拒绝。

### 多语言文本（Localized text）规则
- 可以是字符串，也可以是按语言键索引的对象；
- **至少包含 `en` 或 `zh` 之一**，最多 20 个语言键；
- 解析顺序：精确 locale（`zh-TW`）→ 语言子标签（`zh`）→ `en` → `zh`；
- 写一个 `zh` 即可覆盖 `zh-CN` / `zh-TW` / `zh-HK`。

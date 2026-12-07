# Cherry Studio 原生 API 规范与 TypeScript 字典

Cherry Studio 在 MiniApp 运行时环境中通过沙箱全局注入 `window.cherry` 对象。应用必须在 `manifest.json` 中声明对应的 `permissions` 才能合法调用对应的 API。

---

## 1. 大模型对话能力 (`ai.chat`)

声明权限：`"ai.chat"`

### `window.cherry.ai.chat(options, callbacks)`（双参数流式签名）

复用宿主 Cherry Studio 中当前激活或配置的大语言模型。**实机注意：请求参数与流式回调必须拆成两个参数传入。**

```typescript
// 1. 可选前置探测
const caps = await window.cherry.ai.getCapabilities({ model: 'default' });

// 2. 双参数流式调用
await window.cherry.ai.chat(
  {
    model: 'default',
    messages: [
      { role: 'system', content: systemPrompt },
      { role: 'user', content: userPrompt }
    ]
  },
  {
    callId: 'unique-call-id',
    onChunk: (chunk) => {
      const delta = typeof chunk === 'string'
        ? chunk
        : ((chunk && (chunk.content || chunk.delta || chunk.text)) || '');
      // 增量渲染 delta
    }
  }
);

// 3. 中止进行中的请求
window.cherry.ai.cancel('unique-call-id');
```

> 注：尽量不要强传 `temperature` 等采样参数，部分推理模型会拒绝未知或受限采样参数。

---

## 2. 独立持久化存储 (`storage.*`)

声明权限：`"storage.*"` 或 `"storage.get"`, `"storage.set"`, `"storage.delete"`, `"storage.clear"`

MiniApp 拥有宿主分配的完全隔离的 Key-Value 本地数据库，生命周期跨会话持久保存，即便应用更新也不会丢失。

### API 列表：
```typescript
// 写入数据（支持复杂对象或字符串）
await window.cherry.storage.set(key: string, value: any): Promise<void>;

// 读取数据
const value = await window.cherry.storage.get(key: string): Promise<any>;

// 删除指定键
await window.cherry.storage.delete(key: string): Promise<void>;

// 清空当前应用所有存储
await window.cherry.storage.clear(): Promise<void>;
```

---

## 3. 剪贴板操作 (`clipboard.*`)

声明权限：`"clipboard.read"`, `"clipboard.write"` 或 `"clipboard.*"`

```typescript
// 写入系统剪贴板
await window.cherry.clipboard.writeText(text: string): Promise<void>;

// 读取系统剪贴板
const text = await window.cherry.clipboard.readText(): Promise<string>;
```

---

## 4. 系统级桌面通知 (`notification.show`)

声明权限：`"notification.show"` 或 `"notification.*"`

```typescript
interface NotificationOptions {
  title: string;
  body: string;
  icon?: string;
  silent?: boolean;
}

await window.cherry.notification.show(options: NotificationOptions): Promise<void>;
```

---

## 5. 主题跟随与自适应（请勿声明 `theme.*` 权限）

> ⚠️ **实机避坑（2026-12 实测确认）**：Cherry Studio 宿主的权限校验白名单**不包含** `theme.*` / `theme.get` / `theme.onChanged`。在 `manifest.json` 中写入 `"theme.*"` 会直接导致安装报错：`must be a known method or namespace wildcard`。

请使用纯 CSS `@media (prefers-color-scheme: dark)` 与页面内建明暗切换开关：

```javascript
const prefersDark = window.matchMedia && window.matchMedia('(prefers-color-scheme: dark)').matches;
document.documentElement.setAttribute('data-theme', savedTheme || (prefersDark ? 'dark' : 'light'));
```

---

## 6. 系统外链打开 (`shell.openExternal`)

声明权限：`"shell.openExternal"` 或 `"shell.*"`

在用户的系统默认浏览器中打开指定链接，而不是在小程序 Webview 内跳转（防止跳出小程序）。

```typescript
await window.cherry.shell.openExternal(url: string): Promise<void>;
```

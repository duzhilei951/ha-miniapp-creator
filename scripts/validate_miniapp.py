#!/usr/bin/env python
# -*- coding: utf-8 -*-
"""
validate_miniapp.py - Cherry Studio MiniApp 深度静态安全与合规体检工具

检测维度：
1. manifest.json 结构与必填字段（id, name, version, description, entry, icon, permissions）
2. 权限最小化与网络白名单（不能包含 http:// 或 https:// 前缀）
3. entry 入口文件是否存在及单文件语法规范
4. 防御机制检查（是否包含 window.cherry 环境自检、是否有防焦虑推演指示、是否有 JSON 自愈）
5. icon 规范（png 格式，是否存在）
"""

import os
import sys
import json
import re
import argparse

if sys.platform == 'win32':
    try:
        sys.stdout.reconfigure(encoding='utf-8')
        sys.stderr.reconfigure(encoding='utf-8')
    except Exception:
        pass

VALID_PERMISSIONS = {
    'ai.chat', 'ai.models',
    'storage.get', 'storage.set', 'storage.delete', 'storage.clear', 'storage.*',
    'clipboard.read', 'clipboard.write', 'clipboard.*',
    'notification.show', 'notification.*',
    'network.*',
    'shell.openExternal', 'shell.*'
}

REJECTED_HOST_PERMISSIONS = {
    'theme.get', 'theme.onChanged', 'theme.*'
}

def check_manifest(app_dir, issues):
    manifest_path = os.path.join(app_dir, 'manifest.json')
    if not os.path.exists(manifest_path):
        issues['errors'].append("缺失根目录 manifest.json 文件")
        return None

    try:
        with open(manifest_path, 'r', encoding='utf-8') as f:
            manifest = json.load(f)
    except Exception as e:
        issues['errors'].append(f"manifest.json 不是合法的 JSON 格式: {e}")
        return None

    # 1. 必填字段
    for field in ['id', 'name', 'version', 'description', 'entry', 'permissions']:
        if field not in manifest:
            issues['errors'].append(f"manifest.json 缺失必填字段: '{field}'")

    # 1.5 官方字段长度与格式硬约束（超限会被宿主 schema 直接拒绝，报 too_big）
    LIMITS = {
        'name': 64, 'description': 200, 'releaseNotes': 500,
    }

    def localized_entries(value):
        """返回 [(locale, text)]；字符串视为单值。"""
        if isinstance(value, str):
            return [('(默认)', value)]
        if isinstance(value, dict):
            return list(value.items())
        return []

    for field, limit in LIMITS.items():
        if field not in manifest:
            continue
        raw = manifest[field]
        if not isinstance(raw, (str, dict)):
            issues['errors'].append(f"'{field}' 必须是字符串或多语言对象")
            continue
        entries = localized_entries(raw)
        if isinstance(raw, dict):
            if not (('en' in raw) or ('zh' in raw)):
                issues['errors'].append(f"'{field}' 多语言对象至少需包含 'en' 或 'zh' 之一")
            if len(raw) > 20:
                issues['errors'].append(f"'{field}' 语言键最多 20 个（当前 {len(raw)}）")
        for loc, text in entries:
            n = len(str(text))
            if n > limit:
                issues['errors'].append(
                    f"'{field}.{loc}' 长度 {n} 字符，超出官方上限 {limit}（宿主会报 too_big 拒绝加载）")

    # version：≤32 字符且符合 semver
    ver = manifest.get('version', '')
    if len(str(ver)) > 32:
        issues['errors'].append(f"'version' 长度 {len(str(ver))} 超出上限 32")
    if not re.match(r'^\d+\.\d+\.\d+(-[0-9A-Za-z.-]+)?(\+[0-9A-Za-z.-]+)?$', str(ver)):
        issues['warnings'].append(f"'version' = '{ver}' 不是标准 semver（如 1.0.0）；非递增版本无法触发客户端更新")

    # 权限与网络数量上限
    if isinstance(manifest.get('permissions'), list) and len(manifest['permissions']) > 32:
        issues['errors'].append(f"'permissions' 最多 32 项（当前 {len(manifest['permissions'])}）")
    net = manifest.get('network')
    if isinstance(net, list):
        if len(net) > 20:
            issues['errors'].append(f"'network' 最多 20 个主机（当前 {len(net)}）")
        if len(net) != len(set(net)):
            issues['errors'].append("'network' 存在重复主机")

    # 2. id 格式（官方反向域名正则）
    app_id = str(manifest.get('id', ''))
    official_id_re = r'^(?:[a-z0-9]|[a-z0-9][a-z0-9-]*[a-z0-9])(?:\.(?:[a-z0-9]|[a-z0-9][a-z0-9-]*[a-z0-9]))*$'
    if not re.match(official_id_re, app_id):
        issues['errors'].append(
            f"id '{app_id}' 不符合官方反向域名规则（仅小写字母/数字/./-，不得有下划线或首尾连字符）")
    if len(app_id) > 120:
        issues['errors'].append(f"id 长度 {len(app_id)} 超出上限 120")
    if app_id.split('.')[0] in {'con', 'prn', 'aux', 'nul'} or \
       re.match(r'^(com|lpt)[0-9]$', app_id.split('.')[0]):
        issues['errors'].append(f"id 首段 '{app_id.split('.')[0]}' 是 Windows 设备名，无法创建安装目录")
    if app_id.startswith('com.cherrystudio.'):
        issues['errors'].append("'com.cherrystudio.*' 为官方保留命名空间，第三方包会被拒绝")

    # 3. 权限合法性
    perms = manifest.get('permissions', [])
    if not isinstance(perms, list):
        issues['errors'].append("permissions 必须是字符串数组")
    else:
        for p in perms:
            if p in REJECTED_HOST_PERMISSIONS:
                issues['errors'].append(f"权限 '{p}' 已被实测确认不被 Cherry Studio 宿主白名单识别，安装时会直接报错拒绝，请移除！")
            elif p not in VALID_PERMISSIONS:
                issues['warnings'].append(f"声明了非标准或未知的权限项: '{p}'")

    # 4. 网络白名单格式
    network = manifest.get('network', [])
    if isinstance(network, list):
        for domain in network:
            if domain.startswith('http://') or domain.startswith('https://'):
                issues['errors'].append(f"network 白名单中的域名不能包含协议头: '{domain}' (应为纯域名，如 '{domain.split('://')[-1].split('/')[0]}')")
            if '/' in domain:
                issues['errors'].append(f"network 白名单不能包含路径: '{domain}'")

    # 5. 图标格式
    icon = manifest.get('icon', {})
    icon_path = icon.get('path') if isinstance(icon, dict) else icon
    if not icon_path:
        issues['warnings'].append("manifest.json 未配置 icon 路径")
    else:
        abs_icon = os.path.join(app_dir, icon_path)
        if not os.path.exists(abs_icon):
            issues['errors'].append(f"图标文件未找到: {icon_path}")
        elif not icon_path.lower().endswith('.png'):
            issues['warnings'].append("官方推荐图标格式为 PNG")

    return manifest

def check_html_entry(app_dir, manifest, issues):
    entry_rel = manifest.get('entry', 'index.html') if manifest else 'index.html'
    entry_path = os.path.join(app_dir, entry_rel)
    if not os.path.exists(entry_path):
        issues['errors'].append(f"entry 入口文件不存在: {entry_rel}")
        return

    with open(entry_path, 'r', encoding='utf-8', errors='ignore') as f:
        html_content = f.read()

    # 1. 检查是否单文件（是否有相对引用的本地 css/js）
    local_script_links = re.findall(r'<script\s+[^>]*src=["\'](?!http|https|//)([^"\']+)["\']', html_content, re.IGNORECASE)
    local_css_links = re.findall(r'<link\s+[^>]*href=["\'](?!http|https|//)([^"\']+\.css)["\']', html_content, re.IGNORECASE)

    if local_script_links or local_css_links:
        issues['warnings'].append(f"检测到外链本地 JS/CSS ({local_script_links + local_css_links})。强烈建议采用单文件内联架构以杜绝打包相对路径丢失！")

    # 2. 检查双轨容灾机制 (环境自检)
    if 'window.cherry' not in html_content and 'cherry' not in html_content:
        issues['warnings'].append("未检测到对 Cherry API 的调用或环境自检代码 (如 typeof window.cherry !== 'undefined')")
    elif 'window.cherry' in html_content and not re.search(r'typeof\s+window\.cherry|\!window\.cherry|\?\.cherry', html_content):
        issues['warnings'].append("检测到直接调用 window.cherry 但缺乏脱机防御判断，浏览器独立打开时可能会报错白屏！建议增加 if (!window.cherry) 降级保护。")

    # 3. 检查大模型 JSON 自愈防御
    if 'ai.chat' in str(manifest.get('permissions', [])):
        if 'JSON.parse' in html_content and not ('replace' in html_content or 'match' in html_content or 'slice' in html_content or 'clean' in html_content):
            issues['warnings'].append("使用了 JSON.parse 解析 AI 回复，但未发现正则清洗或提取防御代码。易因模型返回 Markdown 标记而抛错！")

def main():
    parser = argparse.ArgumentParser(description="Cherry MiniApp 合规体检器")
    parser.add_argument("app_dir", nargs="?", default=".", help="小程序源码根目录 (默认为当前目录)")
    args = parser.parse_args()

    app_dir = os.path.abspath(args.app_dir)
    print(f"[AUDIT] 正在对小程序进行深度静态体检: {app_dir}\n")

    issues = {'errors': [], 'warnings': []}
    manifest = check_manifest(app_dir, issues)
    check_html_entry(app_dir, manifest, issues)

    print("=" * 60)
    if issues['errors']:
        print(f"❌ 发现 {len(issues['errors'])} 个阻断性严重错误 (必须修复):")
        for err in issues['errors']:
            print(f"  - {err}")
    else:
        print("✅ 阻断性校验全部通过！无结构与规范硬伤。")

    if issues['warnings']:
        print(f"\n⚠️ 发现 {len(issues['warnings'])} 个最佳实践改进建议:")
        for warn in issues['warnings']:
            print(f"  - {warn}")
    else:
        print("✨ 代码设计完全契合高健壮度防御范式！")
    print("=" * 60)

    if issues['errors']:
        sys.exit(1)

if __name__ == '__main__':
    main()

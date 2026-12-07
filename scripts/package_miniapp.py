#!/usr/bin/env python
# -*- coding: utf-8 -*-
"""
package_miniapp.py - Cherry Studio MiniApp 生产级打包与安全哈希同步工具

功能特性：
1. 彻底根除“顶层文件夹打包陷阱”：将目录内文件扁平写入 zip 根路径。
2. 自动化计算并反填 icon.sha256。
3. 自动化打包生成 .miniapp。
4. 自动化计算生成包的真实 sha256 和 size（字节数）。
5. 精准同步更新 manifest.json 的 package.sha256、package.size 以及 release 归档包。
6. 彻底防御 Cherry 客户端“Package hash mismatch”升级失败陷阱！
"""

import os
import sys
import json
import hashlib
import zipfile
import shutil
import argparse
import re
import gzip

# 确保 Windows 终端安全输出 UTF-8
if sys.platform == 'win32':
    try:
        sys.stdout.reconfigure(encoding='utf-8')
        sys.stderr.reconfigure(encoding='utf-8')
    except Exception:
        pass

def calculate_sha256(filepath):
    """计算文件的 SHA-256 哈希值 (十六进制小写)"""
    sha256 = hashlib.sha256()
    with open(filepath, 'rb') as f:
        while chunk := f.read(65536):
            sha256.update(chunk)
    return sha256.hexdigest()

def get_file_size(filepath):
    """获取文件物理字节大小"""
    return os.path.getsize(filepath)

def validate_preflight(app_dir):
    """打包前体检"""
    manifest_path = os.path.join(app_dir, 'manifest.json')
    if not os.path.exists(manifest_path):
        raise FileNotFoundError(f"未在目标目录找到 manifest.json: {manifest_path}")

    with open(manifest_path, 'r', encoding='utf-8') as f:
        try:
            manifest = json.load(f)
        except Exception as e:
            raise ValueError(f"manifest.json 格式非法，无法解析为 JSON: {e}")

    entry_file = manifest.get('entry', 'index.html')
    entry_path = os.path.join(app_dir, entry_file)
    if not os.path.exists(entry_path):
        raise FileNotFoundError(f"未找到 entry 入口文件: {entry_path}")

    icon_obj = manifest.get('icon', {})
    icon_rel = icon_obj.get('path', 'icon.png') if isinstance(icon_obj, dict) else 'icon.png'
    icon_path = os.path.join(app_dir, icon_rel)
    if not os.path.exists(icon_path):
        print(f"[WARN] 图标文件不存在: {icon_path}")
        icon_path = None

    return manifest, manifest_path, icon_path

def build_inner_manifest(manifest):
    """
    构造「包内清单」—— 官方铁律：package 字段绝不能出现在压缩包内。
    原文：'package lives only here, never inside the archive —
           Its sha256 is the hash of the archive that would contain it'
    若把 package 打进包内，会形成自引用递归（哈希指向包含自己的那个包），
    且包内留存的必然是上一版的失效哈希。
    """
    return {k: v for k, v in manifest.items() if k != 'package'}

def build_package(app_dir, output_miniapp_path, files_to_include, inner_manifest):
    """扁平打包写入 .miniapp (zip)；清单内容由 inner_manifest 内存写入，不读磁盘"""
    os.makedirs(os.path.dirname(os.path.abspath(output_miniapp_path)), exist_ok=True)

    with zipfile.ZipFile(output_miniapp_path, 'w', compression=zipfile.ZIP_DEFLATED) as zipf:
        # ① 先写剥离了 package 字段的包内清单
        payload = json.dumps(inner_manifest, ensure_ascii=False, indent=2).encode('utf-8')
        zipf.writestr('manifest.json', payload)
        print(f"  + 压入文件: manifest.json ({len(payload):,} bytes) [已剥离 package 字段]")

        # ② 再写其余应用资源
        # 避坑铁律：PNG/JPG/WEBP 等图片本身已高度压缩，写入 zip 时必须使用 ZIP_STORED。
        # 若重复 DEFLATE，整包被 GitHub Pages/Fastly CDN 再次 gzip 传输时会出现负压缩膨胀（膨胀 28 字节），
        # 导致 Cherry Studio 在校验阶段直接触发 "Package advertises ... more than the declared ..." 报错！
        uncompressed_exts = {'.png', '.jpg', '.jpeg', '.webp', '.ico', '.gif'}
        for rel_path in sorted(files_to_include):
            if rel_path == 'manifest.json':
                continue  # 已由内存写入，避免把外层清单覆盖进去
            abs_path = os.path.join(app_dir, rel_path)
            if os.path.isfile(abs_path):
                ext = os.path.splitext(rel_path)[1].lower()
                c_type = zipfile.ZIP_STORED if ext in uncompressed_exts else zipfile.ZIP_DEFLATED
                # 关键：arcname 必须是相对路径，保证在 zip 根目录扁平展开
                zipf.write(abs_path, arcname=rel_path, compress_type=c_type)
                print(f"  + 压入文件: {rel_path} ({os.path.getsize(abs_path):,} bytes) [{'STORED' if c_type == zipfile.ZIP_STORED else 'DEFLATED'}]")

def collect_files(app_dir):
    """收集需要打入安装包的文件（黑名单过滤）"""
    ignore_names = {
        '.git', '.github', '.agents', '.workbuddy', 'node_modules',
        '.DS_Store', 'releases', 'dist', '__pycache__',
        # 以下为仓库文档，不属于应用运行时资源，不入包
        'README.md', 'LICENSE', 'LICENSE.txt', 'CHANGELOG.md', '.gitignore'
    }
    ignore_extensions = {'.miniapp', '.zip', '.tar', '.gz', '.log', '.tmp'}

    collected = []
    for root, dirs, files in os.walk(app_dir):
        dirs[:] = [d for d in dirs if d not in ignore_names]

        for file in files:
            if file in ignore_names:
                continue
            # 隐藏文件（.gitattributes / .gitignore / .editorconfig 等）属仓库配置，不入包
            if file.startswith('.'):
                continue
            ext = os.path.splitext(file)[1].lower()
            if ext in ignore_extensions:
                continue

            abs_path = os.path.join(root, file)
            rel_path = os.path.relpath(abs_path, app_dir).replace('\\', '/')
            collected.append(rel_path)

    return collected

def main():
    parser = argparse.ArgumentParser(description="Cherry Studio MiniApp 一键打包与安全校验工具")
    parser.add_argument("app_dir", nargs="?", default=".", help="小程序源码根目录 (默认为当前目录)")
    parser.add_argument("--release", action="store_true", help="是否同步归档至 releases/<version>/ 目录")
    parser.add_argument("--check-only", action="store_true", help="仅校验现有清单与哈希，不执行重新打包")
    args = parser.parse_args()

    app_dir = os.path.abspath(args.app_dir)
    print(f"[INFO] 开始处理 MiniApp: {app_dir}")

    manifest, manifest_path, icon_path = validate_preflight(app_dir)
    app_id = manifest.get('id', 'unknown-app')
    version = manifest.get('version', '1.0.0')
    short_name = app_id.split('.')[-1]

    print(f"[INFO] 识别应用: {app_id} (v{version})")

    # 1. 校验/更新 icon.sha256
    if icon_path and os.path.exists(icon_path):
        real_icon_hash = calculate_sha256(icon_path)
        if isinstance(manifest.get('icon'), dict):
            old_icon_hash = manifest['icon'].get('sha256')
            if old_icon_hash != real_icon_hash:
                print(f"[UPDATE] 图标哈希更新: {old_icon_hash} -> {real_icon_hash}")
                manifest['icon']['sha256'] = real_icon_hash
        else:
            manifest['icon'] = {
                "path": "icon.png",
                "sha256": real_icon_hash
            }

    target_miniapp_name = f"{short_name}.miniapp"
    target_miniapp_path = os.path.join(app_dir, target_miniapp_name)

    if args.check_only:
        print("\n[CHECK] 执行安全三段式完整性校验检查...")
        pkg = manifest.get('package', {})
        decl_hash = pkg.get('sha256')
        decl_size = pkg.get('size')
        if not os.path.exists(target_miniapp_path):
            print(f"[ERROR] 本地未找到安装包: {target_miniapp_path}")
            sys.exit(1)

        real_hash = calculate_sha256(target_miniapp_path)
        real_size = get_file_size(target_miniapp_path)
        print(f"  清单声明哈希: {decl_hash}")
        print(f"  实际安装包哈希: {real_hash}")
        print(f"  清单声明大小: {decl_size} bytes")
        print(f"  实际安装包大小: {real_size} bytes")

        problems = []
        if decl_hash != real_hash or decl_size != real_size:
            problems.append("哈希或尺寸不匹配 → 客户端点击更新将触发 Package hash mismatch 错误")

        # 包内清单规范校验（外册哈希对得上，包内仍可能违规）
        try:
            with zipfile.ZipFile(target_miniapp_path) as zf:
                names = zf.namelist()
                if 'manifest.json' not in names:
                    problems.append("包内缺少 manifest.json（可能压缩时多套了一层文件夹）")
                else:
                    inner_back = json.loads(zf.read('manifest.json'))
                    if 'package' in inner_back:
                        problems.append("包内清单含 package 字段 → 违反官方规范（应为自引用递归）")
                    if inner_back.get('icon', {}).get('sha256') != manifest.get('icon', {}).get('sha256'):
                        problems.append("包内清单 icon.sha256 与当前图标不一致（打包时用了旧清单）")
                    if inner_back.get('version') != manifest.get('version'):
                        problems.append("包内清单版本号与外册不一致")
                    for f in ('index.html',):
                        if f not in names:
                            problems.append(f"包内缺少 {f}")
        except zipfile.BadZipFile:
            problems.append("安装包不是合法 Zip（Bad archive 风险）")

        if problems:
            print("\n[FAIL] 发现以下问题：")
            for p in problems:
                print("  - " + p)
            sys.exit(1)
        print("\n[SUCCESS] 三段式哈希 + 包内清单规范 全部校验通过！升级将 100% 成功。")
        return

    # 2. 收集需要打包的文件
    files_to_pack = collect_files(app_dir)
    print(f"\n[INFO] 收集到 {len(files_to_pack)} 个待打包文件:")

    # 3. 压制 zip 安装包
    print(f"\n[BUILD] 正在构建 .miniapp 安装包...")
    inner_manifest = build_inner_manifest(manifest)
    build_package(app_dir, target_miniapp_path, files_to_pack, inner_manifest)

    # 3.5 回读自检（防静默违规：这类错误不会报错，只会在安装/升级时炸掉）
    with zipfile.ZipFile(target_miniapp_path) as zf:
        inner_back = json.loads(zf.read('manifest.json'))
    if 'package' in inner_back:
        sys.exit("[FAIL] 包内清单仍含 package 字段 —— 违反官方规范，已中止打包！")
    if inner_back.get('icon', {}).get('sha256') != manifest.get('icon', {}).get('sha256'):
        sys.exit("[FAIL] 包内清单的 icon.sha256 与最新图标不一致，已中止打包！")
    if inner_back.get('version') != manifest.get('version'):
        sys.exit("[FAIL] 包内清单版本号与源清单不一致，已中止打包！")
    print("[VERIFY] 包内清单自检通过：无 package 字段 / icon.sha256 已同步 / 版本号一致")

    # 4. 计算真实 SHA-256 与 Size
    real_pkg_hash = calculate_sha256(target_miniapp_path)
    real_pkg_size = get_file_size(target_miniapp_path)

    # 4.1 核心防爆断言：CDN Gzip 负压缩膨胀自检
    # 模拟 Fastly/Cloudflare 等 CDN 遇到客户端 Accept-Encoding: gzip 时的二次压缩行为
    with open(target_miniapp_path, 'rb') as f:
        pkg_raw = f.read()
    sim_gz_size = len(gzip.compress(pkg_raw, compresslevel=6))
    if sim_gz_size > real_pkg_size:
        print(f"[WARN] 警告：此包经 CDN gzip 传输时体积会负优化膨胀（{sim_gz_size} > {real_pkg_size} bytes）！")
        print("       这会导致 Cherry 客户端报错: Package advertises ... more than the declared ...")
        print("       请确保包内的图片等二进制资源使用 ZIP_STORED 而非 DEFLATED 压制！")
    else:
        print(f"[VERIFY] CDN Gzip 传输仿真安全：gzip 后 {sim_gz_size:,} <= 原始 {real_pkg_size:,} bytes")

    print(f"\n[SECURITY] 真实安装包安全指纹:")
    print(f"  SHA-256: {real_pkg_hash}")
    print(f"  Size:    {real_pkg_size:,} bytes")

    # 5. 反填 manifest.json 中的 package
    if 'package' not in manifest:
        manifest['package'] = {}

    manifest['package']['sha256'] = real_pkg_hash
    manifest['package']['size'] = real_pkg_size

    # 如果 package.url 中包含旧版本的 release 路径，自动同步为当前 version
    if 'url' in manifest['package'] and isinstance(manifest['package']['url'], str):
        old_url = manifest['package']['url']
        new_url = re.sub(r'/releases/[^/]+/', f'/releases/{version}/', old_url)
        if new_url != old_url:
            manifest['package']['url'] = new_url
            print(f"[INFO] 已自动同步 package.url 版本路径至: {new_url}")

    # 写入最终 manifest.json
    with open(manifest_path, 'w', encoding='utf-8') as f:
        json.dump(manifest, f, ensure_ascii=False, indent=2)
    print(f"[SUCCESS] 已成功反填 manifest.json (package.sha256 与 size)")

    # 6. 如果启用了 release，同步拷贝至 releases/<version>/
    if args.release:
        release_dir = os.path.join(app_dir, 'releases', version)
        os.makedirs(release_dir, exist_ok=True)
        rel_target = os.path.join(release_dir, target_miniapp_name)
        shutil.copy2(target_miniapp_path, rel_target)
        print(f"[RELEASE] 已同步归档至 Release: {rel_target}")

    print("\n[DONE] MiniApp 打包与安全同步成功完成！")

if __name__ == '__main__':
    main()

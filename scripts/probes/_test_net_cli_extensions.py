#!/usr/bin/env python3
"""精选后的扩展中心契约探针。

旧版 60 条目里混有与 Android ARM64-v8a 逆向/构建/汉化无关的媒体、组网、
跨平台语言和裸机交叉编译。本探针守住精简结果，同时确认补上的 Android
逆向、构建、SDK、Python 与汉化工具都进入 catalog、配方和 Linux 脚本执行链路。
"""
import json
import os
import re
import sys
from collections import Counter

ROOT = os.path.abspath(os.path.join(os.path.dirname(__file__), "..", ".."))
EXT = os.path.join(ROOT, "app", "src", "main", "assets", "extensions")
DRAW = os.path.join(ROOT, "app", "src", "main", "res", "drawable")
RECIPES = os.path.join(ROOT, "app", "src", "main", "assets", "linux", "ubuntu-recipes.json")
BRIDGE = os.path.join(ROOT, "app", "src", "main", "java", "app", "dsh", "mobile", "engine", "LinuxExtensionBridge.kt")
MGR = os.path.join(ROOT, "app", "src", "main", "java", "app", "dsh", "mobile", "engine", "ExtensionManager.kt")
ACT = os.path.join(ROOT, "app", "src", "main", "java", "app", "dsh", "mobile", "ExtensionStoreActivity.kt")

REMOVED_IDS = [
    "zig", "bun", "sqlite", "ffmpeg", "imagemagick", "openssh", "android-tools",
    "vim", "llama-cpp", "media-tools", "net-tools", "cross-arm-none-eabi",
    "cross-aarch64-elf", "shell-prompt", "net-tunnel", "net-cloudflared",
    "vpn-client", "net-capture", "net-bench",
]
NEW_IDS = [
    "r8", "android-platform-34", "android-platform-35", "android-platform-36",
    "android-ndk", "qemu-amd64", "jadx", "dex2jar", "cfr", "vineflower",
    "bundletool", "apkeditor", "android-python", "lief", "android-l10n",
]
SCRIPT_IDS = [
    "r8", "android-platform-34", "android-platform-35", "android-platform-36",
    "android-ndk", "qemu-amd64", "jadx", "dex2jar", "cfr", "vineflower",
    "bundletool", "apkeditor", "lief", "uv", "cli-tools",
]

fails = []
checks = 0


def ok(name, cond, hint=""):
    global checks
    checks += 1
    if cond:
        print("  [OK]   %s" % name)
    else:
        print("  [FAIL] %s -> %s" % (name, hint))
        fails.append(name)


def read(p):
    with open(p, encoding="utf-8") as f:
        return f.read()


cat = json.loads(read(os.path.join(EXT, "catalog.json")))
cat_zh = json.loads(read(os.path.join(EXT, "catalog.zh-rCN.json")))
recipes = {r["id"]: r for r in json.loads(read(RECIPES))["recipes"]}
items = {i["id"]: i for i in cat["items"]}
items_zh = {i["id"]: i for i in cat_zh["items"]}
ids = [i["id"] for i in cat["items"]]

print("\n[A] 精简后的条目集")
ok("catalog 数量已从 60 减到 56", len(ids) == 56, str(len(ids)))
for rid in REMOVED_IDS:
    ok("已移除无关/失效条目 %s" % rid, rid not in items)
for eid in NEW_IDS:
    ok("已补充条目 %s" % eid, eid in items and eid in items_zh)
for eid in ("cli-tools", "uv", "pip-packaging"):
    ok("保留 CLI 条目 %s" % eid, eid in items)
ok("中英条目数与顺序一致", [i["id"] for i in cat["items"]] == [i["id"] for i in cat_zh["items"]])
ok("中英 packages 逐条一致",
   all(a["packages"] == b["packages"] for a, b in zip(cat["items"], cat_zh["items"])))
ok("中英 linuxOnly 逐条一致",
   all(a.get("linuxOnly") == b.get("linuxOnly") for a, b in zip(cat["items"], cat_zh["items"])))
ok("分类只剩 5 类且顺序连续",
   [k for k, _ in Counter(i.get("categoryKey") for i in cat["items"]).items()] ==
   ["lang", "build", "debug", "reverse", "cli"],
   str(Counter(i.get("categoryKey") for i in cat["items"])))
for label, doc in (("en", cat), ("zh", cat_zh)):
    seen, prev, dup = set(), None, []
    for it in doc["items"]:
        k = it.get("categoryKey", "")
        if k != prev:
            if k in seen:
                dup.append(k)
            seen.add(k)
            prev = k
    ok("%s 每个分类只出现一段" % label, not dup, str(dup))

print("\n[B] 新条目内容")
NEW_REQUIRED = {
    "r8": ["d8", "r8", "retrace"],
    "jadx": ["jadx"],
    "dex2jar": ["d2j-dex2jar"],
    "cfr": ["cfr"],
    "vineflower": ["vineflower"],
    "bundletool": ["bundletool"],
    "apkeditor": ["apkeditor"],
    "android-ndk": ["ndk-build"],
    "android-python": ["python3", "androguard"],
}
for eid, bins in NEW_REQUIRED.items():
    it = items.get(eid, {})
    ok("%s 声明了工具二进制" % eid, all(b in it.get("bins", []) for b in bins), str(it.get("bins")))
for eid in ("r8", "android-platform-34", "android-platform-35", "android-platform-36",
            "android-ndk", "qemu-amd64", "jadx", "dex2jar", "cfr", "vineflower",
            "bundletool", "apkeditor", "android-python", "lief", "android-l10n"):
    ok("%s 标为 linuxOnly" % eid, items.get(eid, {}).get("linuxOnly") is True)
ok("uv 保留 Termux 原生能力", items.get("uv", {}).get("linuxOnly") in (None, False))

print("\n[C] 配方与脚本执行")
for rid in NEW_IDS:
    ok("%s 有 Ubuntu 配方" % rid, rid in recipes)
for rid in SCRIPT_IDS:
    r = recipes.get(rid, {})
    ok("%s 使用 dsh-script 虚拟包" % rid,
       any(p.startswith("dsh-script:") for p in r.get("packages", [])), str(r.get("packages")))
    ok("%s 有 requires/install/verify/remove" % rid,
       bool(r.get("install")) and bool(r.get("verify")) and bool(r.get("remove")),
       "install=%s verify=%s remove=%s" % (bool(r.get("install")), bool(r.get("verify")), bool(r.get("remove"))))
ok("cli-tools 通过 requires 安装 fd-find/bat 并提供包装",
   "fd-find" in recipes.get("cli-tools", {}).get("requires", [])
   and any("ln -sf /usr/bin/fdfind" in c for c in recipes.get("cli-tools", {}).get("install", []))
   and any("ln -sf /usr/bin/batcat" in c for c in recipes.get("cli-tools", {}).get("install", [])))
ok("pip-packaging 仍映射 Ubuntu 包", "python3-poetry" in recipes.get("pip-packaging", {}).get("packages", []))
ok("android-l10n 包含翻译工具链",
   {"translate-toolkit", "python3-polib", "python3-babel", "gettext", "libxml2-utils"}.issubset(
       set(recipes.get("android-l10n", {}).get("packages", []))))
ok("apk-reverse 包含 smali + Procyon",
   {"libsmali-java", "procyon-decompiler"}.issubset(
       set(recipes.get("apk-reverse", {}).get("packages", []))))
ok("android-buildtools 已去掉 partial aapt2/d8 提示",
   recipes.get("android-buildtools", {}).get("partial") in (None, [])
   and "aapt2" in recipes.get("android-buildtools", {}).get("bins", []))
ok("只存在于脚本配方的包不混入 apt 索引检查",
   all(not p.startswith("dsh-script:")
       for r in recipes.values()
       for p in r.get("requires", [])))
src_bridge = read(BRIDGE)
ok("bridge 支持脚本虚拟包", "SCRIPT_PREFIX" in src_bridge and "isScriptPackage" in src_bridge)
ok("bridge 批量安装入口", "fun installPackages(" in src_bridge)
ok("bridge 写入脚本安装标记", "var/lib/dsh-ext/" in src_bridge and "markScriptInstalled" in src_bridge)
ok("LinuxPackageManager 快照合并脚本标记", "dsh-ext" in read(os.path.join(
    ROOT, "app", "src", "main", "java", "app", "dsh", "mobile", "engine", "LinuxPackageManager.kt")))
ok("UI 批量安装/修复改走 bridge", read(ACT).count("LinuxExtensionBridge.installPackages(") >= 2)

print("\n[D] 图标资源")
def drawable_exists(res):
    return any(os.path.isfile(os.path.join(DRAW, res + ext))
               for ext in (".xml", ".png", ".webp", ".jpg"))
for eid in NEW_IDS:
    it = items.get(eid, {})
    res = it.get("iconRes", "")
    ok("%s 图标 %s 存在" % (eid, res), bool(res) and drawable_exists(res))
wrong = sorted({i.get("iconRes") for i in cat["items"] if i.get("iconRes")
                and not drawable_exists(i.get("iconRes"))})
ok("所有 catalog 图标可解析", not wrong, str(wrong))

print("\n[E] UI 兼容旧分类与无 root 提示")
for loc in ("values", "values-zh-rCN", "values-de", "values-pt-rBR", "values-th"):
    p = os.path.join(ROOT, "app", "src", "main", "res", loc, "strings.xml")
    s = read(p)
    for key in ("ext_cat_cli", "ext_cat_network", "ext_state_needs_root", "ext_state_needs_root_hint"):
        ok("%s 有 %s" % (loc, key), 'name="%s"' % key in s)
src_act = read(ACT)
ok("UI 仍认识旧媒体/组网分类键", '"media"' in src_act and '"net"' in src_act)
ok("rootOnly 字段仍保留", 'val rootOnly: Boolean = false' in read(MGR))

print("\n" + "-" * 68)
print("checks=%d failed=%d" % (checks, len(fails)))
print("RESULT: %s" % ("PASSED" if not fails else "FAILED: " + ", ".join(fails)))
sys.exit(1 if fails else 0)

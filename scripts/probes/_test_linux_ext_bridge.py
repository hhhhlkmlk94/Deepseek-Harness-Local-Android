#!/usr/bin/env python3
"""Linux 扩展桥接探针（Ubuntu 配方版）。

旧探针解析 ALPINE_NAMES/UBUNTU_NAMES 等六张映射表；这些表已删除。现在校验：
- LinuxExtensionBridge.kt 不再含映射表，而是读取 ubuntu-recipes.json；
- 配方中每个 apt 包名都存在于本地 noble 索引快照；
- 版本差异、partial 缺失、不可用条目与 UI/Agent 调用所需 API 仍存在。
"""
import gzip
import json
import os
import re
import sys

ROOT = os.path.abspath(os.path.join(os.path.dirname(__file__), "..", ".."))
BRIDGE = os.path.join(ROOT, "app/src/main/java/app/dsh/mobile/engine/LinuxExtensionBridge.kt")
RECIPES = os.path.join(ROOT, "app/src/main/assets/linux/ubuntu-recipes.json")
CATALOG = os.path.join(ROOT, "app/src/main/assets/extensions/catalog.json")
APTIDX = os.path.join(ROOT, "scripts/probes/data/aptindex-names.txt.gz")

src = open(BRIDGE, encoding="utf-8").read()
data = json.load(open(RECIPES, encoding="utf-8"))
recipes = {r["id"]: r for r in data["recipes"]}
cat = json.load(open(CATALOG, encoding="utf-8"))
have = set(l.strip() for l in gzip.open(APTIDX, "rt", encoding="utf-8", errors="ignore") if l.strip() and not l.startswith("#"))

fails = []
checks = 0
def ok(name, cond, detail=""):
    global checks
    checks += 1
    print(("  [OK]   " if cond else "  [FAIL] ") + name + ((" -> " + str(detail)) if detail and not cond else ""))
    if not cond:
        fails.append(name)

ok("bridge sources recipes", "ubuntu-recipes.json" in src and "assets.open(RECIPE_ASSET)" in src)
ok("Termux->Alpine/Ubuntu maps removed", all(x not in src for x in ("ALPINE_NAMES", "UBUNTU_NAMES", "ALPINE_MAP", "UBUNTU_MAP", "ALPINE_UNAVAILABLE", "UBUNTU_UNAVAILABLE")))
ok("bridge has no Alpine family branch", "Family.ALPINE" not in src)
ok("bridge exposes packagesOf(ext,...)", "fun packagesOf(\n        ext: ExtensionManager.Extension" in src)
ok("bridge exposes resolvePackages with null for unknown", re.search(r"fun resolvePackages\([\s\S]{0,600}\?: return null", src) is not None)
ok("bridge exposes install commands", "fun installCommands(" in src)
ok("bridge exposes verify commands", "fun verifyCommands(" in src)
ok("bridge reads version packages", "r.versions.firstOrNull { it.id == versionId }" in src)
ok("bridge handles partial note", "r.partial" in src and "fun partialNote(" in src)
ok("bridge handles unavailable", "r.unavailable" in src and "fun unavailableReason(" in src)

# recipe + index checks
models = ["openjdk-17", "python", "clang", "php", "android-buildtools", "apk-reverse", "mono", "dotnet", "lua", "jadx", "uv", "android-ndk"]
ok("key recipes exist", all(k in recipes for k in models), [k for k in models if k not in recipes])
ok("openjdk default package", recipes.get("openjdk-17", {}).get("packages") == ["openjdk-17-jdk"])
versions = {v["id"]: v for v in recipes.get("openjdk-17", {}).get("versions", [])}
ok("openjdk versions map to jdk packages",
   versions.get("openjdk8", {}).get("packages") == ["openjdk-8-jdk"]
   and versions.get("openjdk21", {}).get("packages") == ["openjdk-21-jdk"])
phpv = {v["id"]: v for v in recipes.get("php", {}).get("versions", [])}
ok("php 8.3 available, 8.2/8.4 unavailable",
   phpv.get("php83", {}).get("packages") == ["php8.3"]
   and not phpv.get("php82", {}).get("packages")
   and not phpv.get("php84", {}).get("packages"))
ok("ubuntu-specific renames and requires",
   "fd-find" in recipes.get("cli-tools", {}).get("requires", [])
   and "python3-poetry" in recipes.get("pip-packaging", {}).get("packages", [])
   and "mono-complete" in recipes.get("mono", {}).get("packages", []))
ok("android-buildtools has full apt toolchain",
   recipes.get("android-buildtools", {}).get("partial") in (None, [])
   and "aapt" in recipes.get("android-buildtools", {}).get("packages", [])
   and "zipalign" in recipes.get("android-buildtools", {}).get("packages", [])
   and "aapt2" in recipes.get("android-buildtools", {}).get("bins", []))
ok("r8 recipe provides d8/r8/retrace",
   set(["d8", "r8", "retrace"]).issubset(set(recipes.get("r8", {}).get("bins", []))))
ok("apk-reverse has apktool + jdk + smali + procyon",
   set(["apktool", "openjdk-21-jdk", "libsmali-java", "procyon-decompiler"]).issubset(set(recipes.get("apk-reverse", {}).get("packages", []))))

missing = []
for rid, r in recipes.items():
    for p in r.get("packages", []):
        if p.startswith("dsh-script:"):
            continue
        if p not in have:
            missing.append(f"{rid}:{p}")
    for p in r.get("requires", []):
        if p not in have:
            missing.append(f"{rid}:requires:{p}")
    for v in r.get("versions", []):
        for p in v.get("packages", []):
            if p not in have:
                missing.append(f"{rid}/{v['id']}:{p}")
ok("every recipe apt package/requires exists in noble index", not missing, ",".join(missing[:8]))
ok("script recipes use explicit requires", all(
    r.get("requires") and all(p in have for p in r.get("requires", []))
    for r in recipes.values()
    if any(p.startswith("dsh-script:") for p in r.get("packages", [])) and r.get("id") != "qemu-amd64"
))
ok("script recipes have remove commands", all(
    bool(r.get("remove"))
    for r in recipes.values()
    if any(p.startswith("dsh-script:") for p in r.get("packages", []))
))
ok("recipe ids match catalog", set(recipes) == {x["id"] for x in cat["items"]})
# fix.8：catalog.bins（平台无关声明）与 recipe.bins（Linux 侧执行集）允许已知的
# 平台差异，但不允许无意识漂移——差异集合必须落在白名单内，改了_catalog 忘了
# recipe（或反之）会在下一次数据重整时被这里拦住。
KNOWN_BINS_DIFF = {
    "android-buildtools": {"d8", "zipalign"},
    "meson": {"meson"},
    "apk-reverse": {"d2j-dex2jar", "jadx", "baksmali", "procyon", "smali"},
}
for _item in cat["items"]:
    _rec = recipes.get(_item["id"])
    if not _rec:
        continue
    _diff = set(_item.get("bins") or []) ^ set(_rec.get("bins") or [])
    _allowed = KNOWN_BINS_DIFF.get(_item["id"], set())
    ok(f"bins diff within whitelist: {_item['id']}", _diff <= _allowed,
       f"diff={sorted(_diff)} allowed={sorted(_allowed)}")
# fix.6：Alpine family 已在本分支移除（activeFamily 恒 UBUNTU），用户可见文案
# 不得再出现该发行版名 —— EN catalog 的 coverage 条目曾残留 "Alpine only"。
import json as _json
for _cat_path in ("catalog.json", "catalog.zh-rCN.json"):
    _cat = _json.load(open(os.path.join(ROOT, "app/src/main/assets/extensions", _cat_path),
                           encoding="utf-8"))
    ok(f"no Alpine mentions in {_cat_path}",
       "Alpine" not in _json.dumps(_cat, ensure_ascii=False))
ok("every available recipe has install and verify",
   all((r.get("unavailable") or (r.get("install") and r.get("verify")))
       for r in recipes.values()))
ok("every packaged version has install and verify",
   all((not v.get("packages")) or (v.get("install") and v.get("verify"))
       for r in recipes.values() for v in r.get("versions", [])))

print(f"\nchecks={checks} failed={len(fails)}")
sys.exit(1 if fails else 0)

#!/usr/bin/env python3
"""Ubuntu 配方表探针：catalog 每个条目必须有一份配方，且不再保留 Alpine 映射。"""
import json
import os
import sys

ROOT = os.path.abspath(os.path.join(os.path.dirname(__file__), "..", ".."))
CATALOG = os.path.join(ROOT, "app", "src", "main", "assets", "extensions", "catalog.json")
RECIPES = os.path.join(ROOT, "app", "src", "main", "assets", "linux", "ubuntu-recipes.json")
BRIDGE = os.path.join(ROOT, "app", "src", "main", "java", "app", "dsh", "mobile", "engine", "LinuxExtensionBridge.kt")
CATALOG2 = os.path.join(ROOT, "app", "src", "main", "assets", "extensions", "catalog.zh-rCN.json")

fails = []
checks = 0

def ok(cond, name, detail=""):
    global checks
    checks += 1
    print(("  [OK]   " if cond else "  [FAIL] ") + name + ((" - " + str(detail)) if detail else ""))
    if not cond:
        fails.append(name)

ok(os.path.isfile(RECIPES), "ubuntu-recipes.json exists")
if not os.path.isfile(RECIPES):
    sys.exit(1)
data = json.load(open(RECIPES, encoding="utf-8"))
cat = json.load(open(CATALOG, encoding="utf-8"))
ids = [x["id"] for x in cat["items"]]
ok(data.get("format") == 1, "recipe format = 1")
ok(data.get("distro") == "ubuntu-24.04", "recipe distro = ubuntu-24.04")
recs = data.get("recipes", [])
rids = [x.get("id") for x in recs]
ok(len(rids) == len(set(rids)), "recipe ids unique")
ok(set(rids) == set(ids), "recipe ids cover catalog exactly", f"missing={sorted(set(ids)-set(rids))} extra={sorted(set(rids)-set(ids))}")
ok(rids == ids, "recipe order matches catalog")
for r in recs:
    rid = r.get("id")
    if r.get("unavailable"):
        ok(not r.get("packages") and not r.get("versions"), f"{rid}: unavailable recipe has no packages/versions")
        continue
    ok(bool(r.get("packages")) or any(v.get("packages") for v in r.get("versions", [])), f"{rid}: has packages or a packaged version")
    for v in r.get("versions", []):
        if v.get("packages"):
            ok(bool(v.get("install")) and bool(v.get("verify")), f"{rid}/{v.get('id')}: install+verify commands present")
        else:
            ok(bool(v.get("unavailable")), f"{rid}/{v.get('id')}: empty version carries an unavailable reason")
    if r.get("packages"):
        ok(bool(r.get("install")) and bool(r.get("verify")), f"{rid}: default install+verify commands present")
    # fix.6：脚本型配方的结构守卫。下载必须最先发生（失败不摧毁既有安装）、
    # 带 sha256 校验；卸载命令与版本元数据必须存在。
    if any(str(p).startswith("dsh-script:") for p in (r.get("packages") or [])):
        ok(r.get("packages") == ["dsh-script:" + rid], f"{rid}: script recipe carries its dsh-script virtual package")
        ok(isinstance(r.get("version", ""), str), f"{rid}: script recipe version is a string (may be empty for tool collections)")
        ok(bool(r.get("remove")), f"{rid}: script recipe has remove commands")
        inst = r.get("install") or []
        if any("http" in c for c in inst):
            ok("curl" in inst[0] and "sha256sum -c" in inst[0],
               f"{rid}: download+sha256 is the first install command")
            ok(not any("rm -rf /opt" in c for c in inst[:1]),
               f"{rid}: no destructive /opt removal before download")

src = open(BRIDGE, encoding="utf-8").read()
ok("ubuntu-recipes.json" in src, "bridge reads ubuntu-recipes.json")
ok("ALPINE_NAMES" not in src and "UBUNTU_NAMES" not in src and "ALPINE_MAP" not in src, "Alpine/Ubuntu translation maps removed")
ok("packagesOf(ext" in src and "installCommands" in src and "verifyCommands" in src, "bridge exposes recipe packages/install/verify")
ok("LinuxRootfsCatalog.Family.ALPINE" not in src, "bridge has no Alpine family branch")

for p in (CATALOG, CATALOG2):
    d = json.load(open(p, encoding="utf-8"))
    ok(len(d["items"]) == len(ids), os.path.basename(p) + " item count matches")

print(f"\nchecks={checks} failed={len(fails)}")
sys.exit(1 if fails else 0)

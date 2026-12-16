#!/usr/bin/env python3
"""Ubuntu 引导包安装探针。

旧版本锁定 `apk add` 分支与 rc/timedOut 日志。Alpine 分支移除后，守：
- 引导包统一走 installPackagesApt；
- 失败保留 raw 输出（不再是空白）；
- node 走官方 tarball，不再有 APK_PACKAGE 判断；
- attempted 标记语义与缺失包核对仍在。
"""
import os
import re
import sys

ROOT = os.path.abspath(os.path.join(os.path.dirname(__file__), "..", ".."))
ENV = open(os.path.join(ROOT, "app/src/main/java/app/dsh/mobile/engine/LinuxEnvironmentManager.kt"), encoding="utf-8").read()

# 取 ensureBootstrapPackages 函数体
m = re.search(r"fun ensureBootstrapPackages\(option: LinuxRootfsCatalog\.Option\) \{(.*?)\n    \}\n", ENV, re.S)
body = m.group(1) if m else ""
body_code = "\n".join(l for l in body.splitlines() if not l.strip().startswith(("*", "//", "/*")))
fails = []
checks = 0
def ok(name, cond, why=""):
    global checks
    checks += 1
    print(("  ok   " if cond else "  FAIL ") + name + ((" -> " + why) if why and not cond else ""))
    if not cond:
        fails.append(name)

ok("ensureBootstrapPackages found", bool(body))
ok("bootstrap no longer calls apk", "apk add" not in body_code and "/sbin/apk" not in ENV)
ok("bootstrap delegates to installPackagesApt", "installPackagesApt(option, pkgs)" in body)
ok("bootstrap logs failure raw tail", 'bootstrap failed (will retry next boot): " + res.raw.take(400)' in body)
ok("bootstrap writes attempted marker on failure", 'mark.writeText("attempted:" + pkgs.joinToString(","))' in body)
ok("bootstrap checks probe files before success", 'val filesOk = BOOTSTRAP_PROBE_FILES.all { File(root, it).isFile }' in body)
ok("node install is unconditional for Ubuntu", 'runCatching { installNodeTarball(option) }' in body and 'NodeStrategy.APK_PACKAGE' not in body)
ok("bootstrap still checks flavor extra packages via apt", 'verifyAptInstalled(option.flavor.extraPackages, option)' in body)
ok("bootstrap mark no longer has flavor suffix logic", 'val mark = File(root, BOOTSTRAP_MARKER)' in body)
ok("missingPackages uses apt verifier", 'fun missingPackages(option: LinuxRootfsCatalog.Option, packages: List<String>): List<String> =\n        verifyAptInstalled(packages, option)' in ENV)
ok("node tarball version pinned", 'version = "24.9.0"' in open(os.path.join(ROOT, "app/src/main/java/app/dsh/mobile/engine/LinuxRootfsCatalog.kt"), encoding="utf-8").read())

print(f"\n{checks} checks, {len(fails)} failed")
sys.exit(1 if fails else 0)

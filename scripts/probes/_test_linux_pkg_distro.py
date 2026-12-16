#!/usr/bin/env python3
"""Linux 包管理器探针（Ubuntu 24.04 / APT only）。

旧的 APK/APT 双发行版分派探针已随 Alpine 移除。现在守：
- LinuxPackageManager 只走 apt/dpkg；
- LinuxEnvironmentManager 的两步安装、依赖收尾、绝对软链相对化仍在；
- 调用方（EngineLauncher / Cap）也用 dpkg-query 而不是 apk。
"""
import os
import re
import sys

ROOT = os.path.abspath(os.path.join(os.path.dirname(__file__), "..", ".."))
def read(rel):
    p = os.path.join(ROOT, rel)
    return open(p, encoding="utf-8", errors="replace").read() if os.path.isfile(p) else ""

PKG = read("app/src/main/java/app/dsh/mobile/engine/LinuxPackageManager.kt")
ENV = read("app/src/main/java/app/dsh/mobile/engine/LinuxEnvironmentManager.kt")
CAT = read("app/src/main/java/app/dsh/mobile/engine/LinuxRootfsCatalog.kt")
LAUNCH = read("app/src/main/java/app/dsh/mobile/engine/LinuxEngineLauncher.kt")
CAP = read("app/src/main/java/app/dsh/mobile/engine/cap/LinuxCap.kt")

fails = []
checks = 0
def ok(name, cond, why=""):
    global checks
    checks += 1
    print(("  ok   " if cond else "  FAIL ") + name + ((" -> " + why) if why and not cond else ""))
    if not cond:
        fails.append(name)

ok("LinuxPackageManager exists", bool(PKG))
ok("package manager has no apk path", "/sbin/apk" not in PKG and "apk add" not in PKG and "apk del" not in PKG)
ok("install delegates to APT two-step", "env.installPackagesApt(opt, packages, timeoutMs, onLine)" in PKG)
ok("snapshot uses dpkg-query", "dpkg-query" in PKG and "lib/apk/db/installed" not in PKG)
ok("snapshot only accepts installed state", 'startsWith("ii")' in PKG)
ok("remove uses apt-get with non-root dpkg", "apt-get" in PKG and "dpkg::options::=--force-not-root" in PKG and '"remove", "-y"' in PKG)
ok("search uses apt-cache", "apt-cache" in PKG)
ok("post-install heal hook still present", "healPackageFiles(" in PKG and "repairAbsoluteLinksDeep(" in PKG)
ok("cache invalidated after install/remove", PKG.count("invalidate(opt)") >= 2)
ok("installDevToolbox uses Ubuntu packages", '"git", "make", "python3"' in PKG)

ok("catalog postInstallArgv has APT branch", "PackageManager.APT -> listOf(" in CAT)
ok("postInstallArgv runs quirks before configure", CAT.find("/etc/dsh-glibc-quirks.sh") != -1 and CAT.find("/etc/dsh-glibc-quirks.sh") < CAT.find('"--configure", "-a"'))
ok("apt.conf forces dpkg --force-not-root", "DPkg::Options" in CAT and "--force-not-root" in CAT)
ok("apt sources are trusted deb822", "Trusted: yes" in CAT and "ubuntu.sources" in CAT)
ok("apt sources use ABI-specific archive", '"ubuntu-ports" else "ubuntu"' in CAT)
ok("Node comes from official tarball", "node-v24.9.0-linux-" in CAT and "GLIBC_NODE_PATH" in CAT)

ok("environment installs with apt-get -d install", "apt-get -d install" in ENV)
ok("environment installs debs with dpkg --force-not-root -i", 'dpkg --force-not-root -i' in ENV)
ok("environment configures with dpkg --configure -a", "postInstallArgv(option)" in ENV and "--configure" in CAT)
ok("environment normalizes deep absolute symlinks", "repairAbsoluteLinksDeep(rootfsDir(option))" in ENV)
ok("environment clears stale apt archives", "resetAptArchives" in ENV)
ok("environment verifies packages with dpkg-query", "verifyAptInstalled" in ENV and "dpkg-query" in ENV)
ok("environment has no apk/APK branches", "/sbin/apk" not in ENV and "PackageManager.APK" not in ENV and "verifyApkInstalled" not in ENV)
ok("environment logs apt bootstrap failure", "bootstrap failed (will retry next boot)" in ENV and "res.raw.take(400)" in ENV)

ok("EngineLauncher apkAdd delegates to APT", "env.installPackagesApt(option, packages, timeoutMs)" in LAUNCH and "/sbin/apk" not in LAUNCH)
ok("EngineLauncher apkList uses dpkg-query", "dpkg-query" in LAUNCH and "/sbin/apk" not in LAUNCH)
ok("EngineLauncher node path is /opt/node", "GLIBC_NODE_PATH" in LAUNCH and "APK_PACKAGE" not in LAUNCH)
ok("LinuxCap counts dpkg status", "var/lib/dpkg/status" in CAP and 'File(root, "lib/apk/db/installed")' not in CAP)
ok("LinuxCap reports apt manager", '.put("pkg_manager", "apt")' in CAP)

print(f"\n{checks} checks, {len(fails)} failed")
sys.exit(1 if fails else 0)

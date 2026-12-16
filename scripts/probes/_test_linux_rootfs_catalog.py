#!/usr/bin/env python3
"""Linux rootfs 目录探针（Ubuntu 24.04 唯一发行版）。

旧版本探针锁定 Alpine/Alpine Edge、flavor 展开、Bundled rootfs。现在目录只保留
Ubuntu + APT + 官方 Node tarball：这里守新的契约，同时确认 Alpine 资产/分支真的
被移除，避免只剩 UI 选项却仍走旧路径。
"""
import os
import re
import sys

ROOT = os.path.abspath(os.path.join(os.path.dirname(__file__), "..", ".."))
def read(rel):
    p = os.path.join(ROOT, rel)
    return open(p, encoding="utf-8", errors="replace").read() if os.path.isfile(p) else ""

CAT = read("app/src/main/java/app/dsh/mobile/engine/LinuxRootfsCatalog.kt")
ENV = read("app/src/main/java/app/dsh/mobile/engine/LinuxEnvironmentManager.kt")
ASSETS = os.path.join(ROOT, "app", "src", "main", "assets", "linux")

fails = []
checks = 0

def ok(name, cond, detail=""):
    global checks
    checks += 1
    print(("  [OK]   " if cond else "  [FAIL] ") + name + ((" - " + str(detail)) if detail and not cond else ""))
    if not cond:
        fails.append(name)

ok("rootfs 目录源码存在", bool(CAT))
ok("Family 只保留 UBUNTU", 'UBUNTU("ubuntu")' in CAT and "ALPINE" not in CAT)
ok("PackageManager 只保留 APT", "enum class PackageManager { APT }" in CAT and "PackageManager.APK" not in CAT)
ok("NodeStrategy 只保留 OFFICIAL_TARBALL", "enum class NodeStrategy { OFFICIAL_TARBALL }" in CAT and "NodeStrategy.APK_PACKAGE" not in CAT)
ok("RootfsSource 只保留 Remote", "data class Remote" in CAT and "Bundled" not in CAT)
ok("只有一个 Ubuntu option", CAT.count("family = Family.UBUNTU") == 1 and "family = Family." in CAT)
ok("默认项是 Ubuntu", "isDefault = true" in CAT and "defaultOption" in CAT)
ok("Ubuntu 使用 APT", re.search(r"family = Family\.UBUNTU[\s\S]{0,600}pkgManager = PackageManager\.APT", CAT) is not None)
ok("Ubuntu 使用 glibc quirks", "needsGlibcQuirks = true" in CAT)
ok("Ubuntu interp 按 ABI 选择", "/lib/aarch64-linux-gnu/ld-linux-aarch64.so.1" in CAT and "/lib/x86_64-linux-gnu/ld-linux-x86-64.so.2" in CAT)
ok("Ubuntu 镜像四条源且带 sha256", CAT.count("ubuntu-base-24.04.5-base-arm64.tar.gz") == 4 and "a91d5a93010193712d346d761372b7c9db6dfcf093893161c64ca107f05914f2" in CAT)
ok("Node 固定 24.9.0 与 sha256", 'version = "24.9.0"' in CAT and "5a5b1dc4906e891a655d2f0689db664879724f2d9e63309486fd588172a052bc" in CAT)
ok("apt 源按 ABI 选 ubuntu-ports/ubuntu", '"ubuntu-ports" else "ubuntu"' in CAT)
ok("deb822 源带 Trusted: yes", '"Trusted: yes"' in CAT)
ok("postInstallArgv 先 quirks 后 dpkg configure",
   CAT.find("/etc/dsh-glibc-quirks.sh") != -1 and CAT.find("/etc/dsh-glibc-quirks.sh") < CAT.find('"--configure", "-a"'))
ok("glibcQuirksScript 包含 ldconfig shim", "ldconfig.dshreal" in CAT and "ldconfig.real" in CAT)
ok("环境管理器不再引用 APK/Family.ALPINE",
   "PackageManager.APK" not in ENV and "Family.ALPINE" not in ENV and "sbin/apk" not in ENV)
ok("环境管理器不再读取内置 rootfs 资产", "rootfs-bootstrap.tgz" not in ENV and "openAssetRootfs" not in ENV)
ok("环境管理器不再迁移 Alpine rootfs", "legacy Alpine rootfs ignored" in ENV and "migrated legacy rootfs" not in ENV)
ok("环境管理器版本标签只有 Ubuntu", '"ubuntu-24.04.5-base"' in ENV and "alpine-3." not in ENV)
ok("随包 Alpine rootfs 已删除", not os.path.exists(os.path.join(ASSETS, "rootfs-bootstrap.tgz")) and not os.path.exists(os.path.join(ASSETS, "rootfs-bootstrap-x86_64.tgz")))
ok("随包 APK 索引快照已删除", not os.path.exists(os.path.join(ASSETS, "apkindex-names.txt")))
ok("Ubuntu 首次需要下载（离线不可首次部署）", "ubuntu-base" in CAT and "Remote" in CAT)

print(f"\nchecks={checks} failed={len(fails)}")
if fails:
    print("FAILED:", ", ".join(fails))
sys.exit(1 if fails else 0)

#!/usr/bin/env python3
"""可选 x86_64/QEMU 支持探针。
- 只在 arm64 主机显式调用时安装，不进入默认部署；
- 用动态 qemu-user（qemu-user-static 是静态 PIE，当前 loader 不支持）；
- 无 binfmt_misc，只提供显式 amd64 / amd64-uname 包装；
- 端点、路由、门脚本与文档入口齐全。
"""
import gzip
import os
import sys

ROOT = os.path.abspath(os.path.join(os.path.dirname(__file__), "..", ".."))
def read(rel):
    p = os.path.join(ROOT, rel)
    return open(p, encoding="utf-8", errors="replace").read() if os.path.isfile(p) else ""

CAT = read("app/src/main/java/app/dsh/mobile/engine/LinuxRootfsCatalog.kt")
ENV = read("app/src/main/java/app/dsh/mobile/engine/LinuxEnvironmentManager.kt")
CAP = read("app/src/main/java/app/dsh/mobile/engine/cap/LinuxCap.kt")
BRIDGE = read("app/src/main/java/app/dsh/mobile/engine/AgentBridge.kt")
EPC = read("app/src/main/java/app/dsh/mobile/engine/EndpointCatalog.kt")
GATE = read("app/src/main/assets/gates/dev-linux")

fails = []
checks = 0
def ok(name, cond, detail=""):
    global checks
    checks += 1
    print(("  [OK]   " if cond else "  [FAIL] ") + name + ((" -> " + str(detail)) if detail and not cond else ""))
    if not cond:
        fails.append(name)

ok("catalog has amd64 base source", "fun amd64BaseSource()" in CAT and "e77b6f10c2590cef872b33ee9f635a0e3fd1f57fb074c0e52b5c7f56147a0c86" in CAT)
ok("catalog exposes sysroot path", 'QEMU_AMD64_SYSROOT = "/opt/dsh-amd64"' in CAT)
ok("catalog package index has qemu-user",
   "qemu-user" in set(l.strip() for l in gzip.open(os.path.join(ROOT, "scripts/probes/data/aptindex-names.txt.gz"), "rt", encoding="utf-8", errors="ignore")))
ok("QEMU support is optional (not in default bootstrap)", "ensureQemuAmd64(" in ENV and "ensureQemuAmd64(" not in ENV.split("fun ensureDeployed")[1].split("fun ensureBootstrapPackages")[0])
ok("QEMU uses dynamic qemu-user, not static PIE", 'listOf("qemu-user")' in ENV and '"qemu-user-static"' not in ENV)
ok("QEMU wrapper amd64 created", 'File(binDir, "amd64")' in ENV and "qemu-x86_64 -L" in ENV)
ok("QEMU wrapper amd64-uname created", 'File(binDir, "amd64-uname")' in ENV)
ok("QEMU install verifies x86_64", 'check.stdout.trim() != "x86_64"' in ENV)
ok("QEMU install downloads+extracts amd64 sysroot", "downloadRootfsArchive(" in ENV and "amd64BaseSource()" in ENV and "untar(ins, staging, pending)" in ENV)
ok("QEMU install normalizes nested symlinks", "repairAbsoluteLinksDeep(staging)" in ENV)
ok("QEMU does not register binfmt", "binfmt" in ENV and "update-binfmts" not in ENV and "register" not in ENV)
ok("QEMU only on arm64 hosts", 'abi != "arm64-v8a" && abi != "aarch64"' in ENV)
ok("QEMU status/install endpoints exist", "fun qemuAmd64Status(" in CAP and "fun qemuAmd64Install(" in CAP)
ok("QEMU endpoints are cap-gated", "CapabilityGate.enabled(ctx, CapabilityGate.LINUX)" in CAP and "CapabilityGate.can(ctx, CapabilityGate.LINUX)" in CAP)
ok("QEMU routes registered", '/dev/linux/qemu-amd64"' in BRIDGE and '/dev/linux/qemu-amd64/install"' in BRIDGE)
ok("QEMU endpoints documented", "linux/qemu-amd64" in EPC and "linux/qemu-amd64/install" in EPC)
ok("gate exposes qemu-amd64", "qemu-amd64" in GATE and "/dev/linux/qemu-amd64/install" in GATE)
ok("gate documents no-binfmt limitation", "不注册 binfmt" in GATE)
ok("docs mention single-process/static limitation", "single-process/static x86_64 tools work" in CAP)

print(f"\nchecks={checks} failed={len(fails)}")
sys.exit(1 if fails else 0)

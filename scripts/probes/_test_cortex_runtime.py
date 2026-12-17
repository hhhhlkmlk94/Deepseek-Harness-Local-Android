#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""Cortex v1.28.0 根免劳动态链接器运行时的静态/资产/接线守卫。

覆盖：
- 上游 hook 与 libc6-dev overlay 资产的确切大小、SHA-256；
- Linux Workspace 的运行器部署、标记校验、apt pin、glibc 补丁和 overlay 安装；
- Ubuntu 24.04 / targetSdk 28 的 arm64 运行范围；
- 引擎/终端/执行器进入 Cortex 的接线；
- node-pty 的宿主路径映射与 Xvfb LD_PRELOAD 宿主路径修复。
"""
import hashlib
import os
import re
import subprocess
import sys
import tarfile

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(os.path.dirname(HERE))
ENGINE = os.path.join(ROOT, "app", "src", "main", "java", "app", "dsh", "mobile", "engine")
ASSETS = os.path.join(ROOT, "app", "src", "main", "assets", "linux")
HOOK = os.path.join(ASSETS, "libcortex-hook-arm64.so")
OVERLAY = os.path.join(ASSETS, "devpkgs-arm64.tar.gz")
SCRIPT = os.path.join(ASSETS, "dsh_linux.sh")

checks = 0
failed = 0


def ok(cond, msg):
    global checks, failed
    checks += 1
    if cond:
        print("  ok   " + msg)
    else:
        failed += 1
        print("  FAIL " + msg)


def read(path):
    with open(path, encoding="utf-8") as f:
        return f.read()


def sha256(path):
    h = hashlib.sha256()
    with open(path, "rb") as f:
        for chunk in iter(lambda: f.read(1 << 20), b""):
            h.update(chunk)
    return h.hexdigest()


def strip_comments(src):
    src = re.sub(r"/\*.*?\*/", "", src, flags=re.S)
    src = re.sub(r"//[^\n]*", "", src)
    return src


def main():
    for p in (HOOK, OVERLAY, SCRIPT):
        if not os.path.isfile(p):
            print("FATAL: missing " + p)
            return 2
    runtime = read(os.path.join(ENGINE, "LinuxCortexRuntime.kt"))
    runner = read(os.path.join(ENGINE, "LinuxContainerRunner.kt"))
    launcher = strip_comments(read(os.path.join(ENGINE, "LinuxEngineLauncher.kt")))
    cfg = strip_comments(read(os.path.join(ENGINE, "EngineConfig.kt")))
    env_mgr = strip_comments(read(os.path.join(ENGINE, "LinuxEnvironmentManager.kt")))
    catalog = strip_comments(read(os.path.join(ENGINE, "LinuxRootfsCatalog.kt")))
    activity = read(os.path.join(ROOT, "app", "src", "main", "java", "app", "dsh", "mobile", "LinuxActivity.kt"))
    pty_c = read(os.path.join(ROOT, "app", "src", "main", "cpp", "dsh_pty_exec.c"))
    notice = read(os.path.join(ROOT, "NOTICE"))

    print("[A] 随包 hook 为本树重建（v1.28.0 源 + DSH spawn/execveat 修复），指纹固定")
    ok(os.path.getsize(HOOK) == 263976, "A1 hook 大小为 263976 字节")
    ok(sha256(HOOK) == "9c130f80c5e842626acbb9035dfdcff280a1ca0fcd0e3d6245ce4dce0596f65a",
       "A2 hook SHA-256 与本树重建产物一致")
    ok(sha256(OVERLAY) == "53fad9025c1ee97352d21c125f3e20f67898ce7e20105873065164163ec13071",
       "A3 devpkgs overlay SHA-256 固定")
    ok("const val VERSION = \"cortex-v1.28.0-dsh2\"" in runtime, "A4 DSH 运行时版本标记")
    ok("private const val HOOK_SIZE = 263_976L" in runtime, "A5 部署时校验 hook 大小")
    ok("const val HOOK_REL = \"usr/lib/libcortex-hook.so\"" in runtime, "A6 hook 落在 rootfs/usr/lib")
    # fix.6：运行时部署也校验内容哈希，与 A2、verify-apk-assets.py 三方同源。
    ok("9c130f80c5e842626acbb9035dfdcff280a1ca0fcd0e3d6245ce4dce0596f65a" in runtime
       and "HOOK_SHA256" in runtime, "A7 部署时校验 hook SHA-256（与 A2/verify 同源）")

    print("[B] Ubuntu 24.04 / glibc 2.39 兼容层")
    for pkg in ("libc6 libc6-dev libc6-dbg", "libc-bin", "libc-dev-bin", "locales"):
        ok("Package: " + pkg in runtime, "B1 apt pin 覆盖 " + pkg)
    ok("Pin-Priority: -1" in runtime, "B2 pin 优先级阻止 stock glibc 覆盖")
    ok("CortexLinkerPatcher.patchAllDynamicLinkers(root)" in runtime,
       "B3 修改 glibc 的 set_robust_list/clone3/rseq 调用点")
    devpkgs = read(os.path.join(ENGINE, "CortexDevPackages.kt"))
    ok('const val STATUS_RESOURCE = "var/lib/cortex/devpkgs/status"' in devpkgs,
       "B4 使用 Cortex dev overlay 的 dpkg 状态")
    ok("CortexDevPackages.ensureInstalled" in runtime, "B5 安装 libc6-dev 等 5 个开发包")
    ok('GLIBC_SERIES = "2.39"' in read(os.path.join(ENGINE, "CortexDevPackages.kt")),
       "B6 overlay 要求 glibc 2.39")
    # fix.8：GLIBC_SERIES 与 rootfs catalog 的 libc 字面量必须同源 —— 两处独立
    # 维护时，rootfs 升 24.10（glibc 2.40）会让 ensure() 硬失败且报错不可操作。
    ok('libc = "glibc 2.39"' in catalog and 'GLIBC_SERIES = "2.39"' in
       read(os.path.join(ENGINE, "CortexDevPackages.kt")),
       "B6d rootfs catalog libc 与 overlay GLIBC_SERIES 一致（同升同降）")
    ok('APT::Sandbox::Seccomp \\"false\\";' in catalog or 'APT::Sandbox::Seccomp "false";' in catalog,
       "B6b apt 关闭自己的 seccomp，避免与 Android app 过滤器叠加")
    ok('GODEBUG="${GODEBUG:-netdns=cgo}"' in read(SCRIPT),
       "B6c Go 程序默认走 libc resolver")
    with tarfile.open(OVERLAY, "r:gz") as tf:
        names = set(tf.getnames())
        status = tf.extractfile("var/lib/cortex/devpkgs/status").read().decode("utf-8")
    for needle in (
        "var/lib/cortex/devpkgs/status",
        "usr/include/stdio.h",
        "usr/lib/aarch64-linux-gnu/libc.so",
    ):
        ok(needle in names, "B7 overlay 含 " + needle)
    for pkg in ("libc6-dev", "libc-dev-bin", "libcrypt-dev", "linux-libc-dev", "rpcsvc-proto"):
        ok("Package: " + pkg in status, "B8 overlay 登记 " + pkg)

    print("[C] rootfs 准备顺序与运行范围")
    ok("fun ensureCortexRuntime" in env_mgr, "C1 存在 ensureCortexRuntime")
    ok("ensureCortexRuntime(option)" in env_mgr, "C2 部署/修复/版本漂移路径调用运行时准备")
    ok("LinuxCortexRuntime.ensure(" in env_mgr, "C3 调用共享运行时安装器")
    ok("ensureCortexRuntime(target)" in runner, "C4 执行器 probe 前重新确认运行时")
    ok("ensureCortexRuntime(option)" in launcher, "C5 引擎 readiness 前重新确认运行时")
    ok("availableOnThisAbi" in catalog and "= IS_ARM64" in catalog,
       "C6 Linux Workspace 只在 arm64 设备开放")
    ok("targetSdk = 28" in read(os.path.join(ROOT, "app", "build.gradle.kts")),
       "C7 保持 targetSdk 28（Cortex v1.28 兼容基线）")
    ok("ensureGlibc(root, option, log)" in runtime, "C8 glibc 补丁有幂等签名检查")
    ok("tmp/shm" in runtime and "dev/shm" in runtime, "C9 准备 shm 目录")

    print("[D] 进入运行时：ld.so + LD_PRELOAD，不走旧 seccomp loader")
    ok('const val HOOK_ASSET = "linux/libcortex-hook-arm64.so"' in runtime,
       "D1 部署 hook 资产")
    ok('const val RUNNER_ASSET = "linux/dsh_linux.sh"' in runtime,
       "D2 部署 shell 启动器")
    ok('const val DEVPKGS_ASSET = "linux/devpkgs-arm64.tar"' in runtime and
       'const val DEVPKGS_ASSET_GZ = "linux/devpkgs-arm64.tar.gz"' in runtime,
       "D2b 同时兼容 APK 内的 .tar（AGP 自动展开）与源码树 .tar.gz")
    ok("listOf(DEVPKGS_ASSET, DEVPKGS_ASSET_GZ)" in runtime,
       "D2c 按顺序探测两个 overlay 资产名")
    ok('LINUX_RUNNER_NAME = "dsh_linux"' in cfg, "D3 运行器名统一")
    ok("dsh-linux-runner-cortex-v1" in cfg and "isLinuxRunner" in cfg,
       "D4 以标记校验启动器")
    ok("LinuxCortexRuntime.RUNNER_ASSET" in cfg, "D5 启动器从 APK asset 读取")
    ok("Sandbox.CORTEX" in runner, "D6 执行器默认走 Cortex 分支")
    ok("falling back to Cortex runtime" in runner, "D7 chroot 失败时明示退回 Cortex")
    ok("DSH_NODE=${nodePath(option)}" in launcher, "D8 引擎 env 仍提供 guest node 路径")
    ok("dsh_alpine" not in strip_comments(runner),
       "D9 执行器不再引用旧 loader")
    ok("dsh_alpine" not in strip_comments(read(os.path.join(ENGINE, "LinuxSandbox.kt"))) or
       "CORTEX" in read(os.path.join(ENGINE, "LinuxSandbox.kt")),
       "D10 沙箱策略默认 CORTEX")

    print("[E] 终端、PTY 与 X11 宿主路径")
    ok("DSH_TERMINAL_RUNNER" in launcher and "DSH_TERMINAL_ROOTFS" in launcher,
       "E1 node-pty 仍能拿到 Cortex 启动器")
    ok("CORTEX_ROOT" in launcher, "E2 引擎/终端 env 带 CORTEX_ROOT")
    ok("ensureAliases(ctx, rootfs)" in launcher, "E3 引擎/终端共用 /eng /ws /dsh 别名")
    ok("ensureAliases(ctx, rootfs)" in cfg, "E4 执行器入口也落地别名")
    ok("cortex_guest_path" in pty_c and "is_android_host_path" in pty_c,
       "E5 dsh_pty_exec 把 guest cwd/pidfile 映到 rootfs")
    ok("cwd = cortex_guest_path(" in pty_c and "pidfile = cortex_guest_path(" in pty_c,
       "E6 cwd 与 pidfile 都经过映射")
    ok('KBSHIM=${' + "'$'" + '}CORTEX_ROOT/usr/lib/libdsh-setuid-shim.so' in activity,
       "E7 Xvfb/xterm 的 shim LD_PRELOAD 使用宿主 rootfs 绝对路径")
    ok("lib/dsh-setuid-shim.so" not in activity or "CORTEX_ROOT" in activity,
       "E8 X11 LD_PRELOAD 不再只给 guest 绝对路径")

    print("[F] 启动脚本语法与授权")
    r = subprocess.run(["sh", "-n", SCRIPT], capture_output=True, text=True)
    ok(r.returncode == 0, "F1 dsh_linux.sh 通过 POSIX sh 语法检查")
    ok("Apache License" in read(os.path.join(ROOT, "third_party", "cortex", "LICENSE")),
       "F2 保留 Cortex Apache-2.0 许可证")
    ok("Cortex" in notice and "Apache-2.0" in notice, "F3 NOTICE 标明 Cortex 归属")
    ok("dsh_alpine.c" not in notice, "F4 NOTICE 不再声明已删除的旧 loader")

    print("\n%d checks, %d failed" % (checks, failed))
    return 1 if failed else 0


if __name__ == "__main__":
    sys.exit(main())

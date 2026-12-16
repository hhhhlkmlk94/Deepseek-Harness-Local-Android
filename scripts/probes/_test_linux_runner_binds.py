#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""Cortex 运行时的路径视图：别名、宿主透传、执行器 argv。

旧 seccomp loader 用 `-m guest:host` 在用户态逐条翻译绑定。Cortex 的
LD_PRELOAD hook 已经把 /data、/storage、/sdcard 等 Android 宿主根原样透传；
DSH 剩余的虚拟别名（/eng、/ws、/dsh）改为 rootfs 内的绝对符号链接。
因此新的执行器不再构造 bind 参数，仍保持「同一份视图」给引擎、终端与执行器。
"""
import os
import re
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(os.path.dirname(HERE))
ENGINE = os.path.join(ROOT, "app", "src", "main", "java", "app", "dsh", "mobile", "engine")
CFG = os.path.join(ENGINE, "EngineConfig.kt")
CORTEX = os.path.join(ENGINE, "LinuxCortexRuntime.kt")
LAUNCHER = os.path.join(ENGINE, "LinuxEngineLauncher.kt")
RUNNER = os.path.join(ROOT, "app", "src", "main", "java", "app", "dsh", "mobile", "engine", "LinuxContainerRunner.kt")
SCRIPT = os.path.join(ROOT, "app", "src", "main", "assets", "linux", "dsh_linux.sh")
HOOK_PATHS = os.path.join(ROOT, "third_party", "cortex", "hook", "paths.c")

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


def strip_comments(src):
    src = re.sub(r"/\*.*?\*/", "", src, flags=re.S)
    src = re.sub(r"//[^\n]*", "", src)
    return src


def main():
    for p in (CFG, CORTEX, LAUNCHER, RUNNER, SCRIPT, HOOK_PATHS):
        if not os.path.isfile(p):
            print("FATAL: missing " + p)
            return 2
    cfg = strip_comments(read(CFG))
    cortex = read(CORTEX)
    launcher = strip_comments(read(LAUNCHER))
    runner = strip_comments(read(RUNNER))
    script = read(SCRIPT)
    hook_paths = strip_comments(read(HOOK_PATHS))

    print("[A] 执行器 argv 是 Cortex 约定，不再伪造旧 bind 参数")
    m = re.search(r"fun linuxContainerArgv\((.{0,1800}?)\n    \}", cfg, re.S)
    ok(m is not None, "A0 linuxContainerArgv 可定位")
    body = m.group(1) if m else ""
    ok("LinuxCortexRuntime.ensureAliases(ctx, rootfs)" in body,
       "A1 执行前落地 /eng /ws /dsh 别名")
    ok('return listOf(runner.absolutePath, rootfs.absolutePath, interp)' in body,
       "A2 返回 runner + host rootfs + guest interp")
    ok('add("-m")' not in body and '"-m"' not in body,
       "A3 不再传递无效的 -m bind 参数")

    print("[B] 别名是 rootfs 内符号链接，不是前缀翻译表")
    for guest in ('"/eng"', '"/ws"', '"/dsh"'):
        ok(guest in cortex, "B1 ensureAliases 覆盖 %s" % guest)
    ok("Files.createSymbolicLink" in cortex, "B2 用真实符号链接")
    ok("Files.isSymbolicLink" in cortex, "B3 幂等检查已有符号链接")
    ok("occupied by a real path" in cortex, "B4 真目录占位时拒绝覆盖并报错")
    ok("ensureAliases(ctx, root)" in cortex, "B5 安装时调用 ensureAliases")
    ok("ensureAliases(ctx, rootfs)" in launcher, "B6 引擎/终端就绪时调用 ensureAliases")

    print("[C] Cortex hook 原生透传 Android 宿主根")
    for token in ('"/data"', '"/storage"', '"/sdcard"', '"/system"', '"/proc"'):
        ok(token in hook_paths, "C hook 透传 %s" % token)
    ok("/dev/shm" in hook_paths, "C2 /dev/shm 特判进 rootfs")

    print("[D] 引擎与终端 argv 已去掉旧 -m 绑定")
    argv_blocks = re.findall(r"val argv = buildList \{([\s\S]*?)\n        \}", launcher)
    ok(len(argv_blocks) >= 2, "D1 找到引擎/终端两个 argv 构造块")
    ok(all('add("-m")' not in b for b in argv_blocks), "D2 两个 argv 块都不再添加 -m")
    ok("DSH_TERMINAL_BINDS" not in launcher,
       "D3 不再把旧绑定表编码进 DSH_TERMINAL_BINDS")
    ok("DSH_TERMINAL_RUNNER" in launcher and "DSH_TERMINAL_ROOTFS" in launcher,
       "D4 node-pty 仍收到 runner / rootfs")

    print("[E] 启动脚本只消费 Cortex 三件套")
    ok('while [ "$#" -gt 0 ] && [ "$1" = "-m" ]' in script,
       "E1 兼容跳过遗留 -m 参数")
    ok('ROOTFS="$1"' in script and 'INTERP="$2"' in script and 'GUEST="$3"' in script,
       "E2 依次取 host rootfs、guest interp、guest program")
    ok('export LD_PRELOAD="$ROOTFS/usr/lib/libcortex-hook.so"' in script,
       "E3 预加载 rootfs 内的 Cortex hook")
    ok('exec "$ROOTFS$INTERP"' in script, "E4 通过 Ubuntu 自己的 ld.so 启动")
    ok('--argv0 sh' in script and '"$ROOTFS/bin/sh"' in script,
       "E5 用 guest shell 承载脚本/静态程序")
    ok("execv(program, &argv[4])" not in runner,
       "E6 执行器不走旧 loader 的固定路径")

    print("\n%d checks, %d failed" % (checks, failed))
    return 1 if failed else 0


if __name__ == "__main__":
    sys.exit(main())

#!/usr/bin/env python3
"""给 Android runtime 的开发者工具 Worker 补 `--expose-internals`。

## 背景

Android runtime 把 `node-addon-require-builtin` 换成了纯 JS 兼容层
（见 collect-termux-runtime.sh），它依赖主引擎启动参数中的
`--expose-internals` 才能 `require("internal/modules/esm/loader")`。

`@deepseek-ai/dsh-experimental-inspector` 的 `spawnWorker()` 创建 Worker 时
显式写了 `execArgv: []`，Worker 内第一行又导入
`@deepseek-ai/dsh-app-boot/worker/profile-resolution-bootstrap`，后者无条件
调用 `requireBuiltin("internal/modules/esm/loader")`。纯 JS 兼容层在 Worker
里拿不到 `--expose-internals`，启用“开发者工具”时就报：

    Cannot find module 'internal/modules/esm/loader'
    Require stack:
    - /eng/lib/node_modules/node-addon-require-builtin/lib/index.js

修复只在 Android runtime 的打包阶段给这个 Worker 传回
`--expose-internals`，不改其他 Worker，也不改上游包的行为。

幂等；锚点缺失时非零退出，避免静默漏打补丁。
"""
from __future__ import annotations

import io
import os
import sys

TARGET = "lib/node_modules/@deepseek-ai/dsh-experimental-inspector/lib/index.js"
MARK = "DSH_ANDROID_INSPECTOR_WORKER"

OLD = (
    "\t\tworkerData: boot,\n"
    "\t\ttransferList: [boot.hostSourcePort],\n"
    "\t\texecArgv: []\n"
)

NEW = (
    "\t\tworkerData: boot,\n"
    "\t\ttransferList: [boot.hostSourcePort],\n"
    "\t\t// [" + MARK + "] The Android JS fallback for node-addon-require-builtin\n"
    "\t\t// needs --expose-internals inside this Worker; the bootstrap imported by\n"
    "\t\t// worker.js requires internal/modules/esm/loader.\n"
    "\t\texecArgv: process.execArgv.includes(\"--expose-internals\")\n"
    "\t\t\t? [\"--expose-internals\"]\n"
    "\t\t\t: []\n"
)


def patch_source(src: str) -> str | None:
    if MARK in src:
        return None
    if OLD not in src:
        raise SystemExit(
            "inspector worker: spawnWorker 的 execArgv 锚点未识别（上游形态变了？）"
        )
    if src.count(OLD) != 1:
        raise SystemExit(
            "inspector worker: execArgv 锚点出现 %d 次，拒绝猜测要改哪一处"
            % src.count(OLD)
        )
    return src.replace(OLD, NEW, 1)


def main() -> int:
    if len(sys.argv) != 2:
        print("usage: patch-inspector-worker.py <runtime root>", file=sys.stderr)
        return 2
    root = sys.argv[1]
    target = os.path.join(root, *TARGET.split("/"))
    if not os.path.isfile(target):
        # 这个包是 dsh 的直接依赖；不存在时说明 runtime 不完整或上游改了包名。
        # 交付出去会让“开发者工具”入口直接消失，不能静默 skip。
        raise SystemExit("inspector worker: 未找到 %s（runtime 不完整？）" % target)
    with io.open(target, encoding="utf-8") as f:
        src = f.read()
    new = patch_source(src)
    if new is None:
        print("inspector worker: 已打过补丁，跳过")
        return 0
    with io.open(target, "w", encoding="utf-8", newline="") as f:
        f.write(new)
    print("inspector worker: 已给 spawnWorker 补 --expose-internals")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())

# DSH Mobile

<p align="center">
  <img src="docs/promo/dsh-mobile-github.png" alt="DSH Mobile — DeepSeek Harness for Android" width="100%">
</p>

**The complete Android port of DeepSeek Harness — the official dsh engine running as-is inside the app sandbox. No root, no Termux, no PC needed.**

> 🌐 [中文](README.md) · [Deutsch](README.de.md)


<!-- 徽章区：左边看"有多少人在用"，右边看"项目是否健康"。 -->
[![Downloads](https://img.shields.io/github/downloads/Soodok/Deepseek-Harness-Local-Android/total?style=for-the-badge&label=downloads&color=2563eb)](https://github.com/Soodok/Deepseek-Harness-Local-Android/releases)
[![Stars](https://img.shields.io/github/stars/Soodok/Deepseek-Harness-Local-Android?style=for-the-badge&color=f59e0b)](https://github.com/Soodok/Deepseek-Harness-Local-Android/stargazers)
[![Release](https://img.shields.io/github/v/release/Soodok/Deepseek-Harness-Local-Android?style=for-the-badge&color=16a34a)](https://github.com/Soodok/Deepseek-Harness-Local-Android/releases/latest)

[![CI](https://github.com/Soodok/Deepseek-Harness-Local-Android/actions/workflows/android-build.yml/badge.svg)](https://github.com/Soodok/Deepseek-Harness-Local-Android/actions/workflows/android-build.yml)
![Platform](https://img.shields.io/badge/Platform-Android%208.0%2B%20~%2016-3ddc84?logo=android&logoColor=white)
![Engine](https://img.shields.io/badge/engine-dsh%200.3.0--rc.1-4b5563)
![Runtime](https://img.shields.io/badge/runtime-bionic%20Node.js-5fa04e?logo=nodedotjs&logoColor=white)
![License](https://img.shields.io/badge/license-MIT-brightgreen)
[![Last commit](https://img.shields.io/github/last-commit/Soodok/Deepseek-Harness-Local-Android?color=64748b)](https://github.com/Soodok/Deepseek-Harness-Local-Android/commits/main)
[![QQ](https://img.shields.io/badge/QQ%E7%BE%A4-1128769016-12b7f5?logo=tencentqq&logoColor=white)](https://github.com/Soodok/Deepseek-Harness-Local-Android#%E5%8F%8D%E9%A6%88)
[![Telegram](https://img.shields.io/badge/Telegram-Join_group-26A5E4?logo=telegram&logoColor=white)](https://t.me/+4VN3pYyH6i8yNDA1)
[![Afdian](https://img.shields.io/badge/Afdian-Sponsor-946ce6?style=for-the-badge&logo=heart&logoColor=white)](https://afdian.com/a/114514soodok)

[中文](README.md) · [English](#introduction)

---

## Introduction

DSH Mobile is the **complete Android port of [DeepSeek Harness](https://github.com/deepseek-ai/deepseek-harness)** — DeepSeek's open-source Agent framework. A complete Node.js Agent engine runs inside the app sandbox, listening on the `127.0.0.1` loopback — sessions, credentials, and workspaces **stay on your phone**. Install and go; whether model requests leave the device depends on the model service endpoint you configure.

## 🎯 What This Is · What This Is Not

**This is**: the **complete Android port of DeepSeek Harness** (`@deepseek-ai/dsh`). The engine is the official upstream code (pinned to `0.3.0-rc.2`) — plugin system, WebUI, and tool-calling chain all come from upstream. What this project supplies is the Android-side runtime: a self-built bionic Node.js runtime with a verified dependency closure, foreground-service keep-alive, privilege tiers, and the Extension Center. **Anything desktop dsh can do, this can do** — just inside the phone's sandbox.

**This is not**:

- ❌ **Not a self-built AI agent framework** — agent logic, plugin system, and context management all belong to DeepSeek Harness. This project is a **port**, not a replacement, and it does not compete with upstream
- ❌ **Not an on-device LLM app** — no model weights, no local inference. Models are reached through the API endpoint you configure, exactly as with desktop dsh
- ❌ **Not a phone-automation agent** — accessibility screen reading/tapping is **one of the tools** handed to the agent, not the product itself
- ❌ **Not a proot / distro-container solution** — the default native mode has no Linux container and no distro rootfs: the Node.js runtime and the whole toolchain ship as native Android (bionic) binaries inside the APK, so install-and-go needs no container to initialise. **An optional Linux Workspace does exist** (Ubuntu 24.04 via the Cortex v1.28.0 `LD_PRELOAD` glibc runtime) for glibc compatibility and `apt`; it is off by default

In one line: **looking for a way to run dsh on Android without Termux? This is it.**

## ⚡ Measured Performance

All figures come from real-device / emulator testing, not theory:

| Metric | Measured | Environment |
|---|---|---|
| **Cold start to engine ready** | **3.4 s** | OnePlus 15T (Android 16), real device |
| **Cold start, mainstream phones** | **5 – 6 s** | Mid-range devices from various OEMs |
| **Cold start, weakest device** | **13 s** | Unisoc watch with **3 GB RAM** |
| **Cold start, emulator** | **2.2 – 2.7 s** | x86_64 / 2.5 GB RAM |
| **Memory with parallel services** | **< 400 MB** | Engine + multiple toolchains running together |
| **Android compatibility** | **8.0 → 16** | Requires WebView ≥ Chrome 85 (APIs polyfilled; Chrome 96 verified) |
| **APK size** | **full ~161 MB / lite ~34 MB** | Full bundles Node.js; noruntime downloads it on first launch |
| **Runtime zip** | **130.8 MB → 418.1 MB unpacked, 15292 files** | Same zip for both package flavours |

### Why it is this fast

Most Android agent setups cannot be fast for a **structural** reason: they build a
Linux environment on the device (Termux + apt), run a proot container
(glibc rootfs, 500 MB – 2 GB), or ship a frozen Termux snapshot. All three have to
*prepare* a lot before the engine can start — unpack a rootfs, mount pseudo
filesystems, bootstrap a package index.

DSH Mobile has **no layer in between**:

| Approach | What sits between you and the engine | Cold start |
|---|---|---|
| Termux, manual setup | Perl/bash boot chain + apt + env init | minutes |
| proot + Ubuntu | kernel → proot → glibc → distro → Node | 10 s+, fails on weaker devices |
| Frozen snapshot | unpack rootfs → fix paths → start | tens of seconds |
| **DSH Mobile** | **— straight `execve` of bionic Node** | **~3 s** |

The entire runtime dsh needs is compiled to **Android-native (bionic) binaries and
shipped inside the APK**. The runtime does not need to "boot" — it is already there.
Cold start really only does three things: unpack (first launch only), start Node,
wait for the loopback port.

That a 3 GB Unisoc watch runs this at all is the architecture proving itself:
proot + glibc would not even fit its rootfs in that much RAM.

## 🔨 Compiling on the Phone

This is the part we most want to emphasise, and the part where most alternatives fall
short — **the broadest compilation environment**. Others either let you run scripts or
leave you to wrestle a toolchain together yourself. Here it is one tap, then you compile.

**20 toolchains, one-tap install, ready to build.**

> The Extension Center is now a curated **Android ARM64-v8a reverse-engineering, build, repackaging and localization** list: **56 entries** across 5 categories (language runtimes, build and tooling, debugging, reverse engineering, terminal tools). Irrelevant media, networking, bare-metal cross-compiling and language runtimes were removed; jadx, dex2jar, CFR, Vineflower, smali/baksmali, Android SDK platforms and NDK, R8/D8, QEMU x86_64 user-mode emulation, LIEF and localization tooling were added.

### Not "can run a script" — a complete build chain

| Category | Toolchain | Binaries |
|---|---|---|
| **C / C++** | Clang / LLVM | `clang` `clang++` **`make`** |
| **JVM** | OpenJDK 17 | `java` **`javac`** `jar` |
| **Android build** | android-buildtools | `aapt` `aapt2` **`apksigner`** **`gradle`** `d8` |
| **Build system** | CMake | `cmake` |
| **Rust** | Rust | `rustc` `cargo` |
| **Go** | Go | `go` `gofmt` |
| **Python** | Python | `python3` `pip3` |
| **Other languages** | Ruby / PHP / Lua / Perl | `ruby` `gem` `php` `lua` `perl` |
| **Version control** | Git | `git` |
| **Archiving** | Archivers | `zip` `unzip` `xz` |
| **Media** | FFmpeg / ImageMagick | `ffmpeg` `ffprobe` `magick` `convert` |
| **Database** | SQLite | `sqlite3` |
| **Remote** | OpenSSH / ADB | `ssh` `scp` `adb` `fastboot` |
| **Local inference** | llama.cpp | `llama-server` `llama-cli` `llama-embedding` |
| **Editor** | Vim | `vim` |

### Three build chains, all verified on a real phone

**① Native C / C++** — clang + make + cmake. Produces `.so` files and builds NDK projects.

**② Java / Android** — OpenJDK 17 + gradle + aapt2 + apksigner + d8. **This is a genuinely
complete chain that produces an APK**; we used it to build this project's own extensions on
the phone.

There is a trap on this path worth knowing: the gradle launcher bundled inside
`android-buildtools` is **broken out of the box** on Android's toybox environment —
`/system/bin/xargs` is the toybox build and does not strip quotes, so it passes
`"-Xmx64m"` to the JVM verbatim and you get `Could not find or load main class "-Xmx64m"`.
The bundled JDK also hardcodes `user.home` and `java.io.tmpdir` to fixed paths from some
external environment. We patch all of this at install time (issue #86); it now works on
first use.

**③ More languages** — rustc / cargo, go, python, ruby, php, lua, perl. Each installs from
its own closure, with SHA-256 verification and atomic publication.

### Compatibility: two legs, no gap

Of the three pillars, compatibility is the easiest to overlook and the most practical:

| What you need to run | Which path |
|---|---|
| Standard Node / Python / Go / Rust / C toolchains | **Native bionic** (2.3 s start, local toolchain ready to use) |
| Prebuilt CLIs published only for glibc | **Linux container** (Ubuntu rootfs, dependencies via `apt`) |
| Arbitrary system software via `apt install` | **Linux Workspace** (Ubuntu 24.04) |
| glibc-only libraries such as jemalloc / libnuma | **Linux container** (complete glibc 2.39 userland) |

**Both paths share the same engine code, the same `$DSH_HOME`, and the same workspaces.**
Switching paths needs no reinstall, no reconfiguration, and no second app.

Getting both working while keeping second-level startup is the hardest part of this
project. **We made both work out of the box.**

### When you need glibc: Linux Workspace

**Optional, off by default.** It uses Cortex Terminal v1.28.0's rootless
`LD_PRELOAD` glibc hook runtime (Apache-2.0), pinned to Ubuntu 24.04 (glibc 2.39)
on arm64. The old self-built seccomp loader has been removed.

| Property | How it is done |
|---|---|
| No `ptrace`, PRoot or VM | `libcortex-hook.so` is preloaded into Ubuntu programs and maps paths in-process |
| No `chroot` or user namespaces | Ubuntu's own `ld.so` launches the program; host roots and rootfs paths are mapped |
| No Root required | Runs entirely in app-private storage inside the app sandbox |
| Host paths | `/data`, `/storage`, `/sdcard`, `/system` and similar roots pass through |
| Package manager | Ubuntu `apt` / `dpkg`; patched glibc is protected by apt pins |
| Development headers | A bundled `libc6-dev` overlay lets `build-essential` and other `-dev` packages install |

**Note**: this is not a security sandbox. It provides distribution compatibility;
it does **not** isolate untrusted code.

## 🆚 Routes to Running an Agent on Android

| | Termux manual setup | Termux one-click script | proot + Ubuntu | APK snapshot repack | **DSH Mobile** |
|---|---|---|---|---|---|
| Install experience | Install Termux, configure, install deps | Script does it for you | Install container + distro | Install & go | **Install & go** |
| Runtime form | Live environment (extensible) | Live environment (extensible) | glibc inside a container (extensible) | Dead snapshot, frozen at build | **Self-built bionic closure, collected & verified by CI** |
| License compliance | — | — | — | ⚠️ Snapshot repacks GPL components; compliance questionable | **MIT/BSD/ISC/Zlib components only** |
| Background reliability | Depends on Termux session keep-alive | Same | Same | Watchdog brute force | **specialUse foreground service + exponential-backoff supervisor** |
| Privilege tiers | None | None | None | None | **Three-tier modes + su gate + Shizuku adb bridge** |
| Build engineering | — | Partially reproducible | — | No CI; not reproducible from source | **Dual-arch CI: collect → closure checks → 16KB alignment → APK** |
| First launch | Minutes after manual setup | Minutes after script | Minutes for container init | Minutes to unpack snapshot | **Cold start < 10 s** (measured on device) |
| Old WebView support | — | — | — | — | **polyfill injection** (API floor 126 → 85) |
| Termux dependency | Requires Termux app | Requires Termux app | Requires Termux app | Snapshot *is* Termux | **Zero** (hardcoded paths relocated) |
| Environment extensions | Manual install, extensible | Manual install, extensible | apt, extensible | Dead snapshot, not extensible | **19 one-tap extensions + agent self-install, official icons, three-state management** |
| Cross-version compatibility | Per-device trial and error | Same | Same | Same | **8.0→16 supported + WebView polyfill + 16KB alignment** |
| Plugins usable out of the box | Fight native modules one by one | Depends on the script's patch coverage | Same | Frozen at build time | **CI pre-resolved dependency closure + 19 one-tap extensions** |

> These routes are not replacements for one another: Termux-family solutions **build a Linux environment** on Android and run dsh inside it (advantage: live and freely extensible via pkg/apt); this project **packs dsh's runtime into the APK** (advantage: install-and-go, zero external dependency). **Both routes run the same dsh** — pick by how much setup cost you're willing to pay for a live environment.
>
> 📄 Full write-up of all five routes — mechanics, trade-offs, and how to choose — in **[docs/android-agent-routes.md](docs/android-agent-routes.md)** ([中文](docs/android-agent-routes.zh.md)).

## Privilege Modes

| | Normal | Shizuku | Root |
|---|---|---|---|
| Engine identity | App sandbox | App sandbox | uid 0, full device |
| Agent power | In-sandbox commands | + adb-level commands (`shz`) | Full read/write |
| Prerequisite | None | Install & start [Shizuku](https://shizuku.rikka.app/) | Rooted device |
| Safeguards | su gate blocks escalation | su gate blocks escalation | Double high-risk confirmation + automatic pre-start backup |

Normal mode is the default; choose Shizuku or Root only when the task requires a wider device boundary.

## 📦 Installation

**Download a Release (recommended)**: grab the APK from [Releases](https://github.com/Soodok/Deepseek-Harness-Local-Android/releases) (pick `arm64-v8a` for phones), then install with unknown sources allowed.

### ⚠️ Check the ABI before you pick a file

Every release ships several APKs for the same version. **Pick by ABI first, then by variant.**

> **Phones take `arm64-v8a`. `x86_64` is for desktop emulators only.**

| Your device | File to install | Notes |
|---|---|---|
| Phone (nearly all) | `arm64-v8a` | 64-bit ARM; every current phone is this |
| Emulator | `x86_64` | Android Studio / BlueStacks and similar |
| Old 32-bit ARM phone | — | **No 32-bit build is published**, cannot install |
| Old 32-bit x86 emulator | — | Same as above |

Not sure which one you need? With USB debugging enabled:

```bash
adb shell getprop ro.product.cpu.abi
```

Installing the wrong ABI fails with **"app is not compatible with your phone's CPU"** — the installer's
own message is `INSTALL_FAILED_NO_MATCHING_ABIS`. Nothing is broken; just grab the other file.
Roughly 7% of past downloads took the emulator build by mistake, which is why this is called out separately.

> 📦 **Which file to pick**:
> - **Full package** (no `-noruntime` suffix): bundles the Node.js runtime (~150–230 MB), works offline.
> - **noruntime package** (`*-noruntime.apk`): much smaller; on first launch it downloads the runtime
>   from the link in `MANIFEST.json`. It uses the `gh-proxy.org` prefix proxy by default (direct GitHub
>   downloads often fail in some regions); change it or switch to a direct connection under
>   Settings → Extensions → Runtime download proxy. App updates no longer re-download the runtime.
>
> Both variants include the bundled SSH plugin; runtime updates are available under About → Runtime.
> Names ending in **`-debug`** are debug-signed builds; release and debug builds cannot be installed
> over each other. `x86_64` packages are for emulators only.

**Build from source** (JDK 17 + Android SDK, NDK r26+, CMake 3.22.1):

```bash
# Linux/CI: unified runtime pipeline (collect + dedupe + verify + BUILD.json)
./scripts/build-runtime.sh --abi arm64-v8a --out dist/runtime-arm64-v8a.zip

# full package
gradle assembleDebug -Ppackage=full -PruntimeZip="$PWD/dist/runtime-arm64-v8a.zip" \
  -PhardsshDir="$PWD/dist/hardssh"
# noruntime package (no embedded runtime)
gradle assembleDebug -Ppackage=noruntime -PhardsshDir="$PWD/dist/hardssh"
```

The bundled hardssh directory is assembled by `scripts/pack-hardssh.sh` from the upstream Release tgz (npm latest by default).

Alternatively, fork the repo and run the **android-build** workflow on GitHub Actions for a cloud build.

**Requirements**: Android 8.0+ (**WebView ≥ Chrome 85**, see Limits) · arm64-v8a / x86_64 · **1.2 GB+ free storage recommended** for a staged runtime update (full APK ~150–230 MB; runtime unpacks to ~494 MB).

## 🚀 Quick Start

1. On first launch, pick the display orientation and privilege mode (choose **Normal** if unsure)
2. Wait for runtime extraction (real progress) and engine startup
3. Start chatting and hand the Agent tasks; tap the gear for settings; tap any `127.0.0.1` link the Agent gives you to preview its work
4. Voice input and the floating window are always available — no switch needed
5. To let the Agent operate the screen: enable the **DSH Screen Tap** accessibility service in system settings (on Android 13+ the system asks "Allow full control of your device" — tap **Allow**)

## ❓ FAQ

**Does it require Root?** No. Normal mode covers the vast majority of use cases; Root/Shizuku are optional advanced tiers.

**How does this relate to the Termux approach?** Parallel routes, not replacements. The Termux route **builds a Linux environment** on Android (manual setup / one-click script / proot + Ubuntu) and runs dsh inside it; this project **packs dsh's runtime into the APK** (full) or downloads it on first launch (noruntime), so install-and-go stays possible. **Both run the same dsh** — choose by how much setup cost you're willing to pay for a live environment.

**Does it reimplement the agent itself?** No. Agent logic, plugin system, and WebUI all come from the official [`@deepseek-ai/dsh`](https://github.com/deepseek-ai/deepseek-harness); this project only provides the Android-side runtime (bionic Node.js runtime, foreground service, privilege tiers, Extension Center). That is why it is described as a **port**, not a framework.

**Is my data uploaded?** The engine, sessions, and workspace are all local; whether data leaves the device depends on the model service endpoint you configure.

**Why is the APK so large?** The full package bundles the complete bionic Node.js runtime (~494 MB unpacked), the toolchain closure for 19 extensions, and dsh's dependency tree. Since v1.4.20 a **noruntime package** is also published: no runtime inside, app updates are tens of MB, and the runtime is downloaded on first launch and can be updated independently. Termux-family routes keep that setup external and installed by the user, so their package is smaller but first use requires environment setup.

**How does the Agent show me a web page?** Ask it to start a local HTTP server and give you a `http://127.0.0.1:port` link; tap to preview.

**Why can't I enable touch injection?** Android requires accessibility services to be enabled manually in system settings; the in-app button just takes you there. On Android 13+ the first activation also shows a system confirmation dialog ("Allow full control of your device") that must be accepted with **Allow**.

## ⚠️ Disclaimer

> **Please read this section carefully before use.**

1. This software is provided "as is", without warranty of any kind, express or implied. The author shall not be liable for any direct or indirect damages arising from the use, misuse, or inability to use this software.
2. **In Root mode, the engine runs with the highest privilege (uid 0), and commands generated by the AI have full read/write access to the entire device.** The AI may produce erroneous, unexpected, or destructive actions — including but not limited to deleting system files, corrupting partitions, or rendering the device unbootable. **Any device damage, data loss, or warranty void resulting from such actions is the sole responsibility of the user; the author bears no liability whatsoever.**
3. In Shizuku mode the Agent can perform adb-level operations, which carry similar risks of accidental damage; use your own judgment.
4. Use this software only on devices **you own or are explicitly authorized to control**. Consequences of using it on unauthorized devices or for unlawful purposes rest entirely with the user.
5. Root and Shizuku modes are optional. Without them, the Agent is strictly confined to the app sandbox. **If you are unwilling to accept any risk, stay in Normal mode.**

**Installing this app or enabling a high-privilege mode constitutes your acknowledgment that you have read, understood, and accepted all of the above.**

## Feedback

Found a bug or have a feature request? Open an [Issue](https://github.com/Soodok/Deepseek-Harness-Local-Android/issues). For crash reports, please attach the `logcat` output or the engine log available in the app.

**QQ group (Chinese): `1128769016`** — usage questions, release news, and plugin recommendations.

**[Telegram group](https://t.me/+4VN3pYyH6i8yNDA1)** — same purpose, better for users outside mainland China.

Bugs are still best filed as Issues so they don't get lost.

## 💜 Support This Project

This project is open source under MIT. Every feature is free — no paywall, no subscription, no license key. **Sponsoring unlocks nothing**; it simply keeps the work going.

If it saved you time, you can buy the author a coffee here:

**[afdian.com/a/114514soodok](https://afdian.com/a/114514soodok)**

Sponsorship goes toward: test devices and accessories, build and signing infrastructure, domain and server costs, and the maintenance time needed to keep tracking upstream releases.

Not sponsoring is completely fine — a reproducible Issue report, honest usage feedback, or telling someone who needs it helps just as much.

## 🙏 Contributors

This project is not a one-person effort. These people's work is merged into the mainline:

| Contributor | Contribution |
|---|---|
| [@skynit](https://github.com/skynit) | Fixed the login / "Get started" modal render glitch (PR #30): traced it to viewport scaling vs. stale compositor layers, and proposed "finalise viewport under the splash + full-page re-raster" |
| @henryz78 | Fixed the engine getting stuck forever after a restart (v1.4.9): found that the `stopping` flag was never cleared in `start()`, and further identified the race where a swallowed `CancellationException` lets the old supervision loop overwrite the new loop's state. Submitted as a source archive due to network constraints |

## License

[MIT](LICENSE). Runtime components retain their original licenses (MIT / BSD / ISC / Zlib); `@deepseek-ai/dsh` is owned by DeepSeek AI.

This is an independent community project, not affiliated with DeepSeek.

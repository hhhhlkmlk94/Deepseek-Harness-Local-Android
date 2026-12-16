# Cortex runtime (borrowed component)

This directory contains the rootless Linux-runtime component borrowed from
[Cortex Terminal](https://github.com/ssfuisu/cortex), an Apache-2.0 project by
`ssfuisu` and Cortex contributors.

- Source version: `v1.28.0`
- Upstream commit: `1a855c5e593c371a5487011bb4e673206d8d2783`
- Upstream release: <https://github.com/ssfuisu/cortex/releases/tag/v1.28.0>
- Upstream license copy: [`LICENSE`](LICENSE) (Apache License 2.0)

## What is used

- `cortex-hook.c`, `hook/`, `gosys/`: the `LD_PRELOAD` path-mapping and
  Android-seccomp compatibility runtime.
- `app/src/main/assets/linux/libcortex-hook-arm64.so`: the corresponding
  prebuilt arm64 hook from the upstream `v1.28.0` APK. This is the same
  runtime image used by DSH's Linux Workspace on Android 8+ (targetSdk 28,
  Ubuntu 24.04, glibc 2.39).
- `app/src/main/assets/linux/devpkgs-arm64.tar.gz`: the stock Ubuntu 24.04
  `libc6-dev` overlay from the same upstream APK. It lets `build-essential`
  and other `-dev` packages install while the Android-safe glibc is pinned.
- The Kotlin glue under `app/src/main/java/app/dsh/mobile/engine/` adapts
  upstream's `ElfLinkerPatcher`, `DevPackages` and environment setup to DSH's
  rootfs layout. `scripts` contains upstream's build reference scripts.

## What is not used

Cortex's terminal UI, root-chroot mode, `tsu` / Android-root bridge, desktop,
SSH, updater and `cortex-api` are not part of this component. DSH keeps its own
Android capability layer and `targetSdk = 28`; no Android root or ADB channel
is added.

## Rebuild reference

Upstream builds the hook with the Ubuntu 24.04 cross compiler:

```sh
aarch64-linux-gnu-gcc -std=gnu11 -shared -fPIC -O3 \
  -fno-delete-null-pointer-checks -Wall -Wno-nonnull-compare \
  -Wl,-z,max-page-size=16384 -Wl,-Bsymbolic-functions \
  -o libcortex-hook-arm64.so app/src/main/cpp/cortex-hook.c -ldl
```

`scripts/build-gosys.sh` generates the optional AArch64 Go shim included by
the hook. The checked-in arm64 hook binary and dev overlay are from the
upstream `v1.28.0` release APK (SHA-256 of the APK:
`c65fcb8b5f8e03b2f48e63593d63b5a67043223fa5805e1efffb12591d7ddc9d`).

Local modifications to files in this directory, if any, are made under the
same Apache-2.0 terms and are noted here.

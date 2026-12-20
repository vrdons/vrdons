<picture>
  <source media="(prefers-color-scheme: dark)" srcset="assets/header-dark.svg">
  <img alt="vrdons: Backend developer working with TypeScript, Rust, and Linux across GitHub and GitLab." src="assets/header-light.svg" width="100%">
</picture>

## Overview

I am a backend developer from Aksaray, Türkiye, writing TypeScript and Rust on Linux. My public work is split across personal repositories and organizations on both GitHub and [GitLab](https://gitlab.com/vrdons), covering binary unpackers, Minecraft Bedrock protocol libraries, Arch Linux packaging, and MT6768 kernel work.

<picture>
  <source media="(prefers-color-scheme: dark)" srcset="assets/metrics-dark.svg">
  <img alt="Activity overview combining GitHub and GitLab contributions, active days, commits, PRs, and repositories." src="assets/metrics-light.svg" width="100%">
</picture>

<picture>
  <source media="(prefers-color-scheme: dark)" srcset="assets/calendar-dark.svg">
  <img alt="Combined GitHub and GitLab daily contribution heatmap for the past 12 months." src="assets/calendar-light.svg" width="100%">
</picture>

## Work & Organizations

<table>
<tr>
<td width="50%" valign="top">

#### [evbunpack-rs](https://gitlab.com/vrdons/evbunpack-rs)
<sub>`Rust` · `PE` · `CLI` · GitLab</sub>

Rust port of the Enigma Virtual Box unpacker. Recovers TLS, Exception, Import, and Relocation directories from `.enigma1`, strips Enigma loader sections while preserving PE overlays, and extracts virtual filesystem packages including aPLib compression.

<sub>0x00 · Personal · Moved from GitHub to GitLab</sub>

</td>
<td width="50%" valign="top">

#### [zKitap2Pdf](https://github.com/vrdons/zKitap2Pdf)
<sub>`Rust` · `Ruffle` · `PDF` · GitHub</sub>

Converts Fernus Z-Kitap executables into PDF pages using Ruffle. Split into crypto, rendering, and utility modules, with prebuilt CI releases for Linux (`.tar.gz`, `.deb`, `.rpm`) and Windows (`.exe`, `.zip`).

<sub>0x01 · Personal · MIT</sub>

</td>
</tr>
<tr>
<td width="50%" valign="top">

#### [bedrock-crustaceans](https://github.com/bedrock-crustaceans)
<sub>`Rust` · `Sans-I/O` · `Bedrock` · GitHub Org</sub>

Organization building pure-Rust libraries and server software for Minecraft: Bedrock Edition, including `bedrock-rs`, `nethernet`, `nbtx`, `raknet`, and `chorus`.

<sub>0x02 · Organization · GitHub</sub>

</td>
<td width="50%" valign="top">

#### [openarcade](https://gitlab.com/openarcade)
<sub>`Rust` · `NetherNet` · `RakNet` · GitLab Group</sub>

Home of `mineshaft` (a proxy and tunnel layer for Bedrock LAN discovery across NetherNet for 1.19.80+ and RakNet for legacy versions) alongside the plugin-driven `backend/core` service.

<sub>0x03 · Organization · GitLab</sub>

</td>
</tr>
<tr>
<td width="50%" valign="top">

#### [haswell-gt1-notes-linux](https://gitlab.com/vrdons/haswell-gt1-notes-linux)
<sub>`Linux` · `Arch` · `Mesa` · GitLab</sub>

Reproduced hardware field notes from debugging `SIGABRT` and `GPU HANG` crashes during buffer reallocation on an Intel Pentium G3260 (Haswell GT1) running Arch Linux, GNOME/Wayland, and Mesa crocus.

<sub>0x04 · Personal · Field notes &amp; patches</sub>

</td>
<td width="50%" valign="top">

#### [aur-pkgs](https://gitlab.com/vrdons/aur-pkgs) &amp; [eta-touchdrv](https://gitlab.com/vrdons/eta-touchdrv)
<sub>`Arch Linux` · `PKGBUILD` · `C` · GitLab</sub>

Personal AUR packages kept in GitLab and mirrored to the AUR (`evbunpack`, `evbunpack-bin`, `eta-touchdrv-git`), plus DKMS kernel module packaging for Fatih interactive whiteboard touchscreen sensors.

<sub>0x05 · Personal · Arch Linux &amp; DKMS</sub>

</td>
</tr>
<tr>
<td width="50%" valign="top">

#### [mt6768-S](https://github.com/mt6768-S) &amp; [mt6768-dev](https://gitlab.com/mt6768-dev)
<sub>`C` · `Android` · `MediaTek` · GitHub + GitLab</sub>

Device trees, vendor blobs, kernel modules, and build tooling for Xiaomi MT6768 devices (`selene`, `lancelot`, `merlinx`).

<sub>0x06 · Organization · GitHub &amp; GitLab</sub>

</td>
<td width="50%" valign="top">

#### [module-template](https://github.com/vrdons/module-template) &amp; Org Tooling
<sub>`TypeScript` · `Bun` · `Node.js` · GitHub</sub>

Dual CJS/ESM TypeScript package starter with `tsup`, ESLint, Prettier, and Husky commit hooks, alongside TypeScript, Python, and MCP tooling across [reformlabs](https://github.com/reformlabs) and [Nixera-Studio](https://github.com/Nixera-Studio).

<sub>0x07 · Personal + Orgs · GitHub</sub>

</td>
</tr>
</table>

<picture>
  <source media="(prefers-color-scheme: dark)" srcset="assets/languages-dark.svg">
  <img alt="Language composition across authored public repositories, excluding upstream kernel mirrors." src="assets/languages-light.svg" width="100%">
</picture>

<picture>
  <source media="(prefers-color-scheme: dark)" srcset="assets/stack-dark.svg">
  <img alt="Technical stack covering languages, runtimes, databases, DevOps tools, and Java/Kotlin learning." src="assets/stack-light.svg" width="100%">
</picture>

## How this page updates

Every figure on this page is generated directly by [`scripts/build.py`](scripts/build.py) using only the Python standard library and committed automatically by [GitHub Actions](.github/workflows/refresh.yml). It combines live GitHub GraphQL stats with GitLab REST and calendar data, filters out upstream kernel mirrors such as `kernel-6.6`, and renders each asset in paired light and dark SVGs with no third-party badge or stats widgets.

## Reach

**[vrdons@proton.me](mailto:vrdons@proton.me)** · **[GitLab](https://gitlab.com/vrdons)** · **[Discord](https://discord.com/users/1391139744276283422)**

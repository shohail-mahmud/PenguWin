# NOTICES

This file is the short, honest version of "where does the software come from".

## This project

**PenguWin**, by Shohail Mahmud - MIT licence, see [LICENSE](LICENSE).

It is a *front end*. It does not contain Linux. It contains about 1,500 lines of
Python that (a) download a distribution image from the distributor's own web
server, and (b) call `wsl.exe`.

## Linux runtime

| | |
|---|---|
| Upstream | Debian GNU/Linux - The Debian Project |
| Website | https://www.debian.org/ |
| Source code | https://www.debian.org/ (every binary package points to its source) |
| Licences | https://www.debian.org/legal/licenses/ |
| Download host | `cloud.debian.org` / `salsa.debian.org` - Debian's own infrastructure |
| Trademark | "Debian" is a registered trademark of Software in the Public Interest, Inc. |

The user's computer downloads the image **directly from Debian**. This project
never mirrors, bundles, or modifies the distribution, and never removes its
copyright files (`/usr/share/doc/*/copyright`) or licence texts
(`/usr/share/common-licenses/`).

**Credit shown in-app:** the Linux runtime panel and the *Credits* window.

## Microsoft components

WSL2 and WSLg ship with Windows. This project only invokes the documented
`wsl.exe` command line (`--import`, `-d`, `-l`, `--unregister`). Nothing is
patched, wrapped, or redistributed. "Windows", "WSL" and "WSLg" are Microsoft
trademarks.

## Applications

PenguWin can install user-selected `.deb` or `.AppImage` files from the user's
chosen source. Those files are not included in PenguWin, and are not verified by
PenguWin. Dependencies may come from Debian repositories. Installed applications
have their own copyright and license terms; users should review them separately.
The app displays detected Linux desktop launchers, not a catalog of suggestions.

## Deliberate non-goals (these are what keep the project clean)

* No proprietary app installers are bundled or auto-fetched.
* No `curl | bash` from third-party sites.
* No third-party apt repositories, PPAs, or licence-key workarounds.
* No distro rebranding - the instance stays "Debian" inside.
* No telemetry.

## Fonts

Quicksand, Copyright 2011 The Quicksand Project Authors, is bundled under the SIL Open Font License 1.1. See `assets/fonts/Quicksand-OFL.txt`. General Sans by Indian Type Foundry is closed-source under the ITF Free Font License and is not included or redistributed. If installed by the user from Fontshare, it is used for headings. See https://www.fontshare.com/fonts/general-sans and https://www.fontshare.com/licenses/itf-ffl.

## Windows executable runtime

The Windows build includes CPython and Tcl/Tk, plus the PyInstaller bootloader. Their license texts are in `assets/third_party/`. These third-party components are not covered by the PenguWin MIT license. Build tools may have additional licenses; see their own distributions.

## Installer

The optional Windows installer is built with NSIS; copyright and license details are included in `assets/third_party/NSIS-debian-copyright.txt`. The installer is not digitally signed.

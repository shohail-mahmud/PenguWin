# Windows build provenance

This record documents inputs used for the experimental Wine-based Windows build. The recorded hashes identify the downloaded files but are not independent vendor signatures or proof that they are safe.

- CPython 3.12.10 x64 NuGet package from `https://www.nuget.org/api/v2/package/python/3.12.10`: SHA-256 `0eb85c2dfccccf1b17352de4c397f69194035b7d37149eacc16f1147d93de3b8`.
- CPython Tcl/Tk MSI from `https://www.python.org/ftp/python/3.12.10/amd64/tcltk.msi`: SHA-256 `55c96ffad69b1c834aa52e11b9ce41637a178ba6ad6607e83956044834276e2a`.
- PyInstaller 6.16.0 Windows x64 wheel downloaded via pip: SHA-256 `bc10eb1a787f99fea613509f55b902fbd2d8b73ff5f51ff245ea29a481d97d41`.
- Python packaging wheels used by the builder: altgraph 0.17.5, packaging 26.4, pefile 2023.2.7, pyinstaller-hooks-contrib 2026.10, pywin32-ctypes 0.2.3 and setuptools 84.2.1. They were acquired through the configured pip index. Exact wheel hashes are recorded in `requirements-build.txt`. They are build dependencies, not claims of independent security audit.
- Quicksand font is distributed under the SIL Open Font License. General Sans is not bundled.
- Debian WSL image is not bundled. The app downloads it directly from Debian and requires the pinned SHA-256 in `data/sources.json`.

The generated executable is unsigned and has not undergone a security audit or end-to-end testing on Windows.

- Windows installer built with Debian NSIS package 3.11-1 from Debian repositories, using the included NSIS script. The NSIS license/copyright record is in `assets/third_party/NSIS-debian-copyright.txt`.

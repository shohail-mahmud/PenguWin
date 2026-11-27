# PenguWin

**Run supported Linux graphical apps on Windows, with a simple app library.**

PenguWin is an experimental, open-source launcher by **Shohail Mahmud**. It uses Microsoft WSL2 and WSLg to run Linux apps in a PenguWin-managed Debian environment.

Debian GNU/Linux is created by the [Debian Project](https://www.debian.org/). When needed, PenguWin downloads its Debian image directly from Debian. The image is not bundled with or mirrored by PenguWin.

> **Experimental software:** Not every Linux app works with Debian or WSLg, and successful operation on every PC is not guaranteed.

## Features

- **Automatic Debian setup:** Checks WSL, prepares PenguWin's Debian after your consent, and can resume after a required restart.
- **App library:** Discover supported graphical apps installed in PenguWin's Debian, including apps installed with `apt`.
- **Add app files:** Choose a trusted `.deb` or `.AppImage` file from your computer.
- **Easy launching:** Double-click an app or choose **Launch** from its three-dot menu.
- **App removal:** Review a removal plan before removing a supported app.
- **Linux terminal and sudo:** Open the PenguWin Debian terminal and optionally enable sudo access.
- **Activity log:** Check progress and errors, and copy the log when you need help.
- **Built-in guide:** Open **How to use** from the sidebar. The welcome invitation is optional and can be dismissed.
- **Maintenance and credits:** Manage PenguWin's Linux data and view third-party credits.

## Requirements

- A compatible 64-bit Windows PC with WSL2 and WSLg support.
- Internet access for first-time Debian setup and for downloading package dependencies.
- Virtualization support and Windows administrator approval if WSL needs to be installed or updated.
- Enough storage for Debian and the apps you choose to install.

## Install and set up

1. Run the PenguWin setup executable and follow the installer. It installs for the current Windows user and creates a Start menu shortcut and, if available, a desktop shortcut.
2. Open PenguWin and accept the first-run setup prompt. PenguWin checks WSL and downloads Debian directly from Debian if needed.
3. If Windows asks for administrator permission to set up WSL, review and approve the request to continue.
4. If a restart is requested, restart Windows and sign in. PenguWin should reopen and resume setup. If it does not, open it again yourself.
5. Wait for setup to finish. Choose **Log** in the sidebar to see progress or errors.

Close PenguWin before upgrading. A verified existing PenguWin Debian environment is reused rather than overwritten or downloaded again. Other WSL distributions are not adopted or removed. If setup was cancelled, choose **+ Add app file** to retry. If you selected an app file before a restart, select it again once setup finishes.

The Windows installer is unsigned, so Windows may display a security warning.

## How to use

### Add an app file

1. Download a compatible Linux `.deb` or `.AppImage` from a source you trust.
2. In PenguWin, choose **+ Add app file** in the sidebar.
3. Select the file, read the security warning, and confirm.
4. Wait for installation to finish. Choose **Refresh apps** if the app does not appear immediately.

PenguWin does not verify third-party app files or guarantee compatibility. A `.deb` can run installation scripts with Linux administrator privileges. An AppImage runs as the Linux user. WSL apps may be able to access your Windows files. **PenguWin is not a security sandbox.**

### Open an app

Double-click an app tile, or open its three-dot menu and select **Launch**. You do not need to type its name. If a window does not appear, check **Log** for any available error details.

The library discovers supported graphical apps with visible desktop entries. Terminal-only software and apps without a discoverable desktop entry may not appear. Some apps may not work with Debian, WSLg, or your PC's architecture.

### Set a Linux password and enable sudo

1. Wait until Debian setup is complete.
2. Open **Maintenance > Sudo access > Set up**, read the prompt, and confirm.
3. When the console opens, type a new Linux password and press Enter. Type it again and press Enter to confirm. **Nothing appears on screen while you type the password.**
4. Wait for PenguWin to finish configuring sudo, then open a **new** Linux terminal from the sidebar or **Maintenance > Linux terminal > Open**.

The Linux password is separate from your Windows password. This setup resets any existing password for the PenguWin Linux user and grants that user sudo privileges inside PenguWin's Debian.

You can then install trusted Debian packages in the Linux terminal. For example:

```bash
sudo apt update
sudo apt install mousepad
```

Enter your Linux password if prompted. Once installed, supported graphical apps should appear in the library. Select **Refresh apps** if needed.

### Remove an app

Open the app's three-dot menu, choose **Remove**, and review the plan before confirming.

- **Debian packages:** PenguWin removes the identified package and shows any other packages in the proposed removal plan. Settings, personal files, and unused dependencies may remain.
- **AppImages:** PenguWin deletes its managed copy, not the original file you downloaded. App settings or personal files may remain.
- Some apps cannot be safely identified for automatic removal. PenguWin will refuse rather than guess.

### Activity log and tasks

Choose **Log** in the sidebar to see progress and errors. Use **Copy log** if you need to share details for support. Review the log and remove any private information before sharing it.

PenguWin runs one setup, installation, removal, or maintenance task at a time. Wait for it to finish before starting another task or closing PenguWin. Running Linux apps are separate from these tasks.

### Remove PenguWin

To uninstall the Windows app, go to **Windows Settings > Installed apps > PenguWin > Uninstall**. You will be asked whether to keep or permanently remove the verified PenguWin Debian environment and everything inside it. **Back up anything you want to keep first.**

You can also remove PenguWin's Linux data from **Maintenance > Linux data > Remove**. This does not uninstall the Windows app. Shared WSL components and other distributions are left alone. PenguWin refuses automatic Linux data deletion if ownership cannot be verified; files created outside PenguWin, Windows logs, and caches may remain.

## Support

Need help or want to report a problem? Contact **Shohail Mahmud**:

- GitHub: [@shohail-mahmud](https://github.com/shohail-mahmud)
- Instagram: [@shohailmahmud09](https://www.instagram.com/shohailmahmud09/)

Please describe the problem and, if useful, share relevant log details after removing private information.

## Credits and legal information

- **PenguWin:** Created by **Shohail Mahmud**. PenguWin's own source code is available under the [MIT License](LICENSE).
- **Debian GNU/Linux:** Provided by the [Debian Project](https://www.debian.org/). Debian is a separate work with its own [licenses](https://www.debian.org/legal/licenses/) and trademarks.
- **WSL, WSLg, and Windows:** Microsoft products and separate works. PenguWin is an independent project and is not affiliated with or endorsed by Microsoft or the Debian Project.
- **Linux apps:** Third-party apps and packages have their own licenses and terms. Review those before installing or distributing them.
- **Fonts and bundled components:** Quicksand is bundled under the SIL Open Font License. General Sans is not bundled. CPython, Tcl/Tk, PyInstaller, and NSIS have their own license terms.

See [NOTICES.md](NOTICES.md) and the license files in `assets/` for more information. The software is provided **as is**, without warranty, as described in the MIT License.

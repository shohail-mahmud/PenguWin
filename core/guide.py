"""User-facing guide and a small, installer-scoped tutorial preference."""

GITHUB_URL = 'https://github.com/shohail-mahmud'
INSTAGRAM_URL = 'https://www.instagram.com/shohailmahmud09/'
REGISTRY_KEY = r'Software\Microsoft\Windows\CurrentVersion\Uninstall\PenguWinShohailMahmud'
REGISTRY_VALUE = 'HowToUseDismissed'

SECTIONS = [
    ('What PenguWin does',
     'PenguWin helps you run supported Linux graphical apps on Windows using Microsoft WSL2 and WSLg. It prepares its own Debian environment. Debian is provided by the Debian Project and, if needed, downloaded directly from Debian. PenguWin does not bundle Linux. Your separate WSL distributions are not adopted or removed.'),
    ('1  First-time setup',
     'Open PenguWin and accept the setup prompt. It checks for WSL and the verified PenguWin Debian. If Windows needs to install or update WSL, Windows may ask for administrator permission. Approve it only if you trust the request.\n\nIf a restart is requested, restart Windows and sign in. PenguWin should reopen and continue; if it does not, open it yourself. Wait for Debian preparation to finish. The download and setup can take a while. Choose Log in the sidebar to see progress or errors. If setup was cancelled, choose + Add app file to retry. If you selected a file before a restart, select it again after setup.'),
    ('2  Add an app',
     'Choose + Add app file in the sidebar, select a trusted Linux .deb or .AppImage file, review the warning and confirm. Wait until the task finishes. Debian package dependencies may be downloaded. Files are not verified by PenguWin, and packages may run installation scripts with Linux administrator privileges. WSL apps may access your Windows files, so only install trusted software.\n\nYou can also install Debian apps in the Linux terminal with apt after enabling sudo. For example: sudo apt update, then sudo apt install mousepad. Enter your Linux password when asked. Choose Refresh apps if the app does not appear automatically. Only supported graphical apps with a visible desktop entry are discovered; compatibility is not guaranteed.'),
    ('3  Open or remove an app',
     'Double-click an app tile to open it, or choose Launch from its three-dot menu. You do not need to type its name. A launch request does not guarantee that a window will appear. If it does not, check Log.\n\nTo remove a supported app, choose its three-dot menu, select Remove, review the removal plan and confirm. Removing a Debian package may affect other apps. For tracked AppImages, PenguWin removes its copy, not your original download.'),
    ('4  Set a password and enable sudo',
     'First wait until Debian is ready. Open Maintenance > Sudo access > Set up, read the prompt and confirm. PenguWin installs sudo, then opens a console to set a password for its Linux user. Type your new Linux password and press Enter, then type it again and press Enter to confirm. Nothing appears while you type, which is normal. An existing password for this user will be reset. This is separate from your Windows password.\n\nWait for PenguWin to finish granting sudo access. Then open a NEW Linux terminal from the sidebar or Maintenance > Linux terminal > Open. Use sudo in that terminal and enter the Linux password when asked. Password characters will not be shown. Sudo gives administrator privileges inside this Debian environment.'),
    ('5  Waiting, logs and troubleshooting',
     'PenguWin runs one setup, install, removal or maintenance task at a time. Wait for the current task to finish before starting another or closing PenguWin. Already running Linux apps are separate from these tasks.\n\nChoose Log to view progress and errors. Use Copy log to share it, but review it first and remove any private information. If a task fails, read the error, check your internet connection and retry when safe. WSL, Windows restarts, third-party apps and hardware can still cause problems.'),
    ('6  Linux data and uninstalling',
     'Maintenance > Linux data > Remove permanently deletes the verified PenguWin Debian and everything inside it. Back up important files first. To uninstall the Windows app, use Windows Settings > Installed apps > PenguWin. You can choose whether to keep its Linux data. Shared WSL and other distributions are not removed.'),
    ('Need more help?',
     'Contact Shohail Mahmud using the GitHub or Instagram buttons below. The buttons open your browser.'),
]


def guide_dismissed():
    """Only use the already-existing per-user installer key, never create data."""
    try:
        import winreg
        access = winreg.KEY_READ | getattr(winreg, 'KEY_WOW64_64KEY', 0)
        with winreg.OpenKey(winreg.HKEY_CURRENT_USER, REGISTRY_KEY, 0, access) as key:
            return winreg.QueryValueEx(key, REGISTRY_VALUE)[0] == 1
    except (ImportError, OSError):
        return False


def dismiss_guide():
    """Remember the choice when installed; portable copies dismiss for this session."""
    try:
        import winreg
        access = winreg.KEY_SET_VALUE | getattr(winreg, 'KEY_WOW64_64KEY', 0)
        with winreg.OpenKey(winreg.HKEY_CURRENT_USER, REGISTRY_KEY, 0, access) as key:
            winreg.SetValueEx(key, REGISTRY_VALUE, 0, winreg.REG_DWORD, 1)
    except (ImportError, OSError):
        pass

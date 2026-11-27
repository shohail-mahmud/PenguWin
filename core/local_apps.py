"""Install user-selected Linux app files into the verified PenguWin distro.

Local packages are not verified by PenguWin. Debian package scripts run as root.
Only files explicitly chosen and approved by the user are processed.
"""
import json
import re
import shlex
import shutil
import uuid
from pathlib import Path
from . import platform_win as pw


def quote(value):
    return shlex.quote(str(value))


def run_checked(backend, cmd, *, user='root', timeout=1800):
    backend._require_owned()
    result = pw.wsl_run(backend.distro, cmd, user=user, timeout=timeout)
    output = ((result.stdout or '') + '\n' + (result.stderr or '')).strip()
    if result.returncode:
        raise RuntimeError(f'Linux command failed (exit {result.returncode}):\n{output or "No error output returned."}')
    return output


def entries_path(backend):
    return Path(backend.download_dir).parent / 'local-apps.json'


def load_entries(backend):
    try:
        raw = json.loads(entries_path(backend).read_text(encoding='utf-8'))
        return [e for e in raw if isinstance(e, dict) and e.get('kind') in ('deb', 'appimage') and e.get('target') and e.get('name')]
    except (FileNotFoundError, ValueError, OSError, TypeError):
        return []


def save_entries(backend, entries):
    path = entries_path(backend)
    tmp = path.with_suffix('.tmp')
    tmp.write_text(json.dumps(entries, indent=2, ensure_ascii=False), encoding='utf-8')
    tmp.replace(path)


def install_file(backend, path, status):
    backend._require_owned()
    src = Path(path)
    suffix = src.suffix.lower()
    if suffix not in ('.deb', '.appimage') or not src.is_file():
        raise ValueError('Choose an existing .deb or .AppImage file.')
    stage = Path(backend.download_dir).parent / 'staging'
    stage.mkdir(parents=True, exist_ok=True)
    staged = stage / (uuid.uuid4().hex + suffix)
    status('Copying your selected file for installation.')
    try:
        shutil.copyfile(src, staged)
        converted = pw.run([pw.wsl_exe(), '-d', backend.distro, '-u', 'root', '--exec', 'wslpath', '-a', str(staged)], timeout=120)
        if converted.returncode or not (converted.stdout or '').strip().startswith('/'):
            raise RuntimeError('Could not access the selected Windows file from Linux: ' + (converted.stderr or converted.stdout or 'unknown error'))
        linux_path = converted.stdout.strip()
        if suffix == '.deb':
            package = run_checked(backend, 'dpkg-deb -f ' + quote(linux_path) + ' Package').strip()
            if not re.fullmatch(r'[a-z0-9][a-z0-9+.-]+', package):
                raise RuntimeError('The .deb has an invalid package name.')
            status('Installing the .deb and its dependencies. Package scripts run as root.')
            result = run_checked(backend, 'export DEBIAN_FRONTEND=noninteractive; apt-get update && apt-get install -y --no-install-recommends ' + quote(linux_path))
            status(result or 'Package installed.')
            paths = run_checked(backend, 'dpkg-query -L ' + quote(package)).splitlines()
            desktops = [p for p in paths if p.startswith('/usr/share/applications/') and p.endswith('.desktop') and '\n' not in p]
            added = [{'name': Path(p).stem, 'kind': 'deb', 'target': p, 'package': package} for p in desktops]
            if not added:
                status('Installed, but no desktop launcher was found. It may be a command-line package.')
        else:
            target = '/home/penguwin/.local/share/penguwin/apps/' + uuid.uuid4().hex + '.AppImage'
            status('Copying the AppImage into your Linux home folder.')
            run_checked(backend, 'install -d -o penguwin -g penguwin /home/penguwin/.local/share/penguwin/apps && install -m 755 -o penguwin -g penguwin ' + quote(linux_path) + ' ' + quote(target))
            added = [{'name': src.stem, 'kind': 'appimage', 'target': target}]
        records = load_entries(backend)
        existing = {(e['kind'], e['target']) for e in added}
        records = [e for e in records if (e['kind'], e['target']) not in existing] + added
        save_entries(backend, records)
        status('Finished. Linux apps may also appear in the Windows Start menu.')
    finally:
        staged.unlink(missing_ok=True)


def desktop_exec_argv(entry):
    """Expand a desktop Exec line for a launch without selected files.

    Tokens are passed directly to WSL, never through a shell. Supports the
    standard no-file launch codes; rejects invalid or ambiguous field codes.
    See freedesktop.org's Desktop Entry Specification, section 7.
    """
    raw = entry.get('exec_line', '')
    if not isinstance(raw, str) or not raw or len(raw) > 32768 or '\x00' in raw or '\n' in raw:
        raise ValueError('The desktop application command is missing or invalid.')
    # Desktop string escaping is resolved before command-line quoting. Do not
    # interpret dollar signs, shell substitutions, globs, or separators.
    raw = re.sub(r'\\([sntr\\])', lambda m: {'s':' ', 'n':'\n', 't':'\t', 'r':'\r', '\\':'\\'}[m.group(1)], raw)
    try:
        parts = shlex.split(raw, posix=True)
    except ValueError as error:
        raise ValueError('The desktop application command has invalid quoting.') from error
    if not parts or len(parts)>256 or '=' in parts[0] or '%' in parts[0]:
        raise ValueError('Invalid application executable in the desktop entry.')
    result=[]
    for token in parts:
        if token == '%i':
            icon = entry.get('desktop_icon', '')
            if isinstance(icon, str) and icon and '\x00' not in icon:
                result.extend(['--icon', icon])
            continue
        if token in ('%f','%F','%u','%U','%d','%D','%n','%N','%v','%m'):
            continue
        out=[]
        i=0
        while i < len(token):
            if token[i] != '%':
                out.append(token[i]); i+=1; continue
            if i+1 >= len(token):
                raise ValueError('Incomplete field code in the desktop entry.')
            code=token[i+1]; i+=2
            if code=='%': out.append('%')
            elif code=='c': out.append(str(entry.get('name','')))
            elif code=='k': out.append(str(entry.get('target','')))
            elif code in 'fudDnNvm': pass
            else: raise ValueError('Unsupported field code in the desktop entry: %' + code)
        value=''.join(out)
        if value:
            result.append(value)
    if not result or any('\x00' in value for value in result):
        raise ValueError('Invalid application command.')
    return result


def launch(backend, entry):
    backend._require_owned()
    target = entry.get('target', '')
    from .desktop_apps import permitted_path
    working_dir = None
    if entry.get('kind') in ('deb', 'desktop') and permitted_path(target):
        if entry.get('exec_line'):
            cmd = desktop_exec_argv(entry)
            working_dir = entry.get('working_dir') or None
            if working_dir is not None:
                from pathlib import PurePosixPath
                if not isinstance(working_dir, str) or not PurePosixPath(working_dir).is_absolute() or '\x00' in working_dir or '\n' in working_dir:
                    raise ValueError('The desktop application working directory is invalid.')
        else:
            # DBus-only desktop entries still require the desktop launcher.
            cmd = ['gio', 'launch', target]
    elif entry.get('kind') == 'appimage' and re.fullmatch(r'/home/penguwin/\.local/share/penguwin/apps/[0-9a-f]{32}\.AppImage', target):
        cmd = [target, '--appimage-extract-and-run']
    else:
        raise ValueError('Invalid app entry.')
    if working_dir:
        return pw.wsl_launch_app(backend.distro, cmd, working_dir=working_dir)
    return pw.wsl_launch_app(backend.distro, cmd)

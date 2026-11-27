"""Conservative, preview-first removal of apps from PenguWin-owned Debian."""
import re
import shlex
from . import platform_win as pw
from .desktop_apps import permitted_path
from .local_apps import load_entries, save_entries

PACKAGE = re.compile(r'^[a-z0-9][a-z0-9+.-]+(?::[a-z0-9-]+)?$')
APPIMAGE = re.compile(r'^/home/penguwin/\.local/share/penguwin/apps/[0-9a-f]{32}\.AppImage$')
PROTECTED = {'apt', 'dpkg', 'sudo', 'xdg-utils', 'dbus-x11', 'libglib2.0-bin'}
APPIMAGE_GUARD = ' && '.join('test -d ' + shlex.quote(p) + ' && test ! -L ' + shlex.quote(p) for p in ('/home/penguwin', '/home/penguwin/.local', '/home/penguwin/.local/share', '/home/penguwin/.local/share/penguwin', '/home/penguwin/.local/share/penguwin/apps'))


def checked(backend, script, *, user='root', timeout=1800):
    backend._require_owned()
    p = pw.wsl_run(backend.distro, script, user=user, timeout=timeout)
    stdout = p.stdout or ''
    if p.returncode:
        details = ((p.stdout or '') + '\n' + (p.stderr or '')).strip()
        raise RuntimeError(f'Linux command failed (exit {p.returncode}):\n{details or "No error output."}')
    return stdout


def package_for(backend, target):
    if not permitted_path(target) or not target.startswith('/usr/share/applications/'):
        raise RuntimeError('This app does not have a system package launcher that PenguWin can safely identify. No changes were made.')
    result = checked(backend, 'LC_ALL=C dpkg-query -S -- ' + shlex.quote(target), timeout=120)
    candidates = set()
    for line in result.splitlines():
        if ': ' not in line:
            continue
        packages, path = line.rsplit(': ', 1)
        if path.strip() != target:
            continue
        for pkg in packages.split(', '):
            if PACKAGE.fullmatch(pkg): candidates.add(pkg)
    if len(candidates) != 1:
        raise RuntimeError('The package owning this launcher cannot be identified uniquely. No changes were made.')
    return next(iter(candidates))


def apt_plan(backend, package):
    if not PACKAGE.fullmatch(package):
        raise ValueError('Invalid Debian package name')
    result = checked(backend, 'LC_ALL=C apt-get -s remove -- ' + shlex.quote(package), timeout=300)
    removed = []
    for line in result.splitlines():
        if line.startswith(('Inst ', 'Conf ')):
            raise RuntimeError('This removal would also install or configure packages. PenguWin stopped without making changes.')
        match = re.match(r'^Remv\s+([^\s]+)(?:\s|$)', line)
        if match:
            name = match.group(1)
            if not PACKAGE.fullmatch(name):
                raise RuntimeError('Unexpected package name in the removal plan. No changes were made.')
            removed.append(name)
    if not removed:
        raise RuntimeError('Debian did not propose removing a package. The app may already be removed.')
    if any(name.split(':',1)[0] in PROTECTED for name in removed):
        raise RuntimeError('This removal would affect a protected PenguWin runtime component. No changes were made.')
    if not any(name == package or name.split(':',1)[0] == package.split(':',1)[0] for name in removed):
        raise RuntimeError('The selected package is not in the removal plan. No changes were made.')
    return {'package': package, 'removals': sorted(set(removed)), 'details': result}


def preview(backend, entry):
    backend._require_owned()
    target = entry.get('target', '')
    if entry.get('kind') == 'appimage':
        if not APPIMAGE.fullmatch(target):
            raise RuntimeError('The AppImage location cannot be verified. No changes were made.')
        if not any(e.get('kind') == 'appimage' and e.get('target') == target for e in load_entries(backend)):
            raise RuntimeError('The AppImage is not tracked by PenguWin. No changes were made.')
        checked(backend, APPIMAGE_GUARD + ' && test -f ' + shlex.quote(target) + ' && test ! -L ' + shlex.quote(target), user='penguwin', timeout=120)
        return {'kind':'appimage', 'target':target, 'removals':[], 'details':'Only the copy kept in PenguWin Debian will be deleted. Your original downloaded file is not removed.'}
    if entry.get('kind') in ('desktop','deb'):
        package = package_for(backend, target)
        plan = apt_plan(backend, package)
        plan.update({'kind':'deb', 'target':target})
        return plan
    raise RuntimeError('PenguWin cannot safely remove this type of app.')


def execute(backend, plan, *, status):
    backend._require_owned()
    if plan.get('kind') == 'appimage':
        target = plan.get('target', '')
        if not APPIMAGE.fullmatch(target): raise ValueError('Invalid AppImage path')
        if not any(e.get('kind') == 'appimage' and e.get('target') == target for e in load_entries(backend)):
            raise RuntimeError('The AppImage is no longer tracked. No changes were made.')
        status('Removing the PenguWin AppImage copy.')
        quoted = shlex.quote(target)
        checked(backend, APPIMAGE_GUARD + ' && test -f ' + quoted + ' && test ! -L ' + quoted + ' && rm -- ' + quoted, user='penguwin')
        save_entries(backend, [e for e in load_entries(backend) if not (e.get('kind') == 'appimage' and e.get('target') == target)])
        status('AppImage copy removed. The original download was kept.')
        return
    if plan.get('kind') != 'deb': raise ValueError('Invalid removal plan')
    target = plan.get('target', '')
    package = plan.get('package', '')
    if package_for(backend, target) != package:
        raise RuntimeError('The app package changed since the preview. No changes were made.')
    current = apt_plan(backend, package)
    if current['removals'] != plan.get('removals'):
        raise RuntimeError('The removal plan changed. No packages were removed. Please preview again.')
    status('Removing confirmed Debian packages. This can take a while.')
    output = checked(backend, 'export DEBIAN_FRONTEND=noninteractive; LC_ALL=C apt-get -y remove -- ' + shlex.quote(package))
    if output.strip(): status(output.strip())
    status('Removal complete. Configuration and unused dependencies may remain.')

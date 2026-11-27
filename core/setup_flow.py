"""First-run Windows setup. The host adapter is replaceable for offline tests."""
from pathlib import Path
from .downloader import download, sha256_file
from .ownership import install_location, record_ownership, verify_ownership, mark_ready
from .uninstall import mark_new_data_directory


class RestartRequired(RuntimeError):
    """WSL setup must continue after the user restarts and signs in."""


def ensure_debian(backend, host, *, progress, status):
    """Download before elevation, then prepare WSL, import and configure Debian."""
    source = backend.source
    existing = host.get_registration(backend.distro)
    if existing is not None and not verify_ownership(backend, existing):
        raise RuntimeError('A WSL distribution with the PenguWin name already exists but ownership cannot be verified. No changes were made.')
    mark_new_data_directory(Path(backend.download_dir).parent)
    image = None
    if existing is None:
        if not source.get('sha256'):
            raise RuntimeError('Debian image must have a pinned SHA-256 checksum.')
        image = Path(backend.download_dir) / (source['id'] + '.tar.' + source.get('compression', 'gz'))
        if image.exists() and sha256_file(image).lower() == source['sha256'].lower():
            status('Using the verified Debian download.')
        else:
            image.unlink(missing_ok=True)
            status('Downloading Debian directly from Debian.org.')
            download(source['url'], image, sha256=source['sha256'], progress=progress, status=status)
    else:
        status('Using the existing verified PenguWin Debian. No new Debian download is needed.')

    ready, reason = host.check_wsl()
    if not ready:
        status('Windows may ask for administrator permission to set up WSL.')
        result = host.install_wsl()
        if result not in (0, 3010):
            raise RuntimeError('Windows could not install or update WSL. Code: ' + str(result) + '. Check virtualization and try again.')
        # Windows may report WSL as available before newly enabled platform
        # features have taken effect. Always resume after a restart following
        # a WSL install/update, rather than attempting a premature import.
        host.schedule_resume()
        raise RestartRequired('WSL setup completed. Restart Windows and sign in to finish activating Windows features. PenguWin will reopen and continue setup. If it does not reopen, start it again.')

    registered_path = host.get_registration(backend.distro)
    if registered_path is not None:
        if not verify_ownership(backend, registered_path):
            raise RuntimeError('A WSL distribution with the PenguWin name already exists but ownership cannot be verified. It will not be modified. Please contact support.')
    else:
        if image is None:
            raise RuntimeError('The previously verified Debian registration changed during setup. No import was attempted; retry setup.')
        status('Importing Debian into WSL2.')
        result = host.import_distro(backend.distro, install_location(backend), image)
        if result.returncode:
            details = '\n'.join(x for x in (result.stdout, result.stderr) if x).replace('\x00', '').strip()
            raise RuntimeError(f'Debian import failed (exit code {result.returncode}):\n' + (details or 'No error output was returned by WSL.'))
        registered_path = host.get_registration(backend.distro)
        if registered_path is None:
            raise RuntimeError('Debian was imported but its registration could not be verified. No automatic cleanup will be attempted.')
        record_ownership(backend)
        if not verify_ownership(backend, registered_path):
            raise RuntimeError('Debian registration path did not match. No automatic cleanup will be attempted.')
    status('Preparing Debian packages.')
    backend._apt('update', status=status)
    backend._apt('install -y --no-install-recommends xdg-utils dbus-x11 libglib2.0-bin', status=status)
    host.ensure_unprivileged_user(backend.distro)
    host.clear_resume()
    mark_ready(backend)
    status('Debian is ready.')

"""Fail closed on cloud user data until the configured persistent mount exists."""
from pathlib import Path
import re
import os


def running_as_root():
    return hasattr(os, 'geteuid') and os.geteuid() == 0


def persistent_mount_info(path, *, mountinfo=None):
    expected = str(Path(path).resolve())
    try:
        content = Path('/proc/self/mountinfo').read_text() if mountinfo is None else mountinfo
    except OSError:
        return None
    for line in content.splitlines():
        fields = line.split()
        if len(fields) < 7 or '-' not in fields:
            continue
        mountpoint = re.sub(r'\\([0-7]{3})', lambda match: chr(int(match[1], 8)), fields[4])
        # An ordinary container root or adjacent directory is not an app data volume.
        if mountpoint == expected and mountpoint != '/':
            return {'read_write': 'rw' in fields[5].split(',')}
    return None


def storage_diagnostics(path, *, mountinfo=None):
    """Only app mount metadata, never directory contents, profiles or environment values."""
    mount = persistent_mount_info(path, mountinfo=mountinfo)
    try:
        stat = Path(path).stat()
        owner, mode = stat.st_uid, oct(stat.st_mode & 0o777)
    except OSError:
        owner, mode = None, None
    return {'path':str(path), 'mounted':mount is not None, 'read_write_mount':bool(mount and mount['read_write']),
            'writable':Path(path).is_dir() and os.access(path, os.W_OK | os.X_OK),
            'process_uid':os.getuid() if hasattr(os, 'getuid') else None, 'owner_uid':owner, 'mode':mode}


def has_persistent_mount(path, *, mountinfo=None):
    if path is None:
        return True  # Local runs retain their existing file storage behavior.
    status = storage_diagnostics(path, mountinfo=mountinfo)
    return status['mounted'] and status['read_write_mount'] and status['writable']

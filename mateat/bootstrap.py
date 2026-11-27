"""Initialize only this app's root-owned volume, then exec every command as non-root."""
import json
import os
import sys

from .deployment import persistent_mount_info


DATA_PATH = '/app/data'
APP_UID = 10001
APP_GID = 10001


def optional_smoke():
    # Integration checks run explicitly, never make model calls during startup.
    return None


def initialize_data_owner():
    mount = persistent_mount_info(DATA_PATH)
    if not mount or not mount['read_write']:
        return False
    # Open the exact allocated mount without following links. Never recurse or chmod.
    flags = os.O_RDONLY | os.O_DIRECTORY | os.O_NOFOLLOW
    descriptor = os.open(DATA_PATH, flags)
    try:
        if os.fstat(descriptor).st_uid != 0:
            return False  # Preserve an existing non-root owner's data and permissions.
        os.fchown(descriptor, APP_UID, APP_GID)
        return True
    finally:
        os.close(descriptor)


def main():
    if hasattr(os, 'geteuid') and os.geteuid() == 0:
        changed = False
        try:
            changed = initialize_data_owner()
        except OSError as error:
            print(json.dumps({'event':'storage_owner_initialization','status':'unavailable','errno':error.errno}), flush=True)
        finally:
            # Failure to drop any privilege stops execution; never run the server as root.
            os.setgroups([])
            os.setgid(APP_GID)
            os.setuid(APP_UID)
        if os.geteuid() != APP_UID or os.getegid() != APP_GID:
            raise RuntimeError('Application identity transition failed')
        print(json.dumps({'event':'storage_owner_initialization','changed':changed,'process_uid':os.geteuid()}), flush=True)
    optional_smoke()
    command = sys.argv[1:] or ['./entrypoint.sh']
    os.execvp(command[0], command)


if __name__ == '__main__':
    main()

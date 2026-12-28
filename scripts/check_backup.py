"""Read-only preflight for a future offline GarminSupla backup.

Checks file metadata and access only. Does not copy or read secret values.
"""

import argparse
import os
import stat
from pathlib import Path


REQUIRED_FILES = (
    (".env", True),
    ("docker-compose.yml", False),
    ("deploy/caddy/Caddyfile", False),
    ("data/config.json", True),
    ("data/admin.json", True),
)


def _directory(
    path: Path,
    label: str,
    errors: list[str],
) -> bool:
    try:
        info = path.lstat()
    except OSError:
        errors.append(
            f"{label}: missing or inaccessible directory"
        )
        return False

    if not stat.S_ISDIR(info.st_mode):
        errors.append(
            f"{label}: expected a real directory, not a link"
        )
        return False

    if not os.access(path, os.R_OK | os.X_OK):
        errors.append(
            f"{label}: directory is not accessible"
        )
        return False

    return True


def _file(
    path: Path,
    label: str,
    private: bool,
    errors: list[str],
) -> None:
    try:
        info = path.lstat()
    except OSError:
        errors.append(
            f"{label}: missing or inaccessible file"
        )
        return

    if not stat.S_ISREG(info.st_mode):
        errors.append(
            f"{label}: expected a regular file, not a link"
        )
        return

    mode = stat.S_IMODE(info.st_mode)

    if private and mode & 0o077:
        errors.append(
            f"{label}: insecure permissions {mode:04o} "
            "(require owner-only)"
        )

    if not os.access(path, os.R_OK):
        errors.append(
            f"{label}: cannot be read by the current user"
        )


def _canonical(path):
    path = Path(path)
    if not path.is_absolute() or path.resolve(strict=True) != path:
        raise ValueError("Isolated backup paths must be canonical absolute paths")
    return path


def _overlap(a, b):
    return a == b or a in b.parents or b in a.parents


def _open_directory(path):
    """Walk absolute directories without following symlinks."""
    flags = os.O_RDONLY | os.O_DIRECTORY | os.O_NOFOLLOW
    fd = os.open("/", flags)
    try:
        for part in path.parts[1:]:
            child = os.open(part, flags, dir_fd=fd)
            os.close(fd)
            fd = child
        return fd
    except BaseException:
        os.close(fd)
        raise


def open_external(path):
    path = _canonical(path)
    parent = _open_directory(path.parent)
    fd = None
    try:
        directory = os.fstat(parent)
        if stat.S_IMODE(directory.st_mode) != 0o700:
            raise ValueError("Isolated source directory must be private (0700)")
        fd = os.open(path.name, os.O_RDONLY | os.O_NOFOLLOW | os.O_NONBLOCK, dir_fd=parent)
        info = os.fstat(fd)
        if (not stat.S_ISREG(info.st_mode) or info.st_nlink != 1
                or stat.S_IMODE(info.st_mode) != 0o600
                or (info.st_uid, info.st_gid) != (directory.st_uid, directory.st_gid)):
            raise ValueError("Isolated source must be a private single-link file")
        current = path.lstat()
        current_dir = path.parent.lstat()
        if ((info.st_dev, info.st_ino) != (current.st_dev, current.st_ino)
                or (directory.st_dev, directory.st_ino) != (current_dir.st_dev, current_dir.st_ino)):
            raise ValueError("Isolated source identity changed")
        result, fd = fd, None
        return result
    finally:
        if fd is not None:
            os.close(fd)
        os.close(parent)


def external_signature(path, info=None):
    if info is None:
        fd = open_external(path)
        try:
            info = os.fstat(fd)
        finally:
            os.close(fd)
    return (info.st_dev, info.st_ino, info.st_mode, info.st_uid, info.st_gid,
            info.st_nlink, info.st_size, info.st_mtime_ns, info.st_ctime_ns)


def external_sources(root, cert_dir, admin_dir=None, watch_env=None):
    """Explicit v2 selection; no fallback or secret discovery."""
    if admin_dir is None and watch_env is None:
        return {}
    if admin_dir is None or watch_env is None:
        raise ValueError("Both --admin-dir and --watch-env are required")
    root, cert_dir = Path(root).resolve(strict=True), Path(cert_dir).resolve(strict=True)
    admin_dir, watch_env = _canonical(admin_dir), _canonical(watch_env)
    if (any(_overlap(a, b) for a in (admin_dir, watch_env.parent) for b in (root, cert_dir))
            or _overlap(admin_dir, watch_env.parent)):
        raise ValueError("Isolated backup sources must be separate from installation, TLS and each other")
    # Refuse a mixed or interrupted storage migration.
    for name in ("admin.json", "admin.json.lock", "admin.tmp"):
        if os.path.lexists(root / "data" / name):
            raise ValueError("Legacy administrator data remains in shared storage")
    if os.path.lexists(admin_dir / "admin.tmp"):
        raise ValueError("Unresolved administrator temporary file")
    sources = {"admin-data/admin.json": admin_dir / "admin.json", "secrets/watch.env": watch_env}
    for path in sources.values():
        fd = open_external(path)
        os.close(fd)
    return sources


def check_external_destination(output, external):
    if not external:
        return
    output = Path(output)
    if not output.is_absolute() or output.parent.resolve(strict=True) != output.parent:
        raise ValueError("Isolated backup destination must have a canonical parent")
    if any(_overlap(output, path.parent) for path in external.values()):
        raise ValueError("Backup destination overlaps isolated source directory")

def validate(
    root: Path,
    cert_dir: Path,
    *,
    admin_dir: Path | None = None,
    watch_env: Path | None = None,
) -> list[str]:
    errors: list[str] = []

    if not cert_dir.is_absolute():
        return [
            "--cert-dir must be an absolute directory"
        ]

    if not _directory(
        root,
        "installation root",
        errors,
    ):
        return errors

    if not _directory(
        root / "data",
        "data/",
        errors,
    ):
        return errors

    if not _directory(
        cert_dir,
        "TLS directory",
        errors,
    ):
        return errors

    try:
        external = external_sources(root, cert_dir, admin_dir, watch_env)
    except (OSError, ValueError):
        return ["Invalid isolated backup sources"]

    for relative, private in REQUIRED_FILES:
        if external and relative == "data/admin.json":
            continue
        _file(
            root / relative,
            relative,
            private,
            errors,
        )

    _file(
        cert_dir / "fullchain.pem",
        "TLS fullchain.pem",
        False,
        errors,
    )

    _file(
        cert_dir / "private.key",
        "TLS private.key",
        True,
        errors,
    )

    pairing = root / "data/pairing.json"

    if pairing.is_symlink() or pairing.exists():
        _file(
            pairing,
            "data/pairing.json",
            True,
            errors,
        )

    # Historyczne kopie mogą zawierać dane SUPLA.
    # Sprawdzamy tylko metadane.

    try:
        entries = list(
            (root / "data").iterdir()
        )
    except OSError:
        errors.append(
            "data/: unable to list directory"
        )
        return errors

    for entry in entries:
        name = entry.name

        if name in {
            "config.json",
            "admin.json",
            "pairing.json",
        }:
            continue

        if name.endswith(".lock"):
            continue

        if name.startswith(
            ("config.", "admin.")
        ):
            _file(
                entry,
                f"data/{name}",
                True,
                errors,
            )

    secrets_dir = (
        root / "deploy/caddy/secrets"
    )

    if (
        secrets_dir.is_symlink()
        or secrets_dir.exists()
    ):
        if _directory(
            secrets_dir,
            "deploy/caddy/secrets/",
            errors,
        ):
            mode = stat.S_IMODE(
                secrets_dir.stat().st_mode
            )

            if mode & 0o077:
                errors.append(
                    "deploy/caddy/secrets/: "
                    "directory must be owner-only"
                )

    return errors


def main() -> int:
    parser = argparse.ArgumentParser(
        description=__doc__
    )

    parser.add_argument(
        "--root",
        type=Path,
        required=True,
    )

    parser.add_argument(
        "--cert-dir",
        type=Path,
        required=True,
    )

    parser.add_argument("--admin-dir", type=Path)
    parser.add_argument("--watch-env", type=Path)
    args = parser.parse_args()

    errors = validate(
        args.root,
        args.cert_dir,
        admin_dir=args.admin_dir,
        watch_env=args.watch_env,
    )

    for problem in errors:
        print(f"ERROR: {problem}")

    print(
        "INFO: This is a read-only preflight, "
        "not a backup. It does not check "
        "live-write consistency or back up "
        "Caddy named Docker volumes."
    )

    if errors:
        print(
            "ERROR: backup preflight found "
            f"{len(errors)} problem(s)"
        )
        return 1

    print(
        "OK: backup file preflight passed "
        "(no backup created)"
    )

    return 0


if __name__ == "__main__":
    raise SystemExit(main())

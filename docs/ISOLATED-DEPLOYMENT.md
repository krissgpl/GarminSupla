# Isolated deployment profile (candidate)

This opt-in profile uses a complete Compose file, not an overlay. The original installation examples remain available for compatibility and do **not** provide this isolation. Do not combine them with this profile or reuse their broad `/app` bind mount. The profile requires Docker Compose 2.30 or later (`env_file.format: raw`). It is not a migration tool or a production rollout approval.

## Layout and prerequisites

Use a clean, reviewed build context and an independently reviewed image. Before deployment, verify the image does not contain private configuration, credentials or backups. The shared `data/` directory must contain only active shared settings, pairing data and associated locks. Store administrator data and the Watch environment in separate owner-only directories outside the checkout, shared data and certificate directories, and outside one another. Do not mount these directories through any other bind, symlink or volume. The Admin directory must be owned by the configured container UID/GID with mode 0700; its data and lock files must be owned by that identity with mode 0600. The Watch environment file and its containing directory must be private (0600 and 0700), with matching owner/group. Protect the host parent directories as well. Never place local secrets in the build context.

Use the existing installation instructions for creating `.env`, Caddy configuration and TLS files. Set the following additional **absolute host paths** in `.env` (examples are illustrative, not commands):

```dotenv
GARMIN_SUPLA_ADMIN_DATA_DIR=/srv/garminsupla-admin
GARMIN_SUPLA_WATCH_ENV_FILE=/srv/garminsupla-watch-secrets/watch.env
```

Prepare these paths explicitly; Compose must not create the private data directory automatically. Use an independently generated strong `ADMIN_SESSION_SECRET` in the Watch environment, not the Admin value. Include only required Watch settings (for example `APP_NAME`, `APP_VERSION`, `SUPLA_SCOPE` if needed). Do not include TOTP encryption material, administrator login settings, legacy OAuth credentials or API keys. Complete SUPLA configuration via the administrator dashboard. Do not configure conflicting role or storage selectors in either environment file. Do not print rendered Compose configurations with secrets.

Use `docker-compose.isolated.example.yml` as the **complete** local Compose configuration (`docker-compose.yml`), after review and only in a controlled maintenance window. Use `docker compose config --quiet` and independently inspect the resolved mounts and environment key separation without printing values. Check that the Admin API alone receives `/app/admin-data` and `ADMIN_DATA_PATH`; the Watch API receives only `/app/data` and its own environment. The `GARMIN_SUPLA_SERVICE_ROLE` guard prevents accidental administrator tooling in Watch; it is not an OS security boundary against arbitrary code execution. The Admin API retains the existing shared SUPLA access. Protect the Admin listener with a separately secured reverse proxy and firewall.

For a **fresh** installation, after preparing the directories and starting the approved Admin API, initialize the account with `docker compose exec garminsupla-api python -m scripts.create_admin`. Run password and TOTP reset tools only in the Admin API. Never initialize a replacement account after data loss without an explicit recovery decision. For an existing installation, stop all writers, take and verify an offline backup, rehearse recovery, migrate the latest administrator account and its lock, quarantine historical copies outside all mounts, and verify absence of the old administrator files before activation. Do not use the fresh-install account creation command as a migration step. A separate migration/rollback procedure is required; preserve the latest TOTP counter, recovery hashes, session version, and OAuth token state.

## Backup and recovery

Use explicit `--admin-dir` and `--watch-env` arguments to `python -m scripts.check_backup`, `python -m scripts.create_backup` and `python -m scripts.create_backup_set`, along with the existing required arguments. Both options are required together for v2. Pass the exact paths used by the active Compose profile. Backups must be offline and stored outside all source directories, with private permissions; Caddy volumes are separate. Verify the archive and restore it only to a new isolated target. A v2 restore places the account at `admin-data/admin.json` and the Watch environment at `secrets/watch.env` relative to the restore target. These are archive-relative locations, not live host paths. Restore verification does not deploy services. Do not use restored Compose or environment paths without reviewing them. Older v1 archives remain readable; migrate their data explicitly before using the isolated profile. Checksums are integrity checks, not proof of authenticity.

Do not deploy until the separate mount isolation, recovery, migration and rollback checks have passed.

# GarminSupla

GarminSupla is a bridge between Garmin Connect IQ devices and the SUPLA REST API.

## Features

- Open gate
- Close gate
- Gate status
- OAuth2 authentication with SUPLA
- REST API for Garmin Connect IQ

## Project status

🚧 In development

Backend and dashboard `0.6.0-beta.2` and Connect IQ `0.11.1` are
release candidates. The backend passed DEV acceptance. All 68 manifest
targets compiled with Connect IQ SDK 9.2.0. Simulator coverage is limited
to selected models.

## Upgrading from beta.1

Back up the current state and verify recovery before upgrading. Compare
existing watch assignments with the connected SUPLA account, including
scene and sensor IDs. Legacy assignments use authorization revision zero.
A token refresh preserves assignments. A new authorization can hide
previous assignments even for the same account. Reload dashboard tabs,
reselect the intended items and save to replace old assignments.
External clients saving or copying items must supply the current
`authorization_revision`. Before downgrading, reconcile mappings against
the active account because beta.1 ignores this binding.

Watch limits use rolling 60-second windows per process. Each protected
route allows 1200 pre-authentication attempts across clients. Per watch,
`me` and `metadata` allow 30 requests each, `config` and `action` 60 each.
Workers do not share counters. A restart resets them. Respect HTTP 429
and `Retry-After`. Check the device state before repeating an action.

Dashboard frontend libraries are served locally. Deployment-specific
reverse-proxy, TLS, role isolation, resource-limit and backup/restore
configuration must be reviewed independently before deployment.
See the installation and HTTP security-header guides below.

## Requirements

- Docker
- Docker Compose

## First administrator account

On a fresh GarminSupla installation, the administrator account must be
created locally on the GarminSupla host.

Start the application and create the account with:

```bash
docker compose up -d

docker compose exec garminsupla-api \
    python -m scripts.create_admin
```

The command prompts for:

- administrator username,
- administrator password,
- password confirmation.

The password must contain at least 12 characters. The password is entered
without being displayed in the terminal and only its password hash is
stored.

Only one administrator account can be created. If an administrator
already exists, the command refuses to replace it.

Until the administrator account is created, the dashboard login page
displays the local account-creation command instead of the login form.

After creating the account, refresh the login page and sign in with the
configured credentials. Two-factor authentication is disabled initially
and can be enabled later from the dashboard.

## Dashboard administrator security

The GarminSupla dashboard is protected by an administrator account.

Optional two-factor authentication uses TOTP and is compatible with
standard authenticator applications. Enabling 2FA provides one-time
recovery codes. Recovery codes should be stored securely because they
are displayed only during enrollment.

Security-sensitive authentication changes invalidate existing
administrator sessions.

### Emergency 2FA reset

If access to the authenticator and recovery codes is lost, 2FA can be
reset locally from the GarminSupla host:

```bash
docker compose exec garminsupla-api \
    python -m scripts.reset_admin_2fa
```

The command requires the exact confirmation:

```text
RESET
```

The reset:

- disables administrator 2FA,
- removes the stored TOTP secret,
- removes all remaining recovery codes,
- invalidates all existing administrator sessions,
- does not change the administrator password.

After the reset, sign in with the existing administrator password and
configure 2FA again.

### Emergency administrator password reset

If the administrator password is lost, reset it locally from the
GarminSupla host:

```bash
docker compose exec garminsupla-api \
    python -m scripts.reset_admin_password
```

The command requires the exact confirmation:

```text
RESET
```

You will then be prompted to enter and confirm a new password. The
password must contain at least 12 characters.

The reset:

- replaces the administrator password,
- invalidates all existing administrator sessions,
- preserves the current 2FA configuration.

If 2FA was enabled before the password reset, it remains required when
signing in with the new password.

Both recovery commands require shell access to the GarminSupla host or
container and should be treated as privileged administrative operations.

## Documentation

- CHANGELOG.md
- ARCHITECTURE.md
- TODO.md
- [First installation guide](docs/INSTALLATION.md)
- [Watch API HTTPS deployment](docs/WATCH_API_HTTPS.md)
- [Dashboard HTTP security headers (NPM test deployment)](docs/HTTP_SECURITY_HEADERS.md)

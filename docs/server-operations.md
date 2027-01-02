# Install and operate a hosted site

[Engineering guides](README.md) · [简体中文](server-operations.zh-CN.md)

Use this procedure for a **new** site on Debian 12 or Ubuntu 24.04 with systemd and host-managed Nginx. For an existing site, follow [the upgrade procedure](ONLINE-UPGRADE.md). Never initialize an existing business directory. Keep this trial restricted to authorized users and synthetic data.

## Check the host

Run the [read-only preflight](../deploy/hosting/preflight) with Bash on the target. Confirm the SSH host fingerprint, hostname, DNS answers, current certificates, disk space and existing website responses. Agree on a change window and a rollback plan. Stop if the target site, service account, data directory or required port already exists.

Use an independent hostname. The supplied template expects Nginx to load `/etc/nginx/conf.d/*.conf` and listens on IPv4. Check the IPv6 path before publishing an AAAA record. Keep existing SSH and application rules intact. Only the reverse proxy needs public web ports. Bind the application and database locally. For a different proxy, integrate equivalent restrictions into the existing gateway and validate its trusted client addresses before enabling access.

## Prepare a verified build

Use a commit whose Windows and Linux checks passed, including the built `public` directory. From a clean checkout in Bash, package only the runtime paths.

```bash
set -euo pipefail
revision=$(git rev-parse HEAD)
git archive --format=tar.gz --output="shippilot-$revision.tar.gz" "$revision" \
  adapters config contracts core db deploy edge gateway lab ops phase2 phase3 \
  pilot public templates tests/fixtures tools worker requirements.lock requirements-storage.lock
sha256sum "shippilot-$revision.tar.gz"
```

Transfer the archive over the verified SSH connection and compare its SHA-256 through an independent trusted channel. On the server, prepare Python 3.12 with venv support, PostgreSQL tools, FFprobe, libgomp, OpenSSL, curl and Nginx. Keep the system interpreter intact. Confirm the service user can access the application interpreter and every parent directory. The built-in certificate workflow also requires Certbot.

## Stage and initialize

Use a protected root Bash session. Set `ID` to the full commit, `ARCHIVE` to the archive path, `HASH` to the verified lowercase digest, `PYTHON` to the interpreter, `PG_BIN` to the PostgreSQL binary directory and `DOMAIN` to the new hostname. Stop at the first failed check.

```bash
set -euo pipefail
[[ "$ID" =` ^[0-9a-f]{40}$ && "$HASH" =` ^[0-9a-f]{64}$ ]]
printf '%s  %s\n' "$HASH" "$ARCHIVE" | sha256sum -c -
app=/opt/shippilot
[[ ! -e "$app/current" && ! -L "$app/current" ]]
release="$app/releases/$ID"
install -d -m 0755 "$app/releases"
mkdir -m 0755 "$release"
tar --no-same-owner --no-same-permissions -xzf "$ARCHIVE" -C "$release"
chmod -R go-w "$release"
bash "$release/deploy/hosting/install" "$PYTHON" "$PG_BIN" "$DOMAIN"
ctl="$app/current/deploy/hosting/control"
```

Review `/etc/shippilot/site.json`. An empty `allow` list leaves sign-in and role checks in place without restricting the network. Set the approved CIDR ranges if network restrictions are required. Retain root ownership, restricted group read access to site configuration and root-only credentials.

Run `"$ctl" init` once, then `"$ctl" status`. The initial account is stored in `/etc/shippilot/initial`. Deliver it through an approved private channel. After HTTPS is verified, change the password at first sign-in, verify the new login and retire that initial file. Do not capture credentials in CI artifacts or terminal transcripts.

## Enable HTTPS and monitor operation

1. Run `"$ctl" challenge`. Verify the public challenge path and retest existing sites. Confirm the site's legal, certificate and network prerequisites.
2. Reuse the approved certificate process when one exists. For a new certificate, obtain authorization for the terms, set `EMAIL` to the approved contact, then run `"$ctl" certificate "$EMAIL"`.
3. Run `"$ctl" https` followed by `"$ctl" health`. Check `systemctl status shippilot-health.timer --no-pager` and test access from permitted and denied networks. Recheck other sites.
4. Create [individual role accounts](authentication-and-roles.md). Check two authorized workstations against the same synthetic order. Verify [regional settings](regional-settings.md) and [cloud recognition](cloud-recognition-validation.md) separately.

The health timer checks the workstation, local HTTPS, remaining certificate life and disk space. Treat fewer than 14 days on the certificate or at most 2 GiB free as a service risk. Monitor warehouse connectivity separately. For 403, check network rules, origin, role and trusted proxy settings. For 429, distinguish login throttling from usage limits. For 502, inspect the service, runtime permissions, disk and PostgreSQL version.

Before switching code, confirm no active operators, capture, export or cloud work. Keep a restricted backup and the prior release. Test recovery in isolation. Preserve usage records and account state, and verify the public site again after the switch.

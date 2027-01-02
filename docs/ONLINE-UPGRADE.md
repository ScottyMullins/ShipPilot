# Upgrade an existing managed site

This procedure applies to an existing ShipPilot 1.9 site with a healthy HTTPS virtual host, a root-owned release directory, systemd and the same PostgreSQL schema and dependency lock. For a new installation, use the [hosting guide](server-operations.md). Never run `control init` on an existing site.

The Windows app opens pages from the active server. To enable the new online features, ship the matching backend and built `public` assets together. Deploy only after the Windows and Linux checks pass on that commit. Make the change between shifts, after all operators sign out and any recordings, exports and cloud calls finish. The service restart ends existing sessions.

## Prepare the candidate

On the build machine, use a clean checkout with the tested assets committed. In PowerShell, create the same allowlisted archive that the Linux workflow installs.

```powershell
$id = git rev-parse HEAD
git archive --format=tar.gz --output="shippilot-$id.tar.gz" $id adapters config contracts core db deploy edge gateway lab ops phase2 phase3 pilot public templates tests/fixtures tools worker requirements.lock requirements-storage.lock
Get-FileHash -Algorithm SHA256 "shippilot-$id.tar.gz"
```

Transfer the archive via the established SSH connection into a private staging directory. Verify its SHA-256 against the build result before extraction. Keep the old release, an independent backup and the existing TLS, credential, firewall and service configuration. Do not upload development data or keys.

In a root Bash session on the host, set `ID` to the full verified commit, `ARCHIVE` to the absolute path, `HASH` to the verified lowercase SHA-256 and `DOMAIN` to the existing site hostname. Check the available space for a full stopped-state backup plus at least 2 GiB of headroom.

```bash
set -euo pipefail
[[ "$ID" =~ ^[0-9a-f]{40}$ && "$HASH" =~ ^[0-9a-f]{64}$ ]]
printf '%s  %s\n' "$HASH" "$ARCHIVE" | sha256sum -c -
app=/opt/shippilot
old=$(readlink -f "$app/current")
[[ "$old" =~ ^/opt/shippilot/releases/[0-9a-f]{12,40}$ ]]
"$old/deploy/hosting/control" health
pg=$(sed -n 's/^P1_PG_BIN=//p' /etc/shippilot/runtime)
python=$("$old/.venv/bin/python" -c 'import sys; print(sys._base_executable)')
next="$app/releases/$ID"
umask 022
mkdir -m 0755 "$next"
tar --no-same-owner --no-same-permissions -xmf "$ARCHIVE" -C "$next"
chmod -R go-w "$next"
cd "$next"
bash deploy/hosting/install "$python" "$pg" "$DOMAIN"
```

Expect **Candidate staged**. The installer checks the environment before activating anything. Stop if the domain, schema, ownership, free space or service checks fail. A restricted site must allow its existing local HTTPS checks. The script never relaxes access rules.

## Activate and check

Run this from the candidate directory during the maintenance window. Keep the SSH session connected. Do not run parallel releases or the model benchmark during the change.

```bash
bash deploy/hosting/activate-online "$ID" "$DOMAIN"
```

The script locks the release, verifies the old service and checks the candidate configuration. It stops only ShipPilot and archives the data directory, including the AI cost ledger, plus the existing site configuration, unit and virtual host under `/var/backups/shippilot`. The snapshot contains secrets. Keep it root-only, apply the site's backup policy and never put it in Git or CI artifacts.

After activation it checks service health, anonymous sign-in state, the exact entry page and its JavaScript and CSS. On failure it repoints the site to the previous release before restarting it. Exit 31 means the previous version recovered. Exit 32 or 33 needs an operator to check the active link and the systemd unit before allowing work.

From a workstation run the [client connection check](ONLINE.md#build-and-verify). Sign in with authorized test roles and verify that both can access the same simulated order and that earlier evidence remains readable. A browser connection alone does not verify model access. For a paid live check, use an approved synthetic image, confirm the model and recorded usage, and review the result from a second account.

If a later check fails, keep the service out of use, verify that `old` is still the trusted previous release and switch back using its ID. The code rollback leaves server data in place.

```bash
"$app/current/deploy/hosting/control" switch "$(basename "$old")"
"$app/current/deploy/hosting/control" health
```

Never unpack the stopped-state snapshot over an active database. If data recovery is necessary, restore into an isolated location first and reconcile changes made since the snapshot with the site owner.

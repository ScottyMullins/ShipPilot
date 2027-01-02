# Enterprise original storage

[简体中文](original-storage.zh-CN.md) · [Dedicated sites](enterprise.md) · [Business desk](business.md)

A 2.6 installation starts with its previous storage and access policy. An upgrade alone never opens Business, moves a file, schedules deletion or converts a practice site. The following procedure is optional and applies to an initialized dedicated site.

## S01 · Select a destination

Use a separate private volume, a mounted share or a private S3-compatible bucket. Keep one namespace per site. Only the service account and backup operators should have access. Keep the service data, snapshot directory and original storage separate. Include `requirements-storage.lock` in the deployment archive alongside `requirements.lock`. The Linux installer uses both. For a source installation use Python 3.12 and `python -m pip install -r requirements.lock -r requirements-storage.lock`.

Store a private JSON file outside the release tree. Use mode 0600 on Linux. This example reserves 10 GiB of free space and sets a 500 GiB logical quota. Create the destination first and grant the service write access to that directory alone. A systemd installation with a read-only filesystem needs a service override with `ReadWritePaths=` for that directory and, for a mounted share, `RequiresMountsFor=` for its mount point.

```json
{"kind":"local","path":"/srv/private-originals","quota":536870912000,"reserve":10737418240,"days":0}
```

For a share use `"kind":"nas"`. Confirm the mount first. Preserve its hidden volume marker. If the marker disappears, check the mount before retrying. Never initialize an empty fallback directory over a disconnected volume.

For S3 replace the destination with a private bucket. This example is deliberately non-routable.

```json
{"kind":"s3","bucket":"example-media","region":"us-west-2","endpoint":"https://objects.example.org","quota":536870912000,"reserve":10737418240,"days":0}
```

Use the same protected credentials for maintenance and runtime. Supply `SHIP_STORAGE_ACCESS`, `SHIP_STORAGE_SECRET` and, when required, `SHIP_STORAGE_SESSION` via systemd LoadCredential or a protected process environment. Never put credentials in JSON, source, command arguments or logs. Require HTTPS, bucket metadata access, conditional object creation, read and metadata permissions for this prefix. Withhold delete permission until the site has a retention policy. Confirm remote versioning, object lock and provider lifecycle rules separately. A delete marker can leave a previous version in the bucket.

## S02 · Activate and migrate

1. Confirm the site ID with `python -m tools.enterprise status`. Stop new work and wait for users to leave. Verify a recoverable backup outside the site. Stop this site's service. Run the following as its service user from the release directory with the same runtime and database environment.
2. Set `SITE_ID` to the confirmed ID. Use the global `--root` and `--config` options for a nonstandard deployment. Do not pass a database URL. The tool acquires the application lock, verifies the installation and drills a backup before enabling storage.
3. Review each batch before continuing. The worker also runs after normal startup. An interrupted copy keeps the PostgreSQL parts until the encrypted destination is read back and its byte count and SHA-256 match. Compare historical ZIP digests and verification manifests after migration. Keep the pre-migration recovery point.

```sh
python -m tools.site_storage configure --site-id "$SITE_ID" --policy /etc/shippilot/originals.json
python -m tools.site_storage migrate --site-id "$SITE_ID" --limit 100
python -m tools.site_storage status --site-id "$SITE_ID"
python -m tools.site_storage verify --site-id "$SITE_ID"
```

A result of 2 indicates alerts or failed items. Check the mount, credentials, space and read-back integrity. Preserve any conflicting object for investigation. After correcting the fault, use `retry` in place of `migrate`. Do not edit a row to force completion. A backlog can be healthy while copying. Require zero pending and failed items at sign-off. The tool starts and closes an isolated repository and can create automatic snapshots. For online monitoring use the dashboard or the heartbeat file.

## S03–S06 · Day-to-day operation

- **Capacity.** Supervisors see used, reserved and remaining bytes, seven-day growth, an estimated runway and the most recent automatic backup. A missing estimate means there is no observed growth. The S3 limit is an application quota. The service also checks local staging space. Existing evidence remains readable when new uploads are refused.
- **Retention.** The initial policy must specify zero days or omit it. To change policy offline, pass only `{"quota":536870912000,"reserve":10737418240,"days":365}` to configure. Choose the period with the customer. Changing the policy invalidates pending votes. Historical originals are protected indefinitely. Changing the storage destination in place is refused.
- **Holds and decisions.** Open the order and use **Place hold** to cancel an outstanding request. Give a reason when placing or releasing a hold. Releasing a hold never restores votes. Deletion requires a completed shipment, all reviews approved, elapsed time since the last order change, all originals verified, a requester and two distinct authorized supervisors other than the requester. The second approval immediately closes the record to file access and further changes. A background job removes the active objects. Audit records, receipts and retained backup copies survive. Coordinate separate expiry for backup media.
- **Conflicts and uploads.** Select **Exact order ID** for indexed retrieval. Refresh stale revisions. A retry must reuse its original command ID and payload. Two different payloads sharing an ID conflict. Re-select the same source on the same revision within 24 hours to continue a 512 KiB chunk upload. Dedicated storage supports 256 MiB per video, 16 MiB per photo and 256 MiB per shipment or return. Verification and imaging checks remain mandatory. A failed or pending move keeps its database source.

## S07–S08 · Recovery and monitoring

The scheduler checks every 30 seconds. An enabled site targets four minutes between automatic backups. The first copy is full. Later snapshots reuse identical authenticated blocks where hard links are available. Database export, integrity scans and temporary staging still need time and space for a complete copy. Every snapshot has its own index. Do not modify linked files. Keep an independent encrypted copy on a different failure domain.

For a host move, use the [transfer and restore procedure](enterprise.md#verify-and-move-data). Send the transfer key separately. Restore into an empty directory, with the source disconnected. Compare the pinned identity, original checksums, receipts and review results. Recovered media uses a private local directory in the new generation. Access is closed for a transfer, deletion defaults off and pending requests are cleared. Never point a recovery drill at the live bucket. To roll back an activated site, preserve new writes and restore a verified compatible point in an empty installation. Switching binaries alone cannot revert the storage schema.

The worker writes aggregate state to `business/media-health.json` about every 30 seconds. Run `python -m tools.storage_health /var/lib/shippilot/business` as the service user. The Linux health timer checks this too. Treat missing, stale or invalid status as unknown availability. A failed health check requires an operator or external alert receiver.

| Alert | Operator action |
| --- | --- |
| CAPACITY | Check the quota, available bytes and growth. Increase approved space before admitting more media. |
| STAGING | Restore free space on the database volume. Keep unverified parts. |
| QUEUE / OFFLINE | Check the mount, bucket rights and network, then retry and verify. |
| BACKUP | Check the previous verified copy, snapshot disk and backup duration. Perform a restore drill. |

## S09–S11 · Independent acceptance

Run in an isolated test checkout with the documented test runtime. Use new output paths. The load tools create disposable synthetic installations. Do not supply a production endpoint.

```sh
python -m tools.verify_media_store --reports artifacts/media
python -m tools.storage_load --output artifacts/load.json
python -m tools.storage_traffic --output artifacts/https.json
python -m tools.storage_soak --output artifacts/smoke --smoke
python -m tools.storage_soak --output artifacts/week
```

The database test measures one million synthetic rows and 50 workers. The HTTPS exercise separately checks 50 authenticated users, unique orders and receipt replay. Require p95 at most two seconds and reconcile all writes. The week-long test needs a continuously awake test host. It injects a transfer fault, restarts the service, reads original bytes, replays writes, checks backup age and restores snapshots. A gap over 120 seconds, clock divergence, mismatch, backup age over five minutes or restore over one hour fails the run. Only a completed 168-hour run with `passed_168h=true` counts. Synthetic tests do not certify customer equipment, a live bucket or a real disaster recovery site.

Require the full 5,574-check historical inventory, separate storage checks, Linux installation and recovery, client builds, capacity results and continuous evidence before the maintainer merges. Keep the existing server untouched until approval and an idle, verified pre-upgrade backup.

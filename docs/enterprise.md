# Run a dedicated ShipPilot site

[简体中文](enterprise.zh-CN.md) · [Business orders](business.md) · [Client builds](client-release.md) · [Original storage](original-storage.md)

Use one managed host or isolated VM per customer and warehouse. Each installation owns its PostgreSQL cluster, original media, accounts, signing identity, snapshots and verification records. The login address, enterprise, shop, warehouse, country preset, designated supervisor and random site ID are bound at initialization. A profile change cannot move an existing database. Practice installations keep their existing login and data. Never repurpose a training directory.

This is the 2.5.0 release candidate. No physical devices, store integrations or paid inference are required. The mobile entry opens the business desk in the system browser. A signature covers the supplied bytes and identifiers. It cannot attest that an operator photographed a particular parcel.

## Install on a fresh host

Use a dedicated service account, an encrypted volume, approved private networks, a trusted HTTPS certificate and synchronized time. Give the person who manages accounts and the business supervisor different logins. Keep server files and build artifacts off public storage. Follow the existing [hosting procedure](../deploy/hosting/install) through installation only. Before the first `control init`, run these commands from the release root as the host administrator, replacing all examples with approved site details.

```bash
bash deploy/hosting/prepare-enterprise NORTH STORE1 WEST lead01 US 192.0.2.0/24
deploy/hosting/control init
```

The preparation step accepts a fresh default site file only. It adds loopback for monitoring. The example network is reserved for documentation. Restrict inbound traffic at the firewall as well. The command stages the profile without opening a listener. Verify the application locally before enabling the site through the existing TLS proxy. Do not put a password, authenticator seed or transfer key into a command, screenshot or ticket.

## Enroll staff privately

From the release root, use the service account in a private terminal. Keep configuration and state readable by that account only where needed. The normal system service reads the same files.

```bash
.venv/bin/python -B -m tools.enterprise status
.venv/bin/python -B -m tools.enterprise enroll shipadmin
```

Verify the employee's identity in person. Have them enter the displayed setup key in their authenticator (time-based, SHA-1, six digits, 30 seconds) and confirm one code. The next sign-in needs a fresh code. Close the private terminal. Deliver the bootstrap password separately, change it and secure the initial credential file. Create a second administrator and test both accounts before handing off.

1. Create the named supervisor with the supervisor role and enroll that login. Enroll any role with account, management or approval rights. Enrollment is optional for other staff and becomes mandatory once enabled.
2. Staff change temporary passwords before access. Only the named supervisor can open Business → Access and select individual staff. Confirm that an unselected account cannot read, submit or download.
3. To replace a lost authenticator, suspend access first. Verify identity locally and use `enroll LOGIN --replace` on the re-enabled account under supervision. A new enrollment ends all existing sessions and invalidates old business permissions. Review the access list before granting access again.
4. On departure, disable the account in account management. Signing out or ending sessions alone does not prevent another sign-in. Check audit history and confirm that existing sessions stop working. Provision a controlled handover before retiring the designated supervisor account. Its code is fixed to the site.

The local operator is trusted. Do not share the OS account or record the terminal during provisioning. Configuring the reverse proxy or credentials requires separate administrative access.

## Verify and move data

Keep the site ID and public signing fingerprint from `status` in a separately verified handover record. Confirm a delivered archive offline with `python -m tools.check_business FILE --fingerprint PIN --sha256 DIGEST --site-id ID`. A practice or legacy package lacks the required customer claim.

Schedule downtime, block new requests, confirm nobody is working, and stop only this instance. Run the commands below as the service account with the service's PostgreSQL and media tool paths. Use private, writable, absolute paths outside the service directory. Store each new key separately from the encrypted package. The CLI refuses to replace a key file.

| Action following `python -B -m tools.enterprise` | What to verify |
| --- | --- |
| `drill` | A fresh backup restores in an isolated directory and passes record and original checks. |
| `export --site-id ID --output RECORDS --key-file KEY` | The printed ID identifies the encrypted subdirectory. This export contains orders, record history, sealed originals including excluded evidence and a summary. It excludes credentials, unfinished transfers and private signing keys. |
| `read-export --site-id ID --input RECORDS/PACKAGE_ID --key-file KEY --output NEW_FOLDER` | Open the JSON Lines files and verify the originals. Protect this unencrypted working copy. |
| `transfer --site-id ID --output TRANSFERS --key-file OTHER_KEY` | The recovery package contains the sensitive account and signing state. Restrict it to authorized migration operators. |
| `retire --site-id ID --output FINAL --key-file FINAL_KEY` | After owner approval, type the ID again to create a final verified transfer and disable the source. It retains the original data. |

For a move, install the same build and PostgreSQL major on the destination. Copy the original private site profile through a trusted channel, provision new proxy credentials and leave the new service stopped. Do not initialize a new site. Restore on an encrypted volume, in an unused child of a private staging directory.

```bash
.venv/bin/python -B -m tools.enterprise --root /private/stage/new restore \
  --input /private/transfers/PACKAGE_ID --key-file /protected/OTHER_KEY \
  --site-id ID --fingerprint PIN --admin VERIFIED_ADMIN
```

Verify that the original administrator is still authorized. Supply a new password privately. The tool checks the package, database, site and signing fingerprint, ends sessions, clears authenticators, disables other staff and closes business access. Promote the entire restored folder to the unused service data path on the same volume before first start. Never merge directories. The first start binds the new snapshot location. Enroll the administrator, review all roles, reset returning staff passwords, enroll factors, authorize staff again, run a recovery drill and compare an archive. Keep the old service isolated throughout. Do not run two writable copies. A failed check means keep the destination offline. Before any writes at the destination, the intact source can resume if it has not been retired. After writes, reconcile both histories before changing hosts.

## Prepare a private client set

Use a dedicated clean Windows build checkout with the [release prerequisites](client-release.md), a populated offline Gradle cache, Android build tools and an unsigned template from the matching passing iOS build.

```powershell
python -B -m tools.customer_clients --config PRIVATE_PROFILE --template TEMPLATE_IPA --template-sha256 DIGEST --aapt AAPT_EXE --out NEW_PRIVATE_FOLDER
```

Check the version, signing identity, site-specific Android and iOS identifiers and HTTPS origin before distribution. The output contains unsigned builds and pre-signing checksums. Provision each private app ID, sign on a controlled machine and recompute checksums after signing. Use the browser to sign out on mobile. Do not upload customer builds to the public release page.

Run `python -B -m tools.verify_enterprise --reports artifacts/enterprise-new` from a prepared Windows checkout. It checks a [fixed inventory](../tests/baseline/v2.5.0.json) with synthetic records, independent local databases and loopback HTTPS. Require separate customer acceptance for network routing, actual enrollment, original retention and recovery on a second physical host.

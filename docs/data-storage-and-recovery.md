# Local data storage and recovery

[Engineering guides](README.md) · [简体中文](data-storage-and-recovery.zh-CN.md)

The default Windows workstation keeps data under `%LOCALAPPDATA%\ShipPilot` for the current Windows user. Moving the program to another folder does not create a second business store. Use the same account to resume ordinary work. Keep one default instance open at a time.

| Location under the data root | Purpose |
| --- | --- |
| `accounts.sqlite3` | Account and access state |
| `generations` | Versioned database and business files |
| `storage.bin` and `storage.key` | Recovery control state and key material |
| `backups` and `witness` | Restore points and independent signed records |

Protect the key separately. The default paths can share one disk. Configure independent approved destinations for `SHIP_BACKUP_DIR` and `SHIP_WITNESS_DIR` before launch when the site requires separate custody.

## Restore a business store

Check backup age, available space, pending writes and receipt status at each shift boundary. Verify the restore point and complete an isolated drill. Compare the rebuilt material with the [independent manifest](H06-reconciliation-and-isolated-recovery.md) and account for activity after the snapshot.

Pause writes. One administrator requests the verified restore point with a reason. Another administrator checks the point and approves. Restart and confirm which generation is active before reopening work. Check a known order, receipt, freeze and revoked grant.

## If the workstation cannot open

Preserve the complete directory and stop the default instance. The following commands require intact control files, key material, account store and a usable restore point. Use actual administrator account names and inspect each result.

```powershell
.\recover.cmd list admin_a
$id = Read-Host "Full backup ID"
.\recover.cmd verify admin_a $id
.\recover.cmd drill admin_a $id
```

After a successful drill, use the separate `request` and `approve` commands with different administrators and a documented `--reason`. Stop on `MISSING_KEY`, `MISSING_CONTROL`, `ACCOUNT_STORE` or `RECOVERY_MISMATCH`. Never recreate a key over an existing store or change generation pointers manually.

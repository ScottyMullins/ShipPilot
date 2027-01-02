# ShipPilot releases

[简体中文](CHANGELOG.zh-CN.md)

## Unreleased

- **Business AI checks.** [Preview and approve selected views](docs/business-inspection.md) for shipment or return comparison. A separate risk reviewer checks the evidence. Sharing starts off.
- **Spending and recovery.** Review usage, limits and uncertain charges. Interrupted requests stay on hold until a person checks them.

- **Enterprise original storage.** [Configure a separate volume, mount or private bucket](docs/original-storage.md). Verify media before releasing staging space. Keep earlier evidence and require two independent approvals for eligible deletions.
- **Recovery and concurrency.** Resume interrupted transfers, monitor backup age and capacity, restore into a private directory and find exact order IDs with an indexed search.

- **Dedicated customer sites.** [Prepare a private installation](docs/enterprise.md) with a separate account store, database, signing identity and encrypted backups. Operators enroll authenticators for administrators and supervisors. Existing sites keep their sign-in flow.
- **Move or return records.** Verify a transfer in an empty directory and review staff access before reopening. A separate records export omits login and signing secrets.

## [2.4.0 · Business records and original evidence](https://github.com/ScottyMullins/ShipPilot/releases/tag/v2.4.0)

- **Separate business and practice.** Supervisors choose which staff can use the business workspace. Preview XLSX or UTF-8 CSV imports before committing a batch.
- **Keep original evidence.** Record manual weights and original media for a shipment or for individual returns. Review, approve and [verify signed archives](docs/business.md) without a cloud call.
- **Open the business desk.** Use Windows or the web. On Android and iOS, open business orders in the system browser and check the account there. No app session is shared.

## [2.3.1 · Review notes and save receipts](https://github.com/ScottyMullins/ShipPilot/releases/tag/v2.3.1)

- **Compare competing notes.** When a tool changes the other field while you compose a word, the original draft and the latest competing text stay available. Choose the version to keep, then submit separately.
- **Keep each case separate.** Switching cases now retires the previous note field. Delayed input cannot replace the next draft. When input stops unexpectedly, review the warning before submitting.
- **Keep selected words.** Cancelling a replacement in a review note restores the selected text. Deleting a short word from the cursor still removes it.
- **Review the right return.** Orders with multiple claims now show the weight and evidence for the selected claim. A missing measurement stays blank.
- **Check interrupted saves.** The review desk looks up the original receipt before allowing another submission. Compare recovered text with the earlier draft before saving.
- **Close an unsent request.** If a receipt is still missing, you can ask to close the request. The service refuses to close a saved record and blocks late writes with a closed ID.
- **Review regional changes.** Check the new time zone and warehouse settings without closing a draft. Earlier amounts keep their original currency.

## [2.3.0 · Connection recovery](https://github.com/ScottyMullins/ShipPilot/releases/tag/v2.3.0)

- **Check your connection.** All three clients show connection health and retry selected reads with bounded delays. Reconnecting never submits a business change.
- **Recover a mobile draft.** Reopen a mobile case to recover a recent local draft. Check the latest record when someone else has saved a change.
- **Confirm interrupted saves.** Hosted orders and handoffs retain their original request identifiers across interrupted sessions. [Recovery guide](docs/ONLINE.md#recover-a-connection)

## [2.2.0 · Unified online clients](https://github.com/ScottyMullins/ShipPilot/releases/tag/v2.2.0)

- **One download page for three clients.** Windows, Android and iOS share a version and a checksum list. Sign and provision the iOS package before installation.
- **Review returns on iOS.** Inspectors mark a parcel diagram. Reviewers compare weights and save notes on the same case as their Android colleagues.
- **Recover interrupted saves.** The iOS app retries an unconfirmed save with the same request ID. If the case changed, keep the draft and check the latest record.

## [2.1.0 · Android](https://github.com/ScottyMullins/ShipPilot/releases/tag/android-v2.1.0)

- **Review returns on Android.** Inspectors mark a diagram and reviewers check weights and save notes. Mobile records are created on first use and included in backup and restore. [Android guide](android/README.md)

## [2.0.0 · Windows](https://github.com/ScottyMullins/ShipPilot/releases/tag/v2.0.0)

- **Windows online workstation.** Several PCs can share orders, evidence and reviews on one server. [Download Windows 2.0](https://github.com/ScottyMullins/ShipPilot/releases/tag/v2.0.0).
- **A new look built on one line map.** Every page is a stop, squares show what is waiting, and orange marks what is due soon. The map is the only menu, so each page has one way in.
- **Weights as a balance.** It leans as far as shipped and returned weights differ. On the evidence page the two recordings hang from it, and every order in the list has a small one.
- **The Windows program is a full application.** It starts the workbench in its own window, without a console, and adds pages for storage space, backups and handover packages. The installer follows the same design.
- **Your own names.** Name the warehouse, the store and every station during setup, in the web console or in the Windows program. The supervisor can change them later under Stations & devices, and the audit page keeps who changed what. Signed evidence is untouched, so packages exported earlier still pass their check.
- **No Chinese left on English order pages.** Simulated shops, products and places have English names, and the search finds them.
- **Key words stand out.** Longer sentences mark what matters in bold, in both languages.
- **Open source under the MIT License,** with a contribution guide, a security contact and a [roadmap](docs/ROADMAP.md).
- **A stranger can no longer lock you out.** Wrong passwords pause only the device they were typed on. Open sessions and computers you have used before keep working.
- **Nobody waits for someone else.** Password checks and slow downloads no longer hold up the whole workspace.
- **A lost answer no longer freezes a page.** The line map, the overview and the case pages stop waiting after 20 seconds, so you can carry on.
- **A lost connection stays in view.** On a shared server, the warning remains until the server answers again. Check your last save before you submit it a second time.
- **No practice results on a shared server.** Pictures go to cloud recognition only after a supervisor approves that transfer. If the cloud is unavailable, people carry on by hand.
- **A failed server upgrade undoes itself.** The data is copied first, and the old version comes back if a check fails. See the [upgrade guide](docs/ONLINE-UPGRADE.md).
- **Generated documents in English and Chinese.** Review and appeal sheets follow the language on screen. The evidence package opens with a printable, bilingual cover sheet.
- **4,277 corrected English entries** and 598 new ones.

## 1.9.0 — English and Chinese interfaces

- English is the default for Windows setup, the desktop wizard and the web console. Select Chinese directly from the main screen.
- Sign-in, account administration, workstations and the engineering console share the web language setting. Browser and Windows preferences are independent.
- Language checks cover desktop forms, five screen widths, account management and all five workstations.
- Historical Chinese regression cases run with an explicit language preference. The English defaults are checked in a separate, clean browser profile.
- The English history preserves each original source tree. The historical commit identifiers recorded in older reports belong to the original repository.

## Earlier releases

| Version | Main change |
| --- | --- |
| 1.8.0 | Sample library, independent review and unified Windows distribution |
| 1.7.0 | Cloud recognition quality and shared quotas |
| 1.6.0 | HTTPS deployment, access control, costs and operations |
| 1.5.0 | Image recognition and risk review |
| 1.4.0 | Order evidence, approvals and appeals |
| 1.3.0 | Order management and simulated business history |
| 1.2.0 | Shipping and return footage, central storage and inspection |

[Original Chinese release notes](HISTORY.md) · [Acceptance archive](docs/acceptance)

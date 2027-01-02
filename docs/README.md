# ShipPilot engineering guides

[Product overview](../README.md) · [简体中文](../README.zh-CN.md) · [Roadmap](ROADMAP.md) · [Security](../SECURITY.md)

Use the managed site for shared online work. Use a separate Windows lab for simulated stations, failure injection and recovery drills. A rehearsal uses synthetic orders and device signals. Keep customer information out of the trial. Each topic with a Chinese edition links to it at the top of the guide.

## Choose the right entry point

| Task | Start here | Check before proceeding |
| --- | --- | --- |
| Read the technical report | [Technical report 2.4.0 (PDF)](reports/ShipPilot-2.4.0-Technical-Report.pdf) · [中文版 (PDF)](reports/ShipPilot-2.4.0-Technical-Report.zh-CN.pdf) | Architecture, workflow, tests and current limits |
| Enable business records | [Business desk](business.md) · [简体中文](business.zh-CN.md) | Named staff and a verified backup |
| Check shipment or return evidence | [Supervised inspection](business-inspection.md) · [简体中文](business-inspection.zh-CN.md) | Approved views, spending limit and a separate reviewer |
| Connect a Windows PC | [Online workstation](ONLINE.md) | Managed site, authorized account and WebView2 |
| Connect an Android phone | [Android client](../android/README.md) | Authorized account and network access |
| Connect an iPhone | [iOS client](../ios/README.md) | Sign and provision the IPA before installation |
| Publish all three clients | [Release procedure](client-release.md) | One verified revision and one version |
| Set up a warehouse | [Account setup and permissions](authentication-and-roles.md) | [Regional settings](regional-settings.md) and separate operator identities |
| Run a local rehearsal | [Isolated deployment](../deploy/README.md) | [Install and hand over a Windows workstation](deployment-and-handover.md) |
| Host a new site | [Install and operate a hosted site](server-operations.md) | Existing websites, DNS, access policy and TLS |
| Upgrade an existing site | [Managed-site upgrade](ONLINE-UPGRADE.md) | Matching backend and web build, idle service and verified backup |
| Check a release | [Development and regression testing](development-and-regression.md) | Exact candidate commit, full Windows scope and Linux result |

## Follow a parcel

Start with one synthetic order. Pass the order and case identifiers between roles and check the receipt before moving to the next step.

- [Five role workstations](role-workstations.md)
- [Order center and simulated trade](order-center-and-simulation.md)
- [Hand over a parcel from shipping to returns](end-to-end-handover.md)
- [Order evidence and after-sales cases](order-evidence.md)
- [Appeal packages and controlled delivery](appeal-packages.md)
- [Review interrupted work and disputed quantities](system-review-and-retesting.md)

## Review images and evaluate recognition

- [Cloud recognition and human review](cloud-recognition-and-review.md)
- [Sample library and client access](sample-library-and-client.md)
- [Validate cloud recognition](cloud-recognition-validation.md)
- [Assisted return review](phase-2-integration.md)
- [Image labels, shadow evaluation and upgrades](phase-3-integration.md)

## Configure and test the stations

- [Configure a pilot layout](pilot-configuration.md)
- [Integrate scanner frames, scales and camera streams](device-integration-and-recording.md)
- [Single-station hardware rehearsal](single-station-hardware.md)
- [Station service and original media](original-media-and-station-service.md)
- [Paired stations and device capacity](paired-stations-and-hardware.md)
- [Network stations and the Windows hub](networking-and-hub-deployment.md)
- [Monitor multiple stations and transfer work](multi-station-monitoring.md)
- [Sustained operation and offline recovery](continuity-and-offline-recovery.md)

## Run a shift

- [Rehearse a limited pilot batch](pilot-rehearsal.md)
- [Pilot batches and shift control](H08-pilot-and-shifts.md)
- [First-shift duty and cross-role handoffs](first-shift-and-handoffs.md)
- [Warehouse trial and quality review](warehouse-pilot-and-quality.md)
- [Offline handover checker](handover-checklist.html) · [简体中文](handover-checklist.zh-CN.html)
- [On-call response](../ops/oncall.md) and [field release criteria](../ops/release.md)

## Protect and recover records

Use the procedure for the store that owns the data. Keep incomplete transfers as well as completed receipts when planning a backup.

- [Local data storage and recovery](data-storage-and-recovery.md)
- [Reconcile individual objects in recovery](H06-reconciliation-and-isolated-recovery.md)
- [Windows hub service and disaster recovery](hub-and-disaster-recovery.md)
- [Pause services, switch versions and roll back](H07-service-shutdown-and-rollback.md)
- [Isolate failed components and recover safely](H09-fault-isolation-and-recovery.md)
- [Restore a pre-withdrawal backup in isolation](../ops/recover.md)

## Trace an integration

- [API and data contracts](api-and-data-contracts.md)
- [Station integration and return intake](D07-D12-integration.md)
- [Sealing, upload and verified receipts](D13-D18-integration.md)
- [Retention, binding and case review](D19-D24-integration.md)
- [Concurrent review, exports and recovery](D25-D30-integration.md)
- [Test original media from capture to receipt](end-to-end-testing.md)

## Acceptance archive

Each record describes the scope and conditions of a specific version. Use the [current workflow](../.github/workflows/acceptance.yml) for a new release decision. Physical warehouse trials and paid recognition checks require their own evidence.

[1.2.0](acceptance/1.2.0/README.zh-CN.md) · [1.3.0](acceptance/1.3.0/README.zh-CN.md) · [1.4.0](acceptance/1.4.0/README.zh-CN.md) · [1.5.0](acceptance/1.5.0/README.zh-CN.md) · [1.6.0](acceptance/1.6.0/README.zh-CN.md) · [1.7.0](acceptance/1.7.0/README.zh-CN.md) · [1.8.0](acceptance/1.8.0/README.zh-CN.md) · [1.9.0](acceptance/1.9.0/README.md)

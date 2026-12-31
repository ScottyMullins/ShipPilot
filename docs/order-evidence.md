# Order evidence and after-sales cases

[Engineering guides](README.md) · [简体中文](order-evidence.zh-CN.md)

Pass the order and case identifiers between operators. Several claims can share shipment material on one order. Each claim owns its own return, attachments, review and approval. A refund-only case must never inherit another claim's return footage.

## Assemble a case

1. Shipping records and seals the simulated shipment. After receiving the station receipt, archive the material on the order. If the page still says pending, verify the receipt before assigning another capture ID.
2. After-sales opens the claim. Returns selects that claim, records the exterior, unpacking and component weights, then archives the return receipt. Compare goods, packaging, ice packs and other contents separately.
3. After-sales adds the source and explanation for any supplementary image. Risk review requests a retake for unreadable evidence or records a reasoned opinion.
4. After-sales requests the package. A different authorized supervisor checks the originals, material versions and review before approving generation. Keep the ZIP digest and public-key fingerprint available through an independent trusted channel.

## Check a downloaded package

Run this in PowerShell from the prepared repository root. Use the values received from the supervisor.

```powershell
$package = Read-Host "Full path to the ZIP"
$pin = Read-Host "Trusted public-key fingerprint"
$expected = Read-Host "Expected ZIP SHA-256"
.\.venv\Scripts\python.exe -B -m tools.check_dossier $package --fingerprint $pin --sha256 $expected
```

Require exit code zero and verify `source`, `oid` and `cid` before opening `review.html`. Compare `case.json` and the shipping, return and claim directories against `manifest.json` and `proof.json`. Offline verification establishes consistency of the supplied files and signature. It cannot establish the physical condition or report a later revocation.

If a new attachment or withdrawal invalidates approval, repeat the review. Control copies already downloaded separately. Rehearse the workflow with `.\verify-dossier.cmd`.

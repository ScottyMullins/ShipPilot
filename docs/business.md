# Business orders and original evidence · 2.4.0

[简体中文](business.zh-CN.md) · [ShipPilot](../README.md)

Sign in to the managed Windows or web workstation. Select **Practice → Business** and check the Business badge, account and warehouse before recording anything. The 2.4.0 Android and iOS apps also offer **Business orders · Open in browser**. Check the browser account separately. The app passes no account or session to the browser. Sign out of both on shared devices.

## Open a site deliberately

Business access starts closed. A supervisor opens **Access**, checks **Enable business operations**, chooses named staff, keeps their own account selected and saves. Include an after-sales operator and a different approving supervisor. Existing role restrictions still apply. Changes to a person's account revision require renewed access. Keep a second authorized supervisor for continuity.

Only the authorized site may handle customer material. Use generated data on trial installations. The business desk uses a separate schema on the same database and backup system. Practice data stays separate. Originals stay on the site or in its configured storage. From 2.7.0, [supervised inspection](business-inspection.md) can send approved JPEG previews to the cloud provider. Sharing starts off. Closing access retains the records. Treat database backups as sensitive.

## Record the order

After-sales staff or supervisors can **Create order** for a single product. For several products or orders, use **Import orders** and download the CSV template. Acceptable inputs are UTF-8 CSV with optional BOM and a single visible XLSX worksheet, up to 4 MiB and 5,000 product rows. Use plain values without merged cells, formulas, hidden rows, macros or external links. Legacy XLS is unsupported.

```csv
order_no,sku,product,quantity,unit_g,unit_price,currency,tracking_no,carrier
00012,AX2,Paper,2,210,3.90,USD,000000217,Parcel
```

Keep IDs as text before editing. An editor that has already stripped zeros cannot recover them. Use one SKU per row, whole positive quantities and grams, a nonnegative decimal price and the warehouse's supported currency codes. JPY and KRW require whole amounts. The last two columns are optional. The currency and shipping details must agree within each order.

Check the row errors, order totals and digest. **Confirm entire batch** rechecks the same content. Any conflict blocks the entire batch. A supervisor can cancel an untouched import from **Source and batch** with a reason. This preserves IDs and history. Once work begins, do not reuse the ID. Search for the order and verify the latest revision before correcting a mistake.

## Seal, review and export

1. Shipping records gross weight, packaging and other deductions in whole grams. The example above has an expected contents weight of 420 g. A gross weight of 470 g less 50 g of packaging gives 420 g. Use **Save weight** and check the recorded net value.
2. Select an authorized original. JPEG and PNG are limited to 16 MiB and 24 megapixels. MP4 and MOV are limited to 128 MiB and 15 minutes, with one supported video stream. A record holds up to 32 originals totaling 256 MiB. Check the actual preview or download before sealing. Files are retained byte for byte, including embedded metadata. For an incorrect upload, ask a supervisor to select **Exclude original** and record why before sealing. The excluded original and audit record are retained outside the evidence package.
3. **Seal record** requires a positive net weight and an original. A shipment can proceed directly to review. For a return, after-sales staff open a unique return ID on the shipped order. Receiving staff select that ID, enter the return weight, add its own originals and seal it. Each return includes only the common shipment and its own intake.
4. Risk review records the findings. After-sales staff request archival. A different supervisor approves or sends the record back. Supervisors can verify and download the ZIP. Withdrawal blocks future downloads of that archive. Previously downloaded copies remain in circulation.

If interrupted, check the receipt before trying another write. For a paused upload, choose the identical file within 24 hours under the same account, order, return and revision. A changed record needs a fresh review. If the browser cannot play the codec, use an approved local viewer on the verified original.

## Check a package independently

Obtain the signing key fingerprint and ZIP SHA-256 from the supervisor over a trusted channel. With Python 3.12 and the [locked dependencies](../requirements.lock) installed, run this from the repository root. Replace the three arguments with the actual file and expected values.

```powershell
python -m tools.check_business evidence.zip --fingerprint $fingerprint --sha256 $zipDigest
```

A successful check prints the order, return ID (empty for shipment only), revision, file count and manifest digest. It checks the ZIP, signed manifest, inventory and original bytes without extracting files. Compare the result with the approved record. Quarantine any failed package. Integrity verifies what the site signed. It does not attest to a physical scale, capture time, parcel contents or the current withdrawal status.

## Operations

Use a private backup before upgrading. Preserve the database, account store and signing material together. Verify a restore in isolation before admitting customer records. Downgrading after business writes requires a compatible restore and reconciliation of later events. Never open a newer store with an older application or restore a backup over active work.

On a prepared Windows development checkout run `python -m tools.verify_business --reports artifacts/business-local` in a fresh output directory. The test uses temporary accounts, synthetic files, PostgreSQL and loopback HTTPS. The inventory is [versioned](../tests/baseline/v2.4.0.json).

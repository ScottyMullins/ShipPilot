# Review a shipment or return with AI

[简体中文](business-inspection.zh-CN.md) · [Business orders](business.md) · [Server operations](server-operations.md)

**2.7.0 · Off by default.** On a managed site, open **Business → AI review desk**. Use the Windows workstation or the web console. The mobile apps open Business in the system browser, which requires its own session. Keep using manual review whenever a photo cannot be shared.

## Before sharing an image

The business access owner selects named staff, including a supervisor and a separate risk reviewer. On an enterprise site the custodian controls activation. Verify the site's provider terms, permitted data, billing schedule and backup before enabling checks. Use only synthetic material in a trial.

The site operator configures the existing cloud credentials and call limit on the host. The client offers no endpoint or model selector. Every request uses **6.3 Astra** (`gpt-6.3-astra`) with `reasoning_effort=xhigh`. A different model or effort in the reply invalidates it. If the provider omits the effort, the result says it was unconfirmed.

1. In **AI review desk**, set the daily stop point and enable checks for this roster. After a roster change, check access and enable again. Saving a new policy invalidates earlier approvals.
2. Open an order and choose the shipment or the specific return. Under **Visual inspection**, select up to four photos or video frames. For a return, include a view from each side. The three-view shortcut samples near 10%, 50% and 90% of a clip. Use milliseconds for a precise position and check the actual decoded time.
3. Set the crop and up to 12 masks per view in percentages of the upright source. Left and top start at zero. Width and height of the crop must each be at least 10%. For a label in the top right quarter, mask `50, 0, 50, 50`. Choose **Preview on this server**.
4. Inspect every JPEG. Cover faces, addresses, labels, screens and identifying text. A barcode match blocks the preview. The scan cannot guarantee privacy. Change the crop or masks and preview again if necessary. Confirm privacy and the charge separately, then send within ten minutes.

The server checks original digests, removes metadata, masks pixels before resizing and recreates the approved JPEGs before dispatch. Each view is at most 1 MiB and 1,280 pixels on its longest side. Only these images and fixed instructions go to the model. Order fields, staff notes, file names, original files and weights stay local. A held, expired or changed record cannot use the earlier approval.

## Read and verify the result

A different authorized risk reviewer opens the task, selects **Check submitted views** and compares the images with the order. Record agreement, disagreement or a request for more evidence, with a short reason free of personal details. Reopen the views after ten minutes. The receipt applies to that reviewer and that task. The review leaves the case, originals, archive decision and payment untouched.

The server compares the order with the shipment, then the shipment with the return. It uses clear, high-confidence observations and never adds counts across views. Unrecognized catalog names, ambiguous goods, incomplete views and missing weights require human checks. Categories are a fixed vocabulary, without SKU or authenticity verification.

| Local priority signal | Points, counted once per signal |
| --- | ---: |
| Category differs | 40 |
| Quantity differs | 25 |
| Views disagree | 20 |
| Visible damage or unusual surface | 20 |
| Torn or wet packaging | 15 |
| Net weight differs by more than both 50 g and 5% of the reference | 15 |

Priority is capped at 100. A score of 50 or more is high. Any gap, difference or lower positive score prompts a check. With no usable view the score stays blank. A priority score estimates neither fraud probability nor liability. For example, two clear shipment photos showing the same two items still count as two. A return showing one item adds 25 points once. A person must resolve the difference.

## Control charges and recover safely

The supervisor sees site calls today, monthly business calls, tokens, failures, estimates and reserved charges. Other site traffic also consumes the daily allowance. The lower of the supervisor and site limits applies. Daily and monthly warnings begin at 80%. The monthly cap requires configured prices, currency, per-call reserve and billing calendar. Without prices only the call count is limited. Unknown usage may retain a reservation. Reconcile against the provider statement.

| State | Next action |
| --- | --- |
| Queued | Cancel before dispatch if necessary. A site queues up to eight active requests and sends one at a time. |
| Sending or lost connection | Refresh and check the receipt and task history. Sending cannot be recalled. |
| Rate limit, timeout or interrupted | Check usage first. Wait for service recovery, then generate a fresh preview and approve again if needed. There is no automatic paid retry. |
| Withheld or historical | Reopen the current revision. Review changes to the order, retention and access before using new evidence. |
| Blocked spending or stopped worker | Resolve the alert with the site operator. Continue manually. A restart marks unfinished work interrupted. |

The first policy creates three tables in `ship_inspection`. Policy revisions, task permissions, image hashes, events and reviews travel with business snapshots. Keep the separate usage ledger across restoration to avoid losing charges. Preserve the pre-upgrade backup, accounts, originals and billing records. Test recovery in isolation before switching versions. Do not open a newer store with an older binary.

## Verify this build

In PowerShell at the root of a [prepared Windows checkout](../README.md#run-from-source), choose a fresh reports directory.

```powershell
.\.venv\Scripts\python.exe -B -m tools.verify_inspection --reports artifacts/inspection-local
```

Check `result.json` against the [test inventory](../tests/baseline/v2.7.0.json). The gate uses generated images, a local provider double, a temporary database and loopback HTTPS. It verifies message handling, access, review, recovery and billing logic. Paid traffic, field accuracy, hardware, live stores and long-duration stability require separate evidence.

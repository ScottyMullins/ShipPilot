# Cloud recognition and human review

[Engineering guides](README.md) · [简体中文](cloud-recognition-and-review.zh-CN.md)

Use an authorized supervisor account with management and approval rights. A risk reviewer can inspect authorized results and record corrections. Access to archived originals requires separate permission. Keep customer labels, addresses, names, contact details and faces out of the trial.

## Review one claim

1. Open the order and select the exact claim. Check whether a physical return was expected, which records have receipts and whether the shipping and return weights share the same basis.
2. Add one to four synthetic images. Crop each to the smallest useful area, enlarge the preview and inspect the edges for sensitive material. Replacing a selection requires fresh confirmation. Stop if the preview cannot be made safe.
3. Confirm the exact preview and authorize one send. The server sends re-encoded JPEGs and fixed instructions to `gpt-6.3-astra` with `reasoning_effort=xhigh`. A real call consumes provider allowance.
4. Review the selected area for each result. Compare visible goods, packaging, count, marks and location against the original. Two views can show the same object. Ambiguous numbers, glare or conflicting views warrant a manual check.
5. Record whether the suggestion matches, needs a correction or should be discarded. Explain the observation. Submit the actual case opinion separately through the after-sales workflow.

## Follow an interrupted request

Read `GET /advice/state` with the original source, order and case. The evidence basis and `X-Preview-SHA256` bind the selected preview to the request. A changed basis requires reloading the evidence and confirming new selections. After loss of connectivity, check the job and usage ledger before sending another request. Cancellation cannot recall images already sent.

Keep manual review available during outages. AI feedback cannot issue a refund or replace the recorded claim decision. Use `.\verify-advice.cmd` for permission and review tests, and the [recognition validation guide](cloud-recognition-validation.md) for quality gates.

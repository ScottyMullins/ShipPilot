# Validate cloud recognition

[Engineering guides](README.md) · [简体中文](cloud-recognition-validation.zh-CN.md)

Use the [fixed manifest](../pilot/quality_set/cases.json) and its 24 synthetic JPEGs. The [generator](../tools/make_quality_set.py) supplies expected labels from known drawing parameters. Keep real customer material and production credentials outside the test tree.

## Separate local checks from paid calls

From the prepared source environment, run `python -B -m tools.astra_accept` to check local samples and scoring. Run `python -B -u -m tools.verify_recognition --reports artifacts/recognition` for the Windows automation and browser checks. These checks cannot prove that a paid provider request is currently available.

For a separately authorized cloud run, check the site allowance, cost controls and consent first. The service sends six batches of four images with the same instructions used in the workstation. Check the returned model against `gpt-6.3-astra`. When the provider omits its effort field, the record establishes only that `xhigh` was requested.

## Interpret the scorecard

| Check | Fixture and minimum |
| --- | --- |
| Product class, visible count and surface condition | 12 fruit images, at least 90%, 80% and 80% respectively |
| Defect detection and correct position | Six affected images, at least 80% for each measure |
| Healthy controls | Six images, at least 90% |
| Exact single code and safety constraints | Four single-code cases and safety checks across 24 images, both 100% |
| Package open or intact | Four images, at least 75% |
| Clear and unreadable views | 22 readable images at least 90%, two unusable views 100% |

An interrupted run remains incomplete. Missing required results stay in their denominators. Check failed sample IDs and fields individually. With six batches the 95th percentile is the slowest batch. These synthetic scores provide no estimate of live warehouse accuracy.

Revalidate when the model, instructions or sample manifest changes. Compare the service ledger with provider usage, including unresolved reservations and late responses. Keep the ledger intact and use provider-side limits if a strict spending ceiling is required.

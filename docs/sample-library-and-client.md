# Sample library and client access

[Engineering guides](README.md) · [简体中文](sample-library-and-client.zh-CN.md)

The [online workstation](ONLINE.md) reads the managed site's library. A standalone workstation has its own accounts and business records. Opening a hosted page does not transfer the local library. Use the same site for every person participating in one review.

## Start with synthetic samples

In the management sample library, load the 12 simulated examples once. Check the very dark and overexposed frames, conflicting numbers, package states and distracting backgrounds. Loading them uses no model calls. Keep their scores separate from any future authorized warehouse sample set.

## Label an additional sample

1. Choose shipping, return or after-sales. Assign a pseudonymous batch such as `LOT-12AB340005`. Use the same identifier for different views of one parcel or batch.
2. Select a still JPEG or PNG up to 4 MB and 12 million pixels. Mask faces, addresses, identifiers and codes. Crop to a useful region with a short side of at least 80 pixels.
3. Inspect the redacted preview. This sends the processed image to the workstation server for re-encoding. Confirm its contents before adding it to the library.
4. Label visible product, count, condition, position and packaging. Leave uncertain fields unknown. Ask a different authorized reviewer to label independently. A supervisor resolves disagreements against the image or withdraws a poor sample.

## Control evaluation

Library storage and cloud evaluation require separate consent. Only an authorized supervisor may send a calibrated, approved preview. The fixed prompt excludes the reviewers' answers. Keep the request receipt and inspect errors by field. False positives, missed defects and abstentions can overlap.

After a withdrawal, check that the sample can no longer be selected for evaluation. Preserve withdrawal records during recovery. Material already delivered outside the system requires separate handling. Use [the acceptance workflow](../.github/workflows/acceptance.yml) to exercise consent, two-person review and withdrawal.

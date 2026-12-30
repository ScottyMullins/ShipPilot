# Image labels, shadow evaluation and upgrades

[Engineering guides](README.md) · [简体中文](phase-3-integration.zh-CN.md)

Use the [Phase 3 contracts](../contracts/phase3.json) and an isolated lab. From the prepared Windows environment, `.\.venv\Scripts\python.exe -m phase3 --open` starts a temporary service. Create a simulated return to follow through the label and evaluation steps. Keep this lab on the local computer.

## Review a label

1. Check the image digest, source version, permission and current label revision. In the preview, select only the visible feature. Distinguish a suspected spot, bruise, tear, foreign object and natural texture. Mark unclear frames unreadable.
2. Undo preview padding, scale, crop and rotation. Store a nonempty, in-bounds half-open box `[x1,y1,x2,y2]` measured from the top left of the upright source.
3. Save the reason in `p3_label_edit`. Check `p3_label_hints` to determine whether the reviewer saw a suggestion. Only a confirmed, reviewed negative should yield an empty label file.

## Evaluate without influencing a case

Group images connected by order, parcel, video, batch, digest or near-duplicate identity. A group crossing the training and evaluation boundary must not appear on both sides. Check the pinned source revisions and consent again before export. Withdrawal blocks subsequent downloads of the affected snapshot. Account separately for any copies already delivered.

Compare candidate output in `p3_shadow_pair` with reviewed labels in `p3_shadow_label`. Keep shadow evaluation separate from customer decisions. For upgrades, verify the reader cursor and projection against the original queue. In a recovery drill, replay the newer hold and revocation ledger and check receipts, exports and audit anchors. A matching row count alone cannot establish that each parcel still points to the right object.

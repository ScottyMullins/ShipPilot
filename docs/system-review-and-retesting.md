# Review interrupted work and disputed quantities

[Engineering guides](README.md) · [简体中文](system-review-and-retesting.zh-CN.md)

Use independent test accounts and synthetic cases. Record the original request ID, order, claim type and amount before simulating a lost response. Check both the visible result and the business effect.

## Recover a submission

In the same signed-in page, look up the original after-sales request. Compare any matching case with the submitted contents. If the operation must be repeated, keep the original payload and idempotency key. After a reload or sign-out, search the order and claims before creating anything new. Escalate an ambiguous match to the supervisor.

## Reconcile a refund receipt

Create a three-unit order with two claims for one unit each. For the first claim, supply a simulated refund receipt without a confirmed order-line allocation. That unit remains committed while allocation is pending. Cancelling it prematurely would make too many units available.

1. Risk review records the receipt reference, type, original business time, order line, quantity and basis.
2. An independent supervisor checks the allocation and confirms it. A handoff changes the responsible person while the original deadline remains in force.
3. Finalize against the original receipt. Check one fulfilled unit, one reserved by the second claim and one still available. Investigate `ALLOCATION_PENDING` or `ALLOCATION_CONFLICT` before attempting closure again.

For a recovery approval interrupted by a storage error, reload the request and protection state before retrying. Verify that recording an error cannot commit the failed action. Rehearse with `.\verify-readiness.cmd --suite readiness --ui --reports artifacts\preflight-new` in a fresh report directory.

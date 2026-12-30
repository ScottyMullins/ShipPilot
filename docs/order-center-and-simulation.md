# Order center and simulated trade

[Engineering guides](README.md) · [简体中文](order-center-and-simulation.zh-CN.md)

Use synthetic data and an isolated warehouse. Complete [account setup](authentication-and-roles.md), then have a supervisor generate the demo history. The five roles use the same order identifiers. The simulator exercises workflow changes without moving funds or changing external inventory.

## Rehearse a short-weight return

1. After-sales creates an order with one `SKU-001` and one `SKU-051`. In the sample catalog these total 5,000 g. Copy the order number returned by the service.
2. Shipping confirms dispatch and simulated receipt. After-sales opens a short-weight claim within the remaining order allowance. Retain the case number separately.
3. Returns records 4,200 g gross, 200 g packaging and 10 g of other material. Verify the calculated net weight of 3,990 g.
4. Risk review compares the 1,010 g difference with the item condition, shipment and batch. Record the reason for the assessment. Sign in again to verify the review persisted.
5. Management checks the account and time in the order history. When a capture has started, finish it through [order evidence](order-evidence.md) so the receipt is archived.

## Diagnose retries

Read `GET /orders/list` and `GET /orders/detail` using the correct source, `SIM` or `DESK`. A write to `POST /orders/actions` includes a command identifier and an idempotency key. Preserve both for a retry of the same request. A changed payload or stale revision can return 409. Reload the order and reconcile the intervening action before submitting a new command.

Amounts use integer minor units and weights use integer grams. Check the [API cases](../tests/trade_center.py) and [browser flow](../tests/trade-ui.cjs) with `.\verify-orders.cmd`.

# Five role workstations

[Engineering guides](README.md) · [简体中文](role-workstations.zh-CN.md)

Use separate [named accounts](authentication-and-roles.md) for a handoff rehearsal. The isolated engineering entry, `.\start.cmd --engineering`, also allows role switching for debugging. Its simulated identities and temporary records are unsuitable for proving separation of duties.

## Track one parcel

| Role | Action | Leave for the next operator |
| --- | --- | --- |
| Shipping | Verify the order, start capture at ST-03, lock the weight and seal the parcel | Shipment identifier, receipt and recorded gaps |
| After-sales | Open the matching order and record a claim | Order and case identifiers, quantity, requested remedy and missing items |
| Returns | Match the return at RC-02, film opening and record each component | Intake identifier, separate weights, inspection and sealed receipt |
| Risk review | Compare the seal, goods and weighing basis in both directions | A reasoned opinion or a specific request for more evidence |
| Management | Check assignment, unresolved exceptions and second-person approval | Decision, responsible operator and follow-up deadline |

## Check a stalled handoff

Open the same case under the receiving account. A missing case can indicate the wrong store, a pending assignment or a stale view. Read `GET /workbench/cases/{rid}` and `GET /workbench/handoffs` under that role. Compare the evidence and assignment records before repeating a command.

The lab handoff store uses `slip` and `command` to track movement and suppress duplicate submissions. An internal handoff does not establish that an outside platform received any material. Follow the [case evidence procedure](order-evidence.md) to confirm receipt and export separately.

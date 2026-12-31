# Account setup and permissions

[Engineering guides](README.md) · [简体中文](authentication-and-roles.zh-CN.md)

On a new local installation, use the one-time setup code from the launch window to create the first account administrator. On an existing hosted site, ask the site's account administrator for an individual account. Never share an initialization code or temporary password in a ticket.

## Staff a shift

1. Create a supervisor before accepting unassigned returns. An additional independent supervisor can cover handoffs and approvals. Arrange another account administrator for recovery.
2. Assign each operator the minimum required role. Document a reason, set an expiry for temporary staff and require the operator to replace the temporary password on first sign-in.
3. Sign out before changing operators on the same computer. Test simultaneous users with separate browser profiles. Tabs in one profile can share the same session.

| Role | Boundary to test |
| --- | --- |
| ADMIN | Maintains accounts, roles, security records and recovery. This role is separate from parcel operations. |
| PACKER and RECEIVER | Exercise shipping and intake at their respective authorized stations. Check that another operator cannot take over a recording silently. |
| SERVICE and RISK | Handle claims and review. Grant ORIGINALS only alongside an eligible role and for the required purpose. |
| APPEAL and supervision | Separate preparation, approval and access to the resulting material. Use another authorized person for approval. |

## Verify enforcement

Open a synthetic case with each account. Check both visible controls and the server response for disallowed actions. A prohibited API write must fail even if the operator saved an old page. Disable a test account, verify the session loses access and check the security record. Have the supervisor reassign unfinished work without deleting the earlier operator's contribution.

Keep the [business backup](data-storage-and-recovery.md) and account recovery procedures available to administrators. Shared browser downloads need their own access and retention controls.

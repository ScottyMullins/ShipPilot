# API and data contracts

[Engineering guides](README.md) · [简体中文](api-and-data-contracts.zh-CN.md)

Use the D01–D06 integration lab to verify the first order import before attaching a station. The local browser uses same-origin requests. The [test fixtures](../tests/conftest.py) create the isolated database and short-lived principals used below.

## Replay the same request

Place this test in the local test tree and run it with pytest in the prepared environment.

```python
def test_import_replay(env, http):
    from lab.replay import Tape

    step = Tape().steps[0]
    headers = env.headers("adapter", "example-01")
    first = http.post(step["path"], json=step["body"], headers=headers)
    assert first.status_code == 200
    assert first.json()["status"] in {"APPLIED", "DUPLICATE"}
    repeated = http.post(step["path"], json=step["body"], headers=headers)
    assert repeated.json() == first.json()
```

Inspect the [contracts](../contracts) and [unit of work](../core/uow.py) when a replay gives a different result. Preserve the tenant, request identity and payload on a retry. A changed business operation needs a new identity. Within a tenant, import transactions serialize the first order, revision and mapping work. Benchmark a representative workload before sizing a multi-site deployment.

## Separate lab and service identities

The [application factory](../core/app.py) takes settings and dependencies for token verification, certificate-to-tenant mapping, signing and restricted database access. The remote service must receive verified client certificates through a trusted TLS extension. A caller-supplied header cannot establish device identity.

Keep lab clocks, embedded workstations and demo accounts isolated. Check the audit chain and role restrictions after a replay. Continue with [station integration](D07-D12-integration.md) for scanner and scale behavior.

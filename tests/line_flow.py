"""What waits at each stop of the line map, and who may see it."""

from datetime import timedelta

import httpx
import pytest

from core.common import now, utc
from lab.cluster import temporary
from lab.runtime import laboratory
from lab.server import serve
from pilot.identity import protect
from tests.identity_gateway import PASS, check, new_client, provision
from tests.test_service import key, order, push

LINE = "/workbench/line?desk="
OWN = {
    "shipping": {"shipping-capture", "shipping-archive"},
    "returns": {"returns-capture", "returns-inspect", "returns-archive"},
    "service": {"service-docket", "service-appeal"},
    "risk": {"risk-triage", "risk-binding"},
}
ACTORS = {
    "shipping": "picker",
    "returns": "receiver",
    "service": "reviewer",
    "risk": "inspector",
    "manage": "lead",
}


@pytest.fixture(scope="module")
def floor(tmp_path_factory):
    with (
        temporary() as owner,
        laboratory(owner, tmp_path_factory.mktemp("line"), pilot=True) as env,
        serve(env.app) as url,
        httpx.Client(base_url=url, timeout=20, trust_env=False) as h,
    ):
        for n in range(3):
            sale = order(f"line{n}", tracking=f"OUT-20000{n}")
            push(h, env, sale).raise_for_status()
            if n:
                # The second case has no deadline and the first is due within the hour. Both need attention.
                due = utc(now() + timedelta(minutes=40)) if n == 1 else None
                claim(h, env, sale, n, due)
        push(h, env, order("hidden", "SHOP-B"), "adapterB").raise_for_status()
        yield env, h


def claim(h, env, sale, n, due):
    body = dict(
        return_id=f"R-LINE-{n}",
        external_return_no=f"X-LINE-{n}",
        shop_id="SHOP-A",
        platform="DEMO",
        order_id=sale["order_id"],
        kind="RETURN_REFUND",
        event_id=key(),
        occurred_at=sale["occurred_at"],
        deadline_at=due,
        expected_tracking=[f"IN-LINE-{n}"],
        reason_code="SHORT",
        lines=[dict(package_line_id=sale["packages"][0]["lines"][0]["package_line_id"], quantity=1)],
    )
    h.post("/v1/returns", json=body, headers=env.headers("adapter", key())).raise_for_status()


def ask(floor, desk, who=None, expected=200):
    env, h = floor
    station = {"shipping": "ST-03", "returns": "RC-02"}.get(desk)
    r = h.get(LINE + desk, headers=env.headers(who or ACTORS[desk], device=station))
    assert r.status_code == expected, r.text[:300]
    return r.json()


@pytest.mark.parametrize("desk", list(OWN))
def test_a_desk_sees_only_its_own_stops(floor, desk):
    seen = ask(floor, desk)
    assert set(seen["stops"]) == OWN[desk] and seen["simulated"]
    assert all(row["stop"] in OWN[desk] for row in seen["board"])


def test_a_parcel_stands_at_one_stop(floor):
    stops = ask(floor, "manage")["stops"]
    assert stops["shipping-capture"]["count"] == 3
    assert stops["returns-capture"] == {"count": 2, "late": 2}
    assert stops["returns-inspect"]["count"] == stops["risk-triage"]["count"] == 0


def test_the_nearest_deadline_comes_first(floor):
    board = [r for r in ask(floor, "returns")["board"] if r["stop"] == "returns-capture"]
    assert [r["ref"] for r in board] == ["R-LINE-1", "R-LINE-2"]
    assert board[0]["due"] and board[1]["due"] is None and all(r["late"] for r in board)


def test_a_supervisor_sees_the_whole_line_but_no_other_shop(floor):
    seen = ask(floor, "manage")
    assert set().union(*OWN.values()) | {"manage-control", "manage-stations"} == set(seen["stops"])
    assert "hidden" not in str(seen) and "SHOP-B" not in str(seen)


@pytest.mark.parametrize(
    ("desk", "who"),
    [("manage", "picker"), ("risk", "receiver"), ("service", "picker"), ("shipping", "receiver")],
)
def test_other_roles_are_turned_away(floor, desk, who):
    ask(floor, desk, who, 403)


def test_unknown_desk_is_refused(floor):
    ask(floor, "yard", "lead", 422)


@pytest.fixture(scope="module")
def gate(tmp_path_factory):
    with (
        temporary() as owner,
        laboratory(owner, tmp_path_factory.mktemp("line-gate"), pilot=True) as env,
    ):
        accounts = protect(env, tmp_path_factory.mktemp("line-gate-db") / "accounts.sqlite3")
        with serve(env.app) as url, new_client(url) as admin:
            check(
                admin.post(
                    "/identity/setup",
                    json=dict(code=accounts.bootstrap, username="boss", display="管理员", password=PASS),
                )
            )
            admin.headers["x-user"] = "boss"
            people = {}
            for name, roles in (("packer1", ["PACKER"]), ("risk1", ["RISK"]), ("chief1", ["SUPERVISOR"])):
                people[name] = provision(admin, url, name, roles)
            yield env, people
            for client in people.values():
                client.close()


@pytest.mark.parametrize(
    ("name", "desk", "status"),
    [
        ("packer1", "shipping", 200),
        ("packer1", "manage", 403),
        ("risk1", "risk", 200),
        ("risk1", "returns", 403),
        ("chief1", "manage", 200),
        ("chief1", "shipping", 403),
    ],
)
def test_signed_in_people_get_their_own_desk(gate, name, desk, status):
    assert gate[1][name].get(LINE + desk).status_code == status


def test_claims_need_the_right_to_approve(gate):
    assert "risk-binding" not in check(gate[1]["risk1"].get(LINE + "risk"))["stops"]
    assert "risk-binding" in check(gate[1]["chief1"].get(LINE + "manage"))["stops"]


def test_reading_the_map_changes_nothing(gate):
    env, people = gate
    assert people["chief1"].post(LINE + "manage", json={}).status_code in (403, 405, 422)
    before = check(people["chief1"].get(LINE + "manage"))["stops"]
    assert before == check(people["chief1"].get(LINE + "manage"))["stops"]

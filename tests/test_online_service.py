"""Hosted entry checks. Nothing in this module opens a network connection."""

from types import SimpleNamespace

import pytest

from core.common import Problem
from pilot import advice_api, advice_model


def submit(*, mode="CLOUD", rights=("manage", "approve"), consent=True, **fields):
    repo = SimpleNamespace(site=object(), meter=None)
    request = dict(mode=mode, confirm=consent, **fields)
    advice_api.start_job(None, repo, None, [], set(rights), request)


@pytest.mark.parametrize("rights", [("risk",), ("manage",), ("approve",), ()])
def test_cloud_action_requires_both_permissions(rights):
    with pytest.raises(Problem, match="AI_DENIED"):
        submit(rights=rights)


@pytest.mark.parametrize("rights", [("manage", "approve"), ("risk",)])
def test_no_demo_jobs_on_a_shared_server(rights):
    with pytest.raises(Problem, match="AI_ONLINE_ONLY"):
        submit(mode="DEMO", consent=False, rights=rights)


def test_confirm_each_send():
    with pytest.raises(Problem, match="AI_CONSENT"):
        submit(consent=False)


def test_unavailable_model_means_manual_review(monkeypatch):
    monkeypatch.setattr(advice_model, "_CREDENTIALS", None)
    with pytest.raises(Problem, match="AI_DISABLED"):
        submit()


@pytest.mark.parametrize("mode", ["OFFLINE", "other", "cloud", "AUTO", ""])
def test_no_other_online_recognizer(mode):
    with pytest.raises(Problem, match="AI_FIELDS"):
        submit(mode=mode)

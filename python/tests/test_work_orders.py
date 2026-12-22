"""Offline tests for work orders and note attachments (SDK + CLI)."""
from __future__ import annotations

import json

import httpx
import pytest
import respx

from mechbase import Mechbase, ValidationError
from mechbase.cli import main

BASE = "https://example.test"
I = f"{BASE}/api/installations/7"
FINDING = {"uuid": "f-1", "status": "closed", "fault_type": "bpfo", "fault_type_display": "Outer race",
           "severity": "major", "created_at": "2026-12-01T08:00:00Z", "work_order_number": 12}
WO = {"uuid": "w-1", "number": 12, "comment_id": 301, "title": "Bearing noise", "body": "<div>Bearing noise</div>",
      "body_text": "Bearing noise", "attachments": [{"url": "https://x/a.jpg", "image": True, "name": "a.jpg"}],
      "priority": "urgent", "status": "done", "source": "finding", "asset_id": 5, "asset_external_id": "A-5",
      "asset_name": "Pump 5", "discipline": "mechanical", "finding_uuid": "f-1", "finding": FINDING,
      "item_response_uuid": None, "alarm": {"event_id": 9, "status": "major"}, "outcome": "bearing", "assignee": None,
      "assignee_id": None, "due_on": "2026-12-12", "overdue": True, "under_warranty": True, "supplier": "SKF",
      "done_at": "2026-12-04T10:00:00Z", "verified_at": None, "created_at": "2026-12-01T09:00:00Z",
      "updated_at": "2026-12-04T10:00:00Z", "created_by": "r@x.test",
      "evidence": [{"point_id": 7, "point_name": "DE", "metric": "vel_10hz", "metric_label": "Velocity",
                    "before": {"display": "7.1 mm/s"}, "after": {"display": "1.2 mm/s"}, "verdict": "fixed", "web_url": ""}],
      "cmms": "api", "cmms_ref": "WO-881", "cmms_status": "Closed", "cmms_synced_at": None, "cmms_error": "",
      "allowed_moves": ["verified", "open"], "web_url": "https://x/w/12",
      "events": [{"uuid": "e-1", "kind": "opened", "from_status": "", "to_status": "open", "comment_id": 301,
                  "created_at": "2026-12-01T09:00:00Z", "created_by": "r@x.test", "note": "", "via_cmms": False}]}
MINIMAL = {"uuid": "w-3", "number": 3, "status": "open"}


@pytest.fixture
def inst():
    c = Mechbase(token="tok", base_url=BASE)
    yield c.for_installation(7)
    c.close()


@pytest.fixture
def cli_env(monkeypatch, tmp_path):
    for k, v in {"XDG_CONFIG_HOME": str(tmp_path), "MECHBASE_TOKEN": "tok", "MECHBASE_URL": BASE,
                 "MECHBASE_INSTALLATION": "7"}.items():
        monkeypatch.setenv(k, v)


def sent(route) -> dict:
    return json.loads(route.calls.last.request.content)


@respx.mock
def test_list_follows_pages_and_decodes(inst):
    r = respx.get(f"{I}/work-orders/").mock(side_effect=[
        httpx.Response(200, json={"items": [{**WO, "events": None}], "next_cursor": "c2"}),
        httpx.Response(200, json={"items": [MINIMAL], "next_cursor": None})])
    full, minimal = inst.work_orders.list(status="all", source="finding", since="2026-12-01T00:00:00Z")
    assert dict(r.calls[0].request.url.params) == {"status": "all", "source": "finding",
                                                   "since": "2026-12-01T00:00:00Z", "limit": "50"}
    assert r.calls[1].request.url.params["cursor"] == "c2"
    assert full.finding.fault_type == "bpfo" and full.finding.work_order_number == 12
    assert full.outcome == "bearing" and full.events is None and full.extra["supplier"] == "SKF"
    assert minimal.priority == "normal" and minimal.evidence == [] and minimal.finding is None


@respx.mock
def test_deleted_feed(inst):
    r = respx.get(f"{I}/work-orders/deleted/").mock(return_value=httpx.Response(200, json={
        "items": [{"uuid": "w-2", "number": 4, "cmms": "api", "cmms_ref": "WO-9"}], "next_cursor": None}))
    assert [d["cmms_ref"] for d in inst.work_orders.iter_deleted(since="2026-12-01T00:00:00Z")] == ["WO-9"]
    assert r.calls.last.request.url.params["since"] == "2026-12-01T00:00:00Z"


@respx.mock
def test_create_tells_opened_from_joined(inst):
    r = respx.post(f"{I}/work-orders/").mock(side_effect=[
        httpx.Response(201, json=WO), httpx.Response(200, json=WO), httpx.Response(422, json={"detail": "no"})])
    wo, created = inst.work_orders.create(5, "<div>x</div>", priority="urgent", due_on="2026-12-12")
    assert created is True and wo.number == 12
    assert sent(r) == {"asset_id": 5, "body": "<div>x</div>", "priority": "urgent", "due_on": "2026-12-12"}
    assert inst.work_orders.create_from_comment(301).created is False
    assert sent(r) == {"comment_id": 301}
    with pytest.raises(ValidationError):
        inst.work_orders.create_from_comment(302)


@respx.mock
def test_update_move_link_delete(inst):
    patch = respx.patch(f"{I}/work-orders/12/").mock(return_value=httpx.Response(200, json=WO))
    status = respx.post(f"{I}/work-orders/12/status/").mock(return_value=httpx.Response(200, json=WO))
    cmms = respx.post(f"{I}/work-orders/12/cmms/").mock(return_value=httpx.Response(200, json=WO))
    delete = respx.delete(f"{I}/work-orders/12/").mock(return_value=httpx.Response(204))
    inst.work_orders.update(12, priority="planned", outcome="sensor")
    assert sent(patch) == {"priority": "planned", "outcome": "sensor"}
    inst.work_orders.update(12, assignee_id=None, due_on=None)
    assert sent(patch) == {"assignee_id": None, "due_on": None}
    inst.work_orders.set_status(12, "done", outcome="bearing")
    assert sent(status) == {"status": "done", "outcome": "bearing"}
    inst.work_orders.link_cmms(12, "WO-881", status="in_progress", status_text="Scheduled")
    assert sent(cmms) == {"ref": "WO-881", "status": "in_progress", "status_text": "Scheduled"}
    assert inst.work_orders.delete(12) is None and delete.called


@respx.mock
def test_attachment_upload(inst):
    r = respx.post(f"{I}/attachments/").mock(return_value=httpx.Response(201, json={"url": "/media/p.png", "name": "p.png"}))
    assert inst.attachments.upload(b"png", uuid="u-1", filename="p.png")["url"] == "/media/p.png"
    body = r.calls.last.request.content
    assert b'filename="p.png"' in body and b"u-1" in body


@respx.mock
def test_cli(cli_env, capsys):
    lst = respx.get(f"{I}/work-orders/").mock(return_value=httpx.Response(200, json={"items": [WO], "next_cursor": None}))
    respx.get(f"{I}/work-orders/12/").mock(return_value=httpx.Response(200, json=WO))
    new = respx.post(f"{I}/work-orders/").mock(side_effect=[httpx.Response(201, json=WO), httpx.Response(200, json=WO)])
    move = respx.post(f"{I}/work-orders/12/status/").mock(return_value=httpx.Response(200, json=WO))

    main(["work-orders", "--priority", "urgent"])
    assert lst.calls.last.request.url.params["status"] == "active"
    out = capsys.readouterr().out
    assert "Pump 5" in out and "2026-12-12 overdue" in out and "WO-881" in out
    main(["work-order", "show", "12"])
    out = capsys.readouterr().out
    assert "7.1 mm/s → 1.2 mm/s (fixed)" in out and "verified, open" in out and "Outer race" in out and "opened open" in out
    main(["work-order", "new", "5", "Noise & heat"])
    assert sent(new) == {"asset_id": 5, "body": "<div>Noise &amp; heat</div>"}
    assert "Opened work order #12" in capsys.readouterr().out
    main(["work-order", "new", "--comment", "301", "--json"])
    assert sent(new) == {"comment_id": 301} and json.loads(capsys.readouterr().out)["created"] is False
    main(["work-order", "move", "12", "done", "--outcome", "bearing"])
    assert sent(move) == {"status": "done", "outcome": "bearing"}
    with pytest.raises(SystemExit):
        main(["work-order", "new", "5"])

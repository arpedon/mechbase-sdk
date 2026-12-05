"""The build API: method, path, body, and decoding of payloads recorded from the server (and of an older one's)."""
from __future__ import annotations

import json
from pathlib import Path

import httpx
import pytest
import respx

from mechbase import Mechbase, MechbaseError, ValidationError

BASE = "https://example.test"
B = f"{BASE}/api/installations/7/build"
REC = json.loads((Path(__file__).parent / "build_payloads.json").read_text())
TASK = "3afaad53-a2b2-42c5-8926-48c5115a6200"


@pytest.fixture
def client():
    c = Mechbase(token="tok", base_url=BASE)
    yield c
    c.close()


@pytest.fixture
def build(client):
    return client.for_installation(7).build


def body(route) -> dict:
    return json.loads(route.calls.last.request.content)


@respx.mock
def test_projects_and_schedule_decode_the_new_fields(build):
    respx.get(f"{B}/projects").mock(return_value=httpx.Response(200, json=REC["projects"]))
    [p] = build.projects()
    assert (p.number, p.name, p.closed_on, p.running) == (1, "Fibre network", None, True)

    route = respx.get(f"{B}/schedule").mock(return_value=httpx.Response(200, json=REC["schedule"]))
    s = build.schedule(project=1)
    assert route.calls.last.request.url.params["project"] == "1"
    assert s.project == {"number": 1, "name": "Fibre network", "running": True}
    assert (s.working_days, s.holidays, s.trades) == ("1111110", ["2026-10-28"], ["Plumber", "Electrician"])
    rows = {t.wbs: t for t in s.tasks}
    assert rows["1"].kind == "phase" and rows["1"].tone is None
    assert (rows["1.1"].tone, rows["1.1"].actual_start, rows["1.1"].on_site, rows["1.1"].quantity) == (
        0, "2026-10-06", "now", "6")
    assert rows["1.3"].links == [{"predecessor_uuid": "cb4f521a-7fd9-46f9-8ceb-24cb07cfd31b", "kind": "FS",
                                  "lag_days": 0}]
    assert "slack_days" in rows["1.1"].extra
    build.schedule()
    assert "project" not in route.calls.last.request.url.params


@respx.mock
def test_an_older_servers_schedule_and_me_still_decode(client, build):
    respx.get(f"{B}/schedule").mock(return_value=httpx.Response(200, json=REC["schedule_old"]))
    s = build.schedule()
    assert (s.project, s.working_days, s.trades) == (None, "1111110", [])
    assert s.tasks[0].links == [] and s.tasks[0].on_site is None

    me = respx.get(f"{BASE}/api/me/").mock(return_value=httpx.Response(200, json=REC["me_old"]))
    old = client.me().installations[0]
    assert (old.monitoring, old.projects) == (True, [])
    me.mock(return_value=httpx.Response(200, json=REC["me"]))
    new = client.me().installations[0]
    assert (new.monitoring, new.projects) == (False, [{"number": 1, "name": "Fibre network", "running": True}])
    assert "projects" not in new.extra


@respx.mock
def test_update_task_sends_only_the_fields_given(build):
    route = respx.patch(f"{B}/tasks/{TASK}").mock(return_value=httpx.Response(200, json=REC["change"]))
    change = build.update_task(TASK, days=2, notes="x", deadline=None)
    assert body(route) == {"days": 2, "notes": "x", "deadline": None}
    assert change.task_uuid == TASK and change.undo["label"] == "1.4 Panel changed."
    assert len(change.schedule.tasks) == 5
    build.update_task(TASK, end="2026-10-20", project=2)
    assert body(route) == {"end": "2026-10-20"}
    assert route.calls.last.request.url.params["project"] == "2"


@respx.mock
def test_the_other_writes_hit_their_paths(build):
    ok = httpx.Response(200, json=REC["change"])
    create = respx.post(f"{B}/tasks").mock(return_value=ok)
    build.create_task("Snag", after_uuid="u1", days=2)
    assert body(create) == {"name": "Snag", "after_uuid": "u1", "kind": "task", "trade": "", "days": 2}

    delete = respx.delete(f"{B}/tasks/{TASK}").mock(return_value=ok)
    build.delete_task(TASK, project=3)
    assert delete.calls.last.request.url.params["project"] == "3"

    move = respx.post(f"{B}/tasks/{TASK}/move").mock(return_value=ok)
    build.move_task(TASK, "indent")
    assert body(move) == {"op": "indent"}

    link = respx.post(f"{B}/tasks/{TASK}/links").mock(return_value=ok)
    build.add_link(TASK, "u2", kind="SS", lag_days=2)
    assert body(link) == {"predecessor_uuid": "u2", "kind": "SS", "lag_days": 2}

    unlink = respx.delete(f"{B}/tasks/{TASK}/links/u2").mock(return_value=ok)
    build.remove_link(TASK, "u2")
    assert unlink.called

    undo = respx.post(f"{B}/undo").mock(return_value=ok)
    build.undo("tok")
    assert body(undo) == {"token": "tok"}


@respx.mock
def test_refusals_carry_the_servers_reason(build):
    respx.post(f"{B}/tasks/{TASK}/links").mock(
        return_value=httpx.Response(422, json={"detail": "1.2 already follows 1.1."}))
    with pytest.raises(ValidationError, match="already follows"):
        build.add_link(TASK, "u1")
    respx.post(f"{B}/undo").mock(return_value=httpx.Response(410, json=REC["undo_410"]))
    with pytest.raises(MechbaseError) as e:
        build.undo("gone")
    assert e.value.status == 410


@respx.mock
def test_progress_photo_and_rooms(build):
    page = respx.get(f"{B}/tasks/{TASK}/progress").mock(return_value=httpx.Response(200, json=REC["progress_page"]))
    got = build.progress(TASK, limit=10)
    assert page.calls.last.request.url.params["limit"] == "10"
    assert got["items"][0].quantity == "1.00" and got["items"][0].zone_uuid and got["total"] == 1

    rec = respx.post(f"{B}/tasks/{TASK}/progress").mock(return_value=httpx.Response(201, json=REC["progress_out"]))
    entry = build.record_progress(TASK, uuid="u1", zone_uuid="u2")
    assert body(rec) == {"uuid": "u1", "zone_uuid": "u2", "note": ""}
    assert entry.note == "East"
    build.record_progress(TASK, quantity=-1)
    assert body(rec) == {"quantity": -1, "note": ""}

    photo = respx.post(f"{B}/progress/u1/photos").mock(return_value=httpx.Response(201, json=REC["photo"]))
    assert build.add_progress_photo("u1", b"\xff\xd8", uuid="u3").name == "p.png"
    assert b'name="uuid"' in photo.calls.last.request.content

    rooms = respx.get(f"{B}/rooms").mock(return_value=httpx.Response(200, json=REC["rooms"]))
    grid = build.rooms(phase="u1", floor=4)
    assert dict(rooms.calls.last.request.url.params) == {"phase": "u1", "floor": "4"}
    assert grid["columns"][0]["name"] == "Piping installation" and grid["done"] == 1

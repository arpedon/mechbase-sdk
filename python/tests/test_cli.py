"""CLI: peak tagging + the reading show/delete round trip, offline via respx."""

from __future__ import annotations

import json

import httpx
import pytest
import respx

from mechbase.cli import main, peaks

READING = {
    "uuid": "u-766", "measurement_point_id": 2, "point_sequence": 766, "data": {"rms": 0.62},
    "status": "warning", "notes": "", "created_at": "2026-11-14T14:02:00Z",
}


def test_peaks_tags_mains_multiples_only():
    freq = [i * 0.5 for i in range(400)]  # 0..199.5 Hz
    amp = [0.0] * 400
    amp[200] = 3.0  # 100 Hz  -> 2×50
    amp[49] = 0.5   # 24.5 Hz -> shaft, untagged
    found = peaks(freq, amp, top=5)
    assert found[0] == {"hz": 100.0, "amplitude": 3.0, "note": "2×50 Hz (electrical)"}
    assert found[1]["hz"] == 24.5 and found[1]["note"] == ""
    # a shaft line one bin off a mains multiple is not electrical
    amp[103] = 1.0  # 51.5 Hz
    assert next(p for p in peaks(freq, amp) if p["hz"] == 51.5)["note"] == ""


@respx.mock
def test_reading_show_and_delete(monkeypatch, tmp_path, capsys):
    monkeypatch.setenv("XDG_CONFIG_HOME", str(tmp_path))
    monkeypatch.setenv("MECHBASE_TOKEN", "tok")
    monkeypatch.setenv("MECHBASE_URL", "https://example.test")
    base = "https://example.test/api/installations/2044"
    respx.get(f"{base}/measurement-points/2/measurements/766/").mock(return_value=httpx.Response(200, json=READING))
    respx.get(f"{base}/analytics/measurements/u-766/spectra/").mock(
        return_value=httpx.Response(200, json={"freq_hz": [0, 50, 100, 150], "velocity": [0, 1, 3, 0]})
    )
    delete = respx.delete(f"{base}/measurement-points/2/measurements/766/").mock(
        return_value=httpx.Response(200, json={"deleted": True, "uuid": "u-766"})
    )

    main(["reading", "show", "-i", "2044", "2", "766"])
    out = capsys.readouterr().out
    assert "WARNING" in out and "2×50 Hz (electrical)" in out

    main(["reading", "delete", "-i", "2044", "-y", "2", "766"])
    assert delete.called


@respx.mock
def test_html_error_page_is_not_dumped(monkeypatch, tmp_path):
    monkeypatch.setenv("XDG_CONFIG_HOME", str(tmp_path))
    monkeypatch.setenv("MECHBASE_TOKEN", "tok")
    monkeypatch.setenv("MECHBASE_URL", "https://example.test")
    respx.get("https://example.test/api/me/").mock(
        return_value=httpx.Response(503, text="<!DOCTYPE html><html><body>Service Not Available</body></html>")
    )
    try:
        main(["whoami"])
    except SystemExit as e:
        assert str(e.code) == "Error: 503 from https://example.test (server unavailable or not a Mechbase API)"
    else:
        raise AssertionError("expected exit")


@respx.mock
def test_zone_guest_all_asset_type_cli(monkeypatch, tmp_path, capsys):
    import json

    monkeypatch.setenv("XDG_CONFIG_HOME", str(tmp_path))
    monkeypatch.setenv("MECHBASE_TOKEN", "tok")
    monkeypatch.setenv("MECHBASE_URL", "https://example.test")
    monkeypatch.setenv("MECHBASE_INSTALLATION", "7")
    monkeypatch.chdir(tmp_path)
    base = "https://example.test/api/installations/7"
    atype = {"uuid": "t", "code": "QB-STD", "name": "QB", "manufacturer": "", "checklist": [{"title": "Oil"}],
             "asset_count": 0, "document_count": 0}
    gv = respx.post(f"{base}/zones/guest-view").mock(return_value=httpx.Response(200, json={"updated": 2}))
    put = respx.put(f"{base}/asset-types").mock(return_value=httpx.Response(200, json=atype))
    asset = respx.patch(f"{base}/assets/5").mock(return_value=httpx.Response(200, json={
        "uuid": "x", "asset_id": 5, "name": "P", "status": 1}))

    main(["zone", "guest", "on", "--all"])
    assert gv.call_count == 1 and json.loads(gv.calls.last.request.content) == {"enabled": True, "all": True}
    assert "2 zone(s)" in capsys.readouterr().out
    main(["zone", "guest", "off", "--all", "--json"])
    assert json.loads(capsys.readouterr().out) == {"zones": None, "updated": 2, "guest_view": False}
    main(["zone", "guest", "on", "1", "2", "--json"])
    assert json.loads(capsys.readouterr().out)["zones"] == [1, 2]
    assert json.loads(gv.calls.last.request.content) == {"enabled": True, "zone_ids": [1, 2]}

    (tmp_path / "list.json").write_text('[{"title": "Oil", "item_type": "pass_fail"}]')
    patch = respx.patch(f"{base}/asset-types/QB-STD").mock(return_value=httpx.Response(200, json=atype))
    main(["asset-type", "checklist", "QB-STD", "list.json"])
    assert json.loads(patch.calls.last.request.content) == {"checklist": [{"title": "Oil", "item_type": "pass_fail"}]}
    assert not put.called  # a mistyped code must not create a type

    main(["asset", "set-type", "QB-STD", "5"])
    assert json.loads(asset.calls.last.request.content) == {"asset_type": "QB-STD"}
    main(["asset", "set-type", "--clear", "5"])
    assert json.loads(asset.calls.last.request.content) == {"asset_type": None}


@respx.mock
def test_cli_asset_type_typos_and_partial_set_type(monkeypatch, tmp_path, capsys):
    monkeypatch.setenv("XDG_CONFIG_HOME", str(tmp_path))
    monkeypatch.setenv("MECHBASE_TOKEN", "tok")
    monkeypatch.setenv("MECHBASE_URL", "https://example.test")
    monkeypatch.setenv("MECHBASE_INSTALLATION", "7")
    monkeypatch.chdir(tmp_path)
    base = "https://example.test/api/installations/7"
    missing = httpx.Response(404, json={"detail": "Not found."})
    respx.get(f"{base}/asset-types/QB-SDT").mock(return_value=missing)
    respx.patch(f"{base}/asset-types/QB-SDT").mock(return_value=missing)
    put = respx.put(f"{base}/asset-types")
    (tmp_path / "list.json").write_text("[]")

    with pytest.raises(SystemExit) as e:
        main(["asset-type", "set", "QB-SDT"])
    assert "give --name" in str(e.value.code) and not put.called
    with pytest.raises(SystemExit):
        main(["asset-type", "checklist", "QB-SDT", "list.json"])
    assert not put.called

    respx.patch(f"{base}/assets/5").mock(return_value=httpx.Response(200, json={"uuid": "x", "asset_id": 5, "name": "P", "status": 1}))
    respx.patch(f"{base}/assets/999").mock(return_value=missing)
    respx.patch(f"{base}/assets/6").mock(return_value=httpx.Response(200, json={"uuid": "y", "asset_id": 6, "name": "Q", "status": 1}))
    with pytest.raises(SystemExit) as e:
        main(["asset", "set-type", "QB-STD", "5", "999", "6"])
    out = capsys.readouterr()
    assert e.value.code == 1 and "2 asset(s): 5, 6." in out.out and "Asset 999 not changed: 404" in out.err


def test_config_path_follows_xdg_set_after_import(monkeypatch, tmp_path, capsys):
    # The CLI is imported before this test sets the variable: the write must still land here.
    monkeypatch.setenv("XDG_CONFIG_HOME", str(tmp_path))
    main(["use", "5"])
    assert json.loads((tmp_path / "mechbase" / "config.json").read_text())["installation"] == 5


def test_use_never_writes_env_overrides(monkeypatch, tmp_path):
    monkeypatch.setenv("XDG_CONFIG_HOME", str(tmp_path))
    monkeypatch.setenv("MECHBASE_TOKEN", "env-token")
    monkeypatch.setenv("MECHBASE_URL", "https://env.example")
    path = tmp_path / "mechbase" / "config.json"
    path.parent.mkdir()
    path.write_text(json.dumps({"token": "stored", "url": "https://stored.example"}))
    path.chmod(0o644)
    main(["use", "7"])
    assert json.loads(path.read_text()) == {"token": "stored", "url": "https://stored.example", "installation": 7}
    assert path.stat().st_mode & 0o777 == 0o600


@respx.mock
def test_login_revokes_replaced_token_and_stores_issuing_url(monkeypatch, tmp_path):
    monkeypatch.setenv("XDG_CONFIG_HOME", str(tmp_path))
    monkeypatch.setenv("MECHBASE_URL", "https://new.example")
    monkeypatch.setattr("getpass.getpass", lambda _: "pw")
    path = tmp_path / "mechbase" / "config.json"
    path.parent.mkdir()
    path.write_text(json.dumps({"token": "old", "url": "https://old.example", "installation": 3}))
    old = respx.post("https://old.example/api/auth/token/revoke").mock(return_value=httpx.Response(200, json={"ok": True}))
    respx.post("https://new.example/api/auth/token").mock(return_value=httpx.Response(200, json={"token": "new"}))
    respx.get("https://new.example/api/me/").mock(return_value=httpx.Response(200, json={
        "user": {"id": 1, "username": "u", "full_name": "", "email": "u@x"}, "installations": [], "current_installation_id": None}))
    main(["login", "--email", "u@x"])
    assert old.calls.last.request.headers["Authorization"].endswith("old")
    assert json.loads(path.read_text()) == {"token": "new", "url": "https://new.example"}


B = "https://example.test/api/installations/7"
SEC = {"uuid": "s", "section_id": 3, "name": "Boilers"}
ZONE = {"uuid": "z", "zone_id": 4, "name": "Room A", "section_id": 3, "guest_view": False}
ASSET = {"uuid": "a", "asset_id": 5, "name": "Pump", "status": 1, "section_id": 3, "zone_id": 4,
         "equipment_type": "rotating", "asset_type": "QB-STD", "fed_from": 9, "running": "on"}
POINT = {"uuid": "p", "point_id": 2, "name": "DE", "asset_id": 5, "transducer_type": "VB", "status": 1}


@pytest.fixture
def cli(monkeypatch, tmp_path):
    for k, v in {"XDG_CONFIG_HOME": str(tmp_path), "MECHBASE_TOKEN": "tok", "MECHBASE_URL": "https://example.test",
                 "MECHBASE_INSTALLATION": "7"}.items():
        monkeypatch.setenv(k, v)
    monkeypatch.chdir(tmp_path)
    return tmp_path


def _exit(argv) -> str:
    with pytest.raises(SystemExit) as e:
        main(argv)
    return str(e.value.code)


@respx.mock
def test_errors_are_one_line_not_tracebacks(cli, monkeypatch):
    respx.get(f"{B}/assets").mock(side_effect=httpx.ConnectError("connection refused"))
    assert _exit(["assets"]) == "Error: can't reach https://example.test: connection refused"

    def no_tty(_prompt):
        raise EOFError
    monkeypatch.setattr("builtins.input", no_tty)
    assert _exit(["comment", "delete", "1", "5"]) == "Cancelled: no terminal to confirm on; pass -y"
    assert _exit(["asset-type", "checklist", "QB", "missing.json"]) == "Error: missing.json: No such file or directory"
    (cli / "bad.json").write_text("not json")
    assert _exit(["asset-type", "checklist", "QB", "bad.json"]).startswith("Error: not valid JSON")
    monkeypatch.setenv("MECHBASE_INSTALLATION", "abc")
    assert "installation must be a number" in _exit(["assets"])


@respx.mock
def test_assets_walks_pages_past_the_server_cap(cli):
    def page(request):
        off, lim = int(request.url.params["offset"]), min(int(request.url.params["limit"]), 200)
        items = [{**ASSET, "uuid": str(i), "asset_id": i} for i in range(off, min(off + lim, 450))]
        return httpx.Response(200, json={"items": items, "total": 450, "limit": lim, "offset": off})
    route = respx.get(f"{B}/assets").mock(side_effect=page)
    main(["assets", "-n", "500", "--json"])
    assert [c.request.url.params["offset"] for c in route.calls] == ["0", "200", "400"]
    main(["assets", "-n", "10", "--json"])
    assert route.call_count == 4  # one page sufficed


@respx.mock
def test_route_by_name_uses_server_search(cli):
    r = {"uuid": "11111111-0000-0000-0000-000000000000", "name": "Night", "description": ""}
    lst = respx.get(f"{B}/routes").mock(return_value=httpx.Response(200, json={"items": [r], "total": 1}))
    respx.delete(f"{B}/routes/{r['uuid']}").mock(return_value=httpx.Response(204))
    main(["route", "delete", "Night", "-y"])
    assert lst.call_count == 1 and lst.calls.last.request.url.params["q"] == "Night"


@respx.mock
def test_cli_says_when_rate_limited(cli, capsys):
    respx.get(f"{B}/sections").mock(side_effect=[httpx.Response(429, headers={"Retry-After": "0"}),
                                                 httpx.Response(200, json={"items": [SEC], "total": 1})])
    main(["sections"])
    assert "Rate limited, waiting 0 s…" in capsys.readouterr().err


@respx.mock
def test_json_on_account_and_delete_commands(cli, capsys):
    main(["use", "7", "--json"])
    assert json.loads(capsys.readouterr().out) == {"installation": 7}
    respx.delete(f"{B}/assets/1/comments/5").mock(return_value=httpx.Response(204))
    main(["comment", "delete", "1", "5", "-y", "--json"])
    assert json.loads(capsys.readouterr().out) == {"deleted": True, "asset": 1, "comment": 5}
    main(["logout", "--json"])
    assert json.loads(capsys.readouterr().out) == {"signed_out": True}


@respx.mock
def test_asset_show(cli, capsys):
    respx.get(f"{B}/assets/5").mock(return_value=httpx.Response(200, json=ASSET))
    respx.get(f"{B}/assets/9").mock(return_value=httpx.Response(200, json={**ASSET, "asset_id": 9, "name": "Panel 1"}))
    respx.get(f"{B}/sections/3").mock(return_value=httpx.Response(200, json=SEC))
    respx.get(f"{B}/zones/4").mock(return_value=httpx.Response(200, json=ZONE))
    pts = respx.get(f"{B}/measurement-points").mock(return_value=httpx.Response(200, json={"items": [POINT], "total": 1}))
    main(["asset", "show", "5"])
    out = capsys.readouterr().out
    assert "3 Boilers" in out and "4 Room A" in out and "9 Panel 1" in out and "QB-STD" in out and "DE" in out
    assert pts.calls.last.request.url.params["asset_id"] == "5"
    main(["asset", "show", "5", "--json"])
    assert json.loads(capsys.readouterr().out)["fed_from_name"] == "Panel 1"


@respx.mock
def test_asset_set_sends_only_what_was_given(cli, capsys):
    patch = respx.patch(f"{B}/assets/5").mock(return_value=httpx.Response(200, json=ASSET))
    main(["asset", "set", "5", "--zone", "none", "--fed-from", "none"])
    assert json.loads(patch.calls.last.request.content) == {"zone_external_id": "", "fed_from": None}
    main(["asset", "set", "5", "--name", "P2", "--zone", "4", "--fed-from", "9", "--type", "QB"])
    assert json.loads(patch.calls.last.request.content) == {"name": "P2", "zone_id": 4, "fed_from": 9, "asset_type": "QB"}
    main(["asset", "set", "5", "--type", "none"])
    assert json.loads(patch.calls.last.request.content) == {"asset_type": None}
    assert "Nothing to change" in _exit(["asset", "set", "5"])


@respx.mock
def test_sections_zones_and_assets_columns(cli, capsys):
    respx.get(f"{B}/sections").mock(return_value=httpx.Response(200, json={"items": [SEC], "total": 1}))
    zones = respx.get(f"{B}/zones").mock(return_value=httpx.Response(200, json={"items": [ZONE], "total": 1}))
    assets = respx.get(f"{B}/assets").mock(return_value=httpx.Response(200, json={"items": [ASSET], "total": 1}))
    main(["sections"])
    assert "Boilers" in capsys.readouterr().out
    main(["zones", "--section", "3"])
    assert zones.calls.last.request.url.params["section_id"] == "3" and "Boilers" in capsys.readouterr().out
    main(["assets", "--zone", "4"])
    out = capsys.readouterr().out
    assert assets.calls.last.request.url.params["zone_id"] == "4"
    assert "SECTION" in out and "Boilers" in out and "Room A" in out


@respx.mock
def test_section_new_rename_delete_with_cascade(cli, capsys, monkeypatch):
    post = respx.post(f"{B}/sections").mock(return_value=httpx.Response(201, json=SEC))
    patch = respx.patch(f"{B}/sections/3").mock(return_value=httpx.Response(200, json=SEC))
    respx.get(f"{B}/sections/3").mock(return_value=httpx.Response(200, json=SEC))
    delete = respx.delete(f"{B}/sections/3").mock(side_effect=[
        httpx.Response(409, json={"detail": "Section has 1 zone(s) and 2 asset(s). Pass ?cascade=true to delete the whole subtree."}),
        httpx.Response(200, json={"deleted": True, "uuid": "s"})])
    main(["section", "new", "Boilers"])
    assert json.loads(post.calls.last.request.content) == {"name": "Boilers"}
    main(["section", "rename", "3", "Boiler house"])
    assert json.loads(patch.calls.last.request.content) == {"name": "Boiler house"}
    msg = _exit(["section", "delete", "3", "-y"])
    assert msg.startswith("Not deleted: Section has 1 zone(s)") and "--cascade" in msg
    prompts = []
    monkeypatch.setattr("builtins.input", lambda p: prompts.append(p) or "y")
    main(["section", "delete", "3", "--cascade", "--json"])
    assert "Boilers and its zones, assets, points and readings" in prompts[0]
    assert delete.calls.last.request.url.params["cascade"] == "true"
    assert json.loads(capsys.readouterr().out.splitlines()[-1])["deleted"] is True


@respx.mock
def test_zone_new_rename_delete(cli, capsys):
    post = respx.post(f"{B}/zones").mock(return_value=httpx.Response(201, json=ZONE))
    patch = respx.patch(f"{B}/zones/4").mock(return_value=httpx.Response(200, json=ZONE))
    delete = respx.delete(f"{B}/zones/4").mock(return_value=httpx.Response(200, json={"deleted": True, "uuid": "z"}))
    main(["zone", "new", "Room A", "--section", "3"])
    assert json.loads(post.calls.last.request.content) == {"name": "Room A", "section_id": 3}
    main(["zone", "rename", "4", "Room B"])
    assert json.loads(patch.calls.last.request.content) == {"name": "Room B"}
    main(["zone", "delete", "4", "-y"])
    assert delete.called and "cascade" not in delete.calls.last.request.url.params


@respx.mock
def test_asset_new_delete(cli, capsys):
    post = respx.post(f"{B}/assets").mock(return_value=httpx.Response(201, json=ASSET))
    delete = respx.delete(f"{B}/assets/5").mock(return_value=httpx.Response(200, json={"deleted": True, "uuid": "a"}))
    main(["asset", "new", "Pump", "--section", "3", "--zone", "4", "--type", "QB-STD"])
    assert json.loads(post.calls.last.request.content) == {"name": "Pump", "section_id": 3, "zone_id": 4, "asset_type": "QB-STD"}
    main(["asset", "delete", "5", "-y", "--cascade"])
    assert delete.calls.last.request.url.params["cascade"] == "true"


@respx.mock
def test_point_new_rename_delete(cli, capsys):
    post = respx.post(f"{B}/measurement-points").mock(return_value=httpx.Response(201, json=POINT))
    patch = respx.patch(f"{B}/measurement-points/2").mock(return_value=httpx.Response(200, json=POINT))
    respx.delete(f"{B}/measurement-points/2").mock(return_value=httpx.Response(
        409, json={"detail": "Measurement point has 3 recorded measurement(s)."}))
    main(["point", "new", "5", "DE", "--type", "VB"])
    assert json.loads(post.calls.last.request.content) == {"name": "DE", "asset_id": 5, "transducer_type": "VB"}
    main(["point", "rename", "2", "NDE"])
    assert json.loads(patch.calls.last.request.content) == {"name": "NDE"}
    assert "--cascade to delete its readings" in _exit(["point", "delete", "2", "-y"])


@respx.mock
def test_activity_by_asset_and_kind(cli, capsys):
    feed = respx.get(f"{B}/activity").mock(return_value=httpx.Response(200, json={"items": [], "next_cursor": None}))
    main(["activity", "--asset", "5", "--kind", "finding"])
    params = feed.calls.last.request.url.params
    assert params["asset_id"] == "5" and params["kind"] == "finding"


@respx.mock
def test_a_confirmation_keeps_json_output_clean(cli, capsys, monkeypatch):
    """The prompt goes to stderr: `echo y | mechbase … --json` must print only JSON on stdout."""
    import io
    respx.get(f"{B}/zones/4").mock(return_value=httpx.Response(200, json=ZONE))
    respx.delete(f"{B}/zones/4").mock(return_value=httpx.Response(200, json={"deleted": True, "uuid": "z"}))
    monkeypatch.setattr("sys.stdin", io.StringIO("y\n"))
    main(["zone", "delete", "4", "--json"])
    out, err = capsys.readouterr()
    assert json.loads(out)["deleted"] is True
    assert "[y/N]" in err

# mechbase-sdk

[![Kotlin](https://img.shields.io/maven-central/v/com.arpedon/mechbase-sdk?label=Kotlin&logo=kotlin&color=blue)](https://central.sonatype.com/artifact/com.arpedon/mechbase-sdk)
[![Python](https://img.shields.io/pypi/v/mechbase?label=Python&logo=python&logoColor=white&color=blue)](https://pypi.org/project/mechbase/)
[![Go](https://pkg.go.dev/badge/github.com/arpedon/mechbase-sdk/go.svg)](https://pkg.go.dev/github.com/arpedon/mechbase-sdk/go)
[![Swift](https://img.shields.io/github/v/tag/arpedon/mechbase-sdk?filter=v*&label=Swift&logo=swift&color=blue)](https://github.com/arpedon/mechbase-sdk)
[![License: MIT](https://img.shields.io/badge/License-MIT-blue.svg)](LICENSE)

Official client SDKs for the [Mechbase](https://app.mechbase.io) condition-monitoring platform.

The default base URL is `https://app.mechbase.io`. For self-hosted installations, pass your own base URL to the client constructor.

Four languages. Python, Swift and Kotlin cover the whole API; Go covers the registry,
measurements and MaintNode calls an ops script needs:

| Language | Path        | Install                                                              |
|----------|-------------|---------------------------------------------------------------------|
| Python   | [`python/`](python/) | `pip install mechbase`                                      |
| Go       | [`go/`](go/)         | `go get github.com/arpedon/mechbase-sdk/go`                 |
| Swift    | [`swift/`](swift/)   | `.package(url: "https://github.com/arpedon/mechbase-sdk", from: "0.4.6")` |
| Kotlin   | [`kotlin/`](kotlin/) | `implementation("com.arpedon:mechbase-sdk:0.3.4")`          |

How each SDK is published (and how to cut a release) is documented in
[`RELEASING.md`](RELEASING.md).

The canonical API surface is tracked in [`openapi.json`](openapi.json), dumped from the
live mechbase-web `NinjaAPI`. All clients are hand-written to match it — no codegen in v1.

## What the SDK lets you do

- **Maintnode / ops scripts (Python, Go):** push measurements, list assets and measurement
  points, poll historical readings.
- **Registry sync (all languages):** create, upsert, update, and delete assets,
  measurement-points, sections, and zones — all addressable by `external_id`, so you can
  mirror a registry from a CMMS or ERP without managing numeric IDs.
- **Batch measurement push (all languages):** send many readings in a single request via
  `create_batch` / `CreateBatch`; the response reports created, duplicate, and error counts
  per item.
- **Findings (all languages):** list diagnosed faults by status, asset or point; acknowledge
  one with a work-order reference, close it when the work is done.
- **Work orders (all languages):** list an installation's work orders, open one with its history and
  evidence, raise one on a note or a new note (`created` says whether it opened or joined one already
  open), move it on through its `allowed_moves`; upload a photo for a note with `attachments.upload`.
  Python and Go also do the CMMS side: pull changes with `since`, link a work order to its CMMS number
  and status, list the ones deleted here, and (staff) change details or delete.
- **Exports (all languages):** build a `measurements`, `events` or `inspections` CSV/Parquet
  export on the server and download it.
- **Asset thread, documents and alarm limits (all languages):** post and edit comments that
  reference points and readings; upload datasheets, manuals and drawings; set or clear a
  point's own threshold over the installation default.
- **Photos (all languages):** add and delete asset and point photos; pick a point's reference
  photo.
- **Devices and remote access (all languages):** list an installation's MaintNodes with their
  health, groups and mapped channels; rename a device and change a group's timing and hardware;
  add, change and remove a point's data sources. Tunnels give each device's remote access: an
  http tunnel's page to open in a browser, and for staff every installation's tunnels and an stcp
  tunnel's frpc connection file.
- **Field survey apps (Swift iOS, Kotlin Android):** start a route execution, submit item
  responses with photos, author new findings on the fly, triage zone-only items to assets.

A **maintnode device client** (`MaintNode` in Python, `NewMaintNode` in Go) is available
for edge agents that are identified by a `node_uuid` rather than a bearer token.

## Uniform public surface (Python example)

```python
from mechbase import Mechbase

client = Mechbase(token="...")  # defaults to https://app.mechbase.io
# or, for self-hosted:
# client = Mechbase(token="...", base_url="https://mechbase.internal.acme.com")
me = client.me()

inst = client.for_installation(me.current_installation_id)
assets = inst.assets.list(q="pump", limit=50)

# Push a measurement
inst.measurements.create(point_id=42, data={"rms": 2.3}, notes="manual reading")

# Run a route
execution = inst.routes.start(route_uuid="...")
execution.respond(route_item_uuid="...", data={"passed": True})
execution.add_field_item(zone_id=3, label="Oil leak under pump",
                         item_type="pass_fail",
                         data={"passed": False, "severity": "major"})
execution.complete()
```

Go / Swift / Kotlin expose the same shape with idiomatic names
(`client.ForInstallation(id).Assets.List(ctx, …)`, etc.).

### Registry sync + batch push (Python)

```python
from mechbase import Mechbase

client = Mechbase(token="...")
inst = client.for_installation(client.me().current_installation_id)

# Upsert the hierarchy by external_id — safe to run repeatedly
inst.sections.upsert(external_id="HALL-A", name="Hall A")
inst.zones.upsert(external_id="Z-1", name="Pump Row", section_external_id="HALL-A")
inst.assets.upsert(external_id="PUMP-1", name="Feed Pump 1",
                   zone_external_id="Z-1", equipment_type="pump", machine_class="II")
inst.measurement_points.upsert(external_id="PUMP-1-DE", name="Drive End",
                               asset_external_id="PUMP-1", transducer_type="accel",
                               measurement_unit_code="mm_s")

# Push readings in bulk
result = inst.measurements.create_batch([
    {"measurement_point_external_id": "PUMP-1-DE", "data": {"rms": 2.3}, "external_id": "r-1"},
])
print(f"created={result.created} duplicates={result.duplicates} errors={result.errors}")
```

## Auth

Bearer tokens. Create one under Mechbase → Settings → API tokens; each token is scoped to
a single user + installation.

### Microsoft sign-in from an app (Swift, Kotlin)

The apps get a token without a password: open the web Microsoft flow in a system browser
session with PKCE, catch the `mechbase://sso?code=…` callback, exchange the code.

```swift
let auth = MechbaseAuth()                                   // baseURL: for self-hosted
if await auth.ssoCheck(email: email) {                      // show "Sign in with Microsoft"
    let pkce = PKCE.generate()
    let url = auth.ssoStartURL(codeChallenge: pkce.challenge, loginHint: email)
    // ASWebAuthenticationSession(url:, callbackURLScheme: "mechbase") → code
    let token = try await auth.exchangeSSOCode(code: code, codeVerifier: pkce.verifier, deviceId: deviceId)
    let client = MechbaseClient(token: token)
}
```

Kotlin: `MechbaseAuth()`, `Pkce.generate()`, `auth.ssoStartUrl(challenge, loginHint = email)` (a String
for a Custom Tab), `auth.exchangeSsoCode(code, verifier, deviceId)`.

### Display units and point context (all languages)

Values stay in the point's native unit; `point.displayUnits[key]?.convert(v)` gives the
viewer's unit (`me().unitPrefs` holds their choices). `measurementPoints.context(pointId:)`
returns run state, staleness, limits and a 7-day trend, all native. Python:
`me().unit_prefs`, `point.display_units`, `inst.measurement_points.context(point_id)`; Go:
`Me.UnitPrefs`, `MeasurementPoint.DisplayUnits`, `MeasurementPoints.Context`.

`revoke_token()` / `RevokeToken` / `revokeToken()` signs a token out server-side.

## Updating `openapi.json`

Run from a mechbase-web checkout:

```bash
PYTHONPATH=. uv run python /path/to/mechbase-sdk/scripts/dump-openapi.py > /path/to/mechbase-sdk/openapi.json
```

## License

MIT — see [LICENSE](LICENSE).

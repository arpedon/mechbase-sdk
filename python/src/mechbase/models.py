"""Lightweight dataclass mirrors of the API response schemas.

Kept intentionally small; unknown fields are preserved in ``extra`` so the SDK
doesn't break when the API adds fields.
"""

from __future__ import annotations

from dataclasses import dataclass, field
from typing import Any


def _pop(d: dict, key: str, default=None):
    return d.pop(key, default) if key in d else default


@dataclass
class User:
    id: int
    username: str
    full_name: str
    email: str
    # "" on servers that predate them.
    first_name: str = ""
    last_name: str = ""
    # Gates staff-only features (dashboard editing); always False for service tokens.
    is_staff: bool = False
    extra: dict[str, Any] = field(default_factory=dict)

    @classmethod
    def from_dict(cls, d: dict) -> "User":
        d = dict(d)
        return cls(
            id=d.pop("id"),
            username=d.pop("username"),
            # `d.pop("full_name")` raises on missing *and* silently coerces a
            # present-but-null value to `None`, lying about the type. Mirror
            # the Kotlin `coerceInputValues = true` + default pattern (and
            # the Swift `(try? decode(...)) ?? ""` pattern) by falling back
            # to "" on *either* case. The `or ""` (vs. `d.pop(..., "")`) is
            # what handles the present-but-null case — `dict.get`'s default
            # only fires on missing keys, not on None values. The property
            # stays `str`; the type stops lying. See issue #2.
            full_name=d.pop("full_name") or "",
            email=d.pop("email") or "",
            first_name=d.pop("first_name", None) or "",
            last_name=d.pop("last_name", None) or "",
            is_staff=bool(d.pop("is_staff", False)),
            extra=d,
        )


@dataclass
class Installation:
    installation_id: int
    name: str
    # Whether it has a monitoring side; True on servers that predate it.
    monitoring: bool = True
    # Its build projects (staff only), each {number, name, running}; [] on servers that predate them.
    projects: list[dict] = field(default_factory=list)
    extra: dict[str, Any] = field(default_factory=dict)

    @classmethod
    def from_dict(cls, d: dict) -> "Installation":
        d = dict(d)
        return cls(
            installation_id=d.pop("installation_id"),
            name=d.pop("name"),
            monitoring=_pop(d, "monitoring", True),
            projects=_pop(d, "projects") or [],
            extra=d,
        )


@dataclass
class Me:
    user: User
    installations: list[Installation]
    current_installation_id: int | None
    # {"acceleration": "g", "velocity": "mm/s", ...}: the units the user reads in.
    unit_prefs: dict[str, str] = field(default_factory=dict)
    # What each unit may be set to: {"velocity": [{"value": "mm/s", "label": "mm/s"}, ...], ...}; {} on older servers.
    unit_choices: dict[str, list[dict[str, str]]] = field(default_factory=dict)

    @classmethod
    def from_dict(cls, d: dict) -> "Me":
        return cls(
            user=User.from_dict(d["user"]),
            installations=[Installation.from_dict(i) for i in d["installations"]],
            current_installation_id=d.get("current_installation_id"),
            unit_prefs=d.get("unit_prefs") or {},
            unit_choices=d.get("unit_choices") or {},
        )


@dataclass
class WebSession:
    """A one-time browser sign-in link: open `url` once, within the minute."""

    url: str
    expires_at: str

    @classmethod
    def from_dict(cls, d: dict) -> "WebSession":
        return cls(url=d["url"], expires_at=d.get("expires_at") or "")


@dataclass
class Photo:
    uuid: str
    url: str

    @classmethod
    def from_dict(cls, d: dict) -> "Photo":
        return cls(uuid=d["uuid"], url=d["url"])


@dataclass
class Asset:
    uuid: str
    asset_id: int | None
    name: str
    section_id: int | None
    zone_id: int | None
    machine_class: str
    equipment_type: str
    status: int
    external_id: str | None = None
    asset_type: str | None = None  # type code
    fed_from: int | None = None  # asset_id of the panel/box powering this asset
    photos: list[Photo] = field(default_factory=list)
    # Production-tracked assets only: "on" / "off" from the latest run, "stale" when its last ping is too old.
    running: str | None = None
    running_since: str | None = None  # when that run began
    # Typed assets only: the asset's checks state, as the website shows it: "not_started", "running",
    # "failed", "incomplete", "fixed" or "passed"; checks_at is its date.
    checks: str | None = None
    checks_at: str | None = None
    # Machine-layout parts, left to right (e.g. "NDE", "DE"); [] = no layout (and on older servers).
    body_segments: list[str] = field(default_factory=list)
    extra: dict[str, Any] = field(default_factory=dict)

    @classmethod
    def from_dict(cls, d: dict) -> "Asset":
        d = dict(d)
        return cls(
            uuid=d.pop("uuid"),
            asset_id=d.pop("asset_id", None),
            name=d.pop("name"),
            section_id=d.pop("section_id", None),
            zone_id=d.pop("zone_id", None),
            machine_class=d.pop("machine_class", ""),
            equipment_type=d.pop("equipment_type", ""),
            status=d.pop("status"),
            external_id=d.pop("external_id", None),
            asset_type=d.pop("asset_type", None),
            fed_from=d.pop("fed_from", None),
            photos=[Photo.from_dict(p) for p in d.pop("photos", None) or []],
            running=d.pop("running", None),
            running_since=d.pop("running_since", None),
            checks=d.pop("checks", None),
            checks_at=d.pop("checks_at", None),
            body_segments=d.pop("body_segments", None) or [],
            extra=d,
        )


@dataclass
class MeasurementPoint:
    uuid: str
    point_id: int | None
    name: str
    asset_id: int | None
    # Backing columns are `blank=True, default=""` NOT NULL by intent, but
    # they're optional metadata drift-plausible from a legacy import. The
    # original `d["key"]` access raises on missing *and* silently coerces a
    # present-but-null value to `None`, lying about the type. Switch to
    # `d.get("key") or ""` to mirror the Kotlin `coerceInputValues = true`
    # plus a default, and the Swift `(try? decode(...)) ?? ""` pattern.
    # The `or ""` (vs. `d.get("key", "")`) is what handles the
    # present-but-null case — `dict.get`'s default only fires on missing
    # keys, not on None values. Properties stay `str` (no call-site
    # changes); the decode path is what becomes resilient. See issue #2.
    transducer_type: str
    measurement_unit_code: str
    location: str
    status: int
    external_id: str | None = None
    # Effective working instruction (the point's override, else the
    # transducer-type default) as sanitized HTML; embedded image URLs are
    # absolute. The server always populates it; `or ""` keeps decode resilient.
    instructions: str = ""
    photos: list[Photo] = field(default_factory=list)
    reference_photo_uuid: str | None = None
    # {"velocity": {"native": "mm/s", "unit": "in/s", "scale": ..., "offset": ...}}:
    # how to show this point's values in the caller's preferred units.
    display_units: dict[str, dict] = field(default_factory=dict)
    # Analysis settings: nameplate rpm, fitted bearing uuid, speed ratio and envelope band (Hz).
    nominal_rpm: int | None = None
    bearing: str | None = None
    speed_ratio: float = 1.0
    envelope_band_low: int | None = None
    envelope_band_high: int | None = None
    has_own_instructions: bool = False
    body_segment: int | None = None  # 0-based index into the asset's body_segments
    body_angle: int | None = None  # degrees around the shaft; 500 = axial
    # 0-9: a vibration/ultrasound point's swatch colour (the website's, and its layout dot's where the
    # asset has a layout: see Asset.body_segments), on every asset. None for other types and on older servers.
    layout_color: int | None = None
    # {"key", "value", "limit", "unit", "display_value", "display_limit", "display_unit"}: the limit the
    # reading the point page shows is past. Set by `get` only; None in lists, when normal, and on older servers.
    crossed_limit: dict | None = None

    @classmethod
    def from_dict(cls, d: dict) -> "MeasurementPoint":
        return cls(
            uuid=d["uuid"],
            point_id=d["point_id"],
            name=d["name"],
            asset_id=d["asset_id"],
            transducer_type=d.get("transducer_type") or "",
            measurement_unit_code=d.get("measurement_unit_code") or "",
            location=d.get("location") or "",
            status=d["status"],
            external_id=d.get("external_id"),
            instructions=d.get("instructions") or "",
            photos=[Photo.from_dict(p) for p in d.get("photos") or []],
            reference_photo_uuid=d.get("reference_photo_uuid"),
            display_units=d.get("display_units") or {},
            nominal_rpm=d.get("nominal_rpm"),
            bearing=d.get("bearing"),
            speed_ratio=1.0 if d.get("speed_ratio") is None else d["speed_ratio"],
            envelope_band_low=d.get("envelope_band_low"),
            envelope_band_high=d.get("envelope_band_high"),
            has_own_instructions=bool(d.get("has_own_instructions")),
            body_segment=d.get("body_segment"),
            body_angle=d.get("body_angle"),
            layout_color=d.get("layout_color"),
            crossed_limit=d.get("crossed_limit"),
        )


@dataclass
class Measurement:
    uuid: str
    measurement_point_id: int
    # `point_sequence` is genuinely DB-nullable on the server
    # (`Measurement.point_sequence: null=True`); new rows always get a
    # value via `MeasurementService.create`, but legacy/imported rows can
    # be null. Mirror the Kotlin/Swift widening: type widens to
    # `int | None` and the decoder uses `d.get(...)` (no default — null
    # is a meaningful state, not a missing-data state). Callers must
    # handle "no sequence." See issue #2.
    point_sequence: int | None
    data: dict
    status: str
    # `or ""` (vs. `d.get("notes", "")`) coerces a present-but-null to "",
    # not just a missing key — same null-coercion rationale as the other
    # defaulted text fields in this file. See issue #2.
    notes: str
    created_at: str
    external_id: str | None = None
    file_url: str | None = None
    # The limit this reading is past (same shape as MeasurementPoint.crossed_limit); None when it is
    # past none, and on older servers.
    crossed_limit: dict | None = None

    @classmethod
    def from_dict(cls, d: dict) -> "Measurement":
        return cls(
            uuid=d["uuid"],
            measurement_point_id=d["measurement_point_id"],
            point_sequence=d.get("point_sequence"),
            data=d["data"],
            status=d["status"],
            notes=d.get("notes") or "",
            created_at=d["created_at"],
            external_id=d.get("external_id"),
            file_url=d.get("file_url"),
            crossed_limit=d.get("crossed_limit"),
        )


@dataclass
class Route:
    uuid: str
    name: str
    description: str
    # An asset's own checklist route (hidden from route lists): that asset's id; None for any other route.
    asset_checks_for: int | None = None

    @classmethod
    def from_dict(cls, d: dict) -> "Route":
        # `or ""` (vs. `d.get("description", "")`) coerces a
        # present-but-null to "" — same rationale as the other defaulted
        # text fields. The exact production crash on installations 2012/2013
        # (issue #164 server side; #2 client side). See issue #2.
        return cls(uuid=d["uuid"], name=d["name"], description=d.get("description") or "",
                   asset_checks_for=d.get("asset_checks_for"))


@dataclass
class RouteExecution:
    uuid: str
    route_uuid: str
    status: str
    started_at: str | None
    completed_at: str | None
    session_id: str

    @classmethod
    def from_dict(cls, d: dict) -> "RouteExecution":
        return cls(
            uuid=d["uuid"],
            route_uuid=d["route_uuid"],
            status=d["status"],
            started_at=d.get("started_at"),
            completed_at=d.get("completed_at"),
            session_id=d["session_id"],
        )


@dataclass
class ItemResponse:
    uuid: str
    route_item_uuid: str
    data: dict
    notes: str
    status: int
    created_at: str

    @classmethod
    def from_dict(cls, d: dict) -> "ItemResponse":
        return cls(
            uuid=d["uuid"],
            route_item_uuid=d["route_item_uuid"],
            # `or ""` (vs. `d.get(key, default)`) coerces a
            # present-but-null to "" — see issue #2.
            data=d.get("data") or {},
            notes=d.get("notes") or "",
            status=d["status"],
            created_at=d["created_at"],
        )


@dataclass
class Section:
    uuid: str
    section_id: int | None
    name: str
    external_id: str | None = None

    @classmethod
    def from_dict(cls, d: dict) -> "Section":
        return cls(
            uuid=d["uuid"],
            section_id=d.get("section_id"),
            name=d["name"],
            external_id=d.get("external_id"),
        )


@dataclass
class Zone:
    uuid: str
    zone_id: int | None
    name: str
    section_id: int | None = None
    external_id: str | None = None
    guest_view: bool = False

    @classmethod
    def from_dict(cls, d: dict) -> "Zone":
        return cls(
            uuid=d["uuid"],
            zone_id=d.get("zone_id"),
            name=d["name"],
            section_id=d.get("section_id"),
            external_id=d.get("external_id"),
            guest_view=d.get("guest_view", False),
        )


@dataclass
class AssetType:
    uuid: str
    code: str
    name: str
    manufacturer: str = ""
    checklist: list[dict] = field(default_factory=list)
    external_id: str | None = None
    asset_count: int = 0
    document_count: int = 0

    @classmethod
    def from_dict(cls, d: dict) -> "AssetType":
        return cls(
            uuid=d["uuid"], code=d["code"], name=d["name"],
            manufacturer=d.get("manufacturer", ""), checklist=d.get("checklist") or [],
            external_id=d.get("external_id"), asset_count=d.get("asset_count", 0),
            document_count=d.get("document_count", 0),
        )


@dataclass
class DeleteResult:
    deleted: bool
    uuid: str

    @classmethod
    def from_dict(cls, d: dict) -> "DeleteResult":
        return cls(deleted=d["deleted"], uuid=d["uuid"])


@dataclass
class BatchItemResult:
    index: int
    status: str
    measurement_point_id: int | None = None
    point_sequence: int | None = None
    uuid: str | None = None
    external_id: str | None = None
    detail: str | None = None

    @classmethod
    def from_dict(cls, d: dict) -> "BatchItemResult":
        return cls(
            index=d["index"],
            status=d["status"],
            measurement_point_id=d.get("measurement_point_id"),
            point_sequence=d.get("point_sequence"),
            uuid=d.get("uuid"),
            external_id=d.get("external_id"),
            detail=d.get("detail"),
        )


@dataclass
class BatchResult:
    created: int
    duplicates: int
    errors: int
    results: list[BatchItemResult]

    @classmethod
    def from_dict(cls, d: dict) -> "BatchResult":
        return cls(
            created=d["created"],
            duplicates=d["duplicates"],
            errors=d["errors"],
            results=[BatchItemResult.from_dict(r) for r in d["results"]],
        )


@dataclass
class FileAttachment:
    uuid: str
    name: str
    kind: str
    file_url: str
    created_at: str

    @classmethod
    def from_dict(cls, d: dict) -> "FileAttachment":
        return cls(
            uuid=d["uuid"],
            name=d["name"],
            kind=d["kind"],
            file_url=d["file_url"],
            created_at=d["created_at"],
        )


@dataclass
class MeasurementResult:
    mapping_uuid: str
    ok: bool
    measurement_uuid: str | None = None
    local_uuid: str = ""
    error: str = ""

    @classmethod
    def from_dict(cls, d: dict) -> "MeasurementResult":
        return cls(
            mapping_uuid=d["mapping_uuid"],
            ok=d["ok"],
            measurement_uuid=d.get("measurement_uuid"),
            local_uuid=d.get("local_uuid", ""),
            error=d.get("error", ""),
        )


@dataclass
class Finding:
    """A diagnosed fault on an asset: open → acknowledged (work order raised) → closed."""

    uuid: str
    status: str
    fault_type: str
    fault_type_display: str
    severity: str
    recommended_action: str
    asset_id: int | None
    asset_name: str
    point_id: int | None
    point_name: str
    created_at: str
    web_url: str
    work_order_ref: str = ""
    comment: str = ""
    due_by: str | None = None
    # The reading's number on its point (measurements.get(point_id, point_sequence)); None when none.
    point_sequence: int | None = None
    # The Mechbase work order raised from it (work_orders.get); None when none, or on an older server.
    work_order_number: int | None = None
    extra: dict[str, Any] = field(default_factory=dict)

    @classmethod
    def from_dict(cls, d: dict) -> "Finding":
        d = dict(d)
        return cls(
            uuid=d.pop("uuid"),
            status=d.pop("status"),
            fault_type=d.pop("fault_type", "") or "",
            fault_type_display=d.pop("fault_type_display", "") or "",
            severity=d.pop("severity", ""),
            recommended_action=d.pop("recommended_action", "") or "",
            asset_id=d.pop("asset_id", None),
            asset_name=d.pop("asset_name", "") or "",
            point_id=d.pop("point_id", None),
            point_name=d.pop("point_name", "") or "",
            created_at=d.pop("created_at"),
            web_url=d.pop("web_url", "") or "",
            work_order_ref=d.pop("work_order_ref", "") or "",
            comment=d.pop("comment", "") or "",
            due_by=d.pop("due_by", None),
            point_sequence=d.pop("point_sequence", None),
            work_order_number=d.pop("work_order_number", None),
            extra=d,
        )


@dataclass
class WorkOrder:
    """A work order: a note on an asset's thread. Offer the moves in `allowed_moves`, never work them out."""

    uuid: str
    # Per installation, from 1: the number people quote.
    number: int
    # open, in_progress, done, verified or cancelled.
    status: str
    # urgent, normal or planned.
    priority: str = "normal"
    # manual, finding, check, request or planned.
    source: str = ""
    # The note it is: its first line, rich text (media URLs absolute) and plain text.
    comment_id: int | None = None
    title: str = ""
    body: str = ""
    body_text: str = ""
    # Files and photos in the note, in order: {url, image, name}.
    attachments: list[dict] = field(default_factory=list)
    asset_id: int | None = None
    asset_external_id: str | None = None
    asset_name: str = ""
    # When source is finding: the diagnosis it was raised on.
    finding: Finding | None = None
    finding_uuid: str | None = None
    # The asset status change it answers: {event_id, at, status, trigger_type, trigger_point_id, trigger_name,
    # trigger_reason}.
    alarm: dict | None = None
    # What the work found (see WorkOrders.OUTCOMES); "" when not said.
    outcome: str = ""
    # Email of the assignee.
    assignee: str | None = None
    assignee_id: int | None = None
    # ISO date.
    due_on: str | None = None
    overdue: bool = False
    done_at: str | None = None
    verified_at: str | None = None
    created_at: str = ""
    updated_at: str = ""
    created_by: str | None = None
    # Each point the note references: {point_id, point_name, metric, metric_label, before, after, verdict
    # ("", waiting, fixed, not_fixed), web_url}; before/after are readings {value, limit, unit, display, ...}.
    evidence: list[dict] = field(default_factory=list)
    # Its twin in the client's CMMS: aimms, api or "" until linked; its number and status there.
    cmms: str = ""
    cmms_ref: str = ""
    cmms_status: str = ""
    # The statuses the caller may move it to.
    allowed_moves: list[str] = field(default_factory=list)
    web_url: str = ""
    # The history, oldest first; None in a list: {uuid, kind, from_status, to_status, comment_id, created_at,
    # created_by, note, via_cmms}.
    events: list[dict] | None = None
    # The rest: discipline, item_response_uuid, under_warranty, supplier, cmms_synced_at, cmms_error, ...
    extra: dict[str, Any] = field(default_factory=dict)

    @classmethod
    def from_dict(cls, d: dict) -> "WorkOrder":
        d = dict(d)
        finding = d.pop("finding", None)
        return cls(
            uuid=d.pop("uuid"),
            number=d.pop("number"),
            status=d.pop("status"),
            priority=d.pop("priority", None) or "normal",
            source=d.pop("source", None) or "",
            comment_id=d.pop("comment_id", None),
            title=d.pop("title", None) or "",
            body=d.pop("body", None) or "",
            body_text=d.pop("body_text", None) or "",
            attachments=d.pop("attachments", None) or [],
            asset_id=d.pop("asset_id", None),
            asset_external_id=d.pop("asset_external_id", None),
            asset_name=d.pop("asset_name", None) or "",
            finding=Finding.from_dict(finding) if finding else None,
            finding_uuid=d.pop("finding_uuid", None),
            alarm=d.pop("alarm", None),
            outcome=d.pop("outcome", None) or "",
            assignee=d.pop("assignee", None),
            assignee_id=d.pop("assignee_id", None),
            due_on=d.pop("due_on", None),
            overdue=bool(d.pop("overdue", False)),
            done_at=d.pop("done_at", None),
            verified_at=d.pop("verified_at", None),
            created_at=d.pop("created_at", None) or "",
            updated_at=d.pop("updated_at", None) or "",
            created_by=d.pop("created_by", None),
            evidence=d.pop("evidence", None) or [],
            cmms=d.pop("cmms", None) or "",
            cmms_ref=d.pop("cmms_ref", None) or "",
            cmms_status=d.pop("cmms_status", None) or "",
            allowed_moves=d.pop("allowed_moves", None) or [],
            web_url=d.pop("web_url", None) or "",
            events=d.pop("events", None),
            extra=d,
        )


@dataclass
class Conditional:
    """A conditional GET's result. `data` is None when the server said 304 (keep what you have);
    pass `etag` back next time, verbatim (a weak W/"…" one included)."""

    data: dict | None
    etag: str | None

    @property
    def not_modified(self) -> bool:
        return self.data is None


# --- Build (construction works). Dates are ISO strings; quantities the server's decimal strings ("1.50").


def _from(cls, d: dict, **nested):
    """Known fields from `d` (absent, or null on a field with a non-null default → the default), the rest in
    `extra` when the class has one; `nested` parses some fields."""
    import dataclasses

    d = dict(d)
    kw = {}
    names = {f.name: f for f in dataclasses.fields(cls)}
    for name, f in names.items():
        if name == "extra" or name not in d:
            continue
        v = d.pop(name)
        has_default = f.default is not dataclasses.MISSING or f.default_factory is not dataclasses.MISSING
        if v is None and has_default and f.default is not None:
            continue
        kw[name] = nested[name](v) if name in nested and v is not None else v
    if "extra" in names:
        kw["extra"] = d
    return cls(**kw)


@dataclass
class BuildProject:
    number: int
    name: str
    closed_on: str | None = None
    running: bool = False

    @classmethod
    def from_dict(cls, d: dict) -> "BuildProject":
        return _from(cls, d)


@dataclass
class BuildTask:
    """One schedule row. `links` [{predecessor_uuid, kind, lag_days}], `tone` 0-9 (its trade's place in
    BuildSchedule.trades), `on_site` "now" | "soon" | None; all three empty/None on older servers.
    The rest of the row (section, zone, slack, baseline…) is in `extra`."""

    uuid: str
    wbs: str
    kind: str
    start: str
    end: str
    name: str = ""
    parent_uuid: str | None = None
    trade: str = ""
    quantity: str | None = None
    unit: str = ""
    days: int = 0
    predecessors: str = ""
    not_before: str | None = None
    fixed_start: str | None = None
    deadline: str | None = None
    notes: str = ""
    crew: int | None = None
    percent: float = 0.0
    done_quantity: str | None = None
    status: str = ""
    critical: bool = False
    links: list[dict] = field(default_factory=list)
    tone: int | None = None
    actual_start: str | None = None
    on_site: str | None = None
    extra: dict[str, Any] = field(default_factory=dict)

    @classmethod
    def from_dict(cls, d: dict) -> "BuildTask":
        return _from(cls, d)


@dataclass
class BuildSchedule:
    today: str
    tasks: list[BuildTask]
    project: dict | None = None  # {number, name, running}; None on older servers
    working_days: str = "1111110"  # Monday first, "1" a working day
    holidays: list[str] = field(default_factory=list)
    trades: list[str] = field(default_factory=list)
    start: str | None = None
    end: str | None = None
    percent: float = 0.0
    extra: dict[str, Any] = field(default_factory=dict)

    @classmethod
    def from_dict(cls, d: dict) -> "BuildSchedule":
        return _from(cls, d, tasks=lambda ts: [BuildTask.from_dict(t) for t in ts])


@dataclass
class BuildChange:
    """A change's answer: the schedule as it now stands, the task it made or moved (None after a delete or an
    undo) and its undo {token, label} (pass the token to build.undo within ten minutes)."""

    schedule: BuildSchedule
    task_uuid: str | None = None
    undo: dict | None = None

    @classmethod
    def from_dict(cls, d: dict) -> "BuildChange":
        return cls(schedule=BuildSchedule.from_dict(d["schedule"]), task_uuid=d.get("task_uuid"), undo=d.get("undo"))


@dataclass
class BuildProgress:
    """One progress-log entry: a minus quantity corrects, none marked the task done."""

    uuid: str
    task_uuid: str
    done_on: str
    created_at: str
    quantity: str | None = None
    zone_uuid: str | None = None
    note: str = ""
    created_by: str = ""
    photo_urls: list[str] = field(default_factory=list)

    @classmethod
    def from_dict(cls, d: dict) -> "BuildProgress":
        return _from(cls, d)

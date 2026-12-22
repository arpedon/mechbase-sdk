from __future__ import annotations

from typing import NamedTuple

from ..models import WorkOrder
from ._base import _UNSET, InstallationScoped, _clean


class WorkOrderCreated(NamedTuple):
    """`created` is True when a work order was opened, False when the note joined one already open for the
    same cause, or was one already. `work_order` is that work order, with its events."""

    work_order: WorkOrder
    created: bool


class WorkOrders(InstallationScoped):
    """Work orders, addressed by `number`.

    A CMMS sync: `iter(status="all", since=...)` for what changed, `link_cmms` to report back,
    `iter_deleted(since=...)` for the ones to drop. `since` is inclusive, so dedupe on uuid."""

    STATUSES = ("open", "in_progress", "done", "verified", "cancelled")
    PRIORITIES = ("urgent", "normal", "planned")
    SOURCES = ("manual", "finding", "check", "request", "planned")
    # process, sensor and nothing mean no machine fault.
    OUTCOMES = ("bearing", "lubrication", "unbalance", "misalignment", "looseness", "belt", "gear", "electrical",
                "flow", "leak", "other", "process", "sensor", "nothing")

    def list(self, *, status: str = "active", priority: str | None = None, source: str | None = None,
             asset_id: int | None = None, since: str | None = None, limit: int = 50) -> list[WorkOrder]:
        """Up to `limit` work orders, following pages; filters as in iter()."""
        out: list[WorkOrder] = []
        for w in self.iter(status=status, priority=priority, source=source, asset_id=asset_id, since=since,
                           page_size=min(limit, 100)):
            out.append(w)
            if len(out) >= limit:
                break
        return out

    def iter(self, *, status: str = "active", priority: str | None = None, source: str | None = None,
             asset_id: int | None = None, since: str | None = None, page_size: int = 100):
        """Yield every match, newest first. `status`: active (open or in progress), all, or one of STATUSES.
        With `since` (ISO datetime with an offset): those changed since, oldest change first."""
        params = {"status": status, "priority": priority, "source": source, "asset_id": asset_id, "since": since}
        for item in self._pages("/work-orders/", params, page_size):
            yield WorkOrder.from_dict(item)

    def iter_deleted(self, *, since: str | None = None, page_size: int = 100):
        """Yield the work orders deleted as raised by mistake, oldest deletion first: {uuid, number, cmms,
        cmms_ref, deleted_at, deleted_by}. Delete or cancel each cmms_ref on the CMMS's side."""
        yield from self._pages("/work-orders/deleted/", {"since": since}, page_size)

    def _pages(self, suffix: str, params: dict, page_size: int):
        cursor = None
        while True:
            body = self._http.request("GET", self._path(suffix),
                                      params=_clean({**params, "limit": page_size, "cursor": cursor}))
            yield from body["items"]
            cursor = body.get("next_cursor")
            if not cursor:
                return

    def get(self, number: int) -> WorkOrder:
        """One work order with its history (`events`)."""
        return WorkOrder.from_dict(self._http.request("GET", self._path(f"/work-orders/{number}/")))

    def create_from_comment(self, comment_id: int, *, priority: str | None = None, assignee_id: int | None = None,
                            due_on: str | None = None) -> WorkOrderCreated:
        """Make an existing note a work order. Safe to repeat. priority, assignee_id and due_on (ISO date) are
        ignored from a non-staff caller, who may only raise on their own note (AuthError otherwise)."""
        return self._create(comment_id=comment_id, priority=priority, assignee_id=assignee_id, due_on=due_on)

    def create(self, asset_id: int, body: str, *, priority: str | None = None, assignee_id: int | None = None,
               due_on: str | None = None) -> WorkOrderCreated:
        """Post `body` (HTML, as a comment's) on the asset's thread and make it a work order. Not safe to repeat:
        a second call posts a second note. To retry safely, comments.create with a uuid, then
        create_from_comment."""
        return self._create(asset_id=asset_id, body=body, priority=priority, assignee_id=assignee_id, due_on=due_on)

    def _create(self, **fields) -> WorkOrderCreated:
        body, status = self._http.post_with_status(self._path("/work-orders/"), json=_clean(fields))
        return WorkOrderCreated(WorkOrder.from_dict(body), status == 201)

    def update(self, number: int, *, priority: str | None = None, assignee_id: int | None = _UNSET,
               due_on: str | None = _UNSET, outcome: str | None = None) -> WorkOrder:
        """Staff only. Change only what is given; None clears assignee_id and due_on. `outcome` says or corrects
        what done work found."""
        body = _clean({"priority": priority, "outcome": outcome})
        body |= {k: v for k, v in (("assignee_id", assignee_id), ("due_on", due_on)) if v is not _UNSET}
        return WorkOrder.from_dict(self._http.request("PATCH", self._path(f"/work-orders/{number}/"), json=body))

    def set_status(self, number: int, status: str, *, outcome: str | None = None) -> WorkOrder:
        """Move it to one of its `allowed_moves`; the current status again is a no-op. `outcome` (OUTCOMES) goes
        with done: what the work found. A refused move is a ValidationError or an AuthError."""
        return self._post(number, "status", {"status": status, "outcome": outcome})

    def link_cmms(self, number: int, ref: str, *, status: str | None = None, status_text: str | None = None) -> WorkOrder:
        """For the client's CMMS (a service token) or staff: link it to the CMMS's own number `ref`. `status`, one
        of STATUSES, is applied as is; `status_text` is the CMMS's own word for it (at most 64 characters);
        left out, the last one stays."""
        return self._post(number, "cmms", {"ref": ref, "status": status, "status_text": status_text})

    def _post(self, number: int, action: str, body: dict) -> WorkOrder:
        return WorkOrder.from_dict(
            self._http.request("POST", self._path(f"/work-orders/{number}/{action}/"), json=_clean(body)))

    def delete(self, number: int) -> None:
        """Staff only: one raised by mistake. Its note stays; done or verified work is a ValidationError."""
        self._http.request("DELETE", self._path(f"/work-orders/{number}/"))

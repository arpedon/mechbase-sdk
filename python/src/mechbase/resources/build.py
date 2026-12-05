from __future__ import annotations

from pathlib import Path
from typing import Any, BinaryIO

from ..models import BuildChange, BuildProgress, BuildProject, BuildSchedule, FileAttachment
from ._base import InstallationScoped, _clean, _upload


class Build(InstallationScoped):
    """Construction works: a project's schedule and its changes with Undo, the progress log and the room grid.
    Staff only (anyone else gets NotFoundError). Every call acts on the installation's open project unless
    `project` names one by its number. A refused change raises ValidationError with the server's reason; an
    expired undo raises MechbaseError with status 410."""

    def _p(self, project: int | None) -> dict | None:
        return None if project is None else {"project": project}

    def _change(self, method: str, suffix: str, project: int | None, json: Any = None) -> BuildChange:
        return BuildChange.from_dict(
            self._http.request(method, self._path(f"/build{suffix}"), params=self._p(project), json=json))

    def projects(self) -> list[BuildProject]:
        return [BuildProject.from_dict(p) for p in self._http.request("GET", self._path("/build/projects"))]

    def schedule(self, *, project: int | None = None) -> BuildSchedule:
        return BuildSchedule.from_dict(
            self._http.request("GET", self._path("/build/schedule"), params=self._p(project)))

    def update_task(self, task_uuid: str, *, project: int | None = None, **fields: Any) -> BuildChange:
        """Only the fields given are sent; None clears one (quantity, crew, not_before, fixed_start, deadline).
        Fields: name, trade, days, quantity, unit, crew, not_before, fixed_start, deadline, notes,
        predecessors ("3.5, 3.6SS+2"), start (moves the bar), end (sets its days from the start)."""
        return self._change("PATCH", f"/tasks/{task_uuid}", project, fields)

    def create_task(self, name: str, *, after_uuid: str | None = None, parent_uuid: str | None = None,
                    kind: str = "task", trade: str = "", days: int | None = None,
                    project: int | None = None) -> BuildChange:
        """Right after `after_uuid`, else last in the phase `parent_uuid`, else last. kind: task | milestone."""
        return self._change("POST", "/tasks", project, _clean({
            "name": name, "after_uuid": after_uuid, "parent_uuid": parent_uuid, "kind": kind, "trade": trade,
            "days": days}))

    def delete_task(self, task_uuid: str, *, project: int | None = None) -> BuildChange:
        return self._change("DELETE", f"/tasks/{task_uuid}", project)

    def move_task(self, task_uuid: str, op: str, *, project: int | None = None) -> BuildChange:
        """op: up | down | indent | outdent."""
        return self._change("POST", f"/tasks/{task_uuid}/move", project, {"op": op})

    def add_link(self, task_uuid: str, predecessor_uuid: str, *, kind: str = "FS", lag_days: int = 0,
                 project: int | None = None) -> BuildChange:
        """kind: FS | SS. A duplicate or a loop raises ValidationError."""
        return self._change("POST", f"/tasks/{task_uuid}/links", project,
                            {"predecessor_uuid": predecessor_uuid, "kind": kind, "lag_days": lag_days})

    def remove_link(self, task_uuid: str, predecessor_uuid: str, *, project: int | None = None) -> BuildChange:
        return self._change("DELETE", f"/tasks/{task_uuid}/links/{predecessor_uuid}", project)

    def undo(self, token: str, *, project: int | None = None) -> BuildChange:
        return self._change("POST", "/undo", project, {"token": token})

    def progress(self, task_uuid: str, *, limit: int | None = None, offset: int | None = None,
                 project: int | None = None) -> dict:
        """{items: [BuildProgress], total, limit, offset}, newest first."""
        body = self._http.request("GET", self._path(f"/build/tasks/{task_uuid}/progress"),
                                  params=_clean({"limit": limit, "offset": offset, "project": project}))
        return {**body, "items": [BuildProgress.from_dict(i) for i in body["items"]]}

    def record_progress(self, task_uuid: str, *, uuid: str | None = None, quantity: float | None = None,
                        done_on: str | None = None, zone_uuid: str | None = None, note: str = "",
                        project: int | None = None) -> BuildProgress:
        """A count (a minus corrects), none to mark a task without quantity done, or zone_uuid with 1 / -1 to
        tick a room. A client-minted uuid makes a retry return the same entry."""
        return BuildProgress.from_dict(self._http.request(
            "POST", self._path(f"/build/tasks/{task_uuid}/progress"), params=self._p(project),
            json=_clean({"uuid": uuid, "quantity": quantity, "done_on": done_on, "zone_uuid": zone_uuid,
                         "note": note})))

    def add_progress_photo(self, progress_uuid: str, file: "str | Path | BinaryIO | bytes", *,
                           filename: str = "photo.jpg", uuid: str | None = None,
                           project: int | None = None) -> FileAttachment:
        path = self._path(f"/build/progress/{progress_uuid}/photos")
        if project is not None:
            path += f"?project={project}"  # ponytail: _upload takes no params
        return FileAttachment.from_dict(_upload(self._http, path, file, filename, _clean({"uuid": uuid})))

    def rooms(self, *, phase: str | None = None, floor: int | None = None, project: int | None = None) -> dict:
        """{columns[{name, trade, task_uuids, done, total}], rows[{zone_uuid, name, section_id, section_name,
        zone_type, cells[{task_uuid, done, done_on} | None], done, total}], done, total}. phase: a phase
        task's uuid; floor: a section_id."""
        return self._http.request("GET", self._path("/build/rooms"),
                                  params=_clean({"phase": phase, "floor": floor, "project": project}))

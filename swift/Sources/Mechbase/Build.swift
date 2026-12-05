import Foundation

// Construction works (`/installations/{id}/build/`): a project's schedule, its changes with Undo,
// the progress log and the room grid. Staff only: the server answers 404 to anyone else.
// Every call acts on the installation's open project unless `project` names one by its number.
// Dates are ISO `yyyy-MM-dd` strings; quantities are the server's decimal strings ("1.50").

/// One of the installation's projects; `number` is what `project:` takes.
public struct BuildProject: Codable, Sendable, Equatable {
    public let number: Int
    public let name: String
    public let closedOn: String?
    public let running: Bool

    enum CodingKeys: String, CodingKey {
        case number, name, running
        case closedOn = "closed_on"
    }
}

/// One incoming link: the task follows `predecessorUuid`, `FS` (finish to start) or `SS`
/// (start to start), `lagDays` working days after (a minus overlaps).
public struct BuildLink: Codable, Sendable, Equatable {
    public let predecessorUuid: String
    public let kind: String
    public let lagDays: Int

    enum CodingKeys: String, CodingKey {
        case kind
        case predecessorUuid = "predecessor_uuid", lagDays = "lag_days"
    }
}

/// One row of the schedule: the task as typed, then what the schedule makes of it.
public struct BuildTask: Codable, Sendable {
    public let uuid: String
    public let wbs: String
    public let name: String
    /// `phase`, `task` or `milestone`.
    public let kind: String
    public let parentUuid: String?
    public let trade: String
    public let sectionId: Int?
    public let sectionName: String
    public let zoneUuid: String?
    public let zoneName: String
    public let quantity: String?
    public let unit: String
    public let byZone: Bool
    public let roomTypes: [String]
    public let days: Int
    /// The workbook's notation ("3.5, 3.6SS+2"); ``links`` has the same by uuid.
    public let predecessors: String
    public let notBefore: String?
    public let fixedStart: String?
    public let deadline: String?
    public let notes: String
    public let crew: Int?
    public let markedDone: Bool
    public let start: String
    public let end: String
    public let percent: Double
    public let doneQuantity: String?
    /// `not_started`, `in_progress`, `done` or `late`.
    public let status: String
    public let critical: Bool
    public let conflict: Bool
    public let missesDeadline: Bool
    public let slackDays: Int
    public let lateEnd: String?
    public let baselineStart: String?
    public let baselineEnd: String?
    public let forecastEnd: String?
    public let slipDays: Int
    /// The links `predecessors` writes, by uuid; empty on servers that predate them.
    public let links: [BuildLink]
    /// The trade's identity colour, 0 to 9 (its place in ``BuildSchedule/trades``); nil with no trade.
    public let tone: Int?
    /// The day its first progress was logged.
    public let actualStart: String?
    /// On Today on site: `now` (begun or due, not done), `soon` (starting within the week), else nil.
    public let onSite: String?

    enum CodingKeys: String, CodingKey {
        case uuid, wbs, name, kind, trade, quantity, unit, days, predecessors, deadline, notes, crew
        case start, end, percent, status, critical, conflict, links, tone
        case parentUuid = "parent_uuid", sectionId = "section_id", sectionName = "section_name"
        case zoneUuid = "zone_uuid", zoneName = "zone_name", byZone = "by_zone", roomTypes = "room_types"
        case notBefore = "not_before", fixedStart = "fixed_start", markedDone = "marked_done"
        case doneQuantity = "done_quantity", missesDeadline = "misses_deadline", slackDays = "slack_days"
        case lateEnd = "late_end", baselineStart = "baseline_start", baselineEnd = "baseline_end"
        case forecastEnd = "forecast_end", slipDays = "slip_days", actualStart = "actual_start", onSite = "on_site"
    }

    public init(from decoder: Decoder) throws {
        let c = try decoder.container(keyedBy: CodingKeys.self)
        func str(_ k: CodingKeys) -> String { (try? c.decode(String.self, forKey: k)) ?? "" }
        func opt<T: Decodable>(_ k: CodingKeys, _ t: T.Type = T.self) -> T? { (try? c.decodeIfPresent(T.self, forKey: k)) ?? nil }
        uuid = try c.decode(String.self, forKey: .uuid)
        wbs = try c.decode(String.self, forKey: .wbs)
        name = str(.name)
        kind = try c.decode(String.self, forKey: .kind)
        parentUuid = opt(.parentUuid)
        trade = str(.trade)
        sectionId = opt(.sectionId)
        sectionName = str(.sectionName)
        zoneUuid = opt(.zoneUuid)
        zoneName = str(.zoneName)
        quantity = opt(.quantity)
        unit = str(.unit)
        byZone = opt(.byZone) ?? false
        roomTypes = opt(.roomTypes) ?? []
        days = opt(.days) ?? 0
        predecessors = str(.predecessors)
        notBefore = opt(.notBefore)
        fixedStart = opt(.fixedStart)
        deadline = opt(.deadline)
        notes = str(.notes)
        crew = opt(.crew)
        markedDone = opt(.markedDone) ?? false
        start = try c.decode(String.self, forKey: .start)
        end = try c.decode(String.self, forKey: .end)
        percent = opt(.percent) ?? 0
        doneQuantity = opt(.doneQuantity)
        status = str(.status)
        critical = opt(.critical) ?? false
        conflict = opt(.conflict) ?? false
        missesDeadline = opt(.missesDeadline) ?? false
        slackDays = opt(.slackDays) ?? 0
        lateEnd = opt(.lateEnd)
        baselineStart = opt(.baselineStart)
        baselineEnd = opt(.baselineEnd)
        forecastEnd = opt(.forecastEnd)
        slipDays = opt(.slipDays) ?? 0
        links = opt(.links) ?? []
        tone = opt(.tone)
        actualStart = opt(.actualStart)
        onSite = opt(.onSite)
    }
}

/// The project a schedule belongs to.
public struct BuildScheduleProject: Codable, Sendable, Equatable {
    public let number: Int
    public let name: String
    public let running: Bool
}

/// The works schedule, worked out on the request: every task in WBS order.
public struct BuildSchedule: Codable, Sendable {
    /// Nil on servers that predate it.
    public let project: BuildScheduleProject?
    /// The site week, Monday first: `1` a working day ("1111110").
    public let workingDays: String
    public let holidays: [String]
    /// The trades in order of first appearance: a task's ``BuildTask/tone`` is its place here, modulo 10.
    public let trades: [String]
    public let today: String
    public let start: String?
    public let end: String?
    public let percent: Double
    public let plannedPercent: Double?
    public let forecastEnd: String?
    public let slipDays: Int
    public let baselineOn: String?
    public let baselineEnd: String?
    public let tasks: [BuildTask]

    enum CodingKeys: String, CodingKey {
        case project, holidays, trades, today, start, end, percent, tasks
        case workingDays = "working_days", plannedPercent = "planned_percent", forecastEnd = "forecast_end"
        case slipDays = "slip_days", baselineOn = "baseline_on", baselineEnd = "baseline_end"
    }

    public init(from decoder: Decoder) throws {
        let c = try decoder.container(keyedBy: CodingKeys.self)
        func opt<T: Decodable>(_ k: CodingKeys, _ t: T.Type = T.self) -> T? { (try? c.decodeIfPresent(T.self, forKey: k)) ?? nil }
        project = opt(.project)
        workingDays = opt(.workingDays) ?? "1111110"
        holidays = opt(.holidays) ?? []
        trades = opt(.trades) ?? []
        today = try c.decode(String.self, forKey: .today)
        start = opt(.start)
        end = opt(.end)
        percent = opt(.percent) ?? 0
        plannedPercent = opt(.plannedPercent)
        forecastEnd = opt(.forecastEnd)
        slipDays = opt(.slipDays) ?? 0
        baselineOn = opt(.baselineOn)
        baselineEnd = opt(.baselineEnd)
        tasks = try c.decode([BuildTask].self, forKey: .tasks)
    }
}

/// Pass `token` to ``Build/undo(token:project:)`` within ten minutes; `label` says what it puts back.
public struct BuildUndo: Codable, Sendable, Equatable {
    public let token: String
    public let label: String
}

/// A change's answer: the whole schedule as it now stands (one change pushes what follows),
/// the task it made or moved (nil after a delete or an undo), and its Undo.
public struct BuildChange: Codable, Sendable {
    public let schedule: BuildSchedule
    public let taskUuid: String?
    public let undo: BuildUndo?

    enum CodingKeys: String, CodingKey {
        case schedule, undo
        case taskUuid = "task_uuid"
    }
}

/// What ``Build/updateTask(uuid:update:project:)`` changes: only the fields set are sent.
/// `start` moves the bar (it becomes its "not before"), `end` sets its days from the start:
/// a drag. A blank text clears it; `clear` sends null for the fields that take one.
public struct BuildTaskUpdate: Encodable, Sendable {
    public enum Field: String, Sendable {
        case quantity, crew, deadline
        case notBefore = "not_before", fixedStart = "fixed_start"
    }

    public var name: String?
    public var trade: String?
    public var days: Int?
    public var quantity: Double?
    public var unit: String?
    public var crew: Int?
    public var notBefore: String?
    public var fixedStart: String?
    public var deadline: String?
    public var notes: String?
    /// The workbook's notation, "3.5, 3.6SS+2"; "" removes every link.
    public var predecessors: String?
    public var start: String?
    public var end: String?
    public var clear: Set<Field>

    public init(name: String? = nil, trade: String? = nil, days: Int? = nil, quantity: Double? = nil,
                unit: String? = nil, crew: Int? = nil, notBefore: String? = nil, fixedStart: String? = nil,
                deadline: String? = nil, notes: String? = nil, predecessors: String? = nil,
                start: String? = nil, end: String? = nil, clear: Set<Field> = []) {
        self.name = name; self.trade = trade; self.days = days; self.quantity = quantity; self.unit = unit
        self.crew = crew; self.notBefore = notBefore; self.fixedStart = fixedStart; self.deadline = deadline
        self.notes = notes; self.predecessors = predecessors; self.start = start; self.end = end; self.clear = clear
    }

    private struct Key: CodingKey {
        let stringValue: String
        init(_ s: String) { stringValue = s }
        init?(stringValue: String) { self.stringValue = stringValue }
        var intValue: Int? { nil }
        init?(intValue: Int) { nil }
    }

    public func encode(to encoder: Encoder) throws {
        var c = encoder.container(keyedBy: Key.self)
        try c.encodeIfPresent(name, forKey: Key("name"))
        try c.encodeIfPresent(trade, forKey: Key("trade"))
        try c.encodeIfPresent(days, forKey: Key("days"))
        try c.encodeIfPresent(quantity, forKey: Key("quantity"))
        try c.encodeIfPresent(unit, forKey: Key("unit"))
        try c.encodeIfPresent(crew, forKey: Key("crew"))
        try c.encodeIfPresent(notBefore, forKey: Key("not_before"))
        try c.encodeIfPresent(fixedStart, forKey: Key("fixed_start"))
        try c.encodeIfPresent(deadline, forKey: Key("deadline"))
        try c.encodeIfPresent(notes, forKey: Key("notes"))
        try c.encodeIfPresent(predecessors, forKey: Key("predecessors"))
        try c.encodeIfPresent(start, forKey: Key("start"))
        try c.encodeIfPresent(end, forKey: Key("end"))
        for field in clear { try c.encodeNil(forKey: Key(field.rawValue)) }
    }
}

/// One entry of a task's progress log: a minus `quantity` corrects, none marked the task done.
public struct BuildProgress: Codable, Sendable {
    public let uuid: String
    public let taskUuid: String
    public let quantity: String?
    public let doneOn: String
    public let zoneUuid: String?
    public let note: String
    public let createdBy: String
    public let createdAt: String
    public let photoUrls: [String]

    enum CodingKeys: String, CodingKey {
        case uuid, quantity, note
        case taskUuid = "task_uuid", doneOn = "done_on", zoneUuid = "zone_uuid"
        case createdBy = "created_by", createdAt = "created_at", photoUrls = "photo_urls"
    }

    public init(from decoder: Decoder) throws {
        let c = try decoder.container(keyedBy: CodingKeys.self)
        uuid = try c.decode(String.self, forKey: .uuid)
        taskUuid = try c.decode(String.self, forKey: .taskUuid)
        quantity = (try? c.decodeIfPresent(String.self, forKey: .quantity)) ?? nil
        doneOn = try c.decode(String.self, forKey: .doneOn)
        zoneUuid = (try? c.decodeIfPresent(String.self, forKey: .zoneUuid)) ?? nil
        note = (try? c.decode(String.self, forKey: .note)) ?? ""
        createdBy = (try? c.decode(String.self, forKey: .createdBy)) ?? ""
        createdAt = try c.decode(String.self, forKey: .createdAt)
        photoUrls = (try? c.decode([String].self, forKey: .photoUrls)) ?? []
    }
}

/// One page of a task's progress log, newest first.
public struct BuildProgressPage: Codable, Sendable {
    public let items: [BuildProgress]
    public let total: Int
    public let limit: Int
    public let offset: Int
}

/// One room's tick on one activity; `done` false and no day when not ticked.
public struct BuildRoomCell: Codable, Sendable, Equatable {
    public let taskUuid: String
    public let done: Bool
    public let doneOn: String?

    enum CodingKeys: String, CodingKey {
        case done
        case taskUuid = "task_uuid", doneOn = "done_on"
    }
}

/// An activity ticked off room by room: its tasks of that name and trade.
public struct BuildRoomColumn: Codable, Sendable, Equatable {
    public let name: String
    public let trade: String
    public let taskUuids: [String]
    public let done: Int
    public let total: Int

    enum CodingKeys: String, CodingKey {
        case name, trade, done, total
        case taskUuids = "task_uuids"
    }
}

/// A room; `cells` line up with the grid's columns, nil where the activity does not count it.
public struct BuildRoomRow: Codable, Sendable, Equatable {
    public let zoneUuid: String
    public let name: String
    public let sectionId: Int?
    public let sectionName: String
    public let zoneType: String
    public let cells: [BuildRoomCell?]
    public let done: Int
    public let total: Int

    enum CodingKeys: String, CodingKey {
        case name, cells, done, total
        case zoneUuid = "zone_uuid", sectionId = "section_id", sectionName = "section_name", zoneType = "zone_type"
    }
}

public struct BuildRoomGrid: Codable, Sendable, Equatable {
    public let columns: [BuildRoomColumn]
    public let rows: [BuildRoomRow]
    public let done: Int
    public let total: Int
}

/// A project's works: the schedule and its changes, the progress log and the room grid.
public final class Build: Sendable {
    let scope: InstallationScope

    init(http: HTTPClient, installationId: Int) {
        self.scope = InstallationScope(http: http, installationId: installationId)
    }

    private func path(_ suffix: String) -> String { scope.path("/build\(suffix)") }
    private func q(_ project: Int?) -> [URLQueryItem] { [URLQueryItem(name: "project", value: project.map(String.init))] }
    private func at(_ suffix: String, _ project: Int?) -> String {
        project.map { path(suffix) + "?project=\($0)" } ?? path(suffix)
    }

    /// Every project on the installation, running or closed; empty when it has none.
    public func projects() async throws -> [BuildProject] {
        try await scope.http.get(path("/projects"), as: [BuildProject].self)
    }

    public func schedule(project: Int? = nil) async throws -> BuildSchedule {
        try await scope.http.get(path("/schedule"), query: q(project), as: BuildSchedule.self)
    }

    /// Change a task, all or none: a refusal throws ``MechbaseError/validation(_:)`` with the server's reason.
    public func updateTask(uuid: String, update: BuildTaskUpdate, project: Int? = nil) async throws -> BuildChange {
        try await scope.http.patchJSON(at("/tasks/\(uuid)", project), body: update, as: BuildChange.self)
    }

    private struct NewTask: Encodable {
        let name: String
        let after_uuid: String?
        let parent_uuid: String?
        let kind: String
        let trade: String
        let days: Int?
    }

    /// A new row right after `afterUuid` (the rows after it move down), else last in the phase
    /// `parentUuid`, else last on the schedule. `kind` is `task` or `milestone`.
    public func createTask(name: String, afterUuid: String? = nil, parentUuid: String? = nil, kind: String = "task",
                           trade: String = "", days: Int? = nil, project: Int? = nil) async throws -> BuildChange {
        try await scope.http.postJSON(at("/tasks", project),
                                      body: NewTask(name: name, after_uuid: afterUuid, parent_uuid: parentUuid,
                                                    kind: kind, trade: trade, days: days),
                                      as: BuildChange.self)
    }

    /// The row goes with its links, progress and photos; ``BuildChange/undo`` brings it all back.
    public func deleteTask(uuid: String, project: Int? = nil) async throws -> BuildChange {
        try await scope.http.delete(path("/tasks/\(uuid)"), query: q(project), as: BuildChange.self)
    }

    private struct Move: Encodable { let op: String }

    /// `op`: `up`, `down`, `indent` (into the phase above) or `outdent` (out of its phase).
    public func moveTask(uuid: String, op: String, project: Int? = nil) async throws -> BuildChange {
        try await scope.http.postJSON(at("/tasks/\(uuid)/move", project), body: Move(op: op), as: BuildChange.self)
    }

    private struct NewLink: Encodable { let predecessor_uuid: String; let kind: String; let lag_days: Int }

    /// The task follows `predecessorUuid` (`kind` `FS` or `SS`); a duplicate or a loop is refused (422).
    public func addLink(uuid: String, predecessorUuid: String, kind: String = "FS", lagDays: Int = 0,
                        project: Int? = nil) async throws -> BuildChange {
        try await scope.http.postJSON(at("/tasks/\(uuid)/links", project),
                                      body: NewLink(predecessor_uuid: predecessorUuid, kind: kind, lag_days: lagDays),
                                      as: BuildChange.self)
    }

    public func removeLink(uuid: String, predecessorUuid: String, project: Int? = nil) async throws -> BuildChange {
        try await scope.http.delete(path("/tasks/\(uuid)/links/\(predecessorUuid)"), query: q(project), as: BuildChange.self)
    }

    private struct UndoBody: Encodable { let token: String }

    /// Put a change back. Expired or undone already: ``MechbaseError/server(_:_:)`` with 410;
    /// changed since: ``MechbaseError/validation(_:)``.
    public func undo(token: String, project: Int? = nil) async throws -> BuildChange {
        try await scope.http.postJSON(at("/undo", project), body: UndoBody(token: token), as: BuildChange.self)
    }

    /// A task's progress log, newest first.
    public func progress(task: String, limit: Int? = nil, offset: Int? = nil, project: Int? = nil) async throws -> BuildProgressPage {
        try await scope.http.get(path("/tasks/\(task)/progress"),
                                 query: [URLQueryItem(name: "limit", value: limit.map(String.init)),
                                         URLQueryItem(name: "offset", value: offset.map(String.init))] + q(project),
                                 as: BuildProgressPage.self)
    }

    private struct NewProgress: Encodable {
        let uuid: String?
        let quantity: Double?
        let done_on: String?
        let zone_uuid: String?
        let note: String
    }

    /// Append to the log: a count (a minus corrects), none to mark a task without quantity done, or
    /// `zoneUuid` with 1 / -1 to tick a room. Pass a client-minted `uuid` so a retry returns the same entry.
    public func recordProgress(task: String, uuid: String? = nil, quantity: Double? = nil, doneOn: String? = nil,
                               zoneUuid: String? = nil, note: String = "", project: Int? = nil) async throws -> BuildProgress {
        try await scope.http.postJSON(at("/tasks/\(task)/progress", project),
                                      body: NewProgress(uuid: uuid, quantity: quantity, done_on: doneOn,
                                                        zone_uuid: zoneUuid, note: note),
                                      as: BuildProgress.self)
    }

    /// Add a photo to a progress entry; a client-minted `uuid` makes retries safe.
    public func addProgressPhoto(progressUuid: String, fileURL: URL, mimeType: String = "image/jpeg",
                                 uuid: String? = nil, project: Int? = nil) async throws -> FileAttachment {
        let data = try Data(contentsOf: fileURL)
        return try await scope.http.postMultipart(
            at("/progress/\(progressUuid)/photos", project),
            fields: uuid.map { ["uuid": $0] } ?? [:],
            files: [(name: "file", filename: fileURL.lastPathComponent, mimeType: mimeType, data: data)],
            as: FileAttachment.self)
    }

    /// The room grid; `phase` is a phase task's uuid, `floor` a section's `section_id`.
    public func rooms(phase: String? = nil, floor: Int? = nil, project: Int? = nil) async throws -> BuildRoomGrid {
        try await scope.http.get(path("/rooms"),
                                 query: [URLQueryItem(name: "phase", value: phase),
                                         URLQueryItem(name: "floor", value: floor.map(String.init))] + q(project),
                                 as: BuildRoomGrid.self)
    }
}

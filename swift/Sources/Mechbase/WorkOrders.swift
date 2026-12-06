import Foundation

/// A file or photo in a work order's note, in order. `url` is absolute.
public struct WorkOrderAttachment: Codable, Sendable {
    public let url: String
    public let image: Bool
    public let name: String

    public init(from decoder: Decoder) throws {
        let c = try decoder.container(keyedBy: CodingKeys.self)
        self.url = (try? c.decode(String.self, forKey: .url)) ?? ""
        self.image = (try? c.decode(Bool.self, forKey: .image)) ?? false
        self.name = (try? c.decode(String.self, forKey: .name)) ?? ""
    }
    enum CodingKeys: String, CodingKey { case url, image, name }
}

/// One reading of a work order's evidence. Values are native (`unit`); `display*` are in the viewer's unit,
/// and `display` is the string to show ("7.1 mm/s"), never recomputed.
public struct WorkOrderEvidenceReading: Codable, Sendable {
    public let uuid: String
    /// The reading's number on its point; nil when none.
    public let pointSequence: Int?
    public let recordedAt: String
    /// `good`, `elevated`, `minor` or `major`.
    public let status: String
    public let value: Double?
    /// The alarm limit it is past (the before reading only), native unit.
    public let limit: Double?
    public let unit: String
    public let displayValue: Double?
    public let displayLimit: Double?
    public let displayUnit: String
    public let display: String
    /// `minor` or `major`: which limit is past; empty when none.
    public let level: String

    enum CodingKeys: String, CodingKey {
        case uuid, status, value, limit, unit, display, level
        case pointSequence = "point_sequence", recordedAt = "recorded_at"
        case displayValue = "display_value", displayLimit = "display_limit", displayUnit = "display_unit"
    }

    public init(from decoder: Decoder) throws {
        let c = try decoder.container(keyedBy: CodingKeys.self)
        func str(_ k: CodingKeys) -> String { (try? c.decode(String.self, forKey: k)) ?? "" }
        func dbl(_ k: CodingKeys) -> Double? { (try? c.decodeIfPresent(Double.self, forKey: k)) ?? nil }
        self.uuid = str(.uuid)
        self.pointSequence = (try? c.decodeIfPresent(Int.self, forKey: .pointSequence)) ?? nil
        self.recordedAt = str(.recordedAt)
        self.status = str(.status)
        self.value = dbl(.value)
        self.limit = dbl(.limit)
        self.unit = str(.unit)
        self.displayValue = dbl(.displayValue)
        self.displayLimit = dbl(.displayLimit)
        self.displayUnit = str(.displayUnit)
        self.display = str(.display)
        self.level = str(.level)
    }
}

/// A point the work order's note references, with the reading it was raised on and, once done, the first since.
public struct WorkOrderEvidence: Codable, Sendable {
    /// The measurement point's id on its asset.
    public let pointId: Int
    public let pointName: String
    /// The data key compared, e.g. `vel_10hz`.
    public let metric: String
    public let metricLabel: String
    public let before: WorkOrderEvidenceReading?
    /// Nil until there is a reading after the work.
    public let after: WorkOrderEvidenceReading?
    /// Once done: `fixed`, `not_fixed` or `waiting`; empty while the work is not done.
    public let verdict: String
    public let webUrl: String

    enum CodingKeys: String, CodingKey {
        case metric, before, after, verdict
        case pointId = "point_id", pointName = "point_name", metricLabel = "metric_label", webUrl = "web_url"
    }

    public init(from decoder: Decoder) throws {
        let c = try decoder.container(keyedBy: CodingKeys.self)
        func str(_ k: CodingKeys) -> String { (try? c.decode(String.self, forKey: k)) ?? "" }
        self.pointId = (try? c.decode(Int.self, forKey: .pointId)) ?? 0
        self.pointName = str(.pointName)
        self.metric = str(.metric)
        self.metricLabel = str(.metricLabel)
        self.before = (try? c.decodeIfPresent(WorkOrderEvidenceReading.self, forKey: .before)) ?? nil
        self.after = (try? c.decodeIfPresent(WorkOrderEvidenceReading.self, forKey: .after)) ?? nil
        self.verdict = str(.verdict)
        self.webUrl = str(.webUrl)
    }
}

/// One entry of a work order's history.
public struct WorkOrderEvent: Codable, Sendable {
    public let uuid: String
    /// `opened`, `reported_again`, `status`, `linked`, `check_amended` or `deleted`.
    public let kind: String
    public let fromStatus: String
    public let toStatus: String
    /// The note that opened it or reported it again.
    public let commentId: Int?
    public let createdAt: String
    /// Email of whoever did it.
    public let createdBy: String?
    /// For `linked`: the CMMS number. For `check_amended` and a status move the check caused: what changed
    /// (`answer_changed`, `reading_corrected`, `reading_replaced`, `reading_added`, `answered`, `notes_edited`,
    /// `photos_added`, `photo_removed`) or `now_passes`.
    public let note: String
    /// The change was made in the CMMS and arrived here.
    public let viaCmms: Bool

    enum CodingKeys: String, CodingKey {
        case uuid, kind, note
        case fromStatus = "from_status", toStatus = "to_status", commentId = "comment_id"
        case createdAt = "created_at", createdBy = "created_by", viaCmms = "via_cmms"
    }

    public init(from decoder: Decoder) throws {
        let c = try decoder.container(keyedBy: CodingKeys.self)
        func str(_ k: CodingKeys) -> String { (try? c.decode(String.self, forKey: k)) ?? "" }
        self.uuid = str(.uuid)
        self.kind = str(.kind)
        self.fromStatus = str(.fromStatus)
        self.toStatus = str(.toStatus)
        self.commentId = (try? c.decodeIfPresent(Int.self, forKey: .commentId)) ?? nil
        self.createdAt = str(.createdAt)
        self.createdBy = (try? c.decodeIfPresent(String.self, forKey: .createdBy)) ?? nil
        self.note = str(.note)
        self.viaCmms = (try? c.decode(Bool.self, forKey: .viaCmms)) ?? false
    }
}

/// A work order: a note on an asset's thread. Show the moves in `allowedMoves`, never work them out.
public struct WorkOrder: Codable, Sendable {
    public let uuid: String
    /// Per installation, from 1: the number people quote.
    public let number: Int
    /// The note on the asset's thread this work order is.
    public let commentId: Int
    /// The note's first line.
    public let title: String
    /// The note's rich text, media URLs absolute.
    public let body: String
    public let bodyText: String
    public let attachments: [WorkOrderAttachment]
    /// `urgent`, `normal` or `planned`.
    public let priority: String
    /// `open`, `in_progress`, `done`, `verified` or `cancelled`.
    public let status: String
    /// `manual`, `finding`, `check`, `request` or `planned`.
    public let source: String
    public let assetId: Int
    public let assetExternalId: String?
    public let assetName: String
    /// The asset type's discipline; empty when the asset has no type.
    public let discipline: String
    public let findingUuid: String?
    public let itemResponseUuid: String?
    /// Email of the assignee.
    public let assignee: String?
    public let assigneeId: Int?
    /// ISO date.
    public let dueOn: String?
    public let overdue: Bool
    /// The asset was under warranty when the work order was raised.
    public let underWarranty: Bool
    public let supplier: String
    public let doneAt: String?
    public let verifiedAt: String?
    public let createdAt: String
    public let updatedAt: String
    public let createdBy: String?
    public let evidence: [WorkOrderEvidence]
    /// `aimms`, `api` or empty until linked.
    public let cmms: String
    public let cmmsRef: String
    /// Its status in the CMMS's own words.
    public let cmmsStatus: String
    public let cmmsSyncedAt: String?
    public let cmmsError: String
    /// The statuses the caller may move it to, in the order in_progress, done, verified, open, cancelled.
    public let allowedMoves: [String]
    public let webUrl: String
    /// The history, oldest first; nil in a list (detail, create and moves only).
    public let events: [WorkOrderEvent]?

    enum CodingKeys: String, CodingKey {
        case uuid, number, title, body, attachments, priority, status, source, discipline, assignee, overdue
        case supplier, evidence, cmms, events
        case commentId = "comment_id", bodyText = "body_text"
        case assetId = "asset_id", assetExternalId = "asset_external_id", assetName = "asset_name"
        case findingUuid = "finding_uuid", itemResponseUuid = "item_response_uuid", assigneeId = "assignee_id"
        case dueOn = "due_on", underWarranty = "under_warranty", doneAt = "done_at", verifiedAt = "verified_at"
        case createdAt = "created_at", updatedAt = "updated_at", createdBy = "created_by"
        case cmmsRef = "cmms_ref", cmmsStatus = "cmms_status", cmmsSyncedAt = "cmms_synced_at", cmmsError = "cmms_error"
        case allowedMoves = "allowed_moves", webUrl = "web_url"
    }

    public init(from decoder: Decoder) throws {
        let c = try decoder.container(keyedBy: CodingKeys.self)
        func str(_ k: CodingKeys) -> String { (try? c.decode(String.self, forKey: k)) ?? "" }
        func opt(_ k: CodingKeys) -> String? { (try? c.decodeIfPresent(String.self, forKey: k)) ?? nil }
        func flag(_ k: CodingKeys) -> Bool { (try? c.decode(Bool.self, forKey: k)) ?? false }
        self.uuid = try c.decode(String.self, forKey: .uuid)
        self.number = try c.decode(Int.self, forKey: .number)
        self.commentId = (try? c.decode(Int.self, forKey: .commentId)) ?? 0
        self.title = str(.title)
        self.body = str(.body)
        self.bodyText = str(.bodyText)
        self.attachments = (try? c.decode([WorkOrderAttachment].self, forKey: .attachments)) ?? []
        self.priority = (try? c.decode(String.self, forKey: .priority)) ?? "normal"
        self.status = str(.status)
        self.source = str(.source)
        self.assetId = (try? c.decode(Int.self, forKey: .assetId)) ?? 0
        self.assetExternalId = opt(.assetExternalId)
        self.assetName = str(.assetName)
        self.discipline = str(.discipline)
        self.findingUuid = opt(.findingUuid)
        self.itemResponseUuid = opt(.itemResponseUuid)
        self.assignee = opt(.assignee)
        self.assigneeId = (try? c.decodeIfPresent(Int.self, forKey: .assigneeId)) ?? nil
        self.dueOn = opt(.dueOn)
        self.overdue = flag(.overdue)
        self.underWarranty = flag(.underWarranty)
        self.supplier = str(.supplier)
        self.doneAt = opt(.doneAt)
        self.verifiedAt = opt(.verifiedAt)
        self.createdAt = str(.createdAt)
        self.updatedAt = str(.updatedAt)
        self.createdBy = opt(.createdBy)
        self.evidence = (try? c.decode([WorkOrderEvidence].self, forKey: .evidence)) ?? []
        self.cmms = str(.cmms)
        self.cmmsRef = str(.cmmsRef)
        self.cmmsStatus = str(.cmmsStatus)
        self.cmmsSyncedAt = opt(.cmmsSyncedAt)
        self.cmmsError = str(.cmmsError)
        self.allowedMoves = (try? c.decode([String].self, forKey: .allowedMoves)) ?? []
        self.webUrl = str(.webUrl)
        self.events = (try? c.decodeIfPresent([WorkOrderEvent].self, forKey: .events)) ?? nil
    }
}

/// One page of work orders; pass `nextCursor` back as `cursor` until it is `nil`.
public struct WorkOrdersPage: Codable, Sendable {
    public let items: [WorkOrder]
    public let nextCursor: String?
    enum CodingKeys: String, CodingKey { case items; case nextCursor = "next_cursor" }
}

/// A create's answer: `created` is true when a work order was opened (201), false when the note joined one
/// already open for the same cause, or was one already (200). `workOrder` is that work order, with its events.
public struct WorkOrderCreated: Sendable {
    public let workOrder: WorkOrder
    public let created: Bool
}

public final class WorkOrders: Sendable {
    let scope: InstallationScope

    init(http: HTTPClient, installationId: Int) {
        self.scope = InstallationScope(http: http, installationId: installationId)
    }

    /// Newest first; only the active ones unless asked. `status` is `active` (open or in progress), `open`, `in_progress`, `done`, `verified`,
    /// `cancelled` or `all`; `priority` `urgent`, `normal` or `planned`; `since` an ISO 8601 datetime (then
    /// oldest change first, inclusive: dedupe on uuid).
    public func list(status: String = "active", priority: String? = nil, assetId: Int? = nil, since: String? = nil,
                     cursor: String? = nil, limit: Int = 50) async throws -> WorkOrdersPage {
        let q = [
            URLQueryItem(name: "status", value: status),
            URLQueryItem(name: "priority", value: priority),
            URLQueryItem(name: "asset_id", value: assetId.map(String.init)),
            URLQueryItem(name: "since", value: since),
            URLQueryItem(name: "cursor", value: cursor),
            URLQueryItem(name: "limit", value: String(limit)),
        ]
        return try await scope.http.get(scope.path("/work-orders/"), query: q, as: WorkOrdersPage.self)
    }

    /// One work order with its history (`events`).
    public func get(number: Int) async throws -> WorkOrder {
        try await scope.http.get(scope.path("/work-orders/\(number)/"), as: WorkOrder.self)
    }

    private struct CreateBody: Encodable {
        var comment_id: Int? = nil
        var asset_id: Int? = nil
        var body: String? = nil
        var priority: String? = nil
    }

    /// Make an existing note a work order. `priority` (`urgent`, `normal`, `planned`) is ignored from a non-staff
    /// caller, who may only raise on their own note (403 otherwise). Safe to repeat: a note already one answers 200.
    public func create(commentId: Int, priority: String? = nil) async throws -> WorkOrderCreated {
        try await create(CreateBody(comment_id: commentId, priority: priority))
    }

    /// Post `body` (rich text, as a comment's) on the asset's thread and make it a work order.
    /// Not safe to repeat: a second call posts a second note. A caller that retries posts the note itself
    /// with a uuid, then `create(commentId:)`.
    public func create(assetId: Int, body: String, priority: String? = nil) async throws -> WorkOrderCreated {
        try await create(CreateBody(asset_id: assetId, body: body, priority: priority))
    }

    private func create(_ body: CreateBody) async throws -> WorkOrderCreated {
        let (wo, status) = try await scope.http.postJSONWithStatus(scope.path("/work-orders/"), body: body, as: WorkOrder.self)
        return WorkOrderCreated(workOrder: wo, created: status == 201)
    }

    private struct StatusBody: Encodable { let status: String }

    /// Move it to one of its `allowedMoves`. Re-sending the current status is a no-op; a refused move is
    /// ``MechbaseError/validation(_:)`` (422) or ``MechbaseError/auth(_:)`` (403) with the server's reason.
    public func setStatus(number: Int, status: String) async throws -> WorkOrder {
        try await scope.http.postJSON(scope.path("/work-orders/\(number)/status/"), body: StatusBody(status: status), as: WorkOrder.self)
    }
}

/// An uploaded file for a note: put `url` in the note's `<img src>`.
public struct UploadedAttachment: Codable, Sendable {
    /// The media path, e.g. `/media/prose/…`.
    public let url: String
    /// The uploaded file's original name.
    public let name: String

    public init(from decoder: Decoder) throws {
        let c = try decoder.container(keyedBy: CodingKeys.self)
        self.url = (try? c.decode(String.self, forKey: .url)) ?? ""
        self.name = (try? c.decode(String.self, forKey: .name)) ?? ""
    }
    enum CodingKeys: String, CodingKey { case url, name }
}

/// Files for notes' rich text (a report's photo).
public final class Attachments: Sendable {
    let scope: InstallationScope

    init(http: HTTPClient, installationId: Int) {
        self.scope = InstallationScope(http: http, installationId: installationId)
    }

    /// Upload an image (JPEG, PNG, HEIC, WebP; at most 10 MB). The client-minted `uuid` makes a retry return the
    /// same file. A non-image or an oversize file is ``MechbaseError/validation(_:)``.
    public func upload(fileURL: URL, uuid: String, mimeType: String = "image/jpeg") async throws -> UploadedAttachment {
        let data = try Data(contentsOf: fileURL)
        return try await scope.http.postMultipart(
            scope.path("/attachments/"),
            fields: ["uuid": uuid],
            files: [(name: "file", filename: fileURL.lastPathComponent, mimeType: mimeType, data: data)],
            as: UploadedAttachment.self)
    }
}

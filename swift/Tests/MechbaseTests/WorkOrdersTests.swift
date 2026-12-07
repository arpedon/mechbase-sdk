import XCTest
@testable import Mechbase

/// Work orders (#572) and note attachments: paths, query, bodies, 201 vs 200, decode in full and minimal.
final class WorkOrdersTests: ParityTestCase {
    static let reading = #"{"uuid":"6f1c0000-0000-4000-8000-000000000011","point_sequence":41,"recorded_at":"2026-12-01T08:00:00Z","status":"major","value":7.1,"limit":4.5,"unit":"mm/s","display_value":0.28,"display_limit":0.18,"display_unit":"in/s","display":"0.28 in/s","level":"major"}"#
    static let full = #"""
    {"uuid":"6f1c0000-0000-4000-8000-000000000001","number":12,"comment_id":301,"title":"Fan coil leaking over the bar",
     "body":"<div>Fan coil leaking over the bar</div>","body_text":"Fan coil leaking over the bar",
     "attachments":[{"url":"https://x.test/media/prose/a.jpg","image":true,"name":"a.jpg"},{"url":"https://x.test/media/prose/b.pdf","image":false,"name":"b.pdf"}],
     "priority":"urgent","status":"done","source":"check","asset_id":5,"asset_external_id":"A-5","asset_name":"FCU 3","discipline":"hvac",
     "finding_uuid":"6f1c0000-0000-4000-8000-000000000002","item_response_uuid":"6f1c0000-0000-4000-8000-000000000003",
     "assignee":"tech@x.test","assignee_id":9,"due_on":"2026-12-12","overdue":true,"under_warranty":true,"supplier":"Daikin",
     "done_at":"2026-12-04T10:00:00Z","verified_at":null,"created_at":"2026-12-01T09:00:00Z","updated_at":"2026-12-04T10:00:00Z","created_by":"r@x.test",
     "evidence":[{"point_id":7,"point_name":"DE","metric":"vel_10hz","metric_label":"Velocity","before":\#(reading),"after":\#(reading),"verdict":"not_fixed","web_url":"https://x.test/p/7"}],
     "cmms":"api","cmms_ref":"WO-881","cmms_status":"In progress","cmms_synced_at":"2026-12-04T11:00:00Z","cmms_error":"",
     "allowed_moves":["verified","open"],"web_url":"https://x.test/7/work-orders/12/",
     "events":[{"uuid":"6f1c0000-0000-4000-8000-000000000021","kind":"opened","from_status":"","to_status":"open","comment_id":301,"created_at":"2026-12-01T09:00:00Z","created_by":"r@x.test","note":"","via_cmms":false},
               {"uuid":"6f1c0000-0000-4000-8000-000000000022","kind":"status","from_status":"in_progress","to_status":"done","comment_id":null,"created_at":"2026-12-04T10:00:00Z","created_by":null,"note":"","via_cmms":true}]}
    """#
    /// What an older or leaner server could send: identity only.
    static let minimal = #"{"uuid":"6f1c0000-0000-4000-8000-000000000001","number":3}"#

    func testDecodesFullWorkOrder() async throws {
        ParityMock.reset(reply: Self.full)
        let wo = try await inst.workOrders.get(number: 12)
        XCTAssertEqual(method, "GET")
        XCTAssertEqual(url, "\(base)/work-orders/12/")
        XCTAssertEqual(wo.number, 12)
        XCTAssertEqual(wo.commentId, 301)
        XCTAssertEqual(wo.priority, "urgent")
        XCTAssertEqual(wo.status, "done")
        XCTAssertEqual(wo.source, "check")
        XCTAssertEqual(wo.attachments.map(\.image), [true, false])
        XCTAssertEqual(wo.assigneeId, 9)
        XCTAssertEqual(wo.dueOn, "2026-12-12")
        XCTAssertTrue(wo.overdue)
        XCTAssertTrue(wo.underWarranty)
        XCTAssertEqual(wo.supplier, "Daikin")
        XCTAssertNil(wo.verifiedAt)
        XCTAssertEqual(wo.cmms, "api")
        XCTAssertEqual(wo.cmmsRef, "WO-881")
        XCTAssertEqual(wo.cmmsStatus, "In progress")
        XCTAssertEqual(wo.cmmsSyncedAt, "2026-12-04T11:00:00Z")
        XCTAssertEqual(wo.allowedMoves, ["verified", "open"])
        let ev = try XCTUnwrap(wo.evidence.first)
        XCTAssertEqual(ev.verdict, "not_fixed")
        XCTAssertEqual(ev.before?.display, "0.28 in/s")
        XCTAssertEqual(ev.before?.limit, 4.5)
        XCTAssertEqual(ev.after?.status, "major")
        XCTAssertEqual(ev.after?.pointSequence, 41)
        XCTAssertEqual(wo.events?.map(\.kind), ["opened", "status"])
        XCTAssertEqual(wo.events?.last?.toStatus, "done")
        XCTAssertNil(wo.events?.last?.commentId)
        XCTAssertTrue(wo.events?.last?.viaCmms ?? false)
    }

    func testDecodesMinimalWorkOrderWithDefaults() async throws {
        ParityMock.reset(reply: Self.minimal)
        let wo = try await inst.workOrders.get(number: 3)
        XCTAssertEqual(wo.number, 3)
        XCTAssertEqual(wo.priority, "normal")
        XCTAssertEqual(wo.status, "")
        XCTAssertEqual(wo.attachments.count, 0)
        XCTAssertEqual(wo.evidence.count, 0)
        XCTAssertEqual(wo.allowedMoves, [])
        XCTAssertFalse(wo.overdue)
        XCTAssertNil(wo.dueOn)
        XCTAssertNil(wo.events)
        XCTAssertEqual(wo.cmms, "")
    }

    func testListSendsDefaultsAndFilters() async throws {
        ParityMock.reset(reply: #"{"items":[\#(Self.minimal)],"next_cursor":null}"#)
        let first = try await inst.workOrders.list()
        XCTAssertEqual(url, "\(base)/work-orders/?status=active&limit=50")
        XCTAssertNil(first.nextCursor)

        ParityMock.reset(reply: #"{"items":[\#(Self.full)],"next_cursor":"c2"}"#)
        let page = try await inst.workOrders.list(status: "done", priority: "urgent", assetId: 5,
                                                  since: "2026-12-01T00:00:00+00:00", cursor: "c1", limit: 10)
        XCTAssertEqual(url, "\(base)/work-orders/?status=done&priority=urgent&asset_id=5&since=2026-12-01T00%3A00%3A00%2B00%3A00&cursor=c1&limit=10")
        XCTAssertEqual(page.nextCursor, "c2")
        XCTAssertEqual(page.items.first?.number, 12)
    }

    func testCreateOnCommentCreated() async throws {
        ParityMock.reset(status: 201, reply: Self.full)
        let out = try await inst.workOrders.create(commentId: 301, priority: "urgent")
        XCTAssertEqual(method, "POST")
        XCTAssertEqual(url, "\(base)/work-orders/")
        XCTAssertEqual(json["comment_id"] as? Int, 301)
        XCTAssertEqual(json["priority"] as? String, "urgent")
        XCTAssertNil(json["asset_id"])
        XCTAssertTrue(out.created)
        XCTAssertEqual(out.workOrder.number, 12)
    }

    func testCreateOnAssetJoined() async throws {
        ParityMock.reset(status: 200, reply: Self.full)
        let out = try await inst.workOrders.create(assetId: 5, body: "<div>Leak</div>")
        XCTAssertEqual(json["asset_id"] as? Int, 5)
        XCTAssertEqual(json["body"] as? String, "<div>Leak</div>")
        XCTAssertNil(json["priority"])
        XCTAssertNil(json["comment_id"])
        XCTAssertFalse(out.created)
    }

    func testSetStatusPostsBody() async throws {
        ParityMock.reset(reply: Self.full)
        _ = try await inst.workOrders.setStatus(number: 12, status: "verified")
        XCTAssertEqual(method, "POST")
        XCTAssertEqual(url, "\(base)/work-orders/12/status/")
        XCTAssertEqual(json as? [String: String], ["status": "verified"])
    }

    func testSetStatusRefusalCarriesDetail() async {
        ParityMock.reset(status: 422, reply: #"{"detail":"Cannot move from open to verified."}"#)
        await expectError({ _ = try await self.inst.workOrders.setStatus(number: 12, status: "verified") }) {
            if case .validation(let m) = $0 { return m.contains("Cannot move") } else { return false }
        }
    }

    func testAttachmentUploadIsMultipartFileAndUuid() async throws {
        let file = FileManager.default.temporaryDirectory.appendingPathComponent("leak.jpg")
        try Data([1, 2]).write(to: file)
        ParityMock.reset(status: 201, reply: #"{"url":"/media/prose/u-1.jpg","name":"leak.jpg"}"#)
        let out = try await inst.attachments.upload(fileURL: file, uuid: u1, mimeType: "image/jpeg")
        XCTAssertEqual(method, "POST")
        XCTAssertEqual(url, "\(base)/attachments/")
        XCTAssertTrue(header("Content-Type")?.hasPrefix("multipart/form-data; boundary=") ?? false)
        XCTAssertEqual(formField("uuid"), u1)
        XCTAssertTrue(bodyText.contains(#"name="file"; filename="leak.jpg""#), bodyText)
        XCTAssertTrue(bodyText.contains("Content-Type: image/jpeg"), bodyText)
        XCTAssertEqual(out.url, "/media/prose/u-1.jpg")
        XCTAssertEqual(out.name, "leak.jpg")
    }

    func testCommentAndFindingWorkOrderNumber() async throws {
        let comment = #"{"id":301,"body":"x","created_at":"2026-12-01T09:00:00Z","work_order_number":12}"#
        let older = #"{"id":302,"body":"x","created_at":"2026-12-01T09:00:00Z"}"#
        ParityMock.reset(reply: #"{"items":[\#(comment),\#(older)],"total":2,"limit":20,"offset":0}"#)
        let page = try await inst.comments.list(assetId: 5)
        XCTAssertEqual(page.items.map(\.workOrderNumber), [12, nil])

        let finding = #"{"uuid":"f-1","status":"acknowledged","created_at":"2026-12-01T09:00:00Z","updated_at":"2026-12-01T09:00:00Z","work_order_number":12}"#
        ParityMock.reset(reply: finding)
        let f = try await inst.findings.get(uuid: "f-1")
        XCTAssertEqual(f.workOrderNumber, 12)
        ParityMock.reset(reply: #"{"uuid":"f-1","status":"open","created_at":"2026-12-01T09:00:00Z","updated_at":"2026-12-01T09:00:00Z"}"#)
        let old = try await inst.findings.get(uuid: "f-1")
        XCTAssertNil(old.workOrderNumber)
    }
}

import XCTest
@testable import Mechbase

/// The build API: method, path, body, and decoding of recorded payloads (and of an older server's).
final class BuildTests: ParityTestCase {
    private let task = "3afaad53-a2b2-42c5-8926-48c5115a6200"
    private var build: Build { inst.build }

    private func answer(_ body: String, status: Int = 200) { ParityMock.reset(status: status, reply: body) }

    func testProjectsAndScheduleDecodeTheNewFields() async throws {
        answer(BuildFixture.projects)
        let projects = try await build.projects()
        XCTAssertEqual(url, "\(base)/build/projects")
        XCTAssertEqual(projects, [BuildProject(number: 1, name: "Fibre network", closedOn: nil, running: true)])

        answer(BuildFixture.schedule)
        let s = try await build.schedule(project: 1)
        XCTAssertEqual(url, "\(base)/build/schedule?project=1")
        XCTAssertEqual(s.project, BuildScheduleProject(number: 1, name: "Fibre network", running: true))
        XCTAssertEqual(s.workingDays, "1111110")
        XCTAssertEqual(s.holidays, ["2026-10-28"])
        XCTAssertEqual(s.trades, ["Plumber", "Electrician"])
        let rows = Dictionary(uniqueKeysWithValues: s.tasks.map { ($0.wbs, $0) })
        XCTAssertEqual(rows["1"]?.kind, "phase")
        XCTAssertNil(rows["1"]?.tone)
        XCTAssertEqual(rows["1.1"]?.tone, 0)
        XCTAssertEqual(rows["1.1"]?.actualStart, "2026-10-06")
        XCTAssertEqual(rows["1.1"]?.onSite, "now")
        XCTAssertEqual(rows["1.1"]?.quantity, "6")
        XCTAssertEqual(rows["1.3"]?.tone, 1)
        XCTAssertEqual(rows["1.3"]?.links, [BuildLink(predecessorUuid: "cb4f521a-7fd9-46f9-8ceb-24cb07cfd31b", kind: "FS", lagDays: 0)])

        _ = try await build.schedule()
        XCTAssertEqual(url, "\(base)/build/schedule")
    }

    func testAnOlderServersScheduleAndMeStillDecode() async throws {
        answer(BuildFixture.scheduleOld)
        let s = try await build.schedule()
        XCTAssertNil(s.project)
        XCTAssertEqual(s.workingDays, "1111110")
        XCTAssertEqual(s.trades, [])
        XCTAssertEqual(s.tasks.first?.links, [])
        XCTAssertNil(s.tasks.first?.onSite)

        answer(BuildFixture.meOld)
        let old = try await client.me()
        XCTAssertEqual(old.installations.first?.monitoring, true)
        XCTAssertEqual(old.installations.first?.projects, [])
        answer(BuildFixture.me)
        let me = try await client.me()
        XCTAssertEqual(me.installations.first?.monitoring, false)
        XCTAssertEqual(me.installations.first?.projects, [InstallationProject(number: 1, name: "Fibre network", running: true)])
    }

    func testUpdateTaskSendsOnlyTheSetFieldsAndNullsForClear() async throws {
        answer(BuildFixture.change)
        let change = try await build.updateTask(
            uuid: task, update: BuildTaskUpdate(days: 2, notes: "x", start: "2026-10-12", clear: [.deadline, .notBefore]))
        XCTAssertEqual(method, "PATCH")
        XCTAssertEqual(url, "\(base)/build/tasks/\(task)")
        XCTAssertEqual(json["days"] as? Int, 2)
        XCTAssertEqual(json["notes"] as? String, "x")
        XCTAssertEqual(json["start"] as? String, "2026-10-12")
        XCTAssertTrue(json["deadline"] is NSNull)
        XCTAssertTrue(json["not_before"] is NSNull)
        XCTAssertEqual(Set(json.keys), ["days", "notes", "start", "deadline", "not_before"])
        XCTAssertEqual(change.taskUuid, task)
        XCTAssertEqual(change.undo?.label, "1.4 Panel changed.")
        XCTAssertEqual(change.schedule.tasks.count, 5)

        _ = try await build.updateTask(uuid: task, update: BuildTaskUpdate(end: "2026-10-20"), project: 2)
        XCTAssertEqual(url, "\(base)/build/tasks/\(task)?project=2")
        XCTAssertEqual(json as? [String: String], ["end": "2026-10-20"])
    }

    func testTheOtherWritesHitTheirPaths() async throws {
        answer(BuildFixture.change)
        _ = try await build.createTask(name: "Snag", afterUuid: u1, days: 2)
        XCTAssertEqual(method, "POST")
        XCTAssertEqual(url, "\(base)/build/tasks")
        XCTAssertEqual(json["name"] as? String, "Snag")
        XCTAssertEqual(json["after_uuid"] as? String, u1)
        XCTAssertEqual(json["kind"] as? String, "task")
        XCTAssertNil(json["parent_uuid"])

        _ = try await build.deleteTask(uuid: task, project: 3)
        XCTAssertEqual(method, "DELETE")
        XCTAssertEqual(url, "\(base)/build/tasks/\(task)?project=3")

        _ = try await build.moveTask(uuid: task, op: "indent")
        XCTAssertEqual(url, "\(base)/build/tasks/\(task)/move")
        XCTAssertEqual(json as? [String: String], ["op": "indent"])

        _ = try await build.addLink(uuid: task, predecessorUuid: u2, kind: "SS", lagDays: 2)
        XCTAssertEqual(url, "\(base)/build/tasks/\(task)/links")
        XCTAssertEqual(json["predecessor_uuid"] as? String, u2)
        XCTAssertEqual(json["kind"] as? String, "SS")
        XCTAssertEqual(json["lag_days"] as? Int, 2)

        _ = try await build.removeLink(uuid: task, predecessorUuid: u2)
        XCTAssertEqual(method, "DELETE")
        XCTAssertEqual(url, "\(base)/build/tasks/\(task)/links/\(u2)")

        _ = try await build.undo(token: "tok")
        XCTAssertEqual(url, "\(base)/build/undo")
        XCTAssertEqual(json as? [String: String], ["token": "tok"])
    }

    func testRefusalsCarryTheServersReason() async throws {
        answer(#"{"detail":"1.2 already follows 1.1."}"#, status: 422)
        await expectError({ _ = try await self.build.addLink(uuid: self.task, predecessorUuid: self.u1) }) {
            if case .validation(let m) = $0 { return m.contains("already follows") }; return false
        }
        answer(BuildFixture.undo410, status: 410)
        await expectError({ _ = try await self.build.undo(token: "gone") }) {
            if case .server(410, _) = $0 { return true }; return false
        }
    }

    func testProgressPhotoAndRooms() async throws {
        answer(BuildFixture.progressPage)
        let page = try await build.progress(task: task, limit: 10)
        XCTAssertEqual(url, "\(base)/build/tasks/\(task)/progress?limit=10")
        XCTAssertEqual(page.items.first?.quantity, "1.00")
        XCTAssertNotNil(page.items.first?.zoneUuid)

        answer(BuildFixture.progressOut, status: 201)
        let entry = try await build.recordProgress(task: task, uuid: u1, zoneUuid: u2)
        XCTAssertEqual(method, "POST")
        XCTAssertEqual(url, "\(base)/build/tasks/\(task)/progress")
        XCTAssertEqual(json["uuid"] as? String, u1)
        XCTAssertEqual(json["zone_uuid"] as? String, u2)
        XCTAssertNil(json["quantity"])
        XCTAssertEqual(entry.note, "East")
        _ = try await build.recordProgress(task: task, quantity: -1)
        XCTAssertEqual(json["quantity"] as? Double, -1)

        answer(BuildFixture.photo, status: 201)
        let file = FileManager.default.temporaryDirectory.appendingPathComponent("p.jpg")
        try Data([0xFF, 0xD8]).write(to: file)
        let photo = try await build.addProgressPhoto(progressUuid: u1, fileURL: file, uuid: u3)
        XCTAssertEqual(url, "\(base)/build/progress/\(u1)/photos")
        XCTAssertEqual(formField("uuid"), u3)
        XCTAssertEqual(photo.name, "p.png")

        answer(BuildFixture.rooms)
        let grid = try await build.rooms(phase: u1, floor: 4)
        XCTAssertEqual(url, "\(base)/build/rooms?phase=\(u1)&floor=4")
        XCTAssertEqual(grid.columns.first?.name, "Piping installation")
        XCTAssertEqual(grid.done, 1)
        XCTAssertTrue(grid.rows.contains { $0.cells.contains { $0?.done == true } })
    }
}

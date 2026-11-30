import XCTest
@testable import Mechbase

final class MachineLayoutTests: XCTestCase {
    func testLayoutFieldsDecodeAndDefaultOnOlderServers() throws {
        let d = JSONDecoder()
        let a = try d.decode(Asset.self, from: Data(#"{"uuid":"a","name":"P","status":1,"body_segments":["NDE","DE"]}"#.utf8))
        let p = try d.decode(MeasurementPoint.self, from: Data(#"{"uuid":"p","name":"DE","status":1,"body_segment":1,"body_angle":90}"#.utf8))
        XCTAssertEqual(a.bodySegments, ["NDE", "DE"])
        XCTAssertEqual(p.bodySegment, 1)
        XCTAssertEqual(p.bodyAngle, 90)
        let old = try d.decode(Asset.self, from: Data(#"{"uuid":"a","name":"P","status":1}"#.utf8))
        let oldP = try d.decode(MeasurementPoint.self, from: Data(#"{"uuid":"p","name":"DE","status":1}"#.utf8))
        XCTAssertEqual(old.bodySegments, [])
        XCTAssertNil(oldP.bodySegment)
        XCTAssertNil(oldP.bodyAngle)
    }
}

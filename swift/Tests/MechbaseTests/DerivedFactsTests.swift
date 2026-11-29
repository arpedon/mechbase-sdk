import XCTest
@testable import Mechbase

/// D-064: the server states a point's layout colour and the limit a reading crossed.
final class DerivedFactsTests: XCTestCase {
    private let crossed = #"{"key":"value","value":85.0,"limit":80.0,"unit":"°C","display_value":185.0,"display_limit":176.0,"display_unit":"°F"}"#

    func testDerivedFactsDecodeAndDefaultOnOlderServers() throws {
        let d = JSONDecoder()
        let p = try d.decode(MeasurementPoint.self, from: Data(#"{"uuid":"p","name":"DE","status":4,"layout_color":3,"crossed_limit":\#(crossed)}"#.utf8))
        XCTAssertEqual(p.layoutColor, 3)
        XCTAssertEqual(p.crossedLimit, CrossedLimit(key: "value", value: 85, limit: 80, unit: "°C",
                                                    displayValue: 185, displayLimit: 176, displayUnit: "°F"))
        let old = try d.decode(MeasurementPoint.self, from: Data(#"{"uuid":"p","name":"DE","status":1}"#.utf8))
        XCTAssertNil(old.layoutColor)
        XCTAssertNil(old.crossedLimit)

        let row = #""uuid":"m","measurement_point_id":1,"status":"major","created_at":"2026-11-29T00:00:00Z""#
        let m = try d.decode(Mechbase.Measurement.self, from: Data("{\(row),\"crossed_limit\":\(crossed)}".utf8))
        XCTAssertEqual(m.crossedLimit?.displayLimit, 176)
        XCTAssertNil(try d.decode(Mechbase.Measurement.self, from: Data("{\(row),\"crossed_limit\":null}".utf8)).crossedLimit)
        XCTAssertNil(try d.decode(Mechbase.Measurement.self, from: Data("{\(row)}".utf8)).crossedLimit)
    }
}

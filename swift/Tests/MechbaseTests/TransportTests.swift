import XCTest
@testable import Mechbase

/// What the transport does with answers that aren't a plain success.
@MainActor
final class TransportTests: XCTestCase {
    var client: MechbaseClient!

    override func setUp() {
        super.setUp()
        let config = URLSessionConfiguration.ephemeral
        config.protocolClasses = [MockURLProtocol.self]
        client = MechbaseClient(token: "tok", baseURL: URL(string: "https://example.test")!,
                                session: URLSession(configuration: config))
    }
    override func tearDown() { MockURLProtocol.handler = nil; client = nil; super.tearDown() }

    func testRateLimitCarriesTheServersWait() {
        let error = HTTPClient.mapError(status: 429, data: Data(#"{"detail":"Too many requests."}"#.utf8), retryAfter: "40")
        guard case .rateLimited(_, let wait) = error else { return XCTFail("\(error)") }
        XCTAssertEqual(wait, 40)
        XCTAssertEqual(error.detail, "Too many requests.")
        guard case .rateLimited(_, let bogus) = HTTPClient.mapError(status: 429, data: Data(), retryAfter: "inf") else { return XCTFail() }
        XCTAssertNil(bogus)
    }

    func testValidationListReadsAsWords() {
        let body = #"{"detail":[{"type":"missing","loc":["body","payload","name"],"msg":"Field required"},{"loc":["query","limit"],"msg":"Input should be a valid integer"}]}"#
        XCTAssertEqual(HTTPClient.mapError(status: 422, data: Data(body.utf8)).detail,
                       "name: Field required; limit: Input should be a valid integer")
    }

    func testAGatewayErrorRetriesAReadButNeverAWrite() async throws {
        nonisolated(unsafe) var calls = 0
        MockURLProtocol.handler = { _ in
            calls += 1
            return calls == 1 ? (503, Data()) : (200, Data(#"{"user":{"id":1,"username":"u","full_name":"U U","email":"u@u"},"installations":[],"current_installation_id":null}"#.utf8))
        }
        _ = try await client.me()
        XCTAssertEqual(calls, 2)

        calls = 0
        MockURLProtocol.handler = { _ in calls += 1; return (503, Data()) }
        do {
            _ = try await client.forInstallation(id: 1).assets.create(AssetInput(name: "P"))
            XCTFail("a 503 on a write is an error")
        } catch {}
        XCTAssertEqual(calls, 1)
    }
}

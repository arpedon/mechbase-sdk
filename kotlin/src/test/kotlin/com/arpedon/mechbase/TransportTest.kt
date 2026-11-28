package com.arpedon.mechbase

import kotlinx.coroutines.runBlocking
import okhttp3.mockwebserver.MockResponse
import okhttp3.mockwebserver.MockWebServer
import org.junit.After
import org.junit.Assert.assertEquals
import org.junit.Assert.fail
import org.junit.Before
import org.junit.Test

/** What the transport does with answers that aren't a plain success. */
class TransportTest {
    private lateinit var server: MockWebServer
    private lateinit var client: MechbaseClient
    private val me = """{"user": {"id": 1, "username": "u", "full_name": "U", "email": "u@u"}, "installations": [], "current_installation_id": null}"""

    @Before fun setUp() {
        server = MockWebServer().also { it.start() }
        client = MechbaseClient(token = "tok", baseUrl = server.url("/").toString().trimEnd('/'))
        GATEWAY_RETRY_DELAYS_MS = listOf(1, 1)
    }

    @After fun tearDown() { server.shutdown() }

    @Test fun rateLimitCarriesTheServersWait() = runBlocking {
        server.enqueue(MockResponse().setResponseCode(429).setHeader("Retry-After", "40").setBody("""{"detail": "Too many requests."}"""))
        try { client.me(); fail("429 is an error") } catch (e: ServerException) {
            assertEquals(429, e.status)
            assertEquals(40L, e.retryAfterSeconds)
            assertEquals("Too many requests.", e.detail)
        }
    }

    @Test fun validationListReadsAsWords() = runBlocking {
        server.enqueue(MockResponse().setResponseCode(422).setBody(
            """{"detail": [{"type": "missing", "loc": ["body", "payload", "name"], "msg": "Field required"}, {"loc": ["query", "limit"], "msg": "Input should be a valid integer"}]}""",
        ))
        try { client.me(); fail("422 is an error") } catch (e: ValidationException) {
            assertEquals("name: Field required; limit: Input should be a valid integer", e.detail)
        }
    }

    @Test fun aGatewayErrorRetriesAReadButNeverAWrite() = runBlocking {
        server.enqueue(MockResponse().setResponseCode(503))
        server.enqueue(MockResponse().setResponseCode(200).setBody(me))
        client.me()
        assertEquals(2, server.requestCount)

        server.enqueue(MockResponse().setResponseCode(503))
        try { client.forInstallation(1).sections.create(SectionInput(name = "S")); fail("a 503 on a write is an error") } catch (e: ServerException) {
            assertEquals(503, e.status)
        }
        assertEquals(3, server.requestCount)
    }
}

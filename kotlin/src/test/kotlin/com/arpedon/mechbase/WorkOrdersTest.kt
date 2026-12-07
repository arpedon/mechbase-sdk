package com.arpedon.mechbase

import java.io.File
import kotlinx.coroutines.runBlocking
import okhttp3.mockwebserver.MockResponse
import okhttp3.mockwebserver.MockWebServer
import org.junit.After
import org.junit.Assert.assertEquals
import org.junit.Assert.assertFalse
import org.junit.Assert.assertNull
import org.junit.Assert.assertThrows
import org.junit.Assert.assertTrue
import org.junit.Before
import org.junit.Test

/** Work orders (#572) and note attachments: paths, query, bodies, 201 vs 200, decode in full and minimal. */
class WorkOrdersTest {
    private lateinit var server: MockWebServer
    private lateinit var client: MechbaseClient

    @Before fun setUp() {
        server = MockWebServer(); server.start()
        client = MechbaseClient(token = "tok", baseUrl = server.url("/").toString().trimEnd('/'))
    }
    @After fun tearDown() { server.shutdown() }

    private fun json(body: String, code: Int = 200) =
        MockResponse().setResponseCode(code).setHeader("Content-Type", "application/json").setBody(body)

    private val inst get() = client.forInstallation(7)

    private val reading = """{"uuid":"6f1c0000-0000-4000-8000-000000000011","point_sequence":41,"recorded_at":"2026-12-01T08:00:00Z",""" +
        """"status":"major","value":7.1,"limit":4.5,"unit":"mm/s","display_value":0.28,"display_limit":0.18,""" +
        """"display_unit":"in/s","display":"0.28 in/s","level":"major"}"""
    private val full = """{"uuid":"6f1c0000-0000-4000-8000-000000000001","number":12,"comment_id":301,""" +
        """"title":"Fan coil leaking over the bar","body":"<div>Fan coil leaking over the bar</div>","body_text":"Fan coil leaking over the bar",""" +
        """"attachments":[{"url":"https://x.test/media/prose/a.jpg","image":true,"name":"a.jpg"},{"url":"https://x.test/media/prose/b.pdf","image":false,"name":"b.pdf"}],""" +
        """"priority":"urgent","status":"done","source":"check","asset_id":5,"asset_external_id":"A-5","asset_name":"FCU 3","discipline":"hvac",""" +
        """"finding_uuid":"6f1c0000-0000-4000-8000-000000000002","item_response_uuid":"6f1c0000-0000-4000-8000-000000000003",""" +
        """"assignee":"tech@x.test","assignee_id":9,"due_on":"2026-12-12","overdue":true,"under_warranty":true,"supplier":"Daikin",""" +
        """"done_at":"2026-12-04T10:00:00Z","verified_at":null,"created_at":"2026-12-01T09:00:00Z","updated_at":"2026-12-04T10:00:00Z","created_by":"r@x.test",""" +
        """"evidence":[{"point_id":7,"point_name":"DE","metric":"vel_10hz","metric_label":"Velocity","before":$reading,"after":$reading,"verdict":"not_fixed","web_url":"https://x.test/p/7"}],""" +
        """"cmms":"api","cmms_ref":"WO-881","cmms_status":"In progress","cmms_synced_at":"2026-12-04T11:00:00Z","cmms_error":"",""" +
        """"allowed_moves":["verified","open"],"web_url":"https://x.test/7/work-orders/12/",""" +
        """"events":[{"uuid":"6f1c0000-0000-4000-8000-000000000021","kind":"opened","from_status":"","to_status":"open","comment_id":301,"created_at":"2026-12-01T09:00:00Z","created_by":"r@x.test","note":"","via_cmms":false},""" +
        """{"uuid":"6f1c0000-0000-4000-8000-000000000022","kind":"status","from_status":"in_progress","to_status":"done","comment_id":null,"created_at":"2026-12-04T10:00:00Z","created_by":null,"note":"","via_cmms":true}]}"""
    /** What an older or leaner server could send: identity only. */
    private val minimal = """{"uuid":"6f1c0000-0000-4000-8000-000000000001","number":3}"""

    @Test fun get_decodes_full_work_order() = runBlocking {
        server.enqueue(json(full))
        val wo = inst.workOrders.get(12)
        val rec = server.takeRequest()
        assertEquals("GET", rec.method)
        assertEquals("/api/installations/7/work-orders/12/", rec.path)
        assertEquals(12, wo.number)
        assertEquals(301, wo.commentId)
        assertEquals("urgent", wo.priority)
        assertEquals("done", wo.status)
        assertEquals("check", wo.source)
        assertEquals(listOf(true, false), wo.attachments.map { it.image })
        assertEquals(9, wo.assigneeId)
        assertEquals("2026-12-12", wo.dueOn)
        assertTrue(wo.overdue)
        assertTrue(wo.underWarranty)
        assertEquals("Daikin", wo.supplier)
        assertNull(wo.verifiedAt)
        assertEquals("api", wo.cmms)
        assertEquals("WO-881", wo.cmmsRef)
        assertEquals("In progress", wo.cmmsStatus)
        assertEquals("2026-12-04T11:00:00Z", wo.cmmsSyncedAt)
        assertEquals(listOf("verified", "open"), wo.allowedMoves)
        val ev = wo.evidence.single()
        assertEquals("not_fixed", ev.verdict)
        assertEquals("0.28 in/s", ev.before?.display)
        assertEquals(4.5, ev.before?.limit)
        assertEquals("major", ev.after?.status)
        assertEquals(41, ev.after?.pointSequence)
        assertEquals(listOf("opened", "status"), wo.events?.map { it.kind })
        assertEquals("done", wo.events?.last()?.toStatus)
        assertNull(wo.events?.last()?.commentId)
        assertTrue(wo.events!!.last().viaCmms)
    }

    @Test fun minimal_work_order_takes_defaults() = runBlocking {
        server.enqueue(json(minimal))
        val wo = inst.workOrders.get(3)
        assertEquals(3, wo.number)
        assertEquals("normal", wo.priority)
        assertEquals("", wo.status)
        assertTrue(wo.attachments.isEmpty())
        assertTrue(wo.evidence.isEmpty())
        assertTrue(wo.allowedMoves.isEmpty())
        assertFalse(wo.overdue)
        assertNull(wo.dueOn)
        assertNull(wo.events)
        assertEquals("", wo.cmms)
    }

    @Test fun list_sends_defaults_and_filters() = runBlocking {
        server.enqueue(json("""{"items":[$minimal],"next_cursor":null}"""))
        val first = inst.workOrders.list()
        assertEquals("/api/installations/7/work-orders/?status=active&limit=50", server.takeRequest().path)
        assertNull(first.nextCursor)

        server.enqueue(json("""{"items":[$full],"next_cursor":"c2"}"""))
        val page = inst.workOrders.list(
            status = "done", priority = "urgent", assetId = 5, since = "2026-12-01T00:00:00+00:00", cursor = "c1", limit = 10,
        )
        assertEquals(
            "/api/installations/7/work-orders/?status=done&priority=urgent&asset_id=5&since=2026-12-01T00%3A00%3A00%2B00%3A00&cursor=c1&limit=10",
            server.takeRequest().path,
        )
        assertEquals("c2", page.nextCursor)
        assertEquals(12, page.items.single().number)
    }

    @Test fun create_on_comment_201_is_created() = runBlocking {
        server.enqueue(json(full, 201))
        val (wo, created) = inst.workOrders.createFromComment(commentId = 301, priority = "urgent")
        val rec = server.takeRequest()
        assertEquals("POST", rec.method)
        assertEquals("/api/installations/7/work-orders/", rec.path)
        assertEquals("""{"comment_id":301,"priority":"urgent"}""", rec.body.readUtf8())
        assertTrue(created)
        assertEquals(12, wo.number)
    }

    @Test fun create_on_asset_200_is_joined() = runBlocking {
        server.enqueue(json(full, 200))
        val out = inst.workOrders.create(assetId = 5, body = "<div>Leak</div>")
        assertEquals("""{"asset_id":5,"body":"<div>Leak</div>"}""", server.takeRequest().body.readUtf8())
        assertFalse(out.created)
        assertEquals(12, out.workOrder.number)
    }

    @Test fun set_status_posts_body() = runBlocking {
        server.enqueue(json(full))
        inst.workOrders.setStatus(12, "verified")
        val rec = server.takeRequest()
        assertEquals("POST", rec.method)
        assertEquals("/api/installations/7/work-orders/12/status/", rec.path)
        assertEquals("""{"status":"verified"}""", rec.body.readUtf8())
    }

    @Test fun refused_move_carries_detail() {
        server.enqueue(json("""{"detail":"Cannot move from open to verified."}""", 422))
        val e = assertThrows(ValidationException::class.java) { runBlocking { inst.workOrders.setStatus(12, "verified") } }
        assertTrue(e.message!!.contains("Cannot move"))
    }

    @Test fun attachment_upload_is_multipart_file_and_uuid() = runBlocking {
        val file = File.createTempFile("leak", ".jpg").apply { writeBytes(byteArrayOf(1, 2)); deleteOnExit() }
        server.enqueue(json("""{"url":"/media/prose/u-1.jpg","name":"leak.jpg"}""", 201))
        val out = inst.attachments.upload(file, uuid = "6f1c0000-0000-4000-8000-000000000001", mimeType = "image/jpeg")
        val rec = server.takeRequest()
        assertEquals("POST", rec.method)
        assertEquals("/api/installations/7/attachments/", rec.path)
        assertTrue(rec.getHeader("Content-Type")!!.startsWith("multipart/form-data"))
        val body = rec.body.readUtf8()
        assertTrue(body, body.contains("name=\"uuid\""))
        assertTrue(body, body.contains("6f1c0000-0000-4000-8000-000000000001"))
        assertTrue(body, body.contains("name=\"file\"; filename=\"${file.name}\""))
        assertTrue(body, body.contains("Content-Type: image/jpeg"))
        assertEquals("/media/prose/u-1.jpg", out.url)
        assertEquals("leak.jpg", out.name)
    }

    @Test fun comment_and_finding_work_order_number() = runBlocking {
        server.enqueue(json(
            """{"items":[{"id":301,"body":"x","created_at":"2026-12-01T09:00:00Z","work_order_number":12},""" +
                """{"id":302,"body":"x","created_at":"2026-12-01T09:00:00Z"}],"total":2,"limit":20,"offset":0}""",
        ))
        assertEquals(listOf(12, null), inst.comments.list(5).items.map { it.workOrderNumber })

        val f = """{"uuid":"f-1","status":"open","created_at":"2026-12-01T09:00:00Z","updated_at":"2026-12-01T09:00:00Z""""
        server.enqueue(json("$f,\"work_order_number\":12}"))
        assertEquals(12, inst.findings.get("f-1").workOrderNumber)
        server.enqueue(json("$f}"))
        assertNull(inst.findings.get("f-1").workOrderNumber)
    }
}

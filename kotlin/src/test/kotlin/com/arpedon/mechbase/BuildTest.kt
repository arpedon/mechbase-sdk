package com.arpedon.mechbase

import kotlinx.coroutines.runBlocking
import kotlinx.serialization.json.Json
import kotlinx.serialization.json.JsonNull
import kotlinx.serialization.json.JsonObject
import kotlinx.serialization.json.int
import kotlinx.serialization.json.jsonObject
import kotlinx.serialization.json.jsonPrimitive
import okhttp3.mockwebserver.RecordedRequest
import org.junit.Assert.assertEquals
import org.junit.Assert.assertNull
import org.junit.Assert.assertTrue
import org.junit.Test
import java.io.File

/** The build API: method, path, body, and decoding of recorded payloads (and of an older server's). */
class BuildTest : ApiTest() {
    private val task = "3afaad53-a2b2-42c5-8926-48c5115a6200"
    private val build get() = inst.build
    private val base = "/api/installations/7/build"

    private fun RecordedRequest.json(): JsonObject = Json.parseToJsonElement(body.readUtf8()).jsonObject
    private fun JsonObject.s(k: String) = getValue(k).jsonPrimitive.content

    @Test fun projectsAndScheduleDecodeTheNewFields() = runBlocking {
        reply(BuildFixture.projects)
        assertEquals(listOf(BuildProject(1, "Fibre network", null, true)), build.projects())
        assertRequest("GET $base/projects")

        reply(BuildFixture.schedule)
        val s = build.schedule(project = 1)
        assertRequest("GET $base/schedule?project=1")
        assertEquals(BuildScheduleProject(1, "Fibre network", true), s.project)
        assertEquals("1111110", s.workingDays)
        assertEquals(listOf("2026-10-28"), s.holidays)
        assertEquals(listOf("Plumber", "Electrician"), s.trades)
        val rows = s.tasks.associateBy { it.wbs }
        assertEquals("phase", rows.getValue("1").kind)
        assertNull(rows.getValue("1").tone)
        assertEquals(0, rows.getValue("1.1").tone)
        assertEquals("2026-10-06", rows.getValue("1.1").actualStart)
        assertEquals("now", rows.getValue("1.1").onSite)
        assertEquals("6", rows.getValue("1.1").quantity)
        assertEquals(1, rows.getValue("1.3").tone)
        assertEquals(listOf(BuildLink("cb4f521a-7fd9-46f9-8ceb-24cb07cfd31b", "FS", 0)), rows.getValue("1.3").links)

        reply(BuildFixture.schedule)
        build.schedule()
        assertRequest("GET $base/schedule")
        Unit
    }

    @Test fun anOlderServersScheduleAndMeStillDecode() = runBlocking {
        reply(BuildFixture.scheduleOld)
        val s = build.schedule()
        take()
        assertNull(s.project)
        assertEquals("1111110", s.workingDays)
        assertEquals(emptyList<String>(), s.trades)
        assertEquals(emptyList<BuildLink>(), s.tasks.first().links)
        assertNull(s.tasks.first().onSite)

        reply(BuildFixture.meOld)
        val old = client.me().installations.first()
        take()
        assertEquals(true, old.monitoring)
        assertEquals(emptyList<InstallationProject>(), old.projects)
        reply(BuildFixture.me)
        val me = client.me().installations.first()
        take()
        assertEquals(false, me.monitoring)
        assertEquals(listOf(InstallationProject(1, "Fibre network", true)), me.projects)
    }

    @Test fun updateTaskSendsOnlyTheSetFieldsAndNullsForClear() = runBlocking {
        reply(BuildFixture.change)
        val change = build.updateTask(
            task,
            BuildTaskUpdate(days = 2, notes = "x", start = "2026-10-12", clear = setOf(BuildTaskField.DEADLINE, BuildTaskField.NOT_BEFORE)),
        )
        val r = take()
        assertEquals("PATCH $base/tasks/$task", r.line())
        val body = r.json()
        assertEquals(setOf("days", "notes", "start", "deadline", "not_before"), body.keys)
        assertEquals(2, body.getValue("days").jsonPrimitive.int)
        assertEquals("x", body.s("notes"))
        assertEquals("2026-10-12", body.s("start"))
        assertEquals(JsonNull, body["deadline"])
        assertEquals(JsonNull, body["not_before"])
        assertEquals(task, change.taskUuid)
        assertEquals("1.4 Panel changed.", change.undo?.label)
        assertEquals(5, change.schedule.tasks.size)

        reply(BuildFixture.change)
        build.updateTask(task, BuildTaskUpdate(end = "2026-10-20"), project = 2)
        assertRequest("PATCH $base/tasks/$task?project=2", """{"end":"2026-10-20"}""")
        Unit
    }

    @Test fun theOtherWritesHitTheirPaths() = runBlocking {
        repeat(6) { reply(BuildFixture.change) }
        build.createTask("Snag", afterUuid = u1, days = 2)
        assertRequest("POST $base/tasks", """{"name":"Snag","after_uuid":"$u1","kind":"task","trade":"","days":2}""")

        build.deleteTask(task, project = 3)
        assertRequest("DELETE $base/tasks/$task?project=3")

        build.moveTask(task, "indent")
        assertRequest("POST $base/tasks/$task/move", """{"op":"indent"}""")

        build.addLink(task, u2, kind = "SS", lagDays = 2, project = 4)
        assertRequest("POST $base/tasks/$task/links?project=4", """{"predecessor_uuid":"$u2","kind":"SS","lag_days":2}""")

        build.removeLink(task, u2)
        assertRequest("DELETE $base/tasks/$task/links/$u2")

        build.undo("tok")
        assertRequest("POST $base/undo", """{"token":"tok"}""")
        Unit
    }

    @Test fun refusalsCarryTheServersReason() {
        val refused = assertFails<ValidationException>(422) { build.addLink(task, u1) }
        assertTrue(refused.message!!.startsWith("422"))
        reply(BuildFixture.undo410, 410)
        val gone = runCatching { runBlocking { build.undo("gone") } }.exceptionOrNull() as ServerException
        take()
        assertEquals(410, gone.status)
        assertTrue(gone.message!!.contains("expired"))
    }

    @Test fun progressPhotoAndRooms() = runBlocking {
        reply(BuildFixture.progressPage)
        val page = build.progress(task, limit = 10)
        assertRequest("GET $base/tasks/$task/progress?limit=10")
        assertEquals("1.00", page.items.first().quantity)
        assertTrue(page.items.first().zoneUuid != null)

        reply(BuildFixture.progressOut, 201)
        val entry = build.recordProgress(task, uuid = u1, zoneUuid = u2)
        assertRequest("POST $base/tasks/$task/progress", """{"uuid":"$u1","zone_uuid":"$u2","note":""}""")
        assertEquals("East", entry.note)
        reply(BuildFixture.progressOut, 201)
        build.recordProgress(task, quantity = -1.0)
        assertRequest("POST $base/tasks/$task/progress", """{"quantity":-1.0,"note":""}""")

        reply(BuildFixture.photo, 201)
        val file = File.createTempFile("photo", ".jpg").apply { writeBytes(byteArrayOf(0xFF.toByte(), 0xD8.toByte())); deleteOnExit() }
        val photo = build.addProgressPhoto(u1, file, uuid = u3)
        val r = take()
        assertEquals("POST $base/progress/$u1/photos", r.line())
        assertTrue(r.body.readUtf8().contains(u3))
        assertEquals("p.png", photo.name)

        reply(BuildFixture.rooms)
        val grid = build.rooms(phase = u1, floor = 4)
        assertRequest("GET $base/rooms?phase=$u1&floor=4")
        assertEquals("Piping installation", grid.columns.first().name)
        assertEquals(1, grid.done)
        assertTrue(grid.rows.any { row -> row.cells.any { it?.done == true } })
    }
}

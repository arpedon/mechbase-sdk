package com.arpedon.mechbase

import kotlinx.serialization.SerialName
import kotlinx.serialization.Serializable
import kotlinx.serialization.builtins.ListSerializer
import kotlinx.serialization.json.JsonNull
import kotlinx.serialization.json.JsonObject
import kotlinx.serialization.json.JsonPrimitive
import kotlinx.serialization.json.buildJsonObject
import kotlinx.serialization.json.put
import java.io.File

// Construction works (`/installations/{id}/build/`): a project's schedule, its changes with Undo,
// the progress log and the room grid. Staff only: the server answers 404 to anyone else.
// Every call acts on the installation's open project unless `project` names one by its number.
// Dates are ISO `yyyy-MM-dd` strings; quantities are the server's decimal strings ("1.50").

/** One of the installation's projects; [number] is what `project` takes. */
@Serializable
data class BuildProject(
    val number: Int,
    val name: String,
    @SerialName("closed_on") val closedOn: String? = null,
    val running: Boolean = false,
)

/** One incoming link: the task follows [predecessorUuid], `FS` (finish to start) or `SS`, [lagDays] working days after. */
@Serializable
data class BuildLink(
    @SerialName("predecessor_uuid") val predecessorUuid: String,
    val kind: String = "FS",
    @SerialName("lag_days") val lagDays: Int = 0,
)

/** One row of the schedule: the task as typed, then what the schedule makes of it. */
@Serializable
data class BuildTask(
    val uuid: String,
    val wbs: String,
    val name: String = "",
    /** `phase`, `task` or `milestone`. */
    val kind: String,
    @SerialName("parent_uuid") val parentUuid: String? = null,
    val trade: String = "",
    @SerialName("section_id") val sectionId: Int? = null,
    @SerialName("section_name") val sectionName: String = "",
    @SerialName("zone_uuid") val zoneUuid: String? = null,
    @SerialName("zone_name") val zoneName: String = "",
    val quantity: String? = null,
    val unit: String = "",
    @SerialName("by_zone") val byZone: Boolean = false,
    @SerialName("room_types") val roomTypes: List<String> = emptyList(),
    val days: Int = 0,
    /** The workbook's notation ("3.5, 3.6SS+2"); [links] has the same by uuid. */
    val predecessors: String = "",
    @SerialName("not_before") val notBefore: String? = null,
    @SerialName("fixed_start") val fixedStart: String? = null,
    val deadline: String? = null,
    val notes: String = "",
    val crew: Int? = null,
    @SerialName("marked_done") val markedDone: Boolean = false,
    val start: String,
    val end: String,
    val percent: Double = 0.0,
    @SerialName("done_quantity") val doneQuantity: String? = null,
    /** `not_started`, `in_progress`, `done` or `late`. */
    val status: String = "",
    val critical: Boolean = false,
    val conflict: Boolean = false,
    @SerialName("misses_deadline") val missesDeadline: Boolean = false,
    @SerialName("slack_days") val slackDays: Int = 0,
    @SerialName("late_end") val lateEnd: String? = null,
    @SerialName("baseline_start") val baselineStart: String? = null,
    @SerialName("baseline_end") val baselineEnd: String? = null,
    @SerialName("forecast_end") val forecastEnd: String? = null,
    @SerialName("slip_days") val slipDays: Int = 0,
    /** The links [predecessors] writes, by uuid; empty on servers that predate them. */
    val links: List<BuildLink> = emptyList(),
    /** The trade's identity colour, 0 to 9 (its place in [BuildSchedule.trades]); null with no trade. */
    val tone: Int? = null,
    /** The day its first progress was logged. */
    @SerialName("actual_start") val actualStart: String? = null,
    /** On Today on site: `now` (begun or due, not done), `soon` (starting within the week), else null. */
    @SerialName("on_site") val onSite: String? = null,
)

/** The project a schedule belongs to. */
@Serializable
data class BuildScheduleProject(val number: Int, val name: String, val running: Boolean = false)

/** The works schedule, worked out on the request: every task in WBS order. */
@Serializable
data class BuildSchedule(
    /** Null on servers that predate it. */
    val project: BuildScheduleProject? = null,
    /** The site week, Monday first: `1` a working day ("1111110"). */
    @SerialName("working_days") val workingDays: String = "1111110",
    val holidays: List<String> = emptyList(),
    /** The trades in order of first appearance: a task's [BuildTask.tone] is its place here, modulo 10. */
    val trades: List<String> = emptyList(),
    val today: String,
    val start: String? = null,
    val end: String? = null,
    val percent: Double = 0.0,
    @SerialName("planned_percent") val plannedPercent: Double? = null,
    @SerialName("forecast_end") val forecastEnd: String? = null,
    @SerialName("slip_days") val slipDays: Int = 0,
    @SerialName("baseline_on") val baselineOn: String? = null,
    @SerialName("baseline_end") val baselineEnd: String? = null,
    val tasks: List<BuildTask>,
)

/** Pass [token] to [Build.undo] within ten minutes; [label] says what it puts back. */
@Serializable
data class BuildUndo(val token: String, val label: String = "")

/** A change's answer: the whole schedule as it now stands, the task it made or moved (null after a delete or an undo), and its Undo. */
@Serializable
data class BuildChange(
    val schedule: BuildSchedule,
    @SerialName("task_uuid") val taskUuid: String? = null,
    val undo: BuildUndo? = null,
)

/** The [BuildTaskUpdate] fields that take a null: [BuildTaskUpdate.clear] sends null for them. */
enum class BuildTaskField(val key: String) {
    QUANTITY("quantity"), CREW("crew"), DEADLINE("deadline"), NOT_BEFORE("not_before"), FIXED_START("fixed_start"),
}

/**
 * What [Build.updateTask] changes: only the non-null fields are sent. [start] moves the bar (it becomes its
 * "not before"), [end] sets its days from the start: a drag. A blank text clears it; [clear] sends null.
 */
data class BuildTaskUpdate(
    val name: String? = null,
    val trade: String? = null,
    val days: Int? = null,
    val quantity: Double? = null,
    val unit: String? = null,
    val crew: Int? = null,
    val notBefore: String? = null,
    val fixedStart: String? = null,
    val deadline: String? = null,
    val notes: String? = null,
    /** The workbook's notation, "3.5, 3.6SS+2"; "" removes every link. */
    val predecessors: String? = null,
    val start: String? = null,
    val end: String? = null,
    val clear: Set<BuildTaskField> = emptySet(),
) {
    internal fun toJson(): JsonObject = buildJsonObject {
        name?.let { put("name", it) }
        trade?.let { put("trade", it) }
        days?.let { put("days", it) }
        quantity?.let { put("quantity", it) }
        unit?.let { put("unit", it) }
        crew?.let { put("crew", it) }
        notBefore?.let { put("not_before", it) }
        fixedStart?.let { put("fixed_start", it) }
        deadline?.let { put("deadline", it) }
        notes?.let { put("notes", it) }
        predecessors?.let { put("predecessors", it) }
        start?.let { put("start", it) }
        end?.let { put("end", it) }
        clear.forEach { put(it.key, JsonNull) }
    }
}

/** One entry of a task's progress log: a minus [quantity] corrects, none marked the task done. */
@Serializable
data class BuildProgress(
    val uuid: String,
    @SerialName("task_uuid") val taskUuid: String,
    val quantity: String? = null,
    @SerialName("done_on") val doneOn: String,
    @SerialName("zone_uuid") val zoneUuid: String? = null,
    val note: String = "",
    @SerialName("created_by") val createdBy: String = "",
    @SerialName("created_at") val createdAt: String,
    @SerialName("photo_urls") val photoUrls: List<String> = emptyList(),
)

/** One page of a task's progress log, newest first. */
@Serializable
data class BuildProgressPage(
    val items: List<BuildProgress>,
    val total: Int = 0,
    val limit: Int = 0,
    val offset: Int = 0,
)

/** One room's tick on one activity; [done] false and no day when not ticked. */
@Serializable
data class BuildRoomCell(
    @SerialName("task_uuid") val taskUuid: String,
    val done: Boolean = false,
    @SerialName("done_on") val doneOn: String? = null,
)

/** An activity ticked off room by room: its tasks of that name and trade. */
@Serializable
data class BuildRoomColumn(
    val name: String,
    val trade: String = "",
    @SerialName("task_uuids") val taskUuids: List<String> = emptyList(),
    val done: Int = 0,
    val total: Int = 0,
)

/** A room; [cells] line up with the grid's columns, null where the activity does not count it. */
@Serializable
data class BuildRoomRow(
    @SerialName("zone_uuid") val zoneUuid: String,
    val name: String,
    @SerialName("section_id") val sectionId: Int? = null,
    @SerialName("section_name") val sectionName: String = "",
    @SerialName("zone_type") val zoneType: String = "",
    val cells: List<BuildRoomCell?> = emptyList(),
    val done: Int = 0,
    val total: Int = 0,
)

@Serializable
data class BuildRoomGrid(
    val columns: List<BuildRoomColumn>,
    val rows: List<BuildRoomRow>,
    val done: Int = 0,
    val total: Int = 0,
)

/** A project's works: the schedule and its changes, the progress log and the room grid. */
class Build internal constructor(private val http: Http, private val installationId: Int) {
    private fun path(suffix: String) = installationPath(installationId, "/build$suffix")

    // ponytail: postJson takes no params, so the project rides on the path.
    private fun at(suffix: String, project: Int?) = path(suffix) + (project?.let { "?project=$it" } ?: "")

    /** Every project on the installation, running or closed; empty when it has none. */
    suspend fun projects(): List<BuildProject> =
        http.getJson(path("/projects"), null, ListSerializer(BuildProject.serializer()))

    suspend fun schedule(project: Int? = null): BuildSchedule =
        http.getJson(path("/schedule"), mapOf("project" to project), BuildSchedule.serializer())

    /** Change a task, all or none: a refusal throws [ValidationException] with the server's reason. */
    suspend fun updateTask(uuid: String, update: BuildTaskUpdate, project: Int? = null): BuildChange =
        http.sendJson("PATCH", path("/tasks/$uuid"), update.toJson(), mapOf("project" to project), BuildChange.serializer())

    /**
     * A new row right after [afterUuid] (the rows after it move down), else last in the phase [parentUuid],
     * else last on the schedule. [kind] is `task` or `milestone`.
     */
    suspend fun createTask(
        name: String,
        afterUuid: String? = null,
        parentUuid: String? = null,
        kind: String = "task",
        trade: String = "",
        days: Int? = null,
        project: Int? = null,
    ): BuildChange = http.postJson(
        at("/tasks", project),
        buildJsonObject {
            put("name", name)
            afterUuid?.let { put("after_uuid", it) }
            parentUuid?.let { put("parent_uuid", it) }
            put("kind", kind)
            put("trade", trade)
            days?.let { put("days", it) }
        },
        BuildChange.serializer(),
    )

    /** The row goes with its links, progress and photos; [BuildChange.undo] brings it all back. */
    suspend fun deleteTask(uuid: String, project: Int? = null): BuildChange =
        http.sendJson("DELETE", path("/tasks/$uuid"), null, mapOf("project" to project), BuildChange.serializer())

    /** [op]: `up`, `down`, `indent` (into the phase above) or `outdent` (out of its phase). */
    suspend fun moveTask(uuid: String, op: String, project: Int? = null): BuildChange =
        http.postJson(at("/tasks/$uuid/move", project), JsonObject(mapOf("op" to JsonPrimitive(op))), BuildChange.serializer())

    /** The task follows [predecessorUuid] ([kind] `FS` or `SS`); a duplicate or a loop is refused (422). */
    suspend fun addLink(
        uuid: String,
        predecessorUuid: String,
        kind: String = "FS",
        lagDays: Int = 0,
        project: Int? = null,
    ): BuildChange = http.postJson(
        at("/tasks/$uuid/links", project),
        buildJsonObject {
            put("predecessor_uuid", predecessorUuid)
            put("kind", kind)
            put("lag_days", lagDays)
        },
        BuildChange.serializer(),
    )

    suspend fun removeLink(uuid: String, predecessorUuid: String, project: Int? = null): BuildChange =
        http.sendJson(
            "DELETE", path("/tasks/$uuid/links/$predecessorUuid"), null, mapOf("project" to project), BuildChange.serializer(),
        )

    /** Put a change back. Expired or undone already: [ServerException] with 410; changed since: [ValidationException]. */
    suspend fun undo(token: String, project: Int? = null): BuildChange =
        http.postJson(at("/undo", project), JsonObject(mapOf("token" to JsonPrimitive(token))), BuildChange.serializer())

    /** A task's progress log, newest first. */
    suspend fun progress(task: String, limit: Int? = null, offset: Int? = null, project: Int? = null): BuildProgressPage =
        http.getJson(
            path("/tasks/$task/progress"),
            mapOf("limit" to limit, "offset" to offset, "project" to project),
            BuildProgressPage.serializer(),
        )

    /**
     * Append to the log: a count (a minus corrects), none to mark a task without quantity done, or [zoneUuid]
     * with 1 / -1 to tick a room. Pass a client-minted [uuid] so a retry returns the same entry.
     */
    suspend fun recordProgress(
        task: String,
        uuid: String? = null,
        quantity: Double? = null,
        doneOn: String? = null,
        zoneUuid: String? = null,
        note: String = "",
        project: Int? = null,
    ): BuildProgress = http.postJson(
        at("/tasks/$task/progress", project),
        buildJsonObject {
            uuid?.let { put("uuid", it) }
            quantity?.let { put("quantity", it) }
            doneOn?.let { put("done_on", it) }
            zoneUuid?.let { put("zone_uuid", it) }
            put("note", note)
        },
        BuildProgress.serializer(),
    )

    /** Add a photo to a progress entry; a client-minted [uuid] makes retries safe. */
    suspend fun addProgressPhoto(progressUuid: String, file: File, uuid: String? = null, project: Int? = null): FileAttachment =
        http.postFile(
            at("/progress/$progressUuid/photos", project),
            listOf(MultipartFile("file", file.name, file)),
            FileAttachment.serializer(),
            if (uuid != null) mapOf("uuid" to uuid) else emptyMap(),
        )

    /** The room grid; [phase] is a phase task's uuid, [floor] a section's `section_id`. */
    suspend fun rooms(phase: String? = null, floor: Int? = null, project: Int? = null): BuildRoomGrid =
        http.getJson(path("/rooms"), mapOf("phase" to phase, "floor" to floor, "project" to project), BuildRoomGrid.serializer())
}

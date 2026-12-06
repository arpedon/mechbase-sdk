package com.arpedon.mechbase

import java.io.File
import kotlinx.serialization.SerialName
import kotlinx.serialization.Serializable

/** A file or photo in a work order's note, in order. [url] is absolute. */
@Serializable
data class WorkOrderAttachment(
    val url: String = "",
    val image: Boolean = false,
    val name: String = "",
)

/**
 * One reading of a work order's evidence. Values are native ([unit]); `display*` are in the viewer's unit, and
 * [display] is the string to show ("7.1 mm/s"), never recomputed.
 */
@Serializable
data class WorkOrderEvidenceReading(
    val uuid: String = "",
    /** The reading's number on its point; null when none. */
    @SerialName("point_sequence") val pointSequence: Int? = null,
    @SerialName("recorded_at") val recordedAt: String = "",
    /** `good`, `elevated`, `minor` or `major`. */
    val status: String = "",
    val value: Double? = null,
    /** The alarm limit it is past (the before reading only), native unit. */
    val limit: Double? = null,
    val unit: String = "",
    @SerialName("display_value") val displayValue: Double? = null,
    @SerialName("display_limit") val displayLimit: Double? = null,
    @SerialName("display_unit") val displayUnit: String = "",
    val display: String = "",
    /** `minor` or `major`: which limit is past; empty when none. */
    val level: String = "",
)

/** A point the work order's note references, with the reading it was raised on and, once done, the first since. */
@Serializable
data class WorkOrderEvidence(
    /** The measurement point's id on its asset. */
    @SerialName("point_id") val pointId: Int = 0,
    @SerialName("point_name") val pointName: String = "",
    /** The data key compared, e.g. `vel_10hz`. */
    val metric: String = "",
    @SerialName("metric_label") val metricLabel: String = "",
    val before: WorkOrderEvidenceReading? = null,
    /** Null until there is a reading after the work. */
    val after: WorkOrderEvidenceReading? = null,
    /** Once done: `fixed`, `not_fixed` or `waiting`; empty while the work is not done. */
    val verdict: String = "",
    @SerialName("web_url") val webUrl: String = "",
)

/** One entry of a work order's history. */
@Serializable
data class WorkOrderEvent(
    val uuid: String = "",
    /** `opened`, `reported_again`, `status`, `linked`, `check_amended` or `deleted`. */
    val kind: String = "",
    @SerialName("from_status") val fromStatus: String = "",
    @SerialName("to_status") val toStatus: String = "",
    /** The note that opened it or reported it again. */
    @SerialName("comment_id") val commentId: Int? = null,
    @SerialName("created_at") val createdAt: String = "",
    /** Email of whoever did it. */
    @SerialName("created_by") val createdBy: String? = null,
    /**
     * For `linked`: the CMMS number. For `check_amended` and a status move the check caused: what changed
     * (`answer_changed`, `reading_corrected`, `reading_replaced`, `reading_added`, `answered`, `notes_edited`,
     * `photos_added`, `photo_removed`) or `now_passes`.
     */
    val note: String = "",
    /** The change was made in the CMMS and arrived here. */
    @SerialName("via_cmms") val viaCmms: Boolean = false,
)

/** A work order: a note on an asset's thread. Show the moves in [allowedMoves], never work them out. */
@Serializable
data class WorkOrder(
    val uuid: String,
    /** Per installation, from 1: the number people quote. */
    val number: Int,
    /** The note on the asset's thread this work order is. */
    @SerialName("comment_id") val commentId: Int = 0,
    /** The note's first line. */
    val title: String = "",
    /** The note's rich text, media URLs absolute. */
    val body: String = "",
    @SerialName("body_text") val bodyText: String = "",
    val attachments: List<WorkOrderAttachment> = emptyList(),
    /** `urgent`, `normal` or `planned`. */
    val priority: String = "normal",
    /** `open`, `in_progress`, `done`, `verified` or `cancelled`. */
    val status: String = "",
    /** `manual`, `finding`, `check`, `request` or `planned`. */
    val source: String = "",
    @SerialName("asset_id") val assetId: Int = 0,
    @SerialName("asset_external_id") val assetExternalId: String? = null,
    @SerialName("asset_name") val assetName: String = "",
    /** The asset type's discipline; empty when the asset has no type. */
    val discipline: String = "",
    @SerialName("finding_uuid") val findingUuid: String? = null,
    @SerialName("item_response_uuid") val itemResponseUuid: String? = null,
    /** Email of the assignee. */
    val assignee: String? = null,
    @SerialName("assignee_id") val assigneeId: Int? = null,
    /** ISO date. */
    @SerialName("due_on") val dueOn: String? = null,
    val overdue: Boolean = false,
    /** The asset was under warranty when the work order was raised. */
    @SerialName("under_warranty") val underWarranty: Boolean = false,
    val supplier: String = "",
    @SerialName("done_at") val doneAt: String? = null,
    @SerialName("verified_at") val verifiedAt: String? = null,
    @SerialName("created_at") val createdAt: String = "",
    @SerialName("updated_at") val updatedAt: String = "",
    @SerialName("created_by") val createdBy: String? = null,
    val evidence: List<WorkOrderEvidence> = emptyList(),
    /** `aimms`, `api` or empty until linked. */
    val cmms: String = "",
    @SerialName("cmms_ref") val cmmsRef: String = "",
    /** Its status in the CMMS's own words. */
    @SerialName("cmms_status") val cmmsStatus: String = "",
    @SerialName("cmms_synced_at") val cmmsSyncedAt: String? = null,
    @SerialName("cmms_error") val cmmsError: String = "",
    /** The statuses the caller may move it to, in the order in_progress, done, verified, open, cancelled. */
    @SerialName("allowed_moves") val allowedMoves: List<String> = emptyList(),
    @SerialName("web_url") val webUrl: String = "",
    /** The history, oldest first; null in a list (detail, create and moves only). */
    val events: List<WorkOrderEvent>? = null,
)

/** One page of work orders; pass [nextCursor] back as `cursor` until it is null. */
@Serializable
data class WorkOrdersPage(
    val items: List<WorkOrder> = emptyList(),
    @SerialName("next_cursor") val nextCursor: String? = null,
)

/**
 * A create's answer: [created] is true when a work order was opened (201), false when the note joined one already
 * open for the same cause, or was one already (200). [workOrder] is that work order, with its events.
 */
data class WorkOrderCreated(val workOrder: WorkOrder, val created: Boolean)

@Serializable
private data class WorkOrderBody(
    @SerialName("comment_id") val commentId: Int? = null,
    @SerialName("asset_id") val assetId: Int? = null,
    val body: String? = null,
    val priority: String? = null,
)

@Serializable
private data class WorkOrderStatusBody(val status: String)

class WorkOrders internal constructor(
    private val http: Http,
    private val installationId: Int,
) {
    private fun path(suffix: String) = installationPath(installationId, "/work-orders$suffix")

    /**
     * Newest first; only the active ones unless asked. [status] is `active` (open or in progress), `open`, `in_progress`, `done`, `verified`,
     * `cancelled` or `all`; [priority] `urgent`, `normal` or `planned`; [since] an ISO 8601 datetime (then oldest
     * change first, inclusive: dedupe on uuid).
     */
    suspend fun list(
        status: String = "active",
        priority: String? = null,
        assetId: Int? = null,
        since: String? = null,
        cursor: String? = null,
        limit: Int = 50,
    ): WorkOrdersPage = http.getJson(
        path("/"),
        mapOf(
            "status" to status, "priority" to priority, "asset_id" to assetId,
            "since" to since, "cursor" to cursor, "limit" to limit,
        ),
        WorkOrdersPage.serializer(),
    )

    /** One work order with its history ([WorkOrder.events]). */
    suspend fun get(number: Int): WorkOrder = http.getJson(path("/$number/"), null, WorkOrder.serializer())

    /**
     * Make an existing note a work order. [priority] (`urgent`, `normal`, `planned`) is ignored from a non-staff
     * caller, who may only raise on their own note ([AuthException] otherwise). Safe to repeat: a note already one
     * answers 200.
     */
    suspend fun createFromComment(commentId: Int, priority: String? = null): WorkOrderCreated =
        create(WorkOrderBody(commentId = commentId, priority = priority))

    /**
     * Post [body] (rich text, as a comment's) on the asset's thread and make it a work order. Not safe to repeat: a
     * second call posts a second note. A caller that retries posts the note itself with a uuid, then
     * [createFromComment].
     */
    suspend fun create(assetId: Int, body: String, priority: String? = null): WorkOrderCreated =
        create(WorkOrderBody(assetId = assetId, body = body, priority = priority))

    private suspend fun create(body: WorkOrderBody): WorkOrderCreated {
        val (workOrder, code) = http.postJsonWithStatus(
            path("/"), SDK_JSON.encodeToJsonElement(WorkOrderBody.serializer(), body), WorkOrder.serializer(),
        )
        return WorkOrderCreated(workOrder, code == 201)
    }

    /**
     * Move it to one of its [WorkOrder.allowedMoves]. Re-sending the current status is a no-op; a refused move is
     * [ValidationException] (422) or [AuthException] (403) with the server's reason.
     */
    suspend fun setStatus(number: Int, status: String): WorkOrder =
        http.postJson(
            path("/$number/status/"),
            SDK_JSON.encodeToJsonElement(WorkOrderStatusBody.serializer(), WorkOrderStatusBody(status)),
            WorkOrder.serializer(),
        )
}

/** An uploaded file for a note: put [url] in the note's `<img src>`. */
@Serializable
data class UploadedAttachment(
    /** The media path, e.g. `/media/prose/…`. */
    val url: String = "",
    /** The uploaded file's original name. */
    val name: String = "",
)

/** Files for notes' rich text (a report's photo). */
class Attachments internal constructor(
    private val http: Http,
    private val installationId: Int,
) {
    /**
     * Upload an image (JPEG, PNG, HEIC, WebP; at most 10 MB). The client-minted [uuid] makes a retry return the same
     * file. A non-image or an oversize file is [ValidationException].
     */
    suspend fun upload(file: File, uuid: String, mimeType: String = "image/jpeg"): UploadedAttachment =
        http.postFile(
            installationPath(installationId, "/attachments/"),
            listOf(MultipartFile("file", file.name, file, mimeType)),
            UploadedAttachment.serializer(),
            mapOf("uuid" to uuid),
        )
}

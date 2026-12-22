package mechbase

import (
	"context"
	"fmt"
	"io"
	"net/http"
	"net/url"
	"time"
)

// WorkOrderAttachment is a file or photo in a work order's note; URL is absolute.
type WorkOrderAttachment struct {
	URL   string `json:"url"`
	Image bool   `json:"image"`
	Name  string `json:"name"`
}

// WorkOrderAlarm is the asset status change a work order answers.
type WorkOrderAlarm struct {
	EventID        int       `json:"event_id"`
	At             time.Time `json:"at"`
	Status         string    `json:"status"`       // elevated | minor | major
	TriggerType    string    `json:"trigger_type"` // measurement | inspection | ""
	TriggerPointID *int      `json:"trigger_point_id"`
	TriggerName    string    `json:"trigger_name"`
	TriggerReason  string    `json:"trigger_reason"`
}

// WorkOrderReading is one reading of a work order's evidence. Value and Limit
// are in Unit, the point's native unit; Display is the string to show.
type WorkOrderReading struct {
	UUID          string    `json:"uuid"`
	PointSequence *int      `json:"point_sequence"`
	RecordedAt    time.Time `json:"recorded_at"`
	Status        string    `json:"status"` // good | elevated | minor | major
	Value         *float64  `json:"value"`
	Limit         *float64  `json:"limit"` // the limit it is past, before only
	Unit          string    `json:"unit"`
	DisplayValue  *float64  `json:"display_value"`
	DisplayLimit  *float64  `json:"display_limit"`
	DisplayUnit   string    `json:"display_unit"`
	Display       string    `json:"display"`
	Level         string    `json:"level"` // minor | major | ""
}

// WorkOrderEvidence is a point the note references, with the reading the work
// order was raised on and, once done, the first one since.
type WorkOrderEvidence struct {
	PointID     int               `json:"point_id"`
	PointName   string            `json:"point_name"`
	Metric      string            `json:"metric"`
	MetricLabel string            `json:"metric_label"`
	Before      *WorkOrderReading `json:"before"`
	After       *WorkOrderReading `json:"after"`
	Verdict     string            `json:"verdict"` // "" (not done) | waiting | fixed | not_fixed
	WebURL      string            `json:"web_url"`
}

// WorkOrderEvent is one entry of a work order's history.
type WorkOrderEvent struct {
	UUID       string    `json:"uuid"`
	Kind       string    `json:"kind"` // opened | reported_again | status | linked | check_amended | deleted | outcome
	FromStatus string    `json:"from_status"`
	ToStatus   string    `json:"to_status"`
	CommentID  *int      `json:"comment_id"`
	CreatedAt  time.Time `json:"created_at"`
	CreatedBy  *string   `json:"created_by"`
	Note       string    `json:"note"`
	ViaCMMS    bool      `json:"via_cmms"` // made in the CMMS
}

// WorkOrder is a note on an asset's thread to act on. Offer the moves in
// AllowedMoves, never work them out.
type WorkOrder struct {
	UUID             string                `json:"uuid"`
	Number           int                   `json:"number"` // per installation, from 1
	CommentID        int                   `json:"comment_id"`
	Title            string                `json:"title"` // the note's first line
	Body             string                `json:"body"`
	BodyText         string                `json:"body_text"`
	Attachments      []WorkOrderAttachment `json:"attachments"`
	Priority         string                `json:"priority"` // urgent | normal | planned
	Status           string                `json:"status"`   // open | in_progress | done | verified | cancelled
	Source           string                `json:"source"`   // manual | finding | check | request | planned
	AssetID          int                   `json:"asset_id"`
	AssetExternalID  *string               `json:"asset_external_id"`
	AssetName        string                `json:"asset_name"`
	Discipline       string                `json:"discipline"`
	FindingUUID      *string               `json:"finding_uuid"`
	Finding          *Finding              `json:"finding"` // the diagnosis it was raised on
	ItemResponseUUID *string               `json:"item_response_uuid"`
	Alarm            *WorkOrderAlarm       `json:"alarm"`
	// Outcome is what the work found, empty when not said: bearing, lubrication,
	// unbalance, misalignment, looseness, belt, gear, electrical, flow, leak,
	// other; or no machine fault: process, sensor, nothing.
	Outcome       string              `json:"outcome"`
	Assignee      *string             `json:"assignee"` // email
	AssigneeID    *int                `json:"assignee_id"`
	DueOn         *string             `json:"due_on"` // YYYY-MM-DD
	Overdue       bool                `json:"overdue"`
	UnderWarranty bool                `json:"under_warranty"`
	Supplier      string              `json:"supplier"`
	DoneAt        *time.Time          `json:"done_at"`
	VerifiedAt    *time.Time          `json:"verified_at"`
	CreatedAt     time.Time           `json:"created_at"`
	UpdatedAt     time.Time           `json:"updated_at"`
	CreatedBy     *string             `json:"created_by"`
	Evidence      []WorkOrderEvidence `json:"evidence"`
	CMMS          string              `json:"cmms"` // aimms | api | "" until linked
	CMMSRef       string              `json:"cmms_ref"`
	CMMSStatus    string              `json:"cmms_status"` // in the CMMS's words
	CMMSSyncedAt  *time.Time          `json:"cmms_synced_at"`
	CMMSError     string              `json:"cmms_error"`
	AllowedMoves  []string            `json:"allowed_moves"`
	WebURL        string              `json:"web_url"`
	Events        []WorkOrderEvent    `json:"events"` // oldest first; nil in a list
}

// WorkOrdersPage is one cursor page of work orders.
type WorkOrdersPage struct {
	Items      []WorkOrder `json:"items"`
	NextCursor *string     `json:"next_cursor"`
}

// DeletedWorkOrder is one deleted as raised by mistake: delete or cancel
// CMMSRef on the CMMS's side.
type DeletedWorkOrder struct {
	UUID      string    `json:"uuid"`
	Number    int       `json:"number"`
	CMMS      string    `json:"cmms"`
	CMMSRef   string    `json:"cmms_ref"`
	DeletedAt time.Time `json:"deleted_at"`
	DeletedBy *string   `json:"deleted_by"`
}

// DeletedWorkOrdersPage is one cursor page of deleted work orders.
type DeletedWorkOrdersPage struct {
	Items      []DeletedWorkOrder `json:"items"`
	NextCursor *string            `json:"next_cursor"`
}

// WorkOrders is the work orders resource, addressed by number. A CMMS sync
// calls List with Status "all" and Since, LinkCMMS to report back, and
// ListDeleted for the ones to drop.
type WorkOrders struct {
	client *Client
	iid    int
}

func (w *WorkOrders) path(number int, suffix string) string {
	return pathf(w.iid, fmt.Sprintf("/work-orders/%d/%s", number, suffix))
}

// ListWorkOrdersOptions filters WorkOrders.List. Zero values are omitted.
type ListWorkOrdersOptions struct {
	Cursor   string
	Limit    int
	Since    string // RFC 3339; inclusive, so dedupe on UUID
	Status   string // active (the default: open or in progress) | all | a WorkOrder.Status
	Priority string
	Source   string
	AssetID  int
}

// List returns one cursor page, newest first, or oldest change first with
// Since; pass WorkOrdersPage.NextCursor as Cursor for the next page.
func (w *WorkOrders) List(ctx context.Context, opts ListWorkOrdersOptions) (*WorkOrdersPage, error) {
	q := cursorQuery(opts.Cursor, opts.Since, opts.Limit)
	for k, v := range map[string]string{"status": opts.Status, "priority": opts.Priority, "source": opts.Source} {
		if v != "" {
			q.Set(k, v)
		}
	}
	if opts.AssetID != 0 {
		q.Set("asset_id", fmt.Sprintf("%d", opts.AssetID))
	}
	var out WorkOrdersPage
	if err := w.client.doJSON(ctx, http.MethodGet, pathf(w.iid, "/work-orders/"), q, nil, &out); err != nil {
		return nil, err
	}
	return &out, nil
}

// ListDeleted returns one cursor page of deleted work orders, oldest deletion
// first. since is RFC 3339 and inclusive; zero values are omitted.
func (w *WorkOrders) ListDeleted(ctx context.Context, since, cursor string, limit int) (*DeletedWorkOrdersPage, error) {
	var out DeletedWorkOrdersPage
	if err := w.client.doJSON(ctx, http.MethodGet, pathf(w.iid, "/work-orders/deleted/"), cursorQuery(cursor, since, limit), nil, &out); err != nil {
		return nil, err
	}
	return &out, nil
}

func cursorQuery(cursor, since string, limit int) url.Values {
	q := url.Values{}
	if cursor != "" {
		q.Set("cursor", cursor)
	}
	if since != "" {
		q.Set("since", since)
	}
	addPaging(q, limit, 0)
	return q
}

// Get fetches one work order with its Events.
func (w *WorkOrders) Get(ctx context.Context, number int) (*WorkOrder, error) {
	return w.send(ctx, http.MethodGet, w.path(number, ""), nil)
}

// WorkOrderInput creates a work order: from the note CommentID, or from a new
// note Body (rich-text HTML) on AssetID. The rest is ignored from a non-staff
// caller, who may only raise on their own note.
type WorkOrderInput struct {
	CommentID  int    `json:"comment_id,omitempty"`
	AssetID    int    `json:"asset_id,omitempty"`
	Body       string `json:"body,omitempty"`
	Priority   string `json:"priority,omitempty"` // default normal
	AssigneeID int    `json:"assignee_id,omitempty"`
	DueOn      string `json:"due_on,omitempty"` // YYYY-MM-DD; default from the priority
}

// Create raises a work order. created is false when the note joined one already
// open for the same cause, or was one already; the work order returned is that
// one. Repeating a call is safe with CommentID, but posts a second note with Body.
func (w *WorkOrders) Create(ctx context.Context, in WorkOrderInput) (wo *WorkOrder, created bool, err error) {
	var out WorkOrder
	status, err := w.client.doJSONStatus(ctx, http.MethodPost, pathf(w.iid, "/work-orders/"), nil, nil, in, &out)
	if err != nil {
		return nil, false, err
	}
	return &out, status == http.StatusCreated, nil
}

// WorkOrderUpdate changes only what is set. ClearAssignee and ClearDueOn win
// over AssigneeID and DueOn.
type WorkOrderUpdate struct {
	Priority      string
	AssigneeID    int
	ClearAssignee bool
	DueOn         string // YYYY-MM-DD
	ClearDueOn    bool
	Outcome       string // says or corrects what done work found
}

// Update changes a work order's details (staff only).
func (w *WorkOrders) Update(ctx context.Context, number int, in WorkOrderUpdate) (*WorkOrder, error) {
	body := map[string]any{}
	if in.Priority != "" {
		body["priority"] = in.Priority
	}
	if in.ClearAssignee {
		body["assignee_id"] = nil
	} else if in.AssigneeID != 0 {
		body["assignee_id"] = in.AssigneeID
	}
	if in.ClearDueOn {
		body["due_on"] = nil
	} else if in.DueOn != "" {
		body["due_on"] = in.DueOn
	}
	if in.Outcome != "" {
		body["outcome"] = in.Outcome
	}
	return w.send(ctx, http.MethodPatch, w.path(number, ""), body)
}

// SetStatus moves it to one of its AllowedMoves; the current status again is a
// no-op. outcome goes with "done" and may be empty. A refused move is
// ErrValidation or ErrAuth.
func (w *WorkOrders) SetStatus(ctx context.Context, number int, status, outcome string) (*WorkOrder, error) {
	body := map[string]any{"status": status}
	if outcome != "" {
		body["outcome"] = outcome
	}
	return w.send(ctx, http.MethodPost, w.path(number, "status/"), body)
}

// LinkCMMS links it to the CMMS's own number ref (a service token, or staff).
// status, a WorkOrder.Status, is applied as is; statusText is the CMMS's own
// word for it (at most 64 characters). Either may be empty: nothing changes.
func (w *WorkOrders) LinkCMMS(ctx context.Context, number int, ref, status, statusText string) (*WorkOrder, error) {
	body := map[string]any{"ref": ref}
	if status != "" {
		body["status"] = status
	}
	if statusText != "" {
		body["status_text"] = statusText
	}
	return w.send(ctx, http.MethodPost, w.path(number, "cmms/"), body)
}

// Delete removes one raised by mistake (staff only); its note stays. Done or
// verified work is ErrValidation.
func (w *WorkOrders) Delete(ctx context.Context, number int) error {
	return w.client.doJSON(ctx, http.MethodDelete, w.path(number, ""), nil, nil, nil)
}

func (w *WorkOrders) send(ctx context.Context, method, path string, body any) (*WorkOrder, error) {
	var out WorkOrder
	if err := w.client.doJSON(ctx, method, path, nil, body, &out); err != nil {
		return nil, err
	}
	return &out, nil
}

// UploadedAttachment is a photo stored for a note: put URL in its <img src>.
type UploadedAttachment struct {
	URL  string `json:"url"`
	Name string `json:"name"`
}

// Attachments stores photos for notes' rich text.
type Attachments struct {
	client *Client
	iid    int
}

// Upload stores an image (JPEG, PNG, HEIC, WebP; at most 10 MB). uuid is
// client-minted and required: a retry with it returns the same file. Not for
// service tokens.
func (a *Attachments) Upload(ctx context.Context, filename string, file io.Reader, uuid string) (*UploadedAttachment, error) {
	if filename == "" {
		filename = "photo.jpg"
	}
	var out UploadedAttachment
	if err := a.client.doMultipart(ctx, pathf(a.iid, "/attachments/"), map[string]string{"uuid": uuid}, []filePart{{Field: "file", Filename: filename, Reader: file}}, &out); err != nil {
		return nil, err
	}
	return &out, nil
}

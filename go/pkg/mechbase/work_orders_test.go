package mechbase

import (
	"context"
	"encoding/json"
	"errors"
	"net/http"
	"reflect"
	"strings"
	"testing"
)

const workOrderJSON = `{"uuid":"w-1","number":12,"comment_id":301,"title":"Bearing noise","body":"<div>Bearing noise</div>","body_text":"Bearing noise",
"attachments":[{"url":"https://x.test/a.jpg","image":true,"name":"a.jpg"}],"priority":"urgent","status":"done","source":"finding",
"asset_id":5,"asset_external_id":"A-5","asset_name":"Pump 5","discipline":"mechanical","finding_uuid":"f-1",
"finding":{"uuid":"f-1","status":"closed","fault_type":"bpfo","created_at":"2026-12-01T08:00:00Z","updated_at":"2026-12-01T08:00:00Z","point_sequence":41,"work_order_number":12},
"item_response_uuid":null,"alarm":{"event_id":9,"at":"2026-12-01T08:00:00Z","status":"major","trigger_type":"measurement","trigger_point_id":7,"trigger_name":"DE","trigger_reason":""},
"outcome":"bearing","assignee":null,"assignee_id":null,"due_on":"2026-12-12","overdue":false,"under_warranty":true,"supplier":"SKF",
"done_at":"2026-12-04T10:00:00Z","verified_at":null,"created_at":"2026-12-01T09:00:00Z","updated_at":"2026-12-04T10:00:00Z","created_by":"r@x.test",
"evidence":[{"point_id":7,"point_name":"DE","metric":"vel_10hz","metric_label":"Velocity","before":{"uuid":"m-1","point_sequence":41,"recorded_at":"2026-12-01T08:00:00Z","status":"major","value":7.1,"limit":4.5,"unit":"mm/s","display":"7.1 mm/s","level":"major"},"after":null,"verdict":"waiting","web_url":""}],
"cmms":"api","cmms_ref":"WO-881","cmms_status":"Closed","cmms_synced_at":null,"cmms_error":"","allowed_moves":["verified","open"],"web_url":"https://x.test/w/12",
"events":[{"uuid":"e-1","kind":"opened","from_status":"","to_status":"open","comment_id":301,"created_at":"2026-12-01T09:00:00Z","created_by":null,"note":"","via_cmms":false}]}`

func TestWorkOrdersListAndDeleted(t *testing.T) {
	c, stop := newTestServer(t, func(w http.ResponseWriter, r *http.Request) {
		switch r.URL.Path {
		case "/api/installations/7/work-orders/":
			want := "asset_id=5&cursor=c1&limit=2&priority=urgent&since=2026-12-01T00%3A00%3A00Z&source=finding&status=all"
			if got := r.URL.Query().Encode(); got != want {
				t.Errorf("query = %s", got)
			}
			// Identity only, as a leaner server could answer.
			_, _ = w.Write([]byte(`{"items":[{"uuid":"w-1","number":3}],"next_cursor":"c2"}`))
		case "/api/installations/7/work-orders/deleted/":
			if r.URL.RawQuery != "" {
				t.Errorf("query = %s", r.URL.RawQuery)
			}
			_, _ = w.Write([]byte(`{"items":[{"uuid":"w-2","number":4,"cmms":"api","cmms_ref":"WO-9","deleted_at":"2026-12-02T00:00:00Z","deleted_by":null}],"next_cursor":null}`))
		default:
			t.Errorf("unexpected %s", r.URL.Path)
		}
	})
	defer stop()
	wos := c.ForInstallation(7).WorkOrders
	page, err := wos.List(context.Background(), ListWorkOrdersOptions{Cursor: "c1", Limit: 2, Since: "2026-12-01T00:00:00Z",
		Status: "all", Priority: "urgent", Source: "finding", AssetID: 5})
	if err != nil {
		t.Fatal(err)
	}
	if page.Items[0].Number != 3 || page.Items[0].Events != nil || *page.NextCursor != "c2" {
		t.Errorf("page = %+v", page)
	}
	gone, err := wos.ListDeleted(context.Background(), "", "", 0)
	if err != nil {
		t.Fatal(err)
	}
	if gone.Items[0].CMMSRef != "WO-9" || gone.NextCursor != nil {
		t.Errorf("deleted = %+v", gone)
	}
}

func TestWorkOrderDecodesInFull(t *testing.T) {
	c, stop := newTestServer(t, func(w http.ResponseWriter, r *http.Request) {
		if r.URL.Path != "/api/installations/7/work-orders/12/" {
			t.Errorf("path = %s", r.URL.Path)
		}
		_, _ = w.Write([]byte(workOrderJSON))
	})
	defer stop()
	wo, err := c.ForInstallation(7).WorkOrders.Get(context.Background(), 12)
	if err != nil {
		t.Fatal(err)
	}
	if wo.Finding == nil || *wo.Finding.WorkOrderNumber != 12 || *wo.Finding.PointSequence != 41 {
		t.Errorf("finding = %+v", wo.Finding)
	}
	if wo.Alarm == nil || *wo.Alarm.TriggerPointID != 7 || wo.Outcome != "bearing" {
		t.Errorf("alarm = %+v, outcome = %s", wo.Alarm, wo.Outcome)
	}
	if ev := wo.Evidence[0]; *ev.Before.Value != 7.1 || ev.After != nil || ev.Verdict != "waiting" {
		t.Errorf("evidence = %+v", ev)
	}
	if wo.CMMSRef != "WO-881" || !reflect.DeepEqual(wo.AllowedMoves, []string{"verified", "open"}) || wo.Events[0].Kind != "opened" {
		t.Errorf("work order = %+v", wo)
	}
}

func TestWorkOrderWrites(t *testing.T) {
	code := 200
	var gotMethod, gotPath string
	var got map[string]any
	c, stop := newTestServer(t, func(w http.ResponseWriter, r *http.Request) {
		gotMethod, gotPath, got = r.Method, strings.TrimPrefix(r.URL.Path, "/api/installations/7/work-orders/"), nil
		_ = json.NewDecoder(r.Body).Decode(&got)
		w.WriteHeader(code)
		if code != 204 {
			_, _ = w.Write([]byte(workOrderJSON))
		}
	})
	defer stop()
	ctx, wos := context.Background(), c.ForInstallation(7).WorkOrders
	check := func(err error, method, path, body string) {
		t.Helper()
		if err != nil {
			t.Fatal(err)
		}
		var want map[string]any
		if body != "" {
			if err := json.Unmarshal([]byte(body), &want); err != nil {
				t.Fatal(err)
			}
		}
		if gotMethod != method || gotPath != path || !reflect.DeepEqual(got, want) {
			t.Errorf("got %s %q %v, want %s %q %v", gotMethod, gotPath, got, method, path, want)
		}
	}

	_, created, err := wos.Create(ctx, WorkOrderInput{CommentID: 301})
	check(err, "POST", "", `{"comment_id":301}`)
	if created {
		t.Error("200 must not read as created")
	}
	code = 201
	_, created, err = wos.Create(ctx, WorkOrderInput{AssetID: 5, Body: "<div>x</div>", Priority: "urgent", AssigneeID: 9, DueOn: "2026-12-12"})
	check(err, "POST", "", `{"asset_id":5,"body":"<div>x</div>","priority":"urgent","assignee_id":9,"due_on":"2026-12-12"}`)
	if !created {
		t.Error("201 must read as created")
	}
	code = 200
	_, err = wos.Update(ctx, 12, WorkOrderUpdate{Priority: "planned", ClearAssignee: true, ClearDueOn: true})
	check(err, "PATCH", "12/", `{"priority":"planned","assignee_id":null,"due_on":null}`)
	_, err = wos.Update(ctx, 12, WorkOrderUpdate{AssigneeID: 9, DueOn: "2026-12-12", Outcome: "sensor"})
	check(err, "PATCH", "12/", `{"assignee_id":9,"due_on":"2026-12-12","outcome":"sensor"}`)
	_, err = wos.SetStatus(ctx, 12, "done", "bearing")
	check(err, "POST", "12/status/", `{"status":"done","outcome":"bearing"}`)
	_, err = wos.LinkCMMS(ctx, 12, "WO-881", "in_progress", "Scheduled")
	check(err, "POST", "12/cmms/", `{"ref":"WO-881","status":"in_progress","status_text":"Scheduled"}`)
	_, err = wos.LinkCMMS(ctx, 12, "WO-881", "", "")
	check(err, "POST", "12/cmms/", `{"ref":"WO-881"}`)
	code = 204
	check(wos.Delete(ctx, 12), "DELETE", "12/", "")
	code = 422
	if _, _, err := wos.Create(ctx, WorkOrderInput{}); !errors.Is(err, ErrValidation) {
		t.Errorf("err = %v", err)
	}
}

func TestUploadAttachment(t *testing.T) {
	c, stop := newTestServer(t, func(w http.ResponseWriter, r *http.Request) {
		f, h, err := r.FormFile("file")
		if err != nil {
			t.Fatal(err)
		}
		defer f.Close()
		if r.URL.Path != "/api/installations/7/attachments/" || r.FormValue("uuid") != "u-1" || h.Filename != "leak.png" {
			t.Errorf("%s uuid=%s name=%s", r.URL.Path, r.FormValue("uuid"), h.Filename)
		}
		w.WriteHeader(201)
		_, _ = w.Write([]byte(`{"url":"/media/prose/api/1/u-1.png","name":"leak.png"}`))
	})
	defer stop()
	a, err := c.ForInstallation(7).Attachments.Upload(context.Background(), "leak.png", strings.NewReader("png"), "u-1")
	if err != nil || a.URL != "/media/prose/api/1/u-1.png" {
		t.Fatalf("%+v %v", a, err)
	}
}

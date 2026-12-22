package mechbase

import (
	"context"
	"net/http"
	"reflect"
	"testing"
)

func TestRouteDetailItems(t *testing.T) {
	c, stop := newTestServer(t, func(w http.ResponseWriter, r *http.Request) {
		if r.URL.Path != "/api/installations/2012/routes/r-1" {
			t.Errorf("path = %s", r.URL.Path)
		}
		_, _ = w.Write([]byte(`{"uuid":"r-1","name":"Pumps","description":"","items":[
			{"uuid":"i-1","check_id":1,"label":"DE velocity","item_type":"numerical","asset_id":100,"zone_id":10,"zone_name":"Zone 10","measurement_point_id":555,
			 "config":{"max":90},"instructions":["Clean the stud","Hold 10 s"],"instructions_html":"<p>Hold</p>","has_own_instructions":true,"unit":"mm/s","subchecks":["a"],
			 "reference_image_url":"https://x.test/ref.jpg","limit":{"minor":4.5,"major":null,"direction":"low","unit":"mm/s"}},
			{"uuid":"i-2","check_id":2,"label":"Leaks","item_type":"pass_fail","asset_id":100,"zone_id":null,"measurement_point_id":null,"config":{}}]}`))
	})
	defer stop()
	d, err := c.ForInstallation(2012).Routes.Get(context.Background(), "r-1")
	if err != nil {
		t.Fatal(err)
	}
	if len(d.Items) != 2 {
		t.Fatalf("items = %+v", d.Items)
	}
	want := RouteItem{UUID: "i-1", CheckID: ptr(1), Label: "DE velocity", ItemType: "numerical", AssetID: ptr(100), ZoneID: ptr(10),
		ZoneName: ptr("Zone 10"), MeasurementPointID: ptr(555), Config: map[string]any{"max": 90.0},
		Instructions: []string{"Clean the stud", "Hold 10 s"}, InstructionsHTML: "<p>Hold</p>", HasOwnInstructions: true,
		Unit: "mm/s", Subchecks: []string{"a"}, ReferenceImageURL: ptr("https://x.test/ref.jpg"),
		Limit: &MeasurementLimit{Minor: ptr(4.5), Direction: "low", Unit: "mm/s"}}
	if !reflect.DeepEqual(d.Items[0], want) {
		t.Errorf("item = %+v", d.Items[0])
	}
	// An older server omits the new fields.
	if old := d.Items[1]; old.Instructions != nil || old.ReferenceImageURL != nil || old.Limit != nil || old.MeasurementPointID != nil {
		t.Errorf("legacy item = %+v", old)
	}
}

package obs

import "testing"

func TestOverlayRefreshDoesNotChangeThePageAddress(t *testing.T) {
	kind, data := OverlayRefreshCall()
	if kind != "PressInputPropertiesButton" {
		t.Fatalf("kind %s", kind)
	}
	if data["propertyName"] != "refreshnocache" {
		t.Fatalf("property %#v", data["propertyName"])
	}
	if data["inputName"] != "STK Overlay" {
		t.Fatalf("input %#v", data["inputName"])
	}
	if _, ok := data["url"]; ok {
		t.Fatal("refresh must not rewrite the page address")
	}
}

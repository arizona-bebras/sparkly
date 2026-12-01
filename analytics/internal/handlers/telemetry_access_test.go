package handlers

import (
	"context"
	"fmt"
	"net/http"
	"net/http/httptest"
	"strings"
	"testing"

	"connectrpc.com/connect/v2"
	"connectrpc.com/connect/v2/connecthttp"
	"github.com/google/uuid"

	"sparkly/analytics/internal/domain"
	"sparkly/analytics/internal/services"
	"sparkly/analytics/proto/v1/analyticsv1connect"
)

func TestDeviceTelemetryAccess(t *testing.T) {
	deviceID := uuid.New()
	parkID := uuid.New()
	for _, tc := range []struct {
		name       string
		cookie     string
		parkStatus int
		payload    string
		want       int
	}{
		{"session required", "", 0, "", http.StatusUnauthorized},
		{"membership required", "fixture", http.StatusNotFound, "", http.StatusNotFound},
		{"gateway unavailable", "fixture", http.StatusBadGateway, "", http.StatusServiceUnavailable},
		{"inverted period", "fixture", 0, `,"timerange":{"fromTime":"2026-04-04T00:00:00Z","toTime":"2026-04-03T00:00:00Z"}`, http.StatusBadRequest},
		{"authorized period", "fixture", http.StatusOK, `,"timerange":{"fromTime":"2026-04-03T00:00:00Z","toTime":"2026-04-04T00:00:00Z"}`, http.StatusOK},
	} {
		t.Run(tc.name, func(t *testing.T) {
			gateway := httptest.NewServer(http.HandlerFunc(func(w http.ResponseWriter, r *http.Request) {
				if tc.parkStatus == 0 {
					t.Error("request unexpectedly reached the gateway")
					w.WriteHeader(http.StatusBadRequest)
					return
				}
				cookie, err := r.Cookie("access_token")
				if err != nil || cookie.Value != tc.cookie || r.URL.Path != "/sparkly.backend.v1.DeviceService/GetDevice" {
					t.Errorf("unexpected access check: %v %s", cookie, r.URL.Path)
					w.WriteHeader(http.StatusBadRequest)
					return
				}
				w.WriteHeader(tc.parkStatus)
				if tc.parkStatus == http.StatusOK {
					fmt.Fprintf(w, `{"device":{"id":%q,"parkId":%q}}`, deviceID, parkID)
				}
			}))
			defer gateway.Close()
			repo := &accessTestRepo{}
			server := connect.NewServer()
			analyticsv1connect.RegisterAnalyticsServiceHandler(server, NewAnalyzeDevicesHandler(services.NewAnalyzeDeviceService(repo), NewTelemetryAccess(gateway.URL)))
			mux := http.NewServeMux()
			connecthttp.Mount(mux, server)
			request := httptest.NewRequest(http.MethodPost, "/sparkly.analytics.v1.AnalyticsService/AnalyzeDevice", strings.NewReader(fmt.Sprintf(`{"deviceId":%q%s}`, deviceID, tc.payload)))
			request.Header.Set("Content-Type", "application/json")
			if tc.cookie != "" {
				request.AddCookie(&http.Cookie{Name: "access_token", Value: tc.cookie})
			}
			response := httptest.NewRecorder()
			mux.ServeHTTP(response, request)
			if response.Code != tc.want {
				t.Fatalf("status %d, want %d: %s", response.Code, tc.want, response.Body)
			}
			if tc.want != http.StatusOK {
				if repo.device != uuid.Nil {
					t.Fatal("rejected request read telemetry")
				}
				return
			}
			if repo.device != deviceID || repo.filters.ParkID != parkID ||
				repo.filters.FromTime == nil || repo.filters.FromTime.Format("2006-01-02") != "2026-04-03" ||
				repo.filters.ToTime == nil || repo.filters.ToTime.Format("2006-01-02") != "2026-04-04" {
				t.Fatalf("telemetry was not scoped to the authorized park and interval: %s %+v", repo.device, repo.filters)
			}
		})
	}
}

type accessTestRepo struct {
	device  uuid.UUID
	filters domain.GetDeviceDetailsFilters
}

func (*accessTestRepo) GetDevicesSummary(context.Context, uuid.UUID, domain.GetDeviceSummaryFilters) (domain.DevicesSummary, error) {
	return domain.DevicesSummary{}, nil
}

func (r *accessTestRepo) GetDeviceDetails(_ context.Context, device uuid.UUID, filters domain.GetDeviceDetailsFilters) (domain.DeviceDetails, error) {
	r.device, r.filters = device, filters
	return domain.DeviceDetails{}, nil
}

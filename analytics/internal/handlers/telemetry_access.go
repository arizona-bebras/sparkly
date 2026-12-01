package handlers

import (
	"context"
	"encoding/json"
	"net/http"
	"strings"
	"time"

	"connectrpc.com/connect/v2"
	"github.com/google/uuid"
)

type TelemetryAccess struct {
	gatewayURL string
	client     http.Client
}

func NewTelemetryAccess(gatewayURL string) *TelemetryAccess {
	return &TelemetryAccess{
		gatewayURL: strings.TrimRight(gatewayURL, "/"),
		client: http.Client{
			Timeout:       5 * time.Second,
			CheckRedirect: func(*http.Request, []*http.Request) error { return http.ErrUseLastResponse },
		},
	}
}

func (a *TelemetryAccess) lookup(ctx context.Context, procedure string, id uuid.UUID, result any) error {
	info, ok := connect.CallInfoForServerContext(ctx)
	if !ok {
		return connect.NewError(connect.CodeUnauthenticated, "session required")
	}
	incoming := http.Request{Header: http.Header{"Cookie": {info.RequestHeader().Get("Cookie")}}}
	access, err := incoming.Cookie("access_token")
	if err != nil {
		return connect.NewError(connect.CodeUnauthenticated, "session required")
	}

	request, err := http.NewRequestWithContext(ctx, http.MethodPost, a.gatewayURL+procedure, strings.NewReader(`{"id":"`+id.String()+`"}`))
	if err != nil {
		return connect.NewError(connect.CodeUnavailable, "access check unavailable")
	}
	request.Header.Set("Content-Type", "application/json")
	request.Header.Set("Connect-Protocol-Version", "1")
	request.AddCookie(access)
	response, err := a.client.Do(request)
	if err != nil {
		return connect.NewError(connect.CodeUnavailable, "access check unavailable")
	}
	defer response.Body.Close()
	switch response.StatusCode {
	case http.StatusUnauthorized:
		return connect.NewError(connect.CodeUnauthenticated, "session required")
	case http.StatusForbidden, http.StatusNotFound:
		return connect.NewError(connect.CodeNotFound, "resource not found")
	case http.StatusOK:
		if err := json.NewDecoder(response.Body).Decode(result); err == nil {
			return nil
		}
	}
	return connect.NewError(connect.CodeUnavailable, "access check unavailable")
}

func (a *TelemetryAccess) devicePark(ctx context.Context, deviceID uuid.UUID) (uuid.UUID, error) {
	var response struct {
		Device struct {
			ID     uuid.UUID `json:"id"`
			ParkID uuid.UUID `json:"parkId"`
		} `json:"device"`
	}
	if err := a.lookup(ctx, "/sparkly.backend.v1.DeviceService/GetDevice", deviceID, &response); err != nil {
		return uuid.Nil, err
	}
	if response.Device.ID != deviceID || response.Device.ParkID == uuid.Nil {
		return uuid.Nil, connect.NewError(connect.CodeNotFound, "device not found")
	}
	return response.Device.ParkID, nil
}

func (a *TelemetryAccess) checkPark(ctx context.Context, parkID uuid.UUID) error {
	var response struct {
		Park struct {
			ID uuid.UUID `json:"id"`
		} `json:"park"`
	}
	if err := a.lookup(ctx, "/sparkly.backend.v1.ParkService/GetPark", parkID, &response); err != nil {
		return err
	}
	if response.Park.ID != parkID {
		return connect.NewError(connect.CodeNotFound, "park not found")
	}
	return nil
}

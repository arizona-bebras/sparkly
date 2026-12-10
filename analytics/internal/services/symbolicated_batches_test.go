package services

import (
	"context"
	"errors"
	"testing"
	"time"

	"github.com/google/uuid"

	"sparkly/analytics/internal/domain"
	"sparkly/analytics/internal/qproducers"
)

func TestExtractLogIncidents(t *testing.T) {
	batchID := uuid.MustParse("0193aee0-3b00-7000-8000-000000000101")
	deviceID := uuid.MustParse("0193aee0-3b00-7000-8000-000000000102")
	parkID := uuid.MustParse("0193aee0-3b00-7000-8000-000000000103")
	identity, err := domain.NewDeviceIdentity(deviceID, parkID)
	if err != nil {
		t.Fatal(err)
	}

	receivedAt := time.Date(2026, time.December, 4, 20, 0, 0, 0, time.UTC)
	bootID := "boot-1"
	buildID := "build-1"
	errorMessage := "sensor read failed"
	fatalMessage := "kernel panic"
	errorFingerprint := "0xdeadbeef01"
	fatalFingerprint := "0xdeadbeef02"

	strPtr := func(value string) *string { return &value }
	u64Ptr := func(value uint64) *uint64 { return &value }

	logEvent := func(index uint64, level, message string, fingerprint *string) domain.SymbolicatedLog {
		return domain.SymbolicatedLog{
			SymbolicatedEvent: domain.SymbolicatedEvent{
				Index:       u64Ptr(index),
				BootID:      &bootID,
				BuildID:     &buildID,
				MonotonicUS: u64Ptr(index * 1000),
			},
			Level:       strPtr(level),
			Message:     strPtr(message),
			DefmtRawHex: fingerprint,
		}
	}

	batch := domain.SymbolicatedBatch{
		ID:         batchID,
		Identity:   identity,
		ReceivedAt: receivedAt,
		Output: domain.SymbolicatedOutput{
			Logs: []domain.SymbolicatedLog{
				logEvent(1, "ERROR", errorMessage, strPtr(errorFingerprint)),
				logEvent(2, "FATAL", fatalMessage, strPtr(fatalFingerprint)),
				logEvent(3, "WARN", "battery low", strPtr("0xdeadbeef03")),
				logEvent(4, "INFO", "ready", strPtr("0xdeadbeef04")),
				logEvent(5, "ERROR", "no fingerprint", nil),
			},
		},
	}

	incidents, err := extractLogIncidents(batch)
	if err != nil {
		t.Fatal(err)
	}
	if len(incidents) != 2 {
		t.Fatalf("incidents count = %d, want 2", len(incidents))
	}

	first := incidents[0]
	if first.ParkID != parkID || first.DeviceID != deviceID {
		t.Fatalf("incident identity = %s/%s", first.ParkID, first.DeviceID)
	}
	if first.IssueID != uuid.Nil {
		t.Fatalf("incident issue ID = %s, want zero value", first.IssueID)
	}
	if first.Fingerprint != errorFingerprint || first.Source != domain.IncidentSourceLog {
		t.Fatalf("incident fingerprint/source = %s/%v", first.Fingerprint, first.Source)
	}
	if first.Severity != domain.IncidentSeverityHigh {
		t.Fatalf("incident severity = %v", first.Severity)
	}
	if first.Signature != errorMessage || first.Confidence != 1 {
		t.Fatalf("incident signature/confidence = %s/%v", first.Signature, first.Confidence)
	}
	if first.BootID == nil || *first.BootID != bootID || first.BuildID == nil || *first.BuildID != buildID {
		t.Fatalf("incident boot/build = %v/%v", first.BootID, first.BuildID)
	}
	if !first.ReciviedAt.Equal(receivedAt) || first.MonotonicUS != 1000 {
		t.Fatalf("incident time/monotonic = %v/%d", first.ReciviedAt, first.MonotonicUS)
	}
	if first.Template == nil || *first.Template != errorFingerprint {
		t.Fatalf("incident template = %v", first.Template)
	}
	if first.Attributes == nil {
		t.Fatal("incident attributes = nil, want empty map")
	}
	if len(first.LogRefs) != 1 || first.LogRefs[0].BatchID != batchID || first.LogRefs[0].EventIndex != 1 {
		t.Fatalf("incident log refs = %+v", first.LogRefs)
	}
	if _, err := uuid.Parse(first.ID); err != nil {
		t.Fatalf("incident ID = %q: %v", first.ID, err)
	}
	if incidents[1].Fingerprint != fatalFingerprint || incidents[1].Signature != fatalMessage {
		t.Fatalf("second incident = %+v", incidents[1])
	}
}

func TestExtractCrashIncidents(t *testing.T) {
	batchID := uuid.MustParse("0193aee0-3b00-7000-8000-000000000201")
	deviceID := uuid.MustParse("0193aee0-3b00-7000-8000-000000000202")
	parkID := uuid.MustParse("0193aee0-3b00-7000-8000-000000000203")
	identity, err := domain.NewDeviceIdentity(deviceID, parkID)
	if err != nil {
		t.Fatal(err)
	}

	receivedAt := time.Date(2026, time.December, 4, 20, 0, 0, 0, time.UTC)
	bootID := "boot-1"
	buildID := "build-1"

	u64Ptr := func(value uint64) *uint64 { return &value }

	crashEvent := func(index uint64, reason string) domain.SymbolicatedCrash {
		return domain.SymbolicatedCrash{
			SymbolicatedEvent: domain.SymbolicatedEvent{
				Index:       u64Ptr(index),
				BootID:      &bootID,
				BuildID:     &buildID,
				MonotonicUS: u64Ptr(index * 1000),
			},
			Reason: reason,
		}
	}

	batch := domain.SymbolicatedBatch{
		ID:         batchID,
		Identity:   identity,
		ReceivedAt: receivedAt,
		Output: domain.SymbolicatedOutput{
			Crashes: []domain.SymbolicatedCrash{
				crashEvent(6, "hardfault"),
				crashEvent(7, ""),
			},
		},
	}

	incidents, err := extractCrashIncidents(batch)
	if err != nil {
		t.Fatal(err)
	}
	if len(incidents) != 2 {
		t.Fatalf("incidents count = %d, want 2", len(incidents))
	}

	first := incidents[0]
	if first.ParkID != parkID || first.DeviceID != deviceID {
		t.Fatalf("incident identity = %s/%s", first.ParkID, first.DeviceID)
	}
	if first.IssueID != uuid.Nil {
		t.Fatalf("incident issue ID = %s, want zero value", first.IssueID)
	}
	if first.Fingerprint != "hardfault" || first.Source != domain.IncidentSourceCrash {
		t.Fatalf("incident fingerprint/source = %s/%v", first.Fingerprint, first.Source)
	}
	if first.Severity != domain.IncidentSeverityCritical {
		t.Fatalf("incident severity = %v", first.Severity)
	}
	if first.Signature != "hardfault" || first.Confidence != 1 {
		t.Fatalf("incident signature/confidence = %s/%v", first.Signature, first.Confidence)
	}
	if first.BootID == nil || *first.BootID != bootID || first.BuildID == nil || *first.BuildID != buildID {
		t.Fatalf("incident boot/build = %v/%v", first.BootID, first.BuildID)
	}
	if !first.ReciviedAt.Equal(receivedAt) || first.MonotonicUS != 6000 {
		t.Fatalf("incident time/monotonic = %v/%d", first.ReciviedAt, first.MonotonicUS)
	}
	if first.Template == nil || *first.Template != "hardfault" {
		t.Fatalf("incident template = %v", first.Template)
	}
	if first.Attributes == nil {
		t.Fatal("incident attributes = nil, want empty map")
	}
	if first.CrashRef.BatchID != batchID || first.CrashRef.EventIndex != 6 {
		t.Fatalf("incident crash ref = %+v", first.CrashRef)
	}
	if len(first.LogRefs) != 0 {
		t.Fatalf("incident log refs = %+v, want none", first.LogRefs)
	}
	if _, err := uuid.Parse(first.ID); err != nil {
		t.Fatalf("incident ID = %q: %v", first.ID, err)
	}
	if incidents[1].Fingerprint != "" || incidents[1].Signature != "unknown" {
		t.Fatalf("second incident = %+v", incidents[1])
	}
}

type symbolicatedBatchesStub struct{}

func (symbolicatedBatchesStub) StoreSymbolicatedBatch(context.Context, domain.SymbolicatedBatch) error {
	return nil
}

type incidentsRepoStub struct {
	err error
}

func (r incidentsRepoStub) StoreIncidents(context.Context, []domain.Incident) error {
	return r.err
}

type incidentQueueRecorder struct {
	sent []qproducers.IssueMsg
}

func (r *incidentQueueRecorder) Send(_ context.Context, msg qproducers.IssueMsg) error {
	r.sent = append(r.sent, msg)
	return nil
}

func errorLogBatch(t *testing.T) domain.SymbolicatedBatch {
	t.Helper()
	identity, err := domain.NewDeviceIdentity(
		uuid.MustParse("0193aee0-3b00-7000-8000-000000000102"),
		uuid.MustParse("0193aee0-3b00-7000-8000-000000000103"),
	)
	if err != nil {
		t.Fatal(err)
	}
	index, monotonicUS := uint64(1), uint64(1000)
	bootID, buildID := "boot-1", "build-1"
	level, message, fingerprint := "ERROR", "sensor read failed", "0xdeadbeef01"
	return domain.SymbolicatedBatch{
		ID:         uuid.MustParse("0193aee0-3b00-7000-8000-000000000101"),
		Identity:   identity,
		ReceivedAt: time.Date(2026, time.December, 4, 20, 0, 0, 0, time.UTC),
		Output: domain.SymbolicatedOutput{Logs: []domain.SymbolicatedLog{{
			SymbolicatedEvent: domain.SymbolicatedEvent{
				Index: &index, BootID: &bootID, BuildID: &buildID, MonotonicUS: &monotonicUS,
			},
			Level:       &level,
			Message:     &message,
			DefmtRawHex: &fingerprint,
		}}},
	}
}

func TestProcessSymbolicatedBatchNotifiesIncidents(t *testing.T) {
	queue := &incidentQueueRecorder{}
	service := NewSymbolicatedBatchesService(symbolicatedBatchesStub{}, incidentsRepoStub{}, queue)
	batch := errorLogBatch(t)
	if err := service.ProcessSymbolicatedBatch(context.Background(), batch); err != nil {
		t.Fatal(err)
	}
	if len(queue.sent) != 1 {
		t.Fatalf("sent %d notifications, want 1", len(queue.sent))
	}
	notification := queue.sent[0]
	if _, err := uuid.Parse(notification.ID); err != nil {
		t.Fatalf("incident ID = %q: %v", notification.ID, err)
	}
	if notification.ParkID != batch.Identity.ParkID().String() || notification.Message != "sensor read failed" ||
		notification.Severity != "high" || !notification.ReceivedAt.Equal(batch.ReceivedAt) {
		t.Fatalf("unexpected notification: %+v", notification)
	}
}

func crashBatch(t *testing.T) domain.SymbolicatedBatch {
	t.Helper()
	identity, err := domain.NewDeviceIdentity(
		uuid.MustParse("0193aee0-3b00-7000-8000-000000000202"),
		uuid.MustParse("0193aee0-3b00-7000-8000-000000000203"),
	)
	if err != nil {
		t.Fatal(err)
	}
	index, monotonicUS := uint64(2), uint64(2000)
	bootID, buildID := "boot-1", "build-1"
	return domain.SymbolicatedBatch{
		ID:         uuid.MustParse("0193aee0-3b00-7000-8000-000000000201"),
		Identity:   identity,
		ReceivedAt: time.Date(2026, time.December, 4, 20, 0, 0, 0, time.UTC),
		Output: domain.SymbolicatedOutput{Crashes: []domain.SymbolicatedCrash{{
			SymbolicatedEvent: domain.SymbolicatedEvent{
				Index: &index, BootID: &bootID, BuildID: &buildID, MonotonicUS: &monotonicUS,
			},
			Reason: "hardfault",
		}}},
	}
}

func TestProcessSymbolicatedBatchNotifiesCrashIncidents(t *testing.T) {
	queue := &incidentQueueRecorder{}
	service := NewSymbolicatedBatchesService(symbolicatedBatchesStub{}, incidentsRepoStub{}, queue)
	batch := crashBatch(t)
	if err := service.ProcessSymbolicatedBatch(context.Background(), batch); err != nil {
		t.Fatal(err)
	}
	if len(queue.sent) != 1 {
		t.Fatalf("sent %d notifications, want 1", len(queue.sent))
	}
	notification := queue.sent[0]
	if notification.ParkID != batch.Identity.ParkID().String() || notification.Message != "hardfault" ||
		notification.Severity != "critical" || !notification.ReceivedAt.Equal(batch.ReceivedAt) {
		t.Fatalf("unexpected notification: %+v", notification)
	}
}

func TestProcessSymbolicatedBatchSkipsNotificationWhenIncidentsFail(t *testing.T) {
	queue := &incidentQueueRecorder{}
	storeErr := errors.New("insert incidents")
	service := NewSymbolicatedBatchesService(symbolicatedBatchesStub{}, incidentsRepoStub{err: storeErr}, queue)
	err := service.ProcessSymbolicatedBatch(context.Background(), errorLogBatch(t))
	if !errors.Is(err, storeErr) {
		t.Fatalf("error = %v, want %v", err, storeErr)
	}
	if len(queue.sent) != 0 {
		t.Fatalf("sent %d notifications for an unstored incident", len(queue.sent))
	}
}

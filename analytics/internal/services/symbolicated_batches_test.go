package services

import (
	"testing"
	"time"

	"github.com/google/uuid"

	"sparkly/analytics/internal/domain"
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

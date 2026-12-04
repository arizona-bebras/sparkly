package domain

import (
	"time"

	"github.com/google/uuid"
)

type IncidentSource int

const (
	IncidentSourceUndefined IncidentSource = iota
	IncidentSourceLog
	IncidentSourceCrash
)

func (s IncidentSource) ToString() string {
	switch s {
	case IncidentSourceLog:
		return "log"
	case IncidentSourceCrash:
		return "crash"
	}

	return "undefined"
}

type IncidentSeverity int

const (
	IncidentSeverityUndefined IncidentSeverity = iota
	IncidentSeverityLow
	IncidentSeverityMedium
	IncidentSeverityHigh
	IncidentSeverityCritical
)

func (s IncidentSeverity) ToString() string {
	switch s {
	case IncidentSeverityLow:
		return "low"
	case IncidentSeverityMedium:
		return "medium"
	case IncidentSeverityHigh:
		return "high"
	case IncidentSeverityCritical:
		return "critical"
	}

	return "undefined"
}

type CrashRef struct {
	BatchID    uuid.UUID
	EventIndex uint64
}

type LogRef struct {
	BatchID    uuid.UUID
	EventIndex uint64
}

// New incident entity
type Incident struct {
	ID             string
	ParkID         uuid.UUID
	IssueID        uuid.UUID
	Fingerprint    string
	Source         IncidentSource
	DeviceID       uuid.UUID
	BuildID        *string
	BootID         *string
	ReciviedAt     time.Time
	MonotonicUS    uint64
	Severity       IncidentSeverity
	Signature      string
	Confidence     float32
	CrashRef       CrashRef
	LogRefs        []LogRef
	Template       *string
	Truncated      bool
	SymbolsMissing bool
	Attributes     map[string]string
}

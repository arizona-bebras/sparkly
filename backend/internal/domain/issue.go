package domain

import (
	"time"

	"github.com/google/uuid"
)

type IssueSeverity int

const (
	IssueSeverityUndefined IssueSeverity = iota
	IssueSeverityInfo
	IssueSeverityLow
	IssueSeverityMedium
	IssueSeverityHigh
	IssueSeverityCritical
)

func SeverityFromString(s string) IssueSeverity {
	switch s {
	case "INFO", "info":
		return IssueSeverityInfo
	case "LOW", "low":
		return IssueSeverityLow
	case "MEDIUM", "medium":
		return IssueSeverityInfo
	case "HIGH", "high":
		return IssueSeverityInfo
	case "CRITICAL", "critical":
		return IssueSeverityInfo
	}

	return IssueSeverityUndefined
}

type Issue struct {
	ID          uuid.UUID
	ParkID      uuid.UUID
	Title       string
	Description string
	Severity    IssueSeverity
	IsResolved  bool
	ResolvedAt  time.Time
	FirstAt     time.Time
	LastAt      time.Time
}

type CreateIssueParams struct {
	ID         uuid.UUID
	ParkID     uuid.UUID
	Message    string
	Severity   IssueSeverity
	ReceivedAt time.Time
}

type UpdateIssueParams struct {
	Title       *string
	Description *string
	Severity    *IssueSeverity
}

type IssueFilters struct {
	Title      *string
	Severity   *IssueSeverity
	IsResolved *bool
	FromTime   *time.Time
	ToTime     *time.Time
}

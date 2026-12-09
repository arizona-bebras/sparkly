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

func (s IssueSeverity) ToString() string {
	switch s {
	case IssueSeverityInfo:
		return "undefined"
	case IssueSeverityLow:
		return "low"
	case IssueSeverityMedium:
		return "medium"
	case IssueSeverityHigh:
		return "high"
	case IssueSeverityCritical:
		return "critical"
	}

	return "indefined"
}

func SeverityFromString(s string) IssueSeverity {
	switch s {
	case "INFO", "info":
		return IssueSeverityInfo
	case "LOW", "low":
		return IssueSeverityLow
	case "MEDIUM", "medium":
		return IssueSeverityMedium
	case "HIGH", "high":
		return IssueSeverityHigh
	case "CRITICAL", "critical":
		return IssueSeverityCritical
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

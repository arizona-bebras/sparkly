package domain

import (
	"time"

	"github.com/google/uuid"
)

type Boot struct {
	ID              string
	DeviceID        uuid.UUID
	ReceivedAt      time.Time
	BuildID         *string
	Diagnostics     []string
	ResetReason     string
	FirmwareVersion string
	AgentVersion    string
}

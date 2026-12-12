package qproducers

import (
	"time"
)

type IssueMsg struct {
	ID         string    `json:"id"`
	ParkID     string    `json:"park_id"`
	Message    string    `json:"message"`
	Severity   string    `json:"severity"`
	ReceivedAt time.Time `json:"first_at"`
}

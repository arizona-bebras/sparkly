package services

import (
	"context"
	"fmt"
	"log"

	"github.com/google/uuid"

	"sparkly/analytics/internal/domain"
	msgq "sparkly/analytics/internal/qproducers"
)

type SymbolicatedBatchesRepo interface {
	StoreSymbolicatedBatch(ctx context.Context, batch domain.SymbolicatedBatch) error
}

type IncidentsQueue interface {
	Send(ctx context.Context, msg msgq.IssueMsg) error
}

type IncidentsRepo interface {
	StoreIncidents(ctx context.Context, incidents []domain.Incident) error
}

type SymbolicatedBatchesService struct {
	symbolicatedBatchesRepo SymbolicatedBatchesRepo
	incidentsRepo           IncidentsRepo
	incidentsQueue          IncidentsQueue
}

func NewSymbolicatedBatchesService(symbolicatedBatchesRepo SymbolicatedBatchesRepo, incidentsRepo IncidentsRepo, incidentsQueue IncidentsQueue) *SymbolicatedBatchesService {
	return &SymbolicatedBatchesService{
		symbolicatedBatchesRepo: symbolicatedBatchesRepo,
		incidentsRepo:           incidentsRepo,
		incidentsQueue:          incidentsQueue,
	}
}

func (s *SymbolicatedBatchesService) ProcessSymbolicatedBatch(ctx context.Context, batch domain.SymbolicatedBatch) error {
	logIncidents, err := extractLogIncidents(batch)
	if err != nil {
		return err
	}

	crashIncidents, err := extractCrashIncidents(batch)
	if err != nil {
		return err
	}

	incidents := append(logIncidents, crashIncidents...)

	if err := s.symbolicatedBatchesRepo.StoreSymbolicatedBatch(ctx, batch); err != nil {
		return fmt.Errorf("store symbolicated batch: %w", err)
	}

	if err := s.incidentsRepo.StoreIncidents(ctx, incidents); err != nil {
		return fmt.Errorf("store incidents: %w", err)
	}

	s.notifyIncident(ctx, incidents)

	return nil
}

func extractLogIncidents(batch domain.SymbolicatedBatch) ([]domain.Incident, error) {
	incidents := make([]domain.Incident, 0, len(batch.Output.Logs))
	for _, event := range batch.Output.Logs {
		if event.DefmtRawHex == nil || event.Level == nil {
			continue
		}

		level := domain.LogLevelFromString(*event.Level)
		if level != domain.ERROR && level != domain.FATAL {
			continue
		}

		incidentID, err := uuid.NewV7()
		if err != nil {
			return nil, fmt.Errorf("failed to generate ID for new incident: %w", err)
		}

		signature := "unknown"
		if event.Message != nil {
			signature = *event.Message
		}

		incidents = append(incidents, domain.Incident{
			ID:          incidentID.String(),
			ParkID:      batch.Identity.ParkID(),
			Fingerprint: *event.DefmtRawHex,
			Source:      domain.IncidentSourceLog,
			DeviceID:    batch.Identity.DeviceID(),
			BuildID:     event.BuildID,
			BootID:      event.BootID,
			ReciviedAt:  batch.ReceivedAt,
			MonotonicUS: *event.MonotonicUS,
			Severity:    domain.IncidentSeverityHigh,
			Signature:   signature,
			Confidence:  1,
			LogRefs:     []domain.LogRef{{BatchID: batch.ID, EventIndex: *event.Index}},
			Template:    event.DefmtRawHex,
			Attributes:  map[string]string{},
		})
	}

	return incidents, nil
}

func extractCrashIncidents(batch domain.SymbolicatedBatch) ([]domain.Incident, error) {
	incidents := make([]domain.Incident, 0, len(batch.Output.Crashes))
	for _, event := range batch.Output.Crashes {
		incidentID, err := uuid.NewV7()
		if err != nil {
			return nil, fmt.Errorf("failed to generate ID for new incident: %w", err)
		}

		signature := "unknown"
		if event.Reason != "" {
			signature = event.Reason
		}

		incidents = append(incidents, domain.Incident{
			ID:          incidentID.String(),
			ParkID:      batch.Identity.ParkID(),
			Fingerprint: event.Reason,
			Source:      domain.IncidentSourceCrash,
			DeviceID:    batch.Identity.DeviceID(),
			BuildID:     event.BuildID,
			BootID:      event.BootID,
			ReciviedAt:  batch.ReceivedAt,
			MonotonicUS: *event.MonotonicUS,
			Severity:    domain.IncidentSeverityCritical,
			Signature:   signature,
			Confidence:  1,
			CrashRef:    domain.CrashRef{BatchID: batch.ID, EventIndex: *event.Index},
			Template:    &event.Reason,
			Attributes:  map[string]string{},
		})
	}

	return incidents, nil
}

func (s *SymbolicatedBatchesService) notifyIncident(ctx context.Context, incidents []domain.Incident) {
	for _, i := range incidents {
		err := s.incidentsQueue.Send(ctx, msgq.IssueMsg{
			ID:         i.ID,
			ParkID:     i.ParkID.String(),
			Message:    i.Signature,
			Severity:   i.Severity.ToString(),
			ReceivedAt: i.ReciviedAt,
		})
		if err != nil {
			log.Printf("failed to send incident message to broker: %v", err)
		}
	}
}

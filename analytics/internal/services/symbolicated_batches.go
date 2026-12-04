package services

import (
	"context"
	"fmt"

	"github.com/google/uuid"

	"sparkly/analytics/internal/domain"
)

type SymbolicatedBatchesRepo interface {
	StoreSymbolicatedBatch(ctx context.Context, batch domain.SymbolicatedBatch) error
}

type IncidentsRepo interface {
	StoreIncidents(ctx context.Context, incidents []domain.Incident) error
}

type SymbolicatedBatchesService struct {
	symbolicatedBatchesRepo SymbolicatedBatchesRepo
	incidentsRepo           IncidentsRepo
}

func NewSymbolicatedBatchesService(symbolicatedBatchesRepo SymbolicatedBatchesRepo, incidentsRepo IncidentsRepo) *SymbolicatedBatchesService {
	return &SymbolicatedBatchesService{
		symbolicatedBatchesRepo: symbolicatedBatchesRepo,
		incidentsRepo:           incidentsRepo,
	}
}

func (s *SymbolicatedBatchesService) ProcessSymbolicatedBatch(ctx context.Context, batch domain.SymbolicatedBatch) error {
	incidents, err := extractLogIncidents(batch)
	if err != nil {
		return err
	}

	if err := s.symbolicatedBatchesRepo.StoreSymbolicatedBatch(ctx, batch); err != nil {
		return fmt.Errorf("store symbolicated batch: %w", err)
	}

	if err := s.incidentsRepo.StoreIncidents(ctx, incidents); err != nil {
		return fmt.Errorf("store incidents: %w", err)
	}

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

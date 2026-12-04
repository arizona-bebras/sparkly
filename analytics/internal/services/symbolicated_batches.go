package services

import (
	"context"

	"sparkly/analytics/internal/domain"
)

type SymbolicatedBacthesRepo interface {
	StoreSymbolicatedBatch(ctx context.Context, batch domain.SymbolicatedBatch) error
}

type IncidentsRepo interface {
	StoreIncidents(ctx context.Context, incidents []domain.Incident) error
}

type SymbolicatedBatchesService struct {
	symBatchesRepo SymbolicatedBacthesRepo
	incidentsRepo IncidentsRepo
}

func NewSymbolicatedBatchesService(symBatchesRepo SymbolicatedBacthesRepo, incidentsRepo IncidentsRepo) *SymbolicatedBatchesService {
	return &SymbolicatedBatchesService{
		symBatchesRepo: symBatchesRepo,
		incidentsRepo: incidentsRepo,
	}
}

func (s SymbolicatedBatchesService) ProcessSymbolicatedBatch(ctx context.Context, batch domain.SymbolicatedBatch) error {
	return nil
}
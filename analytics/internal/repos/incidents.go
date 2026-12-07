package repos

import (
	"context"
	"fmt"
	"time"

	"github.com/ClickHouse/clickhouse-go/v2/lib/driver"
	"github.com/google/uuid"

	"sparkly/analytics/internal/domain"
)

type IncidentsRepo struct {
	db driver.Conn
}

func NewIncidentsRepo(db driver.Conn) *IncidentsRepo {
	return &IncidentsRepo{db: db}
}

var emptyTuple = map[string]any{
	"batch_id":    uuid.Nil,
	"event_index": uint64(0),
}

type issueKey struct {
	parkID      uuid.UUID
	fingerprint string
}

func (r *IncidentsRepo) StoreIncidents(ctx context.Context, incidents []domain.Incident) error {
	if len(incidents) == 0 {
		return nil
	}

	issueRows := make([][]any, 0, len(incidents))
	incidentRows := make([][]any, 0, len(incidents))
	issueIDs := make(map[issueKey]uuid.UUID, len(incidents))

	for _, incident := range incidents {
		key := issueKey{parkID: incident.ParkID, fingerprint: incident.Fingerprint}
		issueID, exists := issueIDs[key]
		if !exists {
			issue, found, err := r.getIssue(ctx, incident.ParkID, incident.Fingerprint)
			if err != nil {
				return fmt.Errorf("failed to check if issue already exists: %w", err)
			}

			if found {
				issueID = issue.ID
			} else {
				issueID, err = uuid.NewV7()
				if err != nil {
					return fmt.Errorf("failed to generate ID for new issue: %w", err)
				}

				issueRows = append(issueRows, []any{
					incident.ParkID,
					incident.Fingerprint,
					issueID,
					incident.Signature,
					time.Now(),
					time.Now(),
				})
			}

			issueIDs[key] = issueID
		}

		incidentID, err := uuid.Parse(incident.ID)
		if err != nil {
			return fmt.Errorf("failed to parse incident ID: %w", err)
		}

		attributes := incident.Attributes
		if attributes == nil {
			attributes = map[string]string{}
		}

		incidentRows = append(incidentRows, []any{
			incidentID,
			incident.ParkID,
			issueID,
			incident.Fingerprint,
			incident.Source.ToString(),
			incident.DeviceID,
			incident.BootID,
			incident.BuildID,
			incident.ReciviedAt,
			incident.MonotonicUS,
			incident.Severity.ToString(),
			incident.Signature,
			incident.Confidence,
			crashRefValue(incident.CrashRef),
			logRefValues(incident.LogRefs),
			incident.Template,
			incident.Truncated,
			incident.SymbolsMissing,
			attributes,
		})
	}

	if err := insertBatch(ctx, r.db, insertIssuesQuery, issueRows); err != nil {
		return fmt.Errorf("insert issue fingerprints: %w", err)
	}

	if err := insertBatch(ctx, r.db, insertIncidentsQuery, incidentRows); err != nil {
		return fmt.Errorf("insert incidents: %w", err)
	}

	return nil
}

func crashRefValue(ref domain.CrashRef) any {
	if ref.BatchID == uuid.Nil {
		return emptyTuple
	}

	return map[string]any{
		"batch_id":    ref.BatchID,
		"event_index": ref.EventIndex,
	}
}

func logRefValues(refs []domain.LogRef) [][]any {
	values := make([][]any, 0, len(refs))
	for _, ref := range refs {
		values = append(values, []any{ref.BatchID, ref.EventIndex})
	}
	return values
}

const checkIssueQuery = "SELECT fingerprint, issue_id FROM issue_fingerprints FINAL WHERE park_id = ? AND fingerprint = ?"

type issueRow struct {
	Fingerprint string    `ch:"fingerprint"`
	ID          uuid.UUID `ch:"issue_id"`
}

func (r *IncidentsRepo) getIssue(ctx context.Context, parkID uuid.UUID, fingerprint string) (issueRow, bool, error) {
	var rows []issueRow
	if err := r.db.Select(ctx, &rows, checkIssueQuery, parkID, fingerprint); err != nil {
		return issueRow{}, false, fmt.Errorf("failed to get issue fingerprint from db: %w", err)
	}

	if len(rows) == 0 {
		return issueRow{}, false, nil
	}

	return rows[0], true, nil
}

const insertIssuesQuery = "INSERT INTO issue_fingerprints (" +
	"park_id, fingerprint, issue_id, signature, first_seen, last_seen)"

const insertIncidentsQuery = "INSERT INTO incidents (" +
	"incident_id, park_id, issue_id, fingerprint, source, device_id, boot_id, build_id, " +
	"received_at, monotonic_us, severity, signature, confidence, crash_ref, log_refs, " +
	"template, truncated, symbols_missing, attributes)"

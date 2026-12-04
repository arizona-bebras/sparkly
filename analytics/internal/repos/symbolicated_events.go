package repos

import (
	"context"
	"fmt"
	"time"

	"github.com/ClickHouse/clickhouse-go/v2/lib/driver"
	"github.com/google/uuid"

	"sparkly/analytics/internal/domain"
)

type SymbolicatedEventsRepo struct {
	db driver.Conn
}

func NewSymbolicatedEventsRepo(db driver.Conn) *SymbolicatedEventsRepo {
	return &SymbolicatedEventsRepo{db: db}
}

var emptyTuple = map[string]any{
    "batch_id":    uuid.Nil,
    "event_index": uint64(0),
}

// StoreSymbolicatedBatch uses a separate native ClickHouse insert per table.
// Rows written before a failed insert retain the same keys on delivery retry.
func (r *SymbolicatedEventsRepo) StoreSymbolicatedBatch(ctx context.Context, batch domain.SymbolicatedBatch) error {
	out := batch.Output
	diagnostics := out.DiagnosticsByEvent()
	common := func(event domain.SymbolicatedEvent) []any {
		return []any{batch.Identity.ParkID().String(), batch.Identity.DeviceID().String(), batch.ID.String(),
			*event.Index, batch.ReceivedAt, event.BootID, event.BuildID, *event.MonotonicUS, diagnostics[*event.Index]}
	}

	logs := make([][]any, 0, len(out.Logs))
	logIncidents := make([][]any, 0, len(out.Logs))
	newIssues := make([][]any, 0, len(out.Logs))
	for _, event := range out.Logs {
		logs = append(logs, append(common(event.SymbolicatedEvent), event.Level, event.Message,
			event.Module, frameTuples(event.Frames), event.Truncated, event.TraceStatus, event.DefmtRawHex))

		if event.DefmtRawHex == nil {
			continue
		}

		tempFingerprint := *event.DefmtRawHex
		if event.Level != nil && (domain.LogLevelFromString(*event.Level) == domain.ERROR ||
			domain.LogLevelFromString(*event.Level) == domain.FATAL) {
			issue, exists, err := r.getIssue(ctx, batch.Identity.ParkID(), tempFingerprint)
			if err != nil {
				return fmt.Errorf("failed to check if issue already exists: %w", err)
			}

			signature := "unknown"
			if event.Message != nil {
				signature = *event.Message
			}

			if !exists {
				issueID, err := uuid.NewV7()
				if err != nil {
					return fmt.Errorf("failed to generate ID for new issue: %w", err)
				}

				issue.ID = issueID
				newIssues = append(newIssues, []any{
					batch.Identity.ParkID(),
					tempFingerprint,
					issueID,
					signature,
					time.Now(),
					time.Now(),
				})
			}
			incidentID, err := uuid.NewV7()
			if err != nil {
				return fmt.Errorf("failed to generate ID for new incident: %w", err)
			}

			logIncidents = append(logIncidents, []any{
				incidentID,
				batch.Identity.ParkID(),
				issue.ID,
				tempFingerprint,
				"log",
				batch.Identity.DeviceID(),
				event.BootID,
				event.BuildID,
				batch.ReceivedAt,
				*event.MonotonicUS,
				"HIGH",
				signature,
				1.0,
				emptyTuple,
				[][]any{{batch.ID, *event.Index}},
				event.DefmtRawHex,
				false,
				false,
				map[string]string{},
			})
		}
	}
	if err := r.insertBatch(ctx, insertSymbolicatedLogs, logs); err != nil {
		return fmt.Errorf("insert logs: %w", err)
	}

	if err := r.insertIssuesFingerprints(ctx, newIssues); err != nil {
		return fmt.Errorf("insert issue fingerprints: %w", err)
	}

	if err := r.insertIncidents(ctx, logIncidents); err != nil {
		return fmt.Errorf("insert incidents: %w", err)
	}

	metrics := make([][]any, 0, len(out.Metrics))
	for _, event := range out.Metrics {
		metrics = append(metrics, append(common(event.SymbolicatedEvent), *event.MetricID, event.Name,
			event.Kind, event.Value, event.CounterDelta, event.DecodeStatus))
	}
	if err := r.insertBatch(ctx, insertSymbolicatedMetrics, metrics); err != nil {
		return fmt.Errorf("insert metrics: %w", err)
	}

	boots := make([][]any, 0, len(out.Boots))
	for _, event := range out.Boots {
		boots = append(boots, append(common(event.SymbolicatedEvent), event.ResetReason, event.RawResetReason,
			event.FirmwareVersion, event.AgentVersion))
	}
	if err := r.insertBatch(ctx, insertSymbolicatedBoots, boots); err != nil {
		return fmt.Errorf("insert boots: %w", err)
	}

	crashes := make([][]any, 0, len(out.Crashes))
	for _, event := range out.Crashes {
		crashes = append(crashes, append(common(event.SymbolicatedEvent), frameTuples(event.Frames),
			event.SP, event.Reason, event.Stack, event.Registers))
	}
	if err := r.insertBatch(ctx, insertSymbolicatedCrashes, crashes); err != nil {
		return fmt.Errorf("insert crashes: %w", err)
	}


	return nil
}

const symbolicatedEventColumns = "park_id, device_id, batch_id, event_index, received_at, boot_id, build_id, monotonic_us, diagnostics"

const insertSymbolicatedLogs = "INSERT INTO logs (" + symbolicatedEventColumns + `,
	level, message, module, frames, truncated, trace_status, defmt_raw_hex)`

const insertSymbolicatedMetrics = "INSERT INTO metrics (" + symbolicatedEventColumns + `,
	metric_id, name, kind, value, counter_delta, decode_status)`

const insertSymbolicatedBoots = "INSERT INTO boots (" + symbolicatedEventColumns + `,
	reset_reason, raw_reset_reason, firmware_version, agent_version)`

const insertSymbolicatedCrashes = "INSERT INTO crashes (" + symbolicatedEventColumns + `,
	frames, sp, reason, stack_hex, registers)`

func frameTuples(frames []domain.SymbolicatedFrame) [][]any {
	tuples := make([][]any, 0, len(frames))
	for _, frame := range frames {
		tuples = append(tuples, []any{*frame.PC, frame.Function, frame.File, frame.Line})
	}
	return tuples
}

func (r *SymbolicatedEventsRepo) insertBatch(ctx context.Context, query string, rows [][]any) error {
	if len(rows) == 0 {
		return nil
	}
	batch, err := r.db.PrepareBatch(ctx, query)
	if err != nil {
		return err
	}
	defer batch.Abort()
	for _, row := range rows {
		if err := batch.Append(row...); err != nil {
			return err
		}
	}
	return batch.Send()
}

const checkIssueQuery = "SELECT fingerprint, issue_id FROM issue_fingerprints FINAL WHERE park_id = ? AND fingerprint = ?"

type issueRow struct {
	Fingerprint string    `ch:"fingerprint"`
	ID          uuid.UUID `ch:"issue_id"`
}

func (r *SymbolicatedEventsRepo) getIssue(ctx context.Context, parkID uuid.UUID, fingerprint string) (issueRow, bool, error) {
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

func (r *SymbolicatedEventsRepo) insertIssuesFingerprints(ctx context.Context, rows [][]any) error {
	return r.insertBatch(ctx, insertIssuesQuery, rows)
}

const insertIncidentsQuery = "INSERT INTO incidents (" +
	"incident_id, park_id, issue_id, fingerprint, source, device_id, boot_id, build_id, " +
	"received_at, monotonic_us, severity, signature, confidence, crash_ref, log_refs, " +
	"template, truncated, symbols_missing, attributes)"

func (r *SymbolicatedEventsRepo) insertIncidents(ctx context.Context, rows [][]any) error {
	return r.insertBatch(ctx, insertIncidentsQuery, rows)
}

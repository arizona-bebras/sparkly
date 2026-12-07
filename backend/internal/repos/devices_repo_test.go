package repos

import (
	"strings"
	"testing"

	"github.com/google/uuid"
	"gorm.io/driver/postgres"
	"gorm.io/gorm"
)

func TestGetDeviceGroupsSelectsStoredColumns(t *testing.T) {
	db, err := gorm.Open(postgres.Open("host=localhost user=postgres dbname=sparkly"), &gorm.Config{
		DryRun:               true,
		DisableAutomaticPing: true,
	})
	if err != nil {
		t.Fatal(err)
	}
	var query string
	var args []any
	err = db.Callback().Query().After("gorm:query").Register("capture_device_groups_query", func(tx *gorm.DB) {
		query = tx.Statement.SQL.String()
		args = tx.Statement.Vars
	})
	if err != nil {
		t.Fatal(err)
	}

	deviceID := uuid.New()
	if _, err := NewDevicesRepo(db).GetDeviceGroups(t.Context(), deviceID); err != nil {
		t.Fatal(err)
	}
	if !strings.HasPrefix(query, `SELECT groups.* FROM "groups" JOIN "group_devices" ON `) {
		t.Fatalf("expected a query selecting stored group columns through group_devices, got %q", query)
	}
	if !strings.Contains(query, `"group_devices"."device_id" = $1`) || len(args) != 1 || args[0] != deviceID {
		t.Fatalf("expected the query to filter by device %v, got %q with arguments %v", deviceID, query, args)
	}
}

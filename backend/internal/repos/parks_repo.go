package repos

import (
	"context"
	"errors"
	"fmt"

	"sparkly/backend/internal/db/models"
	"sparkly/backend/internal/db/scope"
	"sparkly/backend/internal/domain"

	"github.com/google/uuid"
	"gorm.io/gorm"
)

type ParkRepo struct {
	db *gorm.DB
}

func NewParkRepo(db *gorm.DB) *ParkRepo {
	return &ParkRepo{
		db: db,
	}
}

func (r *ParkRepo) CreatePark(ctx context.Context, userID uuid.UUID, data domain.CreateParkParams) (domain.Park, error) {
	id, err := uuid.NewV7()
	if err != nil {
		return domain.Park{}, fmt.Errorf("failed to gen park id: %w", err)
	}

	park := models.Park{
		ID:           id,
		Name:         data.Name,
		Description:  data.Description,
		DevicesCount: 0,
	}

	err = r.db.WithContext(ctx).Transaction(func(tx *gorm.DB) error {
		if err := tx.Create(&park).Error; err != nil {
			return fmt.Errorf("create park db error: %w", err)
		}
		if err := tx.Model(&models.User{ID: userID}).Association("Parks").Append(&park); err != nil {
			return fmt.Errorf("failed to assign user to park: %w", err)
		}

		tokenId, err := uuid.NewV7()
		if err != nil {
			return fmt.Errorf("failed to gen token id: %w", err)
		}

		if err := tx.Create(&models.Token{
			ID:        tokenId,
			ParkID:    id,
			IsDefault: true,
			Token:     data.Token,
		}).Error; err != nil {
			return fmt.Errorf("failed to write token for park to db: %w", err)
		}

		return nil
	})

	if err != nil {
		return domain.Park{}, err
	}

	return park.ToDomain(), nil
}

func (r *ParkRepo) RequireParkMembership(ctx context.Context, userID, parkID uuid.UUID) error {
	var park models.Park
	err := r.db.WithContext(ctx).Select("id").Scopes(scope.UserParkScope(userID)).Take(&park, "id = ?", parkID).Error
	if errors.Is(err, gorm.ErrRecordNotFound) {
		return domain.ErrParkNotFound
	}
	return err
}

func (r *ParkRepo) GetParkByID(ctx context.Context, userID, parkID uuid.UUID) (domain.Park, error) {
	devicesCountSubQuery := r.db.Table("devices").
		Select("COUNT(1)").
		Where("devices.park_id = parks.id")

	tokenSubQuery := r.db.Table("tokens").
		Select("token").
		Where("tokens.park_id = parks.id AND is_default = true")

	var park models.Park
	err := r.db.Scopes(scope.UserParkScope(userID)).
		Select("parks.*, (?) AS devices_count, (?) AS default_token", devicesCountSubQuery, tokenSubQuery).
		First(&park, "parks.id = ?", parkID).Error
	if err != nil {
		if errors.Is(err, gorm.ErrRecordNotFound) {
			return domain.Park{}, domain.ErrParkNotFound
		}
		return domain.Park{}, fmt.Errorf("get park db error: %w", err)
	}

	if park.DefaultToken == "" {
		return domain.Park{}, domain.ErrTokenNotFound
	}

	domainPark := park.ToDomain()

	return domainPark, nil
}

func (r *ParkRepo) GetAllParks(ctx context.Context, userID uuid.UUID) ([]domain.Park, error) {

	devicesCountSubQuery := r.db.Table("devices").
		Select("COUNT(1)").
		Where("devices.park_id = parks.id")

	tokenSubQuery := r.db.Table("tokens").
		Select("token").
		Where("tokens.park_id = parks.id AND is_default = true")

	var parks []models.Park
	err := r.db.Scopes(scope.UserParkScope(userID)).
		Select("parks.*, (?) AS devices_count, (?) AS default_token", devicesCountSubQuery, tokenSubQuery).
		Find(&parks).Error
	if err != nil {
		return []domain.Park{}, fmt.Errorf("get parks db error: %w", err)
	}

	domainParks := make([]domain.Park, len(parks))
	for i, parkModel := range parks {
		domainParks[i] = parkModel.ToDomain()
	}
	return domainParks, nil
}

func (r *ParkRepo) UpdatePark(ctx context.Context, userID uuid.UUID, parkID uuid.UUID, data domain.UpdateParkParams) (domain.Park, error) {
	var park models.Park

	err := r.db.WithContext(ctx).Transaction(func(tx *gorm.DB) error {
		upd := tx.Scopes(scope.UserParkScope(userID)).
			Model(&models.Park{}).
			Where("id = ?", parkID).
			Updates(models.Park{
				Name:        data.Name,
				Description: data.Description,
			})

		if upd.Error != nil {
			return fmt.Errorf("update park db error: %w", upd.Error)
		}
		if upd.RowsAffected == 0 {
			return domain.ErrParkNotFound
		}

		devicesCountSubQuery := tx.Table("devices").
			Select("COUNT(1)").
			Where("devices.park_id = parks.id")

		tokenSubQuery := tx.Table("tokens").
			Select("token").
			Where("tokens.park_id = parks.id AND is_default = true").
			Limit(1)

		return tx.Select("parks.*, (?) AS devices_count, (?) AS default_token", devicesCountSubQuery, tokenSubQuery).
			First(&park, "parks.id = ?", parkID).Error
	})

	if err != nil {
		if errors.Is(err, domain.ErrParkNotFound) {
			return domain.Park{}, domain.ErrParkNotFound
		}
		return domain.Park{}, err
	}

	return park.ToDomain(), nil
}

func (r *ParkRepo) DeletePark(ctx context.Context, userID, parkID uuid.UUID) error {
	if del := r.db.Scopes(scope.UserParkScope(userID)).Delete(&models.Park{ID: parkID}); del.Error != nil {
		return fmt.Errorf("delete parks db error: %w", del.Error)
	} else if del.RowsAffected == 0 {
		return domain.ErrParkNotFound
	}

	return nil
}

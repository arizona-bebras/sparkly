package models

import (
	"sparkly/backend/internal/domain"
	"time"

	"github.com/google/uuid"
)

type IssueSeverity string

const (
	IssueSeverityInfo     IssueSeverity = "info"
	IssueSeverityLow      IssueSeverity = "low"
	IssueSeverityMedium   IssueSeverity = "medium"
	IssueSeverityHigh     IssueSeverity = "high"
	IssueSeverityCritical IssueSeverity = "critical"
)

func SeverityFromDomain(domainSeverity domain.IssueSeverity) IssueSeverity {
	switch domainSeverity {
	case domain.IssueSeverityInfo:
		return IssueSeverityInfo
	case domain.IssueSeverityLow:
		return IssueSeverityLow
	case domain.IssueSeverityMedium:
		return IssueSeverityMedium
	case domain.IssueSeverityHigh:
		return IssueSeverityHigh
	case domain.IssueSeverityCritical:
		return IssueSeverityCritical
	}

	return IssueSeverityInfo // TODO: add unspecified severity to enum
}

type User struct {
	ID            uuid.UUID      `gorm:"type:uuid;primaryKey"`
	Email         string         `gorm:"uniqueIndex;not null"`
	Password      string         `gorm:"not null"`
	Parks         []Park         `gorm:"many2many:user_parks;constraint:OnDelete:CASCADE;"`
	RefreshTokens []RefreshToken `gorm:"foreignKey:UserID;constraint:OnUpdate:CASCADE,OnDelete:CASCADE;"`
}

func (User) TableName() string {
	return "users"
}

func (u *User) ToDomain() domain.User {
	return domain.User{
		ID:       u.ID,
		Email:    u.Email,
		Password: u.Password,
	}
}

func FromDomain(u *domain.User) User {
	return User{
		ID:       u.ID,
		Email:    u.Email,
		Password: u.Password,
	}
}

type Park struct {
	ID           uuid.UUID `gorm:"type:uuid;primaryKey"`
	Name         string    `gorm:"not null"`
	Description  string
	Users        []User    `gorm:"many2many:user_parks"`
	Groups       []Group   `gorm:"foreignKey:ParkID;constraint:OnUpdate:CASCADE,OnDelete:CASCADE;"`
	Devices      []Device  `gorm:"foreignKey:ParkID;constraint:OnUpdate:CASCADE,OnDelete:CASCADE;"`
	DevicesCount int       `gorm:"->;-:migration"`
	Issues       []Issue   `gorm:"foreignKey:ParkID;constraint:OnUpdate:CASCADE,OnDelete:CASCADE;"`
	Builds       []Build   `gorm:"foreignKey:ParkID;constraint:OnUpdate:CASCADE,OnDelete:CASCADE;"`
	Releases     []Release `gorm:"foreignKey:ParkID;constraint:OnUpdate:CASCADE,OnDelete:CASCADE;"`
	Tokens       Token     `gorm:"foreignKey:ParkID;constraint:OnUpdate:CASCADE,OnDelete:CASCADE;"`
	DefaultToken string    `gorm:"->;-:migration"`
}

func (Park) TableName() string {
	return "parks"
}

func (p Park) ToDomain() domain.Park {
	return domain.Park{
		ID:           p.ID,
		Name:         p.Name,
		Desc:         p.Description,
		DevicesCount: p.DevicesCount,
		Token:        p.DefaultToken,
	}
}

func (_ Park) FromDomain(p domain.Park) Park {
	return Park{
		ID:          p.ID,
		Name:        p.Name,
		Description: p.Desc,
	}
}

type Group struct {
	ID           uuid.UUID `gorm:"type:uuid;primaryKey"`
	Name         string    `gorm:"not null"`
	Description  string
	ParkID       uuid.UUID `gorm:"type:uuid;not null;index"`
	Devices      []Device  `gorm:"many2many:group_devices"`
	DevicesCount int       `gorm:"->;-:migration"`
	Tokens       []Token   `gorm:"many2many:group_tokens"`
}

func (Group) TableName() string {
	return "groups"
}

func (g Group) ToDomain() domain.Group {
	return domain.Group{
		ID:           g.ID,
		Name:         g.Name,
		Description:  g.Description,
		DevicesCount: g.DevicesCount,
		ParkID:       g.ParkID,
	}
}

func (_ Group) FromDomain(g domain.Group) Group {
	return Group{
		ID:          g.ID,
		Name:        g.Name,
		Description: g.Description,
		ParkID:      g.ParkID,
	}
}

type Device struct {
	ID       uuid.UUID   `gorm:"type:uuid;primaryKey"`
	Name     string      `gorm:"not null"`
	ParkID   uuid.UUID   `gorm:"type:uuid;not null;index"`
	Token    string      `gorm:"not null"`
	Groups   []Group     `gorm:"many2many:group_devices"`
	GroupIDs []uuid.UUID `gorm:"-"`
	BuildID  *uuid.UUID  `gorm:"type:uuid;index"`
	JoinedAt time.Time
}

func (Device) TableName() string {
	return "devices"
}

func (d *Device) ToDomain() domain.Device {
	groupIDs := d.GroupIDs
	if len(groupIDs) == 0 && len(d.Groups) > 0 {
		groupIDs = make([]uuid.UUID, 0, len(d.Groups))
		for _, g := range d.Groups {
			groupIDs = append(groupIDs, g.ID)
		}
	}
	return domain.Device{
		ID:       d.ID,
		Name:     d.Name,
		ParkID:   d.ParkID,
		GroupIDs: groupIDs,
	}
}

type Token struct {
	ID        uuid.UUID `gorm:"type:uuid;primaryKey"`
	ParkID    uuid.UUID `gorm:"type:uuid;not null;index"`
	Groups    []Group   `gorm:"many2many:group_tokens;"`
	IsDefault bool
	Token     string `gorm:"uniqueIndex;not null"`
}

func (Token) TableName() string {
	return "tokens"
}

type Issue struct {
	ID          uuid.UUID `gorm:"type:uuid;primaryKey"`
	ParkID      uuid.UUID `gorm:"type:uuid;not null;index"`
	Title       string    `gorm:"not null"`
	Description string
	Severity    IssueSeverity `gorm:"type:issue_severity;not null;default:'info'"`
	IsResolved  bool
	ResolvedAt  time.Time
	FirstAt     time.Time
	LastAt      time.Time
}

func (Issue) TableName() string {
	return "issues"
}

func (i *Issue) ToDomain() domain.Issue {
	return domain.Issue{
		ID:          i.ID,
		ParkID:      i.ParkID,
		Title:       i.Title,
		Description: i.Description,
		Severity:    domain.SeverityFromString(string(i.Severity)),
		IsResolved:  i.IsResolved,
		ResolvedAt:  i.ResolvedAt,
		FirstAt:     i.FirstAt,
		LastAt:      i.LastAt,
	}
}

type Build struct {
	ID           uuid.UUID  `gorm:"type:uuid;primaryKey"`
	ParkID       uuid.UUID  `gorm:"type:uuid;not null;index"`
	ReleaseID    *uuid.UUID `gorm:"type:uuid;index"`
	Commit       string
	ElfObjectKey string
	CreatedAt    time.Time
}

func (Build) TableName() string {
	return "builds"
}

func (b *Build) ToDomain() domain.Build {
	var releaseID uuid.UUID
	if b.ReleaseID != nil {
		releaseID = *b.ReleaseID
	}
	return domain.Build{
		ID:           b.ID,
		ParkID:       b.ParkID,
		ReleaseID:    releaseID,
		Commit:       b.Commit,
		ElfObjectKey: b.ElfObjectKey,
		CreatedAt:    b.CreatedAt,
	}
}

type Release struct {
	ID        uuid.UUID `gorm:"type:uuid;primaryKey"`
	ParkID    uuid.UUID `gorm:"type:uuid;not null;index"`
	Builds    []Build   `gorm:"foreignKey:ReleaseID;constraint:OnUpdate:CASCADE,OnDelete:CASCADE;"`
	Name      string    `gorm:"not null;"`
	Version   string    `gorm:"not null;default:'0.1'"`
	CreatedAt time.Time
}

func (Release) TableName() string {
	return "releases"
}

func (r *Release) ToDomain() domain.Release {
	return domain.Release{
		ID:        r.ID,
		ParkID:    r.ParkID,
		Name:      r.Name,
		Version:   r.Version,
		CreatedAt: r.CreatedAt,
	}
}

type KeyStatus string

const (
	KeyStatusActive  KeyStatus = "active"
	KeyStatusRotated KeyStatus = "rotated"
	KeyStatusRevoked KeyStatus = "revoked"
)

type SigningKey struct {
	ID           uuid.UUID `gorm:"type:uuid;primaryKey"`
	KID          string    `gorm:"type:varchar(64);uniqueIndex;not null"`
	EncryptedKey []byte    `gorm:"type:bytea;not null"`
	Algorithm    string    `gorm:"type:varchar(16);not null"`
	Status       KeyStatus `gorm:"type:varchar(7);not null'default:active"`
	CreatedAt    time.Time `gorm:"not null"`
	ExpiresAt    time.Time `gorm:"not null"`
}

func (SigningKey) TableName() string {
	return "signing_keys"
}

type RefreshToken struct {
	ID        uuid.UUID `gorm:"type:uuid;primaryKey"`
	UserID    uuid.UUID `gorm:"type:uuid;not null;index"`
	User      User      `gorm:"foreignKey:UserID;references:ID"`
	Revoked   bool
	CreatedAt time.Time
	ExpiresAt time.Time
}

func (RefreshToken) TableName() string {
	return "refresh_tokens"
}

func (t *RefreshToken) ToDomain() domain.RefreshToken {
	return domain.RefreshToken{
		ID:        t.ID,
		Revoked:   t.Revoked,
		ExpiresAt: t.ExpiresAt,
	}
}

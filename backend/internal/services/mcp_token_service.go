package services

import (
	"context"
	"fmt"
	"time"

	"sparkly/backend/internal/domain"
	"sparkly/backend/internal/metadata"

	"github.com/golang-jwt/jwt/v5"
	"github.com/google/uuid"
)

const mcpTokenLifetime = 30 * time.Minute

type ParkMembership interface {
	RequireParkMembership(ctx context.Context, userID, parkID uuid.UUID) error
}

type MCPTokenService struct {
	membership  ParkMembership
	signingKeys KeyManager
}

func NewMCPTokenService(membership ParkMembership, signingKeys KeyManager) *MCPTokenService {
	return &MCPTokenService{membership: membership, signingKeys: signingKeys}
}

func (s *MCPTokenService) Issue(ctx context.Context, park string) (string, time.Time, error) {
	user, err := metadata.UserIDFromContext(ctx)
	if err != nil {
		return "", time.Time{}, err
	}
	userID, err := uuid.Parse(user)
	if err != nil || userID == uuid.Nil {
		return "", time.Time{}, domain.ErrUnknownUser
	}
	parkID, err := uuid.Parse(park)
	if err != nil || parkID == uuid.Nil {
		return "", time.Time{}, domain.ErrInvalidID
	}
	if err := s.membership.RequireParkMembership(ctx, userID, parkID); err != nil {
		return "", time.Time{}, err
	}

	key, kid, err := s.signingKeys.GetCurrSignKey(ctx)
	if err != nil {
		return "", time.Time{}, fmt.Errorf("load MCP signing key: %w", err)
	}
	issuedAt := time.Now().UTC().Truncate(time.Second)
	expiresAt := issuedAt.Add(mcpTokenLifetime)
	token := jwt.NewWithClaims(jwt.SigningMethodRS256, jwt.MapClaims{
		"iss":     "sparkly-backend",
		"aud":     "sparkly-mcp",
		"sub":     userID.String(),
		"park_id": parkID.String(),
		"type":    "mcp",
		"iat":     issuedAt.Unix(),
		"exp":     expiresAt.Unix(),
	})
	token.Header["kid"] = kid
	signed, err := token.SignedString(key)
	if err != nil {
		return "", time.Time{}, fmt.Errorf("sign MCP token: %w", err)
	}
	return signed, expiresAt, nil
}

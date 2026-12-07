package services

import (
	"context"
	"crypto/rand"
	"crypto/rsa"
	"errors"
	"testing"
	"time"

	"sparkly/backend/internal/domain"
	"sparkly/backend/internal/metadata"

	"github.com/golang-jwt/jwt/v5"
	"github.com/google/uuid"
)

type checkParkMembership func(context.Context, uuid.UUID, uuid.UUID) error

func (check checkParkMembership) RequireParkMembership(ctx context.Context, userID, parkID uuid.UUID) error {
	return check(ctx, userID, parkID)
}

type getMCPSigningKey func(context.Context) (*rsa.PrivateKey, string, error)

func (get getMCPSigningKey) GetCurrSignKey(ctx context.Context) (*rsa.PrivateKey, string, error) {
	return get(ctx)
}

func TestIssueMCPTokenForSessionPark(t *testing.T) {
	user, park := uuid.New(), uuid.New()
	key, err := rsa.GenerateKey(rand.Reader, 2048)
	if err != nil {
		t.Fatal(err)
	}
	service := NewMCPTokenService(
		checkParkMembership(func(_ context.Context, userID, parkID uuid.UUID) error {
			if userID == user && parkID == park {
				return nil
			}
			return domain.ErrParkNotFound
		}),
		getMCPSigningKey(func(context.Context) (*rsa.PrivateKey, string, error) {
			return key, "backend-signing-key", nil
		}),
	)
	ctx := context.WithValue(t.Context(), metadata.UserIDContextKey, user.String())
	signed, expiresAt, err := service.Issue(ctx, park.String())
	if err != nil {
		t.Fatal(err)
	}
	parsed, err := jwt.Parse(signed, func(token *jwt.Token) (any, error) {
		if token.Header["kid"] != "backend-signing-key" {
			return nil, errors.New("wrong signing key ID")
		}
		return &key.PublicKey, nil
	}, jwt.WithValidMethods([]string{"RS256"}), jwt.WithIssuer("sparkly-backend"),
		jwt.WithAudience("sparkly-mcp"), jwt.WithSubject(user.String()), jwt.WithExpirationRequired())
	if err != nil {
		t.Fatal(err)
	}
	claims := parsed.Claims.(jwt.MapClaims)
	if claims["park_id"] != park.String() || claims["type"] != "mcp" {
		t.Fatalf("unexpected park or token type: %v", claims)
	}
	issued, err := claims.GetIssuedAt()
	if err != nil || issued == nil {
		t.Fatalf("invalid issuance time: %v, %v", issued, err)
	}
	expires, err := claims.GetExpirationTime()
	if err != nil || expires == nil || !expires.Time.Equal(expiresAt) || expiresAt.Sub(issued.Time) != 30*time.Minute {
		t.Fatalf("invalid expiration: %v at %v, %v", expires, expiresAt, err)
	}
}

func TestIssueMCPTokenRejectsNoSessionAndNoMembership(t *testing.T) {
	service := NewMCPTokenService(
		checkParkMembership(func(context.Context, uuid.UUID, uuid.UUID) error {
			return domain.ErrParkNotFound
		}),
		getMCPSigningKey(func(context.Context) (*rsa.PrivateKey, string, error) {
			t.Fatal("denied session reached signing")
			return nil, "", nil
		}),
	)
	ctx := context.WithValue(t.Context(), metadata.UserIDContextKey, uuid.NewString())
	for _, tc := range []struct {
		ctx  context.Context
		park string
		want error
	}{
		{t.Context(), uuid.NewString(), domain.ErrUnknownUser},
		{ctx, uuid.Nil.String(), domain.ErrInvalidID},
		{ctx, uuid.NewString(), domain.ErrParkNotFound},
	} {
		if token, _, err := service.Issue(tc.ctx, tc.park); token != "" || !errors.Is(err, tc.want) {
			t.Fatalf("Issue error = %v, want %v", err, tc.want)
		}
	}
}

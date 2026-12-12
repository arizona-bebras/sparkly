package qconsumers

import (
	"bytes"
	"context"
	"encoding/json"
	"errors"
	"fmt"
	"log"

	"sparkly/backend/internal/domain"
	"sparkly/backend/internal/rmqconn"

	"github.com/google/uuid"
	amqp "github.com/rabbitmq/amqp091-go"
)

type IssueService interface {
	CreateIssue(ctx context.Context, params domain.CreateIssueParams) (domain.Issue, error)
}

type IssuesConsumer struct {
	ch      *amqp.Channel
	service IssueService
}

func NewIssuesConsumer(broker *rmqconn.MessageBroker, service IssueService, qName string) (*IssuesConsumer, error) {
	if service == nil {
		return nil, fmt.Errorf("issue service cannot be nil")
	}

	if _, err := broker.Chan.QueueDeclare(qName, true, false, false, false, nil); err != nil {
		return nil, fmt.Errorf("failed to declare %s queue: %w", qName, err)
	}

	return &IssuesConsumer{
		ch:      broker.Chan,
		service: service,
	}, nil
}

func (c *IssuesConsumer) processMessage(ctx context.Context, rawMsg amqp.Delivery) error {
	if rawMsg.ContentType != "application/json" {
		return fmt.Errorf("message broker, issues queue error: %w", domain.ErrWrongBrokerMsgContentType)
	}

	r := bytes.NewReader(rawMsg.Body)

	var msg IssueMsg
	if err := json.NewDecoder(r).Decode(&msg); err != nil {
		return fmt.Errorf("%w: %w", domain.ErrInvalidBrokerMsg, err)
	}

	issueID, err := uuid.Parse(msg.ID)
	if err != nil {
		return fmt.Errorf("failed to parse issue uuid: %w", err)
	}

	parkID, err := uuid.Parse(msg.ParkID)
	if err != nil {
		return fmt.Errorf("failed to parse issue uuid: %w", err)
	}

	_, err = c.service.CreateIssue(ctx, domain.CreateIssueParams{
		ID:         issueID,
		ParkID:     parkID,
		Message:    msg.Message,
		Severity:   domain.SeverityFromString(msg.Severity),
		ReceivedAt: msg.ReceivedAt,
	})
	if err != nil {
		return fmt.Errorf("failed to create issue: %w", err)
	}

	return nil
}

func (c *IssuesConsumer) handleDelivery(ctx context.Context, msg amqp.Delivery) error {
	if err := c.processMessage(ctx, msg); err != nil {
		if nackErr := msg.Nack(false, false); nackErr != nil {
			log.Printf("issues queue error: failed to nack message: %v", nackErr)
		}

		if errors.Is(err, domain.ErrInvalidBrokerMsg) {
			log.Printf("issues queue error: invalid message format")
			return nil
		}

		if errors.Is(err, domain.ErrWrongBrokerMsgContentType) {
			log.Printf("issues queue error: wrong content type, must be application/json")
			return nil
		}

		return fmt.Errorf("broker unspecified error: %w", err)
	}

	if ackErr := msg.Ack(false); ackErr != nil {
		log.Printf("issues queue error:failed to ack message: %v", ackErr)
	}

	return nil
}

func (c *IssuesConsumer) consumeLoop(ctx context.Context, msgs <-chan amqp.Delivery) {
	for {
		select {
		case <-ctx.Done():
			if c.ch != nil {
				c.ch.Close()
			}
			return
		case msg, ok := <-msgs:
			if !ok {
				return
			}
			if err := c.processMessage(ctx, msg); err != nil {
				select {
				case <-ctx.Done():
					if c.ch != nil {
						c.ch.Close()
					}
					return
				default:
					log.Printf("issue queue error: %v", err)
				}
			}
		}
	}
}

func (c *IssuesConsumer) Listen(ctx context.Context, qName string) error {
	msgs, err := c.ch.Consume(qName, "", false, false, false, false, nil)
	if err != nil {
		return fmt.Errorf("failed to register rabbitmq group_membership consumer: %w", err)
	}

	go c.consumeLoop(ctx, msgs)

	return nil
}

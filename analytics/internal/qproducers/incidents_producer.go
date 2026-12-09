package qproducers

import (
	"context"
	"encoding/json"
	"fmt"

	amqp "github.com/rabbitmq/amqp091-go"
	"sparkly/analytics/internal/rmqconn"
)

type IssuesProducer struct {
	ch    *amqp.Channel
	queue string
}

func NewIssuesProducer(broker *rmqconn.MessageBroker, qName string) (*IssuesProducer, error) {
	if _, err := broker.Chan.QueueDeclare(qName, true, false, false, false, nil); err != nil {
		return nil, fmt.Errorf("failed to declare %s queue: %w", qName, err)
	}
	return &IssuesProducer{
		ch:    broker.Chan,
		queue: qName,
	}, nil
}

func (p *IssuesProducer) Send(ctx context.Context, msg IssueMsg) error {
	binMsg, err := json.Marshal(msg)
	if err != nil {
		return fmt.Errorf("failed to encode incident message: %w", err)
	}

	if err := p.ch.PublishWithContext(ctx, "", p.queue, false, false, amqp.Publishing{
		ContentType:  "application/json",
		DeliveryMode: amqp.Persistent,
		MessageId:    msg.ID,
		Body:         binMsg,
	}); err != nil {
		return fmt.Errorf("failed to produce incident message: %w", err)
	}

	return nil
}

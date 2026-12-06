package msgq_producers

import (
	"context"
	"encoding/json"
	"fmt"

	amqp "github.com/rabbitmq/amqp091-go"
	"sparkly/analytics/internal/rmqconn"
)

type IncidentsProducer struct {
	ch    *amqp.Channel
	queue string
}

func NewIncidensProducer(broker *rmqconn.MessageBroker, qName string) (*IncidentsProducer, error) {
	if _, err := broker.Chan.QueueDeclare(qName, true, false, false, false, nil); err != nil {
		return nil, fmt.Errorf("failed to declare %s queue: %w", qName, err)
	}
	return &IncidentsProducer{
		ch:    broker.Chan,
		queue: qName,
	}, nil
}

func (p *IncidentsProducer) Send(ctx context.Context, msg IncidentMsg) error {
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

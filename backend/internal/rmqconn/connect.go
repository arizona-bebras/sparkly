package rmqconn

import (
	"fmt"

	amqp "github.com/rabbitmq/amqp091-go"
)

type MessageBroker struct {
	Conn *amqp.Connection
	Chan   *amqp.Channel
}

func NewMessageBroker(url string) (*MessageBroker, error) {
	if url == "" {
		url = "amqp://sparkly:sparkly@127.0.0.1:5672/"
	}

	conn, err := amqp.Dial(url)
	if err != nil {
		return nil, fmt.Errorf("failed to connect to rabbitmq service: %w", err)
	}

	ch, err := conn.Channel()
	if err != nil {
		conn.Close()
		return nil, fmt.Errorf("failed to get channel from rabbitmq connect: %w", err)
	}

	return &MessageBroker{
		Conn: conn,
		Chan:   ch,
	}, nil
}

func (b *MessageBroker) Close() error {
	var chErr error
	if b.Chan != nil {
		chErr = b.Chan.Close()
	}
	var connErr error
	if b.Conn != nil {
		connErr = b.Conn.Close()
	}
	if chErr != nil {
		return chErr
	}
	return connErr
}

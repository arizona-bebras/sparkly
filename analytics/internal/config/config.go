package config

import (
	"fmt"
	"os"
	"strconv"
)

const DefaultRawPersistenceWorkers = 4

type Config struct {
	Port                  string
	RabbitMQURL           string
	RawPersistenceWorkers int
	GatewayURL            string
}

func Load() (Config, error) {
	cfg := Config{Port: os.Getenv("PORT"), RabbitMQURL: os.Getenv("RABBITMQ_URL"), RawPersistenceWorkers: DefaultRawPersistenceWorkers}
	if cfg.Port == "" {
		cfg.Port = "8081"
	}
	cfg.GatewayURL = os.Getenv("GATEWAY_URL")
	if cfg.GatewayURL == "" {
		cfg.GatewayURL = "http://localhost:10000"
	}
	if value := os.Getenv("RAW_PERSISTENCE_WORKERS"); value != "" {
		count, err := strconv.Atoi(value)
		if err != nil || count < 1 {
			return Config{}, fmt.Errorf("RAW_PERSISTENCE_WORKERS must be a positive integer")
		}
		cfg.RawPersistenceWorkers = count
	}
	return cfg, nil
}

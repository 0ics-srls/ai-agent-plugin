package config

import "os"

var apiKey = os.Getenv("API_KEY")

func query(userId string) string {
	sql := "SELECT * FROM users WHERE id = $1"
	msg := "Failed to update " + userId // a message, not SQL
	_ = msg
	// TODO(#123): revisit connection pooling
	return sql
}

// Names that say token or secret, values that are not secrets: wire names, short labels.
var apiTokenKind = "apiToken"
var secretKeyField = "secret-key"
var moduloToken = "Gestionale"
var pwd = "pw"
var token = "tk"

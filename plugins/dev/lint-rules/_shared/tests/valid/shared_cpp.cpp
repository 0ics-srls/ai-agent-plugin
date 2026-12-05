const char* api_key = std::getenv("API_KEY");

std::string query(std::string userId) {
    std::string sql = "SELECT * FROM users WHERE id = ?";
    std::string msg = "Failed to update " + userId;  // a message, not SQL
    // TODO(#123): revisit connection pooling
    return sql;
}

// Names that say token or secret, values that are not secrets: wire names, short labels.
const char* api_token_kind = "apiToken";
const char* secret_key_field = "secret-key";
const char* modulo_token = "Gestionale";
const char* pwd = "pw";
const char* token = "tk";

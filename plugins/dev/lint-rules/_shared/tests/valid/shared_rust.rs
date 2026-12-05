fn query(user_id: &str) -> String {
    let api_key = std::env::var("API_KEY").unwrap();
    let sql = "SELECT * FROM users WHERE id = $1".to_string();
    let msg = "Failed to update ".to_string() + user_id; // a message, not SQL
    // TODO(#123): revisit connection pooling
    sql
}

// Names that say token or secret, values that are not secrets: wire names, short labels.
const API_TOKEN_KIND: &str = "apiToken";
const SECRET_KEY_FIELD: &str = "secret-key";
const MODULO_TOKEN: &str = "Gestionale";
const PWD: &str = "pw";
const TOKEN: &str = "tk";

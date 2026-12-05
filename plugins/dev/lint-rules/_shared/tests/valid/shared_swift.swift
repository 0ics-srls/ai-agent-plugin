let apiKey = ProcessInfo.processInfo.environment["API_KEY"]

func query(userId: String) -> String {
    let sql = "SELECT * FROM users WHERE id = ?"
    let msg = "Failed to update " + userId  // a message, not SQL
    // TODO(#123): revisit connection pooling
    return sql
}

// Names that say token or secret, values that are not secrets: wire names, short labels.
let apiTokenKind = "apiToken"
let secretKeyField = "secret-key"
let moduloToken = "Gestionale"
let pwd = "pw"
let token = "tk"

class Config {
    val apiKey = System.getenv("API_KEY")

    // Names that say token or secret, values that are not secrets: wire names, short labels.
    val apiTokenKind = "apiToken"
    val secretKeyField = "secret-key"
    val moduloToken = "Gestionale"
    val pwd = "pw"
    val token = "tk"

    fun query(userId: String) {
        val sql = "SELECT * FROM users WHERE id = ?"
        val msg = "Failed to update " + userId  // a message, not SQL
        // TODO(#123): revisit connection pooling
    }
}

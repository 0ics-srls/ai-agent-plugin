public class Config {
    String apiKey = System.getenv("API_KEY");

    // Names that say token or secret, values that are not secrets: wire names, short labels.
    static final String API_TOKEN_KIND = "apiToken";
    static final String SECRET_KEY_FIELD = "secret-key";
    static final String MODULO_TOKEN = "Gestionale";
    static final String PWD = "pw";
    static final String TOKEN = "tk";

    void query(String userId) {
        String sql = "SELECT * FROM users WHERE id = ?";
        String msg = "Failed to update " + userId;  // a message, not SQL
        // TODO(#123): revisit connection pooling
    }
}

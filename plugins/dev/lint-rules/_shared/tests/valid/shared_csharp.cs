public class Config
{
    public string ApiKey = Environment.GetEnvironmentVariable("API_KEY");

    // Names that say token or secret, values that are not secrets: wire names, short labels.
    public const string ApiTokenKind = "apiToken";
    public const string SecretKeyField = "secret-key";
    public const string ModuloToken = "Gestionale";
    public const string Pwd = "pw";
    public const string Token = "tk";

    public void Query(string userId)
    {
        var sql = "SELECT * FROM users WHERE id = @id";
        var msg = "Failed to update " + userId;  // a message, not SQL
        // TODO(#123): revisit connection pooling
    }
}

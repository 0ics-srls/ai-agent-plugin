const apiKey = process.env.API_KEY;
const dbPassword = loadSecret("db");

// Names that say token or secret, values that are not secrets: wire names, short labels.
const apiTokenKind = "apiToken";
const secretKeyField = "secret-key";
const MODULO_TOKEN = 'Gestionale';
const pw = 'pw';
const token = 'tk';

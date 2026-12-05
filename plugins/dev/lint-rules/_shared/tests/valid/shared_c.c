#include <stdlib.h>

const char* read_key(void) { return getenv("API_KEY"); }

const char* customer_query(void) {
  // TODO(#123): revisit connection pooling
  return "SELECT * FROM customer WHERE id = $1";
}

/* Names that say token or secret, values that are not secrets: wire names, short labels. */
const char* api_token_kind = "apiToken";
const char* secret_key_field = "secret-key";
const char* modulo_token = "Gestionale";
const char* pwd = "pw";
const char* token = "tk";

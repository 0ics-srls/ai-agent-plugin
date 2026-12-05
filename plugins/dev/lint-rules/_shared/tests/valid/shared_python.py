import os

api_key = os.environ["API_KEY"]


def query(user_id):
    sql = "SELECT * FROM users WHERE id = %s"
    msg = "Failed to update " + user_id  # a message, not SQL
    # TODO(#123): revisit connection pooling
    return sql


# Names that say token or secret, values that are not secrets: wire names, short labels.
API_TOKEN_KIND = "apiToken"
SECRET_KEY_FIELD = "secret-key"
MODULO_TOKEN = "Gestionale"
PWD = "pw"
TOKEN = "tk"

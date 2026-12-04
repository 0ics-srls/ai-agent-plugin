"""fetch: for each catalog item, download the CSV and upsert its rows into the dataset; one transaction per item.
Idempotent: a row whose content did not change is not written again, so a repeated item changes nothing."""
import csv
import hashlib
import io
import json
import urllib.error
import urllib.request

from proc import ProcError, progress

SCHEMA = "ds___PKG_SNAKE__"  # the package's dataset schema: the class role has no search_path, so every table is qualified

CONFIG_SCHEMA = {
    "type": "object",
    "properties": {
        "items": {"type": "array"},
        "keyColumn": {"type": "string", "default": "id"},
        "sourceId": {"type": "string"},
        "connString": {"type": "string"},
        "dryRun": {"type": "boolean", "default": False},
    },
}
OUTPUT_SCHEMA = {"type": "object", "properties": {"metrics": {"type": "object"}}}

UPSERT = f"""
INSERT INTO {SCHEMA}.records (id, data, row_hash, source_id) VALUES (%s, %s::jsonb, %s, %s)
ON CONFLICT (id) DO UPDATE SET data = EXCLUDED.data, row_hash = EXCLUDED.row_hash, updated_at = now()
 WHERE {SCHEMA}.records.row_hash <> EXCLUDED.row_hash
RETURNING (xmax = 0) AS inserted"""
CHANGE = f"INSERT INTO {SCHEMA}.record_changes (record_id, op) VALUES (%s, %s)"


def spec(_params):
    return {"configSchema": CONFIG_SCHEMA, "outputSchema": OUTPUT_SCHEMA, "protocol": "1.1"}


def check(params):
    if not params.get("dryRun") and not params.get("connString"):
        raise ProcError("config_error", "connString is missing (the step needs db: dataset)")
    return {"ok": True}


def libpq(conn_string):
    """The Host hands an Npgsql string (Host=..;Port=..;Database=..;Username=..;Password=..); psycopg wants libpq keywords."""
    names = {"host": "host", "port": "port", "database": "dbname", "username": "user", "password": "password",
             "ssl mode": "sslmode", "sslmode": "sslmode", "timeout": "connect_timeout"}
    parts = dict(p.split("=", 1) for p in conn_string.split(";") if "=" in p)
    return {names[k.strip().lower()]: (v.lower() if k.strip().lower() in ("ssl mode", "sslmode") else v)
            for k, v in parts.items() if k.strip().lower() in names}


def rows_of(content, key_column):
    reader = csv.DictReader(io.StringIO(content.decode("utf-8-sig")))
    if reader.fieldnames is None or key_column not in reader.fieldnames:
        raise ProcError("config_error", f"key column '{key_column}' is not a column of the file")
    for row in reader:
        key = (row.get(key_column) or "").strip()
        if key:
            data = json.dumps(row, ensure_ascii=False, sort_keys=True)
            yield key, data, hashlib.sha256(data.encode("utf-8")).hexdigest()


def download(url):
    try:
        with urllib.request.urlopen(urllib.request.Request(url, headers={"User-Agent": "dp-package"}), timeout=120) as response:
            return response.read()
    except urllib.error.HTTPError as e:
        code = "transient_error" if e.code in (429, 500, 502, 503, 504) else "config_error"
        raise ProcError(code, f"{url} answered {e.code}", retry_after_sec=300 if code == "transient_error" else None) from None
    except (urllib.error.URLError, TimeoutError) as e:
        raise ProcError("transient_error", f"{url} is not reachable: {e}", retry_after_sec=300) from None


def run(params):
    items = params.get("items") or []
    key_column = params.get("keyColumn") or "id"
    if params.get("dryRun") or not items:
        return {"metrics": {f"written.{SCHEMA}.records": 0, f"written.{SCHEMA}.record_changes": 0}}

    import psycopg  # imported here so dryRun and the unit tests need no database driver

    written = changes = 0
    with psycopg.connect(**libpq(params["connString"])) as conn:
        for item in items:
            content = download(item["url"])
            with conn.transaction():
                for n, (key, data, row_hash) in enumerate(rows_of(content, key_column), start=1):
                    row = conn.execute(UPSERT, (key, data, row_hash, params.get("sourceId", ""))).fetchone()
                    if row is not None:
                        written += 1
                        changes += 1
                        conn.execute(CHANGE, (key, "insert" if row[0] else "update"))
                    if n % 1000 == 0:
                        progress(f"{item['key']}: {n} rows")
    return {"metrics": {f"written.{SCHEMA}.records": written, f"written.{SCHEMA}.record_changes": changes}}

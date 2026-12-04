# Secrets and object storage

Read this when a step needs a credential (API key, token, password) or when a class publishes files to object storage.

## Two kinds of secret

| Kind | Declared in | Value set by | Reaches the class as |
|---|---|---|---|
| Host secret | step `secrets: ["NAME"]` | the Host operator, once for the whole Host | param `"x": "${secret.NAME}"` |
| Source secret | a `configSchema` property with `"x-secret": true` | the operator, per Source, in the Source form | param `"x": "${source.config.key}"` |

Pick Host secret for a credential of the platform (an LLM or embedding API key, storage keys). Pick Source secret for a credential that differs per Source (a token for one account at the origin).

Both arrive only as params on stdin. There is no env var and no file per secret.

## Host secrets

Declare in the step, use in the params of the same step:

```json
{
  "step": "embed",
  "class": "git:github.com/your-org/dp-example-embed@v0.1.0",
  "perItem": true,
  "secrets": ["EXAMPLE_API_KEY"],
  "params": { "items": "${items}", "apiKey": "${secret.EXAMPLE_API_KEY}" }
}
```

Rules:

- Name: `^[A-Z][A-Z0-9_]{1,63}$` (UPPER_SNAKE_CASE, 2 to 64 characters).
- A step can only read secrets it lists in `secrets`. Using `${secret.X}` without listing `X` fails registration. Listing is not enough: only the params you map reach the class.
- Only the class of that step receives the value. Other steps never see it.
- The operator sets each one as configuration `Platform:HostSecrets:<NAME>`, as an environment variable `PLATFORM__HOSTSECRETS__<NAME>`.
- If the value is missing when the step starts, the step is rejected with "not in the Host secret store" and does not run. Tell the operator every Host secret name your package needs (put the list in the package README).
- Values are never logged by the Host and are scrubbed from Source test messages.

## Source secrets (`x-secret`)

```json
"configSchema": {
  "type": "object",
  "properties": {
    "baseUrl": { "type": "string" },
    "apiToken": { "type": "string", "x-secret": true }
  }
}
```

- Only top-level properties can be secret.
- Stored encrypted at rest (AES-256-GCM with a Host key the operator configures). Shown as `********` when read. Saving `********` back keeps the stored value.
- A secret property never gets a `default`.
- Decrypted only when a step resolves `${source.config.apiToken}`.
- Make the property optional unless every Source needs it; a class must cope with it missing.

## Object storage (S3-compatible)

The Host does not upload files. A publish class does, with five Host secrets:

| Host secret | Meaning |
|---|---|
| `S3_ENDPOINT` | Endpoint URL of the S3-compatible service. |
| `S3_REGION` | Region name. |
| `S3_BUCKET` | Bucket. One bucket per Host, shared by packages. |
| `S3_ACCESS_KEY` | Access key of a write user. |
| `S3_SECRET_KEY` | Its secret key. |

```json
{
  "step": "publish",
  "class": "git:github.com/your-org/dp-example-publish@v0.1.0",
  "perItem": true,
  "secrets": ["S3_ENDPOINT", "S3_REGION", "S3_BUCKET", "S3_ACCESS_KEY", "S3_SECRET_KEY"],
  "params": {
    "items": "${items}",
    "dirIn": "${dataRoot}/dp-example/${source.id}/out",
    "keyPrefix": "packages/example",
    "s3Endpoint": "${secret.S3_ENDPOINT}",
    "s3Region": "${secret.S3_REGION}",
    "s3Bucket": "${secret.S3_BUCKET}",
    "s3AccessKey": "${secret.S3_ACCESS_KEY}",
    "s3SecretKey": "${secret.S3_SECRET_KEY}"
  }
}
```

Use path-style addressing; the development stack uses a local S3 server that needs it.

### Keys

- Every key starts with a fixed prefix of your package, passed as a param (`keyPrefix`). Never write outside it: the bucket is shared.
- One function in the class builds every key. Keys are relative, `/`-separated, no empty, `.` or `..` segment, at most 1024 characters.
- If the content under a key can change, put a content hash in the key (for example the first 10 hex digits of the SHA-256 of the bytes).

### Public and private objects

- Public or private is decided by the bucket policy per key prefix (anonymous read only on the public prefixes). The operator sets it.
- Never set an ACL on an object. Keep public and private files under different prefixes, and tell the operator which prefixes are public.
- Private files (originals, licensed material) go under a prefix that is not public.

### Published objects are immutable

- Never overwrite and never delete a published object. Readers and caches keep using its key.
- Before each put, check the key (HEAD). If it exists, skip it. This also makes the step idempotent.
- Public objects: `Cache-Control: public, max-age=31536000, immutable`. Private objects: no cache header.
- To change content, write a new key (new hash) and point the data at the new key.

### How readers reach objects

- Store keys in the dataset (for example a `page_key` column). Tools return keys, never full URLs and never signed URLs.
- Clients add the public base URL of the bucket. A package UI gets it from its screen context (`objects.publicUrl(key)`).

### Error mapping for a publish class

| Storage answer | Error code |
|---|---|
| bad credentials, access denied, no such bucket, 400/401/403/404 | `config_error` |
| timeout, connection error, 408, 429, 5xx, slow down | `transient_error` |
| anything else | `system_error` |

`check` should do a HEAD on the bucket and write nothing. With `"dryRun": true` it should not connect at all (conformance passes no secrets).

## Never do this

| Never | Why |
|---|---|
| Put a secret value in git: manifest, `default`, conformance file, tests, Dockerfile. | Package repos are read by the Host and often public. |
| Print params, the connection string or a secret to stdout, stderr, `/logs` or an error message. | Logs and errors are stored and shown to operators. |
| Put a secret in item `url`/`meta`, in `state` or in `metrics`. | They are stored as plain JSON in the Host database. |
| Read a credential from an environment variable you expect the runner to set. | Only `LOG_LEVEL` and `EXECUTION_ID` are set. |
| Hard-code an endpoint, bucket or key in the class. | They differ per Host; take them from params. |
| Overwrite or delete a published object, or set an object ACL. | Objects are immutable; access is the bucket policy. |
| Return full or signed URLs from a Tool. | Keys stay valid when the base URL changes. |
| Write outside your key prefix or your `${dataRoot}/dp-<name>/` folder. | Storage and the data folder are shared by all packages. |

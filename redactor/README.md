# halradar-redact

Pure Python (no runtime dependencies) rule-based redaction of secrets and emails.
Used by the MCP server (before any network call) and by the backend (second pass).

```python
from halradar_redact import redact, InputTooLargeError

result = redact(text)          # RedactionResult
result.text                    # secrets replaced by [REDACTED:<type>]
result.findings                # (Finding(type, count), ...)  never the secret values
result.withheld                # True if an internal error occurred
```

- Input over 64 KiB (UTF-8 bytes) raises `InputTooLargeError`.
- Fail closed: on an internal error the result is `[REDACTED:withheld]`, never the input.
- Best effort only. The consent preview is the real control.

Rule types: private_key, url_password, jwt, aws_access_key_id, aws_secret_key, github_token,
meko_key, slack_token, stripe_key, openai_key, gcp_api_key, bearer_token, env_secret, email.

Known limits: no entropy detection; custom or split secrets are missed; `env_secret` only
fires for secret-looking key names with values of 6+ characters; names and phones are not covered.

Test (from the `redactor` folder, after `pip install -r requirements.lock.txt`):

    python -m pytest tests

Patterns are modelled on gitleaks (MIT). See `NOTICE`.

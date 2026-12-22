# Settings (`blast.yml`)

Put `blast.yml` in the top folder of your project. Every key is optional. `blast init` writes a copy with comments.
You can also change settings in the dashboard (⚙️) and tick "Save to blast.yml".

| Key | Default | What it does |
| --- | --- | --- |
| `ignore` | `[]` | Extra files or folders to skip, `.gitignore` style. `.gitignore` and `.blastignore` are always read. |
| `critical_patterns` | `auth, permission, security, payment, billing, login, password, token, crypto, secret` | A file or function whose name contains one of these words is critical. |
| `thresholds` | `{moderate: 20, high: 40, critical: 60}` | Score limits for each level. |
| `weights` | see [risk-score.md](risk-score.md) | How much each signal counts. 0 turns it off. |
| `test_patterns` | `test_*.py, *_test.py, tests/**, *.test.*, *.spec.*, *_test.go, *Test.java` | Which files are tests. |
| `rules` | `[]` | Architecture rules: `{name, from, to}`; code matching `from` must not use code matching `to`. |
| `manual_edges` | `[]` | Links static analysis cannot see: `{from, to, reason}`. |
| `fail_on` | `critical` | Default gate for `blast diff` (`low`, `moderate`, `high`, `critical`, `none`). |
| `ai.provider` | `none` | Who writes the explanation: `none` (built-in), `ollama`, `openai` (any compatible server), `anthropic`. |
| `ai.model` | `""` | Model name. Ollama defaults to `llama3.2`; for `openai` and `anthropic` write the model you want to use. |
| `ai.base_url` | `""` | Server address, e.g. `http://localhost:11434` for Ollama. |
| `ai.api_key_env` | `""` | **Name** of the environment variable with the key. Never put the key itself in the file. |
| `limits` | see `blast.example.yml` | Safety limits for very large projects (max files, max file size). |

## Example

```yaml
critical_patterns: [auth, payment, checkout]
thresholds: {moderate: 25, high: 45, critical: 65}
rules:
  - name: UI must not use the database directly
    from: "src/ui/**"
    to: "src/db/**"
manual_edges:
  - {from: "app/plugins/loader.py", to: "app/plugins/stripe.py", reason: "loaded by name at run time"}
ai:
  provider: ollama        # free, runs on your computer: https://ollama.com
  model: llama3.2
  base_url: http://localhost:11434
```

## AI explanations and privacy

Only **facts** are sent to the AI: file names, counts, the score and the reasons. Your source code is never sent.
If the AI is slow, missing or gives a bad answer, the built-in explanation is used, so nothing breaks.

## Environment variables

| Variable | Meaning |
| --- | --- |
| `BLAST_PORT` | Port for `blast serve` (default 8765) |
| `BLAST_DATA_DIR` | Where projects and history are stored (default `~/.blast-radius`) |
| `BLAST_HOST` | Address to listen on (default `127.0.0.1`; only change inside Docker) |

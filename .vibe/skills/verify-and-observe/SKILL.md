---
name: verify-and-observe
description: Load before finishing a code change, when running or adding tests, or when investigating what an agent did in a session: how to run and extend this repo's test suite, and how to read the agent event log in events/.
---

# Verify and observe

Two workflows every agent in this repo should follow: verify code before
claiming it works, and keep its work observable through the event log.

## 1. Code verification — always before claiming "tested" / "done"

- Run the full suite with an interpreter that has the test dependencies
  (pytest + tomli + tomli_w). On this machine only conda base has them:

  ```bash
  /home/debian/miniconda3/bin/python -m pytest tests/ -v
  ```

  Gotchas: bare `python tests/run_tests.py` fails (default `python` has no
  pytest) and `/usr/bin/python3 -m pytest` fails on collection (no `tomli_w`).
  If a fresh environment is used: `pip install -r requirements.txt pytest`.

- New behavior or bug fix → add or update tests in `tests/`. Patterns:
  - `tests/test_cli.py` — in-process CLI tests: monkeypatch `sys.argv`,
    capture with `capsys`, storage in `tmp_path`.
  - `tests/test_cli_e2e.py` — end-to-end: run `python task.py ...` in a
    subprocess with `cwd=tmp_path` so the real `tasks.json` and
    `notifications.toml` are never modified.

- After touching `task_manager/`, smoke-test the CLI:
  `python task.py --help` and `python task.py list` (in a temp dir, or know
  that `list` reads `./tasks.json`).

- Never write "verified" / "tested" / "working" unless the suite was
  actually executed in this session and its output read. If a check cannot
  run, say exactly what remains unverified and why.

## 2. Observability — the event log in `events/`

Every session event is auto-logged by the hook (`.vibe/hooks.toml` →
`.vibe/hooks/log_event.py`) into `events/<session_id>/NNN-<slug>.json`.
Never delete `events/` and never add it to `.gitignore` — it is meant to be
committed and used for analysis.

Each file has the shape:
`{"seq", "received_at", "hook_event_name", "event": {...}}` where `event`
carries `tool_name`, `tool_input`, `tool_status` (`success`/`error`),
`tool_output.returncode` for tool events.

Inspect a session (replace `<sid>` with the session id):

```bash
ls events/<sid>/                                              # all events, in order
cat events/<sid>/*.json | jq -r .hook_event_name | sort | uniq -c   # event counts
cat events/<sid>/*pre_tool*.json  | jq -r '.event.tool_name' | sort | uniq -c  # tools used
cat events/<sid>/*post_tool*.json | jq 'select(.event.tool_status != "success")'  # failures
cat events/<sid>/*post_tool*.json | jq -r '[.event.tool_name, .event.tool_output.returncode] | @tsv'
```

Conventions while working:

- Multi-step work: keep the `todo` list updated (one item in_progress at a
  time) so progress is visible in the UI and in the logs.
- After a failure, locate the error in the `post_tool` events of the current
  session instead of re-running the same command blindly.
- Background processes: track them with the `process` tools and stop them
  when the task is done; note them in the final summary.

# Code Mode trial

Tried on 2 January 2027 with FastMCP 4.1.1 and pydantic-monty 1.7.0. Nothing here is deployed, and `/mcp` is unchanged.

In Code Mode the client sees two tools, `get_schema` and `execute`. The model writes a short Python script that calls the Tipiṭaka tools, and only what the script returns comes back. The script runs in Monty, a sandboxed Python subset.

## Verdict

Keep it out of production for now. It saves a lot on filtering and joining, costs more on ordinary lookups, and lets one request do the work of twenty. Revisit it if users start asking for bulk analysis.

## Measurements

Characters the model reads and writes per task, on the local SQLite database. Code Mode includes one `get_schema` call.

| Task | Plain | Code Mode |
|---|---|---|
| Tool list, once per session | 20,150 | 1,235 |
| Look up one word | 4,896 | 6,721 |
| Count 8 terms | 3,733 in 8 requests | 2,751 in 2 |
| Suttas containing both of two terms | 60,596 | 2,339 |
| Find one word inside DN 16 | 207,321 | 3,991 |
| Read SN 45.8 | 5,311 | 8,888 |

The scripts were written by hand and debugged first, so Code Mode's figures are a best case. No model was run. While writing them I got two wrong: a `null` cursor, and a field that is missing from some segments. A model would meet the same errors and spend extra requests on them.

## What the trial found

- Load: one script with 20 heavy searches took 5.2 seconds, against 0.45 for one search. Six such scripts at once held a small request for 17.5 seconds. The rate limits in front of the server count HTTP requests, so 50 requests in 10 seconds could mean 1,000 searches. Production would need a limit on tool calls.
- Privacy: FastMCP logs a failed script's error message, which can contain the user's search text. `server.py` returns errors without raising them, and the log stayed clean in the test.
- Sandbox: files, environment variables, sockets, subprocesses and host objects were all out of reach. Endless loops, memory bombs and oversized results were stopped.
- Maturity: FastMCP ships this under `fastmcp.experimental`.

## Running it

```bash
pip install "fastmcp[code-mode]==4.1.1"
TRIPITAKA_BACKEND=sqlite python experiments/code_mode/server.py
python experiments/code_mode/check_limits.py
python experiments/code_mode/compare.py http://127.0.0.1:8080/mcp http://127.0.0.1:8765/mcp
```

`compare.py` needs a plain server running as well. Postgres, `search_hybrid` and a Linux container were not tested.

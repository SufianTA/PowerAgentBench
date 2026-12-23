# PowerGrid local studies

Open the study interface at http://127.0.0.1:8765 after starting the server. It serves the browser files from `system/web`. The background worker runs the same AC study engine used by the Python API. SQLite saves the submitted case, normalized settings, timestamps, attempt count, complete numerical result and any execution error.

## Run from source

From the `gridwork-acpf` directory, use Python 3.12 and run:

```sh
python -m pip install numpy==2.2.6 scipy==1.15.3
python system/server.py
```

The default store is `~/.powergrid/studies.sqlite3`. Use `--database PATH`, `--port PORT` or `--max-pending N` to change the settings. One server process owns a store. The process lock releases on exit. On restart, outstanding work resumes and interrupted work is queued again. A completed study can be reopened by its ID, including after restart.

## Run in Docker

From `gridwork-acpf`:

```sh
docker build -f system/Dockerfile -t powergrid-study .
docker run --rm -p 127.0.0.1:8765:8765 -v powergrid-studies:/data powergrid-study
```

The named Docker volume holds the database across container replacements. The server accepts localhost Host headers. POSTs from a different browser origin are refused. This is a single-user local service.

## API

| Request | Response |
| --- | --- |
| GET /api/health | Worker availability and queue capacity |
| POST /api/studies | HTTP 202 with a study ID and Location |
| GET /api/studies | The newest 100 study summaries |
| GET /api/studies/{id} | Case, normalized request, state and numerical result |
| GET /api/studies/{id}/download | JSON attachment containing the complete successful record |

POST a JSON object with `case`, `request` and an optional `name`. It accepts a MATPOWER v2 case. The request includes 1–32 distinct load multipliers and one or both profiles, `basic` and `qlim`. To compare a change against the unchanged grid, add an optional `intervention` object to `request`, for example `{"bus":2,"shunt_mvar":5.0}`. Positive nominal MVAr adds a capacitive shunt at an energized bus. The result includes baseline rows, intervention rows and matched comparisons. The study engine validates the request. Each run scales active and reactive demand together. The API caps incoming JSON at 16 MiB, with up to 20,000 buses, 20,000 generators and 50,000 branches per case. The default combined queued and running limit is 16. A full queue returns HTTP 429 and a retry interval.

```python
from pathlib import Path
import json
from urllib.request import Request, urlopen

base = "http://127.0.0.1:8765"
payload = {
    "name": "Two-bus load sweep",
    "case": json.loads(Path("two_bus.json").read_text()),
    "request": {"loads": [0.9, 1.0, 1.1], "profiles": ["basic", "qlim"]},
}
post = Request(base + "/api/studies", data=json.dumps(payload).encode(),
               headers={"Content-Type": "application/json"})
with urlopen(post) as response:
    study = json.load(response)
print(base + "/api/studies/" + study["id"])
```

The sequence is `queued`, `running`, then `succeeded` or `error`. A successful job completed the requested experiment. Inspect each numerical run's convergence, audit and operating constraints before interpreting it. Download returns HTTP 409 until a successful result is available. A job can take multiple attempts after a process interruption.

Run `python -m unittest -v system.test_server` to exercise the actual HTTP entry point and a terminated worker against an on-disk SQLite database.

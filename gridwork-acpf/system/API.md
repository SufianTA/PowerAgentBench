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
| POST /api/regulation-audit | Immediate decision on an externally supplied AC state and ranked PV-bus witnesses |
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

## Verify one solver result

`POST /api/regulation-audit` runs the [independent local-PV state checker](../regulation_audit/README.md) synchronously. Submit JSON containing the original MATPOWER `case`, an explicit `profile` (`qlim` or `basic`), and the raw `solution` with bus IDs, phasors, generation and source-oriented terminal powers. Optional `tolerance` defaults to 1e−6. Optional `witness_limit` defaults to 20, accepts 0–100, and controls how many failing buses are returned. Each bus includes up to 20 source generator row IDs and its full online generator count. Use the CLI for all rows.

```python
from pathlib import Path
import json
from urllib.request import Request, urlopen

case = json.loads(Path("two_bus.json").read_bytes())
candidate = json.loads(Path("candidate.json").read_bytes())
payload = {"case": case, "profile": candidate["profile"], "solution": candidate["solution"]}
request = Request("http://127.0.0.1:8765/api/regulation-audit",
                  data=json.dumps(payload).encode(), headers={"Content-Type": "application/json"})
with urlopen(request) as response:
    report = json.load(response)
print(report["decision"], report["witnesses"])
```

Create the example candidate with `python run.py two_bus.json --profile qlim > candidate.json`. HTTP 200 means the assessment completed. Check `decision` for `accepted` or `inconsistent`. HTTP 422 means the candidate could not be assessed and includes an `indeterminate` decision and reason. Malformed request envelopes use HTTP 400. Body, case size, host and origin restrictions match the study endpoint. The server returns the exact request-body SHA-256 and does not enqueue or retain the candidate. Bus-voltage and reactive-power figures have independent units as described in the checker contract.

Preserve the original MATPOWER `case.dcline` matrix if the source includes DC lines. The AC-only regulation auditor returns HTTP 422 and `indeterminate` when it encounters an in-service DC line. It can evaluate a case with an empty or entirely out-of-service DC matrix. A receipt grades the supplied model and point at the declared tolerance. See the [native solver and adapter revision tests](../research/adapter_revision_trial/).

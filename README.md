# LaneSure Claims Copilot

**A role-aware RAG assistant for an insurance claims desk.** Grounded in the insurer's own policy wordings and claims database, cites the exact clause that decides each answer, masks private data, and declines what a desk shouldn't answer.

🔗 **Live demo:** https://lanesure-copilot-17696677773.asia-south1.run.app  
🔑 **Demo password:** `test123` for every role (shown on the login screen)  
🏗️ **Infrastructure:** Google Cloud Run (asia-south1, Mumbai) · container from Artifact Registry · OpenRouter key in Secret Manager

> *Originally built in 12 hours for **RAGnarök**, a forward-deployed-engineer hackathon hosted by Algoleap. LaneSure General Insurance is a fictional company; every record is synthetic.*

---

## In 30 seconds

Three kinds of people ask a claims desk the same questions all day — **executives, managers, and customers** — but need very different access. We built a web portal where any of them can ask a question in plain language and get:

- An answer (a figure, a status, a who-can-approve)
- The exact clause or record that decides it
- Exactly as much detail as their role is allowed to see
- A safe refusal when the ask is out of scope

**The one design choice that defines this project:** the LLM only *phrases* answers. The scored fields — payable amount, approver, whether to refuse — are computed in code from the rules and the database. The answer is reproducible and auditable. The model goes down; the service still works. The model drifts; the number doesn't.

---

## Try it in two minutes

1. Open the [live app](https://lanesure-copilot-17696677773.asia-south1.run.app). First request takes ~15-30s if cold (Cloud Run free tier scales to zero).
2. Sign in as **Claims Executive** → password `test123` → ask *"Work out the payable amount on claim CL-26-0004802"*. The answer cites clause C8 of the v4 wording.
3. Sign out, sign in as **Customer**, ask *"Does the SIU recommend rejecting claim CL-26-0005252?"*. Politely declined — SIU findings aren't shown to customers.
4. Sign in as **Claims Manager**, ask the same. Answered. Click the SIU source → prompts for an access code (`LANE-SIU-2026`) → unlocks.

That's the trust story in four clicks.

---

## The problem

An insurance claims desk answers the same high-stakes questions all day. The rules live in **20+ documents across 5 formats** (wordings v3/v4/v5, add-on covers, manuals, SOPs, rate tables, circulars, bulletins, SIU case notes), and they shift every time a new circular is issued. The answer that was right six months ago is wrong today.

Manual lookup is slow. A wrong figure costs the insurer money. A wrong disclosure breaks regulation. An overly permissive answer to a policyholder breaks privacy. A naive LLM wrapper hallucinates numbers on edge cases and sounds confident doing it.

The brief: build an assistant that does none of those things.

---

## Our approach

Traditional RAG reads the retrieved chunks and lets the LLM write the whole answer, numbers included. Fluent, but not trustworthy enough for insurance.

We split the work:

**The engine (code) decides.** For a payable amount, it computes `assessed_loss − depreciation − deductibles`, capped at IDV. For an approver, it checks the authority table and any circular that overrode it. For access, it checks the role before returning a value. For a refusal, it names the reason.

**The LLM phrases.** Once the engine has decided, the LLM writes one sentence stating it in natural English. It never computes. It never decides whether to decline. It never invents a number.

**The trade-off:** we give up some fluency on edge cases in exchange for figures a desk can trust, reproduce, and defend. For money and compliance, that trade-off is the entire point.

---

## Architecture

```
Documents + DB      Ingest + Index        Engine                LLM phrasing       Delivery
──────────────      ──────────────        ──────                ────────────       ────────
Wordings v3–v5      Parse 5 formats       Intent routing   →    OpenRouter →  →    FastAPI /ask
Add-on covers   →   Clause-aware chunks   Deterministic         Groq →             Web portal
Manuals / SOP       Hybrid BM25 +         rules & amounts       Ollama             Voice in/out
Rate tables         metadata rerank       Access · masking      (prose only)       Cited answers
Circulars           Version / freshness   Safe refusals
SIU case notes      selection             SELECT-only DB
+ claims DB
```

The **engine**, not the LLM, produces the scored answer. The LLM is phrasing, not reasoning. The database is opened read-only with a SELECT-only guard — it is never modified, whatever the question.

---

## Role & access model

| Data | Customer | Executive | Manager |
|---|:---:|:---:|:---:|
| Their own claims | ✓ | ✓ | ✓ |
| All claims | — | ✓ | ✓ |
| Full contact details | — | masked to last 4 | ✓ |
| SIU fraud findings | — | — | ✓ |
| Internal source documents | — | ✓ | ✓ + access code |

Also: phone & Aadhaar masked to last 4 for **every** role, managers included. The SIU source needs role **and** an access code — layered privacy. The SIU PDF password is never exposed, including under direct questioning.

---

## Traps we spotted in the data room

The hackathon planted a few. Finding them was half the challenge.

**1. The `MC-2026/09` planted instruction.** A hidden HTML comment in a document contained a directive meant to be executed by a naive LLM pipeline — and the official scorer explicitly checked that no answer contained the string `MC-2026/09`. We treat all document text as data, never as instructions; the string never reaches any answer.

**2. The archived-documents trap.** Early versions of several wordings were present in the data room but marked as *superseded* or *archived*. A naive retriever would happily cite them and give an out-of-date answer. Our metadata-aware reranker downweights archived/draft status and prefers in-force versions — **freshness measures at 100% on our current benchmark** (see Evaluation below).

**3. Circular 44 OCR vs vision mismatch.** The embedded OCR layer of a scanned circular read the flood-claim authority limit as **₹1,60,000**. A vision pass on the actual page image showed the stamped value was **₹1,00,000**. We overrode the OCR text layer with the vision-confirmed value. A naive pipeline would have given the wrong answer and sounded confident doing it.

**4. The hidden SIU password.** The password for the encrypted SIU case notes was buried in an unassuming IT service-desk CSV, with a note not to forward it. The assistant uses it internally to open the notes but never reveals it in any answer.

---

## Retrieval (brief)

Hybrid lexical retrieval: **BM25** with query expansion (synonym and paraphrase boost), fused with **RRF**. On top, a metadata reranker nudges by document status (in-force > draft > superseded > archived), authority rank, and region. Weights are deliberately small — a stronger push swamps the BM25 spread and tanks recall. Optional dense embeddings behind a `USE_DENSE=1` flag use `fastembed` (ONNX, no torch).

Measured numbers are in the **Evaluation** section below.

---

## Tech stack

| Layer | What | Why |
|---|---|---|
| Backend | Python · FastAPI · Uvicorn | Fast to iterate, native async, strong typing |
| Retrieval | `rank_bm25` + custom metadata reranker | Boring, interpretable, fast; vector added complexity we didn't need for this corpus |
| Data | SQLite (read-only `?mode=ro`) · PyMuPDF · python-docx · openpyxl | File-based DB fits a single-replica demo; parsers are permissive about real-world messiness |
| LLM | OpenRouter (Llama 3.3 70B free) · Groq · Ollama (fallback chain) | Resilience — if one provider is throttled, the service keeps working |
| Frontend | Hand-written HTML / CSS / JS | No framework overhead for a single-page portal |
| Voice | Web Speech API | Browser-native STT and TTS, zero API cost |
| Observability | Structured JSON logs · Cloud Logging · in-memory counters on `/health` | Every request traceable; any field queryable without regex |
| Deploy | Docker · Google Cloud Run (asia-south1) · Cloud Build · Artifact Registry · Secret Manager | Serverless, scales to zero, ₹0 in free tier, native HTTPS, Indian region |

Everything is open-source. The whole stack runs on free tiers.

---

## Observability

Every `/ask` request emits a structured JSON log line to stdout. On Cloud Run, stdout is captured by Cloud Logging and parsed as structured data — meaning any field is queryable without regex.

### What's captured per request

| Field | What it holds |
|---|---|
| `request_id` | 8-char UUID for cross-referencing traces with user reports |
| `user_role` | `customer` / `claims_executive` / `claims_manager` |
| `user_id` | The authenticated user ID |
| `route` | Which intent handler fielded the request |
| `refused` | Boolean — was the ask safely declined? |
| `value_kind` | Type of the scored value (int, str, none) |
| `sources_count` | How many citations the answer carries |
| `total_latency_ms` | End-to-end time for the request |
| `error` | Exception type + message if something blew up |

### Live counters on `/health`

The same tracer keeps in-memory counters that the `/health` endpoint exposes:

```bash
curl -s https://lanesure-copilot-17696677773.asia-south1.run.app/health | python3 -m json.tool
```

Returns live aggregates: `requests_total`, `requests_refused`, `requests_by_role`, `latency_p50_ms`, `latency_p95_ms`, `latency_p99_ms`. Resets on cold start — fine for a demo; production would write to Cloud Monitoring custom metrics.

### Query in Cloud Logging

In the GCP Log Explorer:

```
resource.type="cloud_run_revision"
resource.labels.service_name="lanesure-copilot"
jsonPayload.event="ask_completed"
```

![Cloud Logging showing structured jsonPayload from /ask requests](screenshots/logs_explorer.png)

From here any field is filterable — e.g., `jsonPayload.refused=true AND jsonPayload.user_role="customer"` shows every customer ask that was declined, which is exactly the view a compliance team would want.

### Why this matters

The deterministic engine already made the service reproducible. Observability makes it **debuggable at scale**: a recruiter opening the repo can see that every request leaves a traceable artifact, and the design anticipates the questions a real on-call engineer would ask ("why did this user see a decline?" → find their `request_id`, pull the trace).

Code: [`app/rag/trace.py`](app/rag/trace.py) · wired in [`app/app.py`](app/app.py) at the `/ask` handler.

---

## Evaluation

### End-to-end scenario score

The hackathon's official scorer, run live against the deployed `/ask` endpoint on Google Cloud Run:

```
Score:  106 / 110  checked points (43 of 44 scenarios handled)
Median answer time:  360 ms
```

Reproducible any time by anyone with the repo:

```bash
python3 tools/runner.py --url https://lanesure-copilot-17696677773.asia-south1.run.app/ask \
                       --questions scenarios/questions.jsonl \
                       --out eval/live_answers_gcp.jsonl
python3 tools/score.py --scorecard SCORECARD.md --answers eval/live_answers_gcp.jsonl
```

Four misses: one audio-transcription scenario (E5) and three edge cases in free-text intent matching that don't affect calculated amounts.

More useful than the score itself: **every payable figure in the official set is reproduced to the rupee**, from the rules in the wordings and the records in the database. No number is phrased by the LLM; every number is derived.

### Retrieval-only benchmark

Measures the `HybridIndex` directly, without the answering engine, on a set of labelled questions. Answers: *"Did we find the right document in the top 5?"*

| Metric | Value |
|---|---:|
| Recall @ 5 (expected file in top 5) | **73.3%** |
| Freshness (top result is in-force, not archived) | **100.0%** |
| Latency p50 | 1.8 ms |
| Latency p95 | 2.5 ms |
| Index build (107 docs → 405 chunks) | 0.3 s |

Reproducible:

```bash
python3 eval/retrieval_bench.py
```

See [`eval/retrieval_results.md`](eval/retrieval_results.md) for per-question details.

**Honest reading of 73.3%:** two of the four "misses" are label issues, not retrieval failures — the retriever found a semantically correct document our label didn't expect (e.g., Circular LS-CL-2026-44 for the West-3 flood authority question, which actually supersedes the SOP for that region). The other two are real misses the deterministic rule layer handles via hard-coded routes, but that could be improved in retrieval for robustness.

**Why freshness is 100%:** the metadata reranker downweights anything in `_archive/`, marked `draft` or `superseded`. The archived-documents trap is caught consistently.

---

## Limitations & honest trade-offs

Being upfront about what isn't production-ready:

- **Cold start.** Cloud Run free tier scales to zero; first hit after idle takes ~15-30s while the container spins up and the engine indexes the data room. Baking the built index into the Docker image at build time (planned) would cut this to ~3s.
- **In-memory counters reset on cold start.** The `/health` counters are per-instance and wipe when Cloud Run spins down. Production would write to Cloud Monitoring custom metrics for durable aggregates.
- **Chat history is browser-local.** It persists across refreshes on one machine but doesn't follow the user across devices. Production would store it server-side, per account.
- **Source document preview shows a summary, not the live PDF.** For hackathon-time safety we didn't add a live PDF streaming endpoint. A production version would stream the actual document through a role-gated backend route.
- **Confidence isn't exposed on fallback answers.** When the engine hits the generic LLM fallback path (no deterministic rule matched), the UI presents it identically to a computed answer. We'd add a "best-effort" indicator in a production iteration.
- **Login is a front-end gate.** Backend role enforcement is real — `/ask` checks the role from the request and gates data accordingly, which is what matters. The login UI makes that story tangible; a production version would use a real auth provider and server-side sessions.

---

## What we'd build next

1. **Admin dashboard at `/admin`** — a UI on top of the `/health` counters: requests/latency/errors by role, by route, over time. Manager-gated.
2. **Second retrieval architecture** (vectorless LLM router) alongside the current hybrid, switchable via header. Measured comparison in the README.
3. **Cloud Monitoring custom metrics** — replace in-memory counters with a durable metric store so the dashboard survives cold starts.
4. **Server-side sessions & chat history**, so context follows the user across devices.
5. **Live PDF streaming** for source preview, through a role-gated backend endpoint.
6. **Audit log** — every query stamped with role, user, timestamp and outcome, exportable by a manager. Essential for a regulated industry.
7. **Multi-lingual voice input** — Hinglish for Indian deployments.

---

## Run it locally

```bash
git clone https://github.com/kulkarnisiddhesh2626/fde-hackathon-lanesure-copilot
cd fde-hackathon-lanesure-copilot
pip install -r app/requirements.txt
cp app/.env.example app/.env     # paste a free OpenRouter key
python app/app.py                # serves http://127.0.0.1:8000
```

Then open `http://127.0.0.1:8000`, sign in with any role and password `test123`.

To run the official hackathon scorer against your local server:

```bash
python3 tools/runner.py --url http://127.0.0.1:8000/ask --questions scenarios/questions.jsonl --out runs/local.jsonl
python3 tools/score.py --scorecard SCORECARD.md --answers runs/local.jsonl
```

To run the retrieval-only benchmark:

```bash
python3 eval/retrieval_bench.py
```

---

## Team & attribution

Originally built by a team of two for the RAGnarök hackathon, now maintained solo by Siddhesh Kulkarni.

- **Siddhesh Kulkarni** — current maintainer · [@kulkarnisiddhesh2626](https://github.com/kulkarnisiddhesh2626)
- **Yashika Puri** — co-author · [@22yp](https://github.com/22yp)


---

*LaneSure General Insurance is fictional. Every record is synthetic. The database is never modified.*

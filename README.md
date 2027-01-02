# LaneSure Claims Copilot

**A role-aware RAG assistant for an insurance claims desk.** Grounded in the insurer's own policy wordings and claims database, cites the exact clause that decides each answer, masks private data, and declines what a desk shouldn't answer.

🔗 **Live demo:** https://lanesure-copilot-17696677773.asia-south1.run.app  
🔑 **Demo password:** `test123` for every role (shown on the login screen)  
🏗️ **Infrastructure:** Google Cloud Run (asia-south1, Mumbai) · container from Artifact Registry · OpenRouter key in Secret Manager

> *Originally built in 12 hours by a team of two (Yashika Puri and Siddhesh Kulkarni) for **RAGnarök**, a forward-deployed-engineer hackathon hosted by Algoleap in December 2026 — now maintained solo for continued development and portfolio use. The original team submission is preserved at [22yp/fde-academy-hackathon-ragnarok](https://github.com/22yp/fde-academy-hackathon-ragnarok). LaneSure General Insurance is a fictional company; every record is synthetic.*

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

​```
Documents + DB      Ingest + Index        Engine                LLM phrasing       Delivery
──────────────      ──────────────        ──────                ────────────       ────────
Wordings v3–v5      Parse 5 formats       Intent routing   →    OpenRouter →  →    FastAPI /ask
Add-on covers   →   Clause-aware chunks   Deterministic         Groq →             Web portal
Manuals / SOP       Hybrid BM25 +         rules & amounts       Ollama             Voice in/out
Rate tables         metadata rerank       Access · masking      (prose only)       Cited answers
Circulars           Version / freshness   Safe refusals
SIU case notes      selection             SELECT-only DB
+ claims DB

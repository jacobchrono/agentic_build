# Private Agent Operations Center

Run the web service, scheduler and workers separately from GitHub Pages. All three use the same local state directory. A fresh installation has no recorded agents, drafts or usage. Git does not contain customer research, price series, keys or live traces.

## Start a local console

From the repository root with Docker Compose v2 and BuildKit, run

```sh
export AEGIS_OPS_TOKEN="$(openssl rand -hex 32)"
docker compose up -d --build ops
docker compose ps
docker compose run --rm ops history
```

Use the password from your environment and username `operator` at http://127.0.0.1:3000. Keep it in a password manager. Browser Basic authentication requires HTTPS beyond loopback. All research endpoints are read-only and authenticated. The unauthenticated health endpoint returns service status only. The optional private reader appears only when a trusted reader.html has been placed in the shared state directory. The graph shows each actual parent and child task. Click a node to inspect its handoff and evidence. The trace download includes raw unverified model statements, review flags, receipts, exact model inputs, source hashes and the private artifact. Do not publish it.

The build uses an allowlist and includes only the locked Python project and reviewed public snapshot. On a network with a custom trusted CA, build first with `docker build --secret id=ca,src=/etc/ssl/certs/ca-certificates.crt -t aegis-ops:local .` and omit --build from Compose. The CA is mounted for the build step only.

## Zero API cost local inference

For local inference use Python on the host for **all** processes. Containers have their own loopback address. From Aegis-GitHub/aegis-capital run `uv sync --locked`. Start a trusted llama.cpp server separately using a local model that supports constrained JSON output and token receipts. One tested configuration used llama.cpp b13267 with the [Qwen2.5 1.5B Instruct GGUF](https://huggingface.co/Qwen/Qwen2.5-1.5B-Instruct-GGUF) Q4_K_M file, SHA-256 `6a1a2eb6d15622bf3c96857206351ba97e1af16c30d7a74ee38970e434e9407e`. The server and model are external dependencies. This small model is useful for testing, with material factual errors observed during evaluation.

```sh
llama-server -m /path/to/qwen.gguf -t 2 -c 4096 -np 1 --port 8124 --host 127.0.0.1 --jinja -a qwen2.5-1.5b
```

Use these settings in the operator and worker shells. Keep the state folder private.

```sh
export AEGIS_PROVIDER=local AEGIS_MODEL=qwen2.5-1.5b
uv run aegis-ops submit IBM --kind weekly --prices demo
uv run aegis-ops worker
```

The demo price option explicitly contacts Alpha Vantage for the IBM example. Omit --prices for a snapshot-only run with a valuation block. For authorized local research, --prices also accepts a CSV path or daily with ALPHAVANTAGE_API_KEY. See [RESEARCH.md](RESEARCH.md). In another terminal run `uv run aegis-ops history`, `uv run aegis-ops trace RUN_ID` or `uv run aegis-ops serve` with AEGIS_OPS_TOKEN set. The original synthetic `uv run aegis demo --offline` is independent of these commands and does not call an LLM.

## Hosted inference and automation

Hosted OpenAI access needs a separate, approved API account. Never substitute a market-data key. Verify model support for structured Chat Completions, temperature zero and the token limit. Set AEGIS_PROVIDER=openai and AEGIS_MODEL explicitly. Inject OPENAI_API_KEY via a runtime secret manager. Only after authorization set AEGIS_ALLOW_SPEND=YES, positive AEGIS_INPUT_RATE and AEGIS_OUTPUT_RATE in **whole micro-USD per token** rounded up for the model, plus AEGIS_RUN_LIMIT and AEGIS_MONTH_LIMIT in whole micro-USD. One US dollar equals one million micro-USD. Rates are operator estimates. Validate pricing and set a separate provider-side ceiling. No hosted price attachment is allowed.

The engine reserves a conservative byte bound for the prompt and schema plus framing and 180 output tokens before each call. It settles from SDK usage. Unknown receipts retain the reservation. The UTC calendar month tracks all runs in one state database. Never split workers across separate databases to enforce a common cap. Set the same AEGIS_CONCURRENCY (1 through 8, default 1) on all workers. Unset paid configuration after testing.

Start only authorized services. `docker compose --profile inference up -d worker` runs a worker. `docker compose run --rm worker submit IBM --kind weekly` creates a job. The scheduled profile starts the optional IBM-only scheduler with SEC polling. Override its command to select a reviewed universe. Locally use `uv run aegis-ops schedule IBM MSFT --watch-sec --once` to poll once, or omit --once to check every 15 minutes. A poll may enqueue billable work when hosted workers are running. Schedules are UTC, use the current reviewed snapshot without a price and make no holiday adjustment. See [ARCHITECTURE.md](ARCHITECTURE.md). A new filing prompts review of the accession and available evidence. Refresh and reconcile the financial snapshot manually before drawing conclusions. No provider supplies automatic earnings timestamps here.

## Recovery, approval and deployment

Keep /state on encrypted persistent storage. Use SQLite online backup for operations.sqlite, include other input artifacts separately and periodically restore to a private staging environment. After a crash restart the service against that same storage. Expired tasks retry with a new fenced lease. Finished tasks are retained. An interrupted call can be charged twice on retry. Investigate failed runs in the trace before submitting a new run. No replay changes the original record.

Read the filing evidence, verify model language, compare cash-flow and price dates and reconcile all valuation inputs. A human with local shell access can run `uv run aegis-ops approve RUN_ID ARTIFACT_SHA256` at a terminal to record review of an eligible exact digest. Vetoes, stale inputs, changed artifacts and unverified numerical claims block review. Local operator identity assumes a trusted OS account. No command publishes advice or executes orders.

Two deployment options, neither provisioned here, are a single private VM running Compose on an encrypted attached disk, or a single-replica Kubernetes StatefulSet with web, worker and scheduler containers sharing one local ReadWriteOnce volume in one pod. Terminate TLS at an authenticated private proxy, restrict ingress to the operations team and allow outbound traffic only to approved data and model services. Inject secrets only into the process that needs them. Exclude data and responses from proxy logs. Monitor disk space, stuck jobs, queue age and reserved spending. Avoid network filesystems for SQLite WAL. Multi-host scaling requires replacing the queue, fencing and accounting transactions with a shared database design first. Keep the Pages deployment rooted in docs/.

## Private coverage

Use `uv run aegis-ops coverage --online` for the selected additional US-listed companies. To use your authorized S&P 500 or DJIA constituent list, add `--roster /path/to/list.csv` with a single **symbol** header, unique uppercase SEC tickers and at most 600 rows. Index licenses, share-class mapping, vintage and rebalancing are the operator's responsibility. The SEC listing verifies a ticker and CIK only. Keep your roster outside Git. Public snapshot issuers retain their existing mappings.

The first collection contacts the SEC sequentially and can take several minutes. Run one collection at a time with an appropriate contact in public_sources.py. For replay, repeat with the same roster and omit --online. Each refresh replaces the active local coverage index. Archive the expanded/ folder before a refresh if you need prior source bytes. Inspect excluded symbols and reasons in the resulting JSON. Only successfully normalized companies join submit and schedule. Their evidence is rebuilt from hash-checked captures at queue time. The static Pages snapshot does not change. Pending issuer review, these private observations cannot support a valuation or sign-off. Market-data adapters remain limited to their original authorized universe.

## Check a completed run

Run `uv run aegis-ops verify RUN_ID` against a finished draft. The command checks digests, recalculates the financial evidence, follows the recorded delegation decisions and verifies task completions, model responses, tool permissions and usage receipts. It reports current review flags separately from the historical record. Compare the reported SHA-256 with the artifact in the private trace. A successful lineage check does not establish that any model interpretation is correct. Missing receipts, unverified numeric commentary and vetoes prevent sign-off. The checks assume a trusted local database. They do not authenticate a malicious rewrite of an entire record.

A live integration test requires a real model. Start the local server, submit the weekly IBM example and run a worker as above. Inspect the issuer evidence, challenge, CIO reconsideration, revision, assessment, independent reviews and final private draft. In another terminal run verify and save the full observable trace with `uv run aegis-ops trace RUN_ID > data/live-trace.json` using a unique filename. The route, token counts, review outcome and wording can vary. Neither pytest nor CI starts the inference server.

In the Committee report tab select **Private report** to download the verified text rendering. The web service reruns the trace checks before exporting. Blocked reports state why and retain deterministic figures. Source IDs are repeated at the end. The raw JSON download is available separately, including for partial and failed runs.

# PS4 demo guide

From the repository root, run `docker compose up -d --build`. Open [Support AI](http://localhost:3000/d/support-ai/support-ai-7c-reliability-and-cost) after Grafana starts. Use a wide window for the grid. The dashboard refreshes every ten seconds. The cards cover five minutes, the charts default to thirty. No traffic means no current latency or success percentage.

## Demo sequence

Run these commands separately, in order, from the repository root. For the Windows environment here, replace `uv run --frozen python` with `.venv-win\Scripts\python.exe` if Windows blocks the default launcher.

1. Generate background requests with `docker compose exec demo-app .venv/bin/python demo/demo/traffic.py --requests 100 --interval 0.25`. The starter occasionally injects faults. Let it finish before the isolated drill.
2. Run `uv run --frozen python dashboards/check.py` to validate PromQL, exemplars, metric labels, W3C propagation, the MCP waterfall and sensitive-data canaries in Loki and Tempo.
3. For a reproducible incident, start after five quiet minutes and run `uv run --frozen python demo/demo/drill.py`. It sends 145 mock requests. Allow about a minute for [alerts](http://localhost:3000/alerting/list) to evaluate. Both scripts temporarily change the global mock chaos profile and restore normal operation in a finally block. If interrupted forcefully, POST `{"profile":null}` to `/admin/chaos`.
4. Run `uv run --frozen python dashboards/triage.py`. This queries all three data sources through the official Grafana MCP server. To use a compatible assistant, add a Streamable HTTP MCP connection to `http://127.0.0.1:8001/mcp`. The server runs with writes disabled. Ports are local only. No external assistant account is required for the script.
5. For unknown faults, compare HTTP success and suspect answers. Open Request logs, expand an affected log, then follow its trace ID to Tempo. Three tool pairs in one agent trace indicate repeated calls. Long retrieval spans explain slow responses. Poor retrieval with HTTP 200 points to missing or off-topic evidence. Compare cost and suspect rates by prompt version before blaming a rollout. Check recent traffic mix as different routes can skew the comparison.

## How to interpret the evidence

- Request metrics use three fixed routes and two prompt versions. Trace IDs are log metadata and exemplars only. The API exports counts and allowlisted fields, never raw prompts, responses, customer fields or tool payloads. This covers this app. Other clients sending arbitrary OTLP data need their own privacy controls.
- Input and output tokens follow the mock's word-based estimate. Pricing assumes $0.15 and $0.60 per million input and output tokens, with ₹85 per USD. First-token time is simulated. Quality checks use mock article topics and lexical overlap. A suspect response needs review.
- Tail sampling retains tagged faults, errors, calls costing at least $0.00005 and requests lasting at least 1.5 seconds. Routine traces have a 10% retention target. Allow six seconds for the decision plus export delay. A healthy exemplar or log may refer to a dropped trace. Span totals are measured collector-wide. The payload chart models 512 bytes per span and does not measure compressed network usage.
- Alert windows are five minutes with a 30-second hold. Fault rules need ten requests and three affected, with thresholds of 10% for errors or slow requests, 15% for silent failures or retry loops, and 20% for retrieval. Retry ratios use agent requests. Drift needs ten requests per version and either a 50% cost increase or a 15 percentage point increase in suspect answers. Counts use Prometheus increases and can be approximate. Alerts appear locally without external notifications.
- Edit `dashboards/build.py`, run `uv run --frozen python dashboards/build.py`, and restart the monitoring container with `docker compose restart otel-lgtm` to reload provisioning. The checked-in JSON and YAML run without regeneration. Container replacement can erase telemetry history.


## MCP activity

Open **MCP servers** in [Relay](http://localhost:8080) for connection status and tool names. Discovery runs every minute or on refresh. It lists tools without executing them. **Catalog** counts tools advertised by the server. **Available** counts the subset Relay can use. Sign in to GitHub to discover its catalog. Before sign-in, public activity uses the library server.

[Relay MCP in Grafana](http://localhost:3000/d/relay-mcp/relay-mcp) shows current inventory and usage over the selected time range. Calls by tool includes direct reads. Prompt tool calls excludes direct reads. Prometheus estimates these totals from counter changes.

For an exact sequence, follow **View this prompt in Grafana** under a response that used tools. Allow a few seconds for export. The trace ID filters history only. Each new request records the route, ordered server and tool names, durations and outcomes without prompt text or tool payloads. Choose **All prompts** to clear the filter. Earlier requests have no recorded tool sequence.

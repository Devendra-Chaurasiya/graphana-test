# Relay AI and Grafana observability

Docker Compose runs Relay, the project library MCP server, read-only Grafana MCP, Grafana with OpenTelemetry, and a separate mock support app. GitHub MCP runs remotely and requires your own credentials.

## Start locally

Install Docker with Compose v2. Stop any other Relay stack using the same ports. Run these commands from a new directory.

```sh
git clone https://github.com/Devendra-Chaurasiya/graphana-test.git
cd graphana-test
docker compose up -d --build
docker compose ps
```

Open [Relay](http://localhost:8080) and search the guides or inspect a source without an OpenAI key. Open Model settings to connect your own key for AI requests. The first startup can take several minutes. Run `docker compose down` to stop the services and retain local credentials.

**Agent mode can write to GitHub immediately.** Use a fine-grained token limited to the intended repository. Start with read access to Contents and Issues. Only grant write access if you want automatic changes. Check the repository shown in Relay. The default here is `Devendra-Chaurasiya/graphana-test`. Keep the app local. Anyone with access to the instance can use its saved credentials.

## Explore the dashboards

| View | What to look for |
| --- | --- |
| [Relay overview](http://localhost:3000/d/ops-live/relay) | Live requests, latency, errors, token use and estimated inference costs |
| [Relay performance](http://localhost:3000/d/ops-detail) | Runtime details and traces |
| [MCP activity](http://localhost:3000/d/relay-mcp/relay-mcp) | Connected servers, available tools, calls and verified GitHub changes |
| [Mock support app](http://localhost:3000/d/support-ai) | Controlled scenarios for testing telemetry without paid inference |

Send an AI request to populate live inference panels. Direct tool reads do not incur OpenAI charges. The [Relay guide](docs/relay.md) explains pricing, connection setup and tests. See the [dashboard guide](grafana/README.md) for the mock traffic generator, alert scenarios and Grafana MCP queries.

Grafana MCP listens at `http://127.0.0.1:8001/mcp`. The project library stays inside Docker. GitHub MCP uses `https://api.githubcopilot.com/mcp/`. Use the default Compose file above for the full stack. The optional `compose.relay.yaml` omits the mock app and full alert setup.

## Project folders

| Folder | Contents |
| --- | --- |
| `ui/` | Relay web interface |
| `backend/` | AI gateway, retrieval, GitHub integration, and mock support app |
| `mcp/` | MCP service configuration and Grafana triage script |
| `grafana/` | Dashboards, alerts, data sources, and OpenTelemetry Collector configuration |
| `sdk/` | Shared OpenTelemetry instrumentation |
| `docs/` | Setup and demo guides |

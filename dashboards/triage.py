"""Live, read-only incident checks through the official Grafana MCP server."""
import httpx


def query(name, uid, **args):
    response = httpx.post("http://127.0.0.1:8001/mcp", timeout=30,
        headers={"Accept": "application/json, text/event-stream"},
        json={"jsonrpc": "2.0", "id": 1, "method": "tools/call",
              "params": {"name": name, "arguments": {"datasourceUid": uid, **args}}})
    response.raise_for_status()
    result = response.json()["result"]
    text = result["content"][0]["text"]
    if result.get("isError"):
        raise RuntimeError(text)
    print(name, text[:480])
    return text


if __name__ == "__main__":
    query("query_prometheus", "prometheus", queryType="instant",
          expr='sum by (route,prompt_version) (increase(ai_silent_total[15m])) > 0')
    query("query_loki_logs", "loki", logql='{service_name="customer-support-demo"} | json | outcome != "ok"', limit=5)
    query("search_tempo_traces", "tempo", query='{ resource.service.name = "customer-support-demo" && span.ai.keep = "yes" }', limit=5)

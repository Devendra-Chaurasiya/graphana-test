"""Run on a quiet local mock after startup. Tests the whole export path."""
import json
import secrets
import time

import httpx

grafana = "http://127.0.0.1:3000"
proxy = grafana + "/api/datasources/proxy/uid/"
api = "http://127.0.0.1:8000"
prom = proxy + "prometheus/api/v1/"
canaries = ["canary@example.invalid", "ABCDE1234F", "9876543210", "private-customer-761"]
trace = secrets.token_hex(16)


def fetch(url, **params):
    return httpx.get(url, params=params, timeout=12).raise_for_status().json()


def check():
    health = fetch(api + "/health")
    assert health["llm_mode"] == "mock" and not health["chaos_profile"]
    try:
        httpx.post(api + "/admin/chaos", json={"profile":"mcp_retry_loop"}).raise_for_status()
        reply = httpx.post(api + "/agent", timeout=30,
            headers={"traceparent": f"00-{trace}-0123456789abcdef-01"},
            json={"question":"ticket escalation " + " ".join(canaries), "user_id":canaries[-1],
                  "email":canaries[0], "phone":canaries[2], "pan":canaries[1]})
        assert reply.raise_for_status().json()["mcp_calls"] == 3
    finally:
        httpx.post(api + "/admin/chaos", json={"profile":None}).raise_for_status()
    dashboard = fetch(grafana + "/api/dashboards/uid/support-ai")["dashboard"]
    for panel in dashboard["panels"]:
        if panel["datasource"]["uid"] == "prometheus":
            for target in panel["targets"]:
                assert fetch(prom + "query", query=target["expr"])["status"] == "success"
    print(len(dashboard["panels"]), "panels. PromQL valid.")
    for _ in range(30):
        time.sleep(2)
        response = httpx.get(proxy + "tempo/api/traces/" + trace)
        if response.is_success:
            break
    data = response.raise_for_status().json()
    spans = [s for b in data["batches"] for scope in b["scopeSpans"] for s in scope["spans"]]
    parents = {s["spanId"]:s["name"] for s in spans}
    names = list(parents.values())
    assert names.count("POST /agent") == 1 and {"retrieve","build prompt","chat mock"} <= set(names), names
    tools = [s for s in spans if s["name"].startswith("POST /mcp/")]
    assert len(tools) == 3 and all(parents[s["parentSpanId"]] == "execute_tool create_ticket" for s in tools)
    for s in spans:
        if s["name"] != "POST /agent":
            assert s["parentSpanId"] in parents
    logs = fetch(proxy + "loki/loki/api/v1/query_range",
                 query='{service_name="customer-support-demo"} |= "' + trace + '"')["data"]["result"]
    assert logs and "loop" in str(logs)
    assert not any(secret in json.dumps([data,logs]) for secret in canaries)
    print("Trace", trace, len(spans), "spans, three MCP pairs, matching Loki log, no canaries.")
    now = int(time.time())
    series = fetch(prom + "series", **{"match[]":'{__name__=~"ai_.+"}',"start":now-180})["data"]
    assert series and all(set(row) <= {"__name__", "job", "service_name", "instance", "service_instance_id",
                                      "route", "prompt_version", "le"} for row in series)
    samples = fetch(prom + "query_exemplars", query="ai_latency_ms_bucket", start=now-600,end=now)["data"]
    assert any("trace_id" in e["labels"] for row in samples for e in row["exemplars"])
    print(len(series), "bounded series. Trace exemplars present.")


if __name__ == "__main__":
    check()

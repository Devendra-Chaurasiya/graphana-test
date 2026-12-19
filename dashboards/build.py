"""Regenerate the checked-in Grafana dashboard and alert provisioning files."""
import json
from pathlib import Path
from urllib.parse import urlencode
import yaml
from runtime import make_runtime
from relay import build_relay

root = Path(__file__).parent
service = 'customer-support-demo'
scope = 'service_name="' + service + '"'
logs = '{' + scope + '}'
trace = '{ resource.service.name = "' + service + '" && span.ai.keep = "yes" }'


def explore(uid, query):
    target = {"refId": "A", "query" if uid == "tempo" else "expr": query,
              "queryType": "traceql" if uid == "tempo" else "range"}
    pane = {"ai": {"datasource": uid, "queries": [target],
                   "range": {"from": "now-30m", "to": "now"}}}
    return 'http://localhost:3000/explore?' + urlencode({"schemaVersion": 1, "panes": json.dumps(pane)})


links = {"Fault traces": explore("tempo", trace), "Request logs": explore("loki", logs),
         "Alert rules": "http://localhost:3000/alerting/list"}
panels = []
colors = ["#72D9C4", "#7CABFF", "#B39DFF", "#FFC46B", "#FF8197", "#93D981"]


def panel(title, x, y, w, h, series, unit="short", kind="timeseries", note="", source="prometheus"):
    ds = {"type": source, "uid": source}
    targets = []
    for i, (label, expr) in enumerate(series.items()):
        target = dict(refId=chr(65+i), datasource=ds, expr=expr, legendFormat=label,
                      instant=kind=="stat", range=kind!="stat", exemplar="bucket" in expr)
        if source == "tempo":
            target = dict(refId="A", datasource=ds, query=expr, queryType="traceql", limit=50)
        targets.append(target)
    defaults = dict(unit=unit, color={"mode":"palette-classic"}, min=0)
    if unit == "short":
        defaults["decimals"] = 0
    options = {}
    if kind == "stat":
        defaults["color"] = dict(mode="fixed", fixedColor=colors[x//4])
        if unit == "currencyINR":
            defaults["decimals"] = 4
        options = dict(colorMode="value", graphMode="none", textMode="value",
                       reduceOptions=dict(calcs=["lastNotNull"], values=False))
    if kind == "timeseries":
        defaults["custom"] = dict(fillOpacity=12, lineWidth=2, showPoints="never", spanNulls=False)
        options = dict(legend=dict(displayMode="table", placement="bottom", calcs=["lastNotNull"]),
                       tooltip=dict(mode="multi", sort="desc"))
    if kind == "logs":
        options = dict(showTime=True, wrapLogMessage=True, enableLogDetails=True, sortOrder="Descending")
    panels.append(dict(id=len(panels)+1, title=title, description=note, type=kind, datasource=ds,
                       gridPos=dict(x=x,y=y,w=w,h=h), targets=targets, options=options,
                       fieldConfig=dict(defaults=defaults, overrides=[])))


def count(key, window="5m", selector=scope, group=""):
    return f'sum{group}(increase(ai_{key}_total{{{selector}}}[{window}]))'


def quantile(metric, q):
    return f'histogram_quantile({q}, sum by (le) (rate(ai_{metric}_ms_bucket{{{scope}}}[5m])))'


def versions(key):
    return count(key, group=" by (prompt_version)")


requests = count("requests")
for i, (title, expr, unit) in enumerate([
    ("Requests", requests, "short"),
    ("HTTP success", "1 - "+count("error")+" / "+requests, "percentunit"),
    ("P95 latency", quantile("latency", .95), "ms"),
    ("P95 first token", quantile("ttft", .95), "ms"),
    ("Suspect answers", count("silent"), "short"),
    ("Est. spend · INR", count("inr"), "currencyINR")]):
    panel(title+" · 5m", i*4,0,4,4, {"Value":expr},unit,"stat",
          "Rolling five minutes. Counter increases are extrapolated. No traffic gives no latency or success ratio.")

panel("Request rate by endpoint",0,4,8,8,{"{{route}}":'sum by (route) (rate(ai_requests_total{'+scope+'}[5m]))'},"reqps")
panel("Response latency",8,4,8,8,{"P95":quantile("latency",.95),"P99":quantile("latency",.99),
                                   "Retrieval P95":quantile("retrieval",.95)},"ms")
panel("Failures and retries · 5m",16,4,8,8,{k:count(v) for k,v in
      [("HTTP errors","error"),("Poor retrieval","poor"),("MCP loops","loop"),("Suspect 200s","silent")]},
      note="Suspect means empty or weak lexical support. Poor retrieval means no known document. Loops start at three calls.")
panel("Token volume · 5m",0,12,8,8,{"Input":count("input_tokens"),"Output":count("output_tokens")})
panel("Estimated inference cost · 5m",8,12,8,8,{"USD":count("usd"),"INR":count("inr")},"currencyUSD",
      note="Mock rates per million tokens are $0.15 input and $0.60 output. Fixed conversion of ₹85 per USD.")
panels[-1]["fieldConfig"]["overrides"]=[dict(matcher=dict(id="byName",options="INR"),
    properties=[dict(id="unit",value="currencyINR"),dict(id="custom.axisPlacement",value="right")])]
panel("First token by prompt · P95",16,12,8,8,{"{{prompt_version}}":quantile("ttft",.95).replace("(le)", "(le,prompt_version)")},"ms")
panel("Cost per 1,000 requests · USD",0,20,8,8,{"{{prompt_version}}":"1000 * "+versions("usd")+" / "+versions("requests")},"currencyUSD")
panel("Suspect answers by prompt",8,20,8,8,{"{{prompt_version}}":versions("silent")+" / "+versions("requests")},"percentunit")
panel("MCP workload · 5m",16,20,8,8,{"Tool calls":count("tools"),"Retry loops":count("loop")})
before="sum(otelcol_receiver_accepted_spans_total)"
after="sum(otelcol_exporter_sent_spans_total)"
panel("Collector spans · since start",0,28,8,8,{"Received":before,"Forwarded":after})
panel("Estimated trace payload · since start",8,28,8,8,{"Before":before+" * 512","After":after+" * 512"},"bytes",
      note="Estimate using 512 bytes per span, not compressed network bytes. Allow for the six-second sampling buffer.")
panel("Spans avoided",16,28,8,8,{"Reduction":"1 - "+after+" / "+before},"percentunit",
      note="Collector-wide. In-flight spans and export failures can inflate savings.")
panel("Retained incidents · select a trace",0,36,24,9,{"Faults":trace},kind="table",source="tempo")
panel("Request log · expand for trace ID",0,45,24,10,{"Requests":logs},kind="logs",source="loki")
dashboard=dict(uid="support-ai",title="Support AI | Reliability and cost",tags=["PS4","LLM"],
    schemaVersion=39,refresh="10s",time={"from":"now-30m","to":"now"},panels=panels,
    links=[dict(type="link",title=k,url=v,targetBlank=True) for k,v in links.items()])
make_runtime(links)
dashboard["links"].insert(0,dict(type="link",title="API Applications",url="/d/ai-runtime/api-applications",keepTime=True))
(root/"json/support.json").write_text(json.dumps(dashboard,indent=2)+"\n")

rules=[]
def rule(key,title,condition,summary):
    data=[]
    for ref,model,uid in [
        ("A",dict(expr="("+condition+") or vector(0)",instant=True,range=False),"prometheus"),
        ("B",dict(type="threshold",expression="A",conditions=[dict(type="query",
            evaluator=dict(type="gt",params=[0]),operator=dict(type="and"),
            query=dict(params=["B"]),reducer=dict(type="last",params=[]))]),"__expr__")]:
        model.update(refId=ref, datasource=dict(type=uid,uid=uid),intervalMs=1000,maxDataPoints=43200)
        data.append(dict(refId=ref, relativeTimeRange={"from":600 if ref=="A" else 0,"to":0},
                         datasourceUid=uid, model=model))
    rules.append(dict(uid="support-"+key,title=title,condition="B",data=data,noDataState="OK",
                      execErrState="Error",**{"for":"30s"},labels=dict(service=service,severity="warning"),
                      annotations=dict(summary=summary,description=links["Fault traces"]+"\n"+links["Request logs"],
                                       __dashboardUid__="support-ai",__panelId__="9")))


for key,title,ratio in [("silent","Unsupported HTTP 200 answers",.15),("poor","Poor retrieval",.2),
                        ("loop","Repeated MCP calls",.15),("error","HTTP error burst",.1),
                        ("slow","Slow responses",.1)]:
    selector=scope+(',route="/agent"' if key=="loop" else "")
    n=count("requests",selector=selector)
    bad=count(key,selector=selector)
    rule(key,title,f"{bad} / {n} > {ratio} and {bad} >= 3 and {n} >= 10",
         f"{title} exceed {ratio:.0%} over five minutes with at least ten requests and three affected.")
def cohort(key,v):
    return count(key,selector=scope+f',prompt_version="v{v}"')
a,b=cohort("requests",1),cohort("requests",2)
for key,title,delta in [("usd","V2 cost regression","* 1.5"),("silent","V2 quality regression","+ 0.15")]:
    rule("drift-"+key,title,f'{cohort(key,2)} / {b} > {cohort(key,1)} / {a} {delta} and {a} >= 10 and {b} >= 10',
         title+" over five minutes with ten or more requests per version. Compare both prompt cohorts.")
group=dict(orgId=1,name="Support AI",folder="AI Operations",interval="10s",rules=rules)
(root/"provisioning/alerting/support.yaml").write_text(yaml.safe_dump(dict(apiVersion=1,groups=[group,build_relay(group)]),sort_keys=False))

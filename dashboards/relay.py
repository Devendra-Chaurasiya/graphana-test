"""Build isolated Relay panels and alerts from the same layout as the training app."""
import json
from pathlib import Path
from mcp_overview import build_mcp

ROOT = Path(__file__).parent / "json"


def live_copy(value):
    raw = json.dumps(value)
    for old, new in [
        ("customer-support-demo","ops-assistant"),
        ("support-ai-7c-reliability-and-cost","relay-performance"),
        ("support-ai","ops-detail"),
        ("ai-runtime/api-applications","ops-live/relay"),
        ("Mock token rates with a fixed conversion of 85 INR per USD.","Configured model rates only. Fixed conversion of 85 INR per USD."),
        ("Mock rates per million tokens are $0.15 input and $0.60 output.","Only requests with configured rates are priced."),
        ("HTTP 200 responses with empty or weakly supported answers.","Answers with sources but no matching reference. This is a citation heuristic."),
        ("Suspect means empty or weak lexical support. Poor retrieval means no known document. Loops start at three calls.",
         "Missing references, weak embedding similarity or repeated tool requests."),
        ("Suspect answers","Missing citations"),("Suspect 200s","Missing citations"),
        ("Unsupported HTTP 200 answers","Missing source references"),
        ("Retained incidents","Retained traces"),
    ]:
        raw=raw.replace(old,new)
    return json.loads(raw)


def build_relay(group):
    build_mcp()
    overview=json.loads((ROOT/"runtime.json").read_text())
    detail=json.loads((ROOT/"support.json").read_text())
    for dashboard,filename,uid,title in [(overview,"runtime","ops-live","Relay"),
                                          (detail,"support","ops-detail","Relay performance")]:
        live=live_copy(dashboard)
        live.update(uid=uid,title=title,tags=["Relay","Live"])
        live["links"].insert(0,dict(type="link",title="Open assistant",url="http://localhost:8080",targetBlank=True))
        live["links"].insert(0,dict(type="link",title="MCP servers",url="/d/relay-mcp/relay-mcp",keepTime=True))
        dashboard["links"].insert(0,dict(type="link",title="Relay · live",url="/d/ops-live/relay"))
        dashboard["title"]+=" · Mock"
        (ROOT/(filename+".json")).write_text(json.dumps(dashboard,indent=2)+"\n")
        if uid=="ops-live":
            live["description"]="Live AI requests only. Direct source reads are shown separately."
            cost=live["panels"][3]
            cost["title"]="Estimated inference cost"
            cost["description"]="Priced requests in this time range at ₹85 per USD. Earlier requests without prices are excluded."
            cost["fieldConfig"]["defaults"].update(noValue="No priced requests",decimals=6)
            loki=dict(type="loki",uid="loki")
            def spending(key,model=None):
                fields=f'amount="{key}", endpoint_name="route", version_name="prompt_version"'
                if model:
                    fields+=', model="'+model+'"'
                group=" by (model)" if model else ""
                return ('sum'+group+' (sum_over_time({service_name="ops-assistant"} | json '+fields+
                        ' | endpoint_name=~"${endpoint:regex}" | version_name=~"${prompt:regex}" | amount!=""'
                        ' | unwrap amount | __error__="" [$__range]))')
            cost["datasource"]=loki
            cost["targets"]=[dict(datasource=loki,refId="A",expr=spending("inr"),queryType="instant")]

            for panel in live["panels"]:
                if panel["type"]=="table":
                    panel["gridPos"]["h"]=6
            live["panels"][-1]["gridPos"]["y"]=18
            reads=live_copy(live["panels"][4])
            reads.update(id=9,title="Direct MCP reads by source",description="Successful evidence lookups, independent of model requests and endpoint filters.",
                         gridPos=dict(x=0,y=24,w=10,h=8))
            reads["targets"][0].update(expr='sum by (source) (increase(relay_inspections_total{service_name="ops-assistant"}[$__range]))',legendFormat="{{source}}")
            usage=live_copy(live["panels"][5])
            usage.update(id=10,title="Tokens by operation",description="Model-reported usage over each rate interval.",
                         gridPos=dict(x=10,y=24,w=14,h=8))
            usage["fieldConfig"]["defaults"]["custom"]["axisLabel"]="Tokens"
            usage["fieldConfig"]["overrides"]=[]
            usage["targets"]=usage["targets"][:3]
            for target,key in zip(usage["targets"],["input_tokens","output_tokens","embedding_tokens"]):
                target["expr"]=target["expr"].replace(target["expr"].split("increase(ai_")[1].split("_total")[0],key,1)
                target["legendFormat"]=key.replace("_tokens","").title()
            spend=live_copy(cost)
            spend.update(id=11,title="Cost by model · USD",gridPos=dict(x=0,y=32,w=12,h=8),
                         description="Chat and embedding spend based on reported usage. Excludes unknown prices.")
            spend["options"].update(textMode="value_and_name",orientation="vertical")
            spend["fieldConfig"]["defaults"].update(unit="currencyUSD",decimals=8)
            spend["targets"]=[dict(datasource=loki,refId=ref,expr=spending(kind+"_usd",kind+"_model"),
                              queryType="instant",legendFormat="{{model}}") for ref,kind in [("A","chat"),("B","embedding")]]
            rates=dict(id=12,title="Standard rates · USD per million tokens",type="text",gridPos=dict(x=12,y=32,w=12,h=8),
                options=dict(mode="markdown",content="""| Model | Input | Cached | Cache write | Output |
|---|---:|---:|---:|---:|
| GPT-6 Luna | $0.10 | $0.01 | $0.125 | $0.50 |
| GPT-6 Sol | $2 | $0.20 | $2.50 | $10 |
| Embedding 3 Small | $0.02 | — | — | — |
| Embedding Ada 002 | $0.10 | — | — | — |

Above 272k input tokens per call, input and cache rates double and output costs 1.5×. Local overrides take priority. Estimates use ₹85 per USD."""))
            live["panels"] += [reads,usage,spend,rates]
        else:
            live["panels"]=[p for p in live["panels"] if p["id"] not in (16,17,18)]
            for p in live["panels"]:
                if p["id"]>=19:
                    p["gridPos"]["y"]-=8
        (ROOT/(uid+".json")).write_text(json.dumps(live,indent=2)+"\n")
    live_group=live_copy(group)
    live_group["name"]="Relay"
    for rule in live_group["rules"]:
        rule["uid"]=rule["uid"].replace("support-","relay-")
        rule["title"]="Relay · "+rule["title"]
    return live_group

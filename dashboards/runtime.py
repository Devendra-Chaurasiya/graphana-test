"""Native Grafana runtime overview. Regenerate via build.py."""
import json
from pathlib import Path

DS = {"type": "prometheus", "uid": "prometheus"}
SCOPE = 'service_name="customer-support-demo",route=~"${endpoint:regex}",prompt_version=~"${prompt:regex}"'
BLUE, CYAN, LILAC = "#57B4FF", "#29D8C0", "#BEA1FF"
PINK, ORANGE, YELLOW, RED = "#EF77B9", "#FF9853", "#F3D265", "#FF657F"


def volume(metric, grouped=False, window="$__range"):
    group = " by (route)" if grouped else ""
    return f"sum{group}(increase(ai_{metric}_total{{{SCOPE}}}[{window}]))"


def p95(stage):
    return f"histogram_quantile(0.95, sum by (route,le) (rate(ai_{stage}_ms_bucket{{{SCOPE}}}[$__range])))"


def variable(name, label, values):
    return dict(type="custom", name=name, label=label, query=",".join(values),
                includeAll=True, allValue=".*", multi=True,
                current=dict(text="All", value="$__all", selected=True),
                options=[dict(text=x, value=x, selected=False) for x in values])


def override(name, **props):
    return dict(matcher=dict(id="byName", options=name),
                properties=[dict(id=k, value=v) for k, v in props.items()])


def make_runtime(links):
    panels = []

    def add(title, kind, pos, expressions, defaults, options, description, overrides=None):
        targets = []
        for i, (legend, expr) in enumerate(expressions.items()):
            targets.append(dict(refId=chr(65+i), datasource=DS, expr=expr, legendFormat=legend,
                                instant=kind!="timeseries", range=kind=="timeseries",
                                format="table" if kind=="table" else "time_series"))
        x, y, w, h = pos
        panels.append(dict(id=len(panels)+1, title=title, type=kind, description=description,
                           gridPos=dict(x=x, y=y, w=w, h=h), datasource=DS, targets=targets,
                           fieldConfig=dict(defaults=defaults, overrides=overrides or []), options=options))
        return panels[-1]

    total = volume("requests")
    for i,(title,expr,unit,color,details) in enumerate([
        ("API requests", total, "short", BLUE, "Estimated requests during the selected period."),
        ("HTTP success", "1 - "+volume("error")+" / "+total, "percentunit", CYAN, "Includes successful HTTP responses with quality issues."),
        ("Suspect answers", volume("silent"), "short", PINK, "HTTP 200 responses with empty or weakly supported answers."),
        ("Inference cost", volume("inr"), "currencyINR", LILAC, "Mock token rates with a fixed conversion of 85 INR per USD.")]):
        add(title, "stat", (6*i,0,6,3), {title:expr},
            dict(unit=unit, decimals=[0,1,0,4][i],color=dict(mode="fixed",fixedColor=color)),
            dict(graphMode="none",colorMode="value",textMode="value",justifyMode="center",
                 reduceOptions=dict(calcs=["lastNotNull"],values=False)), details)

    add("Request share by endpoint", "piechart", (0,3,10,9),
        {"{{route}}":volume("requests",True)},dict(unit="short", decimals=0, color=dict(mode="palette-classic")),
        dict(pieType="donut",displayLabels=[],legend=dict(displayMode="table",placement="right",
             showLegend=True,values=["value","percent"]),tooltip=dict(mode="single"),
             reduceOptions=dict(calcs=["lastNotNull"],values=False)),
        "Request volume for each endpoint over the selected time range.",
        [override(name,color=dict(mode="fixed",fixedColor=c)) for name,c in
         [("/ask",BLUE),("/rag",CYAN),("/agent",LILAC)]])

    signals = [("HTTP errors","error",RED),("Poor retrieval","poor",YELLOW),
               ("Suspect answers","silent",PINK),("MCP loops","loop",LILAC),("Slow requests","slow",ORANGE)]
    add("Issue timeline", "timeseries", (10,3,14,9),
        {label:volume(metric,window="$__rate_interval") for label,metric,_ in signals},
        dict(unit="short", decimals=0,min=0, color=dict(mode="palette-classic"),
             custom=dict(lineWidth=2,fillOpacity=15,gradientMode="opacity",showPoints="never",
                         lineInterpolation="smooth",axisLabel="Affected requests")),
        dict(legend=dict(showLegend=True,displayMode="list",placement="bottom"),
             tooltip=dict(mode="multi",sort="desc")),
        "Rolling counts over Grafana’s rate interval. One request can have several issues. Click a legend item to isolate a signal.",
        [override(label,color=dict(mode="fixed",fixedColor=c)) for label,_,c in signals])

    def inventory(title, y, columns, description):
        names = {"route":"Endpoint"}
        overrides = [override("Endpoint", **{"custom.width":120,"custom.filterable":True,
            "links":[dict(title="Inspect endpoint",url="/d/ai-runtime/api-applications?var-endpoint=${__value.raw}&${prompt:queryparam}&${__url_time_range}")],
            "color":dict(mode="fixed",fixedColor=BLUE)})]
        for i,(label,_,unit,decimals) in enumerate(columns):
            names["Value #"+chr(65+i)] = label
            props = {"unit":unit,"decimals":decimals,"custom.align":"right"}
            if label in ("Suspect","Poor retrieval","MCP loops","HTTP errors","Slow"):
                props.update({"custom.cellOptions":{"type":"color-text"},"color":{"mode":"thresholds"},
                              "thresholds":{"mode":"absolute","steps":[{"value":None,"color":"#A7B4C7"},
                                                                      {"value":0.5,"color":ORANGE}]}})
            overrides.append(override(label,**props))
        table=add(title,"table",(0,y,24,7),{name:expr for name,expr,_,_ in columns},
                  dict(noValue="—",custom=dict(align="auto",minWidth=80)),
                  dict(showHeader=True,cellHeight="sm",sortBy=[dict(displayName=columns[0][0],desc=True)]),
                  description,overrides)
        table["transformations"]=[dict(id="joinByField",options=dict(byField="route",mode="outerTabular")),
            dict(id="organize",options=dict(excludeByName={"Time "+str(i):True for i in range(1,len(columns)+1)} | {"Time":True},
                                           renameByName=names))]

    inventory("API endpoints · customer-support-demo",12,
        [(name,volume(metric,True),"short",0) for name,metric in
         [("Requests","requests"),("HTTP errors","error"),("Poor retrieval","poor"),("Suspect","silent"),
          ("MCP loops","loop"),("Slow","slow")]],
        "Select an endpoint to focus the overview. Issue counts overlap. Slow requests take at least 1.5 seconds.")
    inventory("Performance and cost",19,
        [("P95 latency",p95("latency"),"ms",1),("P95 first token",p95("ttft"),"ms",1),
         ("Input tokens",volume("input_tokens",True),"short",0),("Output tokens",volume("output_tokens",True),"short",0),
         ("USD",volume("usd",True),"currencyUSD",6),("INR",volume("inr",True),"currencyINR",4)],
        "Latency percentiles and estimated model usage for each API endpoint. A dash means no sample.")

    nav=[dict(type="link",title="Performance & traces",url="/d/support-ai/support-ai-7c-reliability-and-cost",keepTime=True)]
    nav.extend(dict(type="link",title=k,url=v,targetBlank=True) for k,v in links.items())
    nav.append(dict(type="link",title="Reset filters",url="/d/ai-runtime/api-applications?var-endpoint=All&var-prompt=All&from=now-30m&to=now"))
    dashboard=dict(uid="ai-runtime",title="API Applications",tags=["PS4","Runtime"],schemaVersion=39,
                   description="Support AI runtime. Counts use extrapolated counter increases for the selected interval.",
                   refresh="10s",time={"from":"now-30m","to":"now"},links=nav,panels=panels,
                   templating=dict(list=[variable("endpoint","Endpoint",["/ask","/rag","/agent"]),
                                         variable("prompt","Prompt",["v1","v2"])]))
    Path(__file__).with_name("json").joinpath("runtime.json").write_text(json.dumps(dashboard,indent=2)+"\n")

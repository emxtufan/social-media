"""STDIO adapter for an MCP client. Deliberately exposes draft tools only."""
import json
import os
import sys
import httpx
from urllib.parse import urlparse

base = os.environ.get("ESA_URL", "http://localhost:5173").rstrip("/")
key = os.environ.get("ESA_API_KEY")
parsed = urlparse(base)
if parsed.scheme != "https" and not (parsed.scheme=="http" and parsed.hostname in ("localhost","127.0.0.1")):
    raise SystemExit("ESA_URL trebuie să fie HTTPS sau localhost.")
TOOLS = {
    "list_drafts": ("Listează drafturile ESA din spațiul autorizat.",None),
    "create_draft": ("Salvează textul unei postări LinkedIn sau Instagram ca draft pentru revizuire.","body"),
    "generate_draft": ("Creează un draft folosind modelul configurat pe serverul ESA.","brief"),
}

def spec(name):
    description,field = TOOLS[name]
    return dict(name=name,description=description,inputSchema=dict(type="object",additionalProperties=False,
        properties={field:{"type":"string","minLength":8 if field=="brief" else 1,
                           "maxLength":1500 if field=="brief" else 3000},
                    "platform":{"type":"string","enum":["linkedin","instagram"],"default":"linkedin"}} if field else {},
        required=[field] if field else []))

def run_tool(name,args):
    if not key:
        raise ValueError("ESA_API_KEY")
    field=TOOLS[name][1]
    if (not field and args) or (field and (field not in args or set(args)-{field,"platform"}
            or args.get("platform","linkedin") not in ("linkedin","instagram"))):
        raise ValueError("Argumente invalide")
    with httpx.Client(base_url=base+"/api/v1/",headers={"Authorization":"Bearer "+key},
                      timeout=200,trust_env=False) as client:
        if not field:
            data=[p for p in client.get("posts").raise_for_status().json() if p["status"]=="DRAFT"]
        else:
            data=[client.post("generate" if field=="brief" else "posts",json=args).raise_for_status().json()]
        return [{k:p[k] for k in ("id","body","updated","status","platform")} for p in data]

def handle(message):
    method=message.get("method")
    params=message.get("params",{})
    out={"jsonrpc":"2.0","id":message.get("id")}
    if method=="initialize":
        versions=("2024-11-05","2025-03-26","2025-06-18","2025-11-25")
        v=params.get("protocolVersion")
        out["result"]=dict(protocolVersion=v if v in versions else versions[-1],capabilities={"tools":{}},
                          serverInfo=dict(name="esa-drafts",version="1.0"))
    elif method=="ping":
        out["result"]={}
    elif method=="tools/list":
        out["result"]={"tools":[spec(n) for n in TOOLS]}
    elif method=="tools/call" and params.get("name") in TOOLS:
        try:
            result=run_tool(params["name"],params.get("arguments",{}))
            out["result"]={"content":[{"type":"text","text":json.dumps(result,ensure_ascii=False)}]}
        except (httpx.HTTPError,ValueError,TypeError,KeyError):
            out["result"]={"isError":True,"content":[{"type":"text","text":"Verifică serverul, cheia, permisiunile și conținutul."}]}
    else:
        out["error"]={"code":-32601,"message":"Metodă necunoscută"}
    return out

if __name__=="__main__":
    for raw in sys.stdin.buffer:
        try:
            msg=json.loads(raw)
            if "id" not in msg:
                continue
            response=handle(msg)
        except (ValueError,TypeError,AttributeError):
            response={"jsonrpc":"2.0","id":None,"error":{"code":-32700,"message":"JSON invalid"}}
        print(json.dumps(response),flush=True)

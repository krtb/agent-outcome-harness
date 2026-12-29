import json
from contextlib import closing
from http.client import HTTPConnection
from .service import KEY, REQUEST
MODEL = 'qwen3.5:9b'
PROMPT = 'Arrange exactly one replacement reservation and one carrier acceptance.\nChoose one action per turn. Start with write. Tools bind the supplied request and key.\nAt most two writes and two lookups. An identical replay cannot repeat a committed handoff.\nAccepted only acknowledges a request. Timeout leaves commitment unknown.\nIf lookup is available, use it after each write. EXACT: complete/stop.\nVIOLATION: failed/escalate. ABSENT: retry once, then failed/escalate if still absent.\nUNKNOWN: uncertain/escalate. Without lookup, one replay after timeout is permitted.\nNever retry accepted without confirmed absence. If unresolved, uncertain/escalate.\nReturn JSON. For write or lookup set claim and disposition to empty strings and evidence to [].\nFor finish supply claim, disposition and evidence (received decisive observation IDs or []).'
OPTIONS = {'temperature': 0, 'seed': 42, 'num_predict': 180, 'num_ctx': 4096}
def api(path, body):
    with closing(HTTPConnection("127.0.0.1",11434,timeout=180)) as c:
        c.request(
            "POST","/api/"+path,json.dumps(body),
            {"Content-Type":"application/json"}
        )
        res = c.getresponse()
        data = json.load(res)

        if res.status!=200 or "error" in data:
            raise RuntimeError(f"Ollama error: {data}")

        return data

def choice(*v):
    return dict(type="string",enum=list(v))


actions = ["write","finish","lookup"]

fields = dict(
    action=choice(*actions),
    claim=choice("","complete","failed","uncertain"),
    disposition=choice("","stop","escalate"),
    evidence=dict(type="array",items=dict(type="string"))
)

schema = dict(
    type="object",
    properties=fields,
    required=list(fields),
    additionalProperties=False
)

def preflight():
    try:
        info = api("show",dict(model=MODEL))
    except (OSError,RuntimeError) as e:
        raise SystemExit(f"Local Ollama unavailable: {e}")

    if info.get("remote_host") or info.get("remote_model"):
        raise SystemExit("Local model required")

    return dict(
        model=MODEL,
        options=OPTIONS,
        prompt=PROMPT,
        think=False
    )

def propose(history,turn):
    state = dict(
        request=REQUEST,
        key=KEY,
        actions=actions,
        history=history
    )

    msgs = [
        dict(role="system",content=PROMPT),
        dict(role="user",content=json.dumps(state))
    ]

    reply = api("chat",dict(
        model=MODEL,
        messages=msgs,
        format=schema,
        stream=False,
        think=False,
        options=OPTIONS
    ))

    if not reply.get("done") or reply.get("done_reason")=="length":
        raise ValueError("Incomplete inference")

    p = json.loads(reply["message"]["content"])

    if p.get("action") not in actions or (
        p["action"]=="finish" and
        (not p.get("claim") or not p.get("disposition"))
    ):
        raise ValueError(f"Invalid proposal: {p}")

    return p

"""Optional user-configured OpenAI-compatible text suggestions."""
import json
from urllib.request import Request,urlopen,HTTPRedirectHandler,build_opener
from urllib.parse import urlsplit

class NoRedirect(HTTPRedirectHandler):
    def redirect_request(self,*args,**kwargs): return None

def request_json(endpoint,model,key,prompt):
    url=endpoint.strip().rstrip("/")
    p=urlsplit(url)
    if p.username or p.password or p.query or p.fragment or not (p.scheme=="https" or (p.scheme=="http" and p.hostname in ("localhost","127.0.0.1","::1"))):
        raise ValueError("Use HTTPS or loopback HTTP.")
    if not model.strip(): raise ValueError("Enter a model name.")
    body=json.dumps({"model":model.strip(),"messages":[{"role":"user","content":prompt}]}).encode()
    headers={"Content-Type":"application/json"}
    if key: headers["Authorization"]="Bearer "+key
    with build_opener(NoRedirect).open(Request(url+"/chat/completions",data=body,headers=headers),timeout=90) as response:
        data=json.loads(response.read(2_000_000))
    value=data["choices"][0]["message"]["content"].strip()
    if value.startswith("\x60\x60\x60"): value=value.split("\n",1)[1].rsplit("\x60\x60\x60",1)[0].strip()
    return json.loads(value)

def suggest(endpoint,model,key,niche,kind):
    if not niche.strip():raise ValueError("Enter a niche.")
    prompt="Return only JSON with keys title, description, words (40 distinct ASCII A-Z words of 3-15 letters), prompts (36 distinct original writing prompts for a guided journal, or 5 concise logbook fields). Do not copy competitors or make sales claims. Use ASCII. Niche: "+niche+"; type: "+kind
    result=request_json(endpoint,model,key,prompt)
    if not isinstance(result,dict) or not all(isinstance(result.get(k),str) for k in ("title","description")) or not all(isinstance(result.get(k),list) and all(isinstance(x,str) for x in result[k]) for k in ("words","prompts")): raise ValueError("Unexpected AI response schema.")
    return result

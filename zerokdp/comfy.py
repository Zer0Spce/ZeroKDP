"""Local ComfyUI API integration; user-supplied, trusted workflow only."""
import io,json,time,uuid,secrets
from pathlib import Path
from urllib.request import Request,build_opener,ProxyHandler,HTTPRedirectHandler
from urllib.parse import urlsplit,urlencode,quote
from PIL import Image

class NoRedirect(HTTPRedirectHandler):
    def redirect_request(self,*a,**kw):return None

def base_url(url):
    url=url.strip().rstrip("/"); p=urlsplit(url)
    if p.scheme!="http" or p.hostname not in ("127.0.0.1","localhost","::1") or p.username or p.password or p.path or p.query or p.fragment:
        raise ValueError("ComfyUI must use an HTTP loopback base such as http://127.0.0.1:8188.")
    return url

def render_workflow(template,prompt,seed):
    found={"prompt":False,"seed":False}
    def walk(obj):
        if isinstance(obj,dict):return {k:walk(v) for k,v in obj.items()}
        if isinstance(obj,list):return [walk(v) for v in obj]
        if obj=="{{PROMPT}}":found["prompt"]=True;return prompt
        if obj=="{{SEED}}":found["seed"]=True;return seed
        return obj
    result=walk(template)
    if not all(found.values()):raise ValueError("Workflow needs exact {{PROMPT}} and {{SEED}} string placeholders.")
    return result

def load_workflow(path):
    path=Path(path)
    if path.stat().st_size>2_000_000:raise ValueError("Workflow too large.")
    data=json.loads(path.read_text(encoding="utf-8-sig"))
    if not isinstance(data,dict) or not data or not all(isinstance(v,dict) and "class_type" in v and "inputs" in v for v in data.values()):
        raise ValueError("Export workflow in ComfyUI API format, not the editor format.")
    render_workflow(data,"test",1)
    return data

def generate_images(url,workflow,prompts,output_node,destination,progress=lambda s:None,timeout=300):
    url=base_url(url); output_node=str(output_node).strip()
    if output_node not in workflow:raise ValueError("Output node ID is not present in the workflow.")
    if not 1<=len(prompts)<=74 or len({p.strip().casefold() for p in prompts})!=len(prompts) or any(not p.strip() or len(p)>2000 for p in prompts):
        raise ValueError("Supply 1–74 distinct, nonempty artwork prompts (max 2000 characters each).")
    dest=Path(destination);dest.mkdir(parents=True,exist_ok=False)
    opener=build_opener(ProxyHandler({}),NoRedirect)
    client=str(uuid.uuid4()); files=[]; seeds=[]
    def read(path,body=None,limit=2_000_000):
        request=Request(url+path,data=None if body is None else json.dumps(body).encode(),
                        headers={"Content-Type":"application/json"})
        with opener.open(request,timeout=30) as response:
            data=response.read(limit+1)
            if len(data)>limit:raise ValueError("ComfyUI response exceeds supported size.")
            return data
    for i,prompt in enumerate(prompts,1):
        seed=secrets.randbits(53); seeds.append(seed)
        progress(f"Local artwork {i}/{len(prompts)}")
        job=json.loads(read("/prompt",{"prompt":render_workflow(workflow,prompt,seed),"client_id":client}))
        ident=job.get("prompt_id")
        if not isinstance(ident,str) or not ident:raise ValueError("ComfyUI did not accept prompt.")
        deadline=time.monotonic()+timeout
        while time.monotonic()<deadline:
            history=json.loads(read("/history/"+quote(ident,safe=""))).get(ident)
            if history:
                status=history.get("status",{})
                if status.get("status_str")=="error":raise ValueError("ComfyUI reported a workflow error; inspect local logs.")
                images=history.get("outputs",{}).get(output_node,{}).get("images",[])
                if images:
                    if len(images)!=1:raise ValueError("Output node must return exactly one image per prompt.")
                    item=images[0]
                    if item.get("type")!="output":raise ValueError("Select a SaveImage output node.")
                    raw=read("/view?"+urlencode({k:item[k] for k in ("filename","subfolder","type")}),limit=40_000_000)
                    with Image.open(io.BytesIO(raw)) as img:
                        img.load()
                        if img.width*img.height>30_000_000:raise ValueError("Output image too large.")
                        # Keep native resolution; do not pretend resampling adds detail.
                        target=dest/f"page-{i:03d}.png";img.save(target,"PNG");files.append(str(target))
                    break
                if status.get("completed"):raise ValueError("Workflow finished without an image in the selected node.")
            time.sleep(2)
        else:raise TimeoutError(f"ComfyUI prompt {i} timed out. Check its local queue; no automatic retry.")
        (dest/"artwork-manifest.json").write_text(json.dumps({"prompts":prompts[:len(files)],"seeds":seeds[:len(files)],"files":[Path(f).name for f in files]},indent=2),encoding="utf-8")
    return files

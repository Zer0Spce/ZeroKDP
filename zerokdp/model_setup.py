"""Opt-in safe-tensor model installation and loopback ComfyUI diagnostics."""
import hashlib,json,os,re,shutil,tempfile
from pathlib import Path
from urllib.parse import urlsplit,unquote
from urllib.request import Request,build_opener,HTTPRedirectHandler,ProxyHandler
from .comfy import base_url,NoRedirect

def trusted_download_url(url,initial=False):
    p=urlsplit(url);host=p.hostname or ""
    allowed=host=="huggingface.co" if initial else (host=="huggingface.co" or host.endswith(".huggingface.co") or host.endswith(".hf.co"))
    if p.scheme!="https" or not allowed or p.username or p.password or p.port not in (None,443) or p.fragment:
        raise ValueError("Use an HTTPS Hugging Face model download URL.")
    if initial:
        if p.query or "/resolve/" not in p.path or not unquote(p.path).endswith(".safetensors"):
            raise ValueError("Use a Hugging Face /resolve/ URL to a .safetensors file.")
    return p

class SafeRedirect(HTTPRedirectHandler):
    def redirect_request(self,req,fp,code,msg,headers,newurl):
        trusted_download_url(newurl)
        return super().redirect_request(req,fp,code,msg,headers,newurl)

def model_destination(url,folder):
    p=trusted_download_url(url,initial=True)
    name=unquote(p.path.rsplit("/",1)[-1])
    if not re.fullmatch(r"[A-Za-z0-9][A-Za-z0-9._-]{0,180}\.safetensors",name,re.I):
        raise ValueError("Unsupported model filename.")
    folder=Path(folder).resolve()
    if not folder.is_dir() or folder.name.lower() not in {"checkpoints","diffusion_models","unet","vae","text_encoders","clip","loras","controlnet","upscale_models"}:
        raise ValueError("Select an existing appropriate ComfyUI models subfolder.")
    return folder/name

def install_model(url,sha256,folder,progress=lambda s:None,opener=None):
    dest=model_destination(url,folder);expected=sha256.strip().lower()
    if not re.fullmatch(r"[a-f0-9]{64}",expected):raise ValueError("Enter the publisher's SHA-256 checksum (64 hexadecimal characters).")
    if dest.exists():
        with dest.open("rb") as f:actual=hashlib.file_digest(f,"sha256").hexdigest()
        if actual==expected:return dest
        raise ValueError("A different file already exists; refusing to overwrite it.")
    opener=opener or build_opener(SafeRedirect)
    fd,temp=tempfile.mkstemp(prefix=".zerokdp-model-",suffix=".part",dir=dest.parent);os.close(fd)
    try:
        with opener.open(Request(url,headers={"User-Agent":"ZeroKDP"}),timeout=60) as response:
            size=int(response.headers.get("Content-Length","0"))
            limit=32*1024**3
            if size<=0 or size>limit:raise ValueError("Download must declare a supported file size (up to 32 GiB).")
            if shutil.disk_usage(dest.parent).free<size+256*1024**2:raise ValueError("Not enough free disk space.")
            checksum=hashlib.sha256();written=0;last=-1
            with open(temp,"wb") as f:
                while True:
                    block=response.read(1024*1024)
                    if not block:break
                    written+=len(block)
                    if written>size:raise ValueError("Model download exceeded its declared size.")
                    checksum.update(block);f.write(block)
                    pct=int(100*written/size)
                    if pct!=last:progress(f"Downloading model: {pct}%");last=pct
            if written!=size or checksum.hexdigest()!=expected:raise ValueError("Model size or SHA-256 mismatch. Download discarded.")
        # Inspect the bounded safetensors JSON header before placing the file.
        with open(temp,"rb") as f:
            header_size=int.from_bytes(f.read(8),"little")
            if not 2<=header_size<=16*1024**2:raise ValueError("Invalid safetensors header.")
            raw=f.read(header_size)
            if len(raw)!=header_size:raise ValueError("Truncated safetensors header.")
            header=json.loads(raw)
            if not isinstance(header,dict) or not any(k!="__metadata__" for k in header):raise ValueError("No tensor metadata.")
        # Hard-link is atomic and refuses an existing destination.
        os.link(temp,dest)
        return dest
    finally:
        Path(temp).unlink(missing_ok=True)

def diagnose(url):
    url=base_url(url)
    opener=build_opener(ProxyHandler({}),NoRedirect)
    with opener.open(Request(url+"/system_stats"),timeout=8) as response:
        data=json.loads(response.read(1_000_000))
    devices=data.get("devices",[])
    if not isinstance(devices,list):raise ValueError("Unrecognized ComfyUI response.")
    return [{"name":str(d.get("name","unknown")),"type":str(d.get("type","unknown")),
             "vram_gib":round(d.get("vram_total",0)/1024**3,2) if isinstance(d.get("vram_total"),(int,float)) else None} for d in devices if isinstance(d,dict)]

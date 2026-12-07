"""ChatGPT browser provider: dedicated Edge profile, manual login, tagged JSON capture."""
import json,os,secrets,subprocess,time
from pathlib import Path
from urllib.parse import urlsplit

HOME=Path(os.environ.get("ZEROKDP_HOME") or (Path(os.getenv("LOCALAPPDATA",str(Path.home()/".local/share")))/"ZeroKDP"))
PROFILE=HOME/"chatgpt-edge"
URL="https://chatgpt.com/"

def open_login():
    candidates=[Path(os.environ.get(k,""))/"Microsoft/Edge/Application/msedge.exe" for k in ("ProgramFiles(x86)","ProgramFiles","LOCALAPPDATA") if os.environ.get(k)]
    edge=next((p for p in candidates if p.is_file()),None)
    if edge is None:raise ValueError("Microsoft Edge is required. Install Edge and try again.")
    PROFILE.mkdir(parents=True,exist_ok=True)
    subprocess.Popen([str(edge),f"--user-data-dir={PROFILE}","--no-first-run","--disable-background-mode",URL],shell=False)

def tagged_json(text,request_id):
    """Decode only the response associated with the current request."""
    decoder=json.JSONDecoder()
    for i,c in enumerate(text):
        if c!="{":continue
        try:value,end=decoder.raw_decode(text[i:])
        except ValueError:continue
        if isinstance(value,dict) and value.get("zerokdp_request_id")==request_id:
            return value
    return None

def request_json(prompt,progress=lambda s:None,timeout=240):
    from playwright.sync_api import sync_playwright,Error as PlaywrightError
    request_id="ZK-"+secrets.token_hex(12)
    prompt+=("\nFINAL OUTPUT: Return exactly one complete JSON object in a Markdown fenced json code block. "
             'Include the first key "zerokdp_request_id" with exact value "'+request_id+'". '
             "Preserve the other requested schema keys. No text before or after the block.")
    PROFILE.mkdir(parents=True,exist_ok=True)
    progress("Opening ChatGPT in dedicated Edge profile")
    with sync_playwright() as pw:
        try:
            context=pw.chromium.launch_persistent_context(str(PROFILE),channel="msedge",headless=False,
                args=["--no-first-run","--disable-background-mode"],timeout=30000)
        except PlaywrightError:
            raise ValueError("Could not open ZeroKDP's Edge profile. Close its sign-in window and any other ZeroKDP browser window, then retry.") from None
        try:
            page=context.pages[0] if context.pages else context.new_page()
            page.goto(URL,wait_until="domcontentloaded",timeout=60000)
            composer=page.locator('#prompt-textarea, [contenteditable="true"][data-testid="prompt-textarea"]')
            try:composer.first.wait_for(state="visible",timeout=25000)
            except PlaywrightError:
                raise ValueError("ChatGPT composer unavailable. Use Open ChatGPT / Sign in, complete login or verification manually, close the browser and retry.") from None
            if urlsplit(page.url).hostname!="chatgpt.com":raise ValueError("Complete ChatGPT sign-in manually before generating.")
            messages=page.locator('[data-message-author-role="assistant"]')
            baseline=messages.count()
            composer.first.fill(prompt,timeout=15000)
            send=page.locator('button[data-testid="send-button"], button[aria-label="Send prompt"], button[aria-label="Send message"]').first
            try:send.click(timeout=15000)
            except PlaywrightError:
                raise ValueError("ChatGPT send button was unavailable. Check the browser session and retry.") from None
            progress("ChatGPT is generating the response")
            stop=page.locator('button[data-testid="stop-button"], button[aria-label="Stop generating"], button[aria-label="Stop streaming"]')
            deadline=time.monotonic()+timeout; stable_since=None; previous=None
            while time.monotonic()<deadline:
                if page.is_closed():raise ValueError("ChatGPT browser was closed.")
                if urlsplit(page.url).hostname!="chatgpt.com":raise ValueError("ChatGPT requested sign-in or verification. Complete it manually.")
                count=messages.count()
                if count>baseline:
                    try:raw=messages.last.inner_text(timeout=4000)
                    except PlaywrightError:raw=""
                    value=tagged_json(raw,request_id)
                    generating=stop.count()>0 and stop.first.is_visible()
                    if value is not None and not generating:
                        if raw!=previous:previous=raw;stable_since=time.monotonic()
                        elif stable_since is not None and time.monotonic()-stable_since>=3:
                            return value
                    else:previous=None;stable_since=None
                page.wait_for_timeout(800)
            raise ValueError("ChatGPT did not return a complete matching JSON response. Retry after checking the browser/session; no partial result was accepted.")
        finally:
            context.close()

def idea_provider(_endpoint,_model,_key,prompt):
    return request_json(prompt)

def content_provider(_endpoint,_model,_key,niche,kind):
    prompt=("Generate original English paperback content. Return JSON with title, description, words (at least 40 distinct "
            "thematic A-Z words, length 3-15), prompts (36 distinct original journal prompts or 5 short logbook fields). "
            "Use printable ASCII only. No copied listings, trademarked phrases or sales claims. "
            "Theme: "+niche+"; type: "+kind+".")
    data=request_json(prompt)
    if not all(isinstance(data.get(k),str) for k in ("title","description")) or not all(isinstance(data.get(k),list) and all(isinstance(x,str) for x in data[k]) for k in ("words","prompts")):
        raise ValueError("ChatGPT returned invalid content fields.")
    return data

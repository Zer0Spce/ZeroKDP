"""Dedicated Edge browser with manual login and request-tagged ChatGPT responses."""
import json,os,secrets,subprocess,time
from pathlib import Path
from urllib.parse import urlsplit
from urllib.request import build_opener,ProxyHandler

HOME=Path(os.environ.get("ZEROKDP_HOME") or (Path(os.getenv("LOCALAPPDATA",str(Path.home()/".local/share")))/"ZeroKDP"))
PROFILE=HOME/"chatgpt-edge"
URL="https://chatgpt.com/"
PORT_FILE=PROFILE/"DevToolsActivePort"
PROMPT_SELECTORS=("#prompt-textarea","textarea[placeholder*='Ask' i]","[contenteditable='true'][role='textbox']","main [contenteditable='true']","[contenteditable='true']")
SEND_SELECTORS=("[data-testid='send-button']","button[aria-label*='Send' i]")
STOP_SELECTORS=("[data-testid='stop-button']","button[aria-label*='Stop' i]","button[data-testid*='stop']")
RESPONSE_SELECTORS=("[data-message-author-role='assistant']","main article[data-testid^='conversation-turn-']","main [data-testid^='conversation-turn-']","main .markdown","main [class*='markdown']")

def edge_exe():
    candidates=[Path(os.environ[k])/"Microsoft/Edge/Application/msedge.exe" for k in ("ProgramFiles(x86)","ProgramFiles","LOCALAPPDATA") if os.environ.get(k)]
    edge=next((p for p in candidates if p.is_file()),None)
    if edge is None:raise ValueError("Microsoft Edge is required. Install Edge and try again.")
    return str(edge)

def endpoint():
    # Accept only the browser endpoint recorded by our dedicated profile.
    try:
        lines=PORT_FILE.read_text(encoding="utf-8").splitlines()
        port=int(lines[0]);path=lines[1].strip()
        if not 1024<=port<=65535 or not path.startswith("/devtools/browser/"):return None
        base=f"http://127.0.0.1:{port}"
        with build_opener(ProxyHandler({})).open(base+"/json/version",timeout=1.5) as response:
            info=json.loads(response.read(65536))
        ws=urlsplit(info.get("webSocketDebuggerUrl",""))
        if ws.scheme!="ws" or ws.hostname not in ("127.0.0.1","localhost") or ws.port!=port or ws.path!=path:return None
        return base
    except (OSError,ValueError,IndexError,TypeError):return None

def ensure_edge(progress=lambda s:None):
    PROFILE.mkdir(parents=True,exist_ok=True)
    existing=endpoint()
    if existing:return existing
    PORT_FILE.unlink(missing_ok=True)
    subprocess.Popen([edge_exe(),f"--user-data-dir={PROFILE}","--remote-debugging-port=0",
                      "--remote-debugging-address=127.0.0.1","--no-first-run","--disable-background-mode",URL],
                     shell=False)
    progress("Opening ZeroKDP's dedicated Microsoft Edge session")
    deadline=time.monotonic()+30
    while time.monotonic()<deadline:
        found=endpoint()
        if found:return found
        time.sleep(.5)
    raise ValueError("Could not connect to ZeroKDP's Edge window. If its old sign-in window is still open, close that dedicated window once, then retry. Your saved login is retained.")

def open_login():
    # Same dedicated profile and same browser session as Generate Ideas.
    base=ensure_edge()
    from playwright.sync_api import sync_playwright
    with sync_playwright() as pw:
        browser=pw.chromium.connect_over_cdp(base,timeout=30000)
        if not browser.contexts:raise ValueError("Edge context unavailable.")
        context=browser.contexts[0]
        page=next((p for p in context.pages if urlsplit(p.url).hostname=="chatgpt.com"),None)
        if page is None:
            page=context.new_page();page.goto(URL,wait_until="domcontentloaded",timeout=60000)
        page.bring_to_front()

def open_normal_chatgpt():
    """Open the ordinary user-controlled browser without automation or profile flags."""
    subprocess.Popen([edge_exe(),URL],shell=False)

def tagged_json(text,request_id):
    decoder=json.JSONDecoder()
    for i,c in enumerate(text):
        if c!="{":continue
        try:value,end=decoder.raw_decode(text[i:])
        except ValueError:continue
        if isinstance(value,dict) and value.get("zerokdp_request_id")==request_id:return value
    return None

VISIBLE_JS="""el => {const r=el.getBoundingClientRect(),s=getComputedStyle(el);
return r.width>0 && r.height>0 && s.visibility!=='hidden' && s.display!=='none';}"""

def live_composer(page):
    return page.evaluate("""selectors => {
      const visible = """+VISIBLE_JS+""";
      for(const s of selectors) for(const el of document.querySelectorAll(s)){
        if(!visible(el) || el.disabled || el.readOnly || !((el instanceof HTMLTextAreaElement)||(el instanceof HTMLInputElement)||el.isContentEditable))continue;
        if(el.closest('[role="dialog"]'))continue;
        return true;
      }
      return false;
    }""",list(PROMPT_SELECTORS))

def verification_page(page):
    return page.evaluate("""() => {
      const title=document.title.toLowerCase();
      const body=(document.body?.innerText||'').toLowerCase();
      return title.includes('just a moment') ||
        body.includes('verify you are human') ||
        !!document.querySelector('iframe[src*="challenges.cloudflare.com"],#challenge-running,#challenge-stage');
    }""")

def wait_composer(page,progress=lambda s:None,timeout=300,clock=time.monotonic):
    """Wait for the user to complete verification; never solve or bypass it."""
    from playwright.sync_api import Error
    deadline=clock()+timeout
    last=None
    while clock()<deadline:
        if page.is_closed():raise ValueError("ChatGPT tab was closed.")
        state="Waiting for ChatGPT's prompt box"
        try:
            if urlsplit(page.url).hostname=="chatgpt.com":
                if verification_page(page):
                    state="Complete human verification in the open Edge window. ZeroKDP will continue automatically."
                elif live_composer(page):
                    progress("ChatGPT is ready. Continuing automatically.")
                    return
            else:
                state="Complete ChatGPT sign-in in the open Edge window. ZeroKDP will continue automatically."
        except Error:pass
        if state!=last:progress(state);last=state
        page.wait_for_timeout(500)
    raise ValueError("ChatGPT did not become ready. Finish sign-in or human verification manually in the open Edge window and retry Generate Ideas or Full Project.")

def enter_prompt(page,prompt,timeout=45):
    from playwright.sync_api import Error
    deadline=time.monotonic()+timeout
    while time.monotonic()<deadline:
        try:
            focused=page.evaluate("""selectors => {
              const visible = """+VISIBLE_JS+""";
              for(const s of selectors)for(const el of document.querySelectorAll(s)){
                if(!visible(el)||el.disabled||el.readOnly||el.closest('[role="dialog"]'))continue;
                if(!(el instanceof HTMLTextAreaElement||el instanceof HTMLInputElement||el.isContentEditable))continue;
                el.focus();return true;
              }return false;
            }""",list(PROMPT_SELECTORS))
            if focused:
                # Keyboard events update React/ProseMirror without a stale element.
                page.keyboard.press("Control+A");page.keyboard.insert_text(prompt)
                actual=page.evaluate("""() => {
                    const el=document.activeElement;
                    return el ? (el.value ?? el.innerText ?? el.textContent ?? '') : '';
                }""")
                if isinstance(actual,str) and " ".join(actual.split())==" ".join(prompt.split()):return
        except Error:pass
        page.wait_for_timeout(400)
    raise ValueError("ChatGPT's prompt box changed while entering text. The browser is left open; retry.")

def send_prompt(page,timeout=20):
    from playwright.sync_api import Error
    deadline=time.monotonic()+timeout
    while time.monotonic()<deadline:
        try:
            sent=page.evaluate("""selectors => {
              const visible = """+VISIBLE_JS+""";
              for(const s of selectors)for(const el of document.querySelectorAll(s)){
                if(!visible(el)||el.disabled||el.getAttribute('aria-disabled')==='true')continue;
                el.click();return true;
              }return false;
            }""",list(SEND_SELECTORS))
            if sent:return
        except Error:pass
        page.wait_for_timeout(300)
    # Do not click unrelated buttons or repeatedly submit.
    raise ValueError("ChatGPT's Send button did not become ready. The browser is left open for inspection.")

def assistant_texts(page):
    # Do not inspect user messages, which contain the request marker themselves.
    return page.evaluate("""selectors => {
      const results=[];
      const primary=document.querySelectorAll(selectors[0]);
      if(primary.length)return Array.from(primary).map(x=>x.innerText||'');
      for(const s of selectors.slice(1))for(const el of document.querySelectorAll(s)){
        if(el.closest('[data-message-author-role="user"]')||el.querySelector('[data-message-author-role="user"]'))continue;
        if(el.matches('[data-message-author-role="assistant"]')||el.querySelector('[data-message-author-role="assistant"]')||el.matches('.markdown,[class*="markdown"]'))
          results.push(el.innerText||'');
      }
      return results;
    }""",list(RESPONSE_SELECTORS))

def request_json(prompt,progress=lambda s:None,timeout=300):
    from playwright.sync_api import sync_playwright,Error
    request_id="ZK-"+secrets.token_hex(12)
    prompt+=("\nFINAL OUTPUT: Return exactly one complete JSON object in a Markdown fenced json code block. "
             'Include the first key "zerokdp_request_id" with exact value "'+request_id+'". '
             "Preserve the other requested schema keys. No text before or after the block.")
    base=ensure_edge(progress)
    with sync_playwright() as pw:
        browser=pw.chromium.connect_over_cdp(base,timeout=30000)
        if not browser.contexts:raise ValueError("ZeroKDP's Edge context is unavailable.")
        context=browser.contexts[0]
        # Use a new chat, leaving existing tabs and manual sign-in untouched.
        page=next((p for p in context.pages if p.url.rstrip("/")==URL.rstrip("/")),None)
        if page is None:
            page=context.new_page()
            try:page.goto(URL,wait_until="domcontentloaded",timeout=60000)
            except Error:pass
        page.bring_to_front()
        wait_composer(page,progress)
        enter_prompt(page,prompt)
        send_prompt(page)
        progress("ChatGPT is generating the response")
        deadline=time.monotonic()+timeout;stable_since=None;previous=None;challenge_announced=False
        while time.monotonic()<deadline:
            if page.is_closed():raise ValueError("ChatGPT tab was closed.")
            try:
                if urlsplit(page.url).hostname=="chatgpt.com":
                    if verification_page(page):
                        if not challenge_announced:progress("Complete human verification in Edge. Waiting for your existing response.");challenge_announced=True
                        stable_since=None;previous=None
                        page.wait_for_timeout(800);continue
                    if challenge_announced:progress("Verification cleared; checking the existing response.");challenge_announced=False
                    raw=next((t for t in reversed(assistant_texts(page)) if tagged_json(t,request_id) is not None),"")
                    value=tagged_json(raw,request_id)
                    generating=page.evaluate("""selectors => {
                      const visible = """+VISIBLE_JS+""";
                      return selectors.some(s=>Array.from(document.querySelectorAll(s)).some(visible));
                    }""",list(STOP_SELECTORS))
                    if value is not None and not generating:
                        if raw!=previous:previous=raw;stable_since=time.monotonic()
                        elif stable_since is not None and time.monotonic()-stable_since>=3:return value
                    else:previous=None;stable_since=None
            except Error:pass
            page.wait_for_timeout(800)
        raise ValueError("ChatGPT did not return a complete matching JSON response. The browser remains open; inspect the chat and retry. No partial result was accepted.")

def idea_provider(_endpoint,_model,_key,prompt):
    return request_json(prompt)

def content_prompt(niche,kind):
    return ("Generate original English paperback content. Return JSON with title, description, words (at least 40 distinct "
            "thematic A-Z words, length 3-15), prompts (36 distinct original journal prompts or 5 short logbook fields). "
            "Use printable ASCII only. No copied listings, trademarked phrases or sales claims. "
            "Theme: "+niche+"; type: "+kind+".")

def content_provider(_endpoint,_model,_key,niche,kind,progress=None):
    if progress is None:return validate_content(request_json(content_prompt(niche,kind)))
    return validate_content(request_json(content_prompt(niche,kind),progress))

def validate_content(data):
    if not isinstance(data,dict) or not all(isinstance(data.get(k),str) for k in ("title","description")) or not all(isinstance(data.get(k),list) and all(isinstance(x,str) for x in data[k]) for k in ("words","prompts")):
        raise ValueError("ChatGPT returned invalid content fields.")
    return data

"""ZeroKDP desktop app."""
import csv, json, os, queue, secrets, sys, tempfile, threading, webbrowser, uuid
from pathlib import Path
import tkinter as tk
from tkinter import ttk, filedialog, messagebox, simpledialog
from zerokdp import __version__
from zerokdp.books import KINDS, FORMATS, COVER_STYLES, generate, validate_package
from zerokdp.research import reference, rank_csv, royalty
from zerokdp.analytics import FIELDS, read_report, read_kdp_paperback, totals
from zerokdp.automation import load_plan, execute_plan, example, build_ai_plan
from zerokdp.store import Store
from zerokdp.ai import suggest
from zerokdp.comfy import load_workflow,generate_images
from zerokdp.keepa import MARKETS as KEEPA_MARKETS, search_many as keepa_search_many
from zerokdp.model_setup import diagnose,install_model,model_destination

HOME=Path(os.environ.get("ZEROKDP_HOME") or (Path(os.getenv("LOCALAPPDATA",str(Path.home()/".local/share")))/"ZeroKDP"))
WORDS="forest river mountain ocean valley waterfall canyon meadow woodland shore island sunset sunrise glacier desert prairie lake stream nature trail summit ridge moss fern cedar maple oak pine willow birch spruce stone pebble cloud thunder rain snow frost breeze mist"

class App(tk.Tk):
    def __init__(self):
        super().__init__()
        self.title(f"ZeroKDP V{__version__} | Publishing Studio")
        self.geometry("1120x820"); self.minsize(860,700)
        self.store=Store(HOME/"catalog.sqlite3"); self.events=queue.Queue()
        self.busy=False; self.images=[]; self.results=[]; self.cover_image=""
        self.status=tk.StringVar(value="Ready")
        style=ttk.Style(self)
        if "clam" in style.theme_names(): style.theme_use("clam")
        style.configure("TButton",padding=6)
        ttk.Label(self,text=f"ZeroKDP  |  Publishing Studio  ·  {__version__}",font=("Segoe UI",21,"bold"),padding=12).pack(anchor="w")
        self.tabs=ttk.Notebook(self); self.tabs.pack(fill="both",expand=True,padx=12)
        self.research=self.tab("Research / Winner")
        self.studio=self.tab("Book Studio")
        self.automation=self.tab("Full Automation")
        self.publish=self.tab("Publishing Queue")
        self.analytics=self.tab("Royalty Analytics")
        self.build_research(); self.build_studio(); self.build_automation(); self.build_publish(); self.build_analytics()
        ttk.Label(self,textvariable=self.status,padding=10).pack(fill="x")
        self.after(100,self.poll); self.protocol("WM_DELETE_WINDOW",self.close)
    def close(self):
        if self.busy: messagebox.showinfo("Busy","Finish the running production task before closing.")
        else: self.destroy()
    def tab(self,name):
        f=ttk.Frame(self.tabs,padding=10); self.tabs.add(f,text=name); return f
    def safe(self,fn):
        try: fn()
        except Exception as e: self.status.set("Error: "+str(e)); messagebox.showerror("ZeroKDP",str(e))
    def button(self,parent,label,fn):
        ttk.Button(parent,text=label,command=lambda:self.safe(fn)).pack(side="left",padx=3,pady=3)
    def bar(self,parent):
        f=ttk.Frame(parent); f.pack(fill="x"); return f
    def note(self,parent,text):
        ttk.Label(parent,text=text,wraplength=830).pack(anchor="w",pady=4)
    def table(self,parent,cols):
        f=ttk.Frame(parent); f.pack(fill="both",expand=True,pady=5)
        t=ttk.Treeview(f,columns=cols,show="headings",selectmode="browse")
        for c in cols: t.heading(c,text=c.title()); t.column(c,width=130,minwidth=70)
        sy=ttk.Scrollbar(f,command=t.yview); sx=ttk.Scrollbar(f,orient="horizontal",command=t.xview)
        t.configure(yscrollcommand=sy.set,xscrollcommand=sx.set); sy.pack(side="right",fill="y"); sx.pack(side="bottom",fill="x"); t.pack(fill="both",expand=True)
        return t
    def clear(self,t):
        for i in t.get_children(): t.delete(i)
    def selected(self,t):
        if not t.selection(): raise ValueError("Select a row first.")
        return int(t.selection()[0])
    def template(self,fields):
        path=filedialog.asksaveasfilename(defaultextension=".csv",filetypes=[("CSV","*.csv")])
        if path:
            with open(path,"w",encoding="utf-8",newline="") as f: csv.writer(f).writerow(fields)
    def background(self,fn,done):
        if self.busy: raise ValueError("Another task is running.")
        self.busy=True; self.status.set("Working...")
        def work():
            try: self.events.put(("done",done,fn()))
            except Exception as e: self.events.put(("error",None,str(e)))
        threading.Thread(target=work,daemon=True).start()
    def poll(self):
        try:
            while True:
                typ,cb,val=self.events.get_nowait()
                if typ=="progress": self.status.set(val)
                else:
                    self.busy=False
                    if typ=="error": self.status.set(val); messagebox.showerror("ZeroKDP",val)
                    else: self.status.set("Ready"); self.safe(lambda:cb(val))
        except queue.Empty: pass
        self.after(100,self.poll)
    def build_research(self):
        f=self.research
        self.note(f,"Import real observed evidence. Scores are a heuristic, not estimated sales. Compare BSR within the same category and marketplace.")
        row=self.bar(f)
        self.button(row,"Import research CSV",self.import_research)
        self.button(row,"Save template",lambda:self.template(("url","niche","bsr","reviews","observed","price","currency")))
        self.button(row,"Use selected niche",self.winner)
        self.button(row,"Open source",lambda:webbrowser.open(self.results[self.selected(self.rt)]["url"]))
        live=ttk.LabelFrame(f,text="Live research via authorized Keepa API (paid plan; 10 tokens per keyword search)");live.pack(fill="x",pady=4)
        self.keepa_market=tk.StringVar(value="amazon.com"); self.keepa_niche=tk.StringVar(); self.keepa_key=tk.StringVar()
        ttk.Combobox(live,textvariable=self.keepa_market,values=("All supported",*KEEPA_MARKETS),state="readonly",width=16).pack(side="left",padx=4)
        ttk.Label(live,text="Niche").pack(side="left");ttk.Entry(live,textvariable=self.keepa_niche,width=25).pack(side="left",fill="x",expand=True,padx=3)
        ttk.Label(live,text="API key").pack(side="left");ttk.Entry(live,textvariable=self.keepa_key,show="*",width=17).pack(side="left",padx=3)
        self.button(live,"Search",self.live_research)
        self.button(row,"Export evidence",self.export_research)
        self.rt=self.table(f,("niche","market","asin","bsr","avg30","reviews","observed","price","currency","score","title"))
        row=self.bar(f); ttk.Label(row,text="Amazon URL").pack(side="left")
        self.ref=tk.StringVar(); ttk.Entry(row,textvariable=self.ref).pack(side="left",fill="x",expand=True,padx=5)
        self.button(row,"Validate / open",lambda:webbrowser.open(reference(self.ref.get())[2]))
    def import_research(self):
        path=filedialog.askopenfilename(filetypes=[("CSV","*.csv")])
        if not path:return
        self.display_research(rank_csv(path))
        self.status.set(f"{len(self.results)} references imported")
    def display_research(self,rows):
        self.results=rows;self.clear(self.rt)
        for i,r in enumerate(rows):
            self.rt.insert("","end",iid=str(i),values=[r.get(k,"") if r.get(k) is not None else "" for k in ("niche","market","asin","bsr","avg30","reviews","observed","price","currency","score","title")])
    def live_research(self):
        key=self.keepa_key.get();market=self.keepa_market.get();niche=self.keepa_niche.get()
        if not key.strip() or not 2<=len(niche.strip())<=150:raise ValueError("Enter Keepa key and niche (2–150 characters).")
        markets=list(KEEPA_MARKETS) if market=="All supported" else [market]
        if not messagebox.askyesno("Metered research",f"Search {len(markets)} marketplace(s), consuming approximately {10*len(markets)} Keepa base tokens (refresh charges may apply)?"):return
        def done(result):
            rows,tokens,error=result;self.display_research(rows)
            self.status.set(f"{len(rows)} paperback references; tokens remaining: {tokens}")
            if error:messagebox.showwarning("Partial research",error)
        self.background(lambda:keepa_search_many(key,markets,niche,progress=lambda s:self.events.put(("progress",None,s))),done)
    def export_research(self):
        if not self.results:raise ValueError("Run or import research first.")
        p=filedialog.asksaveasfilename(defaultextension=".csv",filetypes=[("CSV","*.csv")])
        if not p:return
        fields=("url","niche","market","asin","bsr","avg30","reviews","observed","price","currency","score","title","source")
        with open(p,"w",encoding="utf-8-sig",newline="") as f:
            w=csv.writer(f);w.writerow(fields)
            for r in self.results:
                vals=[r.get(k,"") for k in fields]
                w.writerow(["'"+v if isinstance(v,str) and v.startswith(("=","+","-","@","\t","\r")) else v for v in vals])
        self.status.set("Research evidence exported")
    def winner(self):
        r=self.results[self.selected(self.rt)]; self.ref.set(r["url"])
        self.vars["niche"].set(r["niche"]); self.vars["title"].set(r["niche"]+" "+self.vars["kind"].get())
        self.tabs.select(self.studio)
    def build_studio(self):
        f=self.studio; self.vars={}
        form=ttk.Frame(f); form.pack(fill="x")
        for i,(k,label,default) in enumerate([("title","Title",""),("author","Author / pen name",""),("niche","Niche",""),("kind","Book type","Word search"),("trim","Trim inches","8.5 x 11"),("count","Puzzles / content pages","30"),("batch","Batch volumes","1"),("output","Output folder",str(HOME/"books"))]):
            v=self.vars[k]=tk.StringVar(value=default); r=i//2; col=(i%2)*2
            ttk.Label(form,text=label).grid(row=r,column=col,sticky="w",padx=4,pady=3)
            widget=ttk.Combobox(form,textvariable=v,values=KINDS if k=="kind" else list(FORMATS),state="readonly") if k in ("kind","trim") else ttk.Entry(form,textvariable=v)
            widget.grid(row=r,column=col+1,sticky="ew",padx=4,pady=3)
        form.columnconfigure(1,weight=1); form.columnconfigure(3,weight=1)
        row=self.bar(f)
        self.button(row,"Choose output",self.choose_output); self.button(row,"Select coloring images",self.choose_images); self.button(row,"Generate local artwork",self.local_artwork); self.button(row,"Local AI setup",self.local_setup)
        self.image_label=ttk.Label(row,text="No images"); self.image_label.pack(side="left")
        row=self.bar(f);ttk.Label(row,text="Cover theme").pack(side="left",padx=3)
        self.cover_style=tk.StringVar(value="Ocean");ttk.Combobox(row,textvariable=self.cover_style,values=tuple(COVER_STYLES),state="readonly",width=14).pack(side="left")
        self.button(row,"Select cover art",self.choose_cover);self.button(row,"Clear cover art",self.clear_cover)
        self.cover_label=ttk.Label(row,text="Original vector cover");self.cover_label.pack(side="left",padx=5)
        self.note(f,"Word bank: 20+ distinct A-Z words. Journal prompts / logbook fields: one per line.")
        self.content=tk.Text(f,height=5,wrap="word"); self.content.pack(fill="both",expand=True)
        row=self.bar(f)
        self.button(row,"Example words",lambda:self.set_content(WORDS))
        self.button(row,"Example prompts",lambda:self.set_content("What did you learn today?\nWhat brought you joy?\nWhat will you improve tomorrow?"))
        self.button(row,"Example fields",lambda:self.set_content("Date\nLocation\nObservations\nNotes"))
        self.note(f,"Description (optional)")
        self.desc=tk.Text(f,height=3,wrap="word"); self.desc.pack(fill="x")
        self.ai={}
        row=ttk.LabelFrame(f,text="AI-generated content disclosure"); row.pack(fill="x",pady=4)
        for k in ("text","images","translations"):
            self.ai[k]=tk.StringVar(value="select")
            ttk.Label(row,text=k.title()).pack(side="left",padx=5)
            ttk.Combobox(row,textvariable=self.ai[k],values=("select","yes","no"),state="readonly",width=8).pack(side="left")
        row=ttk.LabelFrame(f,text="Optional AI text suggestions — key is not stored"); row.pack(fill="x",pady=4)
        self.endpoint=tk.StringVar(value="https://api.openai.com/v1"); self.model=tk.StringVar(); self.key=tk.StringVar()
        for label,var,show in [("API base",self.endpoint,""),("Model",self.model,""),("Key",self.key,"*")]:
            ttk.Label(row,text=label).pack(side="left",padx=3)
            ttk.Entry(row,textvariable=var,show=show,width=16).pack(side="left",expand=True,fill="x")
        self.button(row,"Suggest",self.ai_suggest)
        row=self.bar(f); self.button(row,"Generate + validate + queue",self.produce)
        ttk.Label(row,text="Paperback • 24–150 pages • white paper / black ink • no interior bleed").pack(side="left",padx=5)
    def choose_output(self):
        d=filedialog.askdirectory()
        if d:self.vars["output"].set(d)
    def choose_cover(self):
        p=filedialog.askopenfilename(filetypes=[("Images","*.png *.jpg *.jpeg")])
        if p:self.cover_image=p;self.cover_label.configure(text=Path(p).name)
    def clear_cover(self):
        self.cover_image="";self.cover_label.configure(text="Original vector cover")
    def choose_images(self):
        p=filedialog.askopenfilenames(filetypes=[("Images","*.png *.jpg *.jpeg")])
        if p:self.images=list(p); self.image_label.configure(text=f"{len(p)} images")
    def local_setup(self):
        win=tk.Toplevel(self);win.title("Local AI setup");win.geometry("690x480")
        self.note(win,"Use an existing ComfyUI installation on this PC. Open the official installer if needed. ZeroKDP can download a public safetensors file after you verify its license, model type and publisher SHA-256.")
        row=self.bar(win);self.button(row,"Official ComfyUI download",lambda:webbrowser.open("https://www.comfy.org/download"))
        self.button(row,"Official portable builds",lambda:webbrowser.open("https://github.com/Comfy-Org/ComfyUI/releases"))
        url=tk.StringVar(value="http://127.0.0.1:8188")
        row=self.bar(win);ttk.Label(row,text="Local URL").pack(side="left");ttk.Entry(row,textvariable=url).pack(side="left",fill="x",expand=True,padx=6)
        def check():
            address=url.get()
            self.background(lambda:diagnose(address),lambda devices:messagebox.showinfo("Local ComfyUI",json.dumps(devices,indent=2) if devices else "Connected; no device information reported."))
        self.button(row,"Check GPU / connection",check)
        model_url=tk.StringVar();checksum=tk.StringVar();folder=tk.StringVar()
        for label,var in [("Publisher model HTTPS URL",model_url),("Publisher SHA-256",checksum),("Existing ComfyUI models subfolder",folder)]:
            ttk.Label(win,text=label,padding=(6,4)).pack(anchor="w");ttk.Entry(win,textvariable=var).pack(fill="x",padx=6)
        def choose():
            p=filedialog.askdirectory(parent=win)
            if p:folder.set(p)
        def download():
            args=(model_url.get().strip(),checksum.get().strip(),folder.get().strip())
            destination=model_destination(args[0],args[2])
            if not messagebox.askyesno("Model download",f"Install {destination.name} into:\n{destination.parent}\nConfirm the publisher checksum, license and compatibility. This may download multiple GB.",parent=win):return
            self.background(lambda:install_model(*args,progress=lambda s:self.events.put(("progress",None,s))),lambda path:messagebox.showinfo("Installed",f"Verified model saved to:\n{path}\nRefresh or restart ComfyUI before use."))
        row=self.bar(win);self.button(row,"Choose models folder",choose);self.button(row,"Download and verify model",download)
        self.note(win,"No arbitrary scripts, pickle weights or custom nodes are installed. A model file alone does not guarantee a working workflow or compatibility with your GPU.")
    def local_artwork(self):
        if self.busy:raise ValueError("Another task is running.")
        if self.vars["kind"].get()!="Coloring book":raise ValueError("Select Coloring book.")
        prompts=[p.strip() for p in self.content.get("1.0","end").splitlines() if p.strip()]
        count=int(self.vars["count"].get())
        if not 11<=count<=74 or len(prompts)!=count:raise ValueError("Enter one distinct coloring illustration prompt per page (11–74).")
        path=filedialog.askopenfilename(title="Choose trusted ComfyUI API workflow",filetypes=[("JSON","*.json")])
        if not path:return
        workflow=load_workflow(path)
        url=simpledialog.askstring("ComfyUI","Local server base URL:",initialvalue="http://127.0.0.1:8188",parent=self)
        if not url:return
        node=simpledialog.askstring("ComfyUI","SaveImage output node ID in the API workflow:",parent=self)
        if not node:return
        destination=HOME/"artwork"/uuid.uuid4().hex
        if not messagebox.askyesno("Local generation",f"Run your trusted local workflow for {count} illustrations? Outputs must be native resolution sufficient for 300 DPI and manually reviewed."):return
        def done(files):
            self.images=files; self.image_label.configure(text=f"{len(files)} local images")
            self.ai["images"].set("yes"); self.status.set("Artwork generated. Inspect all images before making the book.")
            messagebox.showinfo("Artwork generated",f"Inspect the images in:\n{destination}")
        self.background(lambda:generate_images(url,workflow,prompts,node,destination,lambda s:self.events.put(("progress",None,s))),done)
    def set_content(self,s):
        self.content.delete("1.0","end"); self.content.insert("1.0",s)
    def ai_suggest(self):
        args=(self.endpoint.get(),self.model.get(),self.key.get(),self.vars["niche"].get(),self.vars["kind"].get())
        def done(data):
            self.vars["title"].set(data["title"])
            self.desc.delete("1.0","end"); self.desc.insert("1.0",data["description"])
            self.set_content(" ".join(data["words"]) if args[-1]=="Word search" else "\n".join(data["prompts"]))
            self.ai["text"].set("yes"); self.status.set("Review AI suggestions before production.")
        self.background(lambda:suggest(*args),done)
    def produce(self):
        raw={k:v.get() for k,v in self.vars.items()}
        batch=int(raw.pop("batch")); output=raw.pop("output")
        if not output.strip() or not 1<=batch<=10: raise ValueError("Set output folder and batch 1–10.")
        if batch>1 and raw["kind"] not in ("Word search","Sudoku","Maze activity"): raise ValueError("Batch supports puzzle books only.")
        content=self.content.get("1.0","end").strip()
        raw.update(words=content.replace(","," ").split(),prompts=content.splitlines(),images=self.images[:],cover_style=self.cover_style.get(),cover_image=self.cover_image,
            description=self.desc.get("1.0","end").strip(),ai={k:v.get() for k,v in self.ai.items()},reference=reference(self.ref.get())[2] if self.ref.get().strip() else "")
        if batch>1 and not messagebox.askyesno("Batch","Generate distinct puzzle volumes? Review every book for originality and rights."):return
        def work():
            done=[]; error=None
            for i in range(batch):
                spec=dict(raw,seed=secrets.randbits(64))
                if batch>1:spec["title"]+=f" - Volume {i+1}"
                try:
                    folder,m=generate(spec,output,lambda s:self.events.put(("progress",None,f"Book {i+1}/{batch}: {s}")))
                    self.store.add(folder); done.append(str(folder))
                except Exception as e: error=str(e); break
            return done,error
        def done(result):
            completed,error=result; self.refresh(); self.tabs.select(self.publish)
            self.status.set(f"{len(completed)} package(s) queued")
            if error:messagebox.showerror("Production stopped",f"{len(completed)} completed. {error}")
            else:messagebox.showinfo("Complete",f"{len(completed)} packages ready for review.")
        self.background(work,done)
    def build_automation(self):
        f=self.automation
        self.note(f,"Generate multiple independently prepared books from a versioned JSON plan. No KDP account activity occurs; completed books enter the review queue.")
        row=self.bar(f); self.button(row,"Save plan template",self.plan_template); self.button(row,"Build AI plan",self.ai_plan); self.button(row,"Load and preflight plan",self.plan_load); self.button(row,"Start full production",self.plan_run)
        self.plan=[]; self.plan_path=None
        self.plan_tree=self.table(f,("title","niche","kind","trim","count"))
        self.note(f,"Output folder is set in Book Studio. Existing title conflicts are skipped; inspect existing packages before rerunning. Stop-on-error preserves previously completed packages.")
    def ai_plan(self):
        if self.busy:raise ValueError("Another task is running.")
        win=tk.Toplevel(self);win.title("Build original multi-niche plan");win.geometry("620x430")
        self.note(win,"Enter one niche per line, maximum 10. Uses the author, book type, trim, count and AI API settings from Book Studio. You must inspect and approve the plan before production.")
        t=tk.Text(win,height=12,wrap="word");t.pack(fill="both",expand=True,padx=8,pady=5)
        if self.vars["niche"].get().strip():t.insert("1.0",self.vars["niche"].get().strip())
        def start():
            niches=t.get("1.0","end").splitlines()
            args=(niches,self.vars["author"].get(),self.vars["kind"].get(),self.vars["trim"].get(),int(self.vars["count"].get()),self.endpoint.get(),self.model.get(),self.key.get())
            if not args[6].strip():raise ValueError("Set an AI model in Book Studio first.")
            if not messagebox.askyesno("AI API requests","Send these niches to your selected AI API? Requests may incur charges.",parent=win):return
            destination=filedialog.asksaveasfilename(parent=win,defaultextension=".json",filetypes=[("JSON","*.json")])
            if not destination:return
            win.destroy()
            def done(plan):
                Path(destination).write_text(json.dumps(plan,indent=2),encoding="utf-8")
                self.plan_path=destination;self.plan=load_plan(destination);self.clear(self.plan_tree)
                for i,b in enumerate(self.plan):self.plan_tree.insert("","end",iid=str(i),values=[b[k] for k in ("title","niche","kind","trim","count")])
                self.status.set("AI plan saved; review JSON before starting production.")
                messagebox.showinfo("Plan ready",f"Review title, description, prompts, keywords, rights and disclosure in:\n{destination}")
            self.background(lambda:build_ai_plan(*args,progress=lambda s:self.events.put(("progress",None,s))),done)
        self.button(self.bar(win),"Generate reviewable plan",start)
    def plan_template(self):
        p=filedialog.asksaveasfilename(defaultextension=".json",filetypes=[("JSON","*.json")])
        if p:Path(p).write_text(json.dumps(example(),indent=2),encoding="utf-8")
    def plan_load(self):
        p=filedialog.askopenfilename(filetypes=[("JSON","*.json")])
        if not p:return
        plan=load_plan(p); self.plan=plan; self.plan_path=p; self.clear(self.plan_tree)
        for i,b in enumerate(plan):self.plan_tree.insert("","end",iid=str(i),values=[b[k] for k in ("title","niche","kind","trim","count")])
        self.status.set(f"Preflight passed for {len(plan)} books")
    def plan_run(self):
        if not self.plan:raise ValueError("Load a production plan first.")
        plan=load_plan(self.plan_path); output=self.vars["output"].get().strip()
        if not output:raise ValueError("Select output folder in Book Studio.")
        if not messagebox.askyesno("Start production",f"Generate {len(plan)} prepared book packages for manual review?"):return
        def done(result):
            self.refresh(); self.tabs.select(self.publish)
            summary=f"{len(result['completed'])} generated; {len(result['skipped'])} skipped."
            if result["error"]:messagebox.showerror("Production stopped",summary+" "+result["error"])
            else:messagebox.showinfo("Production complete",summary)
            self.status.set(summary)
        self.background(lambda:execute_plan(plan,output,self.store,lambda s:self.events.put(("progress",None,s))),done)
    def build_publish(self):
        f=self.publish; self.note(f,"Review all PDFs, rights, metadata and AI disclosures. Final upload, preview and publishing happen manually in KDP.")
        row=self.bar(f)
        for label,fn in [("Refresh",self.refresh),("Open package",self.open_package),("Copy listing",self.copy_listing),("Copy fields",self.copy_fields),("Approve",self.approve),("KDP assistant",self.publish_assistant),("Open KDP",self.open_kdp),("Record draft",self.record_draft),("Record submitted",self.record)]:self.button(row,label,fn)
        self.qt=self.table(f,("title","state","created","folder")); self.quota=ttk.Label(f,text=""); self.quota.pack(anchor="w"); self.refresh()
        self.note(f,"Queue records are local only. Check current account-wide limits and ISBN/category requirements in KDP.")
        self.button(self.bar(f),"Official requirements",lambda:webbrowser.open("https://kdp.amazon.com/en_US/help/topic/G201857950"))
    def refresh(self):
        self.clear(self.qt)
        for r in self.store.list():self.qt.insert("","end",iid=str(r["id"]),values=[r[k] for k in ("title","state","created","folder")])
        drafts,submits,reset=self.store.weekly_counts(); self.quota.configure(text=f"Local weekly records: {drafts}/2 drafts, {submits}/2 submissions | reset {reset:%Y-%m-%d %H:%M} UTC. Verify account-wide counts in KDP.")
    def folder(self):return Path(self.store.get(self.selected(self.qt))["folder"])
    def open_package(self):
        f=self.folder()
        if not f.is_dir():raise ValueError("Package folder missing.")
        if os.name=="nt":os.startfile(str(f))
        else:webbrowser.open(f.as_uri())
    def copy_listing(self):
        m=validate_package(self.folder())
        value="\n".join([f"Title: {m['title']}",f"Author: {m['author']}",f"Description: {m['description']}","Keywords:"]+m["keywords"]+[f"AI disclosure: {m['ai']}",f"Low content (verify): {m['low_content']}",f"Trim: {m['trim']}; pages: {m['pages']}; black ink / white paper; no bleed"])
        self.clipboard_clear(); self.clipboard_append(value); self.status.set("Listing copied")
    def publish_assistant(self):
        ident=self.selected(self.qt);folder=self.store.ready(ident);m=validate_package(folder)
        win=tk.Toplevel(self);win.title("Guided KDP paperback setup");win.geometry("720x690")
        self.note(win,"Only continue with an approved package. This helper copies values and opens KDP; it never enters credentials, operates your browser, accepts terms or publishes.")
        items=[("Book title",m["title"]),("Author",m["author"]),("Description",m["description"])]
        items.extend((f"Keyword {i}",v) for i,v in enumerate(m["keywords"],1))
        items.extend([("Interior file",str(folder/"interior.pdf")),("Cover file",str(folder/"cover.pdf")),
                      ("Print settings",f"{m['trim']} inches; black ink; white paper; no bleed; {m['pages']} pages"),
                      ("AI disclosure","; ".join(f"{k}: {v}" for k,v in m["ai"].items()))])
        for label,value in items:
            row=self.bar(win);ttk.Label(row,text=label,width=15).pack(side="left")
            entry=ttk.Entry(row);entry.insert(0,value);entry.configure(state="readonly");entry.pack(side="left",fill="x",expand=True)
            def copy(v=value):
                self.store.ready(ident);self.clipboard_clear();self.clipboard_append(v);self.status.set("Field copied")
            self.button(row,"Copy",copy)
        self.note(win,"1. Create paperback draft. 2. Paste details and select correct categories, rights and ISBN. 3. Upload interior and cover using copied paths. 4. Verify AI disclosures and review Amazon Print Previewer. 5. Set price, verify royalty and manually submit.")
        row=self.bar(win);self.button(row,"Open KDP Bookshelf",lambda:(self.store.ready(ident),webbrowser.open("https://kdp.amazon.com/")))
        self.button(row,"KDP setup guide",lambda:webbrowser.open("https://kdp.amazon.com/en_US/help/topic/G73MVSZ5P69VVCN6"))
    def copy_fields(self):
        m=validate_package(self.folder()); win=tk.Toplevel(self); win.title("KDP listing fields")
        win.geometry("620x520")
        fields=[("Title",m["title"]),("Author",m["author"]),("Description",m["description"])]
        fields.extend((f"Keyword {i}",value) for i,value in enumerate(m["keywords"],1))
        for label,value in fields:
            row=self.bar(win); ttk.Label(row,text=label,width=13).pack(side="left")
            entry=ttk.Entry(row);entry.insert(0,value);entry.configure(state="readonly");entry.pack(side="left",fill="x",expand=True)
            def copy(v=value):self.clipboard_clear(); self.clipboard_append(v); self.status.set("Field copied")
            self.button(row,"Copy",copy)
        self.note(win,"Paste each field into KDP. Verify exact metadata and categories.")
    def record_draft(self):
        i=self.selected(self.qt); self.store.ready(i)
        if messagebox.askyesno("Record draft","Have you created this new title in your KDP Bookshelf?"):
            self.store.record_draft(i); self.refresh()
    def approve(self):
        i=self.selected(self.qt)
        if messagebox.askyesno("Approve","Did you inspect both PDFs and verify originality, rights, AI disclosure and listing metadata?"):
            self.store.approve(i); self.refresh()
    def open_kdp(self):
        self.store.ready(self.selected(self.qt)); webbrowser.open("https://kdp.amazon.com/")
    def record(self):
        i=self.selected(self.qt); self.store.ready(i)
        if messagebox.askyesno("Record submission","Did you personally submit this exact book and receive KDP confirmation?"):
            self.store.submitted(i); self.refresh()
    def build_analytics(self):
        f=self.analytics
        row=self.bar(f); self.button(row,"Open KDP Reports",lambda:webbrowser.open("https://kdpreports.amazon.com/"))
        self.button(row,"Save import template",lambda:self.template(FIELDS)); self.button(row,"Import monthly CSV/XLSX",self.import_report)
        self.button(row,"Import KDP paperback XLSX",self.import_kdp)
        self.note(f,"Import complete months only. Reimporting a month replaces every row for that month, including expenses. Currencies remain separate.")
        row=self.bar(f)
        self.group=tk.StringVar(value="currency"); self.start_month=tk.StringVar(); self.end_month=tk.StringVar()
        cb=ttk.Combobox(row,textvariable=self.group,values=("currency","title","marketplace","month"),state="readonly",width=14); cb.pack(side="left"); cb.bind("<<ComboboxSelected>>",lambda e:self.safe(self.render_report))
        for label,var in [("From YYYY-MM",self.start_month),("To YYYY-MM",self.end_month)]:
            ttk.Label(row,text=label).pack(side="left",padx=4); ttk.Entry(row,textvariable=var,width=10).pack(side="left")
        self.button(row,"Apply",self.render_report); self.button(row,"Export CSV",self.export_royalties);self.button(row,"Monthly trend",self.royalty_trend)
        self.at=self.table(f,("currency","group","units","royalties","expenses","net"))
        self.report=self.store.setting("royalty_ledger",self.store.setting("royalty_snapshot",[])); self.render_report()
        row=ttk.LabelFrame(f,text="Royalty estimate — enter current marketplace printing cost and rate"); row.pack(fill="x")
        self.price=tk.StringVar(value="9.99"); self.cost=tk.StringVar(value="3.00"); self.rate=tk.StringVar(value="0.60")
        for label,var in [("List price",self.price),("Print cost",self.cost),("Rate",self.rate)]:
            ttk.Label(row,text=label).pack(side="left",padx=3); ttk.Entry(row,textvariable=var,width=10).pack(side="left")
        self.est=ttk.Label(row,text=""); self.button(row,"Calculate",lambda:self.est.configure(text=f"Royalty: {royalty(self.price.get(),self.cost.get(),self.rate.get())}")); self.est.pack(side="left")
        row=self.bar(f);self.button(row,"Official print costs",lambda:webbrowser.open("https://kdp.amazon.com/en_US/help/topic/G201834340"));self.button(row,"Profit planner",self.profit_planner)
    def save_royalties(self,rows):
        from zerokdp.ledger import merge_months
        months=sorted({r["date"][:7] for r in rows})
        if not messagebox.askyesno("Confirm complete monthly reports","Replace all existing records (including expenses) for "+", ".join(months)+"? Only proceed if these are complete monthly snapshots."):return False
        merged=merge_months(self.report,rows)
        self.store.save_setting("royalty_ledger",merged); self.report=merged
        self.start_month.set(""); self.end_month.set(""); self.render_report(); return True
    def import_report(self):
        p=filedialog.askopenfilename(filetypes=[("Reports","*.csv *.xlsx")])
        if p:self.save_royalties(read_report(p))
    def import_kdp(self):
        p=filedialog.askopenfilename(filetypes=[("KDP XLSX","*.xlsx")])
        if not p:return
        month=simpledialog.askstring("Report month","Enter the month this prior-month report covers (YYYY-MM):",parent=self)
        if not month:return
        rows=read_kdp_paperback(p,month)
        if self.save_royalties(rows):messagebox.showinfo("Imported","Paperback detail rows only. Expenses are zero because this report does not include expenses; net excludes unreported expenses.")
    def profit_planner(self):
        from decimal import Decimal,ROUND_CEILING
        win=tk.Toplevel(self);win.title("Monthly profitability scenario");win.geometry("540x370")
        self.note(win,"Use one currency. Estimated royalties exclude tax and assume the selected list price, current printing cost and applicable royalty rate.")
        vals={}
        for label,default in [("List price",self.price.get()),("Print cost",self.cost.get()),("Royalty rate",self.rate.get()),("Units per month","100"),("Monthly fixed expenses","0"),("Advertising per sale","0")]:
            row=self.bar(win);ttk.Label(row,text=label,width=24).pack(side="left");v=vals[label]=tk.StringVar(value=default);ttk.Entry(row,textvariable=v).pack(side="left",fill="x",expand=True)
        result=ttk.Label(win,text="",wraplength=490,padding=10);result.pack(fill="x")
        def calculate():
            r=royalty(vals["List price"].get(),vals["Print cost"].get(),vals["Royalty rate"].get())
            units=int(vals["Units per month"].get());fixed=Decimal(vals["Monthly fixed expenses"].get());ads=Decimal(vals["Advertising per sale"].get())
            if units<0 or not fixed.is_finite() or not ads.is_finite() or fixed<0 or ads<0:raise ValueError("Enter nonnegative units and finite expenses.")
            contribution=r-ads;net=contribution*units-fixed
            be=str(int((fixed/contribution).to_integral_value(rounding=ROUND_CEILING))) if contribution>0 else ("0" if fixed==0 and contribution==0 else "not attainable at this margin")
            result.configure(text=f"Royalty per sale: {r:.2f}\nContribution per sale: {contribution:.2f}\nMonthly net before tax: {net:.2f}\nBreak-even units: {be}")
        self.button(self.bar(win),"Calculate scenario",calculate)
    def royalty_trend(self):
        rows=self.filtered_royalties()
        if not rows:raise ValueError("Import royalty data first.")
        from decimal import Decimal
        win=tk.Toplevel(self);win.title("Monthly royalties and recorded net");win.geometry("850x490")
        currencies=sorted({r["currency"] for r in rows})
        selected=tk.StringVar(value=currencies[0])
        row=self.bar(win);ttk.Label(row,text="Currency").pack(side="left")
        combo=ttk.Combobox(row,textvariable=selected,values=currencies,state="readonly",width=10);combo.pack(side="left")
        self.note(win,"Royalties (blue) and net after recorded expenses (green). Actual profit may differ if expenses were not imported. No currency conversion.")
        area=tk.Canvas(win,height=310,bg="white",highlightthickness=0);area.pack(fill="both",expand=True,padx=8,pady=8)
        def redraw(event=None):
            area.delete("all")
            data=[r for r in totals(rows,"month") if r[0]==selected.get()][-18:]
            width=max(400,area.winfo_width());height=max(200,area.winfo_height())
            left=75;right=width-24;top=15;bottom=height-44
            numbers=[float(Decimal(r[k])) for r in data for k in (3,5)]
            lo=min([0]+numbers);hi=max([0]+numbers)
            if hi==lo:hi=lo+1
            def y(v):return top+(hi-v)/(hi-lo)*(bottom-top)
            zero=y(0);area.create_line(left,zero,right,zero,fill="#555555")
            area.create_text(left-8,top,text=f"{hi:,.0f}",anchor="e",fill="#444444")
            area.create_text(left-8,bottom,text=f"{lo:,.0f}",anchor="e",fill="#444444")
            step=(right-left)/max(1,len(data));bar=max(3,min(22,step*.29))
            for i,r in enumerate(data):
                x=left+(i+.5)*step
                for k,color,dx in [(3,"#3574ad",-bar),(5,"#258665",0)]:
                    val=float(Decimal(r[k]));area.create_rectangle(x+dx,min(zero,y(val)),x+dx+bar,max(zero,y(val)),fill=color,outline="")
                area.create_text(x,bottom+13,text=r[1],font=("Segoe UI",8),angle=45,anchor="e")
        combo.bind("<<ComboboxSelected>>",redraw);area.bind("<Configure>",redraw);win.after_idle(redraw)
    def filtered_royalties(self):
        from zerokdp.ledger import filter_months
        return filter_months(self.report,self.start_month.get().strip(),self.end_month.get().strip())
    def export_royalties(self):
        from zerokdp.ledger import export_summary
        rows=self.filtered_royalties()
        p=filedialog.asksaveasfilename(defaultextension=".csv",filetypes=[("CSV","*.csv")])
        if p:export_summary(p,rows,self.group.get()); self.status.set("Royalty summary exported")
    def render_report(self):
        rows=totals(self.filtered_royalties(),self.group.get())
        self.clear(self.at)
        for r in rows:self.at.insert("","end",values=r)

if __name__=="__main__":
    if len(sys.argv)==3 and sys.argv[1]=="--smoke-test":
        app=App(); app.withdraw(); app.update_idletasks()
        expected=("Research / Winner","Book Studio","Full Automation","Publishing Queue","Royalty Analytics")
        if tuple(app.tabs.tab(t,"text") for t in app.tabs.tabs())!=expected:raise RuntimeError("Missing desktop tabs")
        app.destroy()
        with tempfile.TemporaryDirectory() as d:
            folder,_=generate(dict(title="Packaged Smoke Test",author="Test",niche="Maze",kind="Maze activity",trim="6 x 9",count=11,seed=9,ai={"text":"no","images":"no","translations":"no"}),d)
            validate_package(folder)
        Path(sys.argv[2]).write_text("OK",encoding="utf-8")
    else:
        App().mainloop()

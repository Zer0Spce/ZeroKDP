"""ZeroKDP desktop app."""
import csv, os, queue, secrets, threading, webbrowser
from pathlib import Path
import tkinter as tk
from tkinter import ttk, filedialog, messagebox
from zerokdp.books import KINDS, FORMATS, generate, validate_package
from zerokdp.research import reference, rank_csv, royalty
from zerokdp.analytics import FIELDS, read_report, totals
from zerokdp.store import Store
from zerokdp.ai import suggest

HOME=Path(os.getenv("LOCALAPPDATA",str(Path.home()/".local/share")))/"ZeroKDP"
WORDS="forest river mountain ocean valley waterfall canyon meadow woodland shore island sunset sunrise glacier desert prairie lake stream nature trail summit ridge moss fern cedar maple oak pine willow birch spruce stone pebble cloud thunder rain snow frost breeze mist"

class App(tk.Tk):
    def __init__(self):
        super().__init__()
        self.title("ZeroKDP | Publishing Studio — preview")
        self.geometry("1120x820"); self.minsize(860,700)
        self.store=Store(HOME/"catalog.sqlite3"); self.events=queue.Queue()
        self.busy=False; self.images=[]; self.results=[]
        self.status=tk.StringVar(value="Ready")
        style=ttk.Style(self)
        if "clam" in style.theme_names(): style.theme_use("clam")
        style.configure("TButton",padding=6)
        ttk.Label(self,text="ZeroKDP  |  Publishing Studio",font=("Segoe UI",21,"bold"),padding=12).pack(anchor="w")
        self.tabs=ttk.Notebook(self); self.tabs.pack(fill="both",expand=True,padx=12)
        self.research=self.tab("Research / Winner")
        self.studio=self.tab("Book Studio")
        self.publish=self.tab("Publishing Queue")
        self.analytics=self.tab("Royalty Analytics")
        self.build_research(); self.build_studio(); self.build_publish(); self.build_analytics()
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
        self.rt=self.table(f,("niche","market","asin","bsr","reviews","observed","price","currency","score"))
        row=self.bar(f); ttk.Label(row,text="Amazon URL").pack(side="left")
        self.ref=tk.StringVar(); ttk.Entry(row,textvariable=self.ref).pack(side="left",fill="x",expand=True,padx=5)
        self.button(row,"Validate / open",lambda:webbrowser.open(reference(self.ref.get())[2]))
    def import_research(self):
        path=filedialog.askopenfilename(filetypes=[("CSV","*.csv")])
        if not path:return
        self.results=rank_csv(path); self.clear(self.rt)
        for i,r in enumerate(self.results): self.rt.insert("","end",iid=str(i),values=[r[k] for k in ("niche","market","asin","bsr","reviews","observed","price","currency","score")])
        self.status.set(f"{len(self.results)} references imported")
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
        self.button(row,"Choose output",self.choose_output); self.button(row,"Select coloring images",self.choose_images)
        self.image_label=ttk.Label(row,text="No images"); self.image_label.pack(side="left")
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
    def choose_images(self):
        p=filedialog.askopenfilenames(filetypes=[("Images","*.png *.jpg *.jpeg")])
        if p:self.images=list(p); self.image_label.configure(text=f"{len(p)} images")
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
        raw.update(words=content.replace(","," ").split(),prompts=content.splitlines(),images=self.images[:],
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
    def build_publish(self):
        f=self.publish; self.note(f,"Review all PDFs, rights, metadata and AI disclosures. Final upload, preview and publishing happen manually in KDP.")
        row=self.bar(f)
        for label,fn in [("Refresh",self.refresh),("Open package",self.open_package),("Copy listing",self.copy_listing),("Approve reviewed",self.approve),("Open KDP",self.open_kdp),("Record submitted",self.record)]:self.button(row,label,fn)
        self.qt=self.table(f,("title","state","created","folder")); self.refresh()
        self.note(f,"Queue records are local only. Check current account-wide limits and ISBN/category requirements in KDP.")
        self.button(self.bar(f),"Official requirements",lambda:webbrowser.open("https://kdp.amazon.com/en_US/help/topic/G201857950"))
    def refresh(self):
        self.clear(self.qt)
        for r in self.store.list():self.qt.insert("","end",iid=str(r["id"]),values=[r[k] for k in ("title","state","created","folder")])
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
        self.button(row,"Save import template",lambda:self.template(FIELDS)); self.button(row,"Import snapshot",self.import_report)
        self.group=tk.StringVar(value="currency")
        cb=ttk.Combobox(row,textvariable=self.group,values=("currency","title","marketplace","month"),state="readonly",width=14); cb.pack(side="left"); cb.bind("<<ComboboxSelected>>",lambda e:self.render_report())
        self.note(f,"Normalize downloaded reports to template fields. Import replaces previous snapshot. Currency totals remain separate.")
        self.at=self.table(f,("currency","group","units","royalties","expenses","net"))
        self.report=self.store.setting("royalty_snapshot",[]); self.render_report()
        row=ttk.LabelFrame(f,text="Royalty estimate — enter current marketplace printing cost and rate"); row.pack(fill="x")
        self.price=tk.StringVar(value="9.99"); self.cost=tk.StringVar(value="3.00"); self.rate=tk.StringVar(value="0.60")
        for label,var in [("List price",self.price),("Print cost",self.cost),("Rate",self.rate)]:
            ttk.Label(row,text=label).pack(side="left",padx=3); ttk.Entry(row,textvariable=var,width=10).pack(side="left")
        self.est=ttk.Label(row,text=""); self.button(row,"Calculate",lambda:self.est.configure(text=f"Royalty: {royalty(self.price.get(),self.cost.get(),self.rate.get())}")); self.est.pack(side="left")
        self.button(self.bar(f),"Official print costs",lambda:webbrowser.open("https://kdp.amazon.com/en_US/help/topic/G201834340"))
    def import_report(self):
        p=filedialog.askopenfilename(filetypes=[("Reports","*.csv *.xlsx")])
        if p:
            rows=read_report(p); self.store.save_setting("royalty_snapshot",rows); self.report=rows; self.render_report()
    def render_report(self):
        self.clear(self.at)
        for r in totals(self.report,self.group.get()):self.at.insert("","end",values=r)

if __name__=="__main__":
    App().mainloop()

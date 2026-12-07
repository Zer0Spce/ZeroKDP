"""Preflight and execute independent, user-authored production plans."""
import json
from pathlib import Path
from .books import prepare,generate
from .research import reference

def load_plan(path):
    path=Path(path)
    if path.stat().st_size>2_000_000: raise ValueError("Plan is too large.")
    document=json.loads(path.read_text(encoding="utf-8-sig"))
    if not isinstance(document,dict) or document.get("version")!=1 or not isinstance(document.get("books"),list):
        raise ValueError("Expected version 1 production plan with books list.")
    books=document["books"]
    if not 1<=len(books)<=20: raise ValueError("A plan may contain 1–20 independently prepared books.")
    prepared=[]; titles=set()
    for index,raw in enumerate(books,1):
        if not isinstance(raw,dict): raise ValueError(f"Book {index} is not an object.")
        try:
            raw=dict(raw)
            if "seed" not in raw: raise ValueError("An explicit seed is required for reproducible production.")
            if raw.get("reference"): raw["reference"]=reference(raw["reference"])[2]
            if raw.get("images"):
                raw["images"]=[str((path.parent/str(p)).resolve()) for p in raw["images"]]
            spec=prepare(raw)
            title=(spec["title"].casefold(),spec["author"].casefold())
            if title in titles: raise ValueError("Duplicate book title and author in plan.")
            titles.add(title); prepared.append(spec)
        except (ValueError,TypeError,KeyError) as e: raise ValueError(f"Book {index}: {e}") from e
    return prepared

def execute_plan(books,output,store,progress=lambda s:None):
    completed=[]; skipped=[]
    for i,spec in enumerate(books,1):
        existing=next((row for row in store.list() if row["title"].casefold()==spec["title"].casefold()),None)
        if existing:
            skipped.append(spec["title"]); continue
        try:
            folder,m=generate(spec,output,lambda s:progress(f"Book {i}/{len(books)}: {s}"))
            store.add(folder); completed.append(str(folder))
        except Exception as e:
            return {"completed":completed,"skipped":skipped,"error":f"{spec['title']}: {e}"}
    return {"completed":completed,"skipped":skipped,"error":None}

def example():
    return {"version":1,"books":[
        {"title":"Example Forest Word Search","author":"Replace with your pen name","niche":"Forest","kind":"Word search","trim":"8.5 x 11","count":20,"seed":231,
         "words":"forest river mountain ocean valley waterfall canyon meadow woodland shore island sunset sunrise glacier desert prairie lake stream nature trail summit ridge moss fern cedar maple oak pine willow birch spruce stone pebble cloud thunder rain snow frost breeze mist".split(),
         "ai":{"text":"no","images":"no","translations":"no"}},
        {"title":"Example Sudoku Collection","author":"Replace with your pen name","niche":"Sudoku","kind":"Sudoku","trim":"8.5 x 11","count":30,"seed":232,
         "ai":{"text":"no","images":"no","translations":"no"}}
    ]}

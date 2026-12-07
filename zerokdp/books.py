"""Paperback production: embedded fonts, no-bleed interiors and full-wrap covers."""
import hashlib, json, re, shutil, tempfile, uuid
from pathlib import Path
from random import Random
from reportlab.pdfgen import canvas
from reportlab.pdfbase import pdfmetrics
from reportlab.pdfbase.ttfonts import TTFont
from reportlab.lib.colors import HexColor, black, white
from reportlab.lib.utils import ImageReader
import reportlab
from PIL import Image
from pypdf import PdfReader
from .puzzles import word_search_from_bank, sudoku, maze

FORMATS={"6 x 9":(432,648),"8.5 x 11":(612,792)}
KINDS=("Word search","Sudoku","Maze activity","Guided journal","Logbook","Coloring book")
FONTDIR=Path(reportlab.__file__).parent/"fonts"
for name,file in [("ZeroSans","Vera.ttf"),("ZeroBold","VeraBd.ttf")]:
    if name not in pdfmetrics.getRegisteredFontNames():
        pdfmetrics.registerFont(TTFont(name,str(FONTDIR/file)))

def digest(path):
    with Path(path).open("rb") as f: return hashlib.file_digest(f,"sha256").hexdigest()

def clean_text(value, label, limit=160):
    value=str(value).strip()
    if not value or len(value)>limit or any(ord(c)<32 or ord(c)>126 for c in value):
        raise ValueError(f"{label}: enter 1–{limit} printable English/ASCII characters.")
    return value

def wrap(value, font, size, width):
    lines=[]; line=""
    for word in value.split():
        if pdfmetrics.stringWidth(word,font,size)>width:
            raise ValueError("A word is too long for the selected layout: "+word[:40])
        next_line=(line+" "+word).strip()
        if pdfmetrics.stringWidth(next_line,font,size)>width:
            lines.append(line); line=word
        else: line=next_line
    if line: lines.append(line)
    return lines

def text(c,value,x,y,width,size=12,font="ZeroSans",max_lines=12,center=False):
    lines=wrap(value,font,size,width)
    if len(lines)>max_lines: raise ValueError("Text exceeds available layout space; shorten it.")
    c.setFont(font,size)
    for line in lines:
        (c.drawCentredString if center else c.drawString)(x,y,line)
        y-=size*1.4
    return y

def make_canvas(path, size, title):
    c=canvas.Canvas(str(path),pagesize=size,pageCompression=1,initialFontName="ZeroSans")
    c.setTitle(title); c.setCreator("ZeroKDP")
    return c

def header(c,w,h,heading,p):
    c.setFillColor(black)
    text(c,heading,36,h-54,w-72,17,"ZeroBold",2)
    c.setFont("ZeroSans",10); c.drawCentredString(w/2,27,str(p))

def draw_grid(c,grid,w,h,solution_paths=None,sudoku_grid=False):
    n=len(grid); cell=min((w-84)/n,24 if n>9 else 44)
    x=(w-cell*n)/2; y=h-110
    if solution_paths:
        c.setFillColor(HexColor("#d7d7d7"))
        for path in solution_paths.values():
            for r,col in path: c.rect(x+col*cell,y-(r+1)*cell,cell,cell,stroke=0,fill=1)
    c.setStrokeColor(black); c.setFillColor(black)
    for i in range(n+1):
        c.setLineWidth(1.5 if sudoku_grid and i%3==0 else 0.35)
        c.line(x+i*cell,y,x+i*cell,y-n*cell)
        c.line(x,y-i*cell,x+n*cell,y-i*cell)
    c.setFont("ZeroSans",min(17,cell*.62))
    for r,row in enumerate(grid):
        for col,value in enumerate(row):
            if value: c.drawCentredString(x+(col+.5)*cell,y-(r+.70)*cell,str(value))
    return y-n*cell-24

def draw_maze(c,passages,path,w,h,n=14,answer=False):
    cell=min((w-90)/n,(h-180)/n); x=(w-n*cell)/2; y=h-110
    c.setLineWidth(1.1); c.setStrokeColor(black)
    for r in range(n):
        for col in range(n):
            left=x+col*cell; top=y-r*cell
            if r==0 and col!=0: c.line(left,top,left+cell,top)
            if col==0: c.line(left,top,left,top-cell)
            if (r==n-1 and col!=n-1) or (r<n-1 and frozenset(((r,col),(r+1,col))) not in passages):
                c.line(left,top-cell,left+cell,top-cell)
            if col==n-1 or frozenset(((r,col),(r,col+1))) not in passages:
                c.line(left+cell,top,left+cell,top-cell)
    c.setFont("ZeroBold",11); c.drawString(x,y+10,"START"); c.drawRightString(x+n*cell,y-n*cell-18,"FINISH")
    if answer:
        c.setStrokeColor(HexColor("#777777")); c.setLineWidth(2)
        points=[(x+(col+.5)*cell,y-(r+.5)*cell) for r,col in path]
        p=c.beginPath(); p.moveTo(*points[0])
        for point in points[1:]: p.lineTo(*point)
        c.drawPath(p)

def cover_dimensions(trim,pages):
    w,h=FORMATS[trim]; spine=pages*.002252*72
    return 2*w+spine+18,h+18

COVER_STYLES={
    "Ocean":("#16364a","#24566a","#d2ba80"),
    "Forest":("#123e35","#235b48","#e3c879"),
    "Midnight":("#161d32","#333c58","#b8d4f2"),
    "Terracotta":("#542a25","#8d4636","#f6d2a1"),
    "Plum":("#35233f","#60436b","#e6c9ee"),
}

def fit_text(c,value,x,y,width,height,start,font="ZeroBold",center=True,min_size=12):
    for size in range(start,min_size-1,-1):
        try:lines=wrap(value,font,size,width)
        except ValueError:continue
        if len(lines)*size*1.4<=height:
            return text(c,value,x,y,width,size,font,len(lines),center)
    raise ValueError("Text cannot fit the available cover area; shorten it.")

def write_cover(path, spec, pages):
    w,h=FORMATS[spec["trim"]]; cw,ch=cover_dimensions(spec["trim"],pages)
    c=make_canvas(path,(cw,ch),spec["title"])
    front=cw-9-w; mid=front+w/2
    bg,panel,accent=map(HexColor,COVER_STYLES[spec.get("cover_style","Ocean")])
    c.setFillColor(bg); c.rect(0,0,cw,ch,stroke=0,fill=1)
    c.setFillColor(panel); c.rect(front+18,27,w-36,h-36,stroke=0,fill=1)
    c.setFillColor(white)
    # Separate typographic zones keep artwork and author clear of the title.
    end=fit_text(c,spec["title"],mid,ch-104,w-100,h*.29,38 if w>500 else 32)
    fit_text(c,spec["kind"].upper(),mid,end-15,w-100,45,16)
    c.setStrokeColor(accent); c.setLineWidth(3)
    c.line(front+60,h*.47,front+w-60,h*.47)
    if spec.get("cover_image"):
        with Image.open(spec["cover_image"]) as src:
            from PIL import ImageOps
            rgba=src.convert("RGBA"); base=Image.new("RGBA",rgba.size,(255,255,255,255))
            im=Image.alpha_composite(base,rgba).convert("RGB")
            maxw,maxh=w-106,h*.28
            scale=min(maxw/im.width,maxh/im.height)
            if 72/scale<300:raise ValueError("Cover art must have at least 300 DPI at placed size.")
            iw,ih=im.width*scale,im.height*scale
            c.drawImage(ImageReader(im),mid-iw/2,h*.19+(maxh-ih)/2,iw,ih)
    else:
        c.setStrokeColor(accent); c.setLineWidth(1.8)
        # Original vector motif based on book type, not competitor artwork.
        kind=spec["kind"]; cx=mid; cy=h*.32; step=min(w*.065,h*.045)
        if kind in ("Word search","Sudoku"):
            for i in range(5):
                for j in range(5):
                    x=cx+(j-2.5)*step;y=cy+(i-2.5)*step
                    c.roundRect(x+2,y+2,step-4,step-4,2,stroke=1,fill=0)
            c.setFont("ZeroBold",int(step*.5));c.setFillColor(white)
            c.drawCentredString(cx,cy-step*.2,"A" if kind=="Word search" else "9")
        elif kind=="Maze activity":
            for i in range(4):
                r=(i+1)*step*.55
                c.arc(cx-r,cy-r,cx+r,cy+r,30+i*45,285)
        else:
            for i in range(4):
                c.ellipse(cx-step*2+i*step*.3,cy-step,cx+step*2-i*step*.3,cy+step)
    c.setFillColor(white)
    fit_text(c,spec["author"],mid,80,w-100,42,16,"ZeroSans")
    # Back panel; barcode is reserved in the bottom-right of the back cover.
    c.setFillColor(accent);c.setFont("ZeroBold",14);c.drawString(40,ch-70,"ABOUT THIS BOOK")
    c.setFillColor(white)
    fit_text(c,spec["description"],40,ch-100,w-80,ch-250,14,"ZeroSans",False,10)
    c.setFillColor(white); c.rect(9+w-36-144,36,144,86.4,stroke=0,fill=1)
    c.showPage(); c.save()

def prepare(raw):
    spec=dict(raw)
    for key,label,limit in [("title","Title",100),("author","Author",70),("niche","Niche",80)]:
        spec[key]=clean_text(spec.get(key,""),label,limit)
    if spec.get("kind") not in KINDS or spec.get("trim") not in FORMATS:
        raise ValueError("Select a supported type and trim.")
    spec["cover_style"]=spec.get("cover_style","Ocean")
    if spec["cover_style"] not in COVER_STYLES:raise ValueError("Choose a supported cover style.")
    if spec.get("cover_image"):
        spec["cover_image"]=str(Path(spec["cover_image"]).resolve())
        if Path(spec["cover_image"]).suffix.lower() not in (".png",".jpg",".jpeg") or not Path(spec["cover_image"]).is_file():raise ValueError("Choose an existing PNG or JPEG cover illustration.")
    count=int(spec["count"]); kind=spec["kind"]
    minimum,maximum=(22,148) if kind in ("Guided journal","Logbook") else (11,74)
    if not minimum<=count<=maximum: raise ValueError(f"{kind}: choose {minimum}–{maximum} content pages/puzzles.")
    if kind in ("Guided journal","Logbook") and count%2: raise ValueError("Journal/logbook count must be even.")
    spec["count"]=count; spec["seed"]=int(spec.get("seed",0))
    if not 0<=spec["seed"]<2**64: raise ValueError("Seed must be a nonnegative 64-bit number.")
    spec["low_content"]=kind=="Logbook" or (kind=="Guided journal" and len(set(spec.get("prompts",[])))<count)
    ai=spec.get("ai",{})
    if not all(ai.get(k) in ("yes","no") for k in ("text","images","translations")):
        raise ValueError("Select AI disclosure for text, images and translations.")
    spec["ai"]={k:ai[k] for k in ("text","images","translations")}
    if kind=="Word search":
        words=list(dict.fromkeys(w.strip().upper() for w in spec.get("words",[]) if w.strip()))
        if len(words)<20 or any(not w.isascii() or not w.isalpha() or not 3<=len(w)<=15 for w in words):
            raise ValueError("Provide at least 20 distinct words, 3–15 letters A–Z each.")
        spec["words"]=words
    if kind=="Guided journal":
        prompts=[clean_text(p,"Prompt",150) for p in spec.get("prompts",[]) if p.strip()]
        if not prompts: raise ValueError("Supply original journal prompts.")
        spec["prompts"]=prompts
    if kind=="Logbook":
        fields=[clean_text(p,"Logbook field",45) for p in spec.get("prompts",[]) if p.strip()]
        if not 2<=len(fields)<=8: raise ValueError("Supply 2–8 original logbook fields.")
        spec["prompts"]=fields
    if kind=="Coloring book":
        paths=[str(Path(p).resolve()) for p in spec.get("images",[])]
        if len(paths)!=count or len(set(paths))!=count: raise ValueError("Choose one distinct image per coloring page.")
        spec["images"]=paths
    detail={"Word search":f"{count} word search puzzles and answer grids.",
            "Sudoku":f"{count} nine-by-nine Sudoku puzzles with solutions.",
            "Maze activity":f"{count} maze puzzles with solution paths.",
            "Guided journal":f"{count} guided writing pages.",
            "Logbook":f"{count} structured record pages.",
            "Coloring book":f"{count} coloring illustrations, each followed by a blank reverse."}[kind]
    spec["description"]=clean_text(spec.get("description") or f"Explore {spec['niche']} with this {kind.lower()}. {detail}", "Description",460)
    keyword_candidates=[spec["niche"],kind.lower(),f"{spec['niche']} {kind.lower()}",
                        "paperback activities" if kind not in ("Guided journal","Logbook") else "personal writing",
                        "puzzles with answers" if kind in ("Word search","Sudoku","Maze activity") else "printed pages",
                        "black and white interior", "leisure activity" if kind not in ("Guided journal","Logbook") else "written records"]
    custom=spec.get("keywords")
    if custom:
        if not isinstance(custom,list) or not 1<=len(custom)<=7:raise ValueError("Enter 1–7 keywords.")
        keywords=[clean_text(k,"Keyword",50) for k in custom]
        if len({k.casefold() for k in keywords})!=len(keywords):raise ValueError("Keywords must be distinct.")
        spec["keywords"]=keywords
    else:spec["keywords"]=list(dict.fromkeys(k[:50].strip() for k in keyword_candidates))
    return spec

def generate(raw, output, progress=lambda s:None):
    spec=prepare(raw); w,h=FORMATS[spec["trim"]]; count=spec["count"]; kind=spec["kind"]
    output=Path(output); output.mkdir(parents=True,exist_ok=True)
    staging=Path(tempfile.mkdtemp(prefix=".zerokdp-",dir=output))
    rng=Random(spec["seed"])
    puzzles=[]; signatures=set()
    try:
        c=make_canvas(staging/"interior.pdf",(w,h),spec["title"])
        c.setFillColor(black)
        text(c,spec["title"],w/2,h-130,w-100,28,"ZeroBold",5,True)
        text(c,spec["author"],w/2,105,w-100,14,"ZeroSans",2,True)
        c.showPage()
        header(c,w,h,"How to use this book",2)
        instructions={"Word search":"Find each listed word in the grid. Words can run horizontally, vertically or diagonally in either direction. Answers follow the puzzles.",
        "Sudoku":"Fill every row, column and three-by-three box with digits 1 through 9, without repeats. Solutions follow the puzzles.",
        "Maze activity":"Draw a route from START to FINISH without crossing walls. Solutions follow the mazes.",
        "Guided journal":"Use each prompt to reflect and write in the spaces provided.",
        "Logbook":"Complete the labeled fields whenever you want to record an entry.",
        "Coloring book":"Color the illustrations. Place a spare sheet behind the current page to protect the next illustration."}
        text(c,instructions[kind],36,h-110,w-72,14); c.showPage()
        image_signatures=set()
        for i in range(count):
            progress(f"Creating page {i+1} of {count}")
            p=3+i if kind!="Coloring book" else 3+i*2
            if kind in ("Word search","Sudoku","Maze activity"):
                for attempt in range(30):
                    if kind=="Word search":
                        grid,ans=word_search_from_bank(spec["words"],rng)
                        signature=tuple(tuple(row) for row in grid)
                    elif kind=="Sudoku":
                        grid,ans=sudoku(rng); signature=tuple(tuple(row) for row in grid)
                    else:
                        grid,ans=maze(rng); signature=frozenset(grid)
                    if signature not in signatures: signatures.add(signature); break
                else: raise ValueError("Unable to produce distinct puzzles.")
                puzzles.append((grid,ans)); header(c,w,h,f"Puzzle {i+1}",p)
                if kind=="Word search":
                    y=draw_grid(c,grid,w,h); text(c,"   ".join(sorted(ans)),36,y,w-72,13,max_lines=5)
                elif kind=="Sudoku": draw_grid(c,grid,w,h,sudoku_grid=True)
                else: draw_maze(c,grid,ans,w,h)
                c.showPage()
            elif kind=="Coloring book":
                path=Path(spec["images"][i])
                if path.suffix.lower() not in (".png",".jpg",".jpeg"): raise ValueError("Coloring images must be PNG or JPEG.")
                with Image.open(path) as im:
                    rgba=im.convert("RGBA")
                    background=Image.new("RGBA",rgba.size,(255,255,255,255))
                    im=Image.alpha_composite(background,rgba).convert("L")
                    scale=min((w-84)/im.width,(h-92)/im.height)
                    if 72/scale<300: raise ValueError(f"Coloring image {path.name} is below 300 DPI at its placed size.")
                    sig=hashlib.sha256(im.resize((128,128)).tobytes()).hexdigest()
                    if sig in image_signatures: raise ValueError("Duplicate coloring artwork.")
                    image_signatures.add(sig)
                    iw,ih=im.width*scale,im.height*scale
                    c.drawImage(ImageReader(im),(w-iw)/2,(h-ih)/2,iw,ih)
                c.showPage(); c.showPage()
            else:
                header(c,w,h,f"Entry {i+1}",p)
                if kind=="Guided journal":
                    y=text(c,spec["prompts"][i%len(spec["prompts"])],36,h-105,w-72,14,max_lines=4)-12
                    c.setLineWidth(.45)
                    while y>55: c.line(36,y,w-36,y); y-=26
                else:
                    y=h-110
                    spacing=min(58,(h-165)/len(spec["prompts"]))
                    for field in spec["prompts"]:
                        text(c,field,36,y,w-72,12,"ZeroBold",2)
                        c.line(36,y-27,w-36,y-27); y-=spacing
                c.showPage()
        for i,(grid,ans) in enumerate(puzzles):
            header(c,w,h,f"Solution {i+1}",3+count+i)
            if kind=="Word search": draw_grid(c,grid,w,h,solution_paths=ans)
            elif kind=="Sudoku": draw_grid(c,ans,w,h,sudoku_grid=True)
            else: draw_maze(c,grid,ans,w,h,answer=True)
            c.showPage()
        c.save()
        pages=len(PdfReader(staging/"interior.pdf").pages)
        write_cover(staging/"cover.pdf",spec,pages)
        metadata={k:spec[k] for k in ("title","author","niche","kind","trim","count","seed","description","keywords","ai","low_content","cover_style")}
        metadata.update(pages=pages,format="paperback",ink="black and white",paper="white",bleed="no bleed",language="English",
                        source_reference=spec.get("reference",""),files={p:digest(staging/p) for p in ("interior.pdf","cover.pdf")})
        fingerprint={k:spec[k] for k in ("kind","count","trim")}
        if kind in ("Word search","Sudoku","Maze activity"):
            fingerprint["seed"]=spec["seed"]
        if kind=="Word search": fingerprint["words"]=spec["words"]
        if kind in ("Guided journal","Logbook"): fingerprint["prompts"]=spec["prompts"]
        if kind=="Coloring book": fingerprint["images"]=sorted(image_signatures)
        metadata["production_fingerprint"]=hashlib.sha256(json.dumps(fingerprint,sort_keys=True).encode()).hexdigest()
        (staging/"listing.json").write_text(json.dumps(metadata,indent=2),encoding="utf-8")
        validate_package(staging)
        destination=output/(re.sub(r"[^a-zA-Z0-9]+","-",spec["title"]).strip("-")[:60]+"-"+uuid.uuid4().hex[:10])
        staging.rename(destination)
        return destination,metadata
    except BaseException:
        shutil.rmtree(staging,ignore_errors=True); raise

def validate_package(folder):
    folder=Path(folder)
    m=json.loads((folder/"listing.json").read_text(encoding="utf-8"))
    if m.get("trim") not in FORMATS:raise ValueError("Invalid trim.")
    w,h=FORMATS[m["trim"]]; pages=m["pages"]
    if type(pages)!=int or not 24<=pages<=150 or pages%2: raise ValueError("Expected 24–150 even interior pages.")
    for file,expected,count in [("interior.pdf",(w,h),pages),("cover.pdf",cover_dimensions(m["trim"],pages),1)]:
        if digest(folder/file)!=m["files"][file]: raise ValueError("File changed: "+file)
        reader=PdfReader(folder/file)
        if reader.is_encrypted or len(reader.pages)!=count: raise ValueError("Invalid PDF page count or encryption.")
        for page in reader.pages:
            for box in (page.mediabox,page.cropbox):
                if abs(float(box.width)-expected[0])>.03 or abs(float(box.height)-expected[1])>.03 or abs(float(box.left))>.03 or abs(float(box.bottom))>.03:
                    raise ValueError("Incorrect PDF page boxes: "+file)
            if int(page.get("/Rotate",0))%360 or page.get("/Annots"):
                raise ValueError("Unexpected rotation or annotations: "+file)
            resources=page.get("/Resources")
            if resources:
                fonts=resources.get_object().get("/Font")
                if fonts:
                    for item in fonts.get_object().values():
                        font=item.get_object()
                        descriptor=font.get("/FontDescriptor")
                        if font.get("/Subtype")=="/Type0":
                            for descendant in font.get("/DescendantFonts",[]):
                                d=descendant.get_object().get("/FontDescriptor")
                                if not d or not any(k in d.get_object() for k in ("/FontFile","/FontFile2","/FontFile3")):
                                    raise ValueError("Unembedded descendant font: "+file)
                        elif not descriptor or not any(k in descriptor.get_object() for k in ("/FontFile","/FontFile2","/FontFile3")):
                            raise ValueError("Unembedded font: "+file)
    clean_text(m.get("title",""),"Title",100);clean_text(m.get("author",""),"Author",70)
    keywords=m.get("keywords")
    if not isinstance(keywords,list) or not 1<=len(keywords)<=7 or len({k.casefold() for k in keywords})!=len(keywords):
        raise ValueError("Invalid keywords.")
    for keyword in keywords:clean_text(keyword,"Keyword",50)
    if not isinstance(m.get("ai"),dict) or not all(m["ai"].get(k) in ("yes","no") for k in ("text","images","translations")):
        raise ValueError("Invalid AI disclosures.")
    return m

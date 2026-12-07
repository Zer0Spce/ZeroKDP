"""One-click original book ideas and paperback production, without market-data services."""
import hashlib,json,secrets,shutil
from pathlib import Path
from random import Random
from .books import generate,prepare,COVER_STYLES,validate_package,clean_text
from .ai import suggest
from PIL import Image,ImageDraw

# Curated vocabulary is authored for this app, not scraped from listings.
BANKS={
"Gardening":"garden compost seedling mulch watering planter soil trowel spade greenhouse harvest pruning basil thyme rosemary mint parsley sage lavender marigold sunflower tulip daisy rose fern ivy moss clover meadow orchard blossom pollen petal root stem leaf berry pea bean carrot radish tomato pepper cucumber lettuce pumpkin squash zucchini onion garlic",
"Ocean":"ocean coral reef tide wave shore beach shell sand kelp seaweed dolphin whale shark turtle seal squid octopus starfish seahorse jellyfish crab lobster shrimp oyster clam mussel anchor sail harbor island lagoon current coast ripple foam storm seabird pelican gull albatross reef fish marina snorkel diver voyage",
"Camping":"camping tent campsite lantern compass backpack hiking trail forest meadow mountain valley canyon river lake stream waterfall campfire firewood kindling hammock sleeping shelter cabin picnic binoculars map ridge summit pine spruce cedar birch oak moss fern wildlife deer rabbit owl eagle trout paddle canoe kayak rope boots jacket",
"Birdwatching":"sparrow robin finch eagle hawk falcon owl heron crane stork swan duck goose pelican gull puffin tern parrot macaw cockatoo toucan kingfisher woodpecker hummingbird swallow wren lark thrush starling magpie raven crow jay dove pigeon oriole warbler nuthatch feather nest perch wings beak talon migration habitat",
"Space":"planet comet meteor asteroid orbit galaxy nebula star moon sun eclipse telescope rocket satellite astronaut cosmos universe gravity lunar solar crater launch capsule station rover probe cluster vacuum constellation pulsar quasar spectrum photon horizon mars venus mercury jupiter saturn neptune uranus pluto europa titan asteroid dust",
"Cooking":"recipe kitchen whisk spatula ladle skillet saucepan griddle oven mixer blender grater colander apron timer measuring simmer saute roast bake grill steam broil poach knead dough batter pastry muffin bread biscuit pancake waffle pasta noodle sauce soup stew salad herb spice pepper cinnamon nutmeg ginger garlic onion",
"Fishing":"angler fishing tackle hook line lure reel rod bait float sinker swivel leader net boat kayak river lake pond stream creek shore bank dock pier cast catch trout salmon bass carp perch pike catfish walleye crappie bluegill sturgeon snapper mackerel tuna marlin grouper tide current depth knot",
"Travel":"travel journey voyage ticket passport luggage suitcase backpack airport airplane railway station train ferry harbor hotel hostel cabin itinerary map compass route bridge tunnel highway village town city museum gallery monument castle palace temple plaza market garden beach island mountain valley waterfall trail scenery landmark postcard souvenir",
"Forest":"forest river mountain ocean valley waterfall canyon meadow woodland shore island sunset sunrise glacier desert prairie lake stream nature trail summit ridge moss fern cedar maple oak pine willow birch spruce stone pebble cloud thunder rain snow frost breeze mist acorn mushroom squirrel deer fox owl rabbit hawk",
"Music":"music melody harmony rhythm tempo beat note chord scale octave interval chorus verse bridge refrain concert recital rehearsal orchestra ensemble quartet trio solo duet piano violin viola cello flute clarinet oboe trumpet trombone tuba saxophone guitar bass drums cymbal marimba harp organ keyboard conductor composer singer lyric",
"Fitness":"fitness exercise workout warmup cooldown stretch balance posture mobility strength endurance stamina squat lunge plank pushup pullup crunch burpee sprint jog walk cycle swim row yoga pilates dumbbell barbell kettlebell treadmill workout recovery hydration protein rest routine goal progress steps distance pace rhythm breath interval resistance",
"Weather":"weather sunshine cloud rain drizzle shower storm thunder lightning wind breeze gust fog mist frost snow sleet hail ice blizzard cyclone tornado hurricane rainbow humidity temperature pressure forecast radar satellite climate season spring summer autumn winter dawn dusk sunrise sunset air atmosphere drought flood monsoon overcast"
}
KINDS=("Word search","Sudoku","Maze activity","Guided journal","Logbook","Coloring book")
DETAIL={
"Word search":("Word Search","Themed word puzzles with verified answer grids."),
"Sudoku":("Sudoku Challenge","Number puzzles with unique solutions."),
"Maze activity":("Maze Adventures","Original mazes with solution paths."),
"Guided journal":("Reflection Journal","Guided reflection pages with writing space."),
"Logbook":("Field Logbook","Structured pages for recording observations."),
"Coloring book":("Geometric Coloring Book","Original geometric line art with repeated shapes and patterns.")
}
def idea_key(idea):
    return hashlib.sha256((idea["title"].strip().casefold()+"|"+idea["kind"]).encode()).hexdigest()

def ideas(niche="",count=12,kind="Any",history=(),recycle=False):
    if not 3<=count<=30:raise ValueError("Choose 3–30 ideas.")
    if kind!="Any" and kind not in KINDS:raise ValueError("Unknown book type.")
    niche=niche.strip()
    if niche:
        canonical=next((k for k in BANKS if k.casefold()==niche.casefold()),None)
        themes=[canonical or clean_text(niche,"Niche",55)]
    else:themes=list(BANKS)
    kinds=KINDS if kind=="Any" else (kind,)
    rng=Random(secrets.randbits(64)); candidates=[]
    for theme in themes:
        for typ in kinds:
            # Offline word-search books require a genuinely topical word bank.
            if typ=="Word search" and theme not in BANKS:continue
            if typ in ("Sudoku","Maze activity","Coloring book") and theme!=themes[0]:continue
            if niche and kind=="Any" and typ in ("Sudoku","Maze activity","Coloring book"):continue
            label,detail=DETAIL[typ]
            for audience,prefix in [("Adults","")]:
                idea_theme={"Sudoku":"Number puzzles","Maze activity":"Maze puzzles","Coloring book":"Geometric patterns"}.get(typ,theme)
                title=f"{prefix}{label}" if typ in ("Sudoku","Maze activity","Coloring book") else f"{prefix}{theme} {label}"
                if len(title)>100:continue
                item={"title":title,"niche":idea_theme,"kind":typ,"audience":audience,"concept":detail,"source":"Offline idea generator"}
                # Avoid age/difficulty claims that the engine cannot substantiate.
                if prefix=="Gentle " and typ in ("Sudoku","Maze activity"):continue
                if recycle or idea_key(item) not in history:candidates.append(item)
    rng.shuffle(candidates)
    # Spread first suggestions across distinct themes/types when possible.
    chosen=[]; used=set()
    for item in candidates:
        key=(item["niche"],item["kind"])
        if key not in used:
            used.add(key);chosen.append(item)
            if len(chosen)==count:return chosen
    for item in candidates:
        if item not in chosen:chosen.append(item)
        if len(chosen)==count:break
    return chosen

def journal_prompts(theme,count):
    angles=("What first drew you to","What did you discover about","What surprised you about","What would you like to learn about",
            "What recent experience connected you with","What is one small goal related to","What challenge have you faced with",
            "What skill would you like to develop in","What memory do you associate with","What advice would you share about",
            "What details have you noticed in","What would you change in your approach to","What inspires your interest in",
            "What question do you still have about","What progress have you made with","What resources help you explore",
            "What did you enjoy most about","What would you tell a newcomer about","What is a meaningful milestone in",
            "What would you like to remember about","What habit could improve your experience of","What would you try next in",
            "What expectation has changed about","What is one thing you appreciate about","What did you find difficult about",
            "What opportunity do you see in","What would you do differently next time with","What is a lesson you learned from",
            "What is your favorite aspect of","What is your next step with","What new perspective have you gained on",
            "What is something you want to document about","What is a useful tip you have discovered for","What small achievement in",
            "What topic would you explore further within","What is one detail you might otherwise forget about")
    return [f"{angles[i%len(angles)]} {theme.lower()}?" for i in range(count)]

def log_fields(theme):
    return {"Fishing":["Date and location","Weather and water conditions","Species and size","Bait or lure","Catch notes"],
            "Gardening":["Date and plant","Location and weather","Watering and feeding","Growth observations","Next steps"],
            "Birdwatching":["Date and location","Species observed","Habitat and behavior","Count and markings","Notes"],
            "Fitness":["Date and activity","Duration and intensity","Sets or distance","Recovery","Progress notes"],
            "Travel":["Date and destination","Places visited","Transport and expenses","Highlights","Notes"]}.get(theme,["Date and location","Activity or subject","Observations","Outcome","Next steps"])

def coloring_pages(theme,count,folder,seed):
    # Original vector-like geometric outlines. No AI, downloads or copied designs.
    import math
    folder=Path(folder);folder.mkdir(parents=True,exist_ok=True)
    rng=Random(seed);files=[]
    for i in range(count):
        im=Image.new("L",(2400,3200),255);d=ImageDraw.Draw(im)
        cx,cy=1200,1600
        sides=5+i%8;phase=rng.random()*math.pi; rings=4+i%4
        for j in range(1,rings+1):
            radius=120+j*126
            pts=[(cx+radius*math.cos(phase+2*math.pi*k/sides),cy+radius*math.sin(phase+2*math.pi*k/sides)) for k in range(sides)]
            d.line(pts+[pts[0]],fill=0,width=10,joint="curve")
            if j>1:
                for k in range(sides):
                    x,y=pts[k];a,b=prev[k]
                    d.line((x,y,a,b),fill=0,width=9)
            prev=pts
        for k in range(sides):
            angle=phase+2*math.pi*k/sides; r=1013
            x,y=cx+r*math.cos(angle),cy+r*math.sin(angle)
            q=53+int(60*rng.random());d.ellipse((x-q,y-q,x+q,y+q),outline=0,width=10)
        d.rounded_rectangle((85,85,2315,3115),radius=73,outline=0,width=10)
        path=folder/f"page-{i+1:03d}.png";im.save(path);files.append(str(path))
    return files

def spec_for_idea(idea,author,seed,ai_config=None,provider=None):
    typ=idea["kind"];theme=clean_text(idea["niche"],"Niche",55)
    if typ not in KINDS:raise ValueError("Unsupported idea type.")
    count=30 if typ in ("Word search","Sudoku","Maze activity","Coloring book") else 36
    spec=dict(title=clean_text(idea["title"],"Title",100),author=clean_text(author,"Author",70),niche=theme,
              kind=typ,trim="8.5 x 11",count=count,seed=seed,cover_style=list(COVER_STYLES)[seed%len(COVER_STYLES)],
              ai={"text":"no","images":"no","translations":"no"})
    if typ=="Word search":
        bank=next((v for k,v in BANKS.items() if k.casefold()==theme.casefold()),"")
        spec["words"]=bank.split()
        if not spec["words"] and not ai_config:raise ValueError("Custom word search niches need AI content settings or a built-in theme.")
    elif typ=="Guided journal":spec["prompts"]=journal_prompts(theme,count)
    elif typ=="Logbook":spec["prompts"]=log_fields(theme)
    if ai_config and typ!="Coloring book":
        data=(provider or suggest)(*ai_config,theme,typ)
        spec["description"]=data["description"];spec["ai"]["text"]="yes"
        if typ=="Word search":spec["words"]=data["words"]
        if typ=="Guided journal":spec["prompts"]=data["prompts"]
        if typ=="Logbook":spec["prompts"]=data["prompts"][:8]
    if typ=="Coloring book":
        spec["description"]=f"A collection of {count} original geometric coloring designs with blank reverse pages. The designs use repeating shapes and patterns."
    return spec

def full_project(idea,author,output,store,progress=lambda s:None,ai_config=None,provider=None):
    title=clean_text(idea["title"],"Title",100)
    if any(r["title"].casefold()==title.casefold() for r in store.list()):raise ValueError("This title already exists in Projects. Choose a different idea.")
    seed=secrets.randbits(64);progress("Preparing original book content")
    spec=spec_for_idea(idea,author,seed,ai_config,provider)
    import tempfile
    output=Path(output);output.mkdir(parents=True,exist_ok=True)
    with tempfile.TemporaryDirectory(prefix="zerokdp-art-") as temp:
        if spec["kind"]=="Coloring book":
            progress("Drawing original geometric coloring pages")
            spec["images"]=coloring_pages(spec["niche"],spec["count"],temp,seed)
        folder,m=generate(spec,output,progress)
    try:
        progress("Validating complete project and adding to history")
        validate_package(folder);ident=store.add(folder)
    except Exception:
        shutil.rmtree(folder,ignore_errors=True);raise
    return {"folder":str(folder),"id":ident,"metadata":m}


def ai_ideas(config,niche,count,kind,history=(),recycle=False,provider=None):
    from .ai import request_json
    if not 3<=count<=30:raise ValueError("Choose 3–30 ideas.")
    if kind!="Any" and kind not in KINDS:raise ValueError("Unknown book type.")
    niche=niche.strip()
    if niche:clean_text(niche,"Niche",55)
    prompt=("Create "+str(count)+" distinct original paperback book concepts. Return only JSON with schema "
            '{"ideas":[{"title":"specific title","niche":"specific theme","kind":"Word search","concept":"accurate short description"}]}. '
            "Use only these exact types: "+", ".join(KINDS)+". Type filter: "+kind+". Theme: "+(niche or "varied subjects")+". "
            "Use printable ASCII. Title max 100 characters, niche max 55, concept max 160. "
            "Do not cite research, bestseller status, estimated sales, brands or copied titles. "
            "Sudoku contains standard number grids, mazes contain standard abstract maze grids and coloring books contain geometric patterns only; do not suggest unsupported themed illustrations or specialized puzzle mechanics. "
            "Use topical original word banks, reflection prompts or logbook fields when relevant.")
    payload=(provider or request_json)(*config,prompt)
    if not isinstance(payload,dict) or not isinstance(payload.get("ideas"),list):raise ValueError("AI returned an invalid ideas response.")
    rows=[];seen=set(history if not recycle else ())
    for item in payload["ideas"]:
        if not isinstance(item,dict):continue
        typ=item.get("kind")
        if typ not in KINDS or (kind!="Any" and typ!=kind):continue
        try:
            if not all(isinstance(item.get(k),str) for k in ("title","niche","concept")):continue
            row=dict(title=clean_text(item["title"],"Title",100),niche=clean_text(item["niche"],"Niche",55),
                     kind=typ,concept=clean_text(item["concept"],"Concept",160),audience="Adults",source="AI ideas")
        except ValueError:continue
        key=idea_key(row)
        if key not in seen:
            seen.add(key);rows.append(row)
        if len(rows)==count:break
    return rows

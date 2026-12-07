import tempfile,unittest,json
from random import Random
from pathlib import Path
from zerokdp.puzzles import word_search,occurrences,sudoku,sudoku_solutions,maze
from zerokdp.books import generate,validate_package
from zerokdp.store import Store
from zerokdp.research import reference,royalty,rank_csv
from zerokdp.analytics import read_report,totals
from datetime import date

WORDS="forest river mountain ocean valley waterfall canyon meadow woodland shore island sunset sunrise glacier desert prairie lake stream nature trail summit ridge moss fern cedar maple oak pine willow birch spruce stone pebble cloud thunder rain snow frost breeze mist".split()
def spec(kind):
    return dict(title="Forest Activity Book",author="Example Author",niche="Forest",kind=kind,trim="6 x 9",count=11,seed=7,words=WORDS,prompts=["Date","Notes"],ai={"text":"no","images":"no","translations":"no"})

class Engines(unittest.TestCase):
    def test_word_search(self):
        grid,paths=word_search([w.upper() for w in WORDS[:10]],Random(7))
        for w,path in paths.items():self.assertEqual(occurrences(grid,w),{min(path,path[::-1])})
    def test_overlapping_word_bank(self):
        from zerokdp.puzzles import sample_word_bank,word_search_from_bank
        from zerokdp.project_flow import BANKS
        bank=BANKS["Gardening"].split()+["seed","flower","rosebud","tomatoes","roots","carrots"]
        for seed in range(6):
            picked=sample_word_bank(bank,Random(seed))
            self.assertEqual(len(picked),10)
            self.assertTrue(all(a not in b and a not in b[::-1] for a in picked for b in picked if a!=b))
            grid,paths=word_search_from_bank(bank,Random(seed))
            self.assertEqual(len(paths),10)
            for word,path in paths.items():self.assertEqual(occurrences(grid,word),{min(path,path[::-1])})
    def test_sudoku(self):
        grid,answer=sudoku(Random(12))
        self.assertEqual(sudoku_solutions(grid),1)
        self.assertEqual(sudoku_solutions(answer),1)
        self.assertEqual(sum(bool(v) for row in grid for v in row),40)
        for r in range(9):
            for c in range(9):
                if grid[r][c]:self.assertEqual(grid[r][c],answer[r][c])
    def test_maze(self):
        passages,path=maze(Random(5),14)
        self.assertEqual(len(passages),195)
        self.assertEqual(path[0],(0,0));self.assertEqual(path[-1],(13,13))
        self.assertTrue(all(frozenset((a,b)) in passages for a,b in zip(path,path[1:])))
    def test_research(self):
        self.assertEqual(reference("https://www.amazon.co.uk/dp/B012345678?tag=abc")[2],"https://www.amazon.co.uk/dp/B012345678")
        with self.assertRaises(ValueError):reference("https://amazon.com.evil.test/dp/B012345678")
        self.assertEqual(str(royalty("9.99","3","0.6")),"2.99")
        with tempfile.TemporaryDirectory() as d:
            p=Path(d)/"research.csv";p.write_text("url,niche,bsr,reviews,observed,price,currency\nhttps://www.amazon.com/dp/B012345678,Forest,1000,10,"+date.today().isoformat()+",9.99,USD\n")
            self.assertEqual(len(rank_csv(p)),1)
    def test_analytics(self):
        with tempfile.TemporaryDirectory() as d:
            p=Path(d)/"report.csv";p.write_text("date,title,marketplace,currency,units,royalties,expenses\n2026-01-01,A,US,USD,2,6,1\n2026-01-01,A,UK,GBP,1,3,0\n")
            self.assertEqual(len(totals(read_report(p))),2)
            self.assertIn(("USD","USD",2,"6","1","5"),totals(read_report(p)))

class Production(unittest.TestCase):
    def test_all_generators(self):
        from PIL import Image,ImageDraw
        with tempfile.TemporaryDirectory() as d:
            for kind in ("Word search","Sudoku","Maze activity","Guided journal","Logbook","Coloring book"):
                raw=spec(kind)
                if kind in ("Guided journal","Logbook"):raw["count"]=22
                if kind=="Coloring book":
                    raw["images"]=[]
                    for i in range(11):
                        p=Path(d)/f"art{i}.png"
                        im=Image.new("L",(1600,2200),255)
                        ImageDraw.Draw(im).rectangle((100+i*70,100,600+i*70,1300),outline=0,width=15)
                        im.save(p);raw["images"].append(str(p))
                folder,m=generate(raw,d)
                self.assertEqual(m["pages"],24)
                self.assertEqual(validate_package(folder)["title"],raw["title"])
    def test_queue(self):
        with tempfile.TemporaryDirectory() as d:
            folder,m=generate(spec("Maze activity"),d);store=Store(Path(d)/"db.sqlite3")
            i=store.add(folder)
            with self.assertRaises(ValueError):store.ready(i)
            store.approve(i);self.assertEqual(store.ready(i),folder.resolve())
            p=folder/"listing.json";m["description"]="Changed";p.write_text(json.dumps(m))
            with self.assertRaises(ValueError):store.ready(i)
            store.approve(i);store.submitted(i)
            with self.assertRaises(ValueError):store.submitted(i)
            with self.assertRaises(ValueError):store.add(folder)
            with (folder/"cover.pdf").open("ab") as f:f.write(b"changed")
            with self.assertRaises(ValueError):validate_package(folder)
    def test_validation(self):
        with tempfile.TemporaryDirectory() as d:
            raw=spec("Word search");raw["count"]=1
            with self.assertRaises(ValueError):generate(raw,d)
            raw=spec("Word search");raw["ai"]["text"]="select"
            with self.assertRaises(ValueError):generate(raw,d)

class AutomationAndReports(unittest.TestCase):
    def test_plan_resume(self):
        from zerokdp.automation import load_plan,execute_plan
        with tempfile.TemporaryDirectory() as d:
            p=Path(d)/"plan.json"; p.write_text(json.dumps({"version":1,"books":[spec("Maze activity")]}))
            jobs=load_plan(p); store=Store(Path(d)/"queue.db")
            result=execute_plan(jobs,d,store)
            self.assertIsNone(result["error"]); self.assertEqual(len(result["completed"]),1)
            result=execute_plan(jobs,d,store)
            self.assertEqual(len(result["skipped"]),1)
            self.assertEqual(len(store.list()),1)
    def test_royalty_workbook(self):
        from openpyxl import Workbook
        from zerokdp.analytics import read_kdp_paperback
        with tempfile.TemporaryDirectory() as d:
            p=Path(d)/"report.xlsx"; w=Workbook(); w.active.title="Total Earnings"
            ws=w.create_sheet("Paperback Royalty")
            ws.append(["Title","Marketplace","Currency","Net Units Sold","Royalty"])
            ws.append(["Book A","Amazon.com","USD",3,9])
            ws.append(["Total",None,"USD",3,9]); w.save(p); w.close()
            rows=read_kdp_paperback(p,"2026-11")
            self.assertEqual(len(rows),1)
            self.assertEqual(totals(rows),[("USD","USD",3,"9","0","9")])
    def test_weekly_counts(self):
        from datetime import datetime,timezone
        with tempfile.TemporaryDirectory() as d:
            f,m=generate(spec("Maze activity"),d); store=Store(Path(d)/"queue.db")
            i=store.add(f); store.approve(i); store.record_draft(i); store.record_draft(i)
            store.submitted(i)
            drafts,submissions,reset=store.weekly_counts()
            self.assertEqual((drafts,submissions),(1,1));self.assertEqual(reset.weekday(),6)
            self.assertEqual(reset.hour,0)

class LocalArtwork(unittest.TestCase):
    def test_workflow_validation(self):
        from zerokdp.comfy import render_workflow,base_url
        t={"1":{"class_type":"Text","inputs":{"text":"{{PROMPT}}","seed":"{{SEED}}"}}}
        self.assertEqual(render_workflow(t,"Original art",123)["1"]["inputs"],{"text":"Original art","seed":123})
        with self.assertRaises(ValueError):base_url("https://example.com")
        with self.assertRaises(ValueError):render_workflow({},"x",2)
    def test_mock_comfy(self):
        import io,threading
        from http.server import ThreadingHTTPServer,BaseHTTPRequestHandler
        from PIL import Image
        from zerokdp.comfy import generate_images
        buffer=io.BytesIO();Image.new("RGB",(160,220),"white").save(buffer,"PNG");raw=buffer.getvalue()
        class Handler(BaseHTTPRequestHandler):
            def send(self,value):
                data=value if isinstance(value,bytes) else json.dumps(value).encode()
                self.send_response(200);self.send_header("Content-Length",str(len(data)));self.end_headers();self.wfile.write(data)
            def do_POST(self):
                self.rfile.read(int(self.headers["Content-Length"]));self.send({"prompt_id":"test"})
            def do_GET(self):
                if self.path.startswith("/history/"):self.send({"test":{"outputs":{"2":{"images":[{"filename":"art.png","subfolder":"","type":"output"}]}}}})
                else:self.send(raw)
            def log_message(self,*args):pass
        server=ThreadingHTTPServer(("127.0.0.1",0),Handler)
        thread=threading.Thread(target=server.serve_forever,daemon=True);thread.start()
        try:
            with tempfile.TemporaryDirectory() as d:
                t={"1":{"class_type":"Text","inputs":{"text":"{{PROMPT}}","seed":"{{SEED}}"}},"2":{"class_type":"SaveImage","inputs":{}}}
                files=generate_images(f"http://127.0.0.1:{server.server_port}",t,["Original art"],"2",Path(d)/"art")
                self.assertEqual(len(files),1);self.assertTrue(Path(files[0]).exists())
        finally:
            server.shutdown();server.server_close();thread.join(5)

class RoyaltyLedger(unittest.TestCase):
    def test_month_replace_and_filter(self):
        from zerokdp.ledger import merge_months,filter_months,export_summary
        from zerokdp.analytics import totals
        import csv
        def row(month,royalties,title="A",currency="USD"):
            return dict(date=month+"-01",title=title,marketplace="US",currency=currency,units=1,royalties=royalties,expenses="1")
        old=merge_months([], [row("2026-10","5"),row("2026-11","7")])
        new=merge_months(old,[row("2026-11","9"),row("2026-11","3",currency="GBP")])
        self.assertEqual(len(new),3)
        self.assertEqual(len(merge_months(new,[row("2026-11","9"),row("2026-11","3",currency="GBP")])),3)
        self.assertIn(("USD","USD",2,"14","2","12"),totals(new))
        self.assertEqual(len(filter_months(new,"2026-11","2026-11")),2)
        with self.assertRaises(ValueError):filter_months(new,"2026-13","")
        with self.assertRaises(ValueError):filter_months(new,"2026-11","2026-10")
        with tempfile.TemporaryDirectory() as d:
            p=Path(d)/"summary.csv"
            export_summary(p,[row("2026-11","9",title="=1+1")],"title")
            with p.open(encoding="utf-8-sig",newline="") as f:
                lines=list(csv.reader(f))
            self.assertEqual(lines[1][1],"'=1+1")
            self.assertEqual(lines[1][-1],"8")

class V5Production(unittest.TestCase):
    def test_cover_styles(self):
        from zerokdp.books import COVER_STYLES,validate_package
        from PIL import Image
        with tempfile.TemporaryDirectory() as d:
            image=Path(d)/"cover.png";Image.new("RGB",(1800,1800),"green").save(image)
            for style in COVER_STYLES:
                raw=spec("Maze activity");raw.update(cover_style=style,cover_image=str(image),keywords=["maze puzzles","forest activities"])
                folder,m=generate(raw,d)
                self.assertEqual(m["cover_style"],style)
                self.assertEqual(validate_package(folder)["keywords"],raw["keywords"])
            raw=spec("Maze activity");raw["cover_style"]="invalid"
            with self.assertRaises(ValueError):generate(raw,d)
    def test_ai_plan(self):
        from zerokdp.automation import build_ai_plan,load_plan,execute_plan
        def provider(endpoint,model,key,niche,kind):
            return {"title":niche+" Puzzles","description":"Original puzzles for leisure.","words":WORDS,"prompts":["Date","Notes"]}
        plan=build_ai_plan(["Forest","Ocean"],"Author","Maze activity","6 x 9",11,"","","",provider=provider)
        self.assertEqual(len(plan["books"]),2)
        self.assertTrue(all(b["ai"]["text"]=="yes" for b in plan["books"]))
        with tempfile.TemporaryDirectory() as d:
            p=Path(d)/"plan.json";p.write_text(json.dumps(plan))
            jobs=load_plan(p);store=Store(Path(d)/"catalog.db")
            result=execute_plan(jobs,d,store)
            self.assertIsNone(result["error"]);self.assertEqual(len(result["completed"]),2)
        with self.assertRaises(ValueError):build_ai_plan(["Forest","forest"],"Author","Maze activity","6 x 9",11,"","","",provider=provider)

class ModelSetup(unittest.TestCase):
    def test_verified_model_download(self):
        import hashlib,io
        from zerokdp.model_setup import install_model,model_destination,trusted_download_url
        header=json.dumps({"weight":{"dtype":"U8","shape":[1],"data_offsets":[0,1]}}).encode()
        raw=len(header).to_bytes(8,"little")+header+b"\x01"
        checksum=hashlib.sha256(raw).hexdigest()
        class Response(io.BytesIO):
            headers={"Content-Length":str(len(raw))}
        class Opener:
            def open(self,*a,**kw):return Response(raw)
        url="https://huggingface.co/example/model/resolve/main/model.safetensors"
        with tempfile.TemporaryDirectory() as d:
            folder=Path(d)/"checkpoints";folder.mkdir()
            with self.assertRaises(ValueError):install_model(url,"0"*64,folder,opener=Opener())
            self.assertEqual(list(folder.iterdir()),[])
            dest=install_model(url,checksum,folder,opener=Opener())
            self.assertEqual(dest.read_bytes(),raw)
            self.assertEqual(install_model(url,checksum,folder,opener=Opener()),dest)
            with self.assertRaises(ValueError):install_model(url,"0"*64,folder,opener=Opener())
            with self.assertRaises(ValueError):model_destination("https://huggingface.co/example/model/resolve/main/model.ckpt",folder)
            with self.assertRaises(ValueError):trusted_download_url("https://huggingface.co.evil.test/model.safetensors",True)

class OneClickFlow(unittest.TestCase):
    def test_offline_ideas_history(self):
        from zerokdp.project_flow import ideas,idea_key
        first=ideas("",12,"Any")
        self.assertEqual(len(first),12)
        self.assertEqual(len({idea_key(i) for i in first}),12)
        second=ideas("",12,"Any",[idea_key(i) for i in first])
        self.assertFalse({idea_key(i) for i in first}&{idea_key(i) for i in second})
        self.assertEqual(len(ideas("Gardening",3,"Any")),3)
        self.assertEqual(ideas("Gardening",3,"Any",[idea_key(i) for i in ideas("Gardening",3,"Any")]),[])
    def test_full_project_all_types(self):
        from zerokdp.project_flow import full_project,ideas
        from zerokdp.books import validate_package
        with tempfile.TemporaryDirectory() as d:
            store=Store(Path(d)/"catalog.db")
            for typ in ("Word search","Sudoku","Maze activity","Guided journal","Logbook","Coloring book"):
                matches=ideas("",3,typ)
                self.assertTrue(matches)
                result=full_project(matches[0],"Test Author",Path(d)/"books",store)
                m=validate_package(result["folder"])
                self.assertEqual(m["kind"],typ)
                self.assertEqual(m["ai"],{"text":"no","images":"no","translations":"no"})
                self.assertEqual(store.get(result["id"])["state"],"review")
                self.assertTrue((Path(result["folder"])/"listing.json").exists())
                with self.assertRaises(ValueError):full_project(matches[0],"Test Author",Path(d)/"books",store)
            self.assertEqual(len(store.list()),6)
    def test_ai_ideas_schema_and_history(self):
        from zerokdp.project_flow import ai_ideas,idea_key
        def provider(*args):
            return {"ideas":[{"title":"Fresh Garden Puzzles","niche":"Garden","kind":"Word search","concept":"Word puzzles with solutions."},
                              {"title":"Fresh Garden Puzzles","niche":"Garden","kind":"Word search","concept":"Duplicate"},
                              {"title":"Not supported","niche":"Garden","kind":"Novel","concept":"No"}]}
        rows=ai_ideas(("","",""),"Garden",3,"Word search",provider=provider)
        self.assertEqual(len(rows),1)
        self.assertEqual(ai_ideas(("","",""),"Garden",3,"Word search",[idea_key(rows[0])],provider=provider),[])
    def test_ai_content_full_project(self):
        from zerokdp.project_flow import full_project
        def provider(*args):
            return {"title":"Generated title","description":"Thirty themed puzzles with answers.","words":WORDS,"prompts":[]}
        with tempfile.TemporaryDirectory() as d:
            store=Store(Path(d)/"catalog.db")
            result=full_project({"title":"Forest Leisure Puzzles","niche":"Forest","kind":"Word search"},"Test Author",d,store,ai_config=("","",""),provider=provider)
            self.assertEqual(result["metadata"]["ai"]["text"],"yes")
            self.assertEqual(result["metadata"]["title"],"Forest Leisure Puzzles")

class ChatGPTBrowser(unittest.TestCase):
    def test_manual_verification_wait_resumes(self):
        from unittest.mock import patch
        from zerokdp.chatgpt_browser import wait_composer
        class Page:
            url="https://chatgpt.com/"
            ticks=0
            def is_closed(self):return False
            def wait_for_timeout(self,ms):self.ticks+=1
        page=Page();messages=[]
        with patch("zerokdp.chatgpt_browser.verification_page",side_effect=lambda p:p.ticks<3),patch("zerokdp.chatgpt_browser.live_composer",side_effect=lambda p:p.ticks>=3) as ready:
            wait_composer(page,messages.append,timeout=10,clock=lambda:page.ticks)
            self.assertEqual(page.ticks,3)
            self.assertEqual(ready.call_count,1)
            self.assertTrue(any("human verification" in m for m in messages))
            self.assertIn("Continuing automatically",messages[-1])
    def test_manual_verification_timeout(self):
        from unittest.mock import patch
        from zerokdp.chatgpt_browser import wait_composer
        class Page:
            url="https://chatgpt.com/"
            ticks=0
            def is_closed(self):return False
            def wait_for_timeout(self,ms):self.ticks+=1
        page=Page()
        with patch("zerokdp.chatgpt_browser.verification_page",return_value=True),patch("zerokdp.chatgpt_browser.live_composer") as ready:
            with self.assertRaisesRegex(ValueError,"human verification"):wait_composer(page,timeout=4,clock=lambda:page.ticks)
            ready.assert_not_called()

    def test_tagged_json(self):
        from zerokdp.chatgpt_browser import tagged_json
        raw='old {"zerokdp_request_id":"old","ideas":[]}\n'+'json\n{"zerokdp_request_id":"new","ideas":[{"title":"A"}]}\nCopy'
        self.assertEqual(tagged_json(raw,"new")["ideas"],[{"title":"A"}])
        self.assertIsNone(tagged_json(raw,"missing"))
        self.assertIsNone(tagged_json('{"zerokdp_request_id":"new","ideas":[',"new"))
    def test_browser_provider_bridge(self):
        from unittest.mock import patch
        from zerokdp.chatgpt_browser import idea_provider,content_provider
        from zerokdp.project_flow import ai_ideas
        value={"zerokdp_request_id":"mock","ideas":[{"title":"Garden Puzzles","niche":"Garden","kind":"Word search","concept":"Themed word grids"}]}
        with patch("zerokdp.chatgpt_browser.request_json",return_value=value) as req:
            result=ai_ideas(("chatgpt-browser","",""),"Garden",3,"Word search",provider=idea_provider)
            self.assertEqual(len(result),1)
            self.assertIn("Garden",req.call_args.args[0])
        with patch("zerokdp.chatgpt_browser.request_json",return_value={"title":"Book","description":"Puzzles","words":WORDS,"prompts":[]}):
            self.assertEqual(content_provider("","","","Garden","Word search")["words"],WORDS)
        with patch("zerokdp.chatgpt_browser.request_json",return_value={"title":"Book"}):
            with self.assertRaises(ValueError):content_provider("","","","Garden","Word search")

if __name__=="__main__":unittest.main()

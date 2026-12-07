"""Authorized, metered Keepa product search. No Amazon scraping or fabricated metrics."""
import gzip,json,math,re
from datetime import datetime,timedelta,timezone
from decimal import Decimal
from urllib.parse import urlencode
from urllib.request import Request,build_opener,HTTPRedirectHandler
from urllib.error import HTTPError,URLError

MARKETS={"amazon.com":(1,"USD"),"amazon.co.uk":(2,"GBP"),"amazon.de":(3,"EUR"),"amazon.fr":(4,"EUR"),"amazon.co.jp":(5,"JPY"),"amazon.ca":(6,"CAD"),"amazon.it":(8,"EUR"),"amazon.es":(9,"EUR"),"amazon.in":(10,"INR"),"amazon.com.mx":(11,"MXN"),"amazon.com.br":(12,"BRL")}
class NoRedirect(HTTPRedirectHandler):
    def redirect_request(self,*a,**kw):return None

def parse_products(payload,market,niche,now=None):
    domain,currency=MARKETS[market]
    now=now or datetime.now(timezone.utc)
    epoch=datetime(2011,1,1,tzinfo=timezone.utc)
    results=[];seen=set()
    for p in payload.get("products",[]):
        if not isinstance(p,dict) or p.get("domainId")!=domain:continue
        asin=p.get("asin","")
        if not isinstance(asin,str) or not re.fullmatch(r"[A-Z0-9]{10}",asin) or asin in seen:continue
        binding=str(p.get("binding","")).casefold()
        if not any(term in binding for term in ("paperback","taschenbuch","broschiert","broché","broche","copertina flessibile","tapa blanda","ペーパーバック","brochura","capa comum","capa mole")):continue
        title=p.get("title")
        if not isinstance(title,str) or not title.strip():continue
        stats=p.get("stats") or {};cur=stats.get("current") or [];avg=stats.get("avg30") or []
        def val(seq,i):
            x=seq[i] if len(seq)>i else None
            return x if type(x)==int and x>=0 else None
        rank=val(cur,3);avg_rank=val(avg,3)
        price=val(cur,0)
        if not price:price=val(cur,1)
        if not rank or not price:continue
        stamp=p.get("lastUpdate")
        if type(stamp)!=int or stamp<0:continue
        try: observed=epoch+timedelta(minutes=stamp)
        except OverflowError:continue
        age=(now-observed).days
        if observed>now or age>30:continue
        seen.add(asin)
        # Ranking is a heuristic only, never a forecast of units sold.
        score=round(max(0,100-12*math.log10(rank)-age*.25),1)
        results.append(dict(niche=niche,market=market,asin=asin,url=f"https://www.{market}/dp/{asin}",title=title,
            bsr=rank,avg30=avg_rank if avg_rank else None,reviews=None,observed=observed.date().isoformat(),
            price=str(Decimal(price)/(1 if currency=="JPY" else 100)),currency=currency,score=score,source="Keepa"))
    return sorted(results,key=lambda r:-r["score"])

def search(key,market,niche):
    if market not in MARKETS or not key.strip() or not 2<=len(niche.strip())<=150:raise ValueError("Enter API key, supported marketplace and niche (2–150 characters).")
    params={"key":key.strip(),"domain":MARKETS[market][0],"type":"product","term":niche.strip()+" paperback","stats":30,"history":0,"update":48}
    req=Request("https://api.keepa.com/search?"+urlencode(params),headers={"Accept-Encoding":"gzip"})
    try:
        with build_opener(NoRedirect).open(req,timeout=45) as resp:
            raw=resp.read(8_000_001)
            if len(raw)>8_000_000:raise ValueError("Keepa response too large.")
            if resp.headers.get("Content-Encoding")=="gzip":
                import io
                with gzip.GzipFile(fileobj=io.BytesIO(raw)) as f:raw=f.read(16_000_001)
            if len(raw)>16_000_000:raise ValueError("Keepa response too large.")
            payload=json.loads(raw)
    except HTTPError as e:raise ValueError(f"Keepa HTTP {e.code}; check account/token balance.") from None
    except (URLError,TimeoutError,OSError):raise ValueError("Keepa request failed; check connectivity.") from None
    if not isinstance(payload,dict) or payload.get("error"):raise ValueError("Keepa returned an error.")
    return parse_products(payload,market,niche),payload.get("tokensLeft")


def search_many(key,markets,niche,progress=lambda s:None,provider=None):
    """Metered sequential searches, retaining successful markets on failure."""
    provider=provider or search
    markets=list(dict.fromkeys(markets))
    if not markets or any(m not in MARKETS for m in markets):raise ValueError("Choose supported marketplaces.")
    rows=[];tokens=None
    for i,market in enumerate(markets):
        if isinstance(tokens,int) and tokens<10:
            return rows,tokens,"Stopped before "+market+": fewer than 10 tokens reported."
        progress(f"Researching {i+1}/{len(markets)}: {market}")
        try:
            batch,tokens=provider(key,market,niche)
        except Exception as exc:
            return rows,tokens,f"Stopped at {market}: {exc}"
        rows.extend(batch)
    return rows,tokens,None

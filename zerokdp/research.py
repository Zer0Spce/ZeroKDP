"""Evidence-backed candidate ranking; no inferred sales or scraping."""
import csv, math
from datetime import date
from decimal import Decimal, InvalidOperation
from pathlib import Path
from urllib.parse import urlparse, parse_qs
import re

MARKETS={"amazon.com","amazon.co.uk","amazon.de","amazon.fr","amazon.it","amazon.es",
         "amazon.ca","amazon.com.au","amazon.co.jp","amazon.in","amazon.com.br",
         "amazon.com.mx","amazon.nl","amazon.se","amazon.pl","amazon.com.be",
         "amazon.sg","amazon.ae","amazon.sa","amazon.com.tr","amazon.ie","amazon.co.za"}

def reference(url):
    u=urlparse(url.strip()); host=(u.hostname or "").lower().removeprefix("www.")
    m=re.search(r"/(?:dp|gp/product)/([A-Z0-9]{10})(?:/|$)",u.path,re.I)
    if u.scheme!="https" or host not in MARKETS or not m or u.username or u.password:
        raise ValueError("Use an original HTTPS Amazon product URL with a 10-character ASIN/ISBN.")
    asin=m.group(1).upper()
    return host,asin,f"https://www.{host}/dp/{asin}"

def rank_csv(path):
    results=[]; seen=set()
    with open(path,encoding="utf-8-sig",newline="") as f:
        reader=csv.DictReader(f)
        required={"url","niche","bsr","reviews","observed","price","currency"}
        if not required.issubset(reader.fieldnames or []):
            raise ValueError("Research CSV requires: "+", ".join(sorted(required)))
        for line,row in enumerate(reader,2):
            try:
                market,asin,url=reference(row["url"])
                bsr=int(row["bsr"]); reviews=int(row["reviews"]) if row["reviews"].strip() else None
                observed=date.fromisoformat(row["observed"]); price=Decimal(row["price"])
                age=(date.today()-observed).days
                niche=row["niche"].strip(); currency=row["currency"].strip().upper()
                if bsr<1 or (reviews is not None and reviews<0) or age<0 or not price.is_finite() or price<=0 or not niche or not re.fullmatch("[A-Z]{3}",currency):
                    raise ValueError("invalid evidence")
                if (market,asin) in seen: continue
                seen.add((market,asin))
                # Heuristic only; compare BSR within same marketplace/category.
                score=round(max(0,100-12*math.log10(bsr)-min(age,90)*0.25),1)
                results.append(dict(url=url,asin=asin,market=market,niche=niche,bsr=bsr,reviews=reviews,
                                    observed=observed.isoformat(),age=age,price=str(price),currency=currency,score=score,
                                    title=row.get("title",""),source=row.get("source","CSV") or "CSV",
                                    avg30=int(row["avg30"]) if (row.get("avg30") or "").strip() else None))
            except (ValueError,InvalidOperation,TypeError) as e:
                raise ValueError(f"Research row {line}: {e}") from e
    return sorted(results,key=lambda r:(r["age"]>30,-r["score"]))

def royalty(price, printing, rate):
    price,printing,rate=map(lambda x:Decimal(str(x)),(price,printing,rate))
    if not all(v.is_finite() for v in (price,printing,rate)) or price<=0 or printing<0 or rate not in (Decimal(".5"),Decimal(".6"),Decimal(".4")):
        raise ValueError("Use positive price, nonnegative print cost and a 40%, 50% or 60% rate.")
    return (price*rate-printing).quantize(Decimal(".01"))

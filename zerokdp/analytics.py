"""Import normalized royalty snapshots. Never aggregate unlike currencies."""
import csv
from collections import defaultdict
from decimal import Decimal, InvalidOperation
from datetime import date
from pathlib import Path

FIELDS=("date","title","marketplace","currency","units","royalties","expenses")

def read_report(path):
    path=Path(path)
    if path.suffix.lower()==".xlsx":
        from openpyxl import load_workbook
        book=load_workbook(path,read_only=True,data_only=True)
        try:
            rows=book.active.values
            headers=next(rows,())
            headers=[str(v or "").strip().lower() for v in headers]
            if not set(FIELDS).issubset(headers): raise ValueError("XLSX must use the normalized header template.")
            return validate(dict(zip(headers,row)) for row in rows if any(v is not None for v in row))
        finally: book.close()
    with path.open(encoding="utf-8-sig",newline="") as f:
        reader=csv.DictReader(f)
        if not set(FIELDS).issubset(reader.fieldnames or []): raise ValueError("CSV must use the normalized header template.")
        return validate(reader)

def validate(rows):
    out=[]
    for i,row in enumerate(rows,2):
        try:
            day=date.fromisoformat(str(row["date"])[:10]).isoformat()
            title=str(row["title"] or "").strip(); market=str(row["marketplace"] or "").strip()
            curr=str(row["currency"] or "").strip().upper()
            unit_value=Decimal(str(row["units"])); units=int(unit_value)
            royalty=Decimal(str(row["royalties"])); expense=Decimal(str(row["expenses"]))
            if not title or not market or len(curr)!=3 or not curr.isascii() or not curr.isalpha() or not unit_value.is_finite() or unit_value!=units or not royalty.is_finite() or not expense.is_finite() or expense<0: raise ValueError("invalid amount or identity")
            out.append(dict(date=day,title=title,marketplace=market,currency=curr,units=units,royalties=str(royalty),expenses=str(expense)))
        except (ValueError,TypeError,InvalidOperation,OverflowError) as e: raise ValueError(f"Report row {i}: {e}") from e
    if not out: raise ValueError("No report rows found.")
    return out

def totals(rows, group="currency"):
    if group not in ("currency","title","marketplace","month"): raise ValueError("Unknown grouping")
    out=defaultdict(lambda:[0,Decimal(0),Decimal(0)])
    for row in rows:
        key=(row["currency"],row["date"][:7] if group=="month" else row[group])
        val=out[key]; val[0]+=row["units"]; val[1]+=Decimal(row["royalties"]); val[2]+=Decimal(row["expenses"])
    return [(c,g,n,str(r),str(e),str(r-e)) for (c,g),(n,r,e) in sorted(out.items())]


def read_kdp_paperback(path, month):
    """Import one prior-month paperback detail worksheet; do not include summary tabs."""
    from openpyxl import load_workbook
    import re
    if not re.fullmatch(r"\d{4}-\d{2}",month): raise ValueError("Enter report month as YYYY-MM.")
    day=date.fromisoformat(month+"-01").isoformat()
    workbook=load_workbook(path,read_only=True,data_only=True)
    def norm(v): return " ".join(str(v or "").strip().lower().split())
    try:
        sheets=[s for s in workbook.sheetnames if norm(s) in ("paperback royalty","paperback royalties")]
        if len(sheets)!=1: raise ValueError("Expected one Paperback Royalty worksheet; use normalized template otherwise.")
        rows=iter(workbook[sheets[0]].values); indices=None
        aliases={"title":("title",),"marketplace":("marketplace",),"currency":("currency",),
                 "units":("net units sold","net units"),"royalties":("royalty","royalties","royalty amount","total royalty","total earnings")}
        for _ in range(25):
            row=next(rows,None)
            if row is None: break
            headers=[norm(v) for v in row]
            found={k:next((headers.index(a) for a in options if a in headers),None) for k,options in aliases.items()}
            if all(i is not None for i in found.values()): indices=found; break
        if indices is None: raise ValueError("Unrecognized report header; use normalized template.")
        records=[]
        for row in rows:
            if not any(v is not None for v in row): continue
            data={k:row[i] if i<len(row) else None for k,i in indices.items()}
            # Do not count totals/subtotals alongside detail rows.
            if norm(data["title"]) in ("","total","grand total","subtotal") or not data["marketplace"]: continue
            data.update(date=day,expenses=0)
            records.append(data)
        return validate(records)
    finally: workbook.close()

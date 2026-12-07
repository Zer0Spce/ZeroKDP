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

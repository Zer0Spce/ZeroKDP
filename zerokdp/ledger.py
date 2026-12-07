"""Monthly royalty ledger: explicit replacement of complete monthly snapshots."""
from .analytics import validate, totals
from datetime import date

def merge_months(existing, incoming):
    incoming=validate(incoming)
    months={r["date"][:7] for r in incoming}
    return [r for r in existing if r["date"][:7] not in months]+incoming

def filter_months(rows,start="",end=""):
    for value in (start,end):
        if value:
            if len(value)!=7: raise ValueError("Use YYYY-MM.")
            date.fromisoformat(value+"-01")
    if start and end and start>end: raise ValueError("Start month must precede end month.")
    return [r for r in rows if (not start or r["date"][:7]>=start) and (not end or r["date"][:7]<=end)]

def export_summary(path,rows,group):
    import csv
    with open(path,"w",encoding="utf-8-sig",newline="") as f:
        w=csv.writer(f); w.writerow(("currency","group","units","royalties","expenses","net_before_tax"))
        for row in totals(rows,group):
            w.writerow([("'"+v if isinstance(v,str) and i==1 and v.startswith(("=","+","-","@","\t","\r")) else v) for i,v in enumerate(row)])

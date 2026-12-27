"""BLS CES archive replay. No orders, network, forecasting or portfolio decisions."""
from datetime import date, datetime, timedelta, timezone
import json
from pathlib import Path
import re
import sys

from physical import canonical, digest, require

ROOT = Path(__file__).parent
FILE = ROOT / "evidence/payroll.json"
PIN = "00e8aef4cbaa27cee6db4baa031cf92cdd802307a55e383b18a44feb88f4dd8b"
PROTOCOL = "b07af63bf736fdae376bee0f1f0c69f57e3e1403f844b6257c5d4dd54ed8f4b0"
BLS = "https://www.bls.gov/"
MONTHS = "January February March April May June July August September October November December".split()


def table(raw):
    html = raw.decode("latin1")
    result = {}
    for y in range(1979, 2016):
        part = html.split(f'<table id="{y}"')[1].split("</table>")[0]
        require(part.index("Seasonally adjusted") < part.index("Not seasonally adjusted"), "Adjustment")
        rows = part.split("<tbody>")[1].split("</tbody>")[0].split("</tr>")
        for m in range(1, 10 if y == 2015 else 13):
            row = rows[m-1]
            require(">"+MONTHS[m-1][:3] in row, "Month")
            cells = re.findall(r"<td>(.*?)</td>",row)[:7]
            if "NA***" in cells:
                require(y==2003 and m in (3,4), "Unexpected break")
                continue
            year, a, b, c, ab, bc, ac = map(int,cells)
            require(year == y and (b-a,c-b,c-a) == (ab,bc,ac), "Revision arithmetic")
            result[f"{y}-{m:02}"] = [a,b,c]
    return result


def stats(values):
    rows = list(values.values())
    require(len(rows) == 439, "Incomplete history")
    serial = [int(k[:4])*12+int(k[5:]) for k in values]
    triples = [tuple(map(sum,zip(*rows[i-2:i+1]))) for i in range(2,len(rows)) if serial[i]-serial[i-2]==2]
    return dict(omitted=["2003-03","2003-04"],n=len(rows), negativeToOther=sum(a<0<=c for a,b,c in rows),
                otherToNegative=sum(c<0<=a for a,b,c in rows),
                absoluteThousands=sum(abs(c-a) for a,b,c in rows),
                rollingN=len(triples), rollingChanges=sum((a<0)!=(c<0) for a,b,c in triples))


def headline(raw, day, period):
    text = " ".join(raw.decode("latin1").lower().split()).replace("- ","")
    start = text.index("embargoed")
    section = text[start:start+1800]
    stamp = f"{MONTHS[day.month-1]} {day.day}, {day.year}".lower()
    clock = re.search(r"8:30 a\.m\.? *\((est|edt)\)", section[:155])
    require(clock and stamp in section[:200], "Clock")
    hour = 13 if clock[1]=="est" else 12
    release = f"{day}T{hour}:30:00Z"
    y,m = map(int,period.split("-"))
    title = re.search(r"employment situation[^a-z]{1,12}"+MONTHS[m-1].lower()+" "+str(y), section)
    require(title is not None, "Title")
    lead = section[title.end():][:680]
    require("payroll" in lead, "Series")
    require("correct" not in text[start-800:start+1200], "Correction")
    if "payroll employment was unchanged (0)" in lead[:100]:
        return release, 0
    match = re.search(r"([+-]?\d{1,3}),000\b", lead)
    require(match is not None, "Value")
    value = int(match[1])
    if match[1][0] not in "+-":
        phrase = lead[:match.start()].split("payroll")[-1]
        if re.search("fell|declined|decreased|dropped|down|lost",phrase):
            value = -value
        else:
            require(re.search("rose|increased|grew|added|up by|expanded|gained",phrase), "Direction")
    return release, value


def rebuild(folder, receipts):
    def read(key):
        raw = (folder/key).read_bytes()
        require(digest(raw)==receipts[key]["sha256"], "Source receipt "+key)
        return raw
    values = table(read("rev"))
    tape = []
    for key in sorted(set(receipts)-{"rev"},key=lambda k:k[4:]+k[:4]):
        d = datetime.strptime(key,"%m%d%Y").date()
        require(2008<=d.year<=2015, "Reserved")
        period = str(d.replace(day=1)-timedelta(days=1))[:7]
        if period not in values:
            continue
        item = dict(source=key,period=period)
        raw = read(key)
        try:
            stamp, first = headline(raw,d,period)
            require(first==values[period][0],"Conflict")
            item.update(released=stamp,first=first)
        except ValueError as exc:
            item["excluded"] = str(exc)
        tape.append(item)
    require([r["period"] for r in tape]==[m for m in values if m>="2008-01"], "Missing archive")
    return dict(receipts=receipts,protocol=PROTOCOL,retrospective=values,stats=stats(values),
                tape=tape,state="ABSTAIN",tradeEligible=False)


def as_of(tape, instant):
    require(instant.utcoffset() is not None and instant < datetime(2016,1,1,tzinfo=timezone.utc), "UTC cutoff")
    stamp = instant.astimezone(timezone.utc).isoformat(timespec="seconds").replace("+00:00","Z")
    rows = [r for r in tape if r.get("released","~")<=stamp]
    total = None
    if len(rows)>=3 and instant - datetime.fromisoformat(rows[-1]["released"]) < timedelta(days=35):
        end = date.fromisoformat(rows[-1]["period"]+"-01")
        for r in reversed(rows[-3:]):
            if r["period"]!=str(end)[:7]:
                break
            end = end.replace(day=1)-timedelta(days=1)
        else:
            total=sum(r["first"] for r in rows[-3:])
    return dict(prints=rows,threeMonth=total,state="ANSWER" if total is not None else "ABSTAIN")


def release():
    raw = FILE.read_bytes()
    require(digest(raw)==PIN,"Payroll receipt")
    data=json.loads(raw)
    protocol=(ROOT/"docs/PAYROLL-PROTOCOL.md").read_bytes().replace(b"\r\n",b"\n")
    require(data["protocol"]==digest(protocol)==PROTOCOL and data["tradeEligible"] is False,"Policy")
    return data


if __name__=="__main__":
    data=release()
    if len(sys.argv)>1:
        require(rebuild(Path(sys.argv[1]),data["receipts"])==data,"Replay differs")
    print(canonical(data["stats"]))

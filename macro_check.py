"""Secondary raw-file verification on platforms with IANA time zones."""
import csv
from datetime import datetime
from decimal import Decimal
from pathlib import Path
import re
import sys
from zoneinfo import ZoneInfo

import macro
from physical import require


def verify(folder):
    d=macro.release()
    eastern=ZoneInfo("America/New_York")
    for index,(month,clock,key,h,c) in enumerate(d["cpi"]):
        s=(folder/key).read_bytes().decode("latin1").lower()
        start=s.index("table a.",s.index("8:30"))
        section=s[start:start+5600]
        header=section[:section.index("all items")]
        months=[macro.MONTHS[int(macro.shift(month,i)[-2:])-1].lower()[:3] for i in range(-6,1)]
        if key=="08162005":
            # The January label is missing. Both six-value overlaps must agree.
            for j,series in enumerate((h,c),3):
                require(d["cpi"][index-1][j][1:7]==series[:6],"Previous edition")
                require(d["cpi"][index+1][j][:6]==series[1:7],"Next edition")
            months=months[1:]
        require(re.search(".*".join(months),header,re.S),"Column months "+key)
        require(datetime.fromisoformat(clock).astimezone(eastern).strftime("%H:%M")=="08:30","Zone")
        for pattern,expected in [(r"all items[ .|]+?(-?[0-9]*\.[0-9].*)",h),
                                  (r"(?:all items less|ai -)\s+food\s+(?:and|&)\s+energy(.*)",c)]:
            line=re.search(pattern,section)[1]
            values=[int(Decimal(v)*10) for v in re.findall(r"-?[0-9]*\.[0-9]",line)]
            require(values[:7]+values[-1:]==expected,"CPI "+key)
    dates={}
    with (folder/"us").open(encoding="utf8") as f:
        for row in csv.DictReader(f):
            day=datetime.strptime(row["Date"],"%m/%d/%y").date()
            if day.year<2016:
                dates[str(day)]=row
    checked=0
    for day,*curve in d["curves"]:
        for term,value in zip(macro.TENORS,curve):
            key=term[:-1]+(" Mo" if term.endswith("M") else " Yr")
            cell=dates.get(day,{}).get(key)
            if cell:
                require(Decimal(cell)*100==value,"Par yield "+day)
                checked+=1
            else:
                require(value is None,"Filled missing rate")
    return len(d["cpi"]),checked


if __name__=="__main__":
    print(verify(Path(sys.argv[1])))

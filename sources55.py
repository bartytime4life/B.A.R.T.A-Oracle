"""Allowlisted public agency observations. No secret, broker, proxy or redirect support."""
import csv
from datetime import date, datetime, timedelta, timezone
from html import unescape
from http.client import HTTPException
import json
from math import isfinite
import re
import time
from urllib.error import HTTPError, URLError
from urllib.request import build_opener, ProxyHandler, HTTPRedirectHandler, Request
from zoneinfo import ZoneInfo

from event_sources import bulletin, plain, utc
from physical import canonical, check, digest, require

DAY = timedelta(days=1)
NWS = "https://forecast.weather.gov/product.php?site=OKX&issuedby={}&product={}&format=txt&version=1&glossary=0"
FED = "https://www.federalreserve.gov"
BLS = "https://www.bls.gov/news.release/"
YIELDS = "https://home.treasury.gov/resource-center/data-chart-center/interest-rates/pages/xml?data=daily_treasury_yield_curve&field_tdr_date_value_month="
TERMS = dict(nws="https://www.weather.gov/disclaimer", bls="https://www.bls.gov/opub/copyright-information.htm",
             fed=FED+"/disclaimer.htm", treasury="https://home.treasury.gov/policy-issues/financing-the-government/interest-rate-statistics")
BULLETINS = {"forecast": NWS.format("OKX","PFM"), "climate": NWS.format("NYC","CLI"),
             "hourly":"https://api.weather.gov/stations/KNYC/observations/latest"}
ECON = {"CPI":"cpi", "PPI":"ppi", "Employment":"empsit", "Trade":"ximpim"}


def eastern():
    return ZoneInfo("America/New_York")


def endpoints(now):
    return {**BULLETINS, "calendar":FED+"/monetarypolicy/fomccalendars.htm",
            "effective":FED+"/releases/h15/",
            "conditions":FED+"/econres/notes/feds-notes/fci_g_public_monthly_3yr.csv",
            "curve":YIELDS+now.strftime("%Y%m"),
            **{name:BLS+key+".nr0.htm" for name,key in ECON.items()}}


class Direct(HTTPRedirectHandler):
    def redirect_request(self, *args):
        return None


def read(url):
    opener = build_opener(ProxyHandler({}), Direct())
    request = Request(url,headers={"User-Agent":"OracleResearch/1.0 (+https://github.com/bartytime4life/B.A.R.T.A-Oracle)"})
    # Retry only transient gateway failures. Never override a provider delay.
    attempts = 3 if url in BULLETINS.values() else 2
    for attempt in range(attempts):
        try:
            with opener.open(request,timeout=7) as response:
                raw = response.read(1500001)
                require(response.status == 200 and 0 < len(raw) <= 1500000, "Invalid response")
                length = response.getheader("Content-Length")
                require(length is None or int(length)==len(raw), "Incomplete source")
                return raw
        except HTTPError as exc:
            exc.close()
            if attempt+1 >= attempts or exc.code not in (502,503,504) or exc.headers.get("Retry-After"):
                raise
        except (TimeoutError, HTTPException, URLError):
            if attempt:
                raise
        time.sleep(2**attempt)
    raise ValueError("Source unavailable")


def header(text, product="PFMOKX"):
    # The printed local clock and the WMO transmission group must agree.
    prefix = "FOUS51" if product=="PFMOKX" else "CDUS41"
    m = re.search("^"+prefix+r" KOKX (\d{6})([^\n]*)\n"+product+r"\b", text, re.M)
    t = re.search(r"^(\d{3,4}) ([AP]M) (E[SD]T) \w+ (\w+ +\d+ +\d{4}) *$",text,re.M)
    require(m and t,"Missing PFM clock")
    local = datetime.strptime(f"{t[4]} {t[1].zfill(4)} {t[2]}", "%b %d %Y %I%M %p")
    local = local.replace(tzinfo=eastern(), fold=int(t[3]=="EST"))
    sent = local.astimezone(timezone.utc).replace(hour=int(m[1][2:4]),minute=int(m[1][4:]))
    require(t[3]==local.tzname() and sent.day==int(m[1][:2]) and abs((sent-local).total_seconds())<=600,
            "Inconsistent forecast clock")
    return local, max(sent,local), "CC" in m[2] or "CORRECT" in text[:300]


def pfm(text):
    local, available, correction = header(text)
    segment = text.split("&&")[0][:1250]
    require(re.search(r"NYZ072-\d+-\s+CENTRAL PARK-NEW YORK NY\s+40\.78N +73\.97W",segment),
            "Wrong station")
    day = local.date()+DAY
    dates = re.search(r"^DATE .*$", segment, re.M)
    require(dates and re.findall(r"\d\d/\d\d/\d\d", dates[0])[:2]==
            [d.strftime("%m/%d/%y") for d in (local.date(),day)], "Unverified target")
    line = re.search(r"^(MAX/MIN|MIN/MAX) +(.*)$", segment,re.M)
    require(line,"No point maxima")
    index = 2 if line[1]=="MAX/MIN" else 1
    cells = list(re.finditer(r"\S+",line[0]))[1:]
    require(len(cells)>index and all(cells[i].end()-cells[i-1].end()==12 for i in range(1,index+1)),
            "Unverified column spacing")
    cell = cells[index]
    # Maxima sit in the next day's daytime column, regardless of the start hour.
    clock = re.search(r"^E[SD]T 3HRLY .*$",segment,re.M)
    require(clock and clock[0][cell.end()-2:cell.end()].strip() in ("16","17","18","19","20"),
            "No dated daytime column")
    hours = [int(h) for h in re.findall(r"\b\d\d\b",clock[0][:cell.end()])]
    require(sum(a>b for a,b in zip(hours,hours[1:]))==1, "Wrong forecast horizon")
    require(re.fullmatch(r"-?\d{1,3}",cell[0]) and -60 <= int(cell[0]) <= 140, "Invalid high")
    return dict(day=str(day),station="NYZ072",value=int(cell[0]),issued=utc(available),
                printed=utc(local),unit="°F",corrected=correction,method="PFMOKX next daytime high")


class Partial(ValueError):
    """A dated incomplete product can support a check, never a maximum."""

    def __init__(self, day, available):
        super().__init__("Partial report")
        self.day, self.available = day, available


def nws(kind,raw):
    if kind=="hourly":
        props = json.loads(raw)["properties"]
        t = props["temperature"]
        v = t["value"]
        stamp = datetime.fromisoformat(props["timestamp"])
        # The same rule as before, one check at a time, so a rejected reading can say why.
        check(props["stationId"]=="KNYC","The reading is from another station")
        check(stamp.tzinfo,"The reading has no time zone")
        check(v is not None,"The reading has no temperature")
        check(t["unitCode"]=="wmoUnit:degC","The temperature unit is not Celsius")
        check(type(v) in (int,float) and -65 < v < 60,"The temperature is not a plausible number")
        check(t["qualityControl"] in ("V","C","S"),"The agency's quality code is not accepted")
        return dict(day=str(stamp.astimezone(eastern()).date()),station="KNYC",issued=None, observed=utc(stamp),
                    value=v,unit="°C",method="Station observation only",quality=t["qualityControl"])
    text = unescape(raw.decode("utf-8")).upper().replace("\r","")
    if "<PRE" in text:
        parts = re.findall(r"<PRE[^>]*>(.*?)</PRE>",text,re.S)
        require(len(parts)==1,"Ambiguous NWS message")
        text = parts[0].strip()
    if kind=="forecast":
        return pfm(text)
    if ("VALID TODAY AS OF" in text and "CENTRAL PARK NY CLIMATE SUMMARY FOR" in text
            and re.search(r"CDUS41 KOKX \d{6}[^\n]*\nCLINYC",text)):
        local, available, _ = header(text,"CLINYC")
        title = f"CENTRAL PARK NY CLIMATE SUMMARY FOR {local.strftime('%B').upper()} {local.day} {local.year}"
        require(title in " ".join(text.split()),"Wrong partial climate day")
        raise Partial(local.date(),available)
    result = bulletin(text)
    require(result and result[1]=="CLINYC","No complete report")
    day, _, (issued, high, corrected) = result
    match = re.search(r"YESTERDAY\s+MAXIMUM +[-\d]+R? +(\d{3,4}) ([AP]M)",text)
    hour = (int(match[1][:-2])%12 + (12 if match[2]=="PM" else 0)) if match else None
    return dict(day=day,station="CLINYC",issued=issued,value=high,unit="°F",corrected=corrected,
                hourLST=hour, method="First full report for named climate day")


def economic(name,raw):
    text = plain(raw)
    if name=="calendar":
        matches = re.findall(rb"/newsevents/pressreleases/monetary(\d{8})a\.htm", raw)
        key = max(matches).decode("ascii")
        return dict(day=str(datetime.strptime(key,"%Y%m%d").date()),issued=None,
                    method="Latest statement link on Fed calendar",unit="date",value=key)
    if name=="effective":
        dates = re.findall(rb'<th id="col(\d+)" class="colhead">([^<]+)<br>(\w+)<br>(\d+)</th>',raw)
        require(dates and b"Release date:" in raw, "Incomplete H.15")
        def daily(label):
            rows = re.findall(label+rb"(.*?)</tr>",raw,re.S)
            require(len(rows)==1, "Missing or duplicate H.15 row")
            values = {}
            for index,year,month,day in dates:
                target = str(datetime.strptime(b" ".join((year,month,day)).decode(),"%Y %b %d").date())
                require(not values or target>max(values),"Unordered H.15 dates")
                cells = re.findall(rb'\bcol'+index+rb'"[^>]*>&nbsp;([^<]*?)&nbsp;</td>',rows[0])
                require(len(cells)==1,"Missing or duplicate rate")
                value = None if cells[0]==b"n.a." else float(cells[0])
                require(value is None or -10<value<100,"Invalid rate")
                values[target] = value
            return values
        rates = daily(rb"Federal funds \(effective\)")
        target = max(rates)
        require(rates[target] is not None,"Missing effective rate")
        panel = {"effective":rates}
        if b"Bank prime loan" in raw:
            try:
                panel["prime"] = daily(b"Bank prime loan")
            except ValueError:
                # Optional rows cannot displace the dated primary observation.
                pass
        return dict(day=target, issued=None, value=rates[target], unit="%", daily=panel,
                    method="Federal Reserve H.15 observed daily rates, publication clock unknown")
    if name=="conditions":
        rows = list(csv.reader(raw.decode("utf-8-sig").splitlines()))
        require(rows[0][:2]==["date","FCI-G Index (baseline)"],"Wrong financial conditions index")
        target = date.fromisoformat(rows[-1][0])
        value = float(rows[-1][1])
        require(isfinite(value) and abs(value)<100,"Invalid index")
        return dict(day=str(target),issued=None,value=value,unit="percentage points",
                    method="Board FCI-G monthly baseline, three-year lookback")
    if name=="curve":
        rows = []
        for part in raw.decode("utf-8").split("<entry>")[1:]:
            def field(key):
                m = re.search(r"<d:"+key+r"[^>]*>([^<]+)</d:"+key+r">",part)
                require(m,"Incomplete curve")
                return m[1]
            day = str(date.fromisoformat(field("NEW_DATE")[:10]))
            rates = {k:float(field("BC_"+k)) for k in ("3MONTH","2YEAR","10YEAR")}
            require(all(isfinite(v) and -10<v<100 for v in rates.values()), "Invalid yields")
            rows.append((day,rates))
        require(rows and len({d for d,_ in rows})==len(rows),"Missing or duplicate Treasury date")
        rows.sort(key=lambda pair:pair[0])
        day,rates = rows[-1]
        return dict(day=day,issued=None,method="Daily Treasury par yields, publication clock unknown",
                    value=rates,unit="%",daily={k:{d:r[k] for d,r in rows[-5:]} for k in rates})
    if name in ("statement","implementation"):
        day = re.search(r"\b([A-Z][a-z]+ \d{1,2}, 20\d\d)\b",text)
        require(day,"Missing Fed release date")
        stamp = datetime.strptime(day[1],"%B %d, %Y").replace(hour=14,tzinfo=eastern())
        if name=="implementation":
            m = re.search(r"Effective ([A-Z][a-z]+ \d{1,2}, 20\d\d)",text)
            require(m,"Missing effective date")
            return dict(day=str(stamp.date()),issued=None,method="Board implementation note",
                        value=str(datetime.strptime(m[1],"%B %d, %Y").date()),unit="effective date")
        require("For release at 2:00 p.m. E" in text, "Review Fed time")
        m = re.search(r"Committee decided to (raise|maintain|lower) the target range for the federal funds rate [^.]*?(\d(?:-\d/\d)?) to (\d(?:-\d/\d)?) percent",text)
        require(m,"Unverified Fed action")
        def points(token):
            whole,_,part = token.partition("-")
            return int(whole)*100+(int(part[0])*100//int(part[2]) if part else 0)
        low, high = points(m[2]), points(m[3])
        require(high-low==25,"Verify range")
        return dict(day=str(stamp.date()),issued=utc(stamp),value=[low,high],unit="bp",method="FOMC "+m[1])
    # Release identity only. New values must be separately checked before admission.
    issue = re.search(r"USDL[- ]+(\d\d-\d{4})", text)
    date_match = re.search(r"8:30 a\.m\. \(ET\) \w+, (\w+ \d{1,2}, \d{4})", text)
    require(issue and date_match,"Missing BLS identity")
    stamp = datetime.strptime(date_match[1],"%B %d, %Y").replace(hour=8,minute=30,tzinfo=eastern())
    return dict(day=str(stamp.date()),issued=utc(stamp),value=issue[1],unit="USDL",method="Release notice only")


def observation(name, url, raw, received):
    agency = "nws" if name in BULLETINS else "bls" if name in ECON else "treasury" if name=="curve" else "fed"
    try:
        item = nws(name,raw) if agency=="nws" else economic(name,raw)
    except Partial as part:
        t = datetime.fromisoformat(received)
        require(part.available<=t and (t.astimezone(eastern()).date()-part.day).days in (0,1),
                "Invalid partial report clock")
        raise
    clock = item["issued"] or item.get("observed")
    check(not clock or datetime.fromisoformat(clock)<=datetime.fromisoformat(received), "The time given is in the future")
    require(item["day"]<=received[:10] or name=="forecast","Future reference")
    if name=="climate":
        # The previous complete report can still be current while awaiting a new one.
        age = datetime.fromisoformat(received).astimezone(eastern()).date()-date.fromisoformat(item["day"])
        require(age.days in (1,2) or item["corrected"],"Stale climate report")
    value_hash = digest(canonical(item).encode())
    return dict(**item,source=name,url=url,received=received,terms=TERMS[agency],
                rights="Public agency facts, local research",hash=digest(raw),fingerprint=value_hash,
                grade="dated" if name in ("forecast","climate") else "context")

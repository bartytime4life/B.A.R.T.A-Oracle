"""Offline derivation of 2009–11 regular FOMC target and release facts."""
from datetime import datetime, timezone
from pathlib import Path
import re
from zoneinfo import ZoneInfo

from event_sources import plain
from physical import canonical, digest, require


def rebuild(folder):
    inputs, facts = {}, []

    def read(name):
        data = (folder/name).read_bytes()
        inputs[name] = digest(data)
        return data

    for year in (2009, 2010, 2011):
        cal = read(f"fomchistorical{year}.htm").decode("utf-8")
        dates = sorted(set(re.findall(r"fomcminutes("+str(year)+r"\d{4})\.htm", cal)))
        require(len(dates) == 8, "Ambiguous regular meetings.")
        for key in dates:
            day = datetime.strptime(key, "%Y%m%d")
            text = plain(read("monetary"+key+"a.htm"))
            times = re.findall(r"released at (\d+):(\d+) p\.m\.", plain(read("fomcminutes"+key+".htm")))
            require(len(times) == 1 and "0 to 1/4 percent" in text, "Verify vote and time.")
            h, m = map(int, times[0])
            local = day.replace(hour=h % 12 + 12, minute=m, tzinfo=ZoneInfo("America/New_York"))
            facts.append([str(day.date()), local.astimezone(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ"),
                          None, 0, 25, "hold"])
    return dict(rows=facts, archives=inputs)


if __name__ == "__main__":
    import sys
    print(canonical(rebuild(Path(sys.argv[1]))))

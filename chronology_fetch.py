"""Optional, explicit SEC download. Resume at file boundaries. Never overwrite a different receipt."""
import argparse
import os
import time
from urllib.request import Request,urlopen
from chronology import Path,release,pop,require
from filing_review import receipts


def inputs():
    return {**release()["study"]["indexes"],**{r["accession"]+".txt":r for r in receipts()}}


def obtain(folder,name,item,contact,fetch=urlopen):
    require(folder.is_dir() and Path(name).name==name and item["url"].startswith(pop.SEC),"local folder and SEC URL required")
    target=folder/name
    part=folder/(name+".partial")
    if target.exists():
        require(pop.xr.lab.recovery.sha(target)==item["sha256"],"source changed, review "+name)
        return False
    require("@" in contact and "\n" not in contact and "\r" not in contact,"provide SEC contact")
    request=Request(item["url"],headers={"User-Agent":"Oracle historical research "+contact})
    with fetch(request,timeout=90) as response:
        require(response.geturl().startswith(pop.SEC),"unexpected location")
        with part.open("xb") as f:
            try:
                total=0
                while data:=response.read(1048576):
                    total+=len(data)
                    require(total<64000000,"size limit")
                    f.write(data)
            except BaseException:
                f.close()
                part.unlink()
                raise
    require(pop.xr.lab.recovery.sha(part)==item["sha256"],"changed source quarantined in "+part.name)
    os.link(part,target)
    part.unlink()
    return True


if __name__=="__main__":
    ap=argparse.ArgumentParser()
    ap.add_argument("folder",type=Path)
    ap.add_argument("--download",action="store_true")
    args=ap.parse_args()
    for name,row in inputs().items():
        if args.download:
            if obtain(args.folder,name,row,os.environ.get("SEC_CONTACT","")):
                print("verified",name)
                time.sleep(1)
        else:
            print(name,row["sha256"],row["url"])

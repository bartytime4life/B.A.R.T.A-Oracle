"""Keep personal data out of the public repository.

With no arguments this checks staged changes before a commit. The --ci option
checks every tracked file, each new commit and the pull request text on GitHub.
Messages name the file, line and rule. They never repeat the matched text.
"""
import hashlib
import json
import os
import re
import subprocess
import sys

# Binary files a person has reviewed. A changed file needs a new review and digest.
REVIEWED={
    "evidence/equitai/sample_2018_2023_scores.csv.gz":
        "4d8e35d21c43f4d437d937450527aefa82e85e354b9f302be99f65083497d239",
    "web/fonts/i400.woff":"2cce4fc7589299d1891ff605186d5487e6b6a0e468041a769c93a5cab0322fde",
    "web/fonts/i700.woff":"8ad02ab6747a3f4c07437118b263b669639eb8808c2c10211f1a4ea0ec662b6c",
}

# Names banks, brokers and tax software commonly give to exported records.
EXPORT_NAME=re.compile(
    r"(?i)\.(?:ofx|qfx|qif)$|(?:^|[/ _.-])(?:1099(?:[ _-]?[a-z]{1,4})?|w-?2|pay[ _-]?stubs?|tax[ _-]?returns?|"
    r"(?:bank|account|brokerage|card)[ _-]?statements?|portfolio[ _-]?positions)"
    r"(?:[ _.-][^/]*)?\.(?:csv|tsv|txt|json|pdf|xlsx?|html?)$")

AMOUNT=rb"(?:\$\s?\d|\d{1,3}(?:,\d{3})+|\d{4,}|\d+(?:\.\d+)?\s?k\b)"
PERSONAL=[
    ("possible Social Security number",
     rb"(?<![\w-])(?!000|666|9)\d{3}-(?!00)\d{2}-(?!0000)\d{4}(?![\w-])|"
     rb"(?i:\b(?:ssn|social security (?:number|no\.?))\W{1,5}\d{9}\b)"),
    ("possible account, routing or member number",
     rb"(?i)\b(?:account|acct|routing|aba|member|customer|iban)"
     rb"(?:[ _-]*(?:number|num|no\.?|id|#)[\"']?\s*(?:[:=#]|is\b)?|[\"']?\s*(?:[:=]|is\b))\s*[\"']?(?=[a-z0-9*-]*\d{4})[a-z0-9*-]{6,}"),
    ("possible account export",
     rb"(?i)<acct[i]d>|\baccount[ _](?:number|name|id)\b[^\r\n]*[,\t][^\r\n]*"
     rb"\b(?:symbol|amount|balance|quantity|cost basis)\b"),
    ("possible API key ID",
     rb"(?i)\b(?:key|access|account|member|user)[ _-]*(?:id|key)[\"']?\s*[:=]\s*[\"']?"
     rb"[0-9a-f]{8}(?:-[0-9a-f]{4}){3}-[0-9a-f]{12}|"
     rb"^[ \t]*[0-9a-f]{8}(?:-[0-9a-f]{4}){3}-[0-9a-f]{12}[ \t]*\r?$"),
    ("possible access token",
     rb"\b(?:gh[pousr]_[A-Za-z0-9]{36}|sk-ant-[A-Za-z0-9_-]{20,}|sk_live_[A-Za-z0-9]{16,}|AKIA[0-9A-Z]{16})"),
    ("possible personal finances",
     rb"(?i)\bmy (?:[\w-]+ ){0,3}(?:balance|net worth|salary|income|savings|debt|401\(?k\)?|ira|"
     rb"portfolio|holdings|mortgage|rent|paycheck)\b[^\r\n]{0,30}?"+AMOUNT),
]
PERSONAL=[(name,re.compile(rule,re.M)) for name,rule in PERSONAL]
CARD=re.compile(rb"(?<![\w.-])(?:[3-6]\d{3}([ -])\d{4}\1\d{4}\1\d{4}|3[47]\d{2}([ -])\d{6}\2\d{5})(?![\w-])")
EMAIL=re.compile(rb"[\w.+-]+@[a-zA-Z0-9.-]+\.[a-zA-Z]{2,}")
# Exact placeholders already in the docs and tests, and the address Dependabot signs with.
SAFE_EMAILS={b"your-email@example.org",b"me@example.org",b"research@example.invalid",b"support@github.com"}


def git(*args):
    return subprocess.check_output(["git",*args])


def luhn(digits):
    total=0
    for i,digit in enumerate(reversed(digits)):
        value=int(digit)*(1+i%2)
        total+=value-9*(value>9)
    return total%10==0


def personal(data):
    """Return the line and rule of the first likely personal detail, if any."""
    hits=[(m.start(),name) for name,rule in PERSONAL if (m:=rule.search(data))]
    hits+=[(m.start(),"possible payment card number") for m in CARD.finditer(data)
           if luhn(re.sub(rb"\D",b"",m[0]).decode())]
    hits+=[(m.start(),"review email-like text before publication") for m in EMAIL.finditer(data)
           if m[0] not in SAFE_EMAILS]
    if hits:
        at,name=min(hits)
        return data.count(b"\n",0,at)+1,name


def scan(path,data):
    if path in REVIEWED and hashlib.sha256(data).hexdigest()==REVIEWED[path]:
        return
    # Download names can change. Also recognize the envelope written by web/app.js.
    if re.search(r"(?i)(?:^|/)oracle-[^/]+\.json$", path):
        raise ValueError("private Oracle export filename")
    if data.removeprefix(b"\xef\xbb\xbf").lstrip().startswith(b"{"):
        try:
            obj = json.loads(data)
        except (ValueError, RecursionError):
            pass  # Other checks still apply to non-JSON text.
        else:
            if isinstance(obj, dict) and {"oracle", "view", "generatedAt", "researchOnly"} <= obj.keys():
                raise ValueError("private Oracle export content")
    if EXPORT_NAME.search(path):
        raise ValueError("file name looks like a personal financial record")
    if re.search(r"(?i)(?:^|/)(?:\.barta-oracle-kalshi|\.oracle-local)/|"
                 r"(?:^|[./])key-id\.txt(?:$|[.~])|\.(?:desktop|pem|key)~?$", path):
        raise ValueError("private local launcher or credential path")
    # A bare Base64 body may have no PEM label. Avoid matching hex digests.
    if re.search(rb"(?m)^[ \t]*(?![a-fA-F0-9]{64})[a-zA-Z0-9+/]{64}[ \t]*\r?$", data):
        raise ValueError("possible unlabelled key material")
    if re.search(r"(?i)(?:^|/)(?:\.env(?:\.|$)|\.private/|credentials/|raw/)|\.(?:key|pem|p12|pfx|db|sqlite\d?|zip|bundle|partial)$",path):
        raise ValueError("restricted path")
    if b"\x00" in data or re.search(rb"(?im)-----BEGIN [A-Z ]*PRIVATE KEY-----|(?:api[_-]?key|token|password)\s*[:=]\s*['\"][^'\"]{12,}|[\\/]Users[\\/][^\\/\s]+[\\/]|/hom[e]/[^/\s]+/|github_pat_[a-zA-Z0-9_]{20,}",data):
        raise ValueError("sensitive pattern or binary, inspect locally")
    if hit:=personal(path.encode()):
        raise ValueError("file name: "+hit[1])
    if hit:=personal(data):
        raise ValueError("line %d: %s"%hit)


def public_name(path):
    """Name a file for public logs, hiding names that may be private themselves."""
    try:
        scan(path,b"")
    except ValueError:
        return "file with a hidden name"
    return re.sub(r"\d{6,}","#",path)


def staged():
    for role in ("AUTHOR","COMMITTER"):
        identity=git("var","GIT_"+role+"_IDENT").decode()
        if not identity.startswith("bartytime4life <203533328+bartytime4life"+"@users.noreply.github.com> "):
            raise SystemExit("Set the approved Git no-reply identity locally")
    for raw in git("diff","--cached","--diff-filter=ACMRT","--name-only","-z").split(b"\0"):
        if raw:
            name=raw.decode()
            try:
                scan(name,git("show",":"+name))
            except ValueError as error:
                raise SystemExit("Commit stopped. "+name+": "+str(error)) from None
    print("Staged privacy checks passed. Review the full patch before publishing.")


def inspect_range(base,head,identities="owner"):
    """Inspect each intervening commit, including content removed later.

    Commits must carry the owner's no-reply identity. With "noreply" any GitHub
    no-reply address will do, and with "any" only the content is inspected.
    """
    identity="bartytime4life <203533328+bartytime4life"+"@users.noreply.github.com>"
    if not all(re.fullmatch("[0-9a-f]{40}",x) for x in (base,head)) or base=="0"*40:
        raise ValueError("expected a verified parent and head")
    git("merge-base","--is-ancestor",base,head)
    commits=git("rev-list",base+".."+head).decode().splitlines()
    for commit in commits:
        if identities=="owner":
            meta=git("show","-s","--format=%an <%ae>%n%cn <%ce>",commit).decode().splitlines()
            allowed=meta==[identity,identity]
        else:
            emails=git("show","-s","--format=%ae%n%ce",commit).decode().splitlines()
            allowed=identities=="any" or all(x=="noreply"+"@github.com" or x.endswith("@users.noreply.github.com") for x in emails)
        if not allowed:
            raise ValueError(commit[:12]+": unapproved author or committer")
        try:
            name="message"
            scan(name,git("show","-s","--format=%B",commit))
            for raw in git("diff","--no-renames","--diff-filter=ACMT","--name-only","-z",commit+"^",commit).split(b"\0"):
                if raw:
                    name=raw.decode()
                    scan(name,git("show",commit+":"+name))
        except ValueError as error:
            raise ValueError("%s %s: %s"%(commit[:12],public_name(name),error)) from None
    return len(commits)


def ci(event):
    """Return every problem in the tracked files, new commits and pull request text."""
    problems=[]
    def check(label,call,*args):
        try:
            call(*args)
        except ValueError as error:
            problems.append(label+": "+str(error))
    for raw in git("ls-tree","-r","--name-only","-z","HEAD").split(b"\0"):
        if raw:
            name=raw.decode()
            check(public_name(name),scan,name,git("show","HEAD:"+name))
    pull=event.get("pull_request")
    if pull:
        for part in ("title","body"):
            check("pull request "+part,scan,"pull request",(pull[part] or "").encode())
        head=pull["head"]["sha"]
        base=git("merge-base",pull["base"]["sha"],head).decode().strip()
        check("new commits",inspect_range,base,head,"noreply")
    elif event.get("before"):
        # A new branch has no earlier commit, so compare it with the default branch.
        start=event["before"] if event["before"].strip("0") else "refs/remotes/origin/"+event["repository"]["default_branch"]
        try:
            base=git("merge-base",start,event["after"]).decode().strip()
        except subprocess.CalledProcessError:
            problems.append("new commits: no shared history found, inspect locally")
        else:
            # GitHub picks the merge author from account settings, so a push cannot fix it.
            check("new commits",inspect_range,base,event["after"],"any")
    return problems


if __name__=="__main__":
    if sys.argv[1:]==["--ci"]:
        with open(os.environ["GITHUB_EVENT_PATH"],encoding="utf-8") as source:
            found=ci(json.load(source))
        print("\n".join(found) or "No likely personal data found. Patterns cannot catch everything.")
        sys.exit(bool(found))
    staged()

"""Where the reading room gets its articles, and how a page becomes plain blocks.

Only official sites whose words are in the public domain, plus company news filed with the SEC. Each has one small
reader for its own page layout. A page that no longer fits is refused whole, so half an article is never shown as if
it were all of it. The result holds words, never the site's HTML, and nothing from the site is loaded later.
"""
from __future__ import annotations

from datetime import timezone
from email.utils import parsedate_to_datetime
from html import unescape
from html.parser import HTMLParser
import re
from urllib.parse import urljoin, urlsplit
from urllib.request import HTTPRedirectHandler, Request, build_opener
from xml.etree import ElementTree

AGENT = "OracleResearch/1.0"   # Names the program and says nothing about the owner.
FEED_BYTES = 2 * 1024 * 1024
PAGE_BYTES = 6 * 1024 * 1024
MAX_BLOCKS = 3000
MAX_TEXT = 1_000_000           # Characters in one article
SHORTEST = 80                  # A page with fewer characters was not read properly
CHANGED = "This page could not be read, because its layout has changed."

FED = "https://www.federalreserve.gov/"
EIA = "https://www.eia.gov/"
PUBLIC = "Public domain"
# key: (name, feed, what an article's address looks like, the reader, the terms it is kept under)
SOURCES = {
    "fed-news": ("Federal Reserve news", FED + "feeds/press_all.xml", FED + r"newsevents/pressreleases/[a-z]+\d{8}[a-z]\.htm", "fed", PUBLIC),
    "fed-speeches": ("Federal Reserve speeches", FED + "feeds/speeches.xml", FED + r"newsevents/speech/[a-z-]+\d{8}[a-z]\.htm", "fed", PUBLIC),
    "fed-testimony": ("Federal Reserve testimony", FED + "feeds/testimony.xml", FED + r"newsevents/testimony/[a-z-]+\d{8}[a-z]\.htm", "fed", PUBLIC),
    "fed-notes": ("Federal Reserve staff notes", FED + "feeds/feds_notes.xml", FED + r"econres/notes/feds-notes/[a-z0-9-]+\.html?", "notes", PUBLIC),
    "eia": ("Today in Energy", EIA + "rss/todayinenergy.xml", EIA + r"todayinenergy/detail\.php\?id=\d{1,8}", "eia", PUBLIC),
}
FILED = "sec"                  # Company news filed with the SEC. It needs the SEC contact and a followed company.
OWN = "own"                    # Text the owner pasted. Oracle never asks that site for anything.
NAMES = {**{key: s[0] for key, s in SOURCES.items()}, FILED: "Company news filed with the SEC", OWN: "Added by you"}
CREDIT = {"fed": "Board of Governors of the Federal Reserve System", "notes": "Board of Governors of the Federal Reserve System",
          "eia": "U.S. Energy Information Administration"}


class Changed(ValueError):
    """A page or feed that does not look as expected."""


def need(ok, message=CHANGED):
    if not ok:
        raise Changed(message)


class _Stay(HTTPRedirectHandler):
    def redirect_request(self, *_):
        return None


def get(url, limit=PAGE_BYTES) -> bytes:
    """One direct request to one of the addresses above. A redirect counts as a failure."""
    parts = urlsplit(url)
    need(parts.scheme == "https" and parts.netloc in ("www.federalreserve.gov", "www.eia.gov"))
    with build_opener(_Stay()).open(Request(url, headers={"User-Agent": AGENT, "Accept": "text/html, application/xml, */*"}), timeout=20) as response:
        raw = response.read(limit + 1)
        need(response.status == 200 and response.geturl() == url and 0 < len(raw) <= limit)
        return raw


def clean(text) -> str:
    """One line of visible characters. Hidden and direction-changing characters are dropped."""
    return " ".join("".join(c if c.isprintable() else " " if c.isspace() else "" for c in text).split())


def feed(raw, key) -> list[dict]:
    """The articles a feed lists, newest first. Items that lead elsewhere are left out."""
    need(0 < len(raw) <= FEED_BYTES and not re.search(rb"<!(?:DOCTYPE|ENTITY)", raw, re.I))
    try:
        root = ElementTree.fromstring(raw)
    except (ElementTree.ParseError, ValueError, LookupError, RecursionError):
        raise Changed(CHANGED) from None
    need(root.tag == "rss")
    found, shape = {}, SOURCES[key][2]
    for item in root.findall("channel/item")[:60]:
        link, name = (item.findtext("link") or "").strip(), clean(unescape(item.findtext("title") or ""))
        try:
            when = parsedate_to_datetime(clean(item.findtext("pubDate") or ""))
        except (ValueError, TypeError, IndexError):
            continue
        if re.fullmatch(shape, link) and 0 < len(name) <= 500 and when.tzinfo is not None:
            # A site that changed a headline can list the article twice. Either one may be on the page.
            row = found.setdefault(link, {"link": link, "titles": [], "published": int(when.astimezone(timezone.utc).timestamp())})
            row["titles"].append(name)
    need(found, "The feed lists no articles in the expected form.")
    return sorted(found.values(), key=lambda r: -r["published"])


# From a page to blocks. A block is [kind, content]:
#   h, p, li, quote: a list of runs, each a text or [text, https address]
#   table: a list of rows of texts
#   image: what was left out

VOID = {"area", "base", "br", "col", "embed", "hr", "img", "input", "link", "meta", "source", "track", "wbr"}
NEVER = {"script", "style", "noscript", "template", "form", "button", "select", "nav", "iframe", "object", "svg", "video", "audio", "head", "title"}
BREAKS = {"p", "div", "ul", "ol", "table", "section", "article", "header", "footer", "blockquote", "hr", "dl", "dt", "dd", "figure", "figcaption", "pre",
          "h1", "h2", "h3", "h4", "h5", "h6", "li", "center"}


class Blocks(HTMLParser):
    """Reads the part of a page between two marks. `begin` and `skip` look at a tag and its attributes."""

    def __init__(self, base, begin=None, skip=lambda tag, a: False):
        super().__init__(convert_charrefs=True)
        self.base, self.begin, self.skip = base, begin, skip
        self.on, self.ended, self.stack = begin is None, False, []
        self.out, self.runs, self.kind = [], [], "p"
        self.hidden, self.link, self.quote, self.size = None, None, 0, 0
        self.tables, self.strong, self.note = [], True, None

    def _flush(self):
        runs, self.runs = self.runs, []
        strong, self.strong = self.strong, True
        joined = []
        for run in runs:  # Put neighbouring words back together, so spaces between them stay right.
            text, link = (run, None) if isinstance(run, str) else run
            text = re.sub(r"\s+", " ", "".join(c if c.isprintable() or c.isspace() else "" for c in text))
            if joined and joined[-1][1] == link:
                joined[-1][0] += text
            else:
                joined.append([text, link])
        for i, run in enumerate(joined):
            if i and joined[i - 1][0].endswith(" "):
                run[0] = run[0].lstrip()
        while joined and not joined[0][0].strip():
            joined.pop(0)
        while joined and not joined[-1][0].strip():
            joined.pop()
        if joined:
            joined[0][0] = joined[0][0].lstrip()
            joined[-1][0] = joined[-1][0].rstrip()
            line = "".join(text for text, _ in joined)
            # Official pages often write a heading as one short line in bold.
            title = strong and self.kind == "p" and len(line) <= 120 and not re.search(r"[.:,;]$", line)
            self.out.append(["h" if title else self.kind, [text if link is None else [text, link] for text, link in joined if text]])
            need(len(self.out) <= MAX_BLOCKS, "This page is too long to show here.")
        self.kind = "quote" if self.quote else "p"

    def handle_starttag(self, tag, attrs):
        a = {k: v or "" for k, v in attrs}
        if not self.on:
            if not self.ended and self.begin(tag, a):
                self.on, self.stack = True, [tag]
            return
        if tag not in VOID:
            self.stack.append(tag)
        if self.hidden is not None:
            return
        unseen = re.search(r"display\s*:\s*none|visibility\s*:\s*hidden|font-size\s*:\s*0(?![\d.])", a.get("style", ""), re.I)
        mark = a.get("href", "") if tag == "a" else ""
        back = re.fullmatch(r"#f\d+", mark)  # "Return to text" below a footnote works only on the site.
        if back or tag in NEVER or "hidden" in a or a.get("aria-hidden") == "true" or unseen or self.skip(tag, a):
            if tag not in VOID:
                self.hidden = len(self.stack)
            return
        if tag == "table":
            self._flush()
            self.tables.append([])
        elif self.tables:
            if tag == "tr":
                self.tables[-1].append([])
            elif tag in ("td", "th") and self.tables[-1]:
                self.tables[-1][-1].append("")
            elif tag in BREAKS or tag == "br":
                self._cell(" ")
        elif tag in BREAKS:
            self._flush()
            self.quote += tag == "blockquote"
            self.kind = "h" if re.fullmatch("h[1-6]", tag) else "li" if tag == "li" else "quote" if self.quote else self.kind if tag in ("p", "div") and self.kind == "li" else "p"
        elif tag == "br":
            kind = self.kind
            self._flush()
            self.kind = kind
        if re.fullmatch(r"#fn\d+", mark):
            self.handle_data("[")  # A footnote's number, so "debt.1" does not read as part of the sentence
            self.note = len(self.stack)
        elif tag == "a" and not self.tables:
            url = urljoin(self.base, a.get("href", "").strip())
            parts = urlsplit(url)
            own = url.split("#")[0] == self.base
            self.link = url if parts.scheme == "https" and parts.netloc and not own and "/cdn-cgi/" not in url and re.fullmatch(r"[!-~]{1,1000}", url) else None
        if tag == "img":
            words = clean(a.get("alt", ""))[:300]
            if not self.tables:
                self._flush()
                self.out.append(["image", words])

    def handle_endtag(self, tag):
        if not self.on or tag in VOID or tag not in self.stack:
            return
        while self.stack:  # Close what the page forgot to close.
            last = self.stack.pop()
            if self.hidden is not None and len(self.stack) < self.hidden:
                self.hidden = None
            elif self.hidden is None:
                if self.note is not None and len(self.stack) < self.note:
                    self.note = None
                    self.handle_data("]")
                self._close(last)
            if last == tag:
                break
        if not self.stack and self.begin is not None:
            self._flush()
            self.on, self.ended = False, True

    def _close(self, tag):
        if tag == "a":
            self.link = None
        elif tag == "table" and self.tables:
            rows = [[clean(c) for c in row] for row in self.tables.pop()]
            rows = [row for row in rows if any(row)]
            if self.tables:  # A table inside a cell is usually only layout.
                self._cell(" ".join(" ".join(row) for row in rows))
            elif rows:
                self._table(rows)
        elif tag in BREAKS and not self.tables:
            self._flush()
            if tag == "blockquote":
                self.quote = max(0, self.quote - 1)
                self.kind = "quote" if self.quote else "p"

    def _table(self, rows):
        """Empty columns only make space. A table that holds one text in each row is layout, not data."""
        wide = max(map(len, rows))
        rows = [row + [""] * (wide - len(row)) for row in rows]
        keep = [i for i in range(wide) if any(row[i] for row in rows)]
        rows = [[row[i] for i in keep] for row in rows]
        if all(sum(map(bool, row)) == 1 for row in rows):
            self.out += [["p", [next(filter(None, row))]] for row in rows]
        else:
            self.out.append(["table", rows])
        need(len(self.out) <= MAX_BLOCKS, "This page is too long to show here.")

    def _cell(self, text):
        if self.tables[-1] and self.tables[-1][-1]:
            self.tables[-1][-1][-1] += text

    def handle_data(self, data):
        if not self.on or self.hidden is not None:
            return
        self.size += len(data)
        need(self.size <= MAX_TEXT, "This page is too long to show here.")
        if self.tables:
            self._cell(data)
        else:
            self.runs.append([data, self.link] if self.link else data)
            self.strong = self.strong and (not data.strip() or bool({"strong", "b"} & set(self.stack)) or "em" in self.stack)

    def finish(self) -> list:
        self.close()
        need(self.begin is None or self.ended)  # The part never began, or the page stops before its end.
        self._flush()
        return self.out


def words(block) -> str:
    kind, body = block
    if kind == "table":
        return " ".join(" ".join(row) for row in body)
    return "" if kind == "image" else "".join(run if isinstance(run, str) else run[0] for run in body)


def plain(blocks) -> str:
    return "\n".join(filter(None, map(words, blocks)))


def _classes(a):
    return set(a.get("class", "").split())


def _decode(raw) -> str:
    try:
        return raw.decode("utf-8-sig")
    except UnicodeDecodeError:
        return raw.decode("cp1252", "replace")


def _read(text, base, begin, skip=lambda tag, a: False) -> list:
    reader = Blocks(base, begin, skip)
    reader.feed(text)
    return reader.finish()


def _changed(text):
    """The date the page itself gives for its last change, in its own words. None if it names none."""
    found = re.search(r'id=["\']lastUpdate["\'][^>]*>\s*Last Update:\s*([A-Z][a-z]+ \d{1,2}, \d{4})', text)
    return found and found[1]


def page(raw, url, kind, titles) -> dict:
    """One official article. Every reader checks that the title is the one its feed gave."""
    need(0 < len(raw) <= PAGE_BYTES)
    text = _decode(raw)
    if kind == "fed":
        heads = _read(text, url, lambda tag, a: tag == "div" and "heading" in _classes(a), lambda tag, a: tag == "ul")
        body = _read(text.partition('id="article"')[2], url, lambda tag, a: tag == "div" and "col-sm-8" in _classes(a) and "heading" not in _classes(a),
                     lambda tag, a: bool(_classes(a) & {"mediaContacts", "shareDL"}))
        names = [words(b) for b in heads if b[0] == "h"]
        people = re.findall(r'<p class="speaker">(.*?)</p>', text, re.S)
        author = clean(unescape(re.sub(r"<[^>]+>", " ", people[0]))) if people else ""
    elif kind == "notes":
        body = _read(text, url, lambda tag, a: tag == "div" and {"col-md-8", "col-sm-12"} <= _classes(a))
        at = next((i for i, b in enumerate(body) if b[0] == "h"), None)
        need(at is not None and at + 2 < len(body))
        names, author, body = [words(body[at])], words(body[at + 1]), body[at + 2:]
    else:
        body = _read(text, url, lambda tag, a: tag == "div" and "tie-article" in _classes(a),
                     lambda tag, a: bool(_classes(a) & {"do-not-print", "article-type", "date"}))
        at = next((i for i, b in enumerate(body) if b[0] == "h"), None)
        need(at is not None)
        names, body = [words(body[at])], body[at + 1:]
        by = next((i for i, b in enumerate(body) if words(b).startswith("Principal contributor")), None)
        author = words(body.pop(by)).partition(":")[2].strip() if by is not None else ""
    # A speech is listed as "Name, Title". The page shows only the title.
    names = [_same(re.sub(r"\[\d+\]", "", name)) for name in names]
    title = next((t for t in titles if any(name and _same(t).endswith(name) for name in names)), None)
    need(title is not None)
    need(len(plain(body)) >= SHORTEST)
    return {"title": title, "author": (author or CREDIT[kind])[:300], "blocks": body, "changed": _changed(text)}


def _same(text) -> str:
    return re.sub(r"[^a-z0-9]+", "", text.lower())


def exhibit(raw, url) -> list:
    """Company news attached to a filing. Every company writes its own page, so all of its visible words are kept."""
    need(0 < len(raw) <= PAGE_BYTES)
    reader = Blocks(url)
    reader.feed(_decode(raw))
    blocks = reader.finish()
    need(len(plain(blocks)) >= SHORTEST)
    return blocks


def attachments(raw, folder) -> list[dict]:
    """The press releases (exhibits 99) on a filing's own index page, with their addresses in that filing's folder."""
    need(0 < len(raw) <= PAGE_BYTES)
    found = []
    for row in re.findall(r"<tr[^>]*>(.*?)</tr>", _decode(raw), re.S | re.I):
        cells = re.findall(r"<td[^>]*>(.*?)</td>", row, re.S | re.I)
        text = [clean(unescape(re.sub(r"<[^>]+>", " ", c))) for c in cells]
        kind = next((t for t in text if re.fullmatch(r"EX-99(?:\.\d{1,3})?", t)), None)
        link = re.search(r'href="([^"]+)"', row)
        if kind and link:
            name = unescape(link[1]).rpartition("/")[2]
            if re.fullmatch(r"[A-Za-z0-9_-][A-Za-z0-9._-]{0,120}\.html?", name):
                found.append({"kind": kind, "url": folder + name})
    return found


def pasted(text) -> list:
    """Text the owner copied. Every line becomes a paragraph. Lines ads and menus leave behind stay, because a guess could cut the article."""
    blocks = [["p", [line]] for line in map(clean, text.splitlines()) if line]
    need(blocks, "There is no text to keep.")
    need(len(blocks) <= MAX_BLOCKS and len(text) <= MAX_TEXT, "This text is too long to keep.")
    return blocks

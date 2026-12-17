"""Run a scan and write the local report."""

import argparse
import csv
import ipaddress
import json
import os
import re
import socket
import sys
import time
import tomllib
import webbrowser
from concurrent.futures import ThreadPoolExecutor
from dataclasses import asdict, dataclass, fields
from datetime import date, datetime
from pathlib import Path
from urllib.parse import urlencode, urlsplit
from uuid import uuid4
from xml.etree import ElementTree

import requests
from bs4 import BeautifulSoup
from jinja2 import Environment, FileSystemLoader

import calendars
from events import ABROAD, Event, RESTRICTED, TOPIC, UK, combine_criteria, group_events, link, registration, stated_duration
from pages import announcement, page_eligibility, parse_feed, parse_page, registration_link, text

ROOT = Path(__file__).resolve().parent
ERRORS = (requests.RequestException, OSError, ValueError, KeyError, TypeError, AttributeError, ElementTree.ParseError)


@dataclass(frozen=True)
class Unchecked:
    name: str
    url: str
    reason: str


def failure_reason(error):
    if isinstance(error, requests.HTTPError) and error.response is not None:
        return f"HTTP {error.response.status_code}"
    if isinstance(error, requests.Timeout):
        return "Request timed out"
    if isinstance(error, (requests.ConnectionError, socket.gaierror)):
        return "Connection failed"
    if type(error) is ValueError:
        return str(error)[:150]
    return type(error).__name__


def download(url):
    """Bound requests to public web pages, including each redirect."""
    for _ in range(5):
        parts = urlsplit(url)
        if parts.scheme not in ("https", "http") or not parts.hostname or parts.port not in (None, 80, 443):
            raise ValueError("Invalid source URL")
        for address in socket.getaddrinfo(parts.hostname, None):
            if not ipaddress.ip_address(address[4][0]).is_global:
                raise ValueError("Non-public address")
        with requests.get(url, timeout=(5, 12), stream=True, allow_redirects=False,
                          headers={"User-Agent": "QuantEventFinder/1.0 (public event listings)"}) as response:
            if response.is_redirect:
                url = link(url, response.headers["Location"])
                continue
            response.raise_for_status()
            body = bytearray()
            for chunk in response.iter_content(65536):
                body.extend(chunk)
                if len(body) > 5_000_000:
                    raise ValueError("Page exceeds 5 MB")
            return bytes(body), url
    raise ValueError("Too many redirects")


def soup_of(content):
    return BeautifulSoup(content.decode("utf-8", errors="replace"), "html.parser")


def google_news(query):
    params = {"hl": "en-GB", "gl": "GB", "ceid": "GB:en", "q": query + " when:45d"}
    url = "https://news.google.com/rss/search?" + urlencode(params)
    try:
        content, _ = download(url)
    except requests.HTTPError as error:
        if error.response is None or error.response.status_code != 429:
            raise
        delay = error.response.headers.get("Retry-After", "5")
        if not delay.isdigit() or int(delay) > 15:
            raise
        time.sleep(max(1, int(delay)))
        content, _ = download(url)
    root = ElementTree.fromstring(content)
    if root.find("channel") is None:
        raise ValueError("Google News feed unavailable")
    for item in root.findall("./channel/item"):
        source = item.findtext("source") or ""
        title = (item.findtext("title") or "").removesuffix(" - " + source)
        article = link("", item.findtext("link"))
        if not article or not title:
            continue
        # News feeds often repeat the headline as the entire description.
        summary = text(BeautifulSoup(item.findtext("description") or "", "html.parser"))
        if summary.startswith(title):
            summary = summary[len(title):].removesuffix(source).strip()
        yield title, summary, article, source


def google_web(query):
    response = requests.get("https://serpapi.com/search.json", params={
        "engine": "google", "q": query, "hl": "en", "api_key": os.environ["SERPAPI_KEY"]
    }, timeout=20)
    response.raise_for_status()
    data = response.json()
    if "error" in data:
        raise ValueError("Google search failed")
    for hit in data.get("organic_results", []):
        url = link("", hit.get("link"))
        if url:
            yield hit.get("title") or "", hit.get("snippet") or "", url, hit.get("source") or ""


POST_SEPARATOR = re.compile(r"[\U0001F300-\U0001FAFF\u2300-\u23ff\u2600-\u27BF\ufe0f]+")


def headline(title):
    """Use the event phrase from a long social caption when possible."""
    title = POST_SEPARATOR.sub("\n", title).strip()
    if len(title) < 80 and "\n" not in title:
        return title
    for phrase in re.split(r"[\n!?]|(?<=\.)\s+", title):
        if TOPIC.search(phrase):
            phrase = re.sub(r"(?i)^.*?\b(?:join|registration is (?:officially )?open for|"
                            r"register now for|apply for|announcing)\s+(?:the )?", "", phrase.strip())
            return re.split(r"(?i), (?:brought|hosted|taking place)|\s+(?:on|from) \d", phrase)[0][:100]
    return " ".join(title.split())[:100]


def google_search(query):
    hits = google_web(query) if os.getenv("SERPAPI_KEY") else google_news(query)
    for title, summary, url, source in hits:
        body = "\n".join(filter(None, (title, summary)))
        if re.search(r"(?i)\b(?:congratulations|won|recap|thank you|last week|wrapped up)\b", body):
            continue
        # Social posts often use emoji as field separators and URLs as calls to action.
        caption = re.sub(r"https?://\S+", "", body)
        caption = POST_SEPARATOR.sub("\n", caption).strip()
        event = announcement("", caption, url, review=True)
        if event:
            event.title = headline(title) or headline(caption)
            event.description = (summary or title)[:750]
            if not event.location and event.mode != "Remote" and (abroad := ABROAD.search(caption)):
                if re.search(r"(?i)\b(?:in.person|onsite|on.site|venue|held in|takes place in|comes to)\b", caption):
                    event.location = abroad.group()
                    if event.location.lower() == "york university":
                        event.country = "CA"
            if not event.location and (city := UK.search(caption)):
                event.location = city.group()
            if source:
                event.searches.append(source)
            yield event


def check_page(soup):
    heading = text(soup.title).casefold()
    if any(term in heading for term in ("just a moment", "access denied", "verify you are human",
                                        "sign in to", "log in to", "before you continue")):
        raise ValueError("Access or sign-in required")
    if not soup.select_one('script[type="application/ld+json"], time, h1') and len(text(soup.body or soup)) < 30:
        raise ValueError("Insufficient readable page content")


def collect(group, name, url):
    if group == "google":
        results = list(google_search(url))
        provider = "Google" if os.getenv("SERPAPI_KEY") else "Google News"
        for event in results:
            event.searches.insert(0, f"{provider} · {name}")
        return results
    content, base = download(url)
    if group == "calendars" and name in ("devpost", "hackclub"):
        parser = {"devpost": calendars.devpost, "hackclub": calendars.hackclub}[name]
        return list(parser(json.loads(content)))
    if group == "calendars":
        parser = {"quant": calendars.quant_list, "uk": calendars.hackathons_uk, "mlh": calendars.mlh}[name]
        return list(parser(soup_of(content), base))
    if any(token in content[:600].lower() for token in (b"<rss", b"<feed", b"<rdf:rdf")):
        return parse_feed(content, base, name)
    soup = soup_of(content)
    check_page(soup)
    return parse_page(soup, base, name)


def paced_search(name, query):
    # This queue has one worker, so the delay also spaces out failed requests.
    time.sleep(1.25)
    return collect("google", name, query)


def enrich(event, name):
    """Read event-level facts and eligibility from the linked listing."""
    body, url = download(event.sources[0])
    soup = soup_of(body)
    check_page(soup)
    if name == "quant":
        if not soup.select_one("article dt"):
            raise ValueError("No event details found")
        return calendars.quant_detail(event, soup)
    page = text(soup.select_one("main") or soup)
    if RESTRICTED.search(page):
        return False
    if "thank you for coming" in page[:300].lower():
        event.review.append("Organizer page still shows an earlier edition")
        return True
    event.eligibility = combine_criteria(event.eligibility, page_eligibility(soup))
    event.registration_url = registration_link(soup, url) or event.registration_url
    status = registration(page)
    if status != "Unknown":
        event.status = status
    duration = stated_duration(page[:1000])
    if duration:
        event.duration = duration
    details = parse_page(soup, url, "")
    for candidate in details:
        if candidate.start and candidate.start != event.start:
            event.review.append("Organizer and calendar dates differ")
            continue
        event.deadline = candidate.deadline or event.deadline
        event.eligibility = combine_criteria(event.eligibility, candidate.eligibility)
        event.description = candidate.description or event.description
        event.organizer = candidate.organizer or event.organizer
        if candidate.status != "Unknown":
            event.status = candidate.status
        break
    return True


def scan(config, today):
    events, notes = [], []
    successes = 0
    with ThreadPoolExecutor(max_workers=6) as pool, ThreadPoolExecutor(max_workers=1) as search_pool:
        jobs = []
        for group, entries in config.items():
            for name, source in entries.items():
                if group == "google":
                    job = search_pool.submit(paced_search, name, source)
                else:
                    job = pool.submit(collect, group, name, source)
                jobs.append((group, name, source, job))
        details = []
        for group, name, source, job in jobs:
            try:
                listings = job.result()
                if group == "calendars" and not listings:
                    raise ValueError("No calendar entries parsed")
            except ERRORS as error:
                if group == "google":
                    # Never put keys or provider request URLs in the report.
                    url = "https://www.google.com/search?" + urlencode({"q": source})
                    notes.append(Unchecked(f"Google · {name}", url, failure_reason(error)))
                else:
                    notes.append(Unchecked(name, link("", source), failure_reason(error)))
                continue
            successes += 1
            for event in listings:
                if group == "calendars" and len(event.sources) > 1:
                    if (event.end or event.start or today) < today:
                        continue
                    if name == "quant" or event.mode in ("Remote", "Hybrid") or UK.search(event.country or event.location):
                        details.append((event, event.sources[0], pool.submit(enrich, event, name)))
                        continue
                events.append(event)
        for event, source, job in details:
            try:
                if job.result():
                    events.append(event)
            except ERRORS as error:
                notes.append(Unchecked(event.title, source, failure_reason(error)))
                events.append(event)
    return group_events(events, today), list(dict.fromkeys(notes)), successes


def csv_value(value):
    if isinstance(value, list):
        value = " | ".join(value)
    if isinstance(value, str) and value.lstrip().startswith(("=", "-", "+", "@")):
        return "'" + value
    return value


def write_report(folder, events, notes, successes, provider=""):
    folder.mkdir(parents=True, exist_ok=True)
    template = Environment(loader=FileSystemLoader(ROOT), autoescape=True).get_template("report.html")
    html = template.render(matches=[e for e in events if not e.review], review=[e for e in events if e.review],
                           notes=notes, successes=successes, provider=provider,
                           timestamp=datetime.now().strftime("%d %b %Y, %H:%M"))
    if not successes:
        (folder / "failed.html").write_text(html, encoding="utf-8")
        return folder / "failed.html"
    rows = [asdict(event) for event in events]
    # Use the destination directory's inherited permissions on Windows.
    staging = folder / (".scan-" + uuid4().hex)
    staging.mkdir()
    files = ("events.csv", "events.json", "index.html")
    try:
        (staging / "index.html").write_text(html, encoding="utf-8")
        (staging / "events.json").write_text(json.dumps(rows, default=str, indent=2, ensure_ascii=False), encoding="utf-8")
        with (staging / "events.csv").open("w", encoding="utf-8-sig", newline="") as stream:
            writer = csv.DictWriter(stream, fieldnames=[field.name for field in fields(Event)])
            writer.writeheader()
            for row in rows:
                writer.writerow({k: csv_value(v) for k, v in row.items()})
        for filename in files:
            (staging / filename).replace(folder / filename)
    finally:
        for filename in files:
            (staging / filename).unlink(missing_ok=True)
        staging.rmdir()
    return folder / "index.html"


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--only", nargs="+", help="Source groups to include")
    parser.add_argument("--config", type=Path, default=ROOT / "sources.toml")
    parser.add_argument("--out", type=Path, default=ROOT / "report")
    parser.add_argument("--google", action="store_true", help="Include Google with selected groups (on by default)")
    parser.add_argument("--open", action="store_true", help="Open the completed report")
    args = parser.parse_args()
    try:
        config = tomllib.loads(args.config.read_text(encoding="utf-8-sig"))
    except (OSError, ValueError) as error:
        parser.error(str(error))
    if args.only:
        if args.google:
            args.only.append("google")
        missing = set(args.only) - set(config)
        if missing:
            parser.error("Unknown groups: " + ", ".join(sorted(missing)))
        config = {name: config[name] for name in dict.fromkeys(args.only)}
    if not config or not all(isinstance(group, dict) and group and all(isinstance(v, str) for v in group.values())
                             for group in config.values()):
        parser.error("Expected TOML groups containing named URLs or queries")
    print(f"Checking {sum(map(len, config.values()))} sources...", flush=True)
    provider = ""
    if "google" in config:
        provider = "Google via SerpApi" if os.getenv("SERPAPI_KEY") else "Google News RSS"
        print(f"Running {len(config['google'])} searches via {provider}", flush=True)
    events, notes, successes = scan(config, date.today())
    path = write_report(args.out, events, notes, successes, provider).resolve()
    review = sum(bool(e.review) for e in events)
    print(f"{len(events) - review} matches, {review} for review, {len(notes)} source warnings\n{path}")
    if args.open:
        webbrowser.open(path.as_uri())
    if not successes:
        print("All sources failed. Previous report preserved.", file=sys.stderr)
        return 1
    return 0


if __name__ == "__main__":
    sys.exit(main())

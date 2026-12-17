"""Extract event listings from organizer pages, search hits and public feeds."""

import json
import re
from datetime import date
from xml.etree import ElementTree

from bs4 import BeautifulSoup

from events import (ABROAD, MONTH, Event, RESTRICTED, TOPIC, UK, combine_criteria, dates,
                    elapsed, link, registration, stated_duration)


def text(node):
    return " ".join(node.stripped_strings) if node else ""


def clean(value):
    if isinstance(value, dict):
        return clean(value.get("name", ""))
    if isinstance(value, list):
        return ", ".join(filter(None, map(clean, value)))
    return " ".join(str(value or "").split())


def html_text(value):
    return text(BeautifulSoup(clean(value), "html.parser"))


def iso_day(value):
    try:
        return date.fromisoformat(clean(value)[:10])
    except ValueError:
        return None


def participation(value):
    if re.search("mixed|hybrid", value, re.I):
        return "Hybrid"
    if re.search(r"onlineevent|virtuallocation|remote|virtual|online", value, re.I):
        return "Remote"
    if re.search(r"in.person|offline|physical|onsite", value, re.I):
        return "In person"
    return ""


def address(place):
    if isinstance(place, list):
        place = next((item for item in place if isinstance(item, dict) and item.get("address")), {})
    if not isinstance(place, dict):
        return clean(place), ""
    data = place.get("address") or {}
    if not isinstance(data, dict):
        return clean(data), ""
    parts = [clean(place), clean(data.get("streetAddress")), clean(data.get("addressLocality"))]
    return ", ".join(dict.fromkeys(filter(None, parts))), clean(data.get("addressCountry"))


def structured_event(item, base, organizer):
    title = clean(item.get("name"))
    description = html_text(item.get("description"))
    if not TOPIC.search(f"{title} {description[:250]}") or "Cancelled" in clean(item.get("eventStatus")):
        return None
    if RESTRICTED.search(description):
        return None
    start, end = clean(item.get("startDate")), clean(item.get("endDate"))
    place = item.get("location")
    location, country = address(place)
    mode = participation(clean(item.get("eventAttendanceMode")))
    if not mode:
        mode = participation(str(place.get("@type", "")) if isinstance(place, dict) else location)
    offers = item.get("offers") or {}
    if isinstance(offers, list):
        offers = offers[0] if offers else {}
    if not isinstance(offers, dict):
        offers = {}
    available = clean(offers.get("availability")).split("/")[-1]
    status = {"InStock": "Open", "SoldOut": "Closed", "OutOfStock": "Closed"}.get(available)
    event_url = link(base, item.get("url")) or base
    event = Event(title, list(dict.fromkeys([event_url, base])), iso_day(start), iso_day(end),
                  location, mode, country, elapsed(start, end) or stated_duration(description),
                  status or registration(description), iso_day(offers.get("validThrough")),
                  clean(item.get("organizer")) or organizer,
                  eligibility=combine_criteria(audience_criteria(item), eligibility(description)),
                  registration_url=link(base, offers.get("url")), description=description[:750],
                  schedule=" – ".join(filter(None, (start, end))), opens=iso_day(offers.get("validFrom")))
    if available == "PreOrder":
        event.status = "Upcoming"
    if "Postponed" in clean(item.get("eventStatus")):
        event.review.append("Postponed by organizer")
    return event


def json_events(data):
    if isinstance(data, dict):
        kinds = data.get("@type", [])
        if any(str(kind).endswith("Event") for kind in (kinds if isinstance(kinds, list) else [kinds])):
            yield data
        else:
            for key in ("@graph", "itemListElement", "item", "mainEntity", "event", "subEvent"):
                yield from json_events(data.get(key))
    elif isinstance(data, list):
        for item in data:
            yield from json_events(item)


def audience_criteria(item):
    audiences = item.get("audience") or []
    parts = []
    for audience in audiences if isinstance(audiences, list) else [audiences]:
        parts.append(clean(audience))
        if isinstance(audience, dict):
            parts.extend(clean(audience.get(key)) for key in ("audienceType", "geographicArea"))
            for key, label in (("requiredMinAge", "Minimum age"), ("requiredMaxAge", "Maximum age")):
                if audience.get(key) is not None:
                    parts.append(f"{label} {audience[key]}")
    if item.get("typicalAgeRange"):
        parts.append(f"Typical age range {item['typicalAgeRange']}")
    return combine_criteria(*parts)


CRITERION = re.compile(
    r"\b(?:open (?:only )?to|eligible (?:to|for)|eligibility|restricted to|limited to|"
    r"(?:applicants|participants|entrants|students|teams|members|you) (?:must|need to|should be|have to)|"
    r"(?:high school|university|college|undergraduate|postgraduate|full.time) students?|"
    r"students (?:only|enrolled|currently|from any)|for @?\w+ students|(?:minimum|maximum) age|aged? \d{1,2}\b|"
    r"years? (?:old|of age)|residents? of|residency|invite.only|beginners? welcome|"
    r"team size|teams? (?:of|up to \d+|can have|may have)|solo or|individuals? (?:only|or))\b", re.I)
ELIGIBILITY_HEADING = re.compile(
    r"(?i)^(?:eligibility(?: criteria| requirements)?|who (?:can|may) (?:apply|enter|join|attend|participate|compete)"
    r"|who is eligible|team size|(?:minimum|maximum) age|age requirements?|entry requirements?)\s*[:?]?$")


def eligibility(body):
    """Collect distinct entry conditions, including answers to FAQ headings."""
    parts = []
    heading = ""
    for line in body.splitlines():
        line = " ".join(line.split())
        if not line or not re.search(r"\w", line):
            continue
        if ELIGIBILITY_HEADING.fullmatch(line):
            heading = line.rstrip("?:")
            continue
        for sentence in re.split(r"(?<=[.!?])\s+|\s*\|\s*", line):
            if heading or CRITERION.search(sentence):
                if heading.lower() in ("team size", "minimum age", "maximum age"):
                    sentence = f"{heading} {sentence}"
                parts.append(sentence[:350])
            heading = ""
    return combine_criteria(*parts)


DEADLINE = re.compile(r"(?i)\b(?:(?:applications?|registration|sign.?ups?|entries) (?:deadline|close[sd]?|ends?)|"
                      r"deadline|apply by|register by)\s*(?:on |is )?[:\-]?\s*")
REMOTE = re.compile(r"(?i)\b(?:fully remote|online|virtual|remote)\b(?! (?:registration|application|qualifier|round|sign.up|form))")
VENUE = re.compile(r"(?i)\b(?:(?:venue|location|where)\s*[:\-]\s*|held (?:at|in) )([^|.\n]{2,90})")


def announcement(title, body, url, organizer="", *, review=False):
    """Keep snippets and free-text evidence separate from structured listings."""
    combined = f"{title}\n{body}"
    if RESTRICTED.search(combined):
        return None
    if not TOPIC.search(combined) or re.search(
            r"(?i)\b(?:recap|highlights|winners announced|has ended|finished|past events)\b", title):
        return None
    deadline = None
    if match := DEADLINE.search(combined):
        value = re.split(r"[\n|;.!]", combined[match.end():], maxsplit=1)[0]
        deadline = dates(value[:24])[0]
        if deadline:
            combined = combined[:match.start()] + combined[match.end() + len(value):]
    start, end = dates(combined)
    if not start:
        # An edition year in the heading can complete a nearby yearless range.
        years = set(re.findall(r"\b20\d\d\b", combined[:180]))
        span = re.search(rf"\b\d{{1,2}}(?:st|nd|rd|th)?\s*[-–]\s*\d{{1,2}}(?:st|nd|rd|th)? {MONTH}\b",
                         combined[:180], re.I)
        if span and len(years) == 1:
            start, end = dates(span.group() + " " + years.pop())
            review = True
    status = registration(combined)
    if not start and not deadline and status not in ("Open", "Upcoming", "Waitlist"):
        return None
    venue = VENUE.search(combined)
    location = venue.group(1).strip() if venue else ""
    if not location and (city := UK.search(title)):
        location = title if ABROAD.search(title) and len(title) < 90 else city.group()
    mode = ""
    if re.search(r"(?i)\bhybrid\b", combined):
        mode = "Hybrid"
    elif REMOTE.search(combined) and not re.search(r"(?i)\b(?:in.person|on.site|offline|no remote|not online)\b", combined):
        mode = "Remote"
    elif location:
        mode = "In person"
    event = Event(title[:160], [url], start, end, location, mode,
                  duration=stated_duration(body), status=status, deadline=deadline,
                  organizer=organizer, description=body[:750], eligibility=eligibility(combined))
    if review or not start or len(re.findall(r"\b20\d{2}\b", combined)) > 2 or re.search(
            r"(?i)provisional|tentative|to be confirmed", combined):
        event.review.append("Verify announcement with organizer")
    return event


def registration_link(node, base):
    for anchor in node.select("a[href]"):
        if re.fullmatch(r"(?i)(register|apply|sign up|join hackathon|get tickets)(?: now| here)?[! →↗]*", text(anchor)):
            return link(base, anchor["href"])
    return ""


def parse_page(soup, url, organizer):
    found = []
    for script in soup.select('script[type="application/ld+json"]'):
        try:
            data = json.loads(script.string or "")
        except (ValueError, RecursionError):
            continue
        for item in json_events(data):
            event = structured_event(item, url, organizer)
            if event:
                found.append(event)
    if found:
        if len(found) == 1 and len(soup.select("article")) <= 1:
            event = found[0]
            event.eligibility = combine_criteria(event.eligibility, page_eligibility(soup))
        return found
    for tag in soup.select("nav, footer, script, style, noscript"):
        tag.decompose()
    cards = soup.select("article, [data-event-card], .event-card, .event-item")
    for card in cards or [soup.select_one("main") or soup]:
        heading = card.select_one("h1,h2,h3,h4") or soup.title
        title = text(heading) or organizer
        body = "\n".join(card.stripped_strings)
        if not cards and not TOPIC.search(title):
            page_title = text(soup.title)
            if TOPIC.search(page_title) or re.search(r"(?i)hack|thon", page_title):
                title = page_title
            elif not (TOPIC.search(body[:240]) and dates(body[:240])[0]):
                continue
        if not title or re.search(r"(?i)\b(?:past events|highlights|thank you for coming)\b", body[:250]):
            continue
        anchor = heading.find("a", href=True) if heading else None
        source = link(url, anchor["href"]) if anchor else url
        event = announcement(title, body[:3200], source or url, organizer)
        if event:
            event.eligibility = combine_criteria(event.eligibility, page_eligibility(card))
            event.registration_url = registration_link(card, url)
            if url not in event.sources:
                event.sources.append(url)
            found.append(event)
    return found


def page_eligibility(soup):
    container = soup.select_one("main") or soup
    parts = [eligibility("\n".join(container.stripped_strings))]
    for heading in container.select("h2,h3,h4,h5,summary,dt,strong"):
        if not ELIGIBILITY_HEADING.fullmatch(text(heading)):
            continue
        answer = heading.find_next_sibling()
        if answer and answer.name in ("p", "ul", "ol", "dd", "div"):
            if answer.name in ("ul", "ol"):
                parts.extend(text(item)[:350] for item in answer.select("li"))
            elif len(text(answer)) <= 350:
                parts.append(text(answer))
    return combine_criteria(*parts)


def parse_feed(content, base, organizer):
    root = ElementTree.fromstring(content)
    events = []
    for item in root.findall(".//{*}item") + root.findall(".//{*}entry"):
        title = html_text(item.findtext("{*}title"))
        body = html_text(item.findtext("{*}description") or item.findtext("{*}summary")
                         or item.findtext("{*}content") or item.findtext("{*}group/{*}description"))
        anchor = item.find("{*}link")
        url = link(base, anchor.get("href") or anchor.text) if anchor is not None else ""
        event = announcement(title, body, url or base, organizer, review=True)
        if event:
            events.append(event)
    return events

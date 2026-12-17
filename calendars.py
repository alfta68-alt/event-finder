"""Adapters for public calendars that use their own listing formats."""

import re

from events import ABROAD, RESTRICTED, UK, Event, dates, elapsed, link, registration, stated_duration
from pages import iso_day, participation, text


def hackathons_uk(soup, url):
    for card in soup.select("[data-event-card]"):
        title = text(card.select_one("h4"))
        fields = list(card.stripped_strings)
        if title not in fields or not card.select_one("a[href]"):
            continue
        details = fields[fields.index(title) + 1:]
        if len(details) < 2:
            continue
        schedule, location = details[:2]
        start, end = dates(schedule)
        mode = participation(" ".join(fields[:fields.index(title)]))
        website = link(url, card.select_one("a[href]")["href"])
        yield Event(title, [website, url] if website else [url], start, end or start,
                    location, mode, "GB", topic="Hackathon", schedule=schedule)


def mlh(soup, url):
    for card in soup.select('a[itemtype$="/Event"]'):
        fields = {node["itemprop"]: node["content"] for node in card.select("meta[itemprop][content]")}
        title = text(card.select_one("h4,h3,h2"))
        start, end = fields.get("startDate", ""), fields.get("endDate", "")
        website = link(url, fields.get("url") or card.get("href"))
        mode = participation(fields.get("eventAttendanceMode", ""))
        location = text(card.select_one('[itemprop="location"] [itemprop="name"]'))
        yield Event(title, [website, url] if website else [url], iso_day(start), iso_day(end),
                    location, mode, fields.get("addressCountry", ""), elapsed(start, end),
                    topic="Hackathon", schedule=" – ".join(filter(None, (start, end))))


def hackclub(data):
    for item in data:
        website = link("", item.get("website"))
        if not website or not item.get("start") or not item.get("end"):
            continue
        start, end = item["start"], item["end"]
        mode = "In person"
        if item.get("hybrid"):
            mode = "Hybrid"
        elif item.get("virtual"):
            mode = "Remote"
        yield Event(item["name"], [website, "https://hackathons.hackclub.com/"],
                    iso_day(start), iso_day(end), item.get("city") or "", mode,
                    item.get("countryCode") or "", elapsed(start, end), topic="Hackathon",
                    schedule=f"{start} – {end}", eligibility="High school hackathon · check organizer rules")


def devpost(data):
    for item in data["hackathons"]:
        location = (item.get("displayed_location") or {}).get("location", "")
        mode = participation(location) or "In person"
        schedule = item.get("submission_period_dates") or ""
        start, end = dates(schedule)
        website = link("", item.get("url"))
        if not website:
            continue
        topics = [theme["name"] for theme in item.get("themes", [])]
        status = {"open": "Open", "upcoming": "Upcoming", "ended": "Closed"}.get(item.get("open_state"), "Unknown")
        if item.get("invite_only"):
            status = "Invite only"
        yield Event(item["title"], [website, "https://devpost.com/hackathons"], start, end,
                    location, mode, status=status, organizer=item.get("organization_name") or "",
                    topic=", ".join(topics) or "Hackathon", schedule="Submissions " + schedule,
                    eligibility=item.get("eligibility_requirement_invite_only_description") or "",
                    registration_url=website if status == "Open" else "")


def quant_list(soup, url):
    for card in soup.select(".challenge-entry .challenge-row[href]"):
        title = text(card.select_one("strong"))
        description = text(card.select_one("em"))
        location = text(card.select_one(".track-cell small"))
        status = text(card.select_one(".status"))
        if not re.search(r"competition|challenge|invitational|hackathon|quantathon|algothon|championship|contest|tournament",
                         title + " " + description, re.I):
            continue
        if RESTRICTED.search(text(card)) or re.search(r"(?i)fellowship|forecasting|capital allocation|"
                                                     r"crypto|live trading|discovery program|real capital|"
                                                     r"immersion|sneak peek|early-career", text(card)):
            continue
        if re.search(r"(?i)closed|watch next|ended|archived", status):
            continue
        mode = participation(location)
        if mode == "In person" and ABROAD.search(location) and not UK.search(location):
            continue
        website = link(url, card["href"])
        if website:
            yield Event(title, [website, url], location=location, mode=mode,
                        organizer=text(card.select_one(".challenge-main small")),
                        topic="Trading & quant", description=description,
                        eligibility=text(card.select_one(".eligibility")).removeprefix("Eligibility").strip(),
                        duration=stated_duration(description), status=registration(status))


def quant_detail(event, soup):
    facts = {text(dt): text(dt.find_next_sibling("dd")) for dt in soup.select("article dt")}
    event.schedule = facts.get("Event / session", "")
    # Regional sessions sometimes share one listing and have different dates.
    sessions = event.schedule.split(" · ")
    uk_sessions = [s for s in sessions if UK.search(s) and dates(s)[0]]
    if len(uk_sessions) == 1 and any(ABROAD.search(s) and dates(s)[0] for s in sessions):
        event.schedule = uk_sessions[0]
        event.location = UK.search(event.schedule).group()
        event.review.append("Check regional application deadline")
    event.start, event.end = dates(event.schedule)
    event.deadline = dates(facts.get("Registration deadline", ""))[0]
    event.submission_deadline = dates(facts.get("Submission deadline", ""))[0]
    if event.status == "Unknown" and facts.get("Entry availability") == "Accepting entries":
        event.status = "Open"
    event.eligibility = text(soup.select_one("#eligibility-title + p")) or event.eligibility
    if facts.get("Team"):
        event.eligibility += " · " + facts["Team"]
    if facts.get("Cost / staking"):
        event.eligibility += " · " + facts["Cost / staking"]
    for anchor in soup.select("article a[href]"):
        if "official source" in text(anchor).lower():
            source = link(event.sources[0], anchor["href"])
            if source:
                event.sources.insert(0, source)
            break
    if re.search(r"(?i)stake required|entry fee required|real.money|deposit required|live capital",
                 facts.get("Cost / staking", "")):
        return False
    if event.mode == "Hybrid" and re.search("offline|final|on.site|demo day", event.location, re.I):
        if ABROAD.search(event.location) and not UK.search(event.location):
            return False
    return True

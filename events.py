"""Common event fields and rules applied across all sources."""

import re
from dataclasses import dataclass, field
from datetime import date, datetime
from urllib.parse import parse_qsl, urlencode, urljoin, urlsplit, urlunsplit


def link(base, href):
    """Keep only web links and remove common tracking parameters."""
    if not isinstance(href, str) or not href.strip():
        return ""
    try:
        parts = urlsplit(urljoin(base, href.strip()))
        if parts.scheme not in ("http", "https") or not parts.hostname or parts.username:
            return ""
        query = [(k, v) for k, v in parse_qsl(parts.query, keep_blank_values=True)
                 if not k.lower().startswith(("utm_", "fbclid", "gclid"))]
        return urlunsplit(parts._replace(query=urlencode(query)))
    except ValueError:
        return ""


MONTH = r"(?:Jan|Feb|Mar|Apr|May|Jun|Jul|Aug|Sep|Oct|Nov|Dec)[a-z]*"
DAY = r"\d{1,2}"
FULL_DATE = rf"(?:20\d\d-\d\d-\d\d|{DAY} {MONTH} 20\d\d|{MONTH} {DAY} 20\d\d)"
DATE_RANGE = re.compile(
    rf"\b({FULL_DATE}|{DAY} {MONTH}|{MONTH} {DAY}|{DAY})"
    rf" *(?:-|to|through) *({FULL_DATE}|{DAY} 20\d\d)\b", re.I)
SINGLE_DATE = re.compile(rf"\b{FULL_DATE}\b", re.I)


def parse_day(value):
    value = re.sub(r"([a-zA-Z]{3})[a-zA-Z]+", r"\1", value)
    for fmt in ("%Y-%m-%d", "%d %b %Y", "%b %d %Y"):
        try:
            return datetime.strptime(value, fmt).date()
        except ValueError:
            pass
    return None


def dates(text):
    """Parse explicit years only. Support shared months and year boundaries."""
    clean = re.sub(r"(?<=\d)(st|nd|rd|th)\b|,", "", text, flags=re.I)
    clean = " ".join(clean.replace("–", "-").replace("—", "-").replace(" of ", " ").split())
    match = DATE_RANGE.search(clean)
    if match:
        left, right = match.groups()
        if re.fullmatch(r"\d{1,2} 20\d\d", right):
            right = left.split()[0] + " " + right
        end = parse_day(right)
        if end:
            if left.isdigit():
                left += " " + end.strftime("%b")
            start = parse_day(left)
            if not start:
                start = parse_day(f"{left} {end.year}")
                if start and start.month > end.month:
                    start = parse_day(f"{left} {end.year - 1}")
            if start and start <= end:
                return start, end
        return None, None
    days = SINGLE_DATE.findall(clean)
    if len(days) == 2 and re.search(r"(?i)qualifiers?.+finals?", clean):
        return parse_day(days[0]), parse_day(days[1])
    return (parse_day(days[0]), None) if days else (None, None)


def elapsed(start, end):
    if "T" not in start or "T" not in end:
        return ""
    try:
        minutes = int((datetime.fromisoformat(end) - datetime.fromisoformat(start)).total_seconds() / 60)
    except (TypeError, ValueError):
        return ""
    if minutes <= 0:
        return ""
    hours, minutes = divmod(minutes, 60)
    days = 0
    if hours >= 72:
        days, hours = divmod(hours, 24)
    units = [(days, "days"), (hours, "hr"), (minutes, "min")]
    return " ".join(f"{n} {unit}" for n, unit in units if n)


def stated_duration(text):
    match = re.search(r"\b(\d{1,3})[ -]?(hours?|hrs?|days?|weeks?)\b", text, re.I)
    if match:
        count, unit = match.groups()
        unit = unit.lower().rstrip("s")
        return f"{count} {unit}" + ("s" if count != "1" else "")
    return ""


def registration(text):
    if re.search(r"(?i)sold out|fully booked|(?:applications?|registration|entries|sign.?ups?|tickets)"
                 r" (?:are |is |have |has |now )*(?:closed|ended|unavailable)", text):
        return "Closed"
    if re.search(r"(?i)wait[ -]?list", text):
        return "Waitlist"
    if re.search(r"(?i)(registration|applications?|sign.?ups?) (?:will open|opens\b|opening|open (?:soon|on ))|"
                 r"pre-registration open|tickets go live|registration coming soon", text):
        return "Upcoming"
    if re.search(r"(?i)(?:registration|applications|entries|sign.?ups|tickets) (?:are |is |now )*"
                 r"(?:officially )?(?:open\b|live\b|available\b)|(?:register|apply|sign up|join) now|accepting (?:applications|entries)", text):
        return "Open"
    return "Unknown"


UK = re.compile(r"\b(?:UK|GB|GBR|United Kingdom|England|Scotland|Wales|Northern Ireland|"
                r"London|Edinburgh|Glasgow|Cardiff|Belfast|Southampton|Birmingham|Manchester|"
                r"Oxford|Cambridge|Bristol|Nottingham|Leeds|Warwick|Liverpool|Newcastle|"
                r"Brighton|Sheffield|Lancaster|Exeter|Durham|Bath|Coventry|Canterbury|(?<!New )York)\b", re.I)
ABROAD = re.compile(r"\b(?:USA?|Canada|Ontario|Massachusetts|MA|Alabama|New York|NYC|"
                    r"Chicago|Miami|Toronto|Singapore|India|Dubai|Paris|Dublin|Amsterdam|"
                    r"Germany|France|Australia|Sydney|Delhi|Mumbai|Munich|Hong Kong|Zurich|Zürich|"
                    r"York University|Abu Dhabi|Ilorin|Hyderabad|Bangkok)\b", re.I)
RESTRICTED = re.compile(
    r"\b(?:adults? only|(?:18|19|21)\s*\+(?!\w)|(?:at least|minimum age(?: of)?|aged?|must be)[: ]+(?:18|19|21)\b|"
    r"(?:18|19|21) (?:years? (?:of age |old )?)?(?:and|or) (?:above|older|over)|"
    r"(?:must be|aged?) (?:over|older than) (?:17|18|21)\b|"
    r"age of majority|gambling|betting|casino|prediction markets?|sportsbook|"
    r"real[- ]money|live trading account|funded accounts?|minimum deposit|crypto trading|"
    r"poker\w*|kalshi|polymarket|perpetual futures|AUM allocations)(?!\w)", re.I)
TOPIC = re.compile(r"hackathon|datathon|algothon|quantathon|game jam|battlecode|"
                   r"(?:trading|quant(?:itative)?|coding|programming|finance|market.making|"
                   r"data science|machine learning).{0,45}(?:challenge|contest|competition|invitational|tournament|championship)", re.I)


def combine_criteria(*values):
    criteria = []
    for value in values:
        for part in value.split(" · "):
            part = " ".join(part.split()).strip(" .")
            if part and part.casefold() not in {item.casefold() for item in criteria}:
                criteria.append(part)
    return " · ".join(criteria)


@dataclass
class Event:
    title: str
    sources: list[str]
    start: date | None = None
    end: date | None = None
    location: str = ""
    mode: str = ""
    country: str = ""
    duration: str = ""
    status: str = "Unknown"
    deadline: date | None = None
    organizer: str = ""
    topic: str = ""
    eligibility: str = ""
    registration_url: str = ""
    description: str = ""
    schedule: str = ""
    submission_deadline: date | None = None
    opens: date | None = None
    review: list[str] = field(default_factory=list)
    searches: list[str] = field(default_factory=list)

    def classify(self, today):
        text = " ".join([self.title, self.description, self.eligibility, self.location, self.schedule])
        if not self.title or RESTRICTED.search(text) or re.search(r"\b(cancelled|canceled)\b", text, re.I):
            return False
        last = self.end or self.start
        if (last and last < today) or (self.submission_deadline and self.submission_deadline < today):
            return False
        if self.deadline and self.deadline < today:
            self.status = "Closed"
        elif self.opens and self.opens > today:
            self.status = "Upcoming"
        if not self.start:
            self.review.append("Event date unconfirmed")
        if re.search(r"provisional|tentative|to be confirmed", self.schedule, re.I):
            self.review.append("Provisional schedule")
        if self.end and self.start and self.end < self.start:
            self.review.append("Dates conflict")
        if not self.duration and self.start and self.end and self.end >= self.start:
            days = (self.end - self.start).days + 1
            self.duration = "1 day" if days == 1 else f"{days} calendar days"
        if not self.topic:
            self.topic = "Trading & quant" if re.search("quant|trading|algothon", text, re.I) else "Hackathon"

        uk = bool(UK.search(self.country or self.location))
        foreign = bool(self.country and not uk) or bool(ABROAD.search(self.location))
        required_trip = re.search(
            r"(?:in.person|on.site|offline|physical) (?:grand )?final(?:e|s)?\b|"
            r"(?:must|mandatory|required).{0,40}(?:attend in person|travel|on.site)|"
            r"finals? (?:will be |held )?(?:in person|on.site|in [A-Z])", text, re.I)
        if required_trip:
            if foreign or ABROAD.search(text):
                return False
            if not uk:
                self.review.append("Check travel for the final")
        if self.mode == "Hybrid" and re.search(
                r"(?i)(?:fully|entirely|all rounds) (?:online|remote)|(?:complete|participate|compete) (?:fully )?remotely",
                text) and not required_trip:
            self.mode = "Remote"
        if self.mode == "Remote" and not required_trip:
            return True
        if foreign and uk and not self.country:
            self.review.append("Check which venue applies")
        elif foreign:
            if self.mode != "Hybrid":
                return False
            self.review.append("Confirm fully remote participation")
        elif not uk:
            self.review.append("Confirm UK venue or remote participation")
        elif not self.mode:
            self.mode = "In person"
        return True


def group_events(items, today):
    """Combine exact editions and flag discrepancies before applying listing rules."""
    groups = []
    for event in items:
        title = re.sub(r"\W+", "", event.title.casefold())
        for key, other in groups:
            same_url = event.sources[0].rstrip("/") == other.sources[0].rstrip("/")
            same_series = key == title or (
                same_url and event.start and (title.startswith(key) or key.startswith(title)))
            if event.start != other.start or not same_series:
                continue
            if not event.start and not same_url:
                continue
            other.eligibility = combine_criteria(other.eligibility, event.eligibility)
            other.searches.extend(name for name in event.searches if name not in other.searches)
            for name in ("end", "mode", "country", "location", "deadline", "submission_deadline", "opens", "status", "duration",
                         "registration_url", "organizer", "schedule", "description", "topic"):
                value, old = getattr(event, name), getattr(other, name)
                if not value or value == "Unknown":
                    continue
                if not old or old == "Unknown":
                    setattr(other, name, value)
                elif old != value and name in ("end", "mode", "country", "deadline", "status", "location"):
                    other.review.append(f"Conflicting {name} listings")
            other.sources.extend(url for url in event.sources if url not in other.sources)
            other.review.extend(event.review)
            break
        else:
            groups.append((title, event))
    results = [event for _, event in groups if event.classify(today)]
    for event in results:
        criteria = event.eligibility or "Not stated in the available listing"
        description = re.split(r"(?:^|\n\n)Eligibility — ", event.description)[0].strip()
        event.description = f"{description}\n\nEligibility — {criteria}".strip()
    return sorted(results, key=lambda e: (bool(e.review), e.status != "Open", e.start or date.max, e.title))

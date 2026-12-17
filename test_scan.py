"""Offline regression checks for event extraction, filtering and reporting."""

import csv
import json
import unittest
from datetime import date
from pathlib import Path
from unittest.mock import patch
from uuid import uuid4

from bs4 import BeautifulSoup

import calendars
import scan
from events import Event, dates, group_events, registration
from pages import announcement, parse_feed, parse_page

TODAY = date(2027, 1, 1)
START = date(2027, 2, 6)
URL = "https://example.org/events"


class EventTests(unittest.TestCase):
    def test_dates(self):
        for schedule in ("6–7 February 2027", "Feb 6 - 7, 2027", "6th Feb 2027 - 7th Feb 2027"):
            self.assertEqual(dates(schedule), (START, date(2027, 2, 7)))
        self.assertEqual(dates("Dec 31 – Jan 1, 2027"), (date(2026, 12, 31), TODAY))
        self.assertEqual(dates("6 February"), (None, None))

    def test_venue_and_eligibility(self):
        for location, mode, description, expected in [
            ("Manchester", "In person", "", "match"),
            ("Toronto", "In person", "", "skip"),
            ("Paris", "Remote", "", "match"),
            ("Paris", "Hybrid", "All rounds online or on site", "match"),
            ("Paris", "Hybrid", "", "review"),
            ("", "Remote", "Mandatory in-person final in Paris", "skip"),
            ("", "Remote", "Participants must be 18 or over", "skip"),
            ("", "Remote", "Entry is 18+", "skip"),
            ("", "", "Venue TBC", "review"),
        ]:
            event = Event("Hackathon", [URL], START, location=location, mode=mode, description=description)
            results = group_events([event], TODAY)
            actual = "skip" if not results else "review" if event.review else "match"
            self.assertEqual(actual, expected, (location, description))
        abroad = Event("Hackathon", [URL], START, location="London", country="CA", mode="In person")
        self.assertFalse(group_events([abroad], TODAY))

    def test_edition_merge_and_conflict(self):
        first = Event("Data Hackathon", [URL], START, mode="Remote", status="Open")
        copy = Event("Data Hackathon", [URL + "/2"], START, mode="Remote", status="Closed")
        later = Event("Data Hackathon", [URL], date(2028, 1, 1), mode="Remote")
        past = Event("Old Hackathon", [URL], date(2026, 2, 1), mode="Remote")
        self.assertEqual(group_events([first, copy, later, past], TODAY), [later, first])
        self.assertEqual(first.sources, [URL, URL + "/2"])
        self.assertIn("Conflicting status listings", first.review)

    def test_status_and_deadline(self):
        self.assertEqual(registration("Registration opens next month"), "Upcoming")
        self.assertEqual(registration("Registration closed. Apply now"), "Closed")
        self.assertEqual(registration("Dates announced"), "Unknown")
        event = announcement("Online quant competition", "Registration open\nApply by 2 Dec 2026\n6 Feb 2027", URL)
        self.assertEqual(event.start, START)
        self.assertEqual(group_events([event], TODAY)[0].status, "Closed")

    def test_old_edition_with_year_in_heading(self):
        event = announcement("Student Hackathon", "14th-15th November\nHackathon 2026\nSign up now", URL)
        self.assertEqual(event.end, date(2026, 11, 15))
        self.assertFalse(group_events([event], TODAY))


class SourceTests(unittest.TestCase):
    def test_google_feed_retries_short_rate_limit(self):
        response = scan.requests.Response()
        response.status_code = 429
        response.headers["Retry-After"] = "3"
        error = scan.requests.HTTPError(response=response)
        with patch("scan.time.sleep") as sleep, patch("scan.download", side_effect=[
                error, (b"<rss><channel /></rss>", URL)]):
            self.assertEqual(list(scan.google_news("hackathon")), [])
        sleep.assert_called_once_with(3)

    def test_default_open_runs_every_query_and_feed(self):
        config = {"google": {"clubs": "hackathon", "social": "site:instagram.com hackathon"},
                  "social": {"club feed": URL}}
        with patch("sys.argv", ["scan.py", "--open"]), patch("scan.tomllib.loads", return_value=config), \
                patch("scan.collect", return_value=[]) as collect, patch("scan.write_report") as write, \
                patch("scan.webbrowser.open") as browser, patch("builtins.print"), patch("scan.time.sleep"):
            self.assertEqual(scan.main(), 0)
        self.assertEqual({call.args for call in collect.call_args_list},
                         {(group, name, value) for group, entries in config.items() for name, value in entries.items()})
        write.assert_called_once()
        browser.assert_called_once()

    def test_keyless_search_merges_social_posts_and_extracts_criteria(self):
        feed = """<rss><channel><item><title>Online Student Hackathon, 6 Feb 2027.
                  Open to high school students. 👥 Team size: 2–4 members. - Instagram</title>
                  <source>Instagram</source><link>https://example.org/social</link></item>
                  <item><title>AI Hackathon on 7 Feb 2027. Apply now!</title>
                  <link>https://example.org/second</link></item></channel></rss>"""
        with patch.dict("os.environ", SERPAPI_KEY=""), patch("scan.time.sleep"), \
                patch("scan.download", return_value=(feed.encode(), URL)):
            events, notes, count = scan.scan({"google": {"instagram": "hackathon", "clubs": "student"}}, TODAY)
        self.assertEqual((len(events), len(notes), count), (2, 0, 2))
        event = next(event for event in events if event.sources[0].endswith("social"))
        self.assertIn("Team size: 2–4 members", event.description)
        self.assertIn("Open to high school students", event.eligibility)
        self.assertIn("Google News · clubs", event.searches)
        self.assertIn("Google News · instagram", event.searches)

    def test_eligibility_from_structured_audience_and_faq(self):
        data = {"@type": "Event", "name": "AI Hackathon", "startDate": "2027-02-06",
                "audience": {"audienceType": "Students", "requiredMinAge": 15}}
        html = f"""<script type="application/ld+json">{json.dumps(data)}</script>
                   <main><h2>Who can apply?</h2><p>UK residents only.</p>
                   <h3>Team size</h3><p>2 to 4</p></main>"""
        event, = group_events(parse_page(scan.soup_of(html.encode()), URL, "club"), TODAY)
        for criterion in ("Students", "Minimum age 15", "UK residents only", "Team size 2 to 4"):
            self.assertIn(criterion, event.description)

    def test_blocked_source_and_missing_detail(self):
        def download(url):
            if url == URL:
                return b"<title>Access denied</title>", url
            if url.endswith("calendar"):
                return b'{"hackathons":[{"url":"https://example.org/hack","title":"Build","displayed_location":{"location":"Online"}}]}', url
            raise scan.requests.Timeout()

        with patch("scan.download", side_effect=download):
            events, notes, count = scan.scan({"clubs": {"blocked": URL}, "calendars": {"devpost": URL + "/calendar"}}, TODAY)
        self.assertEqual(count, 1)
        self.assertEqual({note.url for note in notes}, {URL, "https://example.org/hack"})
        self.assertIn("Eligibility — Not stated", events[0].description)

    def test_regional_session(self):
        event = Event("Quant Challenge", [URL], location="New York City & London", mode="In person")
        html = """<article><dl><dt>Event / session</dt>
        <dd>25–27 Feb 2027 (NYC) · 15–17 Apr 2027 (London)</dd>
        <dt>Registration deadline</dt><dd>12 Jan 2027</dd></dl></article>"""
        self.assertTrue(calendars.quant_detail(event, BeautifulSoup(html, "html.parser")))
        self.assertEqual((event.location, event.start, event.deadline),
                         ("London", date(2027, 4, 15), date(2027, 1, 12)))
        self.assertTrue(event.review)

    def test_parallel_events_on_same_page(self):
        items = [Event(name, [URL], START, mode="Remote") for name in ("Maths Hackathon", "AI Hackathon")]
        self.assertEqual(len(group_events(items, TODAY)), 2)

    def test_structured_data(self):
        data = {"@graph": [{"@type": "Event", "name": "Student hackathon",
                            "startDate": "2027-02-06T12:00:00Z", "endDate": "2027-02-07T13:30:00+01:00",
                            "location": {"address": {"addressLocality": "Leeds", "addressCountry": "GB"}},
                            "organizer": {"name": "Computing Society"}, "url": "/event",
                            "offers": {"availability": "https://schema.org/InStock", "url": "/apply"}}]}
        soup = scan.soup_of(f'<script type="application/ld+json">{json.dumps(data)}</script>'.encode())
        event, = group_events(parse_page(soup, URL, ""), TODAY)
        self.assertEqual((event.status, event.duration, event.location), ("Open", "24 hr 30 min", "Leeds"))
        self.assertEqual(event.registration_url, "https://example.org/apply")
        self.assertFalse(event.review)

    def test_calendars(self):
        html = b'''<div data-event-card><a href="/uk"></a>Physical<h4>TechFest</h4>
            <p>6 Feb 2027 - 7 Feb 2027</p><span>Bristol</span></div>'''
        event, = group_events(calendars.hackathons_uk(scan.soup_of(html), URL), TODAY)
        self.assertEqual((event.duration, event.start, event.status), ("2 calendar days", START, "Unknown"))
        data = [{"title": "Open Build", "url": URL, "displayed_location": {"location": "Online"},
                 "submission_period_dates": "Dec 26, 2026 - Feb 7, 2027", "open_state": "open"}]
        event, = group_events(calendars.devpost({"hackathons": data}), TODAY)
        self.assertEqual((event.mode, event.status), ("Remote", "Open"))
        self.assertIsNone(event.deadline)

    def test_feed_and_google(self):
        feed = b"""<feed xmlns="http://www.w3.org/2005/Atom"><entry><title>AI Hackathon</title>
        <link href="/hack"/><summary>Online event 6 Feb 2027. Apply now.</summary></entry></feed>"""
        event, = parse_feed(feed, URL, "AI club")
        self.assertEqual((event.start, event.sources), (START, ["https://example.org/hack"]))
        with patch.dict("os.environ", SERPAPI_KEY="test"), patch("scan.requests.get") as get:
            get.return_value.json.return_value = {"organic_results": [
                {"title": "Maths hackathon", "snippet": "Online 6 Feb 2027", "link": URL + "?utm_source=a"}]}
            result, = scan.google_search("hackathon")
            self.assertEqual(result.sources, [URL])
            self.assertTrue(result.review)

    def test_partial_failure_and_exports(self):
        def download(url):
            if url != URL:
                raise ValueError("unavailable")
            return b"<main><h1>Online hackathon</h1>6 Feb 2027</main>", URL

        with patch("scan.download", side_effect=download):
            events, notes, count = scan.scan({"clubs": {"club": URL, "failed": URL + "/failed"}}, TODAY)
        self.assertEqual((len(events), len(notes), count), (1, 1, 1))
        events[0].title = "=2+2<script>alert()</script>"
        folder = Path("report") / uuid4().hex
        try:
            scan.write_report(folder, events, notes, count)
            html = BeautifulSoup((folder / "index.html").read_text("utf-8"), "html.parser")
            self.assertFalse(html.select("script"))
            self.assertEqual(len(html.select(".event summary")), 1)
            self.assertEqual(html.select_one("footer li a")["href"], URL + "/failed")
            self.assertIn("Eligibility", html.select_one("dd.description").text)
            self.assertEqual(scan.write_report(folder, [], notes, 0), folder / "failed.html")
            self.assertIn("failed", (folder / "failed.html").read_text("utf-8"))
            self.assertEqual(json.loads((folder / "events.json").read_text("utf-8"))[0]["start"], str(START))
            with (folder / "events.csv").open(encoding="utf-8-sig") as stream:
                self.assertTrue(next(csv.DictReader(stream))["title"].startswith("'="))
        finally:
            for filename in ("events.csv", "events.json", "index.html", "failed.html"):
                (folder / filename).unlink(missing_ok=True)
            folder.rmdir()

# Project context

Quant Event Finder is a Python 3.11+ public event scanner for educational trading and quant competitions and general hackathons. Run `py -3 scan.py --open` for a live report and `py -3 -m unittest -v` for offline checks.

- Run all configured Google and public social searches by default alongside calendars and organizer pages. Use Google News RSS without a key and SerpApi when configured. Combine all matches on one page, include eligibility in descriptions, and list unchecked sources at the bottom.
- Include UK in-person events and remote events from any country. For hybrid events outside the UK, require a way to complete the competition remotely. Keep ambiguous listings in a separate review section.
- Capture the event title, organizer, dates, registration deadline, participation format, venue or online details, eligibility, registration link, and supporting sources where available. Preserve unknowns and distinguish recurring editions when resolving duplicates.
- Keep the UI minimal. Show registration status, date, location and duration alongside each title. Keep extra information in expandable rows. Preserve source links and the CSV and JSON exports.
- Configure sources in `sources.toml`. Calendar adapters live in `calendars.py`, generic parsers in `pages.py`, and matching and eligibility rules in `events.py`. The CLI in `scan.py` renders `report.html`. Keep generated reports and provider keys local.
- Update the README user guide as features become available.

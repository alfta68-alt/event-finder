# Quant Event Finder

Quant Event Finder is a planned tool for discovering trading, algorithmic trading, and quantitative finance competitions and hackathons. It will cover in-person events in the UK and events that can be entered remotely from anywhere the organizer allows.

This repository currently contains the project brief and planned user guide. The scanner and report are pending implementation.

## Planned user guide

1. **Choose sources.** Start with an organizer watchlist and add university societies, trading firms, businesses, and event platforms you want to follow. Configure Google search access for broader discovery, including publicly indexed social posts.
2. **Run a scan.** The scanner will check the selected sources for upcoming events and open registration. It will group duplicate listings when it can identify the same edition and retain their source links.
3. **Open the report.** A single local browser page will show each event’s name, organizer, date, application deadline, format, venue or online details, eligibility, and registration link when available. Clear UK and remote matches will appear first. A review section will hold leads with missing or conflicting details.
4. **Check the organizer’s listing and export.** Follow the source link to verify dates, eligibility, and whether remote entrants can complete the event without travelling. Use the planned CSV or JSON export to track deadlines or work with the collected data.

## Planned source coverage

| Source | What to scan |
| --- | --- |
| Google | Web results for trading competitions, quant challenges, and relevant hackathons. |
| Social media | Public announcements indexed by Google and configurable public feeds where available. |
| Universities and societies | Event calendars and competition pages such as [Imperial AlgoSoc’s Algothon](https://algosoc.com/programmes/algothon) and [UCL Trading Society’s events](https://www.ucltrading.com/events). |
| Trading firms and businesses | Organizer pages such as [IMC Prosperity](https://prosperity.imc.com/) and [QuantConnect’s Quant League](https://www.quantconnect.com/league/). |
| Event platforms | Relevant public listings on platforms such as [Devpost](https://devpost.com/hackathons). |

## Event rules

- In-person events need a UK venue. Hybrid events outside the UK qualify when entrants can complete the competition remotely. A remote qualifier followed by a mandatory overseas final does not qualify.
- Preserve organizer eligibility requirements such as student status, age, region, and team size when available.
- Keep unknown fields blank or mark them as unknown. Keep ambiguous location, format, or dates in the review section.

See [AGENTS.md](AGENTS.md) for the project brief used by Codex agents.

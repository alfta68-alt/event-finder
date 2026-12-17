# Quant Event Finder

Quant Event Finder checks public listings for educational trading and quantitative finance competitions, coding contests, and general hackathons. It highlights UK venues and events that can be completed remotely. Each scan produces a local HTML report and two data exports.

## Run a scan

Use Python 3.11 or newer. From the repository folder in PowerShell, install the dependencies once and run the scanner.

```powershell
py -3 -m pip install -r requirements.txt
py -3 scan.py --open
```

On macOS or Linux, replace `py -3` with `python3`. Run the second command again to refresh the report. Omit `--open` to save the files without launching a browser.

## Read the results

- **Registration, date, location and duration** appear next to each event. Open events come first. Tick **Open for registration only** to hide other statuses.
- **Expand an event** to see its description, organizer, deadlines, format, registration link and sources. The description includes available eligibility criteria such as student status, minimum age, region and team size. Missing criteria are marked as unstated. Check the organizer’s latest terms and dates before applying. The scanner skips listings it identifies as adult-only, betting or real-money trading events.
- **Unknown** means the listing gave no clear registration status. **TBC** marks missing details. A duration in calendar days counts both the first and last date. Devpost rows explicitly show the submission period, which may extend beyond the build session.
- **Needs review** holds uncertain dates, provisional schedules, conflicting sources, unclear venues and unverified search or feed announcements. Past events drop out when the scanner can determine their end date.
- **Sources that could not be checked** lists inaccessible pages, failed searches and unreadable calendars at the bottom of the report. Each entry gives the source and reason. A detail page can fail even when its calendar provided a listing. If every source fails, the scanner writes `report/failed.html` and preserves the previous report.
- **CSV** and **JSON** include both matches and review items. The `review` field lists reasons. Each successful run replaces `report/index.html`, `report/events.csv` and `report/events.json`. Use `--out` to keep separate runs.

## Choose sources

[sources.toml](sources.toml) controls the scan. All groups run by default, including `google` and `social`. Dedicated adapters read [Hackathons UK](https://hackathons.org.uk/events/), [Hack Club](https://hackathons.hackclub.com/), [MLH](https://www.mlh.com/seasons/2027/events/), [Devpost](https://devpost.com/hackathons) and [Quant Challenges](https://quantchallenges.com/challenges). The scanner reads the configured listing pages, including the first page of recent open Devpost listings. It checks linked event pages for eligibility and registration details where available.

To scan only selected groups or use your own watchlist, run one of these commands.

```powershell
py -3 scan.py --only calendars --open
py -3 scan.py --only societies companies --out report/clubs-and-firms
Copy-Item sources.toml local.toml
py -3 scan.py --config local.toml --open
```

Edit the copy to add a public HTML page or RSS/Atom feed under a group such as `[societies]`. Give each URL a unique label. The scanner reads structured event data (JSON-LD), common event cards and announcement text. Pages that require JavaScript or sign-in may yield no entries. The `[calendars]` names select specific parsers, so put custom URLs in other groups.

```toml
[clubs]
"Example Computing Society" = "https://example.org/events"
"Example Maths Club" = "https://example.org/news.xml"
```

## Automatic Google and social search

`py -3 scan.py --open` runs every query in `[google]` and checks the public feeds in `[social]`. It opens one combined report. The **Needs review** section includes matching search leads, with the search name and publisher under **Found via** where available.

By default, searches use Google News RSS for recent public items from the past 45 days. If you set `SERPAPI_KEY`, the scanner automatically uses [SerpApi Google web search](https://serpapi.com/search-api) instead. Each configured query uses one results page per run and counts towards your SerpApi allowance when enabled.

Social queries cover public Instagram, LinkedIn, X, Facebook and YouTube results. Coverage depends on what the search provider indexes. Search leads use headlines and snippets, so eligibility or dates can be missing. Add society account names or site-specific searches in `[google]` and public RSS or Atom URLs in `[social]`. Run `py -3 scan.py --only google social --open` to check just these groups.

## Source watchlist

This broader directory includes extra sources you can add to the configuration. Past and overseas editions are references for finding future announcements. Apply the UK and remote rules to each edition.

### University societies, clubs, and social accounts

| Society or club | Pages and accounts to follow |
| --- | --- |
| Imperial AlgoSoc | [Events](https://algosoc.com/events), [Algothon](https://algosoc.com/programmes/algothon), [Instagram @ic.algosoc](https://www.instagram.com/ic.algosoc/), [LinkedIn](https://www.linkedin.com/company/icalgosoc/) |
| UCL Quant Society | [Students’ Union listing](https://studentsunionucl.org/clubs-societies/quant-society), [Instagram via the society’s Linktree](https://linktr.ee/uclquantsoc), [LinkedIn](https://uk.linkedin.com/company/ucl-quant-society) |
| UCL Trading Society | [Events](https://www.ucltrading.com/events), [Instagram @ucltradingsoc](https://www.instagram.com/ucltradingsoc/), [LinkedIn](https://www.linkedin.com/company/ucl-trading-soc/) |
| Warwick Quant Society | [Society website](https://warwickquant.com/), [LinkedIn](https://www.linkedin.com/company/warwick-quant) |
| Oxford Quantitative Trading Society | [Society website](https://www.oqts.org/), [OXDAQ competition rounds](https://www.oqts.org/oxdaq) |
| Cambridge University Trading Society | [Society website](https://cutsoc.org/), [Instagram @cutsoc_](https://www.instagram.com/cutsoc_/), [LinkedIn](https://www.linkedin.com/company/cambridge-university-tradingsociety/) |
| Imperial MathSoc | [Society website](https://imperialmathsoc.com/), [Instagram @icmathsoc](https://www.instagram.com/icmathsoc/), [X @MathSocIC](https://twitter.com/MathSocIC) |
| UCL Maths Society | [Society website](https://uclmathsoc.co.uk/), [Instagram @uclmaths](https://www.instagram.com/uclmaths/), [LinkedIn and other channels](https://linktr.ee/uclmaths), [Discord via the society website](https://uclmathsoc.co.uk/contacts/) |
| Oxford Invariants | [Society website](https://invariants.org.uk/), [Instagram @oxfordmathsoc](https://www.instagram.com/oxfordmathsoc/), [YouTube via Linktree](https://linktr.ee/the_invariants) |
| Cambridge Archimedeans | [Society website](https://archim.org.uk/), [YouTube](https://www.youtube.com/channel/UCdswONpWjfKTbpkBUP4fOyA) |
| Imperial DoCSoc | [Imperial College Union listing](https://www.imperialcollegeunion.org/activities/a-to-z/docsoc), [IC Hack](https://ichack.org/), [Instagram @ICDoCSoc](https://www.instagram.com/ICDoCSoc/), [Facebook](https://www.facebook.com/ICDocSoc), [X @ICDoCSoc](https://www.twitter.com/ICDoCSoc) |
| Imperial AI Society | [Society website](https://imperialaisoc.com/), [Instagram @imperial.aisoc](https://www.instagram.com/imperial.aisoc/), [LinkedIn](https://uk.linkedin.com/company/imperialaisociety) |
| Edinburgh CompSoc | [Society website](https://comp-soc.com/), [HackTheBurgh](https://hacktheburgh.com/), [Instagram @comp_soc](https://www.instagram.com/comp_soc/), [YouTube](https://www.youtube.com/channel/UCOEMTnIKR29AnSVVdLQZg3Q) |
| Manchester UniCS | [Students’ Union listing](https://manchesterstudentsunion.com/activities/view/unics), [GreatUniHack](https://greatunihack.com/), [Instagram @unics_hackathons](https://www.instagram.com/unics_hackathons/), [LinkedIn](https://www.linkedin.com/company/unics-hackathons/) |

Search Google for terms such as `site:instagram.com "quant hackathon"`, `site:linkedin.com/posts "trading competition" London`, or `site:ac.uk "hackathon" "registration"`. Check public event posts and organizer-linked channels for announcements. Use the organizer’s event page to confirm details from stories, reposts, or community discussions.

### Trading firms, banks, and other competition organizers

| Organizer | Programmes and pages to watch |
| --- | --- |
| Jane Street | [Programs and Events](https://www.janestreet.com/join-jane-street/programs-and-events/), [Estimathon](https://estimathon.com/about), [monthly puzzles](https://www.janestreet.com/puzzles/) |
| Hudson River Trading (HRT) | [Student Opportunities](https://www.hudsonrivertrading.com/student-opportunities/), [LinkedIn announcements](https://www.linkedin.com/company/hudson-river-trading/), [past Algo Arena with ETH Zürich’s VIS](https://vis.ethz.ch/en/events/1197/) |
| Squarepoint Capital | [Open Opportunities](https://www.squarepoint-capital.com/open-opportunities), [LinkedIn announcements](https://www.linkedin.com/company/squarepoint-capital/), [past Technical Aptitude Challenge in Singapore](https://nus.edu.sg/cfg/events/details/4430) |
| Citadel and Citadel Securities | [Datathons](https://www.citadel.com/careers/programs-and-events/datathons/), [Trading Invitational](https://www.citadelsecurities.com/careers/programs-and-events/the-trading-invitational/) |
| Two Sigma | [Kaggle partnership announcement](https://www.twosigma.com/articles/two-sigma-partners-with-kaggle/), [past Financial Modeling Challenge](https://www.kaggle.com/c/two-sigma-financial-modeling) |
| IMC | [Prosperity trading challenge](https://prosperity.imc.com/) |
| Optiver | [Campus events](https://www.optiver.com/join-us/events/) and Ready Trader Go announcements |
| Susquehanna (SIG) | [Retro Open algorithmic trading competition](https://retrotrading.app/open/), [Predictions Cup rules](https://predictionscup.com/rules/) |
| DRW | [Call Your Shot trading competition](https://www.drw.com/call-your-shot), [student opportunities](https://www.drw.com/work-at-drw/interns/) |
| WorldQuant | [International Quant Championship](https://www.worldquant.com/brain/iqc/) |
| G-Research | [Events calendar](https://www.gresearch.com/events/) for campus and partner announcements |
| QuantConnect | [Quant League](https://www.quantconnect.com/league/) |
| JPMorgan Chase | [Tech for Social Good](https://www.jpmorganchase.com/careers/explore-opportunities/programs/tfsg-hackathons), including Code for Good and Data for Good |
| Goldman Sachs | [EMEA student events](https://www.goldmansachs.com/careers/students/programs-and-internships/emea/future-possibilities-insight-event), [past India Hackathon on HackerRank](https://www.hackerrank.com/goldman-sachs-india-hackathon-2026) |
| UBS | [Global Coding Challenge programme story](https://www.ubs.com/global/en/careers/about-us/stories/2025/hacking-the-future.html) |
| Barclays | [Eagle Labs events](https://www.eventbrite.co.uk/o/28163909931) |
| Bloomberg | [Global Trading Challenge on Bloomberg for Education](https://portal.bloombergforeducation.com/trading_challenges/13) |
| CFA Institute | [Research Challenge](https://www.cfainstitute.org/insights/events/research-challenge) |

For firms with a general careers or events page, look for a specific challenge announcement and application page before adding an event.

### General hackathons and coding competitions

| Source | What to look for |
| --- | --- |
| [Hackathons UK](https://hackathons.org.uk/events/) and [Major League Hacking](https://www.mlh.com/seasons/2027/events/) | UK university hackathons and wider student listings. Check MLH’s [Global Hack Week](https://ghw.mlh.com/) for online events and the Hackathons UK [Discord community](https://hackuk.org/discord) and [Facebook page](https://facebook.com/hackathons.org.uk) for announcements. |
| UK student organizers | [Hack Cambridge](https://hackcambridge.com/), [OxHack](https://26.oxhack.net/), [DurHack](https://durhack.com/), [HackNotts](https://hacknotts.com/), [HackSheffield](https://hacksheffield.uk/), [KentHackIt](https://www.kenthackit.co.uk/), and [Imperial Battlecode](https://icbattlecode.co.uk/) |
| Open hackathon listings | [Devpost](https://devpost.com/hackathons), [Devfolio](https://devfolio.co/hackathons), [Luma Hackathons](https://luma.com/hackathons), and [Eventbrite UK](https://www.eventbrite.co.uk/d/united-kingdom/hackathon/) for software, AI, design, and other build events |
| Data and coding challenge platforms | [Kaggle](https://www.kaggle.com/competitions), [Zindi](https://zindi.world/competitions), [HackerEarth](https://www.hackerearth.com/challenges/), and [Reply Coding Challenges](https://challenges.reply.com/challenges/coding/how-it-works/) |
| Developer and themed events | [Google for Developers events](https://developers.google.com/events) and [NASA Space Apps Challenge](https://www.spaceappschallenge.org/resources/participant-faqs/) |
| Game jams | [Global Game Jam](https://globalgamejam.org/) and [itch.io jams](https://itch.io/jams) |

## Event rules

- In-person events need a UK venue. Hybrid events outside the UK qualify when entrants can complete the competition remotely. A remote qualifier followed by a mandatory overseas final does not qualify.
- Include general hackathons across topics such as software, AI, data science, civic tech, design, and games. Apply the same location and participation rules.
- Preserve organizer eligibility requirements such as student status, age, region, and team size when available.
- Keep unknown fields blank or mark them as unknown. Keep ambiguous location, format, or dates in the review section.

See [AGENTS.md](AGENTS.md) for the project brief used by Codex agents.

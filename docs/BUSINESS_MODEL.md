# Business Model: Cairo Microbus Map

Written 2026-11-29. Tags: **[S]** = sourced (link given, retrieved 2026-11-29 unless stated), **[A]** = our assumption, **[U]** = could not verify. Nothing here is audited; figures marked [A] are placeholders to be tested with buyers.

FX used: **1 USD = 53.4 EGP** (National Bank of Egypt quote 12 Nov 2026: 53.36 buy / 53.46 sell; bank quotes, not the CBE official rate) [S: [Arab Finance, 12 Nov 2026](https://arabfinance.com/en/News/newdetails/usd-egp-exchange-rates-hold-steady-at-egyptian-banks-on-november-12)]. The pound moved from ~47.7 (Feb 2026) to above 55 (late Oct 2026), so all USD figures swing by about 15% on FX alone [S: [Ahram](https://english.ahram.org.eg/News/580952.aspx)].

## 1. Who pays and why

| Payer | What they buy | Why they would pay | Evidence it can work | Realism |
|---|---|---|---|---|
| Governorate / Ministry of Transport / CTA / Transport for Cairo (B2G) | Data licence, route-planning and transit-desert analysis tool, annual refresh | Paratransit is invisible in official plans; Cairo has formal bodies but no authoritative network map | Digital Matatus data was claimed by Kenya's Ministry of Transport and used by UN-Habitat and ITDP for BRT planning [S: [MIT Atlas](https://atlasofpopulartransport.mit.edu/nairobi)] | Medium. Usually grant-funded, not budget-line |
| Navigation and ride-hailing apps (Google, Apple, Moovit, Uber, Careem) | GTFS feed or API | Coverage of the dominant mode | Google and Ma3Route consumed the Nairobi GTFS, at no stated price [S: same link] | Low for revenue. Google took Nairobi data free |
| Payment or fare-aggregation | Fee per digital fare | Cash-only paratransit | Metro already accepts Visa-based payment [S: [Ahram](https://english.ahram.org.eg/NewsContent/1/1235/558318/Egypt/Urban--Transport/Egypt-activates-Visabased-ticket-payments-across-C.aspx)]. No informal-sector precedent found [U] | Low. Needs driver adoption |
| Advertising | In-app ads, stop-level ads | Reach of commuters | None found [U] | Low. Small audience, low CPMs [A] |
| Drivers and cooperatives | Dispatch, load, route tools | Fill-and-go system leaves drivers waiting for passengers [S: [Transport for Cairo](https://rnd.transportforcairo.com/blog/comparing-public-transit-modes-egypt), via search snippet; page itself failed to load] | None found [U] | Low. Drivers have low margins and distrust data collection [A] |
| Donors (World Bank, AFD, EBRD, GIZ, EU) | Grant for open data and tooling | Paratransit integration is a stated priority | Metro Line 3 is AFD-financed [S: [AFD](https://www.afd.fr/en/news/cairo-metro-line-3-flagship-project-cooperation-between-egypt-and-france)]; World Bank has a Cairo electric-bus project [S: [World Bank, 29 Aug 2023](https://www.worldbank.org/en/news/feature/2023/08/29/electric-buses-will-help-cairo-move-toward-a-greener-future)]. A specific paratransit-data grant: [U] | Medium. Most credible near-term |

## 2. Cost of keeping data fresh

I found **no published budget** for Digital Matatus, Trufi, or any Cairo paratransit mapping project. The MIT Atlas, the Digital Matatus page and a search for Trufi funding gave no cost figures [S: [MIT Atlas](https://atlasofpopulartransport.mit.edu/nairobi)]. A "$30,000" figure circulating in search results is a different pilot proposal (and in the Atlas page it refers to matatu decorations), so do not cite it as the project cost. What is known:

- Digital Matatus funders: Rockefeller Foundation, Google, World Bank, MIT [S: [MIT CDDL](https://civicdatadesignlab.mit.edu/Digital-Matatus)]. Amounts [U].
- Nairobi refresh in 2019 used rider and driver focus groups instead of re-riding every route [S: MIT Atlas].
- Trufi Association is a Hamburg NGO (founded 2019), open source, built on OpenStreetMap; a public tender in Herrenberg helped stabilise its model [S: [OSM wiki](https://wiki.openstreetmap.org/wiki/Trufi_Association)].
- WhereIsMyTransport raised roughly $27M across rounds per CB Insights (Seedtable says $43M; sources disagree) [S: [CB Insights](https://www.cbinsights.com/company/whereismytransport/financials)]. This is the nearest proxy for what a commercial emerging-market transit-data firm burns.

Our own estimate of a refresh budget (all [A], to be validated):

| Item | Assumption | Annual cost |
|---|---|---|
| Part-time data analyst/GIS (Cairo salary) | 1 FTE at EGP 360k | ~$6.7k |
| Rider crowd-check incentives | 2,000 verified edits x EGP 20 | ~$0.75k |
| Driver/coop panel stipends | 50 drivers x EGP 500 x 12 | ~$5.6k |
| GPS-trace phones, data plans | 20 devices, EGP 150/month | ~$0.7k |
| Hosting and API | | ~$3k |
| **Refresh floor** | | **~$17k/yr** |

A credible floor is small. The hard part is not the cash, it is sustained attention: our 2019 GTFS (602 routes, 2,222 stops) already describes a network that changes with fare, fuel and route-license pressure [A].

## 3. Comparable companies and outcomes

| Company | Fact | Source |
|---|---|---|
| Swvl (Cairo-founded bus-sharing) | SPAC merger announced Jul 2021 at ~$1.5B implied equity value; trading began 31 Mar 2022 at an initial price of $9.95; ~85% redemptions; $164.6M gross proceeds | [S: [TechCrunch](https://techcrunch.com/2022/03/31/all-eyes-are-on-swvl-as-it-starts-trading-on-a-spac-combination), [Wamda](https://www.wamda.com/index.php/en/2022/03/swvl-debut-nasdaq-sets-initial-offer-price-10)] |
| Swvl FY2025 | Revenue $24.2M (+41%), net income $1.3M vs. $10.3M loss; operating loss $0.5M | [S: [Swvl release, Apr 2026](https://www.swvl.com/article/swvl-announces-fy-2025-results-revenue-up-41-to-24-2-million-net-income-1-3-million-ndr-of-128-gcc-revenue-up-122)] |
| Swvl listing | Nasdaq non-compliance notice Oct 2025 (market value of publicly held shares); deadline 29 Apr 2026. Whether it was delisted afterwards: **[U]**, I did not find a decision | [S: [Launchbase Africa](https://launchbaseafrica.com/2026/04/20/profit-pivot-and-panic-swvl-faces-nasdaq-delisting-threat-despite-1-3m-turnaround/)] |
| Moovit | Acquired by Intel (Mobileye) May 2020 for ~$900M; the stated rationale was its data and MaaS ambitions, not app revenue | [S: [Business Wire, 4 May 2020](https://www.businesswire.com/news/home/20200504005508/en/Intel-Acquires-Moovit-to-Accelerate-Mobileyes-Mobility-as-a-Service-Offering)] |
| WhereIsMyTransport | Series A $7.5M Mar 2020 incl. Google; no acquisition found | [S: [UKTN](https://www.uktech.news/news/whereismytransport-raises-usd-75-million-in-series-a-funding-to-develop-digital-solutions-for-sustainable-urban-mobility-in-emerging-markets-20200302)] |
| Digital Matatus | Open, free GTFS; Google, Ma3Route, UN-Habitat, ITDP used it; no revenue model reported | [S: MIT Atlas] |

Licence: the Digital Matatus article names no licence for the dataset [S: MIT Atlas]. The CC-BY-NC-ND licence I saw covers the journal paper only [S: [MIT DSpace](https://dspace.mit.edu/handle/1721.1/120152)]. Do not state that the dataset is CC-BY. Our own data derives from Transport for Cairo's 2019 GTFS, so **its licence terms must be checked before we sell anything** [U].

Lesson: the one big exit (Moovit) came from a global rider network and data, while the closest paratransit analogues (Digital Matatus, Trufi) are public-good projects. Swvl shows scale-up risk in the Cairo market itself: it reached profit only after cutting costs 36% [S: Swvl release].

## 4. Market size (bottom-up)

Inputs:

| Input | Value | Tag |
|---|---|---|
| Motorised trips in Greater Cairo per day | ~22M, of which ~63% on public transport (World Bank, 2023) | [S: [World Bank](https://www.worldbank.org/en/news/feature/2023/08/29/electric-buses-will-help-cairo-move-toward-a-greener-future)] |
| Microbus share of daily public transport trips | 52.3% (2012, CFTE via Statista) | [S: [Statista](https://statista.com/statistics/725259/cairo-share-of-public-transport-vehicles-usage-per-day-by-type)]. 14 years old |
| Metro daily ridership | ">4.5M" per governorate portal; other sources 2.2M to 4M | [S: [Cairo governorate](https://cairo.gov.eg/en/Pages/Latestarticle.aspx?ArtID=9369)]. No NAT primary data found, treat as a claim |
| Greater Cairo population | ~20M | [S: [Ahram](https://english.ahram.org.eg/WorldCup/News/190561.aspx)], undated |
| Metro fares from 27 Mar 2026 | EGP 10 (up to 9 stations), 12 (up to 16), 15 (up to 23), 20 (more than 23, up to 39) | [S: [Egyptian Streets, 27 Mar 2026](https://egyptianstreets.com/2026/03/27/egypt-raises-train-and-metro-ticket-prices-starting-today/); [Masrawy, 27 Mar 2026](https://www.masrawy.com/news/news_egypt/details/2026/3/27/2963113)]. Both pages re-read 2026-11-30; the 20 EGP tier is stated in both |
| Fuel-linked fares | Fuel rose 17 Oct 2025; governors approved 10 to 15% fare rises | [S: [Egypt Today](https://www.egypttoday.com/Article/1/139516/Cairo-raises-public-transport-fares-by-up-to-15-after)]. April 2025: 10% on most Cairo lines, at most 15% on long ones [S: [Amwal Al Ghad, 11 Apr 2025](https://amwalalghad.com/nlnr)]. Fuel rose again on 10 Mar 2026 (92-octane 19.25 to 22.25 EGP/l) and fares with it [S: [Shbabbek, 10 Mar 2026](https://shbabbek.com/show/267583)]; prices were held on 15 Oct 2026 [S: [Banker News](https://banker.news/156346)] |
| Microbus line fares, 10 Mar 2026 | Giza: Giza Square to the end of Haram or Faisal 9.5 EGP, short lines 8, Marioteya to Maadi 16, to 6th of October 19 (11 lines, 7 to 20.5 EGP). Cairo: short lines 8, medium 8.5 to 9, long connecting lines 11 to 13 | [S: [Youm7, 10 Mar 2026](https://www.youm7.com/7335065); [Shbabbek, 10 Mar 2026](https://shbabbek.com/show/267583)], both read 2026-11-30 |
| CTA bus and minibus fares, 10 Mar 2026 | Regular bus 13 EGP, air-conditioned 25; mass-transit minibus 19, air-conditioned 25 | [S: [Youm7, 12 Mar 2026](https://www.youm7.com/7336809)] |
| Internet users | 99.0M, 82.2% penetration (end 2026). Smartphone share for Egypt: not found | [S: [DataReportal](https://datareportal.com/reports/digital-2027-egypt)] |

Derived (all arithmetic is ours):

- Public transport trips/day = 22M x 63% = **~13.9M** [A: assumes the 2023 split still holds].
- Paratransit trips/day = 13.9M x 52.3% = **~7.2M**, rounded to 7M. This applies a 2012 share to a 2023 total, so it is soft. Check against the metro: 7M microbus + 4.5M metro already exceeds 13.9M public trips, so either the metro claim, the 2012 share, or the 63% is off. Use a 4 to 8M range. [A]
- Average microbus fare: EGP 10 [A]. It sits inside the official March 2026 range for city lines (8 for short lines, 8.5 to 13 for medium and long ones), but the average over trips is our guess: no ridership by line exists.
- **Fare pool** = 7M x EGP 10 x 365 = EGP 25.6B = **~$480M per year**. This is the money flowing through the sector, not our revenue.

| Layer | Definition | Calculation | Annual value |
|---|---|---|---|
| TAM (reference) | Paratransit fare pool | above | ~$480M |
| TAM (software capture) | 0.5 to 2% of fare pool via payments or aggregation | $480M x 0.5 to 2% | $2.4M to $9.6M [A] |
| SAM | Contracts we could realistically sign | 3 public bodies x $50k to $150k, 2 API licences x $50k to $100k, 1 donor grant of $100 to $300k | ~$0.35M to $1.05M [A] |
| SOM (year 3) | 30 to 50% of SAM, assuming a funded team of 3 to 4 | | **~$0.1M to $0.5M** [A] |

Payment capture is the only layer that scales with ridership, but it needs adoption by drivers and has no precedent here [U].

## 5. Sensitivity and risks

Sensitivity of year-3 revenue (all [A]):

| Scenario | Gov contracts | API licences | Grants | Total | Change |
|---|---|---|---|---|---|
| Pessimistic | 0 | 0 | $100k | $0.1M | |
| Base | 2 x $75k | 1 x $50k | $200k | $0.4M | |
| Optimistic | 3 x $150k | 2 x $100k | $300k | $0.95M | |
| Base, EGP falls 15% (contracts in EGP) | | | | ~$0.36M | about -10% |
| Base, a government payer slips a year | | | | ~$0.25M | about -35% |

Break-even is easy against the ~$17k data floor but not against a funded team of 3 to 4 (about $50 to 80k payroll at Cairo rates [A]), so the base case roughly covers a lean team.

| Risk | Severity | Note |
|---|---|---|
| Government willingness to pay | High | No evidence of an agency paying for paratransit data. Sales cycles and EGP payment risk [U] |
| Free competitors | High | Google took the Nairobi data free; Moovit and Google can ingest our GTFS and cut our pricing power [S: MIT Atlas] |
| Data decay | High | Fares changed in Apr 2025, Oct 2025 and Mar 2026 (microbus, bus, taxi and metro), and CTA moved to station-based card fares in Jul 2026, so fares alone need quarterly updates [S: links above and DATA_SOURCES.md] |
| Informal sector resistance | Medium | Drivers and coops may see tracking as an enforcement tool [A] |
| Smartphone penetration | Medium | 82% use the internet [S], but low-income riders may use basic phones [A] |
| Licensing of base data | Medium | TfC GTFS reuse terms unchecked [U] |
| Security and politics | Medium | Mapping routes may touch regulation; governorate relationships needed [A] |

## 6. Verdict (self-challenging)

**Is it a business? Not on its own.** The sector is large (a ~$480M fare pool [A]), but the money is in the fares, not in the map. Every analogue that earned a notable outcome did it differently: Moovit sold riders' data and scale (~$900M exit), Swvl sold rides and only reached a $1.3M profit in 2025 after a ~$1.5B SPAC valuation [S]. The open-data analogues were funded by foundations. Our SOM of ~$0.1 to 0.5M/yr supports a lean team, not venture returns.

**Most credible path:** donor-funded open data plus a B2G analysis tool, with a paid API and annual refresh retainer as a second leg. Start with a pilot agreement with Transport for Cairo or a governorate (transit-desert report as deliverable), apply to AFD, World Bank, EBRD, GIZ or EU programmes that already finance Cairo transport, and publish the GTFS openly under a clearly stated licence to drive adoption by Google and Moovit. Payments are an option, not the plan.

**What would kill it:**
1. No institutional owner. Without an agency committed to updates, the map decays within a year or two [A].
2. Unclear data rights from the 2019 GTFS.
3. Google or Moovit building the same coverage free, as in Nairobi.
4. Driver hostility if the tool is seen as surveillance.
5. EGP volatility against USD-denominated costs, if any.

**Frank check on this document:** the SAM and SOM numbers are guesses, not market evidence. The most useful next step is three buyer conversations (TfC, a governorate planner, and a navigation-app partnerships contact) to replace [A] prices with real quotes.


## 7. Update after the Kigali-style gap analysis (honest)
**What the new evidence supports.** The most sellable, defensible output is no longer the map but the **competitiveness diagnostic**: for any governorate, TfC, CTA or donor it answers "for the trips people actually make, where does the mapped public network lose to driving, and why (walk, wait, ride, transfer)?" (docs/GAP_ANALYSIS.md). It is directly useful to the B2G leg in section 1: ranked districts (New Cairo-1, Zemam Out, Auseem, Khsos, Badrashain, Shubra Al-Khayma), a disruption-resilience report for the metro operator (metro lines 1 and 2 are single points of failure for step-free riders), and bounds that survive optimistic assumptions. The price of fast access (0.54 EGP per minute saved; taxi 0.67 at the official meter tariff, about 2.0 at ride-hailing app prices; tuk-tuk 0.6 on an assumed fare) gives a pricing corridor for a faster feeder product: above microbus, below what riders pay ride-hailing apps. It also gives donors a before/after metric (gap minutes, no-path share, transfer share) for evaluating any intervention, as Kigali's paper proposes.
**What it does not support.** (1) No revenue evidence: nobody was asked to pay; the survey records trips made, not choices, so mode-switch and willingness to pay are untested. (2) Transit times are modelled (2019 run times, one headway per route, expected waits): the real gap is likely smaller (zero-wait bound 21 min, car still faster for 99%), so do not quote 35 minutes as a measurement. (3) The sample is unweighted and the survey hour is an interview-time proxy. (4) The taxi cost is the official meter tariff, but two reports of it disagree and street taxis often ignore the meter; tuk-tuk, motorcycle and car running costs are assumptions (sensitivity x0.6 to x1.4 gives 0.32-0.75). (5) The feed is 2018-19; the TfC OD data are CC BY-NC, so a commercial product built on them needs a licence from TfC.
**Effect on the business case.** Stronger: a clear B2G/donor deliverable with a metric and a refresh path (GPS headways turn it into monitoring). Unchanged: no venture economics, SOM about 0.1-0.5 M USD/yr (assumption), kill risks as in sections 5 and 6. The heat layer adds one more concrete B2G deliverable (a shade shortlist of busy, hot, unshaded stops; METHOD.md 7.5) but no revenue evidence. Next test: show the gap map to one governorate planner and one donor and ask whether they would fund a refresh.

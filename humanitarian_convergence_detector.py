"""
humanitarian_convergence_detector.py
Asifah Analytics -- ME Backend Module
v1.17.0 -- December 28, 2026 (AN OFFICIAL COUNT IS SHOWN WHERE ONE IS LIVE)
  Where a live official count exists for a country and an outbreak (today:
  WHO for DR Congo's Ebola), the row shows it, named and dated, and keeps the
  news figure in the long text as news. Levels and the trend stay on the news
  figures, so no level moves. See OFFICIAL_TOLLS.
v1.16.2 -- December 28, 2026 (A CORRECTION IS LISTED)
  Each saved summary lists, for 48 hours, the death and case figures that are
  lower than in the summary before it (toll_corrections). Tolls are running
  maximums, so a lower figure is a fixed misread. The regional summaries read
  the list and redo their health line by code (health_line_refresh.py).
v1.16.1 -- December 28, 2026 (THE REASON SAYS HOW MANY DIED)
  DR Congo's L4 reason read "7021 deaths, no new spread or leap in deaths for
  a week" while 321 people had died that week. The outbreak ladder's reasons
  now give the deaths and how many of them came since the trend's base day,
  from the toll trend: "7,021 deaths, 321 of them since Dec 20; no new spread
  reported this week". Levels are unchanged.
v1.16.0 -- December 28, 2026 (A CASE COUNT IS NOT A DEATH COUNT)
  DR Congo's line read "14,000 deaths, 14,000 cases". The reports give about
  14,000 cases and 7,000 deaths. GDELT repeats the headline as its own
  description, and the death pattern read across the join into "Surpasses
  14,000 Cases". Now: a figure followed by a case word is never a death
  figure; deaths can never be as high as cases in one text or one country;
  "have died" and "infected" are read; a death figure that doubles in a day is
  held until a second outlet prints it; and stored history days with a misread
  are reset, so the "+N deaths since" line is right too.
v1.15.0 -- November 6, 2026 (A SPREAD NODE NEEDS THAT DISEASE, IN THAT COUNTRY)
  Nov 6 2026 the Ebola spread panel said "Sudan: 100,000 cases". The figure came
  from a CHOLERA article ("150,000 displaced South Sudanese face cholera
  threat"), the country was mis-read ("South Sudanese" -> Sudan), and the
  disease came from a different Sudan article that merely mentioned Ebola.
  Evidence was pooled per COUNTRY; it is now kept per COUNTRY + DISEASE:
    * a country joins a disease's spread only if an article naming THAT disease
      AND that country confirms a local case or prints a toll;
    * the node's cases/deaths come only from articles naming that disease;
    * 'south sudanese' -> South Sudan.
v1.14.0 -- October 30, 2026 (NOT "MASS" YET -- three rulings from Rachel)
  * OUTBREAKS EARN THE LEVEL. L5 = 100+ deaths with change this week; L4 = new
    spread into a country (7 days) or 10+ deaths with a leap; L3 = confirmed but
    no new spread or death leap for a week+. Kenya/Nigeria had read L5
    "mass-casualty" on 9 and 1 cases. The EBOLA SPREAD card takes the highest
    country level instead of a fixed L5.
  * RETROSPECTIVE ESTIMATES ("killed 3,500 ... in September: report") are
    background at L3, labelled, and never pooled as a live outcome.
  * UNHCR annual year-on-year rows are background at L3.
v1.13.0 -- October 29, 2026 (FEED NOISE FILTER)
  * GDACS GREEN alerts and sub-M6.0 quake items ingested as ARTICLES no longer
    become natural_disaster rows (the Africa "forest fire" and Pacific "quake
    struck" L3 rows). Any item reporting harm is kept. Counts and examples in
    meta.disaster_noise_filtered.
v1.12.0 -- October 29, 2026 (DISASTER OUTCOMES EARN THE LEVEL)
  * Rachel's ruling: modelled alert / magnitude / keyword -> L3 (watch);
    confirmed outcomes (>=10 dead, >=25k displaced, >=10k homes) -> L4;
    (>=100 dead, >=100k displaced, >=100k homes) -> L5. Outcomes read from
    GDACS (disaster_feeds 1.1.0) AND from coverage of the same country+hazard
    (apply_disaster_outcomes). Evacuations are not displacement.
  * Spread contiguity remembers countries with cases in the last 21 days
    (Uganda dropped out of one cycle's coverage and Kenya read "no border").
  * "1 cases" -> "1 case".
v1.11.0 -- October 29, 2026 (OUTBREAK SPREAD READ -- Kenya/Nigeria were seen, never connected)
  * The detector saw Ebola in DR Congo, Uganda, Kenya and Nigeria as four
    separate L5 rows; Kenya and Nigeria sat at priority 7, below a Cat-1
    cyclone and three ANNUAL UNHCR statistics, so none reached the GPI.
    New: mark_outbreak_spread() + build_outbreak_spread_signals() -- one
    synthesis row per spreading disease (epicentre, spread nodes, contiguity
    from a border table, country/region/global So What), placed first.
  * CONFIRMED vs PREPAREDNESS: "on alert / screening / tests negative" with no
    confirmation holds a country at WATCH (L2), never a spread node.
  * Ordinal tolls: "ninth Ebola case" now reads 9.
  * TREND: a zero baseline is missing coverage, not zero -- the live card read
    "+5,000 deaths since Oct 21" (the whole toll as one week's growth).
    Each metric now measures from the oldest day on which it was read.
  * UNHCR YoY deltas -> class structured_annual, ranked after live events.
  * Imported cases beyond Africa read from health headlines only (France,
    US, UK...), never added to COUNTRY_PATTERNS (would misattribute aid stories).
v1.10.0 -- October 19, 2026 (EBOLA MISS: country aliases, earliest-mention attribution,
           filovirus vocabulary, reported-toll magnitude + ranking -- see below)
v1.8.0 -- September 21, 2026 (BACKGROUND WARMER -- the cold-cache fix, see below)
v1.7.0 -- (header never updated for this one; code said 1.7.0, header said 1.6.2)
v1.6.2 -- June 22, 2026 (WB exposure/distress split: food-import is exposure; L5 needs distress)
v1.6.1 -- June 22, 2026 (WB calibration: amplifier-only gate + named mechanisms)
v1.9.0 -- June 22, 2026 (World Bank structural-stress signals)
v1.5.0 -- June 21, 2026 (UNHCR structured displacement-surge signals)
(prior: v1.4.0 May 23 2026; v1.3.0 May 19 2026; v1.0.0 May 17 2026 baseline)

GLOBAL HUMANITARIAN CONVERGENCE DETECTOR

v1.10.0 -- THE EBOLA MISS (Oct 19 2026)
  The 2026 Bundibugyo Ebola outbreak (DRC + Uganda, declared May 15; ~9,200
  confirmed cases and ~4,400 deaths by mid-October, cases in Kenya and
  France) never reached the GPI humanitarian axis. The gatherer HAD the
  coverage -- it has carried WHO/CIDRAP/Ebola queries since May. Four faults
  in this file, each tested against real headlines:
    1. "Congo" / "DR Congo" matched no country -> article dropped unread.
    2. Longest-pattern-anywhere attribution sent "...DR Congo province,
       raising fears it could spread to South Sudan" to South Sudan.
    3. Vocabulary: "Ebola spreads", "first Ebola death", "Ebola PHEIC",
       "Bundibugyo virus" matched nothing; the PHEIC phrase was misspelled
       (missing "of") and could never match.
    4. No magnitude. 4,000 deaths ranked like one suspected case, below
       every GDACS alert -- and GPI pulls only the top 3 per region.
  Fixed: aliases, earliest-mention-wins, filovirus names as keywords, a
  reported-toll parser (deaths/cases as printed, provenance attached) that
  escalates severity at >= 100 deaths and ranks the signal with structured
  casualty events. Before: 2 of 10 real headlines produced a signal.
  ALSO v1.10.0: GROWING CONCERN -- per-country daily toll history in Upstash
  (humanitarian:toll_history); signals up >= 10% week-on-week, or a country's
  first health signal, carry growing_concern + a "▲ +N deaths since <date>"
  tag and rank ahead of equal-class peers. Never reports a decline.
  PLAGUE REVIEW -- headline phrasings ("dies of plague", "tests positive for
  plague", "Black Death case"), marmot exposure routes, escalation markers
  (second case, cluster, spreads), passive Russian containment copy
  ("quarantine was introduced"), steppe foci (Altai, Tuva, Khovd, Bayan-Olgii)
  and Inner Mongolia attributed to China, not Mongolia.

v1.8.0 -- WHY humanitarian_warm WAS FALSE (Sep 21 2026)
  The BLUF was only ever built when someone HTTP-called /bluf, and it was
  cached for 30 minutes. Two readers -- convergence_detector (CAX) and the
  ME Regional BLUF's humanitarian emitter -- read the Redis key DIRECTLY and
  never call the endpoint. So for every minute outside a 30-min window after
  a /bluf call, the key did not exist and both readers saw nothing.
  Proven live Sep 21: /api/cax/probe humanitarian_warm False -> call /bluf
  once -> True.
  Fix: a background warmer rebuilds + writes the key every WARM_INTERVAL_SEC
  (20 min) with a TTL (60 min) that EXCEEDS the interval, so one missed cycle
  never lets the key lapse. (Same invariant as GDELT cache TTL > trickle lap.)
  No new network calls: the build reads Redis only (gatherer pool, rhetoric
  caches, UNHCR, World Bank). /health now says whether the key is warm and
  how old it is -- including "could not assess" when Redis is unreachable.

Solves the "weak signal aggregation" problem for humanitarian crises:
no single article about Egypt vegetable prices, Ethiopia fertilizer,
or Myanmar fuel triggers anything on its own -- but the PATTERN of
distributed humanitarian distress signals across many countries IS
the canonical indicator of a global crisis forming.

ARCHITECTURE:
  Scans GDELT + RSS feeds directly for humanitarian signals from
  countries that do NOT have their own Asifah trackers yet. When
  those countries DO get trackers (per the roadmap), this layer
  continues to function as a SUPPLEMENT, not a replacement.

  Emits a BLUF-shaped payload at /api/humanitarian-convergence/bluf
  that GPI consumes as a 5th regional BLUF. GPI's existing
  pressure_type classifier picks up the humanitarian tags
  automatically — no GPI logic changes needed. Today.

SIGNAL CATEGORIES (8):
  1. FOOD_PRICE_CRISIS    -- bread/vegetable/rice price surges, food shortages
  2. FUEL_ENERGY_CRISIS   -- fuel shortages, blackouts, panic buying
  3. FERTILIZER_SCARCITY  -- planting season crisis, urea shortages
  4. AID_SHORTFALL        -- UN appeals underfunded, WFP ration cuts
  5. DISPLACEMENT_SURGE   -- IDP surges, mass displacement events
  6. CURRENCY_COLLAPSE    -- currency crashes, banking collapses, reserves drain
  7. HEALTH_EMERGENCY     -- Ebola/Marburg/cholera/mpox outbreaks, WHO PHEIC declarations,
                             pandemic warnings, disease surveillance failures (v1.4.0, May 2026)
  8. NATURAL_DISASTER     -- earthquakes/tsunamis/floods/cyclones/volcanoes/landslides/wildfires;
                             fed by USGS + GDACS + ReliefWeb disaster feed (v1.5.0, Jul 2026)

CONVERGENCE THRESHOLDS:
  1-2 countries active                  -> BASELINE       (L0-L1)
  3-5 countries active                  -> FORMING        (L3)
  6-9 countries active                  -> ACTIVE         (L4)
  10+ countries OR 4+ categories        -> GLOBAL         (L5)

ACUTE SINGLE-EVENT ELEVATION (v1.5.0):
  A high-severity acute signal (natural_disaster / health_emergency) elevates the
  region on its own -- the breadth math would otherwise bury a single catastrophe
  at baseline. One catastrophic event -> ACUTE (L4); a COMPOUND event (2+ hazard
  families, e.g. quake + tsunami) or multiple simultaneous catastrophes -> L5.

Author: RCGG / Asifah Analytics
"""
from datetime import datetime, timezone, timedelta
import json
import os
import re
import threading
import time

# ── v1.8.0 background warmer ──
BLUF_CACHE_KEY    = 'humanitarian_convergence:bluf:latest'
WARM_INTERVAL_SEC = int(os.environ.get('HUMANITARIAN_WARM_INTERVAL_SEC', '1200'))  # 20 min
BLUF_TTL_SEC      = int(os.environ.get('HUMANITARIAN_BLUF_TTL_SEC', '3600'))       # 60 min -- MUST exceed the interval
WARM_START_DELAY  = 60   # let the app finish booting before the first build
_warm_state = {
    'started': False, 'runs': 0, 'ok': 0, 'failed': 0,
    'last_run_at': None, 'last_ok_at': None, 'last_error': None,
    'last_duration_sec': None, 'last_signal_count': None, 'last_article_count': None,
}
_warm_lock = threading.Lock()

# ============================================================
# SIGNAL CATEGORIES + KEYWORDS
# ============================================================
SIGNAL_CATEGORIES = {
    'food_price_crisis': {
        'label':       'Food Price Crisis',
        'icon':        '🍞',
        'description': 'Bread, vegetable, rice, or staple food price surges + shortages',
        'keywords': [
            # Generic surge language
            'food prices triple', 'food prices double', 'food prices surge',
            'food prices soar', 'food prices skyrocket', 'food inflation soar',
            'staple food shortage', 'bread shortage', 'bread price surge',
            'rice shortage', 'rice price surge', 'rice export ban',
            'flour shortage', 'flour price surge',
            'cooking oil shortage', 'cooking oil price surge',
            'vegetable prices triple', 'vegetable prices double',
            'vegetable prices surge', 'produce prices surge',
            'wheat price surge', 'grain shortage acute', 'cereal price surge',
            'sugar shortage acute', 'sugar price surge',
            'meat shortage acute', 'dairy shortage acute',
            # Crisis framing
            'food crisis acute', 'food insecurity acute',
            'acute food insecurity', 'famine warning',
            'ipc phase 3', 'ipc phase 4', 'ipc phase 5',
            'malnutrition rate', 'acute malnutrition rises',
            'food riots', 'bread riots',
            # International framing
            'wfp warning', 'fao alert', 'food security crisis',
        ],
        'high_intensity_markers': [
            'famine', 'mass starvation', 'food riots', 'ipc phase 5',
            'ipc phase 4',
        ],
    },

    'fuel_energy_crisis': {
        'label':       'Fuel / Energy Crisis',
        'icon':        '⛽',
        'description': 'Fuel shortages, blackouts, panic buying',
        'keywords': [
            'fuel shortage', 'fuel crisis acute', 'gasoline shortage',
            'diesel shortage', 'gas station closures',
            'gas station queues', 'fuel queues', 'fuel rationing',
            'panic buying fuel', 'fuel panic',
            'energy crisis acute', 'electricity blackouts', 'power blackouts',
            'rolling blackouts', 'load shedding hours',
            'natural gas shortage', 'lpg shortage',
            'fuel emergency', 'energy emergency',
            'fuel imports halted', 'fuel exports halted',
            'fuel queue deaths', 'no petrol',
        ],
        'high_intensity_markers': [
            'fuel queue deaths', 'fuel riots', 'energy emergency',
        ],
    },

    'fertilizer_scarcity': {
        'label':       'Fertilizer Scarcity',
        'icon':        '🌾',
        'description': 'Planting season fertilizer crisis, urea shortages',
        'keywords': [
            'fertilizer shortage', 'fertilizer crisis', 'fertilizer scarcity',
            'urea shortage', 'urea crisis',
            'potash shortage', 'phosphate shortage',
            'fertilizer price surge', 'fertilizer imports halted',
            'planting season fertilizer', 'farmers fertilizer crisis',
            'ammonia shortage', 'nitrogen fertilizer shortage',
            'agricultural inputs crisis', 'agri-inputs shortage',
        ],
        'high_intensity_markers': [
            'planting season missed', 'harvest collapse forecast',
        ],
    },

    'aid_shortfall': {
        'label':       'Aid Shortfall',
        'icon':        '💔',
        'description': 'UN appeals underfunded, WFP ration cuts, NGO withdrawals',
        'keywords': [
            'un appeal underfunded', 'un appeal funded only',
            'humanitarian appeal underfunded', 'wfp ration cut',
            'wfp ration cuts', 'wfp cuts rations',
            'unhcr funding shortfall', 'unhcr appeal underfunded',  # v1.4.0
            'unhcr appeal', 'unicef appeal',                        # v1.4.0
            'humanitarian funds frozen', 'usaid cuts',
            'humanitarian assistance suspended', 'aid suspended',
            'foreign aid cut', 'foreign aid suspended',
            'ngo withdrawal', 'ngo suspends operations',
            'oxfam withdrawal', 'msf withdraws', 'icrc withdrawal',
            'humanitarian funding gap', 'humanitarian budget cut',
            'humanitarian response plan underfunded',               # v1.4.0
            'cerf allocation', 'cerf appeal',                       # v1.4.0
            'state department humanitarian frozen',
            'bureau humanitarian response funds unspent',
        ],
        'high_intensity_markers': [
            'wfp ration cut', 'aid suspended', 'humanitarian funds frozen',
        ],
    },

    'displacement_surge': {
        'label':       'Displacement Surge',
        'icon':        '🚶',
        'description': 'IDP surges, mass displacement events, refugee waves',
        'keywords': [
            'mass displacement', 'mass displacement event',
            'displacement surge', 'displacement continues',     # v1.4.0
            'displaced from drc', 'displaced from sudan',       # v1.4.0
            'displaced from myanmar',                            # v1.4.0
            'idp surge', 'idp camps', 'idps displaced',
            'refugee surge', 'refugee wave', 'refugees fleeing',
            'refugees pour into', 'refugees overwhelm',          # v1.4.0
            'refugee camps overwhelmed', 'camps overwhelmed',    # v1.4.0
            'thousands displaced', 'million displaced',
            'thousands flee', 'hundreds of thousands flee',      # v1.4.0
            'displaced civilians', 'displacement crisis',
            'refugee crisis acute', 'forced displacement',
            'people on the move', 'forcibly displaced',
            'mass exodus', 'mass migration crisis',
            'humanitarian corridor', 'evacuation corridor',
            'internally displaced persons',
            'cross-border displacement',                          # v1.4.0
        ],
        'high_intensity_markers': [
            'million displaced', 'mass exodus', 'forced displacement',
        ],
    },

    'currency_collapse': {
        'label':       'Currency / Institutional Collapse',
        'icon':        '💱',
        'description': 'Currency crashes, banking collapses, FX reserves draining',
        'keywords': [
            'currency crash', 'currency collapse', 'currency plunge',
            'currency falls record', 'lira collapses', 'lebanese pound collapse',
            'foreign reserves drained', 'fx reserves critical',
            'banking collapse', 'bank run', 'bank holidays',
            'capital controls', 'capital controls imposed',
            'central bank intervention emergency', 'emergency rate hike',
            'devaluation forced', 'devaluation emergency',
            'hyperinflation', 'inflation hits record',
            'sovereign default', 'debt default',
            'imf bailout emergency', 'imf emergency loan',
        ],
        'high_intensity_markers': [
            'hyperinflation', 'sovereign default', 'banking collapse',
        ],
    },

    # ─────────────────────────────────────────────────────────────
    # v1.4.0 (May 23, 2026) -- HEALTH EMERGENCY CATEGORY
    # ─────────────────────────────────────────────────────────────
    # Surfaces disease outbreaks (Ebola, Marburg, cholera, mpox, RVF, etc.),
    # WHO PHEIC declarations, pandemic warnings, vaccine-stock failures,
    # and "disease X" pandemic-prep language. Particularly important for
    # African humanitarian context — Ebola in DRC/Uganda, Marburg in Rwanda/
    # Tanzania, cholera in Sudan/Yemen/Haiti, mpox cross-border surges.
    # Routes to GPI humanitarian axis via category-substring hints
    # ('ebola', 'marburg', 'cholera', 'mpox', 'outbreak', 'disease',
    # 'epidemic', 'pandemic', 'who_emergency', 'health_emergency').
    # ─────────────────────────────────────────────────────────────
    'health_emergency': {
        'label':       'Health Emergency / Outbreak',
        'icon':        '🦠',
        'description': 'Disease outbreaks (Ebola/Marburg/cholera/mpox), WHO emergency declarations, pandemic warnings',
        'keywords': [
            # ── Named outbreak diseases (high-priority watchlist) ──
            'ebola outbreak', 'ebola virus disease', 'ebola cases',
            'ebola death toll', 'ebola confirmed', 'ebola suspected',
            'ebola sudan strain', 'ebola zaire strain', 'sudan virus',
            # v1.10.0 (Oct 19 2026) -- the 2026 DRC/Uganda outbreak is the
            # BUNDIBUGYO species, and its coverage reads "Ebola spreads",
            # "first Ebola death", "Ebola PHEIC" -- none of which contained a
            # listed phrase. A named filovirus is specific enough to stand
            # alone: 'ebola' and 'bundibugyo' are keywords by themselves.
            'ebola', 'bundibugyo', 'bundibugyo virus', 'ebolavirus',
            'ebola spreads', 'ebola spread', 'ebola death', 'ebola deaths',
            'ebola treatment centre', 'ebola treatment center', 'ebola response',
            'marburg virus', 'pheic',
            'public health emergency of international concern',
            'marburg outbreak', 'marburg virus disease', 'marburg cases',
            'marburg confirmed', 'mvd outbreak',
            'cholera outbreak', 'cholera cases', 'cholera epidemic',
            'cholera deaths', 'cholera vaccine shortage',
            'mpox outbreak', 'mpox cases', 'monkeypox outbreak',
            'mpox clade i', 'mpox clade ib', 'monkeypox spread',
            'rift valley fever', 'rvf outbreak',
            'lassa fever outbreak', 'crimean congo fever',
            'nipah virus', 'avian flu outbreak', 'h5n1 outbreak',
            'h5n1 human cases', 'bird flu spillover',
            # ── Outbreak language (generic) ──
            'disease outbreak', 'outbreak declared', 'outbreak confirmed',
            'epidemic declared', 'epidemic spreading', 'epidemic surge',
            'cases surge outbreak', 'mortality rate climbs',
            'case fatality rate', 'novel pathogen',
            # ── WHO emergency declarations + pandemic-prep language ──
            'who emergency declared', 'who pheic', 'pheic declared',
            'public health emergency international concern',
            'pandemic warning', 'pandemic alert', 'pandemic prep',
            'disease x', 'who director-general statement',
            'who africa region alert', 'who afro alert',
            # ── Health system stress + vaccine logistics ──
            'health system collapse', 'hospitals overwhelmed',
            'health workers strike', 'medical supply shortage',
            'vaccine shortage', 'vaccine stock-out', 'cold chain failure',
            'oral cholera vaccine shortage', 'ocv shortage',
            'medical evacuation', 'medical aid suspended',
            'icrc health mission', 'msf health response',
            # ── Specific subnational outbreaks (Africa-heavy) ──
            'kivu outbreak', 'goma outbreak', 'beni outbreak',
            'uganda ebola', 'rwanda marburg', 'tanzania marburg',
            'darfur cholera', 'khartoum cholera',
            'haiti cholera', 'yemen cholera',
            # ── Spillover + zoonotic language ──
            'zoonotic spillover', 'bat virus', 'fruit bat virus',
            'wildlife outbreak', 'spillover event',
            # ── v1.9.0 (Oct 6 2026) PLAGUE FAMILY ──
            # Added the day a lab worker at the Irkutsk anti-plague institute
            # died of suspected pneumonic plague and ~200 contacts went under
            # observation. The gatherer's WHO/CIDRAP/ReliefWeb feeds carried the
            # story; this detector had NO plague vocabulary at all, so it read
            # every one of those articles and classified nothing.
            'plague outbreak', 'plague case', 'plague cases', 'plague death',
            'suspected plague', 'confirmed plague', 'plague infection',
            'bubonic plague', 'pneumonic plague', 'septicemic plague',
            'yersinia pestis', 'anti-plague institute', 'antiplague institute',
            'plague focus', 'natural plague focus', 'marmot plague',
            # v1.10.0 (Oct 19 2026) PLAGUE REVIEW -- how plague is actually
            # headlined. 'plague' alone is NOT a keyword (substring scan:
            # "plagued by", "a plague of locusts"); every phrase below names
            # the disease in a clinical or epidemiological sense.
            'dies of plague', 'died of plague', 'died from plague',
            'plague-related death', 'plague patient', 'plague-infected',
            'tests positive for plague', 'tested positive for plague',
            'positive for yersinia', 'case of plague', 'case of bubonic',
            'case of pneumonic', 'plague confirmed', 'plague alert',
            'plague quarantine', 'plague hotspot', 'plague season',
            'plague-carrying', 'plague in humans', 'human plague',
            'black death case', 'case of black death', 'black death outbreak',
            'black death scare',
            # Exposure routes that precede cases in the steppe foci
            # (Mongolia, Inner Mongolia, Altai, Tuva, Buryatia).
            'marmot meat', 'ate marmot', 'eating marmot', 'tarbagan',
            'raw marmot', 'marmot hunting',
            # ── v1.9.0 HIGH-CONSEQUENCE PATHOGENS ──
            # Agents on the WHO priority / select-agent lists that this category
            # named nowhere. Each is a stability event in its own right.
            'anthrax outbreak', 'cutaneous anthrax', 'inhalational anthrax',
            'smallpox case', 'variola', 'tularemia outbreak', 'glanders',
            'melioidosis outbreak', 'botulism outbreak',
            'avian influenza', 'avian influenza outbreak', 'h5n5', 'h7n9',
            'hemorrhagic fever outbreak', 'viral hemorrhagic fever',
            # ── v1.9.0 BIOSAFETY INCIDENT ──
            # OBSERVABLES, not accusations. "Lab leak" is a conclusion and is
            # deliberately NOT a keyword here. A broken sample tube, a
            # containment breach and a laboratory-acquired infection are
            # reportable facts under the IHR, and they are what gets printed.
            'laboratory accident', 'lab accident', 'laboratory-acquired infection',
            'lab-acquired infection', 'containment breach', 'biosafety breach',
            'biosafety violation', 'biosecurity breach', 'bsl-4', 'bsl-3',
            'biosafety level 4', 'biosafety level 3', 'pathogen escape',
            'research facility outbreak', 'institute researcher died',
        ],
        'high_intensity_markers': [
            # Severity-amplifying language that justifies SEVERITY_HIGH
            'pheic declared', 'who emergency declared',
            'public health emergency international concern',
            # v1.10.0 -- the phrase as actually written (with "of"), the
            # strain, and spread language. Magnitude also escalates: see
            # HEALTH_DEATHS_HIGH in detect_humanitarian_signals().
            'public health emergency of international concern', 'pheic',
            'bundibugyo', 'ebola spreads', 'ebola death toll',
            'pandemic warning', 'pandemic alert',
            'ebola outbreak', 'marburg outbreak',
            'cases surge outbreak', 'mortality rate climbs',
            'health system collapse', 'hospitals overwhelmed',
            # v1.9.0 -- pneumonic plague transmits person to person; a confirmed
            # or suspected case is a high-intensity marker on its own, and a
            # laboratory-acquired infection at a BSL facility is an escalation
            # regardless of which organism it turns out to be.
            'pneumonic plague', 'plague outbreak', 'suspected plague',
            # v1.10.0 -- ESCALATION, the "growing concern" language: a second
            # case, a cluster, or person-to-person spread is the moment a
            # contained plague case stops being contained.
            'second plague case', 'secondary plague case', 'new plague case',
            'plague cluster', 'pneumonic plague cluster', 'plague spreads',
            'plague cases rise', 'plague deaths rise', 'black death outbreak',
            'laboratory-acquired infection', 'lab-acquired infection',
            'containment breach', 'biosafety breach',
            'smallpox case', 'inhalational anthrax',
        ],
    },

    # ────────────────────────────────────────────────────────────
    # v1.9.0 (Oct 6, 2026) -- CONTAINMENT BEHAVIOUR
    # ────────────────────────────────────────────────────────────
    # WHAT IS BEING DONE, measured separately from what is being said.
    #
    # Every other category in this file reads a CONDITION -- prices, displacement,
    # an outbreak. This one reads a RESPONSE: contacts traced, wards quarantined,
    # events cancelled, flights suspended, borders closed, herds culled.
    #
    # Why it is its own category and not more health_emergency keywords:
    # containment behaviour is independently consequential. Two hundred people
    # under medical observation and a cancelled public calendar are economic and
    # humanitarian pressure whatever the pathogen turns out to be -- and they are
    # OBSERVABLE, which announcements are not. Measuring them separately is what
    # makes the claim-versus-behaviour read in assess_claim_behaviour_gap()
    # possible at all.
    #
    # Deliberately NOT in ACUTE_CATEGORIES: a quarantine is a response, not a
    # catastrophe, and it must not floor the regional level on its own. It IS in
    # ACUTE_SIGNAL_CATEGORIES, because it describes an event rather than a
    # standing condition.
    #
    # Keywords are specific phrases, never bare words. 'quarantine' alone matches
    # a film review; 'placed under quarantine' does not.
    # ────────────────────────────────────────────────────────────
    'containment_behaviour': {
        'label':       'Containment Behaviour',
        'icon':        '\U0001f6a7',
        'description': ('Observable containment actions -- contact tracing, quarantine, '
                        'movement and travel restrictions, closures, culling. What is '
                        'being DONE, measured separately from what is being announced'),
        'keywords': [
            # ── Contact tracing and medical observation ──
            'placed under medical observation', 'under medical observation',
            'contacts traced', 'contact tracing', 'contacts identified',
            'contacts hospitalized', 'contacts hospitalised',
            'contacts isolated', 'close contacts monitored',
            # ── Quarantine and isolation ──
            'placed under quarantine', 'under quarantine', 'quarantine imposed',
            'quarantine declared', 'quarantine zone', 'cordon sanitaire',
            # v1.10.0 -- official Russian/CIS copy is passive: "quarantine was
            # introduced", "restrictive measures were introduced".
            'quarantine introduced', 'quarantine was introduced',
            'quarantine has been introduced', 'restrictive measures introduced',
            'restrictive measures were introduced', 'sanitary cordon',
            'epidemiological investigation', 'disinfection measures',
            'emergency anti-epidemic', 'anti-epidemic measures',
            'isolation ward', 'isolation unit', 'hospital sealed',
            'ward sealed', 'facility quarantined', 'hospital quarantined',
            # ── Movement, travel and trade restrictions ──
            'movement restrictions imposed', 'travel restrictions imposed',
            'travel ban imposed', 'flights suspended', 'flights cancelled',
            'flights grounded', 'air travel suspended', 'airport closed',
            'border closed', 'border closure', 'crossings closed',
            'port closed', 'shipping suspended', 'export ban',
            'import ban imposed', 'trade suspended', 'cargo held',
            # ── Closures and gathering bans ──
            'schools closed', 'school closures ordered', 'events cancelled',
            'events canceled', 'public events cancelled', 'gatherings banned',
            'mass gatherings banned', 'market closed', 'lockdown imposed',
            # Real copy separates the noun from the verb -- "public events in
            # Irkutsk were cancelled". _scan_article_text is a SUBSTRING scan
            # shared by every category, so it cannot bridge that gap. These are
            # the phrasings that do occur intact; the limitation is recorded in
            # claude/CONVERGENCE_CHAIN_OPEN_ITEMS.md rather than papered over.
            'events were cancelled', 'events were canceled',
            'cancelled public events', 'canceled public events',
            'event cancellations', 'gatherings cancelled',
            'curfew imposed', 'region sealed off', 'district sealed',
            # ── Animal and vector control ──
            'mass cull', 'culling ordered', 'livestock culled', 'poultry culled',
            'herd slaughtered', 'rodent control', 'deratization', 'deratting',
            'vector control operation', 'hunting ban',
            # ── Emergency administration ──
            'state of emergency declared', 'emergency regime introduced',
            'emergency committee convened', 'troops deployed to enforce',
            'criminal investigation opened', 'safety violations investigation',
        ],
        'high_intensity_markers': [
            # Actions a state does not take lightly. Each has economic reach
            # beyond the health system, which is why they sit at HIGH.
            'flights suspended', 'flights grounded', 'air travel suspended',
            'border closed', 'border closure', 'port closed',
            'shipping suspended', 'export ban', 'trade suspended',
            'cordon sanitaire', 'lockdown imposed', 'curfew imposed',
            'region sealed off', 'state of emergency declared',
            'mass cull', 'troops deployed to enforce',
        ],
    },

    # ─────────────────────────────────────────────────────────────
    # v1.5.0 (Jul 1, 2026) -- NATURAL DISASTER CATEGORY
    # ─────────────────────────────────────────────────────────────
    # Sudden-onset natural hazards: earthquakes, tsunamis, floods, tropical
    # cyclones, volcanic eruptions, landslides, wildfires. Unlike the slow-burn
    # categories (food/displacement/currency), a single catastrophic disaster in
    # ONE country is a Global Pressure event on its own -- so this category feeds
    # the ACUTE severity floor in aggregate_convergence (single-event elevation),
    # and a COMPOUND event (quake + tsunami, etc.) elevates further. Fed by USGS
    # (structured quake GeoJSON), GDACS multi-hazard alerts, and ReliefWeb's
    # disaster feed via the gatherer. Routes to the GPI humanitarian axis exactly
    # like every other category (no GPI change).
    # ─────────────────────────────────────────────────────────────
    'natural_disaster': {
        'label':       'Natural Disaster',
        'icon':        '🌋',
        'description': 'Earthquakes, tsunamis, floods, cyclones, volcanic eruptions, landslides, and wildfires driving sudden humanitarian need',
        'keywords': [
            # ── Seismic ──
            'earthquake', 'quake struck', 'quake hit', 'strong earthquake',
            'powerful earthquake', 'major earthquake', 'magnitude earthquake',
            'earthquake magnitude', 'aftershock', 'aftershocks', 'seismic',
            'tremor', 'earthquake epicenter', 'earthquake epicentre',
            'earthquake death toll', 'quake death toll', 'earthquake survivors',
            'trapped under rubble', 'buildings collapsed',
            # ── Tsunami ──
            'tsunami', 'tsunami warning', 'tsunami alert', 'tsunami waves', 'tidal wave',
            # ── Flood ──
            'flooding', 'flash flood', 'flash floods', 'severe flooding',
            'catastrophic flooding', 'monsoon floods', 'flood waters', 'floodwaters',
            'deadly floods', 'record flooding', 'dam collapse', 'dam burst',
            # v1.13.0: bare "floods" is contamination-prone ("floods the market"),
            # but headline verbs after it are not. "Floods displace 40,000 in
            # Nigeria" matched nothing before this.
            'floods displace', 'floods displaced', 'floods kill', 'floods killed',
            'floods hit', 'floods sweep', 'floods swept', 'floods submerge',
            'flood victims', 'flood-hit', 'flood-affected', 'flood-ravaged',
            'dam failure', 'levee breach', 'glacial lake outburst', 'inundation',
            # ── Tropical storm / cyclone ──
            'cyclone', 'tropical cyclone', 'hurricane', 'typhoon', 'super typhoon',
            'storm surge', 'tropical storm', 'made landfall',
            'category 4 hurricane', 'category 5 hurricane',
            'category 4 storm', 'category 5 storm',
            # ── Volcanic ──
            'volcanic eruption', 'volcano erupts', 'volcano erupted', 'volcanic ash',
            'ashfall', 'lava flow', 'pyroclastic', 'volcano alert',
            # ── Landslide / mudslide ──
            'landslide', 'landslides', 'mudslide', 'mudflow', 'rockslide', 'debris flow',
            # ── Wildfire ──
            'wildfire', 'wildfires', 'bushfire', 'forest fire', 'wildfire evacuations',
            # ── Drought declared as disaster ──
            'drought emergency', 'drought disaster', 'drought state of emergency',
            # ── Disaster-response framing ──
            'natural disaster', 'disaster zone', 'disaster declared',
            'state of emergency declared', 'state of disaster',
            'disaster relief', 'search and rescue operation', 'humanitarian disaster',
            'gdacs red alert', 'gdacs orange alert', 'red alert issued',
        ],
        'high_intensity_markers': [
            # Magnitude bands (major / great quakes)
            'magnitude 6', 'magnitude 7', 'magnitude 8', 'magnitude 9',
            # Confirmed catastrophic hazards
            'tsunami warning', 'tsunami alert', 'dam collapse', 'dam burst',
            'dam failure', 'category 4 hurricane', 'category 5 hurricane',
            'super typhoon', 'volcanic eruption', 'pyroclastic',
            # Human-toll language
            'thousands killed', 'hundreds killed', 'thousands displaced',
            'mass casualties', 'death toll rises', 'death toll climbs',
            'trapped under rubble', 'state of emergency declared', 'state of disaster',
            # USGS PAGER + GDACS alert escalation
            'pager orange', 'pager red', 'gdacs red alert', 'gdacs orange alert',
        ],
    },
}


# ============================================================
# COUNTRY + SUB-REGION EXTRACTION
# ============================================================
# v1.3.0 (May 19 2026) -- Expanded with sub-region patterns.
#
# Humanitarian journalism often uses specific place names rather than
# parent country names ("El Fasher siege" rather than "Sudan crisis";
# "Rakhine displacement" rather than "Myanmar crisis"). Without these
# sub-region patterns, we'd miss the most editorially-elevated coverage.
#
# Sub-regions are treated as separate "country codes" to preserve
# analytical granularity. Convergence math counts them as distinct
# signals — which is correct, since "Sudan AND Darfur AND El Fasher
# all firing" is meaningfully different signal than "Sudan firing".
#
# Word-boundary matching prevents collisions (e.g. 'niger' won't match
# 'nigerian' or 'nigeria' due to regex \b on both sides).

COUNTRY_PATTERNS = {
    # ─── v1.9.0 (Oct 6 2026) RUSSIA + NORTHERN EURASIA ───
    # This table held 142 countries and NOT RUSSIA. A humanitarian or health
    # story datelined Moscow, Irkutsk or Vladivostok matched no country, and
    # _extract_country_from_text returned None -- so detect_humanitarian_signals
    # dropped the article before any category was ever scanned. Two independent
    # blind spots (no plague vocabulary, no Russia) intersecting exactly where
    # the Oct 2026 Irkutsk case landed.
    #
    # Sub-regions are listed because plague is ENDEMIC in specific natural foci
    # -- the Siberian/Mongolian steppe among them -- so the oblast is the
    # analytically meaningful unit, not the federation.
    'russia':           ['russia', 'russian federation', 'russian'],
    'irkutsk':          ['irkutsk', 'irkutsk region', 'irkutsk oblast', 'shelekhov'],
    'buryatia':         ['buryatia', 'buryat', 'ulan-ude'],
    'siberia':          ['siberia', 'siberian',
                          # v1.10.0: plague natural foci in southern Siberia
                          'altai republic', 'gorno-altaysk', 'kosh-agach',
                          'tuva', 'tyva', 'kyzyl'],
    'russian_far_east': ['russian far east', 'vladivostok', 'primorye', 'khabarovsk'],
    'north_caucasus':   ['north caucasus', 'dagestan', 'chechnya', 'ingushetia'],
    'mongolia':         ['mongolia', 'mongolian', 'ulaanbaatar', 'khovd',
                          'bayan-olgii', 'bayan-ulgii', 'uvs province'],
    'belarus':          ['belarus', 'belarusian'],
    'georgia_country':  ['republic of georgia', 'tbilisi'],
    'armenia':          ['armenia', 'armenian'],
    'azerbaijan':       ['azerbaijan', 'azerbaijani', 'baku'],
    'kyrgyzstan':       ['kyrgyzstan', 'kyrgyz'],
    'tajikistan':       ['tajikistan', 'tajik'],
    'turkmenistan':     ['turkmenistan', 'turkmen'],
    'uzbekistan':       ['uzbekistan', 'uzbek'],
    'kazakhstan':       ['kazakhstan', 'kazakh'],

    # ─── AFRICA: heavy concentration of humanitarian risk ───
    # Egypt
    'egypt':            ['egypt', 'egyptian'],
    # Ethiopia + sub-regions (Tigray, Amhara, Afar -- active conflict zones)
    'ethiopia':         ['ethiopia', 'ethiopian'],
    'tigray':           ['tigray', 'tigrayan'],
    'amhara':           ['amhara'],
    'afar_region':      ['afar region', 'afar conflict'],
    # Sudan + sub-regions (Darfur is its own humanitarian universe)
    'sudan':            ['sudan', 'sudanese'],
    'darfur':           ['darfur', 'darfuri'],
    'el_fasher':        ['el fasher', 'el-fasher', 'al fashir', 'el fasher siege'],
    'khartoum':         ['khartoum'],
    'south_sudan':      ['south sudan', 'south sudanese'],
    # DRC + sub-regions (eastern conflict zones)
    # v1.10.0 (Oct 19 2026): wire copy says "Congo" and "DR Congo" far more
    # often than "DRC" -- and "Congo says confirmed Ebola cases rise..." matched
    # NO country, so the article was dropped before any category was read.
    # Bare 'congo' maps here; Congo-Brazzaville is matched by its longer names.
    'drc':              ['drc', 'democratic republic of the congo',
                          'democratic republic of congo', 'dr congo', 'd.r. congo',
                          'dr. congo', 'rd congo', 'congo-kinshasa', 'kinshasa',
                          'eastern congo', 'congo', 'congolese', 'kasai', 'tshopo',
                          'equateur province', 'sankuru', 'maniema', 'tanganyika province'],
    'north_kivu':       ['north kivu', 'goma', 'kivu province', 'butembo'],
    'south_kivu':       ['south kivu', 'bukavu', 'uvira'],
    'ituri':            ['ituri province', 'ituri district', 'ituri', 'bunia',
                          'mambasa', 'mongbwalu'],
    # Somalia + Horn of Africa specifics
    'somalia':          ['somalia', 'somali'],
    'somaliland':       ['somaliland'],
    'mogadishu':        ['mogadishu'],
    # Sahel + West Africa
    'kenya':            ['kenya', 'kenyan'],
    'nigeria':          ['nigeria', 'nigerian'],
    'borno_state':      ['borno state', 'maiduguri', 'lake chad basin'],
    'chad':             ['chad'],
    'niger':            ['niger', 'nigerien'],
    'mali':             ['mali', 'malian'],
    'burkina_faso':     ['burkina faso', 'burkinabe'],
    # Mozambique + Cabo Delgado (active insurgency)
    'mozambique':       ['mozambique', 'mozambican'],
    'cabo_delgado':     ['cabo delgado', 'palma mozambique'],
    # Equatorial Guinea (Marburg outbreak 2023 -- health-axis coverage)
    'equatorial_guinea': ['equatorial guinea', 'malabo', 'bata equatorial'],
    # ─── v1.4.0 (May 23 2026) Africa health/displacement expansion ───
    # Uganda (Ebola history, largest refugee host in Africa, Marburg risk)
    'uganda':           ['uganda', 'ugandan'],
    'kampala':          ['kampala'],
    # Rwanda (Marburg outbreak 2024; refugees from DRC/Burundi)
    'rwanda':           ['rwanda', 'rwandan'],
    'kigali':           ['kigali'],
    # Burundi (RVF history, displacement, paired with DRC eastern story)
    'burundi':          ['burundi', 'burundian'],
    # Tanzania (Marburg risk; Lake Victoria basin)
    'tanzania':         ['tanzania', 'tanzanian'],
    # Central African Republic (chronic crisis, paired with DRC/Chad)
    'car':              ['central african republic',
                          'car humanitarian', 'central african'],
    'bangui':           ['bangui'],
    # Eritrea (humanitarian gap state; paired with Tigray story)
    'eritrea':          ['eritrea', 'eritrean'],
    # West Africa: Sahel coastal spillover + Ebola "home base" states
    'guinea':           ['guinea conakry', 'guinea republic',
                          'guinean republic', 'conakry'],
    'guinea_bissau':    ['guinea-bissau', 'guinea bissau', 'bissau'],
    'sierra_leone':     ['sierra leone', 'sierra leonean', 'freetown'],
    'liberia':          ['liberia', 'liberian', 'monrovia'],
    'cote_divoire':     ["cote d'ivoire", "cote d ivoire", "côte d'ivoire",
                          'ivory coast', 'ivorian', 'abidjan'],
    'ghana':            ['ghana', 'ghanaian', 'accra'],
    'benin':            ['benin', 'beninese'],
    'togo':             ['togo', 'togolese', 'lome'],
    'senegal':          ['senegal', 'senegalese', 'dakar'],
    'mauritania':       ['mauritania', 'mauritanian'],
    'gambia':           ['gambia', 'gambian'],
    'cameroon':         ['cameroon', 'cameroonian', 'yaounde', 'far north cameroon'],
    'gabon':            ['gabon', 'gabonese'],
    'congo_brazzaville':['republic of the congo', 'republic of congo', 'congo-brazzaville',
                          'congo brazzaville', 'brazzaville'],
    # Angola (refugee receiver from DRC; cholera history)
    'angola':           ['angola', 'angolan', 'luanda'],
    # Botswana (drought/food security exposure; commodities-tracked)
    'botswana':         ['botswana', 'gaborone'],
    # Namibia (climate vulnerability; refugee corridor)
    'namibia':          ['namibia', 'namibian'],
    # Lesotho (food security; SACU economic vulnerability)
    'lesotho':          ['lesotho'],
    # Eswatini (formerly Swaziland; food security)
    'eswatini':         ['eswatini', 'swaziland'],
    # Southern Africa (existing)
    'madagascar':       ['madagascar', 'malagasy', 'antananarivo'],
    'malawi':           ['malawi'],
    'zambia':           ['zambia'],
    'zimbabwe':         ['zimbabwe', 'zimbabwean'],
    'south_africa':     ['south africa', 'south african'],
    # North Africa
    'morocco':          ['morocco', 'moroccan'],
    'tunisia':          ['tunisia', 'tunisian'],
    'algeria':          ['algeria', 'algerian'],
    'libya':            ['libya', 'libyan'],

    # ─── ASIA: humanitarian gaps without Asifah trackers ───
    # Myanmar + sub-regions (Rakhine = Rohingya story; Karen + Shan = ethnic conflict)
    'myanmar':          ['myanmar', 'burma', 'burmese'],
    'rakhine':          ['rakhine state', 'rakhine', 'rohingya'],
    'karen_state':      ['karen state', 'karenni', 'kayah'],
    'shan_state':       ['shan state'],
    'kachin_state':     ['kachin state', 'kachin'],
    'sagaing':          ['sagaing region', 'sagaing'],
    # Bangladesh + Cox's Bazar (Rohingya refugee camps)
    'bangladesh':       ['bangladesh', 'bangladeshi'],
    'coxs_bazar':       ["cox's bazar", 'kutupalong'],
    # Sri Lanka, Afghanistan, Nepal, SE Asia
    'sri_lanka':        ['sri lanka', 'sri lankan'],
    'afghanistan':      ['afghanistan', 'afghan'],
    'kabul':            ['kabul'],
    'kandahar':         ['kandahar'],
    'nepal':            ['nepal', 'nepalese', 'nepali'],
    'vietnam':          ['vietnam', 'vietnamese'],
    'philippines':      ['philippines', 'filipino'],
    'indonesia':        ['indonesia', 'indonesian'],
    'thailand':         ['thailand', 'thai'],
    'laos':             ['laos', 'lao'],
    'cambodia':         ['cambodia', 'cambodian'],

    # ─── AMERICAS: humanitarian gaps without Asifah trackers ───
    'jamaica':          ['jamaica', 'jamaican'],
    # Haiti + sub-regions (capital + northern gang corridor)
    'haiti':            ['haiti', 'haitian'],
    'port_au_prince':   ['port-au-prince', 'port au prince'],
    'cap_haitien':      ['cap-haitien', 'cap haitien'],
    'el_salvador':      ['el salvador', 'salvadoran'],
    'honduras':         ['honduras', 'honduran'],
    'guatemala':        ['guatemala', 'guatemalan'],
    'nicaragua':        ['nicaragua', 'nicaraguan'],
    'argentina':        ['argentina', 'argentinian', 'argentine'],

    # ─── DISASTER-PRONE SWEEP (Jul 1 2026): seismic arcs, monsoon-flood belts,
    #     hurricane/cyclone tracks, and Ring-of-Fire volcanic zones. Many of these
    #     had NO country pattern, so their disaster + humanitarian articles were
    #     silently dropped at attribution (_extract_country_from_text). This closes
    #     that gap for ALL categories, not just natural_disaster. ───
    # -- Latin America + Caribbean (Andean/Caribbean seismic + Atlantic storms) --
    'venezuela':          ['venezuela', 'venezuelan', 'caracas', 'maracaibo', 'carupano', 'carúpano', 'cumana', 'cumaná', 'guiria', 'güiria', 'sucre state'],
    'colombia':           ['colombia', 'colombian'],
    'mexico':             ['mexico', 'mexican'],
    'chile':              ['chile', 'chilean'],
    'peru':               ['peru', 'peruvian'],
    'ecuador':            ['ecuador', 'ecuadorian', 'ecuadorean'],
    'bolivia':            ['bolivia', 'bolivian'],
    'brazil':             ['brazil', 'brazilian'],
    'paraguay':           ['paraguay', 'paraguayan'],
    'uruguay':            ['uruguay', 'uruguayan'],
    'panama':             ['panama', 'panamanian'],
    'costa_rica':         ['costa rica', 'costa rican'],
    'dominican_republic': ['dominican republic'],
    'puerto_rico':        ['puerto rico', 'puerto rican'],
    'trinidad_tobago':    ['trinidad and tobago'],
    'dominica':           ['dominica'],
    'bahamas':            ['bahamas', 'bahamian'],
    # -- Europe / Mediterranean (Aegean-Anatolian seismic + Etna/Iceland volcanic) --
    'turkey':             ['turkey', 'turkish', 'turkiye', 'türkiye'],
    'greece':             ['greece', 'greek'],
    'italy':              ['italy', 'italian'],
    'iceland':            ['iceland', 'icelandic'],
    'portugal':           ['portugal', 'portuguese'],
    # -- South / Central Asia (Himalayan belt + monsoon floods) --
    'pakistan':           ['pakistan', 'pakistani'],
    'india':              ['india', 'indian'],
    # -- East Asia + Pacific (Ring of Fire, typhoon track) --
    'japan':              ['japan', 'japanese'],
    # v1.10.0: 'inner mongolia' is CHINA. It is longer than 'mongolia' and
    # starts earlier in the same phrase, so it wins attribution.
    'china':              ['china', 'chinese', 'inner mongolia', 'bayannur',
                            'hohhot', 'xilingol'],
    'taiwan':             ['taiwan', 'taiwanese'],
    'south_korea':        ['south korea', 'south korean'],
    'papua_new_guinea':   ['papua new guinea'],
    'vanuatu':            ['vanuatu'],
    'fiji':               ['fiji', 'fijian'],
    'tonga':              ['tonga', 'tongan'],
    'solomon_islands':    ['solomon islands'],
    'new_zealand':        ['new zealand'],

    # ─── TRACKED COUNTRIES: listed so we can dedupe vs regional BLUFs ───
    # Note: These ARE captured in their own Asifah trackers — humanitarian
    # signals from these still fire here but are flagged is_tracked_country=True
    # for the convergence aggregator's downstream handling.
    # Gaza + sub-regions (each Gaza zone is a distinct humanitarian story)
    'gaza':             ['gaza', 'gaza strip'],
    'gaza_north':       ['northern gaza', 'gaza city', 'beit hanoun', 'jabaliya'],
    'khan_younis':      ['khan younis', 'khan yunis'],
    'rafah':            ['rafah'],
    # Lebanon + Bekaa (humanitarian zones outside the south)
    'lebanon':          ['lebanon', 'lebanese'],
    'bekaa_valley':     ['bekaa valley', 'bekaa'],
    # Syria
    'syria':            ['syria', 'syrian'],
    'aleppo':           ['aleppo'],
    'idlib':            ['idlib'],
    # Yemen + sub-regions (Hodeidah = port crisis; Sanaa = political; Aden = displacement)
    'yemen':            ['yemen', 'yemeni'],
    'hodeidah':         ['hodeidah', 'hudaydah', 'al hudaydah'],
    'sanaa':            ['sanaa', "sana'a", 'sana a'],
    'aden':             ['aden'],
    'saada':            ['saada', 'sa\'dah', 'sa dah'],
    # Iran, Cuba (already Asifah-tracked)
    'iran':             ['iran', 'iranian'],
    'cuba':             ['cuba', 'cuban'],
}

# Countries with full Asifah rhetoric/stability trackers (their humanitarian
# signals are flagged is_tracked_country=True downstream — they still count
# toward convergence aggregation but are also visible in their own BLUFs).
# Includes sub-regions of tracked countries (Khan Younis = tracked under Gaza).
TRACKED_COUNTRIES = {
    'lebanon', 'bekaa_valley',
    'syria', 'aleppo', 'idlib',
    'yemen', 'hodeidah', 'sanaa', 'aden', 'saada',
    'iran',
    'cuba',
    'gaza', 'gaza_north', 'khan_younis', 'rafah',
    # Disaster-prone countries that ALSO have full Asifah trackers (Jul 1 2026):
    # flagged so their disaster/humanitarian signals still count toward convergence
    # but are deprioritized vs genuinely novel (untracked) countries in the sort.
    'venezuela', 'turkey', 'china', 'taiwan', 'japan', 'india', 'pakistan',
    'chile', 'peru',
}

# Country-name length sort: match longest first to avoid sub-string collisions.
# Examples: 'south sudan' must match before 'sudan'; 'khan younis' before 'gaza';
# 'el fasher' before 'darfur'; 'cabo delgado' before 'mozambique'.
_COUNTRY_TOKENS_SORTED = []
for country_code, patterns in COUNTRY_PATTERNS.items():
    for pattern in patterns:
        _COUNTRY_TOKENS_SORTED.append((pattern, country_code))
_COUNTRY_TOKENS_SORTED.sort(key=lambda kv: -len(kv[0]))
# Sub-region -> country, for attribution (v1.10.0). Every sub-region code in
# COUNTRY_PATTERNS must appear here, or a headline naming the country first
# and the place second will lose the place.
SUBREGION_PARENT = {
    'irkutsk': 'russia', 'buryatia': 'russia', 'siberia': 'russia',
    'russian_far_east': 'russia', 'north_caucasus': 'russia',
    'tigray': 'ethiopia', 'amhara': 'ethiopia', 'afar_region': 'ethiopia',
    'darfur': 'sudan', 'el_fasher': 'sudan', 'khartoum': 'sudan',
    'north_kivu': 'drc', 'south_kivu': 'drc', 'ituri': 'drc',
    'somaliland': 'somalia', 'mogadishu': 'somalia',
    'borno_state': 'nigeria', 'cabo_delgado': 'mozambique',
    'kampala': 'uganda', 'kigali': 'rwanda', 'bangui': 'car',
    'rakhine': 'myanmar', 'karen_state': 'myanmar', 'shan_state': 'myanmar',
    'kachin_state': 'myanmar', 'sagaing': 'myanmar', 'coxs_bazar': 'bangladesh',
    'kabul': 'afghanistan', 'kandahar': 'afghanistan',
    'port_au_prince': 'haiti', 'cap_haitien': 'haiti',
    'gaza_north': 'gaza', 'khan_younis': 'gaza', 'rafah': 'gaza',
    'bekaa_valley': 'lebanon', 'aleppo': 'syria', 'idlib': 'syria',
    'hodeidah': 'yemen', 'sanaa': 'yemen', 'aden': 'yemen', 'saada': 'yemen',
}
# Display names the .title() rule gets wrong ("Drc"). v1.10.0.
_COUNTRY_LABELS = {'drc': 'DR Congo', 'congo_brazzaville': 'Congo-Brazzaville',
                   'car': 'Central African Republic', 'uae': 'UAE', 'usa': 'USA', 'uk': 'UK'}
# Precompiled once (v1.10.0): ~250 patterns x ~500 articles per scan.
_COUNTRY_RX = {p: re.compile(r'\b' + re.escape(p) + r'\b') for p, _c in _COUNTRY_TOKENS_SORTED}


# ============================================================
# SEVERITY SCORING
# ============================================================
SEVERITY_BASELINE = 1   # signal exists, low confidence
SEVERITY_MEDIUM   = 2   # signal + intensity language
SEVERITY_HIGH     = 3   # signal + high-intensity marker

# ─── Convergence thresholds ───
#
# v1.0 thresholds (April 2026): calibrated when detector read ONLY from ME
# tracker article pools (~80 articles per scan, mostly conflict-themed).
# At that scale, 6+ countries firing simultaneously was a genuinely rare
# signal worth elevating to L4 ACTIVE.
#
# v1.3 (May 2026): humanitarian_article_gatherer.py now feeds a much larger
# article pool (~300-800 articles per scan, drawn from ReliefWeb + UN agencies
# + GDELT humanitarian queries + Brave sub-region results). Plus 77 country/
# sub-region codes vs the old 46.
#
# EXPECTED POST-DEPLOY BEHAVIOR:
#   - countries_active will jump significantly (likely 8-15 per scan)
#   - categories_active will routinely hit 4+ (food + displacement + aid alone
#     fire daily across multiple countries)
#   - L4-L5 may become the default state rather than the exceptional one
#
# IF L5 GLOBAL fires on every scan after deploy, tune one of three ways:
#   (a) Raise CONVERGENCE_GLOBAL_MIN to 14-15 countries
#   (b) Change CONVERGENCE_CATEGORIES_FOR_GLOBAL from OR (4+ alone) to AND
#       (require BOTH 10+ countries AND 5+ categories simultaneously)
#   (c) Filter tracked-country signals out of convergence count so only
#       NOVEL countries (countries without their own Asifah tracker) drive
#       elevation — Sudan/Yemen/Gaza/Lebanon already have other surfaces
#
# Recommend observing 1-2 weeks of real data before tuning. The first
# scans will show what's actually firing vs theoretical expectations.

CONVERGENCE_FORMING_MIN  = 3   # 3-5 countries -> L3
CONVERGENCE_ACTIVE_MIN   = 6   # 6-9 countries -> L4
CONVERGENCE_GLOBAL_MIN   = 10  # 10+ countries -> L5
CONVERGENCE_CATEGORIES_FOR_GLOBAL = 4  # OR 4+ categories simultaneously -> L5


# ============================================================
# DETECTION FUNCTIONS
# ============================================================
def _scan_article_text(text, category_cfg):
    """
    Scan a piece of text against a category's keywords.
    Returns (matched, severity, matched_keywords).
    """
    if not text:
        return (False, 0, [])
    text_lower = text.lower()
    matches = [kw for kw in category_cfg['keywords'] if kw in text_lower]
    if not matches:
        return (False, 0, [])

    # Severity: high if any high-intensity marker present
    high_markers = category_cfg.get('high_intensity_markers', [])
    if any(m in text_lower for m in high_markers):
        return (True, SEVERITY_HIGH, matches)

    # Medium if 2+ keyword matches
    if len(matches) >= 2:
        return (True, SEVERITY_MEDIUM, matches)

    return (True, SEVERITY_BASELINE, matches)


def _extract_country_from_text(text):
    """
    Extract the most likely country mentioned in a piece of text.
    Returns canonical country code or None.

    Uses longest-pattern-first matching to avoid e.g. 'south sudan'
    being captured by 'sudan'.
    """
    if not text:
        return None
    text_lower = text.lower()
    # v1.10.0 (Oct 19 2026) -- the EARLIEST-mentioned country is the subject;
    # then the most specific place INSIDE that country wins.
    # Longest-pattern-anywhere picked the country a headline merely mentioned
    # over the one it was about:
    #   "Ebola spreads to sixth DR Congo province, raising fears it could
    #    spread to South Sudan"  ->  south_sudan  (11 chars beat 'dr congo').
    # But the sub-region precision longest-first gave must survive:
    #   "Sudan: famine spreads in Darfur as El Fasher siege..." -> el_fasher.
    # So: earliest match picks the COUNTRY; within that country (itself plus
    # its sub-regions, SUBREGION_PARENT) the longest pattern picks the PLACE.
    # 'south sudan' still beats 'sudan' (starts earlier); word boundaries
    # still stop 'iran' matching 'transparent'.
    hits = []
    for pattern, country_code in _COUNTRY_TOKENS_SORTED:
        m = _COUNTRY_RX[pattern].search(text_lower)
        if m:
            hits.append((m.start(), -len(pattern), country_code))
    if not hits:
        return None
    hits.sort()
    first = hits[0][2]
    if first in SUBREGION_PARENT:
        return first                       # the headline led with a place: keep it
    subs = [h for h in hits if SUBREGION_PARENT.get(h[2]) == first]
    if subs:
        return min(subs, key=lambda h: (h[1], h[0]))[2]     # longest, then earliest
    return first


# ── Reported toll (v1.10.0, Oct 19 2026) ───────────────────────────────
# Keyword matching says WHAT; it never said HOW BIG. A 4,000-death epidemic
# and a single suspected case produced the same signal and the same rank, and
# the epidemic sat below every GDACS alert. Parse the figure the article
# itself prints. Largest figure seen this cycle per country wins (outbreak
# tolls are cumulative). Provenance is carried, never implied.
HEALTH_DEATHS_HIGH = 100        # reported deaths that make a health signal severity 3
_NUM = r'(\d{1,3}(?:,\d{3})+|\d+)'
# v1.16.0 (Dec 28 2026) -- A CASE COUNT IS NOT A DEATH COUNT.
# GDELT gave "Congo's Ebola Outbreak Surpasses 14,000 Cases with Over 7,000
# Deaths Amid Violence" with the same text as its description, and the article
# text is "title description" with no stop between them. The verb-led death
# pattern read "Deaths Amid Violence Congo's Ebola Outbreak Surpasses 14,000"
# across the join and stored 14,000 deaths: the case count. Three guards:
#   * a figure followed by a case word (cases, infections, infected,
#     patients) is never a death figure;
#   * the words between "deaths" and its verb may not hold a number, so the
#     pattern cannot jump over "7,000" to the next figure;
#   * deaths can never be higher than cases in one text (see _reported_toll).
_NOT_CASES = (r'(?![\d,]*\s*(?:(?!(?:as|and|while|with|but|among|from)\b)[a-z]+\s+){0,2}?'
              r'(?:cases?|infections?|infected|patients|people infected)\b)')
_GAP = r'(?:\s+(?!(?:cases?|infections?|infected)\b)[^\s.;:\d]+){0,6}?'
_DEATH_RX = [
    re.compile(_NUM + r'\s+(?:confirmed\s+|reported\s+|suspected\s+|probable\s+|people\s+|more\s+)?'
               r'(?:ebola\s+|marburg\s+|cholera\s+|mpox\s+|plague\s+)?'   # v1.11.0
               r'(?:deaths|dead|fatalities|killed|lives)\b', re.I),
    # v1.12.0 -- verb-first phrasing: "Hurricane kills 230", "Ebola has claimed 40 lives".
    re.compile(r'\b(?:kill(?:s|ed|ing)?|claim(?:s|ed)?|left)\s+(?:at least\s+|more than\s+|over\s+|'
               r'nearly\s+|almost\s+|some\s+)?' + _NUM + _NOT_CASES + r'(?:\s+(?:people|lives|dead|persons))?\b'
               r'(?!\s*(?:%|percent|km|kilometres|miles|metres|meters|homes|houses|cattle|livestock))', re.I),
    re.compile(r'(?:death toll|deaths|dead|fatalities)' + _GAP + r'\s+(?:has\s+|have\s+)?'
               r'(?:rises?|rose|climbs?|climbed|reach(?:es|ed)?|pass(?:es|ed)?|tops?|topped|'
               r'surpass(?:es|ed)?|exceeds?|exceeded|hits?|nears?|neared|nearing|stands?|stood|is|at|of|now)\s+'
               r'(?:to\s+)?(?:over\s+|more than\s+|nearly\s+|almost\s+|about\s+|at\s+)?' + _NUM + _NOT_CASES, re.I),
    # v1.16.0 -- "more than 7,000 have died", "7,070 people died".
    re.compile(r'(?:at least\s+|more than\s+|over\s+|nearly\s+|almost\s+|some\s+)?' + _NUM +
               r'\s+(?:people\s+|patients\s+|of\s+them\s+)?(?:have\s+|had\s+)?died\b', re.I),
]
_CASE_RX = [
    re.compile(_NUM + r'\s+(?:confirmed\s+|reported\s+|new\s+)?'
               r'(?:ebola\s+|marburg\s+|cholera\s+|mpox\s+|plague\s+)?cases\b', re.I),   # v1.11.0
    re.compile(r'cases\s+(?:rise|rose|climb|reach|pass|top|surpass|exceed|hit)\w*\s+'
               r'(?:to\s+)?(?:over\s+|more than\s+)?' + _NUM, re.I),
    # v1.16.0 -- "14,000 infected", "14,032 confirmed infections".
    re.compile(_NUM + r'\s+(?:people\s+)?(?:confirmed\s+|reported\s+)?'
               r'(?:infected|infections)\b', re.I),
]
# v1.16.0 -- suspected and probable cases are counted apart. A confirmed count
# and a "confirmed plus suspected" count are different numbers; the card shows
# the confirmed (or plain) figure, and a suspected figure only when no article
# gives any other (cholera is often reported only as suspected cases).
_SUSPECT_CASE_RX = [
    re.compile(_NUM + r'\s+(?:new\s+)?(?:(?:suspected|probable)(?:\s+(?:and|or)\s+(?:confirmed|suspected|probable))?|confirmed\s+(?:and|or|plus)\s+(?:suspected|probable))\s+'
               r'(?:ebola\s+|marburg\s+|cholera\s+|mpox\s+|plague\s+)?cases\b', re.I),
    re.compile(_NUM + r'\s+(?:cases|infections)\s*\(?\s*(?:including|incl\.?)\s+(?:suspected|probable)', re.I),
]


# v1.11.0 (Oct 29 2026) -- ordinal case counts. Spread-country coverage is
# written "Kenya confirms ninth Ebola case" / "Nigeria confirms first case",
# which no numeric pattern reads, so the very countries that matter most for
# spread carried NO toll at all.
_ORDINALS = {'first': 1, 'second': 2, 'third': 3, 'fourth': 4, 'fifth': 5,
             'sixth': 6, 'seventh': 7, 'eighth': 8, 'ninth': 9, 'tenth': 10,
             'eleventh': 11, 'twelfth': 12, 'thirteenth': 13, 'fourteenth': 14,
             'fifteenth': 15, 'sixteenth': 16, 'seventeenth': 17,
             'eighteenth': 18, 'nineteenth': 19, 'twentieth': 20}
_ORDINAL_CASE_RX = re.compile(
    r'\b(' + '|'.join(_ORDINALS) + r')\s+(?:confirmed\s+|new\s+|imported\s+|positive\s+)?'
    r'(?:[a-z]+\s+)?(?:case|patient|infection)\b', re.I)
_CARDINALS = {'one': 1, 'two': 2, 'three': 3, 'four': 4, 'five': 5, 'six': 6, 'seven': 7,
              'eight': 8, 'nine': 9, 'ten': 10, 'eleven': 11, 'twelve': 12, 'thirteen': 13,
              'fourteen': 14, 'fifteen': 15, 'sixteen': 16, 'seventeen': 17,
              'eighteen': 18, 'nineteen': 19, 'twenty': 20}
_CARDINAL_CASE_RX = re.compile(
    r'\b(' + '|'.join(_CARDINALS) + r')\s+(?:new\s+|confirmed\s+|more\s+)?(?:[a-z]+\s+)?cases\b', re.I)
_CARDINAL_DEATH_RX = re.compile(
    r'\b(' + '|'.join(_CARDINALS) + r')\s+(?:new\s+|confirmed\s+|more\s+)?(?:[a-z]+\s+)?(?:deaths|dead)\b', re.I)
_ORDINAL_DEATH_RX = re.compile(
    r'\b(' + '|'.join(_ORDINALS) + r')\s+(?:[a-z]+\s+)?(?:death|fatality)\b', re.I)


def _reported_toll(text):
    """(deaths, cases) printed in `text`, as the largest figure found; 0 if none."""
    d, c, _ = _toll_detail(text)
    return d, c


def _toll_detail(text):
    """(deaths, cases, cases_are_suspected). v1.16.0: the third value is True
    when no confirmed or plain case figure was printed and `cases` counts
    suspected or probable cases."""
    def _ordinal(rx, table=_ORDINALS):
        best = 0
        for m in rx.finditer(text or ''):
            best = max(best, table.get(m.group(1).lower(), 0))
        return best

    def _best(rxs):
        best = 0
        for rx in rxs:
            for m in rx.finditer(text or ''):
                try:
                    n = int(m.group(1).replace(',', ''))
                except (ValueError, IndexError):
                    continue
                if (1900 <= n <= 2100 and ',' not in m.group(1)
                        and not m.group(0).lower().startswith(m.group(1))):
                    continue      # "...toll in 2026" is a year; "2,000" is a count
                if n < 10_000_000:
                    best = max(best, n)
        return best
    deaths = max(_best(_DEATH_RX), _ordinal(_ORDINAL_DEATH_RX),
                 _ordinal(_CARDINAL_DEATH_RX, _CARDINALS))
    cases = max(_best(_CASE_RX), _ordinal(_ORDINAL_CASE_RX),
                _ordinal(_CARDINAL_CASE_RX, _CARDINALS))
    # v1.16.0 -- a figure that counts suspected cases is not a confirmed count.
    _sus = _best(_SUSPECT_CASE_RX)
    if _sus and cases == _sus:
        cases = 0
    suspected = bool(_sus and not cases)
    if suspected:
        cases = _sus
    # v1.16.0 -- the dead are among the cases. A text whose death figure is as
    # high as its case figure has read one number twice; drop the death figure
    # (missing, never wrong). Small counts can be equal ("first case dies").
    if cases >= 20 and deaths >= cases:
        deaths = 0
    return deaths, cases, suspected


def _toll_phrase(deaths, cases, suspected=False):
    bits = []
    if deaths:
        bits.append(f'{deaths:,} death{"" if deaths == 1 else "s"}')
    if cases:
        bits.append(f'{cases:,} {"suspected " if suspected else ""}case{"" if cases == 1 else "s"}')
    return ', '.join(bits)


# ══════════════════════════════════════════════════════════════════════
# OUTBREAK SPREAD READ  (v1.11.0, Oct 29 2026)
# ══════════════════════════════════════════════════════════════════════
# Rachel, Oct 29: "growing headlines of what's happening in Kenya on Ebola but
# NOTHING popping into the GPI." The detector DID see Kenya -- and Uganda, and
# Nigeria -- each as its own L5 health row at priority 7, below a cyclone and
# three annual UNHCR statistics. What it could not do was CONNECT them.
#
# Four countries with the same disease is not four stories, it is one: an
# outbreak leaving its epicentre. And WHERE it went is the finding. Spread to a
# bordering country is the expected next step of any outbreak; spread to a
# country that borders NO affected country (Nigeria, from a traveller out of
# Uganda) is importation along travel routes -- the pattern that turns a
# regional outbreak into a corridor outbreak. That distinction is the unasked
# question a reader needs answered.
#
# Two honesty rules built in:
#   * CONFIRMED vs PREPAREDNESS. "Kenya on alert", "suspected cases test
#     negative", "screening at the border" are not cases. A country whose
#     coverage is preparedness-only is held at WATCH and never counted as a
#     spread node. Confirmation language wins when both appear.
#   * Contiguity is only claimed from the table below. A pair not in it is
#     'unknown', never assumed either way.
DISEASE_FAMILIES = {
    'ebola':     ('Ebola',            r'\b(?:ebola\w*|bundibugyo|sudan virus)\b'),
    'marburg':   ('Marburg',          r'\bmarburg\b'),
    'cholera':   ('cholera',          r'\bcholera\b'),
    'mpox':      ('mpox',             r'\b(?:mpox|monkeypox)\b'),
    'plague':    ('plague',           r'\b(?:plague|yersinia|black death)\b'),
    'avian_flu': ('avian influenza',  r'\b(?:h5n1|h5n5|h7n9|avian (?:flu|influenza)|bird flu)\b'),
    'lassa':     ('Lassa fever',      r'\blassa\b'),
    'nipah':     ('Nipah',            r'\bnipah\b'),
    'anthrax':   ('anthrax',          r'\banthrax\b'),
    'rvf':       ('Rift Valley fever', r'\brift valley fever\b'),
    'cchf':      ('Crimean-Congo haemorrhagic fever', r'\bcrimean[- ]congo\b'),
}
_DISEASE_RX = {k: re.compile(v[1], re.I) for k, v in DISEASE_FAMILIES.items()}
# Person-to-person or no-countermeasure pathogens: a confirmed new country is
# high intensity by itself. Cholera / mpox / avian flu spread is MEDIUM.
HIGH_CONSEQUENCE_DISEASES = {'ebola', 'marburg', 'plague', 'nipah', 'cchf', 'lassa'}

_LOCAL_CONFIRM_RX = re.compile(
    r'\b(?:confirm(?:s|ed)?|record(?:s|ed)?|report(?:s|ed)?|detect(?:s|ed)?|register(?:s|ed)?|'
    r'identif(?:y|ies|ied))\b[^.;]{0,60}\b(?:case|cases|death|deaths|infection|infections|patient)\b'
    r'|\b(?:died|dies|death) (?:of|from) (?:ebola|marburg|plague|cholera)\b'
    r'|\btest(?:s|ed)? positive\b|\bfirst (?:confirmed )?case\b', re.I)
_PREPAREDNESS_RX = re.compile(
    r'\b(?:on (?:high )?alert|heighten\w* (?:vigilance|surveillance|alert)|'
    r'step(?:s|ped)? up (?:surveillance|screening|preparedness)|screening|preparedness|'
    r'test(?:s|ed)? negative|ruled out|no (?:new |confirmed |local )?(?:ebola |marburg )?cases?|'
    r'has no ebola|free of ebola|quarantine centres?)\b', re.I)

# Africa sub-regions, for "cases now span East and West Africa".
AFRICA_SUBREGION = {}
for _sr, _cs in {
        'East Africa':     ('kenya', 'uganda', 'tanzania', 'rwanda', 'burundi', 'south_sudan',
                            'ethiopia', 'somalia', 'somaliland', 'eritrea'),
        'Central Africa':  ('drc', 'congo_brazzaville', 'car', 'cameroon', 'gabon', 'chad',
                            'equatorial_guinea'),
        'West Africa':     ('nigeria', 'ghana', 'senegal', 'guinea', 'guinea_bissau', 'liberia',
                            'sierra_leone', 'cote_divoire', 'mali', 'burkina_faso', 'niger',
                            'benin', 'togo', 'gambia', 'mauritania'),
        'Southern Africa': ('south_africa', 'zambia', 'zimbabwe', 'malawi', 'mozambique',
                            'botswana', 'namibia', 'angola', 'lesotho', 'eswatini', 'madagascar'),
        'North Africa':    ('egypt', 'libya', 'tunisia', 'algeria', 'morocco', 'sudan')}.items():
    for _c in _cs:
        AFRICA_SUBREGION[_c] = _sr

# Land borders, for the contiguity read. Symmetric; built from the pairs below.
# Coverage is the outbreak belt and its neighbours -- a pair absent here reads
# 'unknown', never 'non-contiguous'.
_BORDER_PAIRS = [
    ('drc', 'uganda'), ('drc', 'rwanda'), ('drc', 'burundi'), ('drc', 'south_sudan'),
    ('drc', 'car'), ('drc', 'congo_brazzaville'), ('drc', 'angola'), ('drc', 'zambia'),
    ('drc', 'tanzania'), ('uganda', 'kenya'), ('uganda', 'south_sudan'), ('uganda', 'rwanda'),
    ('uganda', 'tanzania'), ('kenya', 'tanzania'), ('kenya', 'ethiopia'), ('kenya', 'somalia'),
    ('kenya', 'south_sudan'), ('rwanda', 'burundi'), ('rwanda', 'tanzania'),
    ('burundi', 'tanzania'), ('south_sudan', 'sudan'), ('south_sudan', 'ethiopia'),
    ('south_sudan', 'car'), ('ethiopia', 'somalia'), ('ethiopia', 'sudan'),
    ('ethiopia', 'eritrea'), ('tanzania', 'zambia'), ('tanzania', 'malawi'),
    ('tanzania', 'mozambique'), ('zambia', 'angola'), ('zambia', 'malawi'),
    ('zambia', 'zimbabwe'), ('zambia', 'mozambique'), ('car', 'chad'), ('car', 'cameroon'),
    ('car', 'sudan'), ('car', 'congo_brazzaville'), ('congo_brazzaville', 'gabon'),
    ('congo_brazzaville', 'cameroon'), ('congo_brazzaville', 'angola'),
    ('cameroon', 'nigeria'), ('cameroon', 'chad'), ('cameroon', 'gabon'),
    ('cameroon', 'equatorial_guinea'), ('nigeria', 'niger'), ('nigeria', 'chad'),
    ('nigeria', 'benin'), ('benin', 'togo'), ('togo', 'ghana'), ('ghana', 'cote_divoire'),
    ('ghana', 'burkina_faso'), ('cote_divoire', 'liberia'), ('cote_divoire', 'guinea'),
    ('cote_divoire', 'mali'), ('liberia', 'sierra_leone'), ('liberia', 'guinea'),
    ('sierra_leone', 'guinea'), ('guinea', 'senegal'), ('guinea', 'mali'),
    ('senegal', 'mali'), ('senegal', 'gambia'), ('sudan', 'chad'), ('sudan', 'egypt'),
    ('sudan', 'libya'),
]
_BORDERS = {}
for _a, _b in _BORDER_PAIRS:
    _BORDERS.setdefault(_a, set()).add(_b)
    _BORDERS.setdefault(_b, set()).add(_a)

# Why a spread country matters beyond its case count. Editorial, kept short, and
# phrased as exposure -- never as a prediction of what will happen there.
SPREAD_HUB_PROFILE = {
    'kenya':     ("East Africa's main air hub (Nairobi) and the Mombasa port that feeds the "
                  "Northern Corridor to Uganda, Rwanda, South Sudan and eastern DR Congo"),
    'nigeria':   ("Africa's most populous country, with Lagos and Abuja as West Africa's "
                  "largest air gateways"),
    'uganda':    "Entebbe's air links and the inland end of the Northern Corridor",
    'tanzania':  ("Dar es Salaam port and the Central Corridor into Rwanda, Burundi and "
                  "eastern DR Congo"),
    'rwanda':    "Kigali, a regional air and conference hub",
    'ethiopia':  "Addis Ababa, the continent's largest connecting air hub",
    'south_sudan': "a near-collapsed health system and refugee flows across porous borders",
    'burundi':   "one of the region's weakest health systems",
    'south_africa': "Johannesburg, southern Africa's air and financial hub",
    'egypt':     "Cairo, the hinge between Africa, the Gulf and Europe",
    'ghana':     "Accra, a West African air and trade hub",
    'senegal':   "Dakar, West Africa's Atlantic air gateway",
    'cote_divoire': "Abidjan, West Africa's largest port economy",
    'zambia':    "the Copperbelt freight routes to southern African ports",
    'angola':    "Luanda's oil-economy air links to Europe and Brazil",
    'sudan':     "a war-shattered health system and mass displacement",
}

# Imported cases OUTSIDE Africa. NOT added to COUNTRY_PATTERNS on purpose: a
# headline like "France pledges aid to Sudan" would then attribute Sudan's
# famine to France under the earliest-mention rule. Read here only, only from
# health articles, and only as "X confirms/reports a case".
_IMPORT_DESTINATIONS = {
    'France': r'\b(?:france|french)\b', 'United States': r'\b(?:united states|u\.s\.|us|american)\b',
    'United Kingdom': r'\b(?:united kingdom|uk|britain|british)\b', 'Belgium': r'\bbelgi(?:um|an)\b',
    'Germany': r'\bgerman(?:y)?\b', 'Italy': r'\bital(?:y|ian)\b', 'Spain': r'\bspa(?:in|nish)\b',
    'India': r'\bindia(?:n)?\b', 'China': r'\bchin(?:a|ese)\b', 'UAE': r'\b(?:uae|emirati|dubai)\b',
    'Saudi Arabia': r'\bsaudi\b', 'Turkey': r'\b(?:turkey|turkish|türkiye)\b',
}
_IMPORT_VERB_RX = re.compile(r'\b(?:confirm|report|record|detect|identif)\w*\b[^.;]{0,50}'
                             r'\b(?:case|patient|infection)\b', re.I)

# Filled by detect_humanitarian_signals each run; read by the spread builder.
_LAST_HEALTH_CONTEXT = {}


def _diseases_in(text):
    return sorted(k for k, rx in _DISEASE_RX.items() if rx.search(text or ''))


def _parent_country(code):
    return SUBREGION_PARENT.get(code, code)


def _country_label(code):
    return _COUNTRY_LABELS.get(code) or str(code).replace('_', ' ').title()


def recently_affected_countries(toll_history, days=21):
    """Countries with a reported case or death in toll history within `days`.

    v1.12.0 -- contiguity memory. Coverage is uneven cycle to cycle: on Oct 29
    Uganda's articles carried no confirmation, so Uganda dropped out of the
    affected set and Kenya was told it borders "no affected country". Used for
    the CONTIGUITY test only -- a remembered country is never itself reported
    as a spread node this cycle."""
    out = set()
    if not isinstance(toll_history, dict):
        return out
    try:
        cutoff = (datetime.now(timezone.utc) - timedelta(days=days)).strftime('%Y-%m-%d')
    except Exception:
        return out
    for c, rec in (toll_history.get('countries') or {}).items():
        for e in (rec or {}).get('daily') or []:
            if e.get('date', '') >= cutoff and (e.get('deaths') or e.get('cases')):
                out.add(_parent_country(c))
                break
    return out


def mark_outbreak_spread(signals, recent_affected=None):
    """Find multi-country outbreaks, tag spread nodes, and return synthesis records.

    Mutates node signals in place (growing_concern, spread_node, headline) and
    returns [{disease, epicentre, nodes, ...}] for build_outbreak_spread_signals.
    """
    ctx = _LAST_HEALTH_CONTEXT or {}
    by_disease = {}
    for s in signals or []:
        if s.get('category') != 'health_emergency' or s.get('watch_only'):
            continue
        if not (s.get('local_cases') or s.get('reported_deaths') or s.get('reported_cases')):
            continue
        ev_all = s.get('disease_evidence')
        for dz in s.get('diseases') or []:
            if isinstance(ev_all, dict):                       # v1.15.0
                ev = ev_all.get(dz) or {}
                if not (ev.get('confirmed') or ev.get('deaths') or ev.get('cases')):
                    continue        # this country's coverage only MENTIONS the disease
            by_disease.setdefault(dz, {}).setdefault(_parent_country(s['country']), []).append(s)

    out = []
    for dz, per_country in by_disease.items():
        if len(per_country) < 2:
            continue

        def _mag(c, _dz=dz):
            # v1.15.0: figures from articles naming THIS disease only
            sigs = per_country[c]
            def _f(x, k):
                ev = (x.get('disease_evidence') or {}).get(_dz)
                if isinstance(x.get('disease_evidence'), dict):
                    return int((ev or {}).get(k) or 0)
                return int(x.get('reported_' + k) or 0)
            return (max(_f(x, 'deaths') for x in sigs),
                    max(_f(x, 'cases') for x in sigs),
                    max(int(x.get('severity') or 0) for x in sigs))
        ranked = sorted(per_country, key=_mag, reverse=True)
        epi = ranked[0]
        affected = set(per_country) | set(recent_affected or ())
        nodes = []
        for c in ranked[1:]:
            others = affected - {c}
            if c in _BORDERS:
                contiguous = bool(_BORDERS[c] & others)
            else:
                contiguous = None                      # not in table: do not claim
            d, cs, _sv = _mag(c)
            nodes.append({'country': c, 'label': _country_label(c), 'deaths': d, 'cases': cs,
                          'contiguous': contiguous,
                          'subregion': AFRICA_SUBREGION.get(c)})
            name = DISEASE_FAMILIES[dz][0]
            toll = _toll_phrase(d, cs)
            route = ('borders an affected country' if contiguous
                     else 'no shared border with any affected country' if contiguous is False
                     else 'route unclear')
            for s in per_country[c]:
                # A CONFIRMED spread of a high-consequence pathogen into a new
                # country is high intensity on its own merits; the keyword path
                # only ever saw the word "ebola" and scored Kenya at L3.
                _floor = SEVERITY_HIGH if dz in HIGH_CONSEQUENCE_DISEASES else SEVERITY_MEDIUM
                if s.get('severity', 0) < _floor:
                    s['severity'] = _floor
                    s['level'] = _severity_to_level(_floor)
                s['growing_concern'] = True
                s['spread_node'] = {'disease': dz, 'epicentre': epi, 'contiguous': contiguous}
                s['short_text'] = (f"\U0001f9a0 {_country_label(c)}: {name} SPREAD beyond "
                                   f"{_country_label(epi)} — {toll + ' reported, ' if toll else ''}"
                                   f"{route}")[:150]
                s['long_text'] = ((s.get('long_text') or '') +
                                  f" SPREAD NODE: confirmed {name} coverage outside the "
                                  f"{_country_label(epi)} epicentre ({route}).")
        ed, ec, _ = _mag(epi)
        out.append({
            'disease': dz, 'disease_name': DISEASE_FAMILIES[dz][0],
            'epicentre': epi, 'epicentre_label': _country_label(epi),
            'epicentre_deaths': ed, 'epicentre_cases': ec,
            'nodes': nodes,
            'imports_beyond_africa': sorted((ctx.get('imports') or {}).get(dz, [])),
            'bundibugyo': bool(dz == 'ebola' and ctx.get('bundibugyo')),
        })
    return out


def build_outbreak_spread_signals(records):
    """One synthesis signal per spreading disease, with the So What at three
    altitudes. Canonical shape, inserted at the head of the BLUF pool."""
    sigs = []
    for r in records or []:
        name = r['disease_name']
        nodes = r['nodes']
        n_countries = 1 + len(nodes)
        node_names = ', '.join(n['label'] for n in nodes)
        noncontig = [n['label'] for n in nodes if n['contiguous'] is False]
        subregions = sorted({AFRICA_SUBREGION.get(r['epicentre'])} |
                            {n['subregion'] for n in nodes} - {None})
        epi_toll = _toll_phrase(r['epicentre_deaths'], r['epicentre_cases'])

        short = (f"\U0001f9a0 {name.upper()} SPREAD: {n_countries} countries — "
                 f"{r['epicentre_label']} epicentre; {node_names} confirmed"
                 + (f"; {len(noncontig)} with no border to an affected country" if noncontig else ''))

        # COUNTRY altitude -- why the spread countries matter beyond their counts.
        country_bits = []
        for n in nodes:
            prof = SPREAD_HUB_PROFILE.get(n['country'])
            cnt = _toll_phrase(n['deaths'], n['cases'])
            line = f"{n['label']}" + (f" ({cnt})" if cnt else '')
            if prof:
                line += f": {prof}"
            if n['cases'] and n['cases'] >= 3:
                line += (" -- beyond a single imported case, so whether local transmission "
                         "chains are forming is the question")
            country_bits.append(line)

        # REGION altitude -- the spread geometry.
        region_bits = []
        if noncontig:
            region_bits.append(
                f"Spread to {', '.join(noncontig)}, which border{'s' if len(noncontig) == 1 else ''} "
                f"no affected country, is consistent with importation along travel routes rather "
                f"than border spread -- the pattern that turns a regional outbreak into a "
                f"corridor outbreak.")
        if len(subregions) >= 2:
            _sr = [x.replace(' Africa', '') for x in subregions]
            _txt = (', '.join(_sr[:-1]) + ' and ' + _sr[-1]) if len(_sr) > 1 else _sr[0]
            region_bits.append(f"Confirmed coverage now spans {_txt} Africa.")
        if any(n['country'] in ('kenya', 'tanzania', 'uganda') for n in nodes):
            region_bits.append(
                "The exposure to watch is logistics as much as health: the East African "
                "corridors that carry fuel and food into landlocked neighbours -- and the "
                "humanitarian pipeline into eastern DR Congo -- run through the countries now "
                "reporting cases. In 2014, much of West Africa's economic damage came from "
                "fear-driven restrictions (flight suspensions, border closures, market "
                "shutdowns) rather than the disease burden itself.")

        # GLOBAL altitude.
        global_bits = []
        if r['imports_beyond_africa']:
            global_bits.append(f"Imported cases reported beyond Africa: "
                               f"{', '.join(r['imports_beyond_africa'])} -- the air-travel "
                               f"channel is open.")
        if r['bundibugyo']:
            global_bits.append("The circulating species is Bundibugyo, for which there is no "
                               "licensed vaccine or therapeutic -- the tool that shortened "
                               "recent Zaire-species outbreaks is not available.")

        watch = ("Watch: contact-tracing outcomes in the spread countries (contained imports vs "
                 "second-generation cases), airline and border measures, WHO travel advice or "
                 "PHEIC language, and freight delays on the Northern and Central Corridors.")

        long_text = ' '.join(filter(None, [
            f"{name} is no longer a single-country outbreak: {r['epicentre_label']} "
            f"({epi_toll or 'epicentre'}) plus {len(nodes)} countr{'y' if len(nodes) == 1 else 'ies'} "
            f"with confirmed coverage.",
            'Country: ' + '; '.join(country_bits) + '.' if country_bits else '',
            'Region: ' + ' '.join(region_bits) if region_bits else '',
            'Global: ' + ' '.join(global_bits) if global_bits else '',
            watch,
            "Convergence read of reporting and figures as printed in coverage -- not an "
            "epidemiological forecast or an official count."]))

        sigs.append({
            'category':      'outbreak_spread',
            'country':       r['epicentre'],
            'theatre':       'global_humanitarian',
            'region':        'global_humanitarian',
            'level':         int(r.get('level') or 5),   # v1.14.0 -- from the outbreak ladder
            'pressure_type': 'humanitarian',
            'icon':          '\U0001f9a0',
            'color':         {5: '#dc2626', 4: '#f97316'}.get(int(r.get('level') or 5), '#f59e0b'),
            'short_text':    short[:180],
            'long_text':     long_text,
            'priority':      9,
            'signal_class':  0,
            'growing_concern': True,
            'outbreak_spread': {k: r[k] for k in ('disease', 'disease_name', 'epicentre',
                                                  'epicentre_label',
                                                  'epicentre_deaths', 'epicentre_cases',
                                                  'nodes', 'imports_beyond_africa',
                                                  'bundibugyo')},
            'source':        'humanitarian_convergence_detector (cross-signal synthesis)',
        })
    return sigs


# ══════════════════════════════════════════════════════════════════════
# DISASTER OUTCOMES EARN THE LEVEL  (v1.12.0, Oct 29 2026)
# ══════════════════════════════════════════════════════════════════════
# Rachel's ruling: a Cat-1 typhoon is not a Cat-5, and WHERE it lands matters
# -- a Cat 5 into mainland US can kill fewer people than a Cat 1 into Honduras
# or Cambodia. Confirmed death, displacement and destruction bring a disaster
# to L4/L5; a modelled alert, a magnitude or a keyword ("major earthquake")
# holds at L3. Outcome figures already carry local vulnerability, so no
# infrastructure table is invented. Evacuations are NOT displacement -- a
# precautionary evacuation of millions is evidence of capacity, not of harm.
_OUT_DISPLACED_RX = re.compile(
    r'(\d[\d,.]*)\s*(million|thousand|k)?\s+(?:people\s+|residents\s+|families\s+)?'
    r'(?:(?:have been|were|are|left|now)\s+)?(?:displaced|homeless|made homeless|lost their homes)\b'
    r'|displac(?:es?|ing|ed)\s+(?:more than\s+|over\s+|nearly\s+|some\s+|about\s+)?(\d[\d,.]*)\s*(million|thousand|k)?', re.I)
_OUT_HOMES_RX = re.compile(
    r'(\d[\d,.]*)\s*(million|thousand|k)?\s+(?:homes|houses|dwellings|buildings)\s+'
    r'(?:were\s+|have been\s+)?(?:destroyed|damaged|flattened|collapsed|razed|washed away)', re.I)
OUTCOME_L5 = {'deaths': 100, 'displaced': 100_000, 'homes': 100_000}
OUTCOME_L4 = {'deaths': 10, 'displaced': 25_000, 'homes': 10_000}
_HAZ_TOKENS = {
    'earthquake':       ('earthquake', 'quake', 'seismic', 'aftershock', 'tremor', 'tsunami'),
    'flood':            ('flood', 'flooding', 'floodwater', 'inundation', 'deluge', 'monsoon'),
    'tropical cyclone': ('cyclone', 'typhoon', 'hurricane', 'tropical storm', 'storm surge'),
    'wildfire':         ('wildfire', 'forest fire', 'bushfire'),
    'volcano':          ('volcan', 'eruption', 'lava', 'ashfall'),
    'drought':          ('drought', 'dry spell'),
    'landslide':        ('landslide', 'mudslide', 'rockslide'),
}


_HAZ_ICON = {'earthquake': '\U0001f30b', 'tropical cyclone': '\U0001f300', 'flood': '\U0001f30a',
             'volcano': '\U0001f30b', 'drought': '\U0001f3dc\ufe0f', 'wildfire': '\U0001f525',
             'landslide': '\u26f0\ufe0f'}


def _hazard_of(*texts):
    j = ' '.join(str(t or '') for t in texts).lower()
    for fam, toks in _HAZ_TOKENS.items():
        if any(t in j for t in toks):
            return fam
    return ''


def _scaled(num, unit):
    try:
        n = float(str(num).replace(',', ''))
    except (TypeError, ValueError):
        return 0
    u = (unit or '').lower()
    return int(n * (1_000_000 if u == 'million' else 1000 if u in ('thousand', 'k') else 1))


def _disaster_outcome(text):
    """(deaths, displaced, homes) printed in `text`; 0 where absent. Never a
    negative reading -- absence of a figure is not absence of harm."""
    deaths, _ = _reported_toll(text)
    displaced = 0
    for m in _OUT_DISPLACED_RX.finditer(text or ''):
        displaced = max(displaced, _scaled(m.group(1) or m.group(3), m.group(2) or m.group(4)))
    homes = 0
    for m in _OUT_HOMES_RX.finditer(text or ''):
        homes = max(homes, _scaled(m.group(1), m.group(2)))
    return deaths, displaced, homes


def _outcome_level(deaths, displaced, homes):
    vals = {'deaths': deaths, 'displaced': displaced, 'homes': homes}
    if any(vals[k] >= OUTCOME_L5[k] for k in vals):
        return 5
    if any(vals[k] >= OUTCOME_L4[k] for k in vals):
        return 4
    return 3


def _outcome_phrase(deaths, displaced, homes):
    bits = []
    if deaths:
        bits.append(f'{deaths:,} dead')
    if displaced:
        bits.append(f'{displaced:,} displaced')
    if homes:
        bits.append(f'{homes:,} homes destroyed/damaged')
    return ', '.join(bits)


def apply_disaster_outcomes(signals, news_outcomes):
    """Set every natural_disaster signal's level from CONFIRMED outcomes.

    news_outcomes: {(country, hazard): (deaths, displaced, homes)} pooled from
    coverage, plus {(country, ''): ...} as a country-wide fallback used only
    when the signal's own hazard is unknown.
    """
    for s in signals or []:
        if s.get('category') != 'natural_disaster':
            continue
        c = _parent_country(str(s.get('country') or ''))
        hz = (s.get('hazard_type') or _hazard_of(' '.join(s.get('matched_keywords') or []))
              or _hazard_of(s.get('short_text')))
        nd, ndp, nh = news_outcomes.get((c, hz)) or (news_outcomes.get((c, '')) if not hz else None) \
            or (0, 0, 0)
        news_lvl = _outcome_level(nd, ndp, nh) if (nd or ndp or nh) else 3
        own_lvl = {1: 3, 2: 4, 3: 5}.get(int(s.get('severity') or 1), 3) \
            if s.get('outcome_escalated') else 3
        new_lvl = max(3, own_lvl, news_lvl)
        # News-derived rows carry the category's generic icon (a volcano on a
        # hurricane). Use the hazard's own where it is known.
        if not s.get('feed') and hz in _HAZ_ICON:
            _old_icon = s.get('icon') or ''
            s['icon'] = _HAZ_ICON[hz]
            if _old_icon and (s.get('short_text') or '').startswith(_old_icon):
                s['short_text'] = _HAZ_ICON[hz] + s['short_text'][len(_old_icon):]
        old_lvl = int(s.get('level') or 3)
        s['level'] = new_lvl
        s['severity'] = {3: 1, 4: 2, 5: 3}[new_lvl]
        s['outcome_level'] = new_lvl
        if news_lvl > 3 and news_lvl >= own_lvl:
            s['level_basis'] = 'confirmed_outcome_news'
            s['outcome_figures'] = {'deaths': nd, 'displaced': ndp, 'homes': nh,
                                    'basis': 'largest figures printed in coverage of this '
                                             'country + hazard; not an official count'}
            if nd:
                s['reported_deaths'] = max(int(s.get('reported_deaths') or 0), nd)
            tag = ' — ' + _outcome_phrase(nd, ndp, nh) + ' reported'
            if s.get('feed') == 'gdacs':
                # Outcome now leads; the modelled-exposure sentence and the
                # "(modelled)" marker no longer describe what set the level.
                s['short_text'] = (f"{s.get('icon', '')} {s.get('country_label', '')}: "
                                   f"{str(s.get('alert_level', '')).upper()} alert — "
                                   f"{s.get('hazard_type', 'disaster')}{tag}")[:170]
            elif tag not in (s.get('short_text') or ''):
                s['short_text'] = ((s.get('short_text') or '') + tag)[:170]
            s['long_text'] = ((s.get('long_text') or '') +
                              f" LEVEL SET BY CONFIRMED OUTCOME in coverage: "
                              f"{_outcome_phrase(nd, ndp, nh)} (figures as printed, not an "
                              f"official count).")
        elif new_lvl == 3:
            s.setdefault('level_basis', 'modelled_or_keyword_only')
            if old_lvl > 3:
                s['long_text'] = ((s.get('long_text') or '') +
                                  ' HELD AT L3 (WATCH): no confirmed deaths, displacement or '
                                  'destruction yet -- L4/L5 are earned by outcomes, not by '
                                  'hazard size or alert colour.')
    return signals


# ── v1.13.0 (Oct 29 2026): feed-article noise filter ─────────────────────
# The article gatherer ingests the GDACS and USGS feeds AS ARTICLES. Every
# GDACS GREEN alert (a routine forest fire in Angola) and every USGS M4.5+
# item (a quake 200 km off Tonga) became a natural_disaster row, and because
# rows dedupe on (country, category) the first such item could own a
# country's row. The structured path (disaster_feeds.py) already admits only
# orange/red GDACS and PAGER-graded USGS; this keeps the keyword path from
# re-admitting through the side door what the front door turned away.
#
# DROPPED (natural_disaster keyword path only):
#   * a GDACS item that is not ORANGE or RED;
#   * an earthquake item (USGS or news) printing a magnitude below 6.0, with
#     no PAGER orange/red, no tsunami warning, no damage language and no
#     confirmed outcome (deaths / displaced / homes).
# An item that reports harm is never dropped -- outcome evidence outranks the
# alert colour, exactly as in apply_disaster_outcomes.
_MINOR_QUAKE_MAG = 6.0
_GDACS_RX       = re.compile(r'\bgdacs\b', re.I)
_GDACS_SERIOUS_RX = re.compile(r'\b(orange|red)\b', re.I)
_USGS_RX        = re.compile(r'\busgs\b|earthquake\.usgs\.gov', re.I)
_MAG_RX         = re.compile(r'\b(?:(?i:magnitude|mag\.?)|M\s?w?)\s*[-:]?\s*(\d(?:\.\d)?)\b')
_QUAKE_RX       = re.compile(r'\b(earthquake|quake|tremor|seismic)\b', re.I)
_QUAKE_HARM_RX  = re.compile(r'\b(pager (?:orange|red)|tsunami warning|collapsed?|destroyed|'
                             r'damaged?|injur(?:ed|ies)|rubble|rescue)\b', re.I)

_NO_HARM_RX     = re.compile(r'\b(?:no|without|little|minimal)\s+(?:immediate\s+)?(?:reports?\s+of\s+)?'
                             r'(?:major\s+)?(?:damage|injur(?:y|ies)|casualties)(?:\s+(?:was\s+|were\s+)?reported)?', re.I)

_LAST_NOISE_FILTERED = {'gdacs_minor': 0, 'minor_quake': 0, 'examples': []}


def _minor_feed_disaster(title, desc, source, url):
    """Reason string if this natural-disaster article is feed noise, else None."""
    text = f"{title} {desc}"
    origin = f"{source} {url}"
    if any(_disaster_outcome(text)):
        return None                                    # harm reported: never noise
    if _GDACS_RX.search(origin) or _GDACS_RX.search(text) or 'gdacs.org' in (url or '').lower():
        if not _GDACS_SERIOUS_RX.search(text):
            return 'gdacs_minor'
    is_usgs = bool(_USGS_RX.search(origin) or _USGS_RX.search(text)
                   or re.match(r'^\s*M\s?\d(?:\.\d)?\s+-\s', title or ''))
    if is_usgs or _QUAKE_RX.search(text):
        mags = []
        for m in _MAG_RX.finditer(text):
            try:
                mags.append(float(m.group(1)))
            except ValueError:
                pass
        # "No damage reported" is the OPPOSITE of harm language; strip it first.
        _t = _NO_HARM_RX.sub(' ', text)
        if mags and max(mags) < _MINOR_QUAKE_MAG and not _QUAKE_HARM_RX.search(_t):
            return 'minor_quake'
    return None


# ── v1.14.0 (Oct 30 2026): RETROSPECTIVE ESTIMATES ARE BACKGROUND ───────
# Rachel's ruling. "Smoke from wildfires killed 3,500 people in Indonesia in
# September: report" became an L5 "confirmed outcome" -- a study's estimate of
# LAST MONTH's deaths read as a disaster unfolding now. A report/study/estimate
# about a past period is tagged retrospective, never pooled as a live outcome,
# and held at L3 as background.
_MONTHS = ('january', 'february', 'march', 'april', 'may', 'june', 'july', 'august',
           'september', 'october', 'november', 'december')
_RETRO_SOURCE_RX = re.compile(
    r'\b(report|reports|study|studies|research|researchers|analysis|estimate[sd]?|'
    r'survey|data show|according to (?:a |new )?(?:report|study|data))\b', re.I)
_RETRO_PERIOD_RX = re.compile(
    r'\b(?:in|during|over|throughout|last)\s+(?:the\s+)?(' + '|'.join(_MONTHS) +
    r'|last (?:year|month)|20\d\d|the past (?:year|decade|two years))\b|\blast (year|month)\b', re.I)


def _retrospective_period(text):
    """'September' / 'last year' / '2025' if the text is a report about a PAST
    period, else None. The current month is not 'past': a report on this
    month may describe something still unfolding."""
    t = text or ''
    if not _RETRO_SOURCE_RX.search(t):
        return None
    now = datetime.now(timezone.utc)
    for m in _RETRO_PERIOD_RX.finditer(t):
        tok = (m.group(1) or m.group(2) or '').lower()
        if tok in _MONTHS:
            if _MONTHS.index(tok) + 1 != now.month:
                return tok.capitalize()
        elif tok.isdigit():
            if int(tok) < now.year:
                return tok
        elif tok:
            return tok if tok.startswith('last') else 'the ' + tok
    return None


# ── v1.14.0 (Oct 30 2026): OUTBREAKS EARN THE LEVEL ──────────────────────
# Rachel's ruling: "it's simply not 'mass' yet -- so we shouldn't overblow."
# Kenya (9 cases, 2 deaths) and Nigeria (1 case) read L5 "mass-casualty
# humanitarian disaster" because any spread of a high-consequence pathogen was
# floored at L5. Now, per country:
#   L5  100+ deaths AND something changed this week (new spread or a death leap)
#   L4  a NEW spread into this country (first seen within 7 days), or 10+ deaths
#       with a leap this week; also 100+ deaths that held flat for a week
#   L3  confirmed but no new spread and no leap in deaths for a week+
# A "leap" = deaths up by at least 5 AND 25% over the week (trend from toll
# history). If the history could not be read, nothing is demoted on its
# account -- absence of history is not evidence of a quiet week.
OUTBREAK_L5_DEATHS = 100
OUTBREAK_L4_DEATHS = 10
OUTBREAK_LEAP_MIN = 5
OUTBREAK_LEAP_PCT = 0.25


def _death_leap(s):
    tr = s.get('trend') or {}
    then = tr.get('deaths_then')
    if not then:
        return False
    dd = int(tr.get('deaths_delta') or 0)
    return dd >= OUTBREAK_LEAP_MIN and dd >= then * OUTBREAK_LEAP_PCT


def _death_change(s):
    """v1.16.1 (Dec 28 2026) -- the reason a reader sees says how many died.
    "No leap in deaths" read as "nobody died" when 321 people had died in a
    week. The figures come from the toll trend (apply_toll_trend), never typed."""
    tr = s.get('trend') or {}
    dd = int(tr.get('deaths_delta') or 0)
    since = tr.get('deaths_since')
    if not (tr.get('deaths_then') and since):
        return 'no earlier death figure to compare'
    try:
        when = datetime.strptime(since, '%Y-%m-%d').strftime('%b %-d')
    except (TypeError, ValueError):
        when = since
    if dd <= 0:
        return 'no new deaths reported since %s' % when
    return '%s of them since %s' % (f'{dd:,}', when)


def apply_outbreak_ladder(signals, history_ok=True):
    """Set each health_emergency signal's level from outcomes and change.
    Mutates in place; returns {country: level}."""
    out = {}
    for s in signals or []:
        if s.get('category') != 'health_emergency' or s.get('watch_only'):
            continue
        d = int(s.get('reported_deaths') or 0)
        new_spread = bool(s.get('new_outbreak_signal'))
        leap = _death_leap(s)
        changed = new_spread or leap or not history_ok
        if d >= OUTBREAK_L5_DEATHS:
            spread = 'new spread this week' if new_spread else 'no new spread reported this week'
            lvl, why = (5, ('mass casualties: %s deaths, %s; %s' % (f'{d:,}', _death_change(s), spread))
                           if history_ok
                        else ('%s deaths; toll history unread -- held, not demoted' % f'{d:,}')) if changed \
                else (4, '%s deaths, %s; %s' % (f'{d:,}', _death_change(s), spread))
        elif new_spread:
            lvl, why = 4, 'new spread into this country within 7 days'
        elif d >= OUTBREAK_L4_DEATHS and (leap or not history_ok):
            lvl, why = 4, '%s deaths, %s' % (f'{d:,}', _death_change(s))
        elif not history_ok and (s.get('spread_node') or d >= OUTBREAK_L4_DEATHS):
            lvl, why = 4, 'toll history unread -- held at L4, not demoted'
        else:
            lvl, why = 3, (('confirmed; %s; no new spread reported this week'
                            % (('%s deaths, %s' % (f'{d:,}', _death_change(s))) if d else 'no deaths reported'))
                           if (s.get('spread_node') or d or s.get('reported_cases'))
                           else 'outbreak reporting without confirmed toll')
        s['level'] = lvl
        s['severity'] = {3: SEVERITY_BASELINE, 4: SEVERITY_MEDIUM, 5: SEVERITY_HIGH}[lvl]
        s['level_basis'] = 'outbreak_ladder: ' + why
        c = _parent_country(str(s.get('country') or ''))
        out[c] = max(out.get(c, 0), lvl)
    return out


def detect_humanitarian_signals(articles):
    """
    Main detection entry point.

    Takes a list of article dicts (each with 'title' + 'description' or 'text')
    and returns a list of detected signals.

    Each signal is a dict:
      {
        'category':         'food_price_crisis',
        'country':          'egypt',
        'severity':         1-3,
        'pressure_type':    'humanitarian',
        'level':            3-5 (mapped from severity),
        'short_text':       headline-style summary,
        'long_text':        2-3 sentence context,
        'source_url':       article URL,
        'source_title':     article title,
        'matched_keywords': [...],
        'detected_at':      ISO timestamp,
        'icon':             emoji,
      }
    """
    if not articles:
        return []

    detected = []
    seen_country_category = set()  # dedupe per country+category
    _toll = {}   # (country, 'health_emergency') -> {deaths, cases, title, url, source}
    # v1.11.0 -- per-country health evidence, pooled across EVERY article (not
    # just the one that set severity): which diseases, and whether any article
    # confirms local cases or only describes preparedness.
    _hx = {}     # country -> {'diseases': set, 'confirmed': bool, 'prep': bool}
    _hxd = {}    # v1.15.0 (country, disease) -> {'confirmed', 'deaths', 'cases', 'title'}
    _imports = {}            # disease -> set of non-African destinations
    _bundibugyo = False
    _dx = {}                 # v1.12.0 (country, hazard) -> (deaths, displaced, homes)
    _retro = {}              # v1.14.0 country -> retrospective estimate (background)
    _LAST_NOISE_FILTERED.update(gdacs_minor=0, minor_quake=0, examples=[])   # v1.13.0

    for art in articles:
        title = (art.get('title') or '').strip()
        desc  = (art.get('description') or art.get('snippet') or art.get('text') or '').strip()
        text  = f"{title} {desc}"
        if not text.strip():
            continue

        country = _extract_country_from_text(text)
        if not country:
            continue

        url = art.get('url') or art.get('link') or ''
        source = art.get('source') or art.get('source_name') or 'unknown'

        for cat_key, cat_cfg in SIGNAL_CATEGORIES.items():
            matched, severity, matched_kws = _scan_article_text(text, cat_cfg)
            if not matched:
                continue

            if cat_key == 'natural_disaster':
                # v1.13.0 -- GDACS green / minor-quake feed items are noise.
                _noise = _minor_feed_disaster(title, desc, source, url)
                if _noise:
                    _LAST_NOISE_FILTERED[_noise] += 1
                    if len(_LAST_NOISE_FILTERED['examples']) < 5:
                        _LAST_NOISE_FILTERED['examples'].append(title[:100])
                    continue
                # v1.12.0 -- confirmed outcomes, pooled per country + hazard.
                _o = _disaster_outcome(text)
                # v1.14.0 -- a report about a PAST period is not a live outcome.
                _rp = _retrospective_period(text) if any(_o) else None
                if _rp:
                    _retro.setdefault(_parent_country(country), {
                        'deaths': _o[0], 'period': _rp, 'title': title[:160], 'url': url})
                    _o = (0, 0, 0)
                if any(_o):
                    _c0 = _parent_country(country)
                    for _k in ((_c0, _hazard_of(text)), (_c0, '')):
                        _prev = _dx.get(_k, (0, 0, 0))
                        _dx[_k] = tuple(max(a, b) for a, b in zip(_prev, _o))

            if cat_key == 'health_emergency':
                # v1.11.0 -- disease + confirmation evidence for the spread read.
                _dz = _diseases_in(text)
                _h = _hx.setdefault(country, {'diseases': set(), 'confirmed': False, 'prep': False})
                _h['diseases'].update(_dz)
                if _LOCAL_CONFIRM_RX.search(text):
                    _h['confirmed'] = True
                if _PREPAREDNESS_RX.search(text):
                    _h['prep'] = True
                if 'bundibugyo' in text.lower():
                    _bundibugyo = True
                if _dz and _IMPORT_VERB_RX.search(title):
                    _t_low = title.lower()
                    _first_african = min([m.start() for p, _cc in _COUNTRY_TOKENS_SORTED
                                          for m in [_COUNTRY_RX[p].search(_t_low)] if m] or [10**6])
                    for _dest, _rx in _IMPORT_DESTINATIONS.items():
                        _m = re.search(_rx, _t_low)
                        # The destination must LEAD the headline ("France confirms
                        # imported Ebola case"), not trail it ("...returned from
                        # Uganda to France" is still usually a France story, but
                        # "Uganda ebola: US sends team" is not a US case).
                        if _m and _m.start() < _first_african and _m.start() < 40:
                            for _d1 in _dz:
                                _imports.setdefault(_d1, set()).add(_dest)
                _d, _c, _c_sus = _toll_detail(text)
                if (_d or _c) and _retrospective_period(text):
                    # v1.14.0 -- a study of past deaths is not this week's toll.
                    _retro.setdefault(_parent_country(country), {
                        'deaths': _d, 'period': _retrospective_period(text),
                        'title': title[:160], 'url': url})
                    _d, _c = 0, 0
                # v1.15.0 -- evidence per (country, disease): THIS article's
                # disease, THIS article's confirmation, THIS article's figures.
                for _z in _dz:
                    _e = _hxd.setdefault((country, _z), {'confirmed': False, 'deaths': 0, 'cases': 0,
                                                         'title': ''})
                    if _LOCAL_CONFIRM_RX.search(text):
                        _e['confirmed'] = True
                    if _d > _e['deaths'] or _c > _e['cases']:
                        _e['title'] = title[:160]
                    _e['deaths'] = max(_e['deaths'], _d)
                    _e['cases'] = max(_e['cases'], _c)
                if _d or _c:
                    t = _toll.setdefault((country, cat_key), {'deaths': 0, 'cases': 0})
                    # Each figure keeps its OWN provenance: the largest death
                    # count and the largest case count may come from different
                    # articles, and must not be cited as one source.
                    if _d:
                        _by = t.setdefault('deaths_by_source', {})
                        _by[source] = max(_by.get(source, 0), _d)
                    if _d > t['deaths']:
                        t.update({'deaths': _d, 'title': title, 'url': url, 'source': source})
                    if _c_sus:
                        # v1.16.0 -- suspected cases kept apart; shown only when
                        # no article gives a confirmed or plain case count.
                        if _c > t.get('cases_suspected', 0):
                            t.update({'cases_suspected': _c, 'sus_title': title, 'sus_source': source})
                    else:
                        if _c:
                            _cb = t.setdefault('cases_by_source', {})
                            _cb[source] = max(_cb.get(source, 0), _c)
                        if _c > t['cases']:
                            t.update({'cases': _c, 'cases_title': title, 'cases_source': source})
                if _d >= HEALTH_DEATHS_HIGH:
                    severity = SEVERITY_HIGH

            dedup_key = (country, cat_key)
            if dedup_key in seen_country_category:
                # Already captured this country+category — bump severity if higher.
                #
                # BUG FIXED Aug 2026: this branch updated severity, level and
                # matched_keywords but NEVER rebuilt short_text/long_text, which
                # were frozen from the FIRST article seen. Result on the live
                # card: Indonesia carried severity=3 / level=5 while its own
                # prose read "severity 1/3" -- taken from a GDACS *green* M5.5
                # headline -- and outranked a Nepal flood that killed 527 people.
                #
                # Two separate faults, both fixed here:
                #   1. prose not rebuilt on escalation (the visible contradiction)
                #   2. matched_keywords POOLED across every article about that
                #      country, so unrelated coverage donated "major earthquake"
                #      and "red alert issued" to a minor event. Keywords now
                #      track the article that SET the severity, so the evidence
                #      shown is the evidence that produced the score.
                for d in detected:
                    if d['country'] == country and d['category'] == cat_key:
                        if severity > d['severity']:
                            d['severity'] = severity
                            d['level'] = _severity_to_level(severity)
                            d['matched_keywords'] = list(dict.fromkeys(matched_kws))[:5]
                            d['source_url'] = url
                            d['source_title'] = title
                            d['source'] = source
                            _kw2 = ', '.join(matched_kws[:2]) if matched_kws else ''
                            d['short_text'] = (
                                f"{cat_cfg['icon']} {d['country_label']}: "
                                f"{cat_cfg['label'].lower()} signal"
                                f"{f' — {_kw2}' if _kw2 else ''}"
                                f"{' (high intensity)' if severity == SEVERITY_HIGH else ''}"
                            )[:150]
                            d['long_text'] = (
                                f"{d['country_label']} showing {cat_cfg['label'].lower()} "
                                f"signals (severity {severity}/3): "
                                f"{', '.join(matched_kws[:3])}. "
                                f"Source: {source}. {cat_cfg['description']}."
                            )
                        break
                continue

            seen_country_category.add(dedup_key)
            level = _severity_to_level(severity)
            country_label = _COUNTRY_LABELS.get(country) or country.replace('_', ' ').title()

            # SPECIFICITY IN THE HEADLINE (Aug 2026). This previously read
            # "Nepal: natural disaster signal" and discarded matched_kws -- which
            # the very next line then used. A reader scanning Driving Signals got
            # a category and no content: "natural disaster" is true of an
            # earthquake, a wildfire and a flood, and the three imply completely
            # different responses. Naming the hazard costs nothing and is the
            # difference between a label and a signal.
            _kw_txt = ', '.join(matched_kws[:2]) if matched_kws else ''
            short_text = (
                f"{cat_cfg['icon']} {country_label}: {cat_cfg['label'].lower()} signal"
                f"{f' — {_kw_txt}' if _kw_txt else ''}"
                f"{' (high intensity)' if severity == SEVERITY_HIGH else ''}"
            )
            long_text = (
                f"{country_label} showing {cat_cfg['label'].lower()} signals "
                f"(severity {severity}/3): {', '.join(matched_kws[:3])}. "
                f"Source: {source}. {cat_cfg['description']}."
            )

            detected.append({
                'category':         cat_key,
                'country':          country,
                'country_label':    country_label,
                'severity':         severity,
                'pressure_type':    'humanitarian',
                'level':            level,
                'short_text':       short_text[:150],
                'long_text':        long_text,
                'source_url':       url,
                'source_title':     title,
                'source':           source,
                'matched_keywords': list(set(matched_kws))[:5],
                'detected_at':      datetime.now(timezone.utc).isoformat(),
                'icon':             cat_cfg['icon'],
                'theatre':          'global_humanitarian',
                'region':           'global_humanitarian',
                'is_tracked_country': country in TRACKED_COUNTRIES,
            })

    # ── Containment is a response, not a catastrophe (Dec 17 2026) ──────
    # A border closure or quarantine at severity 3 read L5 ("mass-casualty
    # humanitarian disaster"). Cap at L4. The Pakistan market card
    # (EXO_CONTAINMENT_MIN_LEVEL = 4) still fires.
    for d in detected:
        if d.get('category') == 'containment_behaviour' and int(d.get('level') or 0) > 4:
            d['level'] = 4

    # ── Attach reported tolls (v1.10.0) ─────────────────────────────────
    # After the loop, because the largest figure may come from a later article
    # than the one that set the severity. The toll leads the headline so the
    # GPI's casualty tiebreak and a human reader both see magnitude first.
    for d in detected:
        t = _toll.get((d['country'], d['category']))
        if t and not t['cases'] and t.get('cases_suspected'):
            # v1.16.0 -- no confirmed or plain count: show the suspected one, named so.
            t.update({'cases': t['cases_suspected'], 'cases_title': t.get('sus_title'),
                      'cases_source': t.get('sus_source'), 'cases_are_suspected': True})
        if not t or not (t['deaths'] or t['cases']):
            continue
        # v1.16.0 -- the dead are among the cases. When one article's death
        # figure tops another's case figure, use the largest death figure that
        # does not (a misread, never a wrong number on the card).
        _by = t.get('deaths_by_source') or {}
        if t['cases'] >= 20 and t['deaths'] >= t['cases']:
            t['deaths'] = max([v for v in _by.values() if v < t['cases']] or [0])
        d['reported_deaths'] = t['deaths']
        d['reported_cases'] = t['cases']
        # How many outlets print the death figure (within 5%): a sudden doubling
        # is held back until a second one does (apply_toll_trend).
        d['deaths_outlets'] = sum(1 for v in _by.values() if t['deaths'] and v >= 0.95 * t['deaths'])
        _cb = t.get('cases_by_source') or {}
        d['cases_outlets'] = sum(1 for v in _cb.values() if t['cases'] and v >= 0.95 * t['cases'])
        d['cases_basis'] = 'suspected' if t.get('cases_are_suspected') else 'confirmed or as printed'
        d['toll_source'] = {'title': (t.get('title') or '')[:160], 'url': t.get('url', ''),
                            'source': t.get('source', ''),
                            'cases_title': (t.get('cases_title') or '')[:160],
                            'cases_source': t.get('cases_source', ''),
                            'basis': 'figures as printed in coverage (news-parsed)'}
        cat_cfg = SIGNAL_CATEGORIES[d['category']]
        _kw = ', '.join(d.get('matched_keywords', [])[:2])
        d['short_text'] = (
            f"{cat_cfg['icon']} {d['country_label']}: {cat_cfg['label'].lower()} — "
            f"{_toll_phrase(t['deaths'], t['cases'], t.get('cases_are_suspected'))} reported"
            f"{f' ({_kw})' if _kw else ''}"
        )[:150]
        d['long_text'] = (
            f"{d['country_label']} showing {cat_cfg['label'].lower()} signals "
            f"(severity {d['severity']}/3). Largest figures reported this cycle: "
            + (f"{t['deaths']:,} deaths per \"{(t.get('title') or '')[:100]}\" "
               f"({t.get('source') or 'source unknown'})" if t['deaths'] else '')
            + ('; ' if t['deaths'] and t['cases'] else '')
            + (f"{t['cases']:,} {'suspected ' if t.get('cases_are_suspected') else ''}cases per \"{(t.get('cases_title') or '')[:100]}\" "
               f"({t.get('cases_source') or 'source unknown'})" if t['cases'] else '')
            + ". Figures as printed in coverage, not an official count."
        )

    # ── Health evidence (v1.11.0) ───────────────────────────────────────
    # Confirmed local cases vs preparedness-only coverage. A country whose
    # entire coverage is "on alert / screening / tests negative" is held at
    # WATCH (L2): the outbreak is real, but it is not THERE, and an L5 row
    # saying it is would be the overclaim the platform exists to avoid.
    for d in detected:
        if d.get('category') != 'health_emergency':
            continue
        h = _hx.get(d['country']) or {}
        d['diseases'] = sorted(h.get('diseases') or [])
        d['disease_evidence'] = {z: dict(_hxd[(d['country'], z)]) for z in d['diseases']
                                 if (d['country'], z) in _hxd}          # v1.15.0
        local = bool(h.get('confirmed') or d.get('reported_deaths') or d.get('reported_cases'))
        d['local_cases'] = local
        if not local and h.get('prep'):
            d['watch_only'] = True
            d['severity'] = SEVERITY_BASELINE
            d['level'] = 2
            _names = ', '.join(DISEASE_FAMILIES[z][0] for z in d['diseases']) or 'outbreak'
            d['short_text'] = (f"\U0001f9a0 {d['country_label']}: {_names} preparedness / "
                               f"surveillance — no confirmed local cases in coverage")[:150]
            d['long_text'] = (f"{d['country_label']} coverage this cycle describes preparedness "
                              f"(alerts, screening, negative tests) for {_names}, with no confirmed "
                              f"local case. Held at WATCH: the outbreak is real elsewhere, not "
                              f"confirmed here. Source: {d.get('source', 'unknown')}.")

    global _LAST_HEALTH_CONTEXT
    _LAST_HEALTH_CONTEXT = {'imports': {k: sorted(v) for k, v in _imports.items()},
                            'bundibugyo': _bundibugyo}

    # ── WORLDWIDE STRUCTURED DISASTER CATCH ─────────────────────────────
    # RELOCATED HERE Aug 2026. This merge previously sat in
    # detect_and_build_bluf(), which is only ONE of the callers -- the /details
    # endpoint calls detect_humanitarian_signals() directly and therefore
    # silently received no structured feeds at all. The merge belongs where the
    # signals are PRODUCED, not inside one of the functions that consumes them,
    # so every caller gets the same signal set.
    #
    # News-derived detection is biased toward countries with press presence.
    # GDACS and USGS fire on the EVENT rather than the coverage, which is how
    # Nepal, Vanuatu or Mozambique reach this axis when no country tracker
    # exists and no newsroom has filed.
    try:
        from disaster_feeds import fetch_disaster_signals, merge_with_news_signals
        _dis = fetch_disaster_signals(tracked_countries=TRACKED_COUNTRIES)
        if _dis:
            # Cross-pool dedupe: humanitarian_article_gatherer already ingests
            # the GDACS RSS feed and keyword-matches it as prose, producing a
            # weaker second reading of the same event. Structured wins -- the
            # news path discards alert level, hazard type and exposure.
            detected, _replaced = merge_with_news_signals(detected, _dis)
            if _replaced:
                print(f'[Humanitarian] {_replaced} news-derived disaster signal(s) '
                      f'superseded by structured GDACS/USGS records')
    except ImportError:
        # Never silent. An absent optional dependency looked identical to one
        # that ran and found nothing, which cost a debugging session.
        print('[Humanitarian] disaster_feeds module NOT FOUND on this backend — '
              'GDACS/USGS structured worldwide catch is INACTIVE. News-derived '
              'disaster detection continues. Deploy disaster_feeds.py to enable.')
    except Exception as _e:
        # Non-fatal: news-derived signals stand on their own and a feed outage
        # must not take the humanitarian axis down with it.
        print(f'[Humanitarian] disaster feed merge failed (non-fatal): {str(_e)[:110]}')

    # v1.12.0 -- outcomes earn the level, for structured AND news-derived rows.
    try:
        apply_disaster_outcomes(detected, _dx)
        # v1.14.0 -- retrospective estimates: background at L3, labelled.
        for _s in detected:
            _r = _retro.get(_parent_country(str(_s.get('country') or '')))
            if not _r or _s.get('category') not in ('natural_disaster', 'health_emergency'):
                continue
            if int(_s.get('level') or 3) > 3 and _s.get('level_basis') not in (None, 'retrospective_estimate'):
                continue                      # a LIVE outcome also exists: it wins
            _s['level'], _s['severity'] = 3, SEVERITY_BASELINE
            _s['level_basis'] = 'retrospective_estimate'
            _s['background'] = True
            _s['retrospective'] = _r
            _tag = (' — report estimates %s deaths in %s (retrospective, background)'
                    % (format(_r['deaths'], ','), _r['period'])) if _r.get('deaths') else \
                   (' — retrospective report on %s (background)' % _r['period'])
            if 'retrospective' not in (_s.get('short_text') or ''):
                _s['short_text'] = ((_s.get('short_text') or '') + _tag)[:180]
            _s['long_text'] = ((_s.get('long_text') or '') +
                               ' RETROSPECTIVE ESTIMATE: "%s" is a report about %s, not an event '
                               'unfolding now. Held at L3 as background (Rachel, Oct 30 2026).'
                               % (_r['title'], _r['period']))
    except Exception as _oe:
        print(f'[Humanitarian] disaster outcome pass failed (non-fatal): {str(_oe)[:110]}')

    return detected


def _severity_to_level(severity):
    """Map severity 1-3 to GPI level 0-5."""
    return {1: 3, 2: 4, 3: 5}.get(severity, 3)


# ── Acute single-event elevation (Jul 1 2026) ──
# Slow-burn categories (food / displacement / currency) are BREADTH-driven: many
# weak signals across many countries is the story, and the country-count tiers
# below are the right lens. ACUTE categories are the opposite -- one catastrophic
# earthquake, tsunami, or outbreak in a SINGLE country is a Global Pressure event
# on its own, and the breadth math alone would bury it at baseline (1 country).
# So a high-severity acute signal FLOORS the region level (single-event elevation);
# a COMPOUND event -- one signal spanning 2+ distinct hazard families, e.g.
# earthquake + tsunami -- or multiple simultaneous acute catastrophes floors it
# higher. This keeps the sensor honest: the dial should read high when a
# catastrophe actually happens, not only when several happen at once.
ACUTE_CATEGORIES = {'natural_disaster', 'health_emergency'}

_DISASTER_HAZARD_FAMILIES = {
    'seismic':   ('earthquake', 'quake', 'aftershock', 'seismic', 'magnitude', 'tremor'),
    'tsunami':   ('tsunami', 'tidal wave'),
    'flood':     ('flood', 'inundation', 'dam collapse', 'dam burst', 'dam failure', 'levee'),
    'storm':     ('cyclone', 'hurricane', 'typhoon', 'storm surge', 'tropical storm'),
    'volcanic':  ('volcano', 'volcanic', 'eruption', 'lava', 'ashfall', 'pyroclastic'),
    'landslide': ('landslide', 'mudslide', 'mudflow', 'rockslide', 'debris flow'),
    'wildfire':  ('wildfire', 'bushfire', 'forest fire'),
}

def _disaster_families(matched_keywords):
    """Return the set of distinct hazard families present in a signal's matched keywords.
    Two or more families in one signal (e.g. quake + tsunami) = a compound catastrophe."""
    joined = ' '.join(matched_keywords or []).lower()
    fams = set()
    for fam, toks in _DISASTER_HAZARD_FAMILIES.items():
        if any(tok in joined for tok in toks):
            fams.add(fam)
    return fams


# ============================================================
# CONVERGENCE AGGREGATION
# ============================================================
def aggregate_convergence(signals):
    """
    Aggregate detected signals into convergence assessment.

    Returns dict:
      {
        'tier':                'baseline' | 'forming' | 'active' | 'global',
        'max_level':           0-5,
        'level_label':         display string,
        'countries_active':    int,
        'categories_active':   int,
        'countries':           list of country codes with signals,
        'categories':          list of category keys with signals,
        'by_country':          dict {country_code: [signals]},
        'by_category':         dict {category_key: [signals]},
        'tracked_countries_present': bool,
        'novel_countries':     list of country codes NOT in TRACKED_COUNTRIES,
      }
    """
    if not signals:
        return {
            'tier':              'baseline',
            'max_level':         0,
            'level_label':       'BASELINE -- No humanitarian convergence signals',
            'countries_active':  0,
            'categories_active': 0,
            'countries':         [],
            'categories':        [],
            'by_country':        {},
            'by_category':       {},
            'tracked_countries_present': False,
            'novel_countries':   [],
        }

    countries_set  = set(s['country']  for s in signals)
    categories_set = set(s['category'] for s in signals)
    novel = [c for c in countries_set if c not in TRACKED_COUNTRIES]

    # Convergence tier — primarily based on UNIQUE COUNTRIES with active signals
    # (novel countries weighted more heavily since tracked-country signals would
    # already be flowing through their dedicated BLUFs)
    novel_count = len(novel)
    total_countries = len(countries_set)
    categories_count = len(categories_set)

    # Tier determination
    if total_countries >= CONVERGENCE_GLOBAL_MIN or categories_count >= CONVERGENCE_CATEGORIES_FOR_GLOBAL:
        tier = 'global'
        max_level = 5
        level_label = (
            f'GLOBAL CONVERGENCE -- {total_countries} countries × '
            f'{categories_count} crisis categories simultaneously active'
        )
    elif total_countries >= CONVERGENCE_ACTIVE_MIN:
        tier = 'active'
        max_level = 4
        level_label = (
            f'CONVERGENCE ACTIVE -- {total_countries} countries showing '
            f'distributed humanitarian distress signals'
        )
    elif total_countries >= CONVERGENCE_FORMING_MIN:
        tier = 'forming'
        max_level = 3
        level_label = (
            f'CONVERGENCE FORMING -- {total_countries} countries showing '
            f'humanitarian distress signals (watch for further spread)'
        )
    else:
        tier = 'baseline'
        max_level = 1 if signals else 0
        level_label = (
            f'BASELINE -- {total_countries} country with humanitarian signals '
            f'(below convergence threshold of {CONVERGENCE_FORMING_MIN})'
        )

    # ── Acute single-event elevation floor ──
    # A high-severity acute signal (catastrophic disaster / outbreak) elevates the
    # region regardless of how many OTHER countries are firing. Compound hazards
    # (quake + tsunami in one signal) or multiple simultaneous catastrophes floor
    # to global. This runs AFTER the breadth tier so it can only raise, never lower.
    acute_high = [s for s in signals
                  if s.get('category') in ACUTE_CATEGORIES
                  and s.get('severity', 0) >= SEVERITY_HIGH]
    if acute_high:
        compound = [s for s in acute_high
                    if len(_disaster_families(s.get('matched_keywords'))) >= 2]
        lead = acute_high[0]
        lead_country = lead.get('country_label') or lead.get('country', '').replace('_', ' ').title()
        lead_cat = SIGNAL_CATEGORIES.get(lead.get('category'), {}).get('label', lead.get('category', 'disaster'))
        if compound:
            acute_floor, fams = 5, ', '.join(sorted(_disaster_families(compound[0].get('matched_keywords'))))
            acute_label = (f'ACUTE COMPOUND DISASTER -- {lead_country}: converging hazards ({fams}) '
                           f'present in the same event; single-event elevation')
        elif len(acute_high) >= 2:
            acute_floor = 5
            acute_label = (f'ACUTE MULTI-EVENT -- {len(acute_high)} catastrophic disaster/outbreak '
                           f'signals active simultaneously; single-event elevation')
        else:
            acute_floor = 4
            acute_label = (f'ACUTE EVENT -- catastrophic {lead_cat.lower()} signal in {lead_country}; '
                           f'single-event elevation above the breadth threshold')
        if acute_floor > max_level:
            max_level, tier, level_label = acute_floor, 'acute', acute_label

    # Group signals by country + category
    by_country = {}
    by_category = {}
    for s in signals:
        by_country.setdefault(s['country'], []).append(s)
        by_category.setdefault(s['category'], []).append(s)

    return {
        'tier':              tier,
        'max_level':         max_level,
        'level_label':       level_label,
        'countries_active':  total_countries,
        'categories_active': categories_count,
        'countries':         sorted(countries_set),
        'categories':        sorted(categories_set),
        'by_country':        by_country,
        'by_category':       by_category,
        'tracked_countries_present': any(c in TRACKED_COUNTRIES for c in countries_set),
        'novel_countries':   sorted(novel),
    }


# ============================================================
# BLUF-SHAPED PAYLOAD BUILDER (consumed by GPI)
# ============================================================
# ============================================================
# SIGNAL-CLASS RANKING  (Sep 2026)
# ============================================================
# THE PROBLEM THIS SOLVES: ~40 signals tie at severity=3 in a normal cycle.
# The old sort key had three terms and then fell through to Python's stable
# sort -- i.e. to INSERTION ORDER, which is the order articles happened to
# arrive from the gatherer. Nepal's flood (527 confirmed deaths, three days
# old) sat in position ~20 purely by accident of arrival, while Chad's food
# insecurity -- a World Bank indicator that updates ANNUALLY and has been true
# for years -- competed for the same top-five slot.
#
# Severity answers "how bad". It does not answer "why is this in front of me
# today". Three things the old sort could not see:
#
#   ACUITY      A flood that killed 527 people this week and a chronic poverty
#               headcount are both severity 3. One is news; the other is a
#               standing condition that carries no information on any given
#               day. Same distinction as the wheat-convergence freshness gate:
#               always-true is not a headline.
#   PROVENANCE  A GDACS ORANGE alert with a casualty count is a stronger claim
#               than an article that used the word "earthquake" three times.
#   MAGNITUDE   527 confirmed deaths did not enter the ranking at all.
#
# STRUCTURAL SIGNALS ARE NOT DEMOTED OUT OF THE PAYLOAD. They still drive the
# posture line ("94 countries x 4 categories") and remain in `signals`. They
# simply stop competing for the top five, because a condition true every day
# for a decade is context, not today's finding.

SIGNAL_CLASS_WEIGHT = {
    'structured_acute_casualties': 0,   # GDACS/USGS with confirmed deaths
    'structured_acute':            1,   # GDACS alert, USGS significant, UNHCR YoY surge
    'news_acute':                  2,   # keyword-matched outbreak or disaster
    # v1.11.0 (Oct 29 2026) -- UNHCR year-over-year deltas. Structured and real,
    # but published ANNUALLY: "+381,467 refugees YoY" says the same thing every
    # day of the year. It ranked as structured_acute and held three of the five
    # GPI humanitarian slots while Ebola spread to two new countries. Same
    # weight as news_acute (so priorities stay in band), but the sort below
    # places live events ahead of it.
    'structured_annual':           2,
    'structural_chronic':          3,   # World Bank indicators — true for years
}

# Categories whose signals describe an EVENT rather than a CONDITION.
ACUTE_SIGNAL_CATEGORIES = {'natural_disaster', 'health_emergency', 'displacement_surge',
                           # v1.9.0 -- a containment action is an event, not a
                           # standing condition. NOT added to ACUTE_CATEGORIES:
                           # a quarantine must not floor the regional level by
                           # itself the way a catastrophe does.
                           'containment_behaviour'}


def _signal_class(sig):
    """Rank class for a signal. Lower sorts first."""
    origin = (sig.get('signal_origin') or '').lower()
    feed = (sig.get('feed') or '').lower()
    source = (sig.get('source') or '').lower()
    category = sig.get('category') or ''

    # Chronic conditions: World Bank structural sweep. True every day; the
    # reader needs them as context, not as this cycle's headline.
    if origin == 'worldbank_structural' or 'world bank' in source:
        return SIGNAL_CLASS_WEIGHT['structural_chronic']

    # Structured feeds carry an alert level, a hazard type and an exposure or
    # casualty figure -- all discarded by the keyword path.
    #
    # IDENTIFIED BY EXPLICIT MARKERS ONLY, never by source name. The article
    # gatherer ingests the GDACS and USGS feeds AS ARTICLES and keyword-matches
    # them, producing signals with source='gdacs' or 'USGS/significant' that are
    # still keyword-derived -- they have no alert level, no hazard type and no
    # exposure figure. Matching on the source string would promote those to
    # structured and defeat the whole distinction. Only disaster_feeds.py sets
    # `feed`; only the UNHCR detector sets signal_origin='unhcr_structured'.
    if origin == 'unhcr_structured':
        return SIGNAL_CLASS_WEIGHT['structured_annual']
    structured = bool(feed)
    if structured:
        if sig.get('outcome_escalated') or _casualty_count(sig) > 0:
            return SIGNAL_CLASS_WEIGHT['structured_acute_casualties']
        return SIGNAL_CLASS_WEIGHT['structured_acute']

    # v1.10.0 (Oct 19 2026): an outbreak with a reported mass-casualty toll
    # ranks WITH structured casualty events. Before this, a 4,000-death Ebola
    # epidemic (class news_acute) sorted below every GDACS alert, and the GPI
    # pulls only the top 3 humanitarian signals -- so it never surfaced. The
    # figure is news-parsed and labelled as such (toll_source.basis).
    if category == 'health_emergency' and (sig.get('reported_deaths') or 0) >= HEALTH_DEATHS_HIGH:
        return SIGNAL_CLASS_WEIGHT['structured_acute_casualties']
    if category in ACUTE_SIGNAL_CATEGORIES:
        return SIGNAL_CLASS_WEIGHT['news_acute']
    return SIGNAL_CLASS_WEIGHT['structural_chronic']


def _casualty_count(sig):
    """Confirmed deaths reported in a signal, or 0. Used as a tiebreak only --
    absence of a figure is NOT evidence of no casualties, usually just that the
    event is too new, so it never demotes below its class."""
    import re as _re
    if sig.get('reported_deaths'):
        return int(sig['reported_deaths'])          # v1.10.0: parsed, not re-scraped
    blob = ((sig.get('short_text') or '') + ' ' + (sig.get('long_text') or '')).replace(',', '')
    m = _re.search(r'(\d+)\s*(?:confirmed\s+)?deaths?', blob, _re.I)
    if m:
        try:
            return int(m.group(1))
        except Exception:
            return 0
    return 0

def build_humanitarian_bluf(signals, aggregation=None):
    """
    Build a BLUF-shaped payload that GPI consumes via REGIONAL_BLUF_ENDPOINTS.

    Structure mirrors me_regional_bluf.py output so GPI's existing logic
    iterates this as the 5th 'region' (global_humanitarian) with zero
    GPI-side code changes (just add to REGIONAL_BLUF_ENDPOINTS dict).

    Returns dict matching the canonical BLUF schema:
      {
        'region':              'global_humanitarian',
        'max_level':           0-5,
        'peak_level':          0-5,
        'posture_label':       display string,
        'posture_color':       hex,
        'top_signals':         list of canonical signal dicts (capped at 5),
        'signals':             list of all signals (full pool for axis aggregation),
        'updated_at':          ISO,
        'meta':                {countries_active, categories_active, tier, ...}
      }
    """
    if aggregation is None:
        aggregation = aggregate_convergence(signals or [])

    tier = aggregation['tier']
    max_level = aggregation['max_level']
    posture_label = aggregation['level_label']

    # Color per tier (matches GPI canonical scheme)
    posture_color = {
        'baseline': '#6b7280',
        'forming':  '#f59e0b',
        'active':   '#f97316',
        'global':   '#dc2626',
        'acute':    '#dc2626',   # single catastrophic disaster / outbreak
    }.get(tier, '#6b7280')

    # Build canonical signal payload.
    #
    # SORT ORDER (Sep 2026 rebuild -- see SIGNAL_CLASS_WEIGHT above):
    #   1. severity            how bad
    #   2. signal class        acute-and-structured before chronic-and-inferred
    #   3. confirmed deaths    magnitude, as a tiebreak within class
    #   4. novel country       a country with no tracker is the harder catch
    #   5. level
    #
    # Class sits ABOVE novelty deliberately: novelty was previously the only
    # tiebreak that fired, and it cannot distinguish a 527-death flood from a
    # decade-old poverty statistic when both are in untracked countries.
    sorted_signals = sorted(
        signals or [],
        key=lambda s: (
            -s.get('severity', 0),
            _signal_class(s),
            0 if s.get('growing_concern') else 1,     # v1.10.0
            1 if s.get('signal_origin') == 'unhcr_structured' else 0,   # v1.11.0: annual after live
            -_casualty_count(s),
            0 if not s.get('is_tracked_country') else 1,
            -s.get('level', 0),
        ),
    )

    canonical_signals = []
    for s in sorted_signals:
        canonical_signals.append({
            'category':      s['category'],
            'country':       s['country'],
            'theatre':       'global_humanitarian',
            'region':        'global_humanitarian',
            'level':         s['level'],
            'pressure_type': 'humanitarian',
            'icon':          s['icon'],
            'color':         posture_color,
            'short_text':    s['short_text'],
            'long_text':     s['long_text'],
            # Export priority for the GPI's own sort. Previously severity*3, so
            # every severity-3 signal arrived at priority 9 -- ~40 signals, one
            # value, nothing to discriminate on. Class now separates them while
            # keeping the same 3-9 band so no GPI threshold shifts.
            'priority':      min(9, max(3, s['severity'] * 3 - _signal_class(s)
                                    + (1 if s.get('growing_concern') else 0))),
            'signal_class':  _signal_class(s),
            'source_url':    s.get('source_url', ''),
            'source':        s.get('source', ''),
            # v1.10.0 -- magnitude, provenance and trend ride along when present.
            **{k: s[k] for k in ('reported_deaths', 'reported_cases', 'toll_source',
                                 'trend', 'growing_concern', 'new_outbreak_signal',
                                 'first_seen', 'diseases', 'local_cases', 'watch_only',
                                 'spread_node',
                                 # v1.14.0 -- why the level is what it is
                                 'level_basis', 'background', 'retrospective',
                                 'annual_surge_severity') if k in s},
        })

    return {
        'region':         'global_humanitarian',
        'max_level':      max_level,
        'peak_level':     max_level,
        'posture_label':  posture_label,
        'posture_color':  posture_color,
        'top_signals':    canonical_signals[:5],
        'signals':        canonical_signals,
        'updated_at':     datetime.now(timezone.utc).isoformat(),
        'meta': {
            'tier':                tier,
            'countries_active':    aggregation['countries_active'],
            'categories_active':   aggregation['categories_active'],
            'countries':           aggregation['countries'],
            'categories':          aggregation['categories'],
            'novel_countries':     aggregation['novel_countries'],
            'tracked_countries_present': aggregation['tracked_countries_present'],
            'detector_version':    f'humanitarian_convergence_detector v{__version__}',
        },
    }


# ============================================================
# TOP-LEVEL ENTRY POINT
# ============================================================
def _surge_severity(yoy):
    """Severity 0-3 from a UNHCR YoY delta. 0 = not a surge (absence stays honest).
    The STOCK is never a signal; only the year-over-year SURGE is."""
    if not isinstance(yoy, dict):
        return 0
    delta = yoy.get('delta') or 0
    if delta <= 0:
        return 0  # flat or declining -> not a surge
    prior = yoy.get('prior_total') or 0
    pct = yoy.get('pct_change')
    if prior == 0:
        # appearing from ~zero -> notable only if large absolute (avoid coverage-onset noise)
        if delta >= 50000:
            return 2
        if delta >= 20000:
            return 1
        return 0
    if delta >= 50000 and pct is not None and pct >= 25:
        return 3
    if delta >= 20000 and pct is not None and pct >= 25:
        return 2
    if delta >= 10000 and pct is not None and pct >= 15:
        return 1
    return 0


def detect_unhcr_displacement_signals(unhcr_payload):
    """
    Build synthetic displacement_surge signals from UNHCR structured YoY deltas
    (the unhcr:all:latest payload written by unhcr_feeds.py).

    Each country is checked in BOTH directions:
      - hosted.yoy     -> absorbing a displacement wave (inbound)
      - originated.yoy -> generating displacement (outbound / internal crisis)
    Signals carry is_tracked_country so the aggregator de-weights countries that
    already have their own Asifah tracker (rhetoric pages take priority).
    Returns [] when nothing surges -- silence is a valid analytical output.
    """
    if not isinstance(unhcr_payload, dict):
        return []
    by_country = unhcr_payload.get('by_country') or {}
    if not isinstance(by_country, dict):
        return []

    signals = []
    now = datetime.now(timezone.utc).isoformat()

    for cid, cdata in by_country.items():
        if not isinstance(cdata, dict):
            continue
        hosted = cdata.get('hosted') or {}
        originated = cdata.get('originated') or {}
        h_yoy = hosted.get('yoy') if isinstance(hosted, dict) else None
        o_yoy = originated.get('yoy') if isinstance(originated, dict) else None

        h_sev = _surge_severity(h_yoy)
        o_sev = _surge_severity(o_yoy)
        if h_sev == 0 and o_sev == 0:
            continue

        if h_sev >= o_sev:
            sev, yoy, direction = h_sev, h_yoy, 'inbound'
        else:
            sev, yoy, direction = o_sev, o_yoy, 'outbound'

        label = cid.replace('_', ' ').title()
        delta = yoy.get('delta', 0)
        pct = yoy.get('pct_change')
        pct_txt = f" (+{pct}%)" if pct is not None else ""
        cur_year = yoy.get('current_year')

        if direction == 'inbound':
            short_text = f"\U0001f6b6 {label}: inbound displacement surge -- refugees/asylum +{delta:,} YoY{pct_txt}"
            long_text = (f"{label} hosted refugee/asylum population rose by {delta:,}{pct_txt} "
                         f"year-over-year (UNHCR end-{cur_year}). Consistent with absorbing a "
                         f"cross-border displacement wave.")
        else:
            short_text = f"\U0001f6b6 {label}: outbound displacement surge -- +{delta:,} displaced abroad YoY{pct_txt}"
            long_text = (f"Displacement originating from {label} rose by {delta:,}{pct_txt} "
                         f"year-over-year (UNHCR end-{cur_year}). Consistent with an intensifying "
                         f"internal crisis.")

        signals.append({
            'category':           'displacement_surge',
            'country':            cid,
            'country_label':      label,
            # v1.14.0 (Rachel, Oct 30 2026) -- annual comparisons are BACKGROUND:
            # held at L3 whatever their size. The surge severity is kept for
            # ranking and context; it no longer drives the humanitarian level.
            'severity':           SEVERITY_BASELINE,
            'annual_surge_severity': sev,
            'background':         True,
            'level_basis':        'annual_comparison',
            'pressure_type':      'humanitarian',
            'level':              3,
            'short_text':         short_text[:150],
            'long_text':          long_text + ' Annual comparison: background, held at L3.',
            'source_url':         'https://www.unhcr.org/refugee-statistics/',
            'source_title':       'UNHCR Refugee Data Finder (YoY displacement delta)',
            'source':             'UNHCR Refugee Data Finder',
            'matched_keywords':   ['unhcr_yoy_surge', direction],
            'detected_at':        now,
            'icon':               '\U0001f6b6',
            'theatre':            'global_humanitarian',
            'region':             'global_humanitarian',
            'is_tracked_country': cid in TRACKED_COUNTRIES,
            'signal_origin':      'unhcr_structured',
        })

    return signals


# ISO3 codes for countries that already have their own Asifah tracker.
# Mirrors TRACKED_COUNTRIES (which uses lowercase slugs); the World Bank payload
# keys on ISO3. Used to DE-WEIGHT tracked countries, not exclude them.
_WB_TRACKED_ISO3 = {'LBN', 'SYR', 'YEM', 'IRN', 'CUB', 'PSE'}

# Metrics that are structurally-normal-extreme for whole classes of economy and
# therefore must NOT fire a convergence signal on their own:
#   water_stress    -- permanent baseline of desalination / desert economies
#                      (Gulf states, Israel, North Africa, Central Asia).
#   reserves_months -- near-meaningless for currency-union / financial-hub
#                      members that do not hold large FX reserves (eurozone).
#   food_import_dependence -- a fragility (how hard a shock lands), not distress;
#                      every small island imports food. Exposure, not crisis.
# They count only as AMPLIFIERS inside a genuine compound cluster, never as a
# standalone alarm. (Absence stays honest: the raw readings still surface in the
# gatherer's sensor-layer output; we simply do not let them alone trigger an
# analyst-layer convergence read.)
_WB_AMPLIFIER_ONLY = {'water_stress', 'reserves_months', 'food_import_dependence'}

# Single-metric naming for lone-extreme survivors (a non-amplifier metric at an
# extreme reading). Each names the pathway + the named outcome it has
# historically preceded -- estimative voice, reader completes the inference.
_WB_SINGLE_LABEL = {
    'inflation': ('acute price instability',
        'runaway consumer prices have historically preceded subsidy-cut unrest and currency crises'),
    'food_insecurity': ('acute food insecurity',
        'food insecurity at this share of population has historically preceded subsistence-driven displacement'),
    'unemployment': ('labor-market distress',
        'extreme joblessness has historically preceded protest waves and out-migration pressure'),
    'poverty': ('deep structural poverty',
        'extreme-poverty headcounts at this level mark acute vulnerability to any further shock'),
    'food_import_dependence': ('import-dependence exposure',
        'heavy food-import reliance has historically preceded price-shock vulnerability when trade or financing is disrupted'),
}


def _wb_name_mechanism(stressed, extreme):
    """
    Map a cluster of co-occurring World Bank stressors to a NAMED structural
    mechanism + the named outcome it has historically preceded. Synthesis, not
    enumeration: names the pathway the instruments agree on. Returns
    (mechanism_label, precedent_clause). Precedent is precedent-anchored and
    estimative -- it never asserts an outcome.
    """
    s = set(stressed)
    ext = set(extreme)
    n = len(stressed)
    # Compound syndromes, most-specific first.
    if ('inflation' in ext) and ('food_insecurity' in s):
        return ('hyperinflation-famine coupling',
                'the coupling of runaway prices with broad food insecurity has historically '
                'preceded acute hunger crises and subsistence-driven unrest')
    if ('food_insecurity' in s) and ('water_stress' in s) and (('poverty' in s) or ('food_import_dependence' in s)):
        return ('subsistence-failure chain',
                'water-constrained domestic production layered on import dependence and poverty '
                'has historically preceded famine conditions')
    if ('inflation' in s) and ('food_import_dependence' in s):
        return ('balance-of-payments squeeze',
                'high inflation alongside heavy import dependence has historically preceded '
                'balance-of-payments crises and subsidy-cut unrest')
    if ('unemployment' in ext) and (('poverty' in s) or ('food_insecurity' in s)):
        return ('labor-market and welfare distress',
                'extreme joblessness alongside material deprivation has historically preceded '
                'protest waves and out-migration pressure')
    # Lone-extreme survivor: name it after its driving metric.
    if n == 1:
        for k in ('inflation', 'food_insecurity', 'unemployment', 'poverty', 'food_import_dependence'):
            if k in ext:
                return _WB_SINGLE_LABEL[k]
    # Genuine 2+ cluster with no named syndrome match.
    return ('compound structural stress',
            'the accumulation of co-occurring subsistence-cost and external-financing pressure '
            'has historically preceded periods of acute instability')


def detect_worldbank_structural_signals(wb_payload):
    """
    Build structural_stress signals from the World Bank gatherer payload
    (worldbank:structural:latest written by world_bank_gatherer.py).

    Sensor -> analyst handoff: the gatherer reports raw structural readings;
    THIS function applies the estimative interpretation. v1.6.1 calibration:
      * A signal needs at least one NON-amplifier stressor (inflation, food
        insecurity, unemployment, poverty, import dependence). A lone extreme on
        water stress or reserve-months is structurally-normal for desert /
        currency-union economies and is suppressed -- it amplifies, never fires.
      * A lone non-amplifier stressor fires only if it is EXTREME, and is capped
        at L4 -- L5 is reserved for genuine multi-system compound convergence.
      * Each surviving signal is named: the mechanism + the outcome it has
        historically preceded (synthesis, not a count).
    Returns [] when nothing converges (silence is a valid analytical output).
    """
    if not isinstance(wb_payload, dict):
        return []
    by_country = wb_payload.get('by_country') or {}
    if not isinstance(by_country, dict):
        return []

    signals = []
    now = datetime.now(timezone.utc).isoformat()

    for iso3, c in by_country.items():
        if not isinstance(c, dict):
            continue
        stressed = c.get('stressed') or []
        extreme = c.get('extreme') or []

        # --- Calibration gate ---
        non_amp_stressed = [k for k in stressed if k not in _WB_AMPLIFIER_ONLY]
        non_amp_extreme = [k for k in extreme if k not in _WB_AMPLIFIER_ONLY]
        # Need a genuine (non-amplifier) stressor: drops Gulf water-only and
        # eurozone reserves-only false positives.
        if not non_amp_stressed:
            continue
        # A lone genuine stressor must be extreme to fire; 2+ fire regardless.
        if len(stressed) < 2 and not non_amp_extreme:
            continue

        severity = max(1, min(3, int(c.get('stress_severity') or 1)))
        n = len(stressed)
        # Exposure is not distress: L5 (severity 3) requires genuine multi-system
        # convergence -- a non-amplifier (distress-metric) extreme, OR 3+ co-
        # occurring stressors. A lone amplifier extreme (desert water, thin
        # reserves, import reliance) caps at L4, never L5.
        if severity >= 3 and not (non_amp_extreme or n >= 3):
            severity = 2
        # A lone stressor never exceeds L4.
        if n < 2:
            severity = min(severity, 2)

        label = c.get('country_name', iso3)
        readings = c.get('indicators') or {}

        bits = []
        for key in stressed[:4]:
            r = readings.get(key) or {}
            if not r:
                continue
            trend = ''
            if r.get('deteriorating'):
                trend = ' rising' if r.get('stress_when') == 'above' else ' falling'
            bits.append(f"{r.get('label')} {r.get('value')}{r.get('unit', '')}{trend}")
        stressor_txt = '; '.join(bits) if bits else f"{len(stressed)} structural stressors"

        mechanism, precedent = _wb_name_mechanism(stressed, extreme)
        if n >= 2:
            lead = f"{label} shows {n} co-occurring structural stressors"
            if extreme:
                lead += ' (one at an extreme reading)'
        else:
            lead = f"{label} shows an extreme single-metric reading"

        short_text = f"\U0001f3e6 {label}: {mechanism} -- {stressor_txt}"
        long_text = (
            f"{lead}: {stressor_txt}. Signature: {mechanism} -- {precedent}. "
            f"(World Bank Indicators, latest available year per metric. Convergence "
            f"reading -- instruments agreeing, not a forecast.)"
        )

        signals.append({
            'category':           'structural_stress',
            'country':            iso3.lower(),
            'country_label':      label,
            'severity':           severity,
            'pressure_type':      'humanitarian',
            'level':              _severity_to_level(severity),
            'short_text':         short_text[:150],
            'long_text':          long_text,
            'mechanism':          mechanism,
            'source_url':         'https://data.worldbank.org',
            'source_title':       'World Bank Indicators (structural-stress sweep)',
            'source':             'World Bank Indicators API',
            'matched_keywords':   ['worldbank_structural', mechanism.replace(' ', '_')] + list(stressed[:4]),
            'detected_at':        now,
            'icon':               '\U0001f3e6',
            'theatre':            'global_humanitarian',
            'region':             'global_humanitarian',
            'is_tracked_country': iso3 in _WB_TRACKED_ISO3,
            'signal_origin':      'worldbank_structural',
        })

    return signals


# ======================================================================
# v1.9.0 (Oct 6, 2026) -- CLAIM VERSUS BEHAVIOUR
# ======================================================================
# "We DO want to track both the announcements and the overt silences, what
#  makes sense vs. what doesn't."  -- Rachel, Oct 6 2026
#
# THE SHAPE OF THE PROBLEM
# ------------------------
# Every category in this file reads ONE stream. A government saying "there is
# no outbreak" and a government tracing two hundred contacts produce, to this
# detector, either the same reading or no reading at all. Those are different
# worlds and the platform could not tell them apart.
#
# This function reads TWO streams per country and reports the relationship
# between them:
#
#   BEHAVIOUR  what is being done   -> containment_behaviour signal level
#   CLAIM      what is being said   -> density of reassurance language below
#
# WHAT IT IS NOT
# --------------
# It is NOT a concealment detector, and the prose it produces never says or
# implies one. Tracing 200 contacts of a suspected pneumonic case while telling
# the public there is no cause for alarm is ALSO exactly what a competent,
# well-run public health response looks like. Precaution plus calm messaging is
# the textbook, not the cover-up.
#
# What the gap IS: a condition worth watching, reported with both of its halves
# visible so the reader can weigh it. Ground truth over tin foil -- but a
# divergence between what a state does and what it says is observable, and
# refusing to measure it is not neutrality, it is a blind spot.
#
# THREE STATES, and the third is load-bearing:
#   diverging  containment at/above the gate AND reassurance-dominant language
#   aligned    both streams readable and consistent with each other
#   unknown    one or both streams too thin to compare -- NEVER reported as
#              'aligned', because "we did not see it" is not "it is fine"
# ======================================================================

# Reassurance / de-escalation language, as REGEX rather than literal phrases.
#
# WHY REGEX HERE AND NOWHERE ELSE IN THIS FILE
# --------------------------------------------
# _scan_article_text is a substring scan shared by every signal category, and it
# is not going to be changed from here. But official denials insert words that a
# substring cannot bridge: the head of Buryatia said "there are no plague
# outbreaks in the republic", and a literal 'no outbreaks' misses it because the
# disease name sits in the middle. The whole point of this function is reading
# denial language precisely, so the one scanner that is entirely mine is the one
# place a pattern is worth the cost.
CLAIM_REASSURANCE_PATTERNS = [
    r'\bno\s+(?:\w+\s+){0,3}outbreaks?\b',
    r'\bno\s+(?:new|further|secondary|additional|confirmed)\s+cases\b',
    r'\bno\s+(?:\w+\s+){0,2}cases\s+(?:have been\s+)?(?:confirmed|reported|found)\b',
    r'\bno\s+signs?\s+of\s+(?:illness|infection|disease)\b',
    r'\bno\s+evidence\s+(?:of|that|to suggest|linking|the)\b',
    r'\bno\s+(?:risk|threat|danger)\s+to\s+(?:the\s+)?(?:public|population|residents)\b',
    r'\bposes?\s+no\s+(?:risk|threat|danger)\b',
    r'\bno\s+cause\s+for\s+(?:concern|alarm|panic)\b',
    r'\bno\s+reason\s+(?:for|to)\s+(?:panic|worry|concern)\b',
    r'\bsituation\s+(?:is\s+)?(?:under\s+control|stable|contained|normal)\b',
    r'\b(?:fully|completely|entirely)\s+under\s+control\b',
    r'\bno\s+human[\s-]to[\s-]human\s+transmission\b',
    r'\bno\s+sustained\s+(?:transmission|spread)\b',
    r'\bno\s+(?:reports?\s+of\s+)?secondary\s+cases\b',
    r'\btests?\s+(?:results?\s+)?(?:are|were|came\s+back)\s+negative\b',
    r'\bresults?\s+(?:are|were)\s+negative\b',
    r'\broutine\s+seasonal\b',
    r'\bseasonal\s+(?:fluctuation|variation|pattern)\b',
    r'\bisolated\s+(?:incident|case|event)\b',
    r'\bno\s+spread\s+beyond\b',
    r'\bunfounded\s+(?:rumou?rs|reports|claims)\b',
    r'\bno\s+(?:need|plans?)\s+for\s+(?:restrictions|quarantine|measures)\b',
    r'\bno\s+restrictions\s+(?:are\s+)?(?:planned|needed|necessary|envisaged)\b',
]

# Language that CONCEDES uncertainty. Its presence is evidence that officials are
# NOT reassurance-dominant, so it is counted against the gap. Without this, a
# candid statement reading "we do not yet know the source and there is no
# evidence of spread" would score as pure reassurance on one clause.
CLAIM_CANDOUR_PATTERNS = [
    r'\bcause\s+(?:remains|is)\s+(?:unknown|unconfirmed|unclear)\b',
    r'\bunder\s+investigation\b',
    r'\binvestigation\s+(?:is\s+)?(?:ongoing|continues|under\s*way)\b',
    r'\b(?:not\s+)?yet\s+to\s+be\s+confirmed\b',
    r'\bnot\s+yet\s+(?:confirmed|known|established|determined)\b',
    r'\bawaiting\s+(?:results|confirmation|tests)\b',
    r'\bcannot\s+(?:be\s+)?ruled?\s+out\b',
    r'\bremains?\s+(?:unclear|unconfirmed|uncertain)\b',
    r'\bdeclined\s+to\s+(?:confirm|comment|say|provide)\b',
    r'\bhas\s+not\s+(?:commented|released|disclosed|published)\b',
    r'\bdid\s+not\s+respond\b',
    r'\bno\s+information\s+(?:has\s+been\s+)?(?:provided|released|made\s+public)\b',
    r'\bwithheld\b',
]

# ── SUB-NATIONAL ROLLUP ──
# The signal path is deliberately granular -- Irkutsk, Buryatia and Darfur are
# the analytically meaningful units and they stay that way on the cards. But the
# CLAIM-VS-BEHAVIOUR comparison needs both streams in the same bucket, and the
# Oct 2026 Irkutsk case split three ways: the containment landed on 'irkutsk',
# the denial on 'buryatia', the ECDC statement on 'russia'. Three rows, each
# with half the story, each therefore 'unknown'. One state is doing the acting
# and the talking, so the comparison is made at the state level.
GAP_ROLLUP_PARENT = {
    'irkutsk': 'russia', 'buryatia': 'russia', 'siberia': 'russia',
    'russian_far_east': 'russia', 'north_caucasus': 'russia',
    'darfur': 'sudan', 'el_fasher': 'sudan', 'khartoum': 'sudan',
    'tigray': 'ethiopia', 'amhara': 'ethiopia', 'afar_region': 'ethiopia',
    'north_kivu': 'drc', 'south_kivu': 'drc', 'ituri': 'drc',
    'bekaa_valley': 'lebanon', 'aleppo': 'syria', 'idlib': 'syria',
    'hodeidah': 'yemen', 'sanaa': 'yemen', 'aden': 'yemen', 'saada': 'yemen',
    'gaza_north': 'gaza', 'khan_younis': 'gaza', 'rafah': 'gaza',
}


# Containment level at or above which the behaviour stream is loud enough to
# compare against anything. Below this there is no behaviour to speak of, and
# the honest answer is 'unknown' rather than 'aligned'.
CLAIM_GAP_BEHAVIOUR_GATE = 4          # GPI level, i.e. severity >= 2
CLAIM_GAP_MIN_ARTICLES   = 2          # fewer than this is an anecdote, not a stream


def _gap_bucket(country):
    """The unit the claim-vs-behaviour comparison is made in."""
    return GAP_ROLLUP_PARENT.get(country, country)


def _claim_scan(text):
    """Reassurance and candour phrases present in one piece of text.

    Returns (reassurance_found, candour_found) as the matched TEXT, so the
    evidence shown to a reader is the words that were actually printed rather
    than the pattern that caught them.
    """
    t = (text or '').lower()
    reas = [m.group(0).strip() for pat in CLAIM_REASSURANCE_PATTERNS
            for m in re.finditer(pat, t)]
    cand = [m.group(0).strip() for pat in CLAIM_CANDOUR_PATTERNS
            for m in re.finditer(pat, t)]
    return (reas, cand)


def assess_claim_behaviour_gap(articles, signals):
    """Per country: does observable containment behaviour match official language?

    Returns {country: {state, behaviour_level, reassurance_hits, candour_hits,
                       articles_read, evidence, note}}.

    Never raises, never guesses a motive, and never reports 'aligned' for a
    country it could not actually read.
    """
    out = {}
    try:
        # ---- BEHAVIOUR stream: the containment signals already detected ----
        behaviour = {}
        for s in (signals or []):
            if not isinstance(s, dict) or s.get('category') != 'containment_behaviour':
                continue
            c = _gap_bucket(s.get('country'))
            if not c:
                continue
            lvl = int(s.get('level') or 0)
            if lvl >= int(behaviour.get(c, {}).get('level', -1)):
                behaviour[c] = {'level': lvl,
                                'keywords': list(s.get('matched_keywords') or [])}

        # ---- CLAIM stream: reassurance vs candour, per country ----
        claim = {}
        for art in (articles or []):
            if not isinstance(art, dict):
                continue
            title = (art.get('title') or '').strip()
            desc = (art.get('description') or art.get('snippet')
                    or art.get('text') or '').strip()
            text = ('%s %s' % (title, desc)).strip()
            if not text:
                continue
            c = _gap_bucket(_extract_country_from_text(text))
            if not c:
                continue
            rec = claim.setdefault(c, {'reassurance': [], 'candour': [], 'articles': 0,
                                       'reassuring_articles': 0, 'candid_articles': 0})
            rec['articles'] += 1
            r, k = _claim_scan(text)
            rec['reassurance'].extend(r)
            rec['candour'].extend(k)
            # COUNTED PER ARTICLE, not per phrase. Deduped phrase counts measure
            # VOCABULARY VARIETY, which is noise: one candid statement syndicated
            # across five wires collapses to the same handful of phrases while
            # five differently-worded reassurances each count. The question is
            # how much of the COVERAGE leans which way, so each article casts one
            # vote and an article carrying both is counted as neither.
            if len(r) > len(k):
                rec['reassuring_articles'] += 1
            elif len(k) > len(r):
                rec['candid_articles'] += 1

        # ---- The comparison ----
        for c in set(behaviour) | set(claim):
            b = behaviour.get(c) or {}
            m = claim.get(c) or {'reassurance': [], 'candour': [], 'articles': 0,
                                 'reassuring_articles': 0, 'candid_articles': 0}
            blvl = int(b.get('level') or 0)
            reas = sorted(set(m['reassurance']))
            cand = sorted(set(m['candour']))
            arts = m['articles']
            r_arts = m.get('reassuring_articles', 0)
            c_arts = m.get('candid_articles', 0)

            row = {'behaviour_level': blvl if b else None,
                   'reassurance_hits': len(reas), 'candour_hits': len(cand),
                   'reassuring_articles': r_arts, 'candid_articles': c_arts,
                   'articles_read': arts,
                   'evidence': {'containment': (b.get('keywords') or [])[:5],
                                'reassurance': reas[:5], 'candour': cand[:5]}}

            if not b or arts < CLAIM_GAP_MIN_ARTICLES:
                row['state'] = 'unknown'
                row['note'] = (
                    'Not assessable this cycle: %s. Unread is not the same as '
                    'consistent, and this country is not being reported as '
                    'either.' % ('no containment behaviour detected' if not b
                                 else 'only %d article(s) read' % arts))
            elif blvl >= CLAIM_GAP_BEHAVIOUR_GATE and r_arts > c_arts:
                row['state'] = 'diverging'
                row['note'] = (
                    'Containment behaviour reads L%d while the coverage is '
                    'reassurance-dominant: %d of %d article(s) lean reassuring, '
                    '%d lean toward conceding uncertainty. THIS IS NOT EVIDENCE '
                    'OF CONCEALMENT -- vigorous precaution alongside calm public '
                    'messaging is also what a well-run response looks like. It '
                    'is a gap between what is being done and what is being '
                    'said, reported with both halves visible so the reader can '
                    'weigh it.' % (blvl, r_arts, arts, c_arts))
            else:
                row['state'] = 'aligned'
                row['note'] = (
                    'Containment behaviour (L%s) and official language are not '
                    'in evident tension this cycle.' % (blvl or 0))
            out[c] = row
    except Exception as e:
        return {'_error': str(e)[:160]}
    return out


def summarise_claim_behaviour_gap(gap):
    """One line per country in tension, for the log and the BLUF prose."""
    if not isinstance(gap, dict) or gap.get('_error'):
        return ''
    div = sorted(c for c, r in gap.items()
                 if isinstance(r, dict) and r.get('state') == 'diverging')
    unk = [c for c, r in gap.items()
           if isinstance(r, dict) and r.get('state') == 'unknown']
    if not div:
        return ('Claim-vs-behaviour: no country shows containment behaviour in '
                'tension with official language this cycle'
                + (' (%d not assessable).' % len(unk) if unk else '.'))
    return ('Claim-vs-behaviour: %s showing containment behaviour above the '
            'level official language describes. Watch condition, not a finding '
            'about intent.' % ', '.join(c.replace('_', ' ').title() for c in div))


# ======================================================================
# GROWING CONCERN -- toll trend across cycles (v1.10.0, Oct 19 2026)
# ======================================================================
# Rachel: "we want to use this to flag when there is a growing concern."
# A single cycle can say "4,444 deaths"; only history can say "up 600 this
# week". The warmer keeps a small per-country daily record of the largest
# toll seen in coverage (Upstash TOLL_HISTORY_KEY) and compares today with
# ~a week ago.
#
# Rules, in doctrine order:
#   * Tolls are cumulative, so each day carries forward the running maximum.
#     A smaller figure today means today's pool lacked the latest article --
#     never that the outbreak shrank. This code NEVER reports a decline.
#   * Growth needs BOTH a relative and an absolute step (10% AND >= 10 deaths
#     or >= 20 cases) so "1 -> 2 cases" is not a headline.
#   * A country's FIRST health signal is flagged as new -- but only once the
#     history has been running long enough that "first" means something
#     (TREND_WARMUP_DAYS), so the first deploy does not call everything new.
# Figures stay news-parsed and labelled as such; the trend inherits that.
TOLL_HISTORY_KEY      = 'humanitarian:toll_history'
TOLL_HISTORY_TTL_SEC  = 30 * 86400
TREND_LOOKBACK_DAYS   = 7
TREND_WARMUP_DAYS     = 3
NEW_SIGNAL_WINDOW_DAYS = 7
GROWTH_MIN_PCT        = 0.10
GROWTH_MIN_DEATHS     = 10
GROWTH_MIN_CASES      = 20
# v1.16.0 (Dec 28 2026) -- A DOUBLING IN A DAY WAITS FOR A SECOND OUTLET.
# DR Congo's death figure went from about 7,000 to 14,000 in one cycle because
# a case count was read as deaths, and the running maximum then kept it. A
# death figure at least DOUBLING_RATIO times the last one held (and at least
# DOUBLING_MIN_STEP more) is held at the last figure until two outlets print it.
# The same check repairs stored history: a day whose deaths jumped that way
# without two outlets, or whose deaths are as high as its cases, is reset to
# the last figure held.
DOUBLING_RATIO        = 1.8
DOUBLING_MIN_STEP     = 50


def _sudden_jump(new, held):
    return held > 0 and new >= held * DOUBLING_RATIO and new - held >= DOUBLING_MIN_STEP


def _repair_daily(daily):
    """Reset stored days whose death figure is a misread. Returns the number fixed."""
    held, fixed = 0, 0
    for e in daily or []:
        d, c = int(e.get('deaths') or 0), int(e.get('cases') or 0)
        bad = (c >= 20 and d >= c) or (_sudden_jump(d, held) and not e.get('deaths_confirmed'))
        if bad:
            e['deaths'] = held
            fixed += 1
        else:
            held = max(held, d)
    return fixed


def _days_between(a, b):
    try:
        return (datetime.strptime(b, '%Y-%m-%d') - datetime.strptime(a, '%Y-%m-%d')).days
    except (TypeError, ValueError):
        return 0


def apply_toll_trend(signals, history, now=None):
    """Annotate health signals with growth vs history. Mutates and returns `history`.

    history shape: {'_meta': {'tracking_since': date},
                    'countries': {country: {'first_seen': date,
                                            'daily': [{'date','deaths','cases'}, ...]}}}
    """
    now = now or datetime.now(timezone.utc)
    today = now.strftime('%Y-%m-%d')
    if not isinstance(history, dict):
        history = {}
    meta = history.setdefault('_meta', {})
    meta.setdefault('tracking_since', today)
    warmed = _days_between(meta['tracking_since'], today) >= TREND_WARMUP_DAYS
    countries = history.setdefault('countries', {})

    for s in signals or []:
        if s.get('category') != 'health_emergency' or not s.get('country'):
            continue
        if s.get('watch_only'):
            continue      # v1.11.0 -- preparedness is not an outbreak; no NEW tag, no history
        rec = countries.setdefault(s['country'], {'first_seen': today, 'daily': []})
        daily = rec.setdefault('daily', [])
        if _repair_daily(daily):
            rec['repaired'] = today
        d = int(s.get('reported_deaths') or 0)
        c = int(s.get('reported_cases') or 0)
        held = max([int(e.get('deaths') or 0) for e in daily if e.get('date') != today] or [0])
        confirmed = int(s.get('deaths_outlets') or 0) >= 2
        if _sudden_jump(d, held) and not confirmed:
            # v1.16.0 -- held back until a second outlet prints it.
            s['toll_held'] = {'printed': d, 'shown': held,
                              'why': 'deaths at least doubled in a day on one outlet; '
                                     'held until a second outlet prints the figure'}
            for k in ('short_text', 'long_text', 'level_basis'):
                if s.get(k):
                    s[k] = s[k].replace(f'{d:,} death', f'{held:,} death').replace(
                        f'({d} deaths)', f'({held} deaths)')
            s['reported_deaths'] = d = held
        # v1.16.0 -- stored case counts from before suspected cases were kept
        # apart can mix confirmed and suspected. When two outlets now agree on
        # a confirmed count, an older stored day more than 10% above it is
        # treated as not read (0), never as a decline.
        if c and int(s.get('cases_outlets') or 0) >= 2 and s.get('cases_basis') != 'suspected':
            for e in daily:
                if 'v' not in e and int(e.get('cases') or 0) > c * 1.1:
                    e['cases'] = 0
                    rec['repaired'] = today
        last = daily[-1] if daily else {'deaths': 0, 'cases': 0}
        if daily and daily[-1].get('date') == today:
            daily[-1]['deaths'] = max(daily[-1]['deaths'], d)
            daily[-1]['cases'] = max(daily[-1]['cases'], c)
            daily[-1]['v'] = 16
        elif d or c or daily:
            daily.append({'date': today, 'deaths': max(d, last.get('deaths', 0)),
                          'cases': max(c, last.get('cases', 0)), 'v': 16})
        if confirmed and daily and daily[-1]['deaths'] == d and _sudden_jump(d, held):
            daily[-1]['deaths_confirmed'] = True
        del daily[:-(TREND_LOOKBACK_DAYS + 2)]

        cur = daily[-1] if daily else None
        older = [e for e in daily if e.get('date') != today]
        base = older[0] if older else None          # oldest kept: ~a week back
        trend = None
        growing = False
        if cur and base:
            # v1.11.0 (Oct 29 2026) -- A ZERO BASELINE IS MISSING COVERAGE, NOT ZERO.
            # The doctrine above already says a LOWER figure means missing coverage,
            # never decline -- and then measured growth against a stored 0. On Oct 21
            # DR Congo's coverage printed cases but no death figure, so the base held
            # 0 deaths and the card read "+5,000 deaths since Oct 21": the entire
            # cumulative toll reported as one week's growth. A metric only produces
            # a delta when its baseline was actually READ (> 0).
            # Each metric measures from the OLDEST day on which IT was read, so a
            # day that printed cases but no deaths can still anchor the case trend.
            base_d = next((e for e in older if e.get('deaths', 0) > 0), None)
            base_c = next((e for e in older if e.get('cases', 0) > 0), None)
            dd = (cur['deaths'] - base_d['deaths']) if base_d else 0
            dc = (cur['cases'] - base_c['cases']) if base_c else 0
            grow_d = bool(base_d) and dd >= GROWTH_MIN_DEATHS and dd >= base_d['deaths'] * GROWTH_MIN_PCT
            grow_c = bool(base_c) and dc >= GROWTH_MIN_CASES and dc >= base_c['cases'] * GROWTH_MIN_PCT
            growing = bool(grow_d or grow_c)
            _since = min([e['date'] for e in (base_d, base_c) if e] or [base['date']])
            trend = {'since': _since, 'deaths_delta': max(0, dd), 'cases_delta': max(0, dc),
                     'deaths_since': base_d['date'] if base_d else None,
                     'cases_since': base_c['date'] if base_c else None,
                     'deaths_then': base_d['deaths'] if base_d else None,
                     'cases_then': base_c['cases'] if base_c else None,
                     'growing': growing,
                     'basis': 'largest figure seen per day in coverage; a lower figure is '
                              'treated as missing coverage, never as decline'}
        is_new = (warmed and _days_between(rec.get('first_seen', today), today) <= NEW_SIGNAL_WINDOW_DAYS
                  and _days_between(meta['tracking_since'], rec.get('first_seen', today)) >= TREND_WARMUP_DAYS)
        if trend:
            s['trend'] = trend
        if is_new:
            s['new_outbreak_signal'] = True
            s['first_seen'] = rec.get('first_seen')
        if growing or is_new:
            s['growing_concern'] = True
            bits = []
            if is_new:
                bits.append('NEW this week')
            if growing:
                def _when(dstr):
                    return datetime.strptime(dstr, '%Y-%m-%d').strftime('%b %d').replace(' 0', ' ')
                delta = []
                if trend['deaths_delta'] >= GROWTH_MIN_DEATHS and trend.get('deaths_since'):
                    delta.append(f"+{trend['deaths_delta']:,} deaths since {_when(trend['deaths_since'])}")
                if trend['cases_delta'] >= GROWTH_MIN_CASES and trend.get('cases_since'):
                    delta.append(f"+{trend['cases_delta']:,} cases since {_when(trend['cases_since'])}")
                bits.append('▲ ' + ' / '.join(delta))
            tag = ' — ' + '; '.join(bits)
            head = s.get('short_text') or ''
            # Keep the trend visible inside the 150-char budget: drop the
            # keyword parenthetical before cutting the trend.
            if len(head) + len(tag) > 150 and ' (' in head:
                head = head[:head.rfind(' (')]
            s['short_text'] = (head + tag)[:150]
            s['long_text'] = (s.get('long_text') or '') + (
                f" GROWING CONCERN: {'; '.join(bits)} (trend from coverage, "
                f"compared with {trend['since'] if trend else 'first sighting'}).")

    meta['updated_at'] = now.isoformat()
    return history


# ── v1.17.0 (Dec 28 2026): AN OFFICIAL COUNT IS SHOWN WHERE ONE IS LIVE ─────
# The Africa summary said "7,021 deaths" (news reports) while DR Congo's page
# said WHO confirms 6,710. The rule is one way of measuring everywhere: where a
# live official count exists for a country and an outbreak, the row SHOWS it,
# named and dated ("WHO confirms 6,710 deaths and 13,392 cases as of Dec 15"),
# and the news figure stays only in the long text, marked as news. Levels and
# the toll trend still run on the news figures (a steady daily series), so
# this changes no level. The readings are stored by the free readers that make
# them (Africa server: drc_humanitarian.py reads WHO Disease Outbreak News).
OFFICIAL_TOLLS = {
    ('drc', 'ebola'): {'key': 'africa:drc:who_ebola_latest', 'body': 'WHO'},
}
OFFICIAL_MAX_AGE_DAYS = 45      # an older official count is not shown as current


def _official_ok(r, now):
    try:
        cases, deaths = int(r.get('confirmed_cases') or 0), int(r.get('deaths') or 0)
        age = (now.date() - datetime.strptime(r.get('as_of'), '%Y-%m-%d').date()).days
    except (TypeError, ValueError, AttributeError):
        return False
    return cases > 0 and 0 <= deaths < cases and 0 <= age <= OFFICIAL_MAX_AGE_DAYS


def apply_official_tolls(signals, readings, now=None):
    """Show a live official count on each health row that has one.
    readings: {(country, disease): reading dict}. Mutates; returns the countries changed."""
    now = now or datetime.now(timezone.utc)
    done = []
    for s in signals or []:
        if s.get('category') != 'health_emergency':
            continue
        for dz in s.get('diseases') or []:
            key = (s.get('country'), dz)
            r = (readings or {}).get(key)
            cfg = OFFICIAL_TOLLS.get(key)
            if not cfg or not isinstance(r, dict) or not _official_ok(r, now):
                continue
            cases, deaths = int(r['confirmed_cases']), int(r['deaths'])
            when = datetime.strptime(r['as_of'], '%Y-%m-%d').strftime('%b %-d')
            phrase = '%s confirms %s deaths and %s cases as of %s' % (cfg['body'], f'{deaths:,}', f'{cases:,}', when)
            news = _toll_phrase(int(s.get('reported_deaths') or 0), int(s.get('reported_cases') or 0),
                                s.get('cases_basis') == 'suspected')
            st = s.get('short_text') or ''
            if news and (news + ' reported') in st:
                st = st.replace(news + ' reported', phrase, 1)
            elif news and news in st:
                st = st.replace(news, phrase, 1)
            st = st.replace('— ▲ ', '— ▲ news reports: ')
            if len(st) > 150:               # drop the keyword note before cutting
                st = re.sub(r' \([^)]*\)(?= —|$)', '', st, count=1)
            s['short_text'] = st[:150]
            s['long_text'] = ('%s (%s, %s). News reports this cycle: ' % (
                phrase, r.get('source') or cfg['body'], r.get('url') or '')) + (s.get('long_text') or '')
            if (s.get('level_basis') or '').startswith('outbreak_ladder: '):
                s['level_basis'] = s['level_basis'].replace('outbreak_ladder: ', 'outbreak_ladder: news reports: ', 1)
            s['official_toll'] = {'body': cfg['body'], 'deaths': deaths, 'confirmed_cases': cases,
                                  'as_of': r['as_of'], 'url': r.get('url'), 'title': r.get('title'),
                                  'basis': 'confirmed cases only'}
            done.append(s.get('country'))
            break
    return done


def detect_and_build_bluf(articles, extra_signals=None, toll_history=None, official_tolls=None):
    """
    Convenience wrapper: run detection + aggregation + build BLUF.
    Returns the canonical BLUF payload ready for the API endpoint.
    extra_signals: pre-built signals (e.g. UNHCR structured surges) merged in.
    toll_history: v1.10.0 -- dict from Upstash TOLL_HISTORY_KEY. When given,
        health signals are annotated with week-on-week growth and the dict is
        UPDATED IN PLACE for the caller to write back. None = no trend read
        (the BLUF says so in meta.trend_status).
    """
    signals = detect_humanitarian_signals(articles or [])
    _trend_status = 'not_read'
    if toll_history is not None:
        try:
            apply_toll_trend(signals, toll_history)
            _trend_status = 'ok'
        except Exception as _te:
            _trend_status = 'failed: %s' % str(_te)[:100]
            print('[humanitarian] toll trend failed (non-fatal): %s' % str(_te)[:120])

    # NOTE: the structured disaster merge now lives inside
    # detect_humanitarian_signals() so that EVERY caller receives it --
    # /details calls that function directly and was bypassing this path.

    # v1.11.0 -- outbreak spread read. Runs AFTER the trend (so node tags win the
    # headline) and BEFORE aggregation (so spread nodes rank as growing concerns).
    _spread_status, _spread_records = 'ok', []
    try:
        _spread_records = mark_outbreak_spread(
            signals, recent_affected=recently_affected_countries(toll_history))
    except Exception as _se:
        _spread_status = 'failed: %s' % str(_se)[:100]
        print('[humanitarian] outbreak spread read failed (non-fatal): %s' % str(_se)[:120])

    # v1.14.0 -- outbreaks earn the level (after spread marking, which tags
    # nodes, and after the trend, which supplies the death leaps).
    try:
        _lad = apply_outbreak_ladder(signals, history_ok=(_trend_status == 'ok'))
        for _r in _spread_records:
            _cs = [_r['epicentre']] + [n['country'] for n in _r['nodes']]
            _r['level'] = max([_lad.get(c, 3) for c in _cs] or [3])
    except Exception as _le:
        print('[humanitarian] outbreak ladder failed (non-fatal): %s' % str(_le)[:120])

    # v1.17.0 -- after the ladder, so the official count is shown and moves no level.
    if official_tolls:
        try:
            _off = apply_official_tolls(signals, official_tolls)
            if _off:
                print('[humanitarian] official counts shown for: %s' % ', '.join(_off))
        except Exception as _oe:
            print('[humanitarian] official counts skipped (non-fatal): %s' % str(_oe)[:120])

    if extra_signals:
        signals = signals + list(extra_signals)
    aggregation = aggregate_convergence(signals)
    bluf = build_humanitarian_bluf(signals, aggregation)
    bluf.setdefault('meta', {})['trend_status'] = _trend_status

    # The synthesis rows go at the HEAD of the pool and of top_signals: the GPI
    # pulls the first three rows of this "region", and a disease crossing borders
    # is the finding that should be first in line. Added after aggregation so a
    # synthesis row is never counted as an extra country.
    try:
        _spread_sigs = build_outbreak_spread_signals(_spread_records)
    except Exception as _se2:
        _spread_sigs = []
        _spread_status = 'failed: %s' % str(_se2)[:100]
    if _spread_sigs:
        bluf['signals'] = _spread_sigs + bluf.get('signals', [])
        bluf['top_signals'] = (_spread_sigs + bluf.get('top_signals', []))[:5]
        bluf['max_level'] = max([bluf.get('max_level', 0)] + [int(x.get('level') or 0) for x in _spread_sigs])
        bluf['peak_level'] = bluf['max_level']
    bluf['meta']['disaster_noise_filtered'] = {
        'gdacs_minor': _LAST_NOISE_FILTERED['gdacs_minor'],
        'minor_quake': _LAST_NOISE_FILTERED['minor_quake'],
        'examples':    list(_LAST_NOISE_FILTERED['examples']),
        'rule':        'GDACS items below ORANGE and quakes below M6.0 dropped unless harm is reported',
    }
    bluf['meta']['outbreak_spread'] = {
        'status': _spread_status,
        'outbreaks': [dict({k: r[k] for k in ('disease_name', 'epicentre_label', 'epicentre_deaths',
                                              'epicentre_cases', 'imports_beyond_africa')},
                           nodes=[{'country': n['label'], 'cases': n['cases'],
                                   'deaths': n['deaths'], 'contiguous': n['contiguous']}
                                  for n in r['nodes']])
                      for r in _spread_records],
    }
    bluf['meta']['growing_concerns'] = [
        s['short_text'] for s in bluf.get('signals', []) if s.get('growing_concern')][:10]

    # v1.9.0 -- the claim-vs-behaviour read rides the payload. It needs the raw
    # ARTICLES, which aggregate_convergence never sees, so it is computed here
    # rather than inside build_humanitarian_bluf.
    try:
        _gap = assess_claim_behaviour_gap(articles or [], signals)
        bluf['claim_behaviour_gap'] = _gap
        bluf['claim_behaviour_summary'] = summarise_claim_behaviour_gap(_gap)
        print('[humanitarian] %s' % bluf['claim_behaviour_summary'])
    except Exception as _ge:
        # A reading that fails must not take the BLUF with it, and must not
        # leave a silently-absent key that a reader would mistake for 'nothing
        # in tension'.
        bluf['claim_behaviour_gap'] = {'_error': str(_ge)[:160]}
        bluf['claim_behaviour_summary'] = ('Claim-vs-behaviour read FAILED this '
                                           'cycle -- unread, not clear.')
        print('[humanitarian] claim-vs-behaviour read failed: %s' % str(_ge)[:160])
    return bluf


# ============================================================
# FLASK ROUTE REGISTRATION
# ============================================================
# Canonical Asifah pattern: each module exposes `register_X_routes(app)` so
# the app.py registration zone stays uncluttered. Reads articles from
# existing ME rhetoric tracker Redis caches — zero new API calls.

def register_humanitarian_convergence_routes(app, redis_client=None, json_module=None,
                                             start_warmer=True):
    """
    Register humanitarian convergence endpoints on the Flask app.

    v1.1.0 (May 19 2026) — REDIS PATTERN FIX
    Previous version expected redis-py client object (r.get/r.setex method
    interface). Asifah platform uses Upstash REST API directly across all
    rhetoric trackers + GPI + butterfly_reader. This created an architectural
    mismatch where the detector silently returned zero articles regardless
    of whether trackers had cached data.
    
    Fix: use the same Upstash REST pattern as rhetoric_tracker_iran.py and
    siblings. No app.py changes required.
    """
    from flask import jsonify

    # Use standard json if not provided
    _json = json_module
    if _json is None:
        import json as _json

    # Pull Upstash credentials from environment (canonical Asifah pattern)
    UPSTASH_URL   = os.environ.get('UPSTASH_REDIS_URL') or os.environ.get('UPSTASH_REDIS_REST_URL')
    UPSTASH_TOKEN = os.environ.get('UPSTASH_REDIS_TOKEN') or os.environ.get('UPSTASH_REDIS_REST_TOKEN')

    def _upstash_get(key):
        """
        Direct Upstash REST GET — mirrors the pattern used by every other
        Asifah module. Returns parsed JSON, raw string, or None on failure.
        """
        if not UPSTASH_URL or not UPSTASH_TOKEN:
            return None
        import requests as _requests
        try:
            resp = _requests.get(
                f"{UPSTASH_URL}/get/{key}",
                headers={"Authorization": f"Bearer {UPSTASH_TOKEN}"},
                timeout=5,
            )
            if not resp.ok:
                return None
            data = resp.json()
            raw = data.get('result')
            if raw is None:
                return None
            try:
                return _json.loads(raw) if isinstance(raw, str) else raw
            except (ValueError, TypeError):
                return raw
        except Exception as e:
            print(f'[humanitarian_convergence] Upstash GET error ({key}): {str(e)[:80]}')
            return None

    def _read_toll_history():
        """v1.10.0. {} when the key is absent (start fresh); None when Upstash
        could not be read -- so a blip never overwrites a week of history."""
        if not UPSTASH_URL or not UPSTASH_TOKEN:
            return None
        import requests as _requests
        try:
            resp = _requests.get(f"{UPSTASH_URL}/get/{TOLL_HISTORY_KEY}",
                                 headers={"Authorization": f"Bearer {UPSTASH_TOKEN}"},
                                 timeout=5)
            if not resp.ok:
                return None
            raw = resp.json().get('result')
            if raw is None:
                return {}
            val = _json.loads(raw) if isinstance(raw, str) else raw
            return val if isinstance(val, dict) else {}
        except Exception as e:
            print(f'[humanitarian_convergence] toll history read failed ({str(e)[:80]}) '
                  f'-- trend skipped this cycle, history untouched')
            return None

    def _upstash_setex(key, ttl, value):
        """Direct Upstash REST SET with EX param — mirrors canonical pattern."""
        if not UPSTASH_URL or not UPSTASH_TOKEN:
            return False
        import requests as _requests
        try:
            payload = _json.dumps(value, default=str) if not isinstance(value, str) else value
            resp = _requests.post(
                f"{UPSTASH_URL}/set/{key}",
                headers={
                    "Authorization": f"Bearer {UPSTASH_TOKEN}",
                    "Content-Type":  "application/json",
                },
                data=payload,
                params={"EX": ttl} if ttl else {},
                timeout=5,
            )
            return resp.json().get('result') == 'OK'
        except Exception as e:
            print(f'[humanitarian_convergence] Upstash SET error ({key}): {str(e)[:80]}')
            return False

    def _gather_articles():
        """
        Pull article pool for humanitarian detection.

        v1.2.0 (May 19 2026) -- DUAL-SOURCE STRATEGY
        Reads from TWO sources and combines:

          1. PRIMARY: humanitarian:articles:latest (written by humanitarian_article_gatherer.py
             every 12h). This is the dedicated humanitarian article pool with ReliefWeb,
             UN agencies, NGOs, GDELT humanitarian queries, and Brave sub-region results.

          2. SECONDARY: ME rhetoric tracker caches (rhetoric:iran:latest etc.). These
             provide context for tracked countries (Lebanon, Yemen, Syria, etc.) where
             humanitarian language may appear in conflict-context articles.

        Both sources are deduplicated by URL. Falls back gracefully if either is missing.
        """
        articles = []
        seen_urls = set()

        def _add_article(art):
            """Add article if not duplicate. Returns True if added."""
            if not isinstance(art, dict):
                return False
            url = art.get('url') or art.get('link') or ''
            if url and url in seen_urls:
                return False
            if url:
                seen_urls.add(url)
            articles.append(art)
            return True

        # ── SOURCE 1: Dedicated humanitarian gatherer pool (primary) ──
        gatherer_count = 0
        try:
            pool = _upstash_get('humanitarian:articles:latest')
            if isinstance(pool, dict):
                pool_articles = pool.get('articles', []) or []
                if isinstance(pool_articles, list):
                    for art in pool_articles:
                        if _add_article(art):
                            gatherer_count += 1
                    print(f'[humanitarian_convergence] Gathered {gatherer_count} articles '
                          f'from humanitarian:articles:latest (gatherer pool)')
                else:
                    print('[humanitarian_convergence] Gatherer pool malformed (articles not a list)')
            else:
                print('[humanitarian_convergence] humanitarian:articles:latest not yet populated '
                      '(gatherer may not have run yet) -- falling back to ME tracker pools only')
        except Exception as e:
            print(f'[humanitarian_convergence] Gatherer read error: {str(e)[:80]}')

        # ── SOURCE 2: ME rhetoric tracker caches (secondary, for tracked-country context) ──
        rhetoric_keys = [
            'rhetoric:iran:latest',
            'rhetoric:israel:latest',
            'rhetoric:lebanon:latest',
            'rhetoric:syria:latest',
            'rhetoric:yemen:latest',
            'rhetoric:iraq:latest',
            'rhetoric:oman:latest',
        ]
        me_tracker_count = 0
        for key in rhetoric_keys:
            try:
                cached = _upstash_get(key)
                if not isinstance(cached, dict):
                    continue
                actors = cached.get('actors', {}) or {}
                if not isinstance(actors, dict):
                    continue
                for actor_data in actors.values():
                    if not isinstance(actor_data, dict):
                        continue
                    for art in (actor_data.get('top_articles', []) or []):
                        if _add_article(art):
                            me_tracker_count += 1
            except Exception as e:
                print(f'[humanitarian_convergence] Skipping {key}: {str(e)[:80]}')
                continue
        print(f'[humanitarian_convergence] Added {me_tracker_count} articles from {len(rhetoric_keys)} '
              f'ME tracker caches (secondary source)')

        print(f'[humanitarian_convergence] TOTAL: {len(articles)} articles '
              f'(gatherer={gatherer_count}, me_trackers={me_tracker_count})')
        return articles

    # ────────────────────────────────────────────────────────────
    # v1.8.0 -- ONE build path, used by the route AND the warmer
    # ────────────────────────────────────────────────────────────
    def _build_and_cache(source='request'):
        """Build a fresh BLUF from Redis inputs and write it with BLUF_TTL_SEC."""
        articles = _gather_articles()
        # UNHCR structured displacement surges (shared Redis; gated by TRACKED_COUNTRIES)
        unhcr_signals = []
        try:
            _unhcr_all = _upstash_get('unhcr:all:latest')
            if isinstance(_unhcr_all, dict):
                unhcr_signals = detect_unhcr_displacement_signals(_unhcr_all)
        except Exception as _ue:
            print(f'[humanitarian_convergence] UNHCR signal read skipped: {str(_ue)[:80]}')
        # World Bank structural-stress sweep (shared Redis; de-weighted by tracked set)
        wb_signals = []
        try:
            _wb_struct = _upstash_get('worldbank:structural:latest')
            if isinstance(_wb_struct, dict):
                wb_signals = detect_worldbank_structural_signals(_wb_struct)
        except Exception as _we:
            print(f'[humanitarian_convergence] World Bank signal read skipped: {str(_we)[:80]}')
        # v1.10.0 -- growing-concern trend. A failed read passes None, so the
        # BLUF says trend_status='not_read' instead of pretending nothing grew.
        _hist = _read_toll_history()
        _official = {}
        for _k, _cfg in OFFICIAL_TOLLS.items():          # v1.17.0
            try:
                _r = _upstash_get(_cfg['key'])
                if isinstance(_r, dict):
                    _official[_k] = _r
            except Exception:
                pass
        bluf = detect_and_build_bluf(articles, extra_signals=unhcr_signals + wb_signals,
                                     toll_history=_hist, official_tolls=_official)
        if isinstance(_hist, dict) and bluf.get('meta', {}).get('trend_status') == 'ok':
            _upstash_setex(TOLL_HISTORY_KEY, TOLL_HISTORY_TTL_SEC, _hist)
        bluf.setdefault('meta', {})
        bluf['meta']['built_by'] = source            # 'warmer' or 'request'
        bluf['meta']['article_count'] = len(articles)
        bluf['meta']['cache_ttl_sec'] = BLUF_TTL_SEC
        # v1.16.2 (Dec 28 2026) -- tolls are running maximums, so a figure lower
        # than in the last saved summary is a correction. List it, so that the
        # regional summaries redo their health line (health_line_refresh).
        try:
            import health_line_refresh
            bluf['toll_corrections'] = health_line_refresh.corrections(_upstash_get(BLUF_CACHE_KEY), bluf)
        except Exception as _ce:
            print(f'[humanitarian_convergence] correction list skipped: {str(_ce)[:80]}')
        written = _upstash_setex(BLUF_CACHE_KEY, BLUF_TTL_SEC, bluf)
        return bluf, written, len(articles)

    def _warm_once():
        t0 = time.time()
        with _warm_lock:
            _warm_state['runs'] += 1
            _warm_state['last_run_at'] = datetime.now(timezone.utc).isoformat()
        try:
            bluf, written, n_articles = _build_and_cache(source='warmer')
            with _warm_lock:
                _warm_state['last_duration_sec'] = round(time.time() - t0, 1)
                _warm_state['last_signal_count'] = len(bluf.get('signals', []) or [])
                _warm_state['last_article_count'] = n_articles
                if written:
                    _warm_state['ok'] += 1
                    _warm_state['last_ok_at'] = datetime.now(timezone.utc).isoformat()
                    _warm_state['last_error'] = None
                else:
                    _warm_state['failed'] += 1
                    _warm_state['last_error'] = 'built OK but Redis write failed'
            print(f'[humanitarian_convergence] warmer: {n_articles} articles -> '
                  f'{len(bluf.get("signals", []) or [])} signals, level '
                  f'{bluf.get("max_level")}, written={written} '
                  f'({time.time() - t0:.1f}s)')
        except Exception as e:
            with _warm_lock:
                _warm_state['failed'] += 1
                _warm_state['last_error'] = f'{type(e).__name__}: {str(e)[:150]}'
            print(f'[humanitarian_convergence] warmer error: {e}')

    def _warm_loop():
        time.sleep(WARM_START_DELAY)
        # Oct 18 2026 -- one instance runs this (instance_lock v1.1.0 leader;
        # the other Render instance serves pages and stands by).
        try:
            from instance_lock import my_turn as _my_turn
        except ImportError:
            _my_turn = lambda job: True   # no lock module: run (fail-open)
        while True:
            if not _my_turn('humanitarian_convergence_warm'):
                continue
            _warm_once()
            time.sleep(WARM_INTERVAL_SEC)

    if start_warmer and not _warm_state['started']:
        if BLUF_TTL_SEC <= WARM_INTERVAL_SEC:
            print(f'[humanitarian_convergence] ⚠️ BLUF_TTL_SEC ({BLUF_TTL_SEC}) <= '
                  f'WARM_INTERVAL_SEC ({WARM_INTERVAL_SEC}) -- the key WILL lapse '
                  f'between builds. Raise the TTL.')
        _warm_state['started'] = True
        threading.Thread(target=_warm_loop, daemon=True,
                         name='HumanitarianBlufWarmer').start()
        print(f'[humanitarian_convergence] Background warmer started: every '
              f'{WARM_INTERVAL_SEC}s, TTL {BLUF_TTL_SEC}s, first build in {WARM_START_DELAY}s')

    # ────────────────────────────────────────────────────────────
    # GET /api/humanitarian-convergence/bluf
    # ────────────────────────────────────────────────────────────
    @app.route('/api/humanitarian-convergence/bluf', methods=['GET'])
    def humanitarian_convergence_bluf():
        """
        BLUF-shaped payload consumed by GPI.

        v2.3 — Aggregates humanitarian signals from countries WITHOUT
        dedicated Asifah trackers (Egypt, Ethiopia, Myanmar, Sri Lanka,
        Jamaica, etc.) into a single convergence assessment that flows
        into GPI's humanitarian axis.

        Query param: ?force=true bypasses 30-min cache and forces fresh
        scan (canonical Asifah tracker convention).
        """
        from flask import request
        force = request.args.get('force', '').lower() in ('true', '1', 'yes')

        try:
            # Cached BLUF first (kept warm by the v1.8.0 warmer) — unless force=true
            if not force:
                cached = _upstash_get(BLUF_CACHE_KEY)
                if cached and isinstance(cached, dict):
                    return jsonify(cached), 200

            # Build fresh (same path the warmer uses)
            bluf, _written, _n = _build_and_cache(source='request')
            return jsonify(bluf), 200

        except Exception as e:
            print(f'[humanitarian_convergence] error: {e}')
            # Return empty BLUF (HTTP 200) so GPI treats it as baseline
            return jsonify({
                'region':         'global_humanitarian',
                'max_level':      0,
                'peak_level':     0,
                'posture_label':  'OFFLINE -- detector error',
                'posture_color':  '#6b7280',
                'top_signals':    [],
                'signals':        [],
                'updated_at':     datetime.now(timezone.utc).isoformat(),
                'meta': {'tier': 'baseline', 'error': str(e)[:120]},
            }), 200

    # ────────────────────────────────────────────────────────────
    # GET /api/humanitarian-convergence/details
    # ────────────────────────────────────────────────────────────
    @app.route('/api/humanitarian-convergence/details', methods=['GET'])
    def humanitarian_convergence_details():
        """
        Full aggregation details (by_country, by_category, novel countries).
        Useful for frontend drill-down cards.
        """
        try:
            articles = _gather_articles()
            signals = detect_humanitarian_signals(articles)
            try:
                _unhcr_all = _upstash_get('unhcr:all:latest')
                if isinstance(_unhcr_all, dict):
                    signals = signals + detect_unhcr_displacement_signals(_unhcr_all)
            except Exception:
                pass
            try:
                _wb_struct = _upstash_get('worldbank:structural:latest')
                if isinstance(_wb_struct, dict):
                    signals = signals + detect_worldbank_structural_signals(_wb_struct)
            except Exception:
                pass
            agg = aggregate_convergence(signals)
            bluf = build_humanitarian_bluf(signals, agg)
            return jsonify({
                'bluf':           bluf,
                'aggregation':    agg,
                'signal_count':   len(signals),
                'article_count':  len(articles),
                'detector_version': __version__,
                'updated_at':     datetime.now(timezone.utc).isoformat(),
            }), 200
        except Exception as e:
            return jsonify({'error': str(e)[:200]}), 500

    # ────────────────────────────────────────────────────────────
    # GET /api/humanitarian-convergence/health
    # ────────────────────────────────────────────────────────────
    @app.route('/api/humanitarian-convergence/health', methods=['GET'])
    def humanitarian_convergence_health():
        # v1.8.0 -- report whether the key the readers depend on actually exists.
        # "could not assess" is distinct from "assessed and fine" (handover 5.5).
        cache = {'key': BLUF_CACHE_KEY}
        if not (UPSTASH_URL and UPSTASH_TOKEN):
            cache['state'] = 'could_not_assess'
            cache['reason'] = 'Upstash not configured'
        else:
            cached = _upstash_get(BLUF_CACHE_KEY)
            if isinstance(cached, dict):
                cache['state'] = 'warm'
                cache['updated_at'] = cached.get('updated_at')
                cache['built_by'] = (cached.get('meta') or {}).get('built_by')
                try:
                    ts = datetime.fromisoformat(cached.get('updated_at'))
                    cache['age_min'] = round((datetime.now(timezone.utc) - ts).total_seconds() / 60, 1)
                except Exception:
                    cache['age_min'] = None
            else:
                cache['state'] = 'cold'
        with _warm_lock:
            warmer = dict(_warm_state)
        warmer['interval_sec'] = WARM_INTERVAL_SEC
        warmer['ttl_sec'] = BLUF_TTL_SEC
        warmer['ttl_exceeds_interval'] = BLUF_TTL_SEC > WARM_INTERVAL_SEC
        return jsonify({
            'module':           __module_id__,
            'version':          __version__,
            'signal_categories': list(SIGNAL_CATEGORIES.keys()),
            'category_count':   len(SIGNAL_CATEGORIES),
            'countries_tracked': len(COUNTRY_PATTERNS),
            'bluf_cache':       cache,
            'warmer':           warmer,
            'status':           'operational' if cache.get('state') == 'warm' else
                                ('degraded' if cache.get('state') == 'cold' else 'unknown'),
        }), 200

    print('[Humanitarian Convergence] Routes registered: /api/humanitarian-convergence/bluf, /details, /health')


# ============================================================
# MODULE METADATA
# ============================================================
__version__ = '1.17.0'
__module_id__ = 'humanitarian_convergence_detector'
print(f'[Humanitarian Convergence Detector] Module loaded -- v{__version__}')

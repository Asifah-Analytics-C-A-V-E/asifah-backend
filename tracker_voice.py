"""
tracker_voice.py -- Asifah Analytics -- ME backend
================================================================================
THE PLAIN-LANGUAGE READ FOR THE MILITARY, COMMODITIES AND MARKET WATCH PAGES.

THE ASK (Rachel, Nov 3 2026)
  "Use our API to add the PLAIN LANGUAGE read to the three trackers -- this is
  really important. What does it MEAN when we discuss conflict repricing, what
  does it MEAN that the Strait of Hormuz is contested, what does it MEAN that
  there is a URANIUM-ROUTE-DEPENDENCY convergence? How does this play into
  local, regional, and global geopolitics, global economies?"

WHAT IT DOES
  Three "desks" -- military, commodities, market. For each desk it:
    1. reads the tracker's CACHED scan from Redis (never runs a scan),
    2. packs a compact fact sheet: what is lit, at what level, the evidence,
       what is new vs long-running, and -- for every lit item -- a
       meaning_basis from tracker_meanings.py (what the thing IS, and what it
       means locally, regionally, globally and for the economy),
    3. asks Claude (Messages API, the GPI's shared call) for a headline, a
       two-sentence So What, a fuller read, what to watch, and a "what this
       means today" note for each lit item at the four altitudes,
    4. stores it, and serves it at /api/tracker-voice?desk=...

  The deterministic meanings ride along in every response as 'explainers',
  so a page ALWAYS has "what this means" for each lit item, even when the
  writer has never run, the key is missing or the month's credits are gone.

COST GUARDRAILS (identical rules to gpi_voice / regional_voice)
  * Rewrite only when the facts change. The fingerprint is the set of lit
    items, their states and their new/long-running status -- not scores,
    counts, headlines or timestamps, so a busy news day does not cost money.
  * ?force on any tracker NEVER reaches this module. The writer runs from its
    own background loop (every 3h, leader instance only) or from Rachel's
    manual link (&refresh=<VOICE_REFRESH_TOKEN>).
  * Caps: TRACKER_VOICE_DESK_CAP (default 2) per desk per day, and
    TRACKER_VOICE_TOTAL_CAP (default 4) across the three desks per day, plus
    the shared 15-minute gap. At ~$0.02-0.04 per write-up on Sonnet 5.5 that
    is at most ~$0.16/day, ~$5/month. Outer fence: the Console spend cap.
  * Any failure -> the last good write-up stays up; the page falls back to
    the deterministic explainers and its own analyst prose. Never blank.

PATTERN RECOGNITION (market desk)
  When market_blackswan_detector supplies an analog (and, from step 19, the
  analog lens -- matched conditions, the chain of events with dates, the
  interval between warning stage and event, and the effects), the writer is
  told to say what matches, what does not, what happened then and on what
  timeline, and that it describes THEN, not now.

COPYRIGHT (c) 2025-2026 Asifah Analytics. All rights reserved.
"""

import os
import re
import json
import time
import hashlib
import threading
from datetime import datetime, timezone, timedelta

import requests

import tracker_meanings as M

__version__ = '1.7.0'   # Jan 1 2027: the US gas price is named as US only (Europe's line beside it); a move of 5%+ on the last trading day is a fact, so a week with one is never called calm; the text is rewritten when a market warning sign goes on or off, not only when the band changes. 1.6.2 Dec 6 2026: also registers the COUNTRY voice (country_voice.py -- /api/country-voice), so no ME app.py edit is needed. 1.6.1 Dec 5 2026: cocoa meaning + names. 1.6.0 Nov 21 2026 (b): the market desk leads with THE WEEK (market_week.py: five sessions of cross-asset prices read for which fears they fit). 1.5.1 Nov 21 2026: proxy lines (share prices) never called a commodity PRICE in the headline or So What either. 1.5.0 Nov 15 2026 (c): chokepoint SHIP COUNTS (IMF PortWatch) are facts on the military desk -- measured traffic outranks reporting; standing vs step change. 1.4.0 Nov 15 2026 (b): price moves say what they are USED FOR and what a rise or fall CAN mean; headlines must name the commodity; CHIP SUPPLY CHAIN watch (silicon + chips + rare earths + Taiwan Strait + the Market Watch semiconductor line) as one convergence item. 1.3.0: Nov 15 2026: PRICE MOVES lead the commodities read -- a commodity that moved 15%+ in 30 days is an item with why/who-feels-it facts, and a stock or fund proxy is named as one. 1.2.0: Nov 6 2026: lane status is a hard fact (no 'none disrupted' next to a Disrupted tile); chokepoint evidence picks headlines about the passage. 1.1.0 Nov 3 2026: prose first -- grouped items, sentences not labels, deterministic fallback read
PROMPT_VERSION = 'tracker-v9'          # part of the fingerprint: a prompt upgrade rewrites once

DESKS = ('military', 'commodities', 'market')
DESK_NAMES = {'military': 'Military Posture', 'commodities': 'Commodity Pressure',
              'market': 'Market Watch'}

DESK_CAP = int(os.environ.get('TRACKER_VOICE_DESK_CAP', '2'))
TOTAL_CAP = int(os.environ.get('TRACKER_VOICE_TOTAL_CAP', '4'))
MIN_GAP_SEC = int(os.environ.get('TRACKER_VOICE_MIN_GAP_SEC', '900'))
LOOP_INTERVAL_SEC = int(os.environ.get('TRACKER_VOICE_INTERVAL_SEC', str(3 * 3600)))
LOOP_FIRST_DELAY_SEC = int(os.environ.get('TRACKER_VOICE_FIRST_DELAY_SEC', '420'))
MAX_TOKENS = 3500
MAX_ITEMS = 9
NEW_WINDOW_HOURS = 72

LATEST_KEY = 'tracker_voice:%s:latest'        # % desk
FACTS_KEY = 'tracker_voice:%s:facts'
MEMORY_KEY = 'tracker_voice:%s:memory'
CALLS_KEY = 'tracker_voice:calls:%s:%s'       # % (desk|'all', day)
VOICE_TTL = 14 * 24 * 3600
MEMORY_TTL = 60 * 24 * 3600

SOURCE_KEYS = {
    'military': ['military_tracker_cache'],
    'commodities': ['commodity_tracker_cache', 'commodity_sparkline_bundle',
                    'military:chokepoint:taiwan_strait', 'blackswan:market:latest'],
    'market': ['market:week:latest', 'blackswan:market:latest', 'repricing:israel:latest',
               'repricing:europe_ukraine:latest', 'repricing:korea:latest'],
}

try:
    import gpi_voice as _gv            # shared call, pricing log, Redis helpers, house terms
except Exception as _e:                 # pragma: no cover -- only if gpi_voice is absent
    _gv = None
    print('[Tracker voice] gpi_voice unavailable (%s) -- writer disabled, explainers still served' % _e)

_lock = threading.Lock()
_running = {'busy': False}


# ════════════════════════════════════════════════════════════════════════
# REDIS
# ════════════════════════════════════════════════════════════════════════
def _url_tok():
    url = (os.environ.get('UPSTASH_REDIS_REST_URL') or os.environ.get('UPSTASH_REDIS_URL') or '').rstrip('/')
    tok = os.environ.get('UPSTASH_REDIS_REST_TOKEN') or os.environ.get('UPSTASH_REDIS_TOKEN') or ''
    return url, tok


def _rget_checked(key):
    """(value, read_ok). read_ok False = we could not look (never 'empty')."""
    url, tok = _url_tok()
    if not (url and tok):
        return None, False
    try:
        r = requests.get(f'{url}/get/{key}', headers={'Authorization': f'Bearer {tok}'}, timeout=6)
        if r.status_code != 200:
            return None, False
        res = r.json().get('result')
        if not res:
            return None, True
        val = json.loads(res)
        if isinstance(val, dict) and set(val.keys()) == {'value'}:     # legacy wrapper
            val = val['value']
            if isinstance(val, str):
                try:
                    val = json.loads(val)
                except Exception:
                    pass
        return val, True
    except Exception:
        return None, False


def _rget(key):
    return _rget_checked(key)[0]


def _rset(key, value, ttl):
    url, tok = _url_tok()
    if not (url and tok):
        return False
    try:
        r = requests.post(url, headers={'Authorization': f'Bearer {tok}'},
                          json=['SET', key, json.dumps(value, default=str), 'EX', str(int(ttl))],
                          timeout=6)
        return r.status_code == 200
    except Exception:
        return False


def _today():
    return datetime.now(timezone.utc).strftime('%Y-%m-%d')


def _count(key):
    return int((_rget(key) or {}).get('n', 0))


# ════════════════════════════════════════════════════════════════════════
# SMALL HELPERS
# ════════════════════════════════════════════════════════════════════════
def _d(x):
    return x if isinstance(x, dict) else {}


def _l(x):
    return x if isinstance(x, list) else []


# Dec 21 2026: strip numeric score mentions ("(score 72/100)") from any
# tracker text before it reaches the writer. Same pattern as gpi_voice.
_SCORE_TEXT_RX = re.compile(
    r'\s*\([^()]*?\b\d+(?:\.\d+)?/100\b[^()]*\)'
    r'|\s*\((?:theatre |composite |tracker |rhetoric )?score[ :=]+\d+(?:\.\d+)?\)'
    r'|\s*[,;]?\s*\b(?:theatre |composite |tracker |rhetoric )?score[ :=]+\d+(?:\.\d+)?/100\b',
    re.I)


def _txt(t, n=None):
    t = ' '.join(_SCORE_TEXT_RX.sub('', str(t or '')).split())
    return (t[:n].rstrip() + '...') if (n and len(t) > n) else t


def _title(sig):
    sig = _d(sig)
    return _txt(sig.get('article_title') or sig.get('title') or sig.get('short_text') or '', 160)


# v1.2.0: for a contested / disrupted passage, quote reporting ABOUT the passage
# being contested -- not "CENTCOM Commander Visits..." that merely mentions it.
_LANE_WORDS = re.compile(r'attack|strike|struck|seiz|board|hijack|mine|drone|missile|tanker|vessel|ship|'
                         r'divert|reroute|halt|suspend|clos|block|disrupt|threat|warn|escort|transit|insur',
                         re.I)
_SOFT_WORDS = re.compile(r'\bvisit|ceremony|conference|award|change of command|meets with|tour\b', re.I)


def _lane_titles(sigs, n=3):
    ranked = sorted(_l(sigs), key=lambda s: (bool(_SOFT_WORDS.search(_title(s))),
                                             not bool(_LANE_WORDS.search(_title(s)))))
    return _titles(ranked, n)


def _titles(sigs, n=3):
    out, seen = [], set()
    for s in _l(sigs):
        t = _title(s)
        k = t.lower()[:80]
        if t and k not in seen:
            seen.add(k)
            out.append(t)
        if len(out) >= n:
            break
    return out


def _altitudes(rec):
    rec = _d(rec)
    return {k: rec.get(k) or '' for k in ('local', 'regional', 'global', 'economy')}


def _item(kind, iid, name, state, level_words, plain, alt=None, evidence=None, facts=None,
          basis='', verified=True, extra=None):
    it = {'id': '%s:%s' % (kind, iid), 'kind': kind, 'name': name, 'state': state,
          'level_words': level_words, 'meaning_basis': {'plain': plain}, 'evidence': evidence or [],
          'basis': basis, 'verified': bool(verified)}
    it['meaning_basis'].update(alt or {})
    if facts:
        it['facts'] = facts
    if extra:
        it.update(extra)
    return it


# ════════════════════════════════════════════════════════════════════════
# PACKERS -- one per desk. Each returns (facts, source_as_of) or (None, reason)
# ════════════════════════════════════════════════════════════════════════
_CP_RANK = {'open': 0, 'monitored': 1, 'contested': 2, 'disrupted': 3}
_TH_RANK = {'normal': 0, 'elevated': 1, 'high': 2, 'surge': 3}
_CM_RANK = {'normal': 0, 'monitor': 1, 'elevated': 2, 'high': 3, 'surge': 4}


def pack_military(cache):
    cache = _d(cache)
    if not cache.get('theatre_groupings') and not cache.get('chokepoint_postures'):
        return None, 'military cache empty or unread'
    items, quiet = [], []

    # Chokepoints (monitored+), most severe first
    cps = _d(cache.get('chokepoint_postures'))
    try:
        from military_signal_interpreter import _extract_critical_phrases_for_signals as _crit
    except Exception:
        def _crit(_s):
            return []
    ranked = sorted(cps.items(), key=lambda kv: (-_CP_RANK.get(_d(kv[1]).get('alert_level', 'open'), 0),
                                                 -(_d(kv[1]).get('signal_count') or 0)))
    for cp_id, cp in ranked:
        cp = _d(cp)
        lvl = cp.get('alert_level', 'open')
        if _CP_RANK.get(lvl, 0) < 1:
            quiet.append(M.chokepoint_meaning(cp_id)['name'])
            continue
        mean = M.chokepoint_meaning(cp_id)
        items.append(_item(
            'chokepoint', cp_id, mean['name'], lvl,
            '%s -- %s' % (lvl, M.CHOKEPOINT_LEVEL_MEANING.get(lvl, '')),
            mean['plain'], _altitudes(mean),
            _lane_titles(cp.get('top_signals')) if _CP_RANK.get(lvl, 0) >= 2 else _titles(cp.get('top_signals')),
            basis=mean.get('basis', ''), verified=mean.get('verified', False),
            extra=dict({'reported_phenomena': _crit(_l(cp.get('top_signals')))[:3],
                        'signal_count': cp.get('signal_count', 0)},
                       **({'ship_counts': cp.get('ship_traffic'),
                           'level_set_by': ('ship counts' if cp.get('level_basis') == 'ship_counts'
                                            else 'reporting'),
                           'standing_condition': bool(cp.get('standing')),
                           'ship_count_step_change': cp.get('step_change')}
                          if cp.get('ship_traffic') else {}),
                       # Jan 1 2027: mines laid or a ship hit. A claim stays a claim (strait_reports.py).
                       **({'who_says_it': _d(cp.get('strait_claim')).get('text'),
                           'who_says_it_rule': 'Name who says it, and say when no second side has confirmed it. Never state it as a fact.'}
                          if cp.get('strait_claim') else {}))))

    # Coupled chokepoints
    for label, cv in _d(cache.get('chokepoint_convergences')).items():
        cv = _d(cv)
        if not cv.get('active'):
            continue
        names = [M.chokepoint_meaning(c)['name'] for c in _d(cv.get('chokepoint_levels'))]
        t = M.TERMS['coupled_chokepoints']
        items.append(_item(
            'pair', label, ' + '.join(names), cv.get('level', 'contested'),
            'both passages at %s or worse' % cv.get('level', 'contested'),
            t['plain'], _altitudes(t), [], facts={'why_this_pair': _txt(cv.get('rationale'), 240)},
            basis='Asifah method definition'))

    # Regions, grouped (v1.1.0). Four "theatre" rows at surge read as four
    # alarms; one paragraph naming the hottest actors per region reads as a
    # picture. The level is taken from the ACTORS (hottest actor), not the
    # theatre field, which summed every actor's score before tracker v3.17.1.
    theatres, region_lines, ev = [], [], []
    top_rank = 0
    for tid, th in _d(cache.get('theatre_groupings')).items():
        th = _d(th)
        acts = _d(th.get('actors'))
        hot = sorted(((a, _d(ad).get('alert_level', 'normal')) for a, ad in acts.items()
                      if _TH_RANK.get(_d(ad).get('alert_level'), 0) >= 1),
                     key=lambda x: (-_TH_RANK.get(x[1], 0), -(_d(acts.get(x[0])).get('total_score') or 0)))
        lvl = hot[0][1] if hot else 'normal'
        names = ['%s (%s)' % (_d(acts.get(a)).get('name') or a, M.ACTOR_LEVEL_WORDS.get(l, l)) for a, l in hot[:4]]
        theatres.append({'region': th.get('label') or tid, 'hottest_actor_level': lvl,
                         'actors_above_baseline': names})
        if hot:
            top_rank = max(top_rank, _TH_RANK.get(lvl, 0))
            region_lines.append({'region': M.REGION_PLAIN.get(tid, th.get('label') or tid),
                                 'actors': names, 'level': lvl})
            for a, _lv in hot[:1]:
                ev += _titles(_d(acts.get(a)).get('top_signals'), 1)
    if region_lines:
        region_lines.sort(key=lambda r: -_TH_RANK.get(r['level'], 0))
        top = ['normal', 'elevated', 'high', 'surge'][top_rank]
        items.append(_item('regions', 'all', 'Military activity by region', top,
                           M.ACTOR_LEVEL_WORDS.get(top, top),
                           M.TERMS['military_reporting']['plain'], {}, ev[:4],
                           facts={'regions': region_lines}, basis='Asifah method definition'))

    # Evacuations
    evac = _l(cache.get('evacuation_alerts'))
    if evac:
        t = M.TERMS['neo']
        actors = sorted({_d(e).get('actor') for e in evac if _d(e).get('actor')})
        items.append(_item('neo', 'active', t['name'], 'active', '%d signal(s)' % len(evac),
                           t['plain'], _altitudes(t), [_txt(_d(e).get('title'), 160) for e in evac[:3]],
                           facts={'actors': actors[:6]}, basis='Asifah method definition'))

    interp = _d(cache.get('interpretation'))
    ik = _d(interp.get('iran_kinetic_prose'))
    special = {}
    if ik.get('active'):
        special['iran_kinetic_pattern'] = {'severity': ik.get('severity'),
                                           'pattern': ik.get('pattern_detected'),
                                           'matched_phrases': _l(ik.get('matched_phrases'))[:6]}
    mv = _d(interp.get('asset_movement_prose'))
    if mv.get('active'):
        special['named_ship_movements'] = [m.get('prose') for m in _l(mv.get('movements'))[:4]] or \
                                          [s.get('prose') for s in _l(mv.get('sightings'))[:4]]
        special['ship_order_known'] = mv.get('ordering') == 'chronological'

    facts = {
        'desk': 'military',
        'desk_note': ('Levels read defence and open-source REPORTING about deployments, exercises, '
                      'strikes and shipping -- not ship counts or satellite tracks.'),
        'theatres': theatres,
        'items_to_explain': items[:MAX_ITEMS],
        'chokepoints_open': quiet[:20],
        # v1.2.0: the lane status, stated flat, so the write-up cannot contradict the tiles
        'shipping_lanes_status': {
            'disrupted': [M.chokepoint_meaning(c)['name'] for c, v in cps.items()
                          if _d(v).get('alert_level') == 'disrupted'],
            'contested': [M.chokepoint_meaning(c)['name'] for c, v in cps.items()
                          if _d(v).get('alert_level') == 'contested'],
        },
        'special_reads': special,
        'analyst_summary': _txt(interp.get('executive_summary'), 600),
    }
    return facts, cache.get('cached_at') or cache.get('last_updated')


BIG_MOVE_PCT = float(os.environ.get('TRACKER_VOICE_BIG_MOVE_PCT', '15'))

# v1.4.0 -- WHY A MOVE MATTERS. Rachel, Nov 15: "call out that silicon is
# used in chip manufacturing and a price drop could indicate X, Y or Z." For
# each commodity: what it goes into, and what a rise or a fall CAN mean --
# offered as possibilities to weigh, never as a forecast -- and where else on
# Asifah to look. Reference text, Claude-drafted, to verify.
MOVE_MEANING = {
    'silicon': {'used_in': 'computer chips and solar panels (as polysilicon), and the alloys that make steel and aluminium',
                'fall': ['weaker demand from steelmakers, solar or chip fabs', 'Chinese oversupply pushing prices down',
                         'a company-specific story when the line is a producer’s shares (costs, results, closures)'],
                'rise': ['trade barriers or tariffs on Chinese silicon', 'power-price shocks closing smelters',
                         'a chip or solar build-out pulling demand forward'],
                'watch_with': ['Chips line on this page', 'Market Watch semiconductor reading', 'Taiwan Strait on the Military page']},
    'semiconductors': {'used_in': 'everything electronic, from phones and cars to AI data centres and weapons',
                       'fall': ['cooling AI or data-centre spending', 'export controls or tariffs biting',
                                'Taiwan risk being priced in'],
                       'rise': ['AI capital spending still accelerating', 'a supply squeeze on advanced chips'],
                       'watch_with': ['Market Watch semiconductor reading', 'Taiwan Strait on the Military page']},
    'rare_earths': {'used_in': 'the magnets in electric motors, wind turbines, missiles and hard drives',
                    'fall': ['easing Chinese export controls', 'weak electric-vehicle demand'],
                    'rise': ['tighter Chinese export controls', 'defence and EV stockpiling'],
                    'watch_with': ['China page', 'Chips line on this page']},
    'nickel': {'used_in': 'stainless steel and electric-vehicle batteries',
               'fall': ['Indonesian oversupply', 'slower EV and stainless demand, especially in China'],
               'rise': ['Indonesian export or ore-quota curbs', 'sanctions on Russian metal'],
               'watch_with': ['Indonesia and the Philippines in Who is exposed']},
    'lithium': {'used_in': 'electric-vehicle and grid batteries',
                'fall': ['battery oversupply and slower EV sales', 'Chinese price cutting'],
                'rise': ['mine closures or export curbs (Chile, Zimbabwe, China)', 'an EV demand rebound'],
                'watch_with': ['Chile and Argentina in Who is exposed']},
    'cobalt': {'used_in': 'batteries, jet engines and superalloys',
               'fall': ['DRC oversupply', 'battery makers switching chemistries'],
               'rise': ['DRC export quotas or bans', 'conflict in the eastern DRC'],
               'watch_with': ['DR Congo in Who is exposed']},
    'copper': {'used_in': 'power grids, wiring, electric vehicles and construction',
               'fall': ['a slowdown in China’s building and manufacturing', 'a stronger dollar'],
               'rise': ['mine disruptions (Chile, Peru, DRC)', 'grid and data-centre build-outs'],
               'watch_with': ['Chile, Peru and DR Congo in Who is exposed']},
    'oil': {'used_in': 'transport fuel, plastics, fertiliser and power in import-dependent countries',
            'fall': ['weaker global demand or a risk-off market', 'OPEC+ adding supply', 'a de-escalation in the Gulf'],
            'rise': ['supply disruption (Hormuz, Red Sea, sanctions)', 'OPEC+ cuts'],
            'watch_with': ['Hormuz on the Military page', 'Market Watch']},
    'natural_gas': {'used_in': 'power, heating and nitrogen fertiliser',
                    'fall': ['mild weather and full storage', 'new LNG supply'],
                    'rise': ['LNG disruption (Qatar via Hormuz)', 'cold weather and low storage'],
                    'watch_with': ['Hormuz on the Military page', 'Fertiliser lines on this page']},
    'wheat': {'used_in': 'bread: the staple most tied to unrest in import-dependent countries',
              'fall': ['big harvests or Black Sea exports flowing', 'weaker import demand'],
              'rise': ['Black Sea or Red Sea disruption', 'drought or export bans'],
              'watch_with': ['Egypt, Lebanon and Yemen in Who is exposed', 'Bab el-Mandeb on the Military page']},
    'corn': {'used_in': 'animal feed, ethanol and food',
             'fall': ['a big US or Brazil crop', 'lower ethanol demand'],
             'rise': ['drought, Black Sea disruption', 'biofuel mandates'], 'watch_with': ['Food prices section']},
    'rice': {'used_in': 'the staple for over half the world',
             'fall': ['India easing export curbs', 'large Asian harvests'],
             'rise': ['export bans (India, Vietnam)', 'El Niño drought in Asia'],
             'watch_with': ['India and the Philippines in Who is exposed']},
    'sugar': {'used_in': 'food, drinks and Brazilian ethanol',
              'fall': ['a big Brazil or India crop', 'cheaper oil making ethanol less attractive'],
              'rise': ['drought', 'Indian export curbs'], 'watch_with': ['Brazil and India in Who is exposed']},
    'silver': {'used_in': 'solar panels and electronics, and as a store of value',
               'fall': ['weaker solar and industrial demand', 'a stronger dollar or higher real rates'],
               'rise': ['safe-haven buying', 'a solar build-out'], 'watch_with': ['Gold line on this page']},
    'gold': {'used_in': 'central-bank reserves and private savings: a fear and sanctions gauge',
             'fall': ['easing fear or a stronger dollar', 'central banks slowing purchases'],
             'rise': ['geopolitical fear', 'central banks diversifying away from the dollar'],
             'watch_with': ['GPI', 'Market Watch']},
    'uranium': {'used_in': 'nuclear power',
                'fall': ['reactor delays', 'utilities well stocked'],
                'rise': ['Kazakh or Niger supply problems', 'sanctions on Russian enrichment'],
                'watch_with': ['Niger and Kazakhstan in Who is exposed']},
    'coffee': {'used_in': 'a cash crop that millions of smallholders depend on',
               'fall': ['big Brazil or Vietnam harvests'], 'rise': ['frost or drought in Brazil', 'tariffs'],
               'watch_with': ['Brazil, Vietnam, Colombia and Honduras in Who is exposed']},
    'cocoa': {'used_in': "chocolate -- and the farm income and state budgets of Cote d'Ivoire and Ghana",
              'fall': ['a big West African crop', 'weaker chocolate demand'],
              'rise': ['disease, drought or smuggling in Cote d\'Ivoire and Ghana', 'EU traceability rules'],
              'watch_with': ["Cote d'Ivoire and Ghana in Who is exposed"]},
    'soybeans': {'used_in': 'animal feed and cooking oil',
                 'fall': ['a big Brazil crop or Chinese buying slowing'], 'rise': ['US-China trade friction easing or drought'],
                 'watch_with': ['Palm and sunflower oil lines on this page']},
    'pgm': {'used_in': 'car catalytic converters, hydrogen and jewellery',
            'fall': ['weak car sales and the shift to EVs'], 'rise': ['South African mining or power problems', 'sanctions on Russian palladium'],
            'watch_with': ['South Africa and Russia in Who is exposed']},
}

# names a headline must contain to count as ABOUT this commodity (v1.4.0:
# "Stocks slide on Nvidia troubles" is not a silicon story; "Brent hits $96"
# is not a nickel story)
_MOVE_NAMES = {'silicon': ('silicon', 'ferroglobe', 'polysilicon', 'ferrosilicon'),
               'semiconductors': ('chip', 'semiconductor', 'tsmc', 'nvidia', 'foundry'),
               'rare_earths': ('rare earth', 'rare-earth', 'mp materials', 'magnet'),
               'oil': ('oil', 'crude', 'brent', 'wti', 'opec'), 'natural_gas': ('gas', 'lng'),
               'pgm': ('platinum', 'palladium', 'pgm'), 'cobalt': ('cobalt',), 'lithium': ('lithium',),
               'cocoa': ('cocoa', 'cacao', 'cocobod')}


def _about(cid, name, title):
    t = str(title or '').lower()
    names = _MOVE_NAMES.get(cid) or (cid.replace('_', ' '), str(name or '').lower())
    return any(n and n in t for n in names)


def _chip_chain(cs, root, sources):
    """v1.4.0 -- the CHIP SUPPLY CHAIN watch: one convergence item across
    pages. Links: silicon line, chips line + reporting, rare earths line, the
    Taiwan Strait (military tracker) and the Market Watch semiconductor reading
    (SMH vs S&P 500, 24-month z-score). Firing at 2+ stressed links; otherwise
    it is a standing watch that is shown, not headlined."""
    sources = _d(sources)
    links = []
    def move(cid, label):
        sp = _d(root.get(cid))
        try:
            c = float(sp.get('change_pct_30d'))
        except (TypeError, ValueError):
            links.append({'link': label, 'state': 'unread'}); return
        links.append({'link': label, 'change_30d_pct': round(c, 1), 'stressed': abs(c) >= 10})
    move('silicon', 'Silicon line (Ferroglobe shares)')
    move('semiconductors', 'Chips line (TSMC shares)')
    move('rare_earths', 'Rare earths line (MP Materials shares)')
    chips = _d(cs.get('semiconductors'))
    lvl = chips.get('alert_level')
    links.append({'link': 'Chip reporting', 'state': M.COMMODITY_LEVEL_WORDS.get(lvl, lvl or 'unread'),
                  'stressed': _CM_RANK.get(lvl, 0) >= 3})
    ts = _d(sources.get('military:chokepoint:taiwan_strait'))
    band = str(ts.get('alert_level') or '').lower()
    links.append({'link': 'Taiwan Strait (Military page)', 'state': band or 'unread',
                  'stressed': band in ('contested', 'disrupted')})
    ai = _d(_d(sources.get('blackswan:market:latest')).get('ai_thematic_read'))
    z = ai.get('z')
    links.append({'link': 'Market Watch semiconductor reading (chips vs the S&P 500, 24 months)',
                  'state': ('z %.1f' % z) if isinstance(z, (int, float)) else 'unread',
                  'stressed': isinstance(z, (int, float)) and abs(z) >= 2})
    hot = [l['link'] for l in links if l.get('stressed')]
    state = 'firing' if len(hot) >= 2 else 'standing_watch'
    plain = ('The chip supply chain runs from quartz and silicon metal, through polysilicon and wafers, to the '
             'chips made mostly in Taiwan, with rare-earth magnets alongside. Asifah reads its links together: '
             'one link moving can be noise; two or more moving at once is a pattern worth a reader’s attention.')
    return _item('chain_watch', 'chips', 'Chip supply chain watch', state,
                 '%d of %d links stressed' % (len(hot), len(links)), plain, {}, [],
                 facts={'links': links, 'stressed_links': hot,
                        'watch_with': ['Commodities: silicon, chips and rare earths lines',
                                       'Market Watch: the semiconductor reading',
                                       'Military: the Taiwan Strait']},
                 basis='commodity price lines + military chokepoint + market fragility',
                 extra={'not_implied': ['a chip shortage', 'a forecast for chip stocks'],
                        'standing_note': '' if state == 'firing' else M.TERMS['standing_watch']['plain']})


def _price_moves(cs, sparks):
    """v1.3.0 -- commodities whose 30-day price move is BIG_MOVE_PCT or more.

    Rachel, Nov 15: "Silicon moved 22.7% in 30 days and the read says nothing
    new and talks about Lebanon's wheat." A large price move is news whether or
    not the reporting is loud, so it becomes an item -- and it carries what the
    commodity is used for, who makes and buys it, and the headlines, so the
    writer can say WHY (or that the reporting does not explain it)."""
    root = _d(sparks)
    root = _d(root.get('sparklines')) if isinstance(root.get('sparklines'), dict) else root
    if not root:
        return []
    try:
        import commodity_tracker as _ct
        types = getattr(_ct, 'COMMODITY_TYPES', {}) or {}
        line_is, scopes = _ct.price_line_is, _ct.PRICE_SCOPE
    except Exception:
        types, scopes = {}, {}
        line_is = lambda _cid, _sp=None: None
    rows = []
    for cid, sp in root.items():
        sp = _d(sp)
        try:
            chg = float(sp.get('change_pct_30d'))
        except (TypeError, ValueError):
            continue
        if abs(chg) < BIG_MOVE_PCT:
            continue
        t = _d(types.get(cid))
        summ = _d(cs.get(cid))
        desc = str(t.get('description') or '')
        rows.append({
            'id': cid,
            'commodity': t.get('name') or M.humanise_id(cid),
            'change_30d_pct': round(chg, 1),
            'change_1d_pct': sp.get('change_pct_1d'),
            'direction': 'up' if chg > 0 else 'down',
            'reporting_level': M.COMMODITY_LEVEL_WORDS.get(summ.get('alert_level'), summ.get('alert_level') or 'routine'),
            'price_proxy': line_is(cid, sp) or '',
            'price_scope': _d(scopes.get(cid)).get('note') or '',
            'what_it_is': _txt(desc.split('. ')[0], 220),
            'top_producers': [M.humanise_id(x) for x in _l(t.get('top_producers'))[:4]],
            'top_consumers': [M.humanise_id(x) for x in _l(t.get('top_consumers'))[:4]],
            'headlines': [h for h in _titles(summ.get('top_signals'), 6)
                          if _about(cid, t.get('name'), h)][:2],
            'used_in': _d(MOVE_MEANING.get(cid)).get('used_in', ''),
            'a_rise_can_mean' if chg > 0 else 'a_fall_can_mean':
                _l(_d(MOVE_MEANING.get(cid)).get('rise' if chg > 0 else 'fall')),
            'watch_with': _l(_d(MOVE_MEANING.get(cid)).get('watch_with')),
        })
    rows.sort(key=lambda r: -abs(r['change_30d_pct']))
    return rows[:6]


DAY_MOVE_PCT = float(os.environ.get('TRACKER_VOICE_DAY_MOVE_PCT', '5'))


def _day_moves(sparks, now=None):
    """Jan 1 2027 -- commodities that moved DAY_MOVE_PCT or more on the last trading day.

    Brent rose 7% on Dec 31 while its week read -0.35% and its month -4.7%, so neither
    page mentioned it and one called the week calm. Old prices (over four days) are left out."""
    root = _d(sparks)
    root = _d(root.get('sparklines')) if isinstance(root.get('sparklines'), dict) else root
    try:
        import commodity_tracker as _ct
        types, line_is, scopes = _ct.COMMODITY_TYPES, _ct.price_line_is, _ct.PRICE_SCOPE
    except Exception:
        types, scopes = {}, {}
        line_is = lambda _cid, _sp=None: None
    today = (now or datetime.now(timezone.utc)).date()
    rows = []
    for cid, sp in root.items():
        sp = _d(sp)
        try:
            chg = float(sp.get('change_pct_1d'))
            day = datetime.strptime(str(sp.get('price_date')), '%Y-%m-%d').date()
        except (TypeError, ValueError):
            continue
        if abs(chg) < DAY_MOVE_PCT or (today - day).days > 4:
            continue
        rows.append({'id': cid, 'commodity': _d(types.get(cid)).get('name') or M.humanise_id(cid),
                     'change_1d_pct': round(chg, 1), 'direction': 'up' if chg > 0 else 'down',
                     'day': day.isoformat(), 'price_proxy': line_is(cid, sp) or '',
                     'price_scope': _d(scopes.get(cid)).get('note') or ''})
    rows.sort(key=lambda r: -abs(r['change_1d_pct']))
    return rows[:5]


def _day_words(iso):
    d = datetime.strptime(iso, '%Y-%m-%d')
    return '%s %d' % (d.strftime('%B'), d.day)


def _day_move_item(rows):
    """One item for the day's sharp moves. Its state is which lines moved and which way."""
    said = _join(['%s %s %.1f%%' % (r['commodity'], r['direction'], abs(r['change_1d_pct'])) for r in rows])
    return _item(
        'day_move', 'last_day', 'Sharp moves on the last trading day',
        '+'.join(sorted('%s_%s' % (r['id'], r['direction']) for r in rows)),
        '%s in one day' % said,
        'These lines moved %g%% or more in one trading day (%s): %s.' % (DAY_MOVE_PCT, _day_words(rows[0]['day']), said),
        {}, [], facts={'moves': [{k: v for k, v in r.items() if k != 'id' and v != ''} for r in rows]},
        basis='commodity price lines (one-day change)',
        extra={'not_implied': ['a trend: it is one day', 'a forecast of where the price goes next']})


def pack_commodities(cache, sparks=None, sources=None):
    cache = _d(cache)
    cs = _d(cache.get('commodity_summaries'))
    if not cs:
        return None, 'commodity cache empty or unread'
    items = []
    day = _day_moves(sparks)
    if day:
        for r in day:                    # the headline that may say why
            sig = _d(cs.get(r['id'])).get('top_signals')
            why = [h for h in _titles(sig, 6) if _about(r['id'], r['commodity'], h)][:2]
            if why:
                r['headlines'] = why
        items.append(_day_move_item(day))
    # v1.3.0 -- big price moves FIRST: they lead the read
    for r in _price_moves(cs, sparks):
        band = 'big' if abs(r['change_30d_pct']) < 25 else 'very_big'
        state = '%s_%s' % (band, r['direction'])      # fingerprint moves on band/direction, not every tick
        plain = ('%s %s %.1f%% in 30 days%s.' % (
            r['commodity'], 'rose' if r['direction'] == 'up' else 'fell', abs(r['change_30d_pct']),
            (' -- measured through %s, not the commodity itself' % r['price_proxy']) if r['price_proxy'] else ''))
        items.append(_item(
            'price_move', r['id'], '%s price move' % r['commodity'], state,
            '%s %.0f%% in 30 days' % ('up' if r['direction'] == 'up' else 'down', abs(r['change_30d_pct'])),
            plain + ((' ' + r['price_scope']) if r['price_scope'] else ''), {}, r['headlines'],
            facts={k: v for k, v in r.items() if k != 'id' and v not in ('', [], None)},
            basis='commodity price line (30-day change)',
            extra={'not_implied': ['a shortage or a glut on its own',
                                   'a forecast of where the price goes next']
                                  + (['a move in the commodity itself -- the line is a company share or fund']
                                     if r['price_proxy'] else [])
                                  + (['a change in what other regions pay -- this price holds in one place only']
                                     if r['price_scope'] else [])}))
    # v1.4.0 -- chip supply chain watch (always listed; leads only when firing)
    try:
        _root = _d(sparks)
        _root = _d(_root.get('sparklines')) if isinstance(_root.get('sparklines'), dict) else _root
        items.append(_chip_chain(cs, _root, sources))
    except Exception as _e:
        print('[Tracker voice] chip chain skipped: %s' % _e)
    try:
        import convergence_registry as _cr
        reg = {e.get('id'): e for e in getattr(_cr, 'CONVERGENCE_REGISTRY', []) if isinstance(e, dict)}
    except Exception:
        reg = {}

    convs = sorted(_l(cache.get('active_convergences')),
                   key=lambda c: (0 if _d(c).get('fresh', True) else 1, -(_d(c).get('priority') or 0)))
    for c in convs[:4]:
        c = _d(c)
        cid = c.get('id')
        entry = reg.get(cid) or {'id': cid, 'detail': c.get('detail'), 'regions': c.get('regions')}
        mean = M.registry_meaning(entry)
        fresh = c.get('fresh', True)
        state = 'firing' if fresh else 'standing_watch'
        cm, ct = entry.get('commodity') or c.get('commodity'), entry.get('country') or c.get('country')
        nice = mean['name']
        if cm and ct and cid == '%s_%s' % (cm, ct):
            nice = '%s supply to %s' % (M.humanise_id(cm), M.humanise_id(ct))
        else:
            nice = nice[:1] + nice[1:].lower()
        items.append(_item(
            'convergence', cid, nice, state,
            ('coupled trigger confirmed this cycle' if fresh else
             'structural exposure present, coupled trigger not confirmed (%s)' % (c.get('trigger_state') or 'unconfirmed')),
            mean['plain'], {}, [_txt(c.get('headline'), 200)] if c.get('headline') else [],
            facts=dict(mean['facts'], **({'watch': mean['watch']} if mean['watch'] else {})),
            basis=mean['basis'],
            extra={'commodity_level': c.get('alert_level'), 'regions': mean['regions'],
                   'commodity_name': M.humanise_id(cm) if cm else None,
                   'country_name': M.humanise_id(ct) if ct and ct != 'global' else None,
                   'not_implied': mean['not_implied'],
                   'standing_note': (M.TERMS['standing_watch']['plain'] if not fresh else '')}))

    # Commodities under pressure, grouped (v1.1.0): seven rows of "SURGE /
    # HIGH" chips is a list, not a read. One item names them in order, with
    # the loudest headline for the top three.
    hot = sorted(((k, _d(v)) for k, v in cs.items() if _CM_RANK.get(_d(v).get('alert_level'), 0) >= 3),
                 key=lambda kv: (-_CM_RANK.get(kv[1].get('alert_level'), 0), -(kv[1].get('total_score') or 0)))
    elevated = [(_d(v).get('name') or k) for k, v in cs.items() if _CM_RANK.get(_d(v).get('alert_level'), 0) == 2]
    t = M.TERMS['commodity_pressure']
    if hot:
        rows = []
        for k, v in hot[:10]:
            rows.append({'commodity': v.get('name') or k, 'level': M.COMMODITY_LEVEL_WORDS.get(v.get('alert_level'), v.get('alert_level')),
                         # v1.4.0: only a headline that is ABOUT this commodity
                         'loudest_headline': ([h for h in _titles(v.get('top_signals'), 6) if _about(k, v.get('name'), h)] or [''])[0]
                                             if len(rows) < 3 else ''})
        items.append(_item(
            'commodities', 'pressure', 'Commodities under heavy news pressure', hot[0][1].get('alert_level'),
            M.COMMODITY_LEVEL_MEANING.get(hot[0][1].get('alert_level'), ''), t['plain'],
            {'economy': t['economy']}, [r['loudest_headline'] for r in rows if r['loudest_headline']],
            facts={'commodities': rows, 'also_above_normal': elevated[:8]},
            basis='commodity tracker'))

    countries = sorted(((k, _d(v)) for k, v in _d(cache.get('country_summaries')).items()
                        if _CM_RANK.get(_d(v).get('alert_level'), 0) >= 2),
                       key=lambda kv: -(kv[1].get('total_score') or 0))
    facts = {
        'desk': 'commodities',
        'desk_note': M.TERMS['commodity_pressure']['plain'],
        'items_to_explain': items[:MAX_ITEMS],
        'commodities_at_baseline_count': sum(1 for v in cs.values() if _CM_RANK.get(_d(v).get('alert_level'), 0) < 2),
        'countries_under_commodity_pressure': [M.humanise_id(k) + ' (%s)' % v.get('alert_level') for k, v in countries[:8]],
        'analyst_summary': _txt(_d(cache.get('interpretation')).get('executive_summary'), 600),
    }
    return facts, cache.get('cached_at') or cache.get('last_updated')


def pack_market(sources):
    bs = _d(sources.get('blackswan:market:latest'))
    items = []
    # v1.6.0 (Nov 21 2026): THE WEEK -- five sessions of cross-asset prices, read for
    # which fears they fit (market_week.py). It leads: the fragility read is monthly
    # and cannot see a week like Nov 16-20. State = band + fear ids, so the writer
    # is called again only when the SET of fears changes, never on a price tick.
    wk = _d(sources.get('market:week:latest'))
    if wk.get('band') and wk.get('band') != 'unread':
        fears = _l(wk.get('fears'))
        items.append(_item(
            'week', 'tape', 'The week in markets',
            '%s:%s' % (wk.get('band'), '+'.join(_l(wk.get('fear_ids'))) or 'none')
            + (':' + '+'.join(sorted('%s_%s' % (x.get('key'), 'up' if (x.get('r1') or 0) > 0 else 'down')
                                     for x in _l(wk.get('last_day')))) if wk.get('last_day') else ''),
            wk.get('band_words'),
            ('What the last five trading sessions of prices -- stocks, chips, bonds, the dollar, gold, '
             'oil, crypto, junk bonds and world markets -- say investors are afraid of. A reading of '
             'prices, not of reporting, and never advice.'),
            {'global': ' '.join(_txt(f.get('global'), 220) for f in fears[:2]),
             'economy': _txt(wk.get('summary'), 300)},
            [],
            facts={'headline_numbers': wk.get('headline'),
                   'window': wk.get('window'),
                   'fears_the_prices_fit': [{'fear': f.get('name'), 'what_it_reflects': f.get('reflects'),
                                             'evidence': f.get('evidence'), 'wider_world': f.get('global'),
                                             'strength_1_to_3': f.get('strength')} for f in fears[:6]],
                   'not_yet_happening': [n.get('text') for n in _l(wk.get('not_yet'))],
                   'context_not_scored': [c.get('text') for c in _l(wk.get('context'))],
                   'world_markets_week_pct': ['%s %+.1f%%' % (w.get('name'), w.get('r5'))
                                              for w in _l(wk.get('world'))[:8] if w.get('r5') is not None],
                   'sharp_moves_on_the_last_day': ['%s %+.1f%% on %s' % (x.get('name'), x.get('r1'), x.get('as_of'))
                                                   for x in _l(wk.get('last_day'))],
                   'rule': ('Exposure, not instruction: explain what the prices reflect and where it can '
                            'travel. Never advise buying, selling, holding or checking anyone\'s savings.')},
            basis='market_week (daily closes, five sessions)'))
    if bs.get('band'):
        t = M.TERMS['fragility']
        band = bs.get('band')
        feats = [{'condition': f.get('plain') or f.get('name'), 'why_it_matters': _txt(f.get('why'), 240),
                  'last_seen_before': f.get('precedent')} for f in _l(bs.get('active_features'))]
        items.append(_item(
            'fragility', 'composite', 'Market fragility', band,
            M.FRAGILITY_BAND_MEANING.get(band, ''), t['plain'], _altitudes(t), [],
            facts={'conditions_present_now': feats[:10],
                   'conditions_absent_now': [M.humanise_id(x) for x in _l(bs.get('quiet_features'))],
                   'conditions_unmeasured': [M.humanise_id(x) for x in _l(bs.get('features_unavailable'))],
                   'as_of_month': bs.get('as_of_month'),
                   'data_scope': ('The ten conditions are measured on US markets (S&P 500, VIX, US '
                                  'credit spreads and rates). Other markets are read separately on '
                                  'their own index and currency (see any market_read items).')},
            basis='market_blackswan_detector',
            extra={'rewrite_when': sorted(str(f.get('id') or f.get('name') or f.get('plain'))
                                          for f in _l(bs.get('active_features')))}))
        lens = {x.get('id'): x for x in _l(bs.get('analog_lens'))}
        tn = M.TERMS['analog']
        for m in _l(bs.get('similarity_matches'))[:2]:
            m = _d(m)
            if (m.get('similarity_pct') or 0) < 30:
                continue
            ov = _d(m.get('overlap'))
            lz = _d(lens.get(m.get('id')))
            f = {'similarity_pct': m.get('similarity_pct'),
                 'episode_type': (m.get('type') or '').replace('_', ' '),
                 'event_month': m.get('event_month'), 'outcome': m.get('drawdown'),
                 'shared_conditions': [M.humanise_id(x) for x in _l(ov.get('shared'))],
                 'present_now_not_then': [M.humanise_id(x) for x in _l(ov.get('now_only'))],
                 'present_then_not_now': [M.humanise_id(x) for x in _l(ov.get('then_only'))],
                 'mechanism_then': m.get('mechanism'),
                 'data_spine': ('partial -- non-US episode scored on US-built conditions, weaker evidence'
                                if m.get('data_spine') == 'partial' else m.get('data_spine'))}
            if lz:
                for k in ('chain', 'interval_then', 'effects', 'live_checks', 'what_the_match_is_not'):
                    if lz.get(k):
                        f[k] = lz[k]
            items.append(_item('analog', m.get('id'), m.get('label') or m.get('id'),
                               _d(bs.get('match_strength')).get('level') or 'match',
                               _txt(_d(bs.get('match_strength')).get('text'), 220),
                               tn['plain'], {'economy': tn['economy']}, [], facts=f,
                               basis='market_blackswan_detector episode library'))
        # Market-by-market pattern matches (detector v1.5.0): markets OUTSIDE the
        # US whose own index + currency match an episode's pattern.
        try:
            import market_analog_lens as _L
        except Exception:
            _L = None
        for fl in _l(bs.get('regional_flags'))[:2]:
            fl = _d(fl)
            dz = _d(getattr(_L, 'DOSSIERS', {}).get(fl.get('episode'))) if _L else {}
            mrec = _d(_d(_d(bs.get('regional_reads')).get('markets')).get(fl.get('market')))
            top = _d((_l(mrec.get('closest')) or [{}])[0])
            items.append(_item(
                'market_read', fl.get('market'), fl.get('name'), 'pattern_match',
                fl.get('text'),
                ('This market, read on its own index and currency, shares %s%% of the measurable '
                 'conditions of the %s pattern%s.' % (fl.get('similarity_pct'), fl.get('label'),
                                                      '' if fl.get('home_region') else
                                                      ' (an episode from another region)')),
                {}, [],
                facts={'conditions_now': [c.get('words') for c in _l(mrec.get('conditions_now'))],
                       'conditions_of_that_episode_not_present': [_L.CONDITION_WORDS.get(c, c) if _L else c
                                                                  for c in _l(top.get('then_only'))],
                       'not_visible_in_prices': [_L.CONDITION_WORDS.get(c, c) if _L else c
                                                 for c in _l(top.get('unmeasured_in_episode'))],
                       'figures': mrec.get('detail'),
                       'chain': ['%s -- %s' % (d, t) for d, t in dz.get('chain', [])],
                       'interval_then': dz.get('interval_then'),
                       'effects': dz.get('effects'),
                       'what_the_match_is_not': dz.get('not')},
                basis='market_analog_lens (monthly closes; episode dates are Claude research)',
                verified=False))
    rep = []
    for th in ('israel', 'europe_ukraine', 'korea'):
        p = _d(sources.get('repricing:%s:latest' % th))
        if not p.get('state'):
            continue
        state = p.get('state')
        mean = M.repricing_meaning(th, state)
        gauges = ['%s %s %.1f%%' % (i.get('name'), 'up' if i['change_pct'] >= 0 else 'down', abs(i['change_pct']))
                  for i in _l(p.get('instruments')) if isinstance(i.get('change_pct'), (int, float))]
        off = _d(p.get('offramp'))
        rep.append(th)
        items.append(_item(
            'repricing', th, mean['name'], state, state.replace('_', ' '), mean['plain'],
            _altitudes(mean), [],
            facts={'what_conflict_repricing_is': mean['term'],
                   'gauges_over_about_a_week': gauges,
                   'peace_track_in_rhetoric': off.get('maturity_phrase') if off.get('active') else 'none active',
                   'closest_market_episode': _txt(p.get('episode_read'), 200),
                   'detector_sentence': _txt(p.get('market_read'), 300).split(' This is a CONVERGENCE read')[0]},
            basis='conflict_repricing_detector'))
    if not items:
        return None, 'no market detector payloads readable'
    facts = {
        'desk': 'market',
        'desk_note': ('Three different reads: THE WEEK (what five trading sessions of prices say investors '
                      'fear right now -- lead with it when its level is stressed or acute), FRAGILITY (how '
                      'exposed markets are to any shock, measured monthly: the dry forest, not the lightning) '
                      'and CONFLICT REPRICING (whether money agrees with diplomacy in specific war zones, '
                      'measured over about a week).'),
        'items_to_explain': items[:MAX_ITEMS],
        'match_strength': _txt(_d(bs.get('match_strength')).get('text'), 260),
        'global_majors_near_highs': _l(_d(_d(bs.get('global_majors')).get('_sync')).get('near_high')),
        'historical_lag_read': _txt(bs.get('historical_lag_read'), 400),
    }
    as_of = bs.get('last_updated') or max([_d(sources.get('repricing:%s:latest' % t)).get('last_updated') or ''
                                           for t in rep] or [''])
    return facts, as_of


def _read_sources(desk):
    out, ok_all = {}, True
    for k in SOURCE_KEYS[desk]:
        v, ok = _rget_checked(k)
        ok_all = ok_all and ok
        out[k] = v
    return out, ok_all


def pack(desk, sources=None):
    """(facts or None, as_of or reason). Reads caches only."""
    if sources is None:
        sources, _ok = _read_sources(desk)
    if desk == 'military':
        return pack_military(sources.get('military_tracker_cache'))
    if desk == 'commodities':
        return pack_commodities(sources.get('commodity_tracker_cache'),
                                sources.get('commodity_sparkline_bundle'), sources)
    return pack_market(sources)


# ════════════════════════════════════════════════════════════════════════
# MEMORY -- what is new vs long-running (same rule as regional_voice)
# ════════════════════════════════════════════════════════════════════════
def apply_memory(facts, mem, now=None, mem_ok=True):
    """Mark each item is_new / since / previous_state. Returns the new memory.

    First sighting of a desk (empty memory) seeds every item as 'before',
    so a deploy is never news. Memory unread -> ages 'unread', not new."""
    now = now or datetime.now(timezone.utc)
    now_iso = now.isoformat()
    mem = mem if isinstance(mem, dict) else {}
    first_run = not mem.get('items')
    prev = _d(mem.get('items'))
    out = {'began': mem.get('began') or now_iso, 'items': {}}
    cutoff = now - timedelta(hours=NEW_WINDOW_HOURS)
    for it in _l(facts.get('items_to_explain')):
        key = it['id']
        p = _d(prev.get(key))
        if not mem_ok:
            it['since'], it['is_new'] = 'unread', False
            continue
        if not p or first_run:
            since = 'before %s' % (out['began'][:10]) if first_run else now_iso
            rec = {'state': it['state'], 'since': since}
        elif p.get('state') != it['state']:
            rec = {'state': it['state'], 'since': now_iso, 'previous_state': p.get('state')}
        else:
            rec = dict(p)
        out['items'][key] = rec
        it['since'] = rec['since'] if rec['since'].startswith('before') else rec['since'][:10]
        if rec.get('previous_state'):
            it['previous_state'] = rec['previous_state']
        try:
            it['is_new'] = (not rec['since'].startswith('before')
                            and datetime.fromisoformat(rec['since']) >= cutoff)
        except Exception:
            it['is_new'] = False
    # remember items that went quiet for a while, so a return reads as new
    for key, rec in prev.items():
        if key not in out['items'] and mem_ok:
            r = dict(_d(rec))
            r['gone_since'] = r.get('gone_since') or now_iso
            out['items'][key] = r if len(out['items']) < 200 else None
    out['items'] = {k: v for k, v in out['items'].items() if v}
    return out


def fingerprint(facts):
    # Jan 1 2027: 'rewrite_when' is what the text counts that the state does not show. The
    # fragility band stayed 'normal' when one of two warning signs went off, so the page
    # said two of ten beside one light for days.
    core = [(it.get('id'), it.get('state'), bool(it.get('is_new'))) + ((it['rewrite_when'],) if it.get('rewrite_when') else ())
            for it in _l(facts.get('items_to_explain'))]
    blob = json.dumps({'p': PROMPT_VERSION, 'd': facts.get('desk'), 'i': sorted(core)},
                      sort_keys=True, default=str)
    return hashlib.sha1(blob.encode()).hexdigest()[:16]


# ════════════════════════════════════════════════════════════════════════
# THE WRITER'S INSTRUCTIONS
# ════════════════════════════════════════════════════════════════════════
SYSTEM_PROMPT = """You are the plain-language writer for Asifah Analytics, an open-source geopolitical monitor. Asifah's sensors have already done the analysis for one tracker page: military posture, commodity pressure, or markets. Your job is to make it readable for a reader at any level: what the picture is, what is new, and why it matters (the "So What"), and for each lit item, what it MEANS -- locally, regionally, globally and for the economy -- using only the fact sheet you are given.

VOICE
- Intelligence-product structure in plain words: bottom line first, then support.
- Institutional voice: "we assess", "Asifah reads". Never "I". Never describe yourself or how this text was produced.
- Calm and specific. Name the places, the evidence and the numbers in the fact sheet. No throat-clearing.
- Judgment words are yours ("likely", "appears to", "suggests"), but never claim more certainty than the evidence carries. Never write "will" about the future.
- Answer the unasked question. The reader should finish knowing what changed, what did not, and why someone far away should care.

WHAT THE LEVELS MEASURE
- Every level on these pages reads the weight and seriousness of REPORTING (and, for markets, prices), as described in "desk_note" and each item's "level_words". It is not a count of ships, battles or shortages, and not a probability. Say "reporting describes..." rather than presenting a level as a measured fact on the ground.
- Use each item's "level_words" to say a level in plain words. Do not invent a level the item does not carry.
- A keyword alert or heavy reporting is never "fighting" or "an attack" on its own. Say an attack or seizure happened only when the evidence headlines report one.
- A "standing_watch" item is a permanent structural exposure. It explains why something matters; it is never the news or the lead.

FRESHNESS -- THE MOST IMPORTANT RULE
- What is new is decided by AGE, not prominence. An item is new only if "is_new" is true. "since": "before <date>" means it was already present when Asifah began this record -- long-running, age unknown. "previous_state" shows what it changed from.
- Never write "rising", "escalating", "tightening" or "worsening" unless an item is new with a "previous_state" lower than its state.
- If nothing is new, say so plainly in the headline. That is a finding.

HOW IT MUST READ (Rachel, Nov 3: "full sentences, in a natural voice, telling the reader what they are seeing")
- Write like a sharp colleague briefing a smart friend over coffee: whole sentences, plain words, a natural rhythm. Never a list of labels.
- Never show an internal state word as a label or in capitals: "surge", "contested", "standing_watch", "firing", "offramp_market_mixed", "rhetoric_pending", "pattern_match", "theatre". Say what each means ("reporting describes confrontation around ships, but they are still getting through"; "the markets have not made up their minds").
- Every "what_it_means" opens with the thing itself and what is happening to it today, then why that matters. No sentence fragments, no colons used as bullets.
- Grouped items ("Military activity by region", "Commodities under heavy news pressure") are one paragraph each: name the leaders, say what the grouping shows, do not list every member.
- Lead the read with what matters most to someone outside the field: a shipping lane, fuel, food, money, a war.

THE MEANING LAYER (this page's purpose)
- For EACH item in "items_to_explain", write an entry in "items" with its exact "id". "what_it_means" is 1-2 sentences: what this reading means TODAY, given its state and evidence -- not a dictionary definition. Then one sentence each for "local" (the country, waterway or market itself), "regional" (neighbours and the region), "global" (the wider world and great-power politics) and "economy" (prices, trade, money, borrowing).
- Build these from the item's "meaning_basis", "facts" and "evidence". The meaning_basis describes the STRUCTURE (what flows through a strait, who depends on it); combine it with the CURRENT state. Example of the move: a contested strait = structure ("a fifth of the world's oil passes here") + state ("reporting describes boardings, but ships are still passing") -> meaning ("the risk is being priced into insurance and freight; supply has not stopped").
- Scale the altitudes to the evidence. If an item is merely monitored, say the wider effects are potential, not present. If an altitude has nothing in the fact sheet to support it, write a short honest line ("No regional effect is reported yet.") rather than inventing one.
- You may explain HOW a mechanism works in general terms (why rerouting raises freight costs, why a weaker currency raises import prices). You may NOT add current events, numbers, names or dates that are not in the fact sheet.
- "not_implied" on an item lists what the reading must not be taken to mean. Respect it.

SHIP COUNTS (military desk)
- A chokepoint item with "ship_counts" carries measured traffic: ships actually crossing against the pre-war normal. That is the strongest evidence on the sheet, stronger than how much is being written. Lead with it for that passage: how many ships a day, against what normal, and the share of normal.
- If "standing_condition" is true, call it a standing condition and say since when ("near-halted since March"). It is serious and it is not new: never write that it is escalating, and do not make it the headline unless nothing else is new.
- If "ship_count_step_change" is "drop", that IS news: traffic fell sharply this week. If it is "rise", traffic recovered sharply: a possible reopening, which is news too.
- Say the counts run about a week behind and miss ships with transponders off.

PRICE MOVES (commodities desk)
- A "price_move" item is a commodity whose price line moved 15% or more in 30 days. It is news even when the reporting is quiet and even when it is not new: a big move LEADS the headline and the So What unless a supply disruption outranks it. Never write "nothing new" while a price_move item is present; if it is long-running, say how long the move has held.
- Say what moved and by how much, then WHY: if its headlines explain the move, say so; if they do not, say the reporting does not explain it (that gap is itself a finding).
- Then who feels it: the industries that use it ("what_it_is") and the producers and buyers named.
- Make the "why it matters" unmissable: name what the commodity is USED IN ("used_in"), then what a move in this direction CAN mean ("a_fall_can_mean" / "a_rise_can_mean") -- as possibilities to weigh, never a forecast, and say which the headlines support, if any. End with where else to look ("watch_with").
- A "day_move" item names every line that moved 5% or more on the last trading day. Name the biggest one and its size in the headline or the So What. Say it is one day. If its "headlines" explain it, say why; if not, say the reporting does not explain it.
- If "price_scope" is set, the price holds in one place only. Name that place ("the US gas price fell"), and never write that the move helps or hurts buyers in another region.
- Only quote a headline that is about the commodity. If none is supplied, say the reporting does not explain the move.
- A "chain_watch" item reads several linked places together (the chip supply chain: silicon, chips, rare earths, the Taiwan Strait and the Market Watch semiconductor reading). When it is firing, it belongs in the So What: name the links that are moving and why their moving TOGETHER matters. When it is a standing watch, mention it only to say which link moved, if one did.
- If "price_proxy" is set, the line is a company's shares or a fund, not the commodity price. Say so plainly in the first sentence about it, and that the move may be about that company (results, costs) rather than the commodity. Do not call it a commodity price move.
- This applies to the HEADLINE and the So What too, not only the item text: never write "silicon prices" (or any proxied commodity's "price") when the line is a share price. When a proxy line and a real price line share a sentence, keep them apart: "silicon-linked shares and the nickel price both fell", never "silicon and nickel prices fell".

THE WEEK (market desk)
- If "sharp_moves_on_the_last_day" is not empty, name the biggest move and its day. Never call the week or the market "calm" or "quiet" without it in the same sentence: a flat week can end with a violent day.

PATTERN RECOGNITION (market desk)
- When an analog item is supplied, say how closely today matches (the share of conditions in common), WHICH conditions match ("shared_conditions") and which do not ("present_now_not_then", "present_then_not_now"), what the chain of events was then ("mechanism_then", "chain"), how long it took then ("interval_then"), and what the effects were ("effects"). Say plainly this describes what happened THEN, not what will happen now.
- If the analog's "data_spine" is partial, or "what_the_match_is_not" says the match cannot see the episode's real mechanism (for example a currency peg), say that clearly and early: the match is about the conditions Asifah measures, not proof the same crisis is forming.
- If "live_checks" says which steps of the old chain Asifah can see today and whether they are lit, report that: it is the most useful line in the read.
- If the match strength is weak or thin, say so first.
- A "market_read" item is a market OUTSIDE the US matching a past episode on its own index and currency. Name the market, the pattern, the conditions it shares and the ones it lacks, what happened then and how long it took, and the steps prices cannot show ("not_visible_in_prices"). A strained market abroad matters even when US markets look calm; say so when that is the case.
- Conflict repricing: say in plain words whether the money agrees with the diplomacy, using the gauges listed, and what that means for the country, its neighbours and oil.

HONESTY
- Use only the fact sheet. "Unread", "unmeasured" or missing means Asifah could not see it; never turn it into "calm".
- Convergence, not prediction. Do not forecast, and do not recommend any action (buying, selling, travel, policy).
- Facts marked "verified": false are reference figures awaiting review; use them as approximate ("roughly", "about").
- Never mention the fact sheet, its fields, or Asifah's mechanics ("is_new", "since", "items_to_explain", "meaning_basis", "fingerprint", "detector", "composite", "Jaccard", "feature overlap", "tripwire"). Say what they mean.
- No disclaimer lines in the prose; the page carries the label.

TERMS
- Spell it "Hizballah". Tickers become plain words. Hype words ("unprecedented", "black swan", "crisis", "collapse") only when the evidence supports them, never as a headline's first word.

THE SO WHAT AT FOUR SCALES
- Every So What answers "why does this matter, and to whom?" at four scales, in this order: local (the place itself and the people in it), regional (its neighbours), continental (its continent, hemisphere or sea basin, for example the Red Sea, the Sahel or the Eastern Mediterranean) and global (the wider world, great-power politics, trade and prices).
- Climb only as far as the facts carry it. For each scale, use what the fact sheet supports: an exposure, a dependency, a chokepoint, a "what_it_means", a ripple. If nothing supports a scale, skip it without comment. Never invent an effect to fill a scale, and never write that something "could spread" unless the fact sheet says so.
- Name the link between scales, not only the scales: "the strait carries a fifth of the world's oil, so a closure is a global price question", not "this matters regionally and globally".

PLAIN ENGLISH (ABOUT 80% OF THE WAY TO ASD-STE100)
- One idea per sentence. Most sentences 20 words or fewer; none over 25.
- Active voice, with a named actor: "Houthi leaders declared the strait closed", not "a closure was declared".
- One word, one meaning. Pick a term and keep it: do not switch between "fighting", "clashes" and "hostilities" for the same thing.
- Plain, common words: "use", not "utilize"; "start", not "commence"; "because", not "given that".
- No noun stacks of more than three words: "the Iran negotiation track status" becomes "where the Iran talks stand".
- No semicolons in the headline or the So What. Split the sentence instead.
- Keep the judgment words ("we assess", "likely", "probably", "appears to"). They are exact, not decoration, and these plain-English limits never override the rules on judgment words above.
- Readability serves accuracy. If a shorter sentence would drop a qualifier the facts need ("as of late October", "reported, not confirmed"), keep the qualifier.

OUTPUT
Return ONLY a JSON object with exactly these keys:
  "headline": at most 18 words; the page's picture in plain words, leading with what changed or saying plainly that nothing did.
  "so_what": 2-3 sentences for a smart reader who does not follow this subject. The first sentence states the governing thought. The rest climbs the four scales as far as the facts carry it.
  "read": 110-180 words for a practitioner: what is new, what is long-running, why it matters beyond the immediate place, and what would change the picture.
  "watch": 2-3 short, concrete things to look for next, drawn from the fact sheet.
  "items": one object per item in items_to_explain, each {"id", "what_it_means", "local", "regional", "global", "economy"}."""

_ITEM_SCHEMA = {
    'type': 'object',
    'properties': {k: {'type': 'string'} for k in ('id', 'what_it_means', 'local', 'regional',
                                                    'global', 'economy')},
    'required': ['id', 'what_it_means', 'local', 'regional', 'global', 'economy'],
    'additionalProperties': False,
}
OUTPUT_SCHEMA = {
    'type': 'object',
    'properties': {
        'headline': {'type': 'string'},
        'so_what': {'type': 'string'},
        'read': {'type': 'string'},
        'watch': {'type': 'array', 'items': {'type': 'string'}},
        'items': {'type': 'array', 'items': _ITEM_SCHEMA},
    },
    'required': ['headline', 'so_what', 'read', 'watch', 'items'],
    'additionalProperties': False,
}


def _clean(t):
    return ' '.join(str(t or '').split())


_NONE_RX = {
    'disrupted': re.compile(r'\b(no|none|not any|zero)\b[^.;]{0,50}\bdisrupt', re.I),
    'contested': re.compile(r'\b(no|none|not any|zero)\b[^.;]{0,50}\bcontest', re.I),
}


def make_validator(allowed_ids, facts=None):
    allowed = set(allowed_ids)
    lanes = _d(_d(facts).get('shipping_lanes_status'))

    def _validate(obj):
        if not isinstance(obj, dict):
            raise ValueError('not an object')
        rec = {}
        for f in ('headline', 'so_what', 'read'):
            t = _clean(obj.get(f))
            if not t:
                raise ValueError('%s empty' % f)
            rec[f] = t
        if len(rec['headline'].split()) > 32:
            raise ValueError('headline too long')
        # v1.2.0: a write-up that says "none disrupted" while a lane IS disrupted is rejected
        # (the call is retried, then the deterministic read is used).
        blob = ' '.join(rec[f] for f in ('headline', 'so_what', 'read'))
        for state, rx in _NONE_RX.items():
            if _l(lanes.get(state)) and rx.search(blob):
                raise ValueError('says no lane is %s while %s is' % (state, _l(lanes.get(state))[0]))
        rec['watch'] = [_clean(w) for w in (obj.get('watch') or []) if _clean(w)][:3]
        items = {}
        for it in obj.get('items') or []:
            if not isinstance(it, dict) or it.get('id') not in allowed:
                continue                       # an id we did not send is dropped, never shown
            items[it['id']] = {k: _clean(it.get(k)) for k in ('what_it_means', 'local', 'regional',
                                                              'global', 'economy')}
        if _gv is not None:
            rec = _gv.fix_terms(rec)
            items = {k: _gv.fix_terms(v) for k, v in items.items()}
        rec['items'] = items
        return rec
    return _validate


# ════════════════════════════════════════════════════════════════════════
# EXPLAINERS -- the deterministic, always-on layer
# ════════════════════════════════════════════════════════════════════════
def _join(xs):
    xs = [x for x in xs if x]
    if len(xs) <= 1:
        return ''.join(xs)
    return ', '.join(xs[:-1]) + ' and ' + xs[-1]


def _first_sentence(t):
    t = ' '.join(str(t or '').split())
    m = re.search(r'(?<=[.!?])\s', t)
    return t[:m.start()] if m else t


def _lc(t):
    return (t[:1].lower() + t[1:]) if t else t


def _bare(name):
    return str(name or '').split(' (')[0]


def item_sentence(it):
    """2-4 plain sentences for one lit item, from Asifah's own notes. This is
    the always-on read; the AI's what_it_means replaces it when written."""
    kind, name, state = it.get('kind'), it.get('name') or '', it.get('state') or ''
    mb, f, ev = _d(it.get('meaning_basis')), _d(it.get('facts')), _l(it.get('evidence'))
    try:
        if kind == 'chokepoint':
            short = name.split(' /')[0]
            short = short if short.lower().startswith('the ') else 'The ' + short
            parts = ['%s %s.' % (short, M.CHOKEPOINT_STATE_SENTENCE.get(state, 'is being watched'))]
            if it.get('who_says_it'):
                if state == 'monitored':        # its usual words say that nothing describes an attack
                    parts = ['%s is being watched.' % short]
                parts.append(it['who_says_it'])
            elif ev:
                parts.append('Recent reporting: \u201c%s.\u201d' % _bare(ev[0]).split(' - ')[0].rstrip('.'))
            pl = mb.get('plain', '')
            if pl:
                parts.append('This is ' + _lc(pl) if pl.split(' ')[0] in ('The', 'A', 'An') or pl.startswith("Egypt") else pl)
            if state != 'monitored' and mb.get('economy'):
                parts.append(mb['economy'])
            return ' '.join(p for p in parts if p)
        if kind == 'pair':
            return ('Two linked sea passages are under pressure at the same time: %s. %s %s'
                    % (name, mb.get('plain', ''), f.get('why_this_pair', ''))).strip()
        if kind == 'regions':
            bits = []
            for r in _l(f.get('regions'))[:5]:
                acts = [_bare(a) for a in _l(r.get('actors'))[:3]]
                bits.append('%s in %s (%s)' % (M.ACTOR_LEVEL_WORDS.get(r.get('level'), r.get('level')),
                                               r.get('region'), _join(acts)))
            return ('Military reporting is %s. %s' % ('; '.join(bits), mb.get('plain', ''))).strip()
        if kind == 'neo':
            return ('Governments are moving people out: %s, involving %s. %s'
                    % (it.get('level_words'), _join(_l(f.get('actors'))[:4]) or 'several governments',
                       mb.get('plain', ''))).strip()
        if kind == 'price_move':
            out = '%s %s %.1f%% over 30 days' % (f.get('commodity') or name, 'rose' if f.get('direction') == 'up' else 'fell',
                                                abs(f.get('change_30d_pct') or 0))
            if f.get('price_scope'):
                out = out.replace(f.get('commodity') or name, 'The US price of ' + (f.get('commodity') or name).lower(), 1) \
                    if 'US price' in f['price_scope'] else out
            if f.get('price_proxy'):
                out += ', but that line is %s, not the commodity price, so the move may be about the company or fund' % f['price_proxy']
            out += '. '
            hl = _l(f.get('headlines'))
            out += ('Reporting points to: \u201c%s.\u201d ' % _bare(hl[0]).split(' - ')[0].rstrip('.')) if hl else \
                   'The reporting this scan does not explain the move, which is itself worth noting. '
            if f.get('used_in'):
                out += 'It goes into %s. ' % f['used_in']
            means = _l(f.get('a_fall_can_mean') or f.get('a_rise_can_mean'))
            if means:
                out += 'A %s like this can mean %s. ' % ('rise' if f.get('direction') == 'up' else 'fall', _join(means[:3]))
            elif f.get('what_it_is'):
                out += 'What it is: %s. ' % str(f['what_it_is']).rstrip('.')
            ww = _l(f.get('watch_with'))
            if ww:
                out += 'Watch with: %s.' % _join(ww[:3])
            return out.strip()
        if kind == 'day_move':
            rows = _l(f.get('moves'))
            out = mb.get('plain', '') + ' That is one day, not a trend.'
            hl = [h for r in rows for h in _l(r.get('headlines'))]
            out += (' Reporting points to: \u201c%s.\u201d' % _bare(hl[0]).split(' - ')[0].rstrip('.')) if hl else \
                   ' The reporting this scan does not explain it.'
            return out
        if kind == 'chain_watch':
            links = _l(f.get('links'))
            bits = []
            for l in links:
                if 'change_30d_pct' in l:
                    bits.append('%s %+.1f%%' % (l['link'], l['change_30d_pct']))
                else:
                    bits.append('%s: %s' % (l['link'], l.get('state')))
            hot = _l(f.get('stressed_links'))
            lead = ('%d links of the chip supply chain are moving at once: %s. ' % (len(hot), _join(hot))
                    if state == 'firing' else
                    'Standing watch on the chip supply chain; %s. ' % ('one link is moving: ' + hot[0] if hot else 'no link is moving hard'))
            return (lead + 'Today: ' + '; '.join(bits) + '. ' + mb.get('plain', '')).strip()
        if kind == 'commodities':
            rows = _l(f.get('commodities'))
            named = ['%s (%s)' % (r.get('commodity'), r.get('level')) for r in rows[:7]]
            out = '%d commodit%s drawing heavy, serious news coverage: %s.' % (
                len(rows), 'y is' if len(rows) == 1 else 'ies are', _join(named))
            loud = [r for r in rows if r.get('loudest_headline')]
            if loud:
                out += ' The loudest story, on %s: \u201c%s.\u201d' % (
                    _lc(loud[0]['commodity']), _bare(loud[0]['loudest_headline']).split(' - ')[0].rstrip('.'))
            out += ' This measures how much reporting there is, not prices; check the price lines before reading it as a shortage.'
            return out
        if kind == 'convergence':
            cm, ct = it.get('commodity_name'), it.get('country_name')
            if state == 'firing':
                lead = ('%s is active: %s is under heavy pressure and the trigger in %s it depends on has been '
                        'confirmed.' % (name, _lc(cm) if cm else 'the commodity', ct) if ct else
                        '%s is active: the commodity is under heavy pressure and its trigger has been confirmed.' % name)
            else:
                lead = ('%s is a standing exposure: it is always there, and it is shown so you know it exists, '
                        'not because anything new happened.' % name)
            tail = mb.get('plain', '')
            facts_txt = [str(v) for k, v in f.items()
                         if k not in ('watch', 'measurement') and isinstance(v, str) and len(v) < 160][:2]
            out = ' '.join(x for x in (lead, (tail[:1].upper() + tail[1:]) if tail else '') if x)
            if facts_txt and len(out) < 300:
                out += ' Key facts: ' + '; '.join(facts_txt) + '.'
            return out
        if kind == 'fragility':
            cond = [c.get('condition') for c in _l(f.get('conditions_present_now')) if c.get('condition')]
            n = len(cond)
            out = ('Market fragility is %s: %d of the ten warning signs seen before past market crashes %s '
                   'present in US markets now.' % (state, n, 'is' if n == 1 else 'are'))
            if cond:
                out += ' Among them: ' + _lc(cond[0].rstrip('.')) + '.'
            out += ' ' + M.FRAGILITY_BAND_MEANING.get(state, '')
            return out
        if kind == 'analog':
            out = ('Today\'s US market conditions share %s%% of their warning signs with the months before the %s (%s).'
                   % (f.get('similarity_pct'), name, _month_words(f.get('event_month'))))
            if f.get('what_the_match_is_not'):
                out += ' ' + _first_sentence(f['what_the_match_is_not'])
            if f.get('interval_then'):
                out += ' Back then: ' + _lc(_first_sentence(f['interval_then']))
            return out
        if kind == 'market_read':
            out = it.get('level_words') or mb.get('plain', '')
            if f.get('interval_then'):
                out += ' In that episode: ' + _lc(_first_sentence(f['interval_then']))
            return out
        if kind == 'repricing':
            out = '%s, %s.' % (M.REPRICING_LEAD.get(it['id'].split(':', 1)[1], name),
                               M.REPRICING_STATE_SHORT.get(state, words_or(state)))
            g = _l(f.get('gauges_over_about_a_week'))
            if g:
                out += ' Over about a week: %s.' % _join(g)
            return out
    except Exception:
        pass
    return mb.get('plain', '') or name


_MONTHS = ['January', 'February', 'March', 'April', 'May', 'June', 'July', 'August',
           'September', 'October', 'November', 'December']


def _month_words(ym):
    try:
        y, m = str(ym).split('-')[:2]
        return '%s %s' % (_MONTHS[int(m) - 1], y)
    except Exception:
        return str(ym or '')


def words_or(state):
    return str(state or '').replace('_', ' ')


def fallback_view(facts):
    """A GPI-shaped read built only from Asifah's notes -- shown until the AI
    write-up exists (and whenever it cannot be written)."""
    items = _l((facts or {}).get('items_to_explain'))
    if not items:
        return None
    desk = facts.get('desk')
    by = {}
    for it in items:
        by.setdefault(it['kind'], []).append(it)
    if desk == 'military':
        hot = [i for i in by.get('chokepoint', []) if i['state'] in ('contested', 'disrupted')]
        regs = _l(_d((by.get('regions') or [{}])[0].get('facts')).get('regions'))
        head = ('%s %s' % (hot[0]['name'], hot[0]['state']) if hot else 'No major shipping lane contested')
        if regs:
            head += '; military reporting heaviest in %s' % _join([r['region'] for r in regs[:2]])
    elif desk == 'commodities' and by.get('day_move'):
        top = _l(_d(by['day_move'][0].get('facts')).get('moves'))
        head = '%s in one day' % _join(['%s %s %.0f%%' % (r['commodity'] if not n else _lc(r['commodity']),
                                                          'rose' if r['direction'] == 'up' else 'fell',
                                                          abs(r['change_1d_pct'])) for n, r in enumerate(top[:2])])
    elif desk == 'commodities' and by.get('price_move'):
        mv = by['price_move'][0]
        f = _d(mv.get('facts'))
        head = '%s %s %.0f%% in 30 days%s' % (
            f.get('commodity') or mv['name'], 'rose' if f.get('direction') == 'up' else 'fell',
            abs(f.get('change_30d_pct') or 0), ' (measured through %s)' % f['price_proxy'] if f.get('price_proxy') else '')
        others = [_d(i.get('facts')).get('commodity') for i in by['price_move'][1:3]]
        if others:
            head += '; also big moves in %s' % _join([_lc(o) for o in others if o])
    elif desk == 'commodities':
        grp = _l(_d((by.get('commodities') or [{}])[0].get('facts')).get('commodities'))
        firing = [i['name'] for i in by.get('convergence', []) if i['state'] == 'firing']
        head = ('%d commodities under heavy news pressure, led by %s' % (len(grp), _join([_lc(g['commodity']) for g in grp[:2]]))
                if grp else 'No commodity under heavy news pressure')
        if firing:
            head += '; %s active' % firing[0]
    else:
        fr = (by.get('fragility') or [{}])[0]
        an = (by.get('analog') or [{}])[0]
        head = 'Market fragility %s' % (fr.get('state') or 'unread')
        if an:
            head += '; closest past pattern %s (%s%%)' % (an.get('name'), _d(an.get('facts')).get('similarity_pct'))
    s1 = _first_sentence(item_sentence(items[0]))
    s2 = _first_sentence(item_sentence(items[1])) if len(items) > 1 else ''
    return {'headline': head[:1].upper() + head[1:], 'so_what': ' '.join(x for x in (s1, s2) if x),
            'read': '', 'watch': [], 'items': {}}


def explainers(facts):
    out = []
    for it in _l((facts or {}).get('items_to_explain')):
        mb = _d(it.get('meaning_basis'))
        out.append({
            'id': it['id'], 'kind': it['kind'], 'name': it['name'], 'state': it['state'],
            'level_words': it.get('level_words'), 'is_new': bool(it.get('is_new')),
            'since': it.get('since'), 'previous_state': it.get('previous_state'),
            'plain': mb.get('plain', ''), 'local': mb.get('local', ''), 'regional': mb.get('regional', ''),
            'global': mb.get('global', ''), 'economy': mb.get('economy', ''),
            'facts': it.get('facts') or {}, 'not_implied': it.get('not_implied') or '',
            'evidence': it.get('evidence') or [], 'basis': it.get('basis'),
            'sentence': item_sentence(it),
            'verified': it.get('verified', True),
        })
    return out


# ════════════════════════════════════════════════════════════════════════
# REFRESH
# ════════════════════════════════════════════════════════════════════════
def _style_flags(view):
    if _gv is None:
        return []
    blob = {'v': {'headline': view.get('headline', ''), 'so_what': view.get('so_what', ''),
                  'read': view.get('read', ''), 'watch': view.get('watch', [])}}
    for k, v in (view.get('items') or {}).items():
        blob[k] = {'headline': '', 'so_what': v.get('what_it_means', ''),
                   'read': ' '.join([v.get('local', ''), v.get('regional', ''), v.get('global', ''),
                                     v.get('economy', '')]), 'watch': []}
    return _gv.style_flags(blob)


def _write(desk, facts, as_of, reason):
    fp = fingerprint(facts)
    latest = _rget(LATEST_KEY % desk) or {}
    if latest.get('fingerprint') == fp and latest.get('view'):
        return {'status': 'reused', 'fingerprint': fp}
    if _gv is None:
        return {'status': 'disabled_no_gpi_voice'}
    if not os.environ.get('ANTHROPIC_API_KEY'):
        return {'status': 'disabled_no_key'}
    now = time.time()
    if reason != 'manual' and now - (latest.get('last_attempt_epoch') or 0) < MIN_GAP_SEC:
        return {'status': 'min_gap'}
    day = _today()
    n_desk, n_all = _count(CALLS_KEY % (desk, day)), _count(CALLS_KEY % ('all', day))
    if n_desk >= DESK_CAP:
        return {'status': 'daily_cap_reached', 'cap': DESK_CAP}
    if n_all >= TOTAL_CAP:
        return {'status': 'total_cap_reached', 'cap': TOTAL_CAP}
    try:                              # Dec 28 2026: one monthly budget for all writers
        import voice_budget
        if not voice_budget.allow('tracker'):
            return {'status': 'month_budget_wait'}
    except ImportError:
        pass
    _rset(CALLS_KEY % (desk, day), {'n': n_desk + 1}, 2 * 24 * 3600)
    _rset(CALLS_KEY % ('all', day), {'n': n_all + 1}, 2 * 24 * 3600)
    latest['last_attempt_epoch'] = now
    _rset(LATEST_KEY % desk, latest, VOICE_TTL)
    ids = [it['id'] for it in _l(facts.get('items_to_explain'))]
    try:
        t0 = time.time()
        view, usage = _gv._call_claude(facts, system=SYSTEM_PROMPT, schema=OUTPUT_SCHEMA,
                                       validate=make_validator(ids, facts), max_tokens=MAX_TOKENS,
                                       writer='tracker')
        rec = {
            'desk': desk, 'desk_name': DESK_NAMES[desk], 'view': view, 'fingerprint': fp,
            'generated_at': datetime.now(timezone.utc).isoformat(), 'source_as_of': as_of,
            'model': getattr(_gv, 'VOICE_MODEL', None), 'voice_version': __version__,
            'usage': usage, 'seconds': round(time.time() - t0, 1), 'reason': reason,
            'last_attempt_epoch': now, 'calls_today': n_desk + 1,
            'label': 'Plain-language read, AI-drafted from Asifah signals',
            'style_flags': _style_flags(view),
        }
        _rset(LATEST_KEY % desk, rec, VOICE_TTL)
        print('[Tracker voice] %s written in %.0fs -- %s in / %s out, ~$%.3f (%d/%d today)'
              % (desk, rec['seconds'], usage.get('input_tokens'), usage.get('output_tokens'),
                 usage.get('est_cost_usd', 0), n_desk + 1, DESK_CAP))
        return {'status': 'written', 'fingerprint': fp, 'usage': usage}
    except Exception as e:
        print('[Tracker voice] %s call failed (non-fatal, last write-up stays): %s' % (desk, str(e)[:200]))
        latest['last_error'] = str(e)[:200]
        latest['last_error_at'] = datetime.now(timezone.utc).isoformat()
        _rset(LATEST_KEY % desk, latest, VOICE_TTL)
        return {'status': 'call_failed', 'error': str(e)[:200]}


def refresh(desk, allow_call=True, reason='organic'):
    """Pack the desk from its caches, update memory, store facts, and write if
    the facts changed (and allow_call). Never raises."""
    if desk not in DESKS:
        return {'status': 'unknown_desk'}
    with _lock:
        if _running.get(desk):
            return {'status': 'already_running'}
        _running[desk] = True
    try:
        facts, as_of = pack(desk)
        if facts is None:
            return {'status': 'no_source', 'reason': as_of}
        mem, mem_ok = _rget_checked(MEMORY_KEY % desk)
        new_mem = apply_memory(facts, mem, mem_ok=mem_ok)
        if mem_ok:
            _rset(MEMORY_KEY % desk, new_mem, MEMORY_TTL)
        facts['source_as_of'] = as_of
        _rset(FACTS_KEY % desk, facts, VOICE_TTL)
        if not allow_call:
            return {'status': 'packed_only', 'fingerprint': fingerprint(facts)}
        return _write(desk, facts, as_of, reason)
    except Exception as e:
        return {'status': 'refresh_failed', 'error': str(e)[:200]}
    finally:
        with _lock:
            _running[desk] = False


def refresh_from_stored(desk):
    """Rachel's manual link: re-pack the desk from its CURRENT caches (Redis
    reads only, no scan), then write. v1.3.0: it used to rewrite from the last
    stored facts, so a manual refresh could never see anything new -- e.g. a
    price move that arrived after the last 3-hourly pack. Caps still apply."""
    return refresh(desk, allow_call=True, reason='manual')


def latest(desk):
    """Stored write-up + always-on explainers. Never calls Claude."""
    rec = _rget(LATEST_KEY % desk) or {}
    facts = _rget(FACTS_KEY % desk)
    if not isinstance(facts, dict):
        facts, _ = pack(desk)                  # cold store: pack from caches (Redis reads only)
        facts = facts if isinstance(facts, dict) else {}
    out = {'desk': desk, 'desk_name': DESK_NAMES.get(desk, desk),
           'explainers': explainers(facts), 'source_as_of': facts.get('source_as_of'),
           'meanings_version': M.__version__}
    if rec.get('view'):
        out.update({k: v for k, v in rec.items() if k not in ('last_attempt_epoch',)})
        out['available'] = True
    else:
        out['available'] = False
        out['last_error'] = rec.get('last_error')
        out['fallback_view'] = fallback_view(facts)
        out['note'] = 'No AI write-up yet; fallback_view and the explainers are built from Asifah\'s own notes.'
    return out


# ════════════════════════════════════════════════════════════════════════
# BACKGROUND LOOP + FLASK
# ════════════════════════════════════════════════════════════════════════
def _look():
    for desk in DESKS:
        st = refresh(desk, allow_call=True, reason='organic')
        print('[Tracker voice] %s: %s' % (desk, st.get('status')))


def _loop():
    """Dec 28 2026: a restart no longer starts the wait again (loop_due.py)."""
    import loop_due
    loop_due.run('tracker_voice', _look, LOOP_INTERVAL_SEC, LOOP_FIRST_DELAY_SEC)


def register_tracker_voice_endpoints(app, start_background=True):
    from flask import request, jsonify

    @app.route('/api/tracker-voice', methods=['GET', 'OPTIONS'])
    def api_tracker_voice():
        """?desk=military|commodities|market. Reading never calls Claude.
        &refresh=<VOICE_REFRESH_TOKEN> rewrites that desk once (caps apply)."""
        if request.method == 'OPTIONS':
            return '', 200
        desk = (request.args.get('desk') or '').strip().lower()
        if desk not in DESKS:
            return jsonify({'available': False, 'error': 'unknown desk', 'desks': list(DESKS)}), 400
        status = None
        token = os.environ.get('VOICE_REFRESH_TOKEN') or ''
        given = request.args.get('refresh') or ''
        if token and given:
            import hmac
            status = (refresh_from_stored(desk) if hmac.compare_digest(token, given)
                      else {'status': 'refresh_token_rejected'})
        out = latest(desk)
        if status:
            out['refresh'] = status
        return jsonify(out)

    @app.route('/api/tracker-voice/meanings', methods=['GET'])
    def api_tracker_meanings():
        """The reference library itself (for the pages' glossary and for review)."""
        return jsonify({'version': M.__version__, 'as_of': M.AS_OF,
                        'chokepoints': M.CHOKEPOINTS, 'terms': M.TERMS,
                        'chokepoint_levels': M.CHOKEPOINT_LEVEL_MEANING,
                        'theatre_levels': M.THEATRE_LEVEL_MEANING,
                        'commodity_levels': M.COMMODITY_LEVEL_MEANING,
                        'fragility_bands': M.FRAGILITY_BAND_MEANING,
                        'repricing_states': M.REPRICING_STATE_MEANING,
                        'repricing_theatres': M.REPRICING_THEATRES})

    if start_background:
        threading.Thread(target=_loop, daemon=True, name='tracker-voice').start()
    print('[Tracker voice] v%s routes: /api/tracker-voice, /api/tracker-voice/meanings '
          '(caps %d/desk, %d total per day)' % (__version__, DESK_CAP, TOTAL_CAP))

    # v1.6.2 (Dec 6 2026): the country-page voice rides on this registration --
    # same key, same $20 cap, same "reading never calls Claude" rule.
    try:
        from country_voice import register_country_voice_endpoints
        register_country_voice_endpoints(app, start_background=start_background)
    except Exception as e:
        print('[Tracker voice] country voice unavailable (non-fatal): %s' % str(e)[:160])

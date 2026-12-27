"""
supply_chains.py -- Asifah Analytics -- Middle East backend only
v1.2.0 -- 27 December 2026.   1.2.0: wider searches for South Africa and Morocco.
                               1.1.0: South Africa.

ONE QUESTION FOR EACH CHAIN: is the news reporting that this country's exports
are cut or blocked right now, and who else feels it?

  GET /api/butterfly/chains                    every chain
  GET /api/butterfly/chains?country=nigeria    one country's chain

EIGHT CHAINS: Australia, South Korea, Brazil, Nigeria, Colombia, Congo (cobalt),
South Africa (platinum, chrome, manganese) and Morocco (phosphate). Each names a few goods that move prices or factories in
other countries. A good that only matters at home is not here.

THREE ANSWERS FOR EACH GOOD
  cut       two outlets this week report trade, a mine, a port, a pipeline or a
            plant stopped, hit, or put under a new limit
  warning   two outlets this week report such a step threatened, planned or feared
  quiet     we read the news and found neither
A chain with no story read is "unread", never "quiet".

WHAT COUNTS
  One part of one headline must name the place, the good and the event.
  Exports that resume, bans that are lifted, share prices, old stories, opinion and social
  posts do not count. One wire story printed by six outlets is one report.

IT NEVER MOVES A LEVEL, and it feeds no score. It reads the news the commodity
scan already has, plus one free news search for each chain.

COPYRIGHT (c) 2025-2026 Asifah Analytics. All rights reserved.
"""

import re
import time
from datetime import datetime, timedelta, timezone
from urllib.parse import quote_plus

import confirmed_act as _act
import hormuz_signal as _hs
import leader_voices as _lv

__version__ = '1.2.0'

KEY = 'butterfly:chains:v1'
TTL = 3 * 86400
WINDOW_DAYS = 7
OUTLETS = 2
KEEP_OLD_H = 48          # a search that fails once keeps the last answer this long

_EVENT = '(halt OR ban OR shutdown OR attack OR strike OR "force majeure" OR curbs OR closure OR disruption)'
# A chain can add its own event words with 'also'. Google may ignore words past the
# 32nd in one search, so tests/test_butterfly_chains.py holds every search under that.

CHAINS = [
    {'id': 'australia', 'name': 'Australia', 'page': '/rhetoric-australia.html',
     'place': r"australian?s?|pilbara|port hedland|queensland|gladstone|bowen basin|fortescue|lynas|gorgon|ichthys|wheatstone lng",
     'search': 'Australia ("iron ore" OR LNG OR "coking coal" OR lithium OR "rare earth")',
     'goods': [
         ('iron_ore', 'Iron ore', r"iron ore|port hedland|pilbara|fortescue", "Australia is the world's largest iron ore exporter. China's steel mills buy most of it."),
         ('gas', 'Shipped gas (LNG)', r"lng|natural gas|gas exports?|gorgon|ichthys", 'Australia is one of the three largest exporters of shipped gas. Japan, China and South Korea buy most of it.'),
         ('coal', 'Coal for steel', r"coking coal|met(?:allurgical)? coal|coal", 'Australia is the largest exporter of the coal that steel mills use. India, Japan and South Korea depend on it.'),
         ('lithium', 'Lithium', r"lithium|spodumene", 'Australia mines more lithium than any other country. Most of it goes to China to be made into battery material.'),
         ('rare_earths', 'Rare earths', r"rare[- ]earths?|lynas", 'Lynas in Australia is the largest rare earths producer outside China. Japan and the United States count on it when China limits its own exports.')]},
    {'id': 'south_korea', 'name': 'South Korea', 'page': '/rhetoric-south_korea.html',
     'place': r"south korean?s?|s\.? korean?s?|korean?|seoul|samsung|sk hynix",
     'search': '(Samsung OR "SK Hynix" OR "South Korea") (chip OR semiconductor OR memory)',
     'goods': [
         ('chips', 'Memory chips', r"(?:micro)?chip(?:s|makers?|making)?|semiconductors?|memory|dram|hbm|fabs?|samsung electronics|sk hynix", "Samsung and SK Hynix make most of the world's memory chips. Phone, computer, car and AI server makers everywhere buy them.")]},
    {'id': 'brazil', 'name': 'Brazil', 'page': '/rhetoric-brazil.html',
     'place': r"brazil(?:ian)?s?|port of santos|paranagu[aá]|vale(?:'s|’s)?|mato grosso|minas gerais",
     'search': 'Brazil (soybean OR "iron ore" OR coffee OR "rare earth")',
     'goods': [
         ('soybeans', 'Soybeans', r"soy(?:beans?)?|soya", 'Brazil is the largest soybean exporter. China buys most of them, mainly to feed animals.'),
         ('iron_ore', 'Iron ore', r"iron ore|vale(?:'s|’s)?", "Brazil is the second-largest iron ore exporter. China's steel mills are the main buyers."),
         ('coffee', 'Coffee', r"coffee|arabica", 'Brazil grows more coffee than any other country. A lost harvest or a new tariff there changes the price in shops worldwide.'),
         ('rare_earths', 'Rare earths', r"rare[- ]earths?", 'Brazil holds one of the largest known rare earth reserves. The United States wants it as a supplier outside China.')]},
    {'id': 'nigeria', 'name': 'Nigeria', 'page': '/rhetoric-nigeria.html',
     'place': r"nigerian?s?|niger delta|bonny|forcados|qua iboe|trans[- ]niger|nnpc|nlng|bayelsa|rivers state",
     'search': 'Nigeria (oil OR crude OR pipeline OR LNG)',
     'goods': [
         ('oil', 'Oil', r"oil|crude|bonny light|pipelines?|forcados|qua iboe", "Nigeria is Africa's largest oil producer. Refineries in Europe and India buy much of its crude, and oil brings Nigeria most of its foreign income."),
         ('gas', 'Shipped gas (LNG)', r"lng|nlng|gas (?:exports?|plant|pipeline|supply)", "Nigeria is Africa's largest exporter of shipped gas. Buyers in Europe and Asia compete for it when other supply is short.")]},
    {'id': 'colombia', 'name': 'Colombia', 'page': '/rhetoric-colombia.html',
     'place': r"colombian?s?|ca[nñ]o lim[oó]n|cove[nñ]as|cerrej[oó]n|ecopetrol|cenit|arauca|catatumbo",
     'search': 'Colombia (coal OR oil OR pipeline OR coffee)',
     'goods': [
         ('oil', 'Oil', r"oil|crude|pipelines?|ecopetrol|ca[nñ]o lim[oó]n", "Oil is Colombia's largest export, and the United States is a main buyer. Attacks on pipelines also take money from the state while it fights armed groups."),
         ('coal', 'Coal', r"coal|cerrej[oó]n|drummond", 'Colombia ships coal to power stations and steel mills in Europe, Turkey and Asia.'),
         ('coffee', 'Coffee', r"coffee", 'Colombia is one of the three largest coffee growers. The United States is its largest buyer.')]},
    {'id': 'drc', 'name': 'DR Congo', 'page': '/rhetoric-drc.html',
     'place': r"congo(?:'s|’s|lese)?|drc(?:'s|’s)?|kolwezi|katanga|lualaba",
     'search': 'Congo cobalt',
     'goods': [
         ('cobalt', 'Cobalt', r"cobalt", "DR Congo mines most of the world's cobalt. China refines most of it for the batteries in phones and electric cars.")]},
    {'id': 'south_africa', 'name': 'South Africa', 'page': '/rhetoric-south_africa.html',
     'place': r"(?:south|s\.?) african?s?(?:'s|’s)?|transnet|eskom|richards bay|saldanha|rustenburg|marikana|bushveld|sibanye(?:-stillwater)?|impala platinum|implats|valterra|northam|zondereinde|booysendal|samancor|merafe|hotazel|kalahari manganese|"
              r"sa(?:'s|’s)? (?:smelters?|miners?|mines|platinum|pgms?|(?:ferro)?chrome|manganese)",
     'search': '("South Africa" OR Transnet OR Eskom OR Sibanye OR Implats OR Northam OR Valterra OR Samancor) (platinum OR PGM OR chrome OR ferrochrome OR manganese OR Implats OR Valterra OR Samancor OR Rustenburg)',
     'also': 'suspends OR shuts OR derailment',
     'goods': [
         ('platinum', 'Platinum', r"platinum|palladium|pgms?|implats|impala platinum|valterra|marikana|zondereinde|booysendal", 'South Africa mines most of the world\'s platinum. Car makers everywhere use it to clean exhaust gas.'),
         ('chrome', 'Chrome', r"(?:ferro)?chrome|chromite|chromium|samancor|merafe", 'South Africa mines more chrome than any other country. China buys most of it to make stainless steel.'),
         ('manganese', 'Manganese', r"manganese|hotazel", 'South Africa mines more manganese than any other country. Steel mills cannot work without it, and China buys most of it.')]},
    {'id': 'morocco', 'name': 'Morocco', 'page': None,
     'place': r"morocc(?:o|an)s?(?:'s|’s)?|ocp(?:'s|’s)?|jorf lasfar|khouribga|phosboucraa",
     'not': r"ecuador(?:ean|ian)?s?|crude|oil|open compute|openshift",      # Ecuador's oil pipeline is also called OCP
     'search': '(Morocco OR "OCP Group" OR "Jorf Lasfar") (phosphate OR fertilizer OR fertiliser OR OCP)',
     'also': 'suspends OR shuts OR cuts OR shortage',
     'goods': [
         ('phosphate', 'Phosphate', r"phosphates?|phosphoric|fertili[sz]ers?|(?:map|dap|tsp) exports?|ocp(?:'s|’s)?|phosboucraa", "Morocco holds most of the world's known phosphate rock. Farmers in Brazil, India and Africa need the fertilizer made from it.")]},
]
for _c in CHAINS:
    _c['rx'] = re.compile(r"(?<![\w-])(?:%s)(?![\w-])" % _c['place'], re.I)
    _c['not_rx'] = re.compile(r"\b(?:%s)\b" % _c['not'], re.I) if _c.get('not') else None
    _c['goods_rx'] = {g[0]: re.compile(r"(?<![\w-])(?:%s)(?![\w-])" % g[2], re.I) for g in _c['goods']}

# ── What happened ───────────────────────────────────────────────────────
_FLOW = r"(?:exports?|exporting|shipments?|shipping|production|output|loadings?|mining|flows?|pumping|operations?|suppl(?:y|ies)|deliveries|harvest(?:ing)?|crop|imports?|purchases?|buying)"
_SITE = r"(?:pipelines?|terminals?|ports?|mines?|railways?|railroads?|rail lines?|plants?|fabs?|factor(?:y|ies)|platforms?|fields?|oilfields?|facilit(?:y|ies)|wells?|smelters?|furnaces?|shafts?|complex|loading berths?|flow ?stations?)"
_W = r"(?:[\w'’.$%&-]+\s+)"
_EVENTS = [re.compile(r"(?<![\w-])%s" % x, re.I) for x in (
    # halts cobalt exports / shuts two iron ore ports / blocks coal railway
    r"(?:halt(?:s|ed|ing)?|suspend(?:s|ed|ing)?|stop(?:s|ped|ping)?|bans?|banned|banning|block(?:s|ed|ing)?|fre?ez(?:es?|ing)|froze|curb(?:s|ed|ing)?|limit(?:s|ed|ing)?|restrict(?:s|ed|ing)?|cut(?:s|ting)?|slash(?:es|ed)?|cuts? off|disrupt(?:s|ed|ing)?|cripple[sd]?|paraly[sz]e[sd]?|"
    r"knock(?:s|ed) out|shut(?:s|ting)?(?: down| in)?|close[sd]?|closing|threatens?)\s+%s{0,4}?(?:%s|%s)\b" % (_W, _FLOW, _SITE),
    # exports halted / output hit / port shut / pipeline attacked / plant on fire
    r"(?:%s|%s)\s+%s{0,2}?(?:halted|suspended|stopped|banned|blocked|frozen|curbed|restricted|disrupted|crippled|paraly[sz]ed|shut|closed|offline|on hold|at a standstill|hit|attacked|bombed|blown up|targeted|sabotaged|damaged|vandali[sz]ed|breached|ablaze|on fire|explodes?|ruptures?|ruptured|leaks?|leaking)\b(?!\s+(?:an? )?(?:records?|new|highs?|all-time|\w+-(?:year|month|week)|peaks?|targets?|[$€£\d]))" % (_FLOW, _SITE, _W),
    # export ban / shipment freeze / port closure / supply disruption / export quotas
    r"(?:exports?|shipments?|mining|production|output|supply|port|pipeline|mine|shaft|smelter|plant|rail|trade)\s+(?:bans?|halts?|curbs?|limits?|controls?|restrictions?|suspensions?|freeze|hold|stoppages?|outages?|shutdowns?|closures?|disruptions?|cuts?|quotas?|blockades?|attacks?|blasts?|explosions?|fires?|leaks?|sabotage|bombings?)\b",
    # hold on exports / limits on rare earth exports
    r"(?:ban|halt|curbs?|limits?|restrictions?|hold|freeze|quotas?|attacks?|assault|bombings?|strikes?) (?:on|against|at)\s+%s{0,5}?(?:%s|%s)\b" % (_W, _FLOW, _SITE),
    # attackers bomb pipeline / blast at oil terminal / fire hits chip plant
    r"(?:attack(?:s|ed)?|bomb(?:s|ed|ing)?|blows? up|blew up|blast(?:s|ed)?|explosions?|sabotage[sd]?|target(?:s|ed)|fires?|rupture|leak|spill|damag(?:es|ed)|vandali[sz]e[sd]?|hits?|closures?|shutdown|outage|blockade|collapse)\s+%s{0,6}?%s\b" % (_W, _SITE),
    r"force majeure\b",
    r"(?:coal|ore|oil|freight) trains?\s+%s{0,2}?derail(?:s|ed)?\b" % _W,
    # workers strike / union walks out / strike enters third day
    r"(?:workers?|unions?|miners?|truckers?|drivers?|dock ?workers?|dockers|staff|employees|pengassan|nupeng)(?:'s|’s|')?\s+%s{0,4}?(?:strikes?|on strike|striking|walk(?:s|ed)? (?:out|off)|walkouts?|down tools)\b(?!\s+(?:a |an |new |tentative )?(?:deal|agreement|gold))" % _W,
    r"(?:strikes?|walkouts?)\s+(?:enters?|begins?|starts?|started|began|continues?|hits?|by|at|over|spreads?|disrupts?|halts?|drags)\b",
    # drought cuts coffee crop is the first rule. frost hits coffee / cyclone shuts ... / floods damage soy
    r"(?:cyclones?|storms?|floods?|flooding|drought|frosts?|hail|heatwave|heavy rains?)\s+(?:hits?|batters?|damag(?:es?|ed)|destroy(?:s|ed)?|ruins?|wipes? out|ravages?|shuts?|cuts?|halts?)\b",
    # US slaps 50% tariff on Brazilian coffee / tariffs take effect
    r"(?:impos(?:es|ed)|slaps?|slapped|hikes?|raises?|raised|hits?)\s+%s{0,8}?(?:tariffs?|dut(?:y|ies)|sanctions)\b" % _W,
    r"(?:tariffs?|dut(?:y|ies)|sanctions|quotas?|ban)\s+(?:on\s+%s{1,5})?(?:takes?|took|in|enters?|kicks?)\s+(?:effect|force|in)\b" % _W,
)]
# It has not happened yet.
_AHEAD = re.compile(r"\b(?:weigh(?:s|ed|ing)?|consider(?:s|ed|ing)?|mull(?:s|ed|ing)?|threat(?:s|ens?|ened|ening)?|warn(?:s|ed|ing)?|vow(?:s|ed)?|plan(?:s|ned|ning)?|could|may|might|would|will|"
                    r"set to|poised|brac(?:e|es|ed|ing)|risks?|at risk|fear(?:s|ed)?|loom(?:s|ing)?|looming|notice|ballot|votes?|vote (?:to|for|on)|propos(?:es|ed|al)|stud(?:y|ies|ying)|prepar(?:es|ed|ing)|to (?:halt|ban|curb|suspend|strike|restrict|limit|stop|shut|cut|close)|if|unless|possible|potential|eyes|clouds?)\b", re.I)
# It is over, it did not work, or somebody says it did not happen.
_OVER = re.compile(r"\b(?:lift(?:s|ed|ing)?(?! prices)|eas(?:e|es|ed|ing)|end(?:s|ed|ing)|resum\w+|reopen\w*|restor\w+|restart\w*|avert\w*|avoid\w*|called off|calls off|scraps?|den(?:y|ies|ied)|foil\w*|thwart\w*|prevent\w*|no|not|never|without|unaffected|unhurt|"
                   r"repair\w*|recover\w*|back (?:online|on)|normal|agree\w*|deal|ceasefire|exempt\w*|waiv\w*|carve[- ]?outs?|reviv\w*|(?:suspend\w*|cuts?|slash\w*|drops?|remov\w*|halts?|paus\w*) (?:(?!on|over|exports?|shipments?|as|after)[\w%-]+ ){0,2}(?:tariffs?|dut(?:y|ies))|rebounds?|record|surges? to|crackdown on|illegal|bunkering|thie(?:f|ves)|theft|artisanal|petrol|filling station|dangote|opec|probe[sd]?|investigat\w*|arrest(?:s|ed)|espionage|secrets?|"
                   r"(?:production|output|supply|crop) (?:guidance|targets?|forecasts?|estimates?|goals?))\b", re.I)
_MONEY = re.compile(r"\b(?:shares|stocks?|kospi|asx|bovespa|investors?|tumbles?|earnings|profits?|outlook|forecast|analysts?|etf|market size|cagr|results(?! in)|revenues?|dividends?|half[- ]year|interim|quarterly|production report|research report)\b", re.I)
_OLD = re.compile(r"\b(?:anniversary|years? ago|months? ago|(?:last|previous) (?:month|year|spring|summer|autumn|fall|winter)|earlier this year|(?:months?|years?) (?:after|since|on)|timeline|history|explainer|explained|how|why|what|who|recap|lawsuit|trial|sentenc\w*|19\d\d|20[01]\d|202[0-5])\b", re.I)
_FINE = re.compile(r"\b(?:exports?|shipments?|output|production|supply|operations) (?:is |are |was |were |remain(?:s|ed)? )?(?:unaffected|not affected|uninterrupted|continue[sd]?|normal)\b", re.I)
_NORTH = re.compile(r"\b(?:north korean?|dprk|pyongyang|british columbia|congo[- ]brazzaville|republic of congo)\b", re.I)


def names(chain, title):
    """Does the headline speak of this country, and not of something with the same name?"""
    return bool(chain['rx'].search(title)) and not (chain['not_rx'] and chain['not_rx'].search(title))


def read_title(chain, title, at=None):
    """{good: 'cut' | 'warning'} for the goods this headline speaks of."""
    if not names(chain, title) or _lv._SKIP.search(title) or _OLD.search(title) or _NORTH.search(title) or _FINE.search(title):
        return {}
    if at and _hs._old_month(title, at):
        return {}
    out = {}
    for part in _hs._PART.split(title):
        # One part of the headline must hold all three: the place, the good, the event.
        # "China halts rare earth exports, Lynas soars" is China's news, not Australia's.
        if not chain['rx'].search(part) or _OVER.search(part) or _MONEY.search(part) or not any(rx.search(part) for rx in _EVENTS):
            continue
        kind = 'warning' if _AHEAD.search(part) else 'cut'
        for g, rx in chain['goods_rx'].items():
            if rx.search(part) and out.get(g) != 'cut':
                out[g] = kind
    return out


def read(chain, articles, now=None):
    """One chain's answer from a list of articles."""
    now = now or datetime.now(timezone.utc)
    seen, rows = 0, []
    for a in articles or []:
        try:
            at = _lv.when(a)
            if at is None or not timedelta(hours=-3) <= now - at <= timedelta(days=WINDOW_DAYS):
                continue
            title, _ = _lv.headline(a)
            outlet = _act._publisher(a)
            title = re.sub(r"\s+[-–|]\s+%s\s*$" % re.escape(outlet or '\0'), '', title)
            if not names(chain, title):
                continue
            url = str(a.get('url') or a.get('link') or '')
            if not outlet or _act._SOCIAL.search(outlet) or outlet.startswith('@') or 't.me/' in url or 'reddit.com' in url or a.get('feed_type') == 'reddit':
                continue
            seen += 1
            for good, kind in read_title(chain, title, at).items():
                rows.append({'good': good, 'kind': kind, 'headline': title[:200], 'outlet': outlet[:50], 'url': url, 'date': at.isoformat()})
        except Exception:
            continue
    rows.sort(key=lambda r: r['date'], reverse=True)
    goods = []
    for gid, name, _, feels in chain['goods']:
        kept = []
        for r in (r for r in rows if r['good'] == gid):
            # One outlet counts once, and one wire story counts once.
            if any(_act._brand(r['outlet']) == _act._brand(k['outlet']) or _lv._same(r['headline'], k['headline']) for k in kept):
                continue
            kept.append(r)
        cut = [r for r in kept if r['kind'] == 'cut']
        state = 'cut' if len(cut) >= OUTLETS else 'warning' if len(kept) >= OUTLETS else 'quiet'
        reports = (cut if state == 'cut' else kept)[:4] if state != 'quiet' else []
        goods.append({'id': gid, 'name': name, 'state': state, 'outlets': len(cut) if state == 'cut' else len(kept), 'feels': feels,
                      'reports': [{k: r[k] for k in ('headline', 'outlet', 'url', 'date', 'kind')} for r in reports]})
    states = [g['state'] for g in goods]
    return {'id': chain['id'], 'name': chain['name'], 'page': chain['page'],
            'state': 'cut' if 'cut' in states else 'warning' if 'warning' in states else 'quiet' if seen else 'unread',
            'goods': goods, 'stories_read': seen, 'read_at': now.isoformat()}


def feeds():
    """[(name, address)], one free news search for each chain."""
    return [('Chain: %s' % c['name'], 'https://news.google.com/rss/search?q=%s&hl=en-US&gl=US&ceid=US:en'
             % quote_plus('%s %s when:%dd' % (c['search'], _EVENT[:-1] + (' OR ' + c['also'] if c.get('also') else '') + ')', WINDOW_DAYS))) for c in CHAINS]


def run(articles, fetch=None, now=None, pause=0.4):
    """Called by the commodity scan. Reads, stores, and returns the answer.
    The searches stay here: their stories never enter the commodity scores."""
    now = now or datetime.now(timezone.utc)
    old = {c.get('id'): c for c in ((_lv._get(KEY) or {}).get('chains') or [])}
    out = []
    for chain, (name, url) in zip(CHAINS, feeds()):
        own = []
        if fetch:
            try:
                own = fetch(name, url, 60) or []
            except Exception as e:
                print('[Butterfly chains] %s search skipped: %s' % (chain['id'], str(e)[:80]))
            time.sleep(pause)
        row = read(chain, own + list(articles or []), now)
        if fetch and not own:
            was = old.get(chain['id'])
            try:
                if was and was['state'] != 'unread' and now - datetime.fromisoformat(was['read_at']) < timedelta(hours=KEEP_OLD_H):
                    row = was
            except Exception:
                pass
            if row is not was and row['state'] == 'quiet':
                row['state'] = 'unread'      # its own search failed, so silence proves nothing
        out.append(row)
    data = {'version': __version__, 'chains': out, 'scanned_at': now.isoformat()}
    _lv._set(KEY, data, TTL)
    print('[Butterfly chains] ' + ', '.join('%s %s' % (c['id'], c['state']) for c in out))
    return data


# ── The answer ──────────────────────────────────────────────────────────
_served = {'at': 0.0, 'data': None}


def build():
    kept = _lv._get(KEY) or {}
    have = {c.get('id'): c for c in kept.get('chains') or []}
    now = datetime.now(timezone.utc)
    return {'success': True, 'version': __version__, 'window_days': WINDOW_DAYS, 'scanned_at': kept.get('scanned_at'),
            'chains': [have.get(c['id']) or dict(read(c, [], now), read_at=None) for c in CHAINS]}


def register_supply_chain_endpoints(app):
    from flask import jsonify, request

    @app.route('/api/butterfly/chains', methods=['GET'])
    def api_butterfly_chains():
        """Read only. The commodity scan fills it."""
        try:
            if not _served['data'] or time.time() - _served['at'] > 300:
                _served.update(data=build(), at=time.time())
            data = dict(_served['data'])
            country = (request.args.get('country') or '').strip().lower()
            if country:
                data['chains'] = [c for c in data['chains'] if c['id'] == country]
            return jsonify(data)
        except Exception as e:
            print('[Butterfly chains] endpoint: %s' % str(e)[:120])
            return jsonify({'success': False, 'error': 'the chains could not be read'}), 500

    print('[Butterfly chains] GET /api/butterfly/chains registered')

"""python tests/test_butterfly_chains.py  --  supply_chains.py and fingerprint_links.py (no network)."""
import os
import sys
from datetime import datetime, timedelta, timezone

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
import convergence_registry as reg
import fingerprint_links as fl
import supply_chains as sc

NOW = datetime(2026, 12, 27, 17, 0, tzinfo=timezone.utc)
BY = {c['id']: c for c in sc.CHAINS}

# (chain, headline, {good: kind}). Many are real headlines; the rest are written for the test.
CASES = [
    # Congo
    ('drc', 'Congo halts all cobalt exports for the second time in two years, with no end date', {'cobalt': 'cut'}),
    ('drc', 'Congo Suspends Cobalt Exports to Arrest Price Slide', {'cobalt': 'cut'}),
    ('drc', 'Congo juggles cobalt prices and politics with renewed export ban', {'cobalt': 'cut'}),
    ('drc', 'Congo artisanal cobalt miners fear deeper hardship after export ban takes effect', {}),   # missed on purpose: that part names no place
    ('drc', 'Cobalt price jumps as Congo export ban takes effect', {}),   # missed on purpose: no part names all three
    ('drc', 'Congo to revoke cobalt quotas for companies that fail to export full volume', {}),
    ('drc', 'Congo lifts cobalt export ban', {}),
    ('drc', 'Congo considers extending cobalt export ban', {'cobalt': 'warning'}),
    ('drc', 'Glencore cobalt output rises in Congo', {}),
    # South Africa
    ('south_africa', 'Strike at South Africa’s port and freight rail restricts chrome ore exports', {'chrome': 'cut'}),
    ('south_africa', 'Transnet strike halts South African manganese exports', {'manganese': 'cut'}),
    ('south_africa', 'Workers strike at Sibanye platinum mines', {'platinum': 'cut'}),
    ('south_africa', 'Union threatens strike at Implats platinum mines', {'platinum': 'warning'}),
    ('south_africa', 'South Africa considers export tax on chrome ore', {}),   # missed on purpose: a tax idea stops no trade
    ('south_africa', 'South Africa plans to limit chrome ore exports', {'chrome': 'warning'}),
    ('south_africa', 'South Africa bans raw chrome exports', {'chrome': 'cut'}),
    ('south_africa', 'Flood shuts Marikana platinum mine in South Africa', {'platinum': 'cut'}),
    ('south_africa', 'Fire shuts Samancor chrome smelter', {'chrome': 'cut'}),
    ('south_africa', 'South African platinum miners sign five-year wage deal, ending strike', {}),
    ('south_africa', 'Platinum price hits record as South Africa output falls', {}),
    ('south_africa', 'Sibanye shares tumble after platinum mine closure', {}),
    ('south_africa', 'Marikana massacre: 14 years on, families still wait', {}),
    ('south_africa', 'Zimbabwe bans raw chrome exports', {}),
    ('south_africa', 'Thirteen killed in South Africa tavern shooting', {}),
    ('south_africa', 'Eskom cuts power to homes in Johannesburg', {}),
    ('south_africa', 'South Africa Rules Out Ceding Mineral Processing in US Trade Talks', {}),
    ('south_africa', 'Manganese exports from South Africa hit record', {}),
    ('south_africa', 'Illegal miners trapped in South African platinum shaft', {}),
    # Colombia
    ('colombia', 'Caño Limón-Coveñas and Bicentenario oil pipelines hit in Colombia attacks', {'oil': 'cut'}),
    ('colombia', 'Two Colombian pipelines targeted in twin attack, Cenit says', {'oil': 'cut'}),
    ('colombia', 'Two Colombian oil pipelines targeted in separate attacks', {'oil': 'cut'}),
    ('colombia', "Colombia's Cerrejon coal railway bombed; exports unaffected", {}),
    ('colombia', "Colombia's coal exports rise 9.7% in declared value through October", {}),
    ('colombia', 'USDA Cuts Colombia Coffee Export Forecast by 760,000 Bags', {}),
    ('colombia', "Colombia's Cano Limon-Covenas pipeline attacked for ninth time in 2023", {}),
    ('colombia', 'Colombia bans coal exports to Israel', {'coal': 'cut'}),
    ('colombia', 'Colombia oil workers threaten to strike over Ecopetrol cuts', {'oil': 'warning'}),
    ('colombia', 'Ecopetrol says pipeline repaired, pumping resumes', {}),
    # Nigeria
    ('nigeria', 'Shell, Eni Declare Force Majeure After Attacks on Oil Facilities in Niger Delta', {'oil': 'cut'}),
    ('nigeria', 'More pain for Nigeria as Shell declares force majeure on Forcados crude', {'oil': 'cut'}),
    ('nigeria', 'ExxonMobil Force Majeure Jeopardizes 200,000 BPD of Nigerian Crude Export Targets', {'oil': 'cut'}),
    ('nigeria', 'Shell Nigeria lifts force majeure on Bonny Light exports', {}),
    ('nigeria', 'Nigeria Plans AI to Guard Its Oil Pipelines', {}),
    ('nigeria', 'Nigeria State oil company says major pipelines fully restored', {}),
    ('nigeria', "Nigeria's Oil Production Falls Sharply in December", {}),
    ('nigeria', 'Explosion rocks Trans-Niger oil pipeline in Rivers State', {'oil': 'cut'}),
    ('nigeria', 'Blast at illegal oil refinery in Nigeria kills 20', {}),
    ('nigeria', 'Navy destroys illegal refineries in Niger Delta, seizes stolen crude', {}),
    ('nigeria', 'Militants threaten to attack oil pipelines in Niger Delta before the vote', {'oil': 'warning'}),
    ('nigeria', 'PENGASSAN workers begin strike at Nigeria LNG plant', {'gas': 'cut'}),
    ('nigeria', 'Nigeria strikes oil deal with China', {}),
    ('nigeria', 'Gunmen attack village in northwest Nigeria, kill 24', {}),
    # Australia
    ('australia', 'Australia Pilbara Shuts LNG Iron Ore Ports Storm Alert', {'iron_ore': 'cut', 'gas': 'cut'}),
    ('australia', 'Australian Iron Ore Port Reopens as Tropical Cyclone Mitchell Risk Recedes', {}),
    ('australia', "Australia's iron ore hub of Port Hedland to be cleared due to cyclone threat", {}),
    ('australia', 'More BHP iron ore port workers to strike in Australia', {'iron_ore': 'warning'}),
    ('australia', 'Workers strike at Ichthys LNG plant in Australia', {'gas': 'cut'}),
    ('australia', 'Iron ore exports via Port Hedland down 11.5 percent in November from October', {}),
    ('australia', 'China bans Australian coal imports', {'coal': 'cut'}),
    ('australia', 'Lynas halts rare earth production in Australia after power cuts', {'rare_earths': 'cut'}),
    ('australia', 'Australia police hunt gunman near Queensland mine', {}),
    # South Korea
    ('south_korea', 'U.S. Export Curbs on Chip Tools Rattle Korean Equipment Makers', {'chips': 'cut'}),
    ('south_korea', 'Samsung Electronics, SK hynix tumble on US semiconductor export curbs as foreign investors log 13th straight day of net selling', {}),
    ('south_korea', 'Kospi drops 1.8% on US chip export curbs', {}),
    ('south_korea', 'Korean chipmakers brace for tighter US curbs on China', {}),
    ('south_korea', 'South Korea Expects Limited Impact From New US Semiconductor Export Laws', {}),
    ('south_korea', 'Samsung union workers go on strike at chip plant', {'chips': 'cut'}),
    ('south_korea', 'Samsung workers threaten strike at chip plants', {'chips': 'warning'}),
    ('south_korea', 'Fire halts production at SK Hynix fab', {'chips': 'cut'}),
    ('south_korea', 'Samsung union calls off strike, chip production normal', {}),
    ('south_korea', 'South Korea chip exports hit record high', {}),
    ('south_korea', "South Korea's chip exports hit $20 billion in December", {}),
    ('south_korea', 'North Korea halts chip smuggling shipments', {}),
    # Brazil
    ('brazil', 'Brazil weighs rare earth export curbs over Trump tariffs', {'rare_earths': 'warning'}),
    ('brazil', 'Brazil weighs curbing rare earth exports to US in tariff retaliation, says report', {'rare_earths': 'warning'}),
    ('brazil', 'Brazil Considers Halting Rare Earth Shipments to United States Over New Tariffs', {'rare_earths': 'warning'}),
    ('brazil', 'Brazil poised for record soy output, exports', {}),
    ('brazil', 'Brazil slows soybean exports while increasing shipments of processed products', {}),
    ('brazil', 'Frost hits coffee farms in Brazil', {'coffee': 'cut'}),
    ('brazil', 'US imposes 50% tariff on Brazilian coffee', {'coffee': 'cut'}),
    ('brazil', 'US drops tariff on Brazilian coffee', {}),
    ('brazil', 'Truckers strike blocks soybean shipments at Brazil port', {'soybeans': 'cut'}),
    ('brazil', 'Vale halts iron ore mining at Brazil site after dam alert', {'iron_ore': 'cut'}),
    ('brazil', 'Coffee Prices Rally on Dry Brazil Weather', {}),
    # Found while testing
    ('nigeria', 'Nigeria bans export of raw shea nuts as oil prices slip', {}),
    ('nigeria', 'Tinubu says oil production limits set by OPEC hurt Nigeria', {}),
    ('nigeria', 'Nigerian crude in demand as Hormuz closure cuts supply', {}),
    ('nigeria', 'Suspected vandals attack oil pipeline in Bayelsa', {'oil': 'cut'}),
    ('nigeria', 'Nigeria oil exports hit five-year high in November', {}),
    ('australia', "China halts rare earth exports, Australia's Lynas soars", {}),
    ('australia', 'Australia to limit gas exports from 2027 under new reservation policy', {'gas': 'warning'}),
    ('australia', 'Iran war: Australia LNG gains as Qatar halts exports', {}),
    ('australia', "Australia's coal ports closed by floods", {'coal': 'cut'}),
    ('south_korea', 'Micron plant fire cuts memory output; Samsung gains', {}),
    ('south_korea', 'South Korea launches probe into chip leak at Samsung plant', {}),
    ('south_korea', 'Samsung cuts memory chip production to lift prices', {'chips': 'cut'}),
    ('brazil', 'China halts purchases of Brazilian soybeans', {'soybeans': 'cut'}),
    ('brazil', 'Vale cuts iron ore production guidance', {}),
    ('brazil', 'Argentina truckers strike hits soy exports as Brazil gains', {}),
    ('brazil', 'Drought cuts Brazil soybean crop', {'soybeans': 'cut'}),
    ('colombia', 'Drummond coal train derails in Colombia', {'coal': 'cut'}),
    ('colombia', 'Colombia guerrillas attack police station near oil town', {}),
    ('colombia', 'Indigenous blockade halts coal shipments from Cerrejon', {'coal': 'cut'}),
    ('drc', 'Congo customs orders export hold on 45 cobalt miners', {'cobalt': 'cut'}),
    ('drc', 'M23 rebels seize town near Congo cobalt mine', {}),
    ('morocco', 'China curbs phosphate exports, Morocco gains', {}),
    ('morocco', 'US keeps duties on Moroccan phosphate fertilizer', {}),
    # Morocco
    ('morocco', "Morocco's OCP sells DAP, MAP", {}),
    ('morocco', 'Morocco Phosphate Giant Offers US$486M Bond', {}),
    ('morocco', 'Morocco Gains Phosphate Market Share as Hormuz Disrupts Gulf Exports', {}),
    ('morocco', 'OCP cuts phosphate production as sulphur runs short', {'phosphate': 'cut'}),
    ('morocco', 'Morocco’s OCP to cut production in 2Q', {'phosphate': 'warning'}),
    ('morocco', 'Morocco cuts MAP exports by 61% amid rising raw material costs', {'phosphate': 'cut'}),
    ('morocco', 'Storm shuts Jorf Lasfar phosphate terminal', {'phosphate': 'cut'}),
    ('morocco', 'US suspends duties on Moroccan phosphate imports', {}),
    ('morocco', "Morocco's OCP shifts to low-sulphur fertiliser, resumes full output", {}),
    ('morocco', 'OCP H1 2026: Sulfur Costs Triple as EBITDA Falls 28.5%', {}),
    ('morocco', 'OCP quarterly revenue hit by plant shutdown', {}),
    ('morocco', 'Phosphate prices jump, lifting Morocco export income', {}),
    ('morocco', 'Ecuador halts OCP pipeline as river erosion advances', {}),
    ('morocco', 'OCP crude pipeline shut after landslide', {}),
    # South Africa, what the first search missed (real headlines of 2026)
    ('south_africa', 'Implats suspends Rustenburg shafts for week-long safety reset', {'platinum': 'cut'}),
    ('south_africa', 'Implats suspends Rustenburg operations after two fatal locomotive accidents', {'platinum': 'cut'}),
    ('south_africa', 'Impala Platinum Halts Rustenburg Complex After Six Worker Fatalities', {'platinum': 'cut'}),
    ('south_africa', 'Sibanye-Stillwater to shut Kwezi platinum shaft costing 1,000 jobs', {'platinum': 'warning'}),
    ('south_africa', 'SA chrome miners halt exports over rail failure', {'chrome': 'cut'}),
    ('south_africa', 'Northam halts operations at Zondereinde after underground fire', {'platinum': 'cut'}),
    ('south_africa', 'Glencore Confirms All Ferrochrome Furnaces Have Restarted in South Africa', {}),
    ('south_africa', 'Ferrochrome revival could cut SA chrome exports by a third', {}),
    ('south_africa', 'Transnet Suspends Operations on South Africa’s Main Iron Ore Export Line', {}),   # iron ore is not one of its three goods
    ('south_africa', 'Transnet cyber attack shuts down five container terminals', {}),   # missed on purpose: it names no good
    ('south_africa', 'Rustenburg water supply disrupted for third day', {}),
    # Prices and company results still count for nothing.
    ('south_africa', 'Implats’ output falls amid focus on safety after five deaths', {}),
    ('south_africa', 'Northam Platinum results hit by shaft closure', {}),
    ('south_africa', 'Implats half-year profit slumps after shaft closure', {}),
    ('south_africa', 'Valterra quarterly production hit by flood at platinum mine', {}),
    ('south_africa', 'Sibanye shares slide as platinum smelter shuts', {}),
    ('south_africa', 'Platinum price jumps after South African mine closure', {}),
    ('south_africa', 'Chrome ore price climbs as South African smelters shut', {}),
    ('south_africa', 'Valterra Platinum’s market cap soars to R450bn, final R11.5bn dividend declared', {}),
    ('south_africa', 'Valterra keeps guidance unchanged despite lower third quarter PGM output', {}),
    ('south_africa', 'Valterra Platinum reports strong financial results amid safety concerns', {}),
    # A tariff that is suspended stops no trade. A halt over a tariff does.
    ('brazil', 'Trump suspends tariffs on Brazilian coffee imports', {}),
    ('brazil', 'Brazil halts coffee exports over tariffs', {'coffee': 'cut'}),
]


def art(title, outlet, days=1, url=None):
    return {'title': '%s - %s' % (title, outlet), 'source': {'name': 'Chain: x'}, 'url': url or 'https://news.google.com/rss/articles/%d' % abs(hash(title + outlet)),
            'publishedAt': (NOW - timedelta(days=days)).isoformat()}


def test_headlines():
    bad = [(c, t, want, sc.read_title(BY[c], t, NOW)) for c, t, want in CASES if sc.read_title(BY[c], t, NOW) != want]
    for b in bad:
        print('  WRONG %s | %s\n     want %s got %s' % b)
    assert not bad, '%d of %d headlines read wrongly' % (len(bad), len(CASES))


def good(row, gid):
    return next(g for g in row['goods'] if g['id'] == gid)


def test_two_outlets():
    c = BY['drc']
    one = sc.read(c, [art('Congo halts cobalt exports', 'Reuters')], NOW)
    assert one['state'] == 'quiet' and one['stories_read'] == 1
    two = sc.read(c, [art('Congo halts cobalt exports', 'Reuters'), art('Miners count the cost of the Congo cobalt export ban', 'Mining.com')], NOW)
    assert two['state'] == 'cut' and good(two, 'cobalt')['outlets'] == 2
    assert [r['headline'] for r in good(two, 'cobalt')['reports']] == ['Congo halts cobalt exports', 'Miners count the cost of the Congo cobalt export ban'], 'the outlet is not part of the headline'
    # One wire story in two papers is one report. So are two stories from one outlet.
    assert sc.read(c, [art('Congo halts cobalt exports', 'Reuters'), art('Congo halts cobalt exports', 'The Star')], NOW)['state'] == 'quiet'
    assert sc.read(c, [art('Congo halts cobalt exports', 'Reuters'), art('Miners count the cost of the Congo cobalt export ban', 'Reuters')], NOW)['state'] == 'quiet'
    # Eight days old does not count. Neither does Reddit.
    assert sc.read(c, [art('Congo halts cobalt exports', 'Reuters', 8), art('Congo cobalt export ban takes effect', 'Mining.com', 8)], NOW)['state'] == 'unread'
    assert sc.read(c, [art('Congo halts cobalt exports', 'reddit.com'), art('Congo cobalt export ban takes effect', 'Mining.com')], NOW)['state'] == 'quiet'
    # One act and one threat make a warning, not a cut.
    mix = sc.read(BY['brazil'], [art('Brazil weighs rare earth export curbs over Trump tariffs', 'Mining.com'),
                                 art('Brazil Considers Halting Rare Earth Shipments to United States Over New Tariffs', 'Briev')], NOW)
    assert mix['state'] == 'warning' and good(mix, 'rare_earths')['state'] == 'warning' and good(mix, 'coffee')['state'] == 'quiet'


def test_failed_search_is_not_quiet():
    store = {}
    get, put, sc._lv._get, sc._lv._set = sc._lv._get, sc._lv._set, store.get, lambda k, v, ttl=0: store.__setitem__(k, v)
    try:
        full = lambda n, u, m: [art('Congo halts cobalt exports', 'Reuters'), art('Congo cobalt export ban takes effect', 'Mining.com')] if 'Congo' in n else [art('Weather is fine', 'BBC')]
        first = {c['id']: c['state'] for c in sc.run([], full, NOW, 0)['chains']}
        assert first['drc'] == 'cut' and first['nigeria'] == 'unread'
        later = {c['id']: c['state'] for c in sc.run([art('Nigeria names new coach', 'BBC')], lambda *a: [], NOW + timedelta(hours=4), 0)['chains']}
        assert later['drc'] == 'cut', 'a failed search keeps the last answer for two days'
        assert later['nigeria'] == 'unread', 'a failed search is never quiet'
        assert {c['id']: c['state'] for c in sc.run([], lambda *a: [], NOW + timedelta(hours=60), 0)['chains']}['drc'] == 'unread'
    finally:
        sc._lv._get, sc._lv._set = get, put


def test_searches():
    """Google may ignore words past the 32nd, so a search that grows too long stops working without a word."""
    from urllib.parse import parse_qs, urlparse
    for (name, url), c in zip(sc.feeds(), sc.CHAINS):
        q = parse_qs(urlparse(url).query)['q'][0]
        words = [w for w in q.replace('(', ' ').replace(')', ' ').replace('"', ' ').split() if w != 'OR']
        assert len(words) <= 32, '%s: %d words' % (name, len(words))
        assert q.count('(') == q.count(')') and q.endswith('when:7d')
        assert ('suspends' in q) == (c['id'] in ('south_africa', 'morocco')), 'the other six searches stay as they were'
    # Another OCP is not a Moroccan story, so it is not in the count of stories read either.
    assert sc.read(BY['morocco'], [art('Ecuador halts OCP pipeline', 'Reuters')], NOW)['stories_read'] == 0


def fp(**kw):
    return dict(kw, updated_at=NOW.isoformat())


def test_links():
    ids = {e['id'] for e in reg.CONVERGENCE_REGISTRY}
    assert set(fl.LINKS) <= ids and not set(fl.RETIRED) & ids and len(ids) == 23
    assert all(fl.state(i, {}, NOW) is None for i in fl.LINKS)
    # What the trackers wrote on Dec 27 2026: nothing lit.
    today = {'iran': fp(iran_dedollarization_level=0, iran_gold_for_oil_level=0, iran_opec_realignment_level=0), 'china': fp(outbound_max=4, china_yuan_internationalization_level=0),
             'russia': fp(russia_arms_export_level=0), 'japan': fp(outbound_max_level=2, taiwan_defense_active=False), 'taiwan': fp(us_alliance_level=3)}
    assert [i for i in fl.LINKS if fl.state(i, today, NOW)] == []
    s = fl.state('financial_system_fragmentation', {'iran': fp(iran_dedollarization_level=3), 'russia': fp(russia_dedollarization_level=4)}, NOW)
    assert s['headline'].startswith('Iran and Russia push') and s['level'] == 3 and s['priority'] == 9
    assert fl.state('financial_system_fragmentation', {'iran': fp(iran_dedollarization_level=5)}, NOW) is None, 'one country is not a pattern'
    assert fl.state('taiwan_alliance_convergence', {'japan': fp(taiwan_defense_active=True), 'taiwan': fp(us_alliance_level=3)}, NOW)
    stale = dict(china_yuan_internationalization_level=4, updated_at=(NOW - timedelta(hours=30)).isoformat())
    assert fl.state('dedollarization_drumbeat', {'china': stale}, NOW) is None
    assert fl.state('dedollarization_drumbeat', {'china': {'china_yuan_internationalization_level': 4}}, NOW) is None, 'no date, no count'


def test_gpi_card_never_lifts():
    import global_pressure_index as g
    at = datetime.now(timezone.utc).isoformat()
    was = g._redis_get
    try:
        g._redis_get = lambda k, *a: {'china': {'china_yuan_internationalization_level': 5, 'updated_at': at}} if k == g._CROSSTHEATER_KEY else None
        lit = g._detect_convergences_from_registry({})
        assert [m['category'] for m in lit] == ['dedollarization_drumbeat']
        assert lit[0]['level_hint'] == 3 and lit[0]['priority'] == 9 and lit[0]['regions'] == ['asia']
        g._redis_get = lambda k, *a: None
        assert g._detect_convergences_from_registry({}) == []
    finally:
        g._redis_get = was


if __name__ == '__main__':
    for name, fn in list(globals().items()):
        if name.startswith('test_'):
            fn()
            print('ok', name)

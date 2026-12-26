"""Dec 26 2026: an attack inside the country, confirmed by two outlets, holds the level alone
(confirmed_act.py v1.0.0 and level_gate.py v1.3.0). The same test on every backend."""
import os
import sys

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

import confirmed_act as CA  # noqa: E402
import level_gate as LG  # noqa: E402

LG._redis_get = lambda key: None
LG._redis_set = lambda *a, **k: True

# (country, headline, is it an attack INSIDE that country?)
PLACE = [
    ('mali', 'Mali Military Drone Strike Kills 10 Civilians, Including Children, Near Mauritania Border', True),
    ('mali', "Mali: dix civils d'une même famille tués par un drone, l'armée et Africa Corps mis en cause", True),
    ('niger', 'Boko Haram kills 56 Chad soldiers near Niger border, army says', False),
    ('niger', 'Gunmen kill 40 soldiers in Tillaberi, western Niger', True),
    ('niger', 'Bandits kill 30 villagers in Niger State, Nigeria', False),
    ('nigeria', 'Bandits kill 30 villagers in Niger State, Nigeria', True),
    ('brazil', 'Ataque armado deixa 12 mortos no Rio de Janeiro, Brasil', True),
    ('burkina_faso', 'Armed men kill at least 30 civilians in eastern Burkina Faso: local sources', True),
    ('rwanda', 'DR Congo army accuses Rwanda of killing 12 civilians in Sange', False),
    ('drc', 'DR Congo army accuses Rwanda of killing 12 civilians in Sange', True),
    ('drc', 'Burundi denies DR Congo drone strikes launched from Bujumbura airport', False),
    ('drc', 'At least 115 people killed in DR Congo after days of flooding in Kinshasa', False),
    ('sudan', 'Dozens killed in South Sudan clashes, UN says', False),
    ('sudan', 'RSF drone attack kills 11 in El Obeid', True),
    ('russia', 'Russian missile attack kills 40 in Kyiv', False),
    ('ukraine', 'Russian missile attack kills 40 in Kyiv', True),
    ('russia', 'Ukrainian drones hit oil refinery in Ryazan, two killed', True),
    ('ukraine', 'Ukrainian drones hit oil refinery in Ryazan, two killed', False),
    ('ukraine', 'Kyiv strikes Russian refinery with drones', False),
    ('israel', 'Israeli strikes kill 20 in Beirut', False),
    ('lebanon', 'Israeli strikes kill 20 in Beirut', True),
    ('lebanon', 'Israeli drone strike kills two in southern Lebanon', True),
    ('lebanon', 'Israeli troops remain at five points in southern Lebanon', False),
    ('israel', 'Israel strikes Gaza, killing 14', False),
    ('israel', 'Houthi missile hits Tel Aviv suburb, wounding 6', True),
    ('iran', 'Iran fires missiles at Israel', False),
    ('israel', 'Iran fires missiles at Israel', True),
    ('us', 'Three U.S. soldiers killed in drone attack on base in Jordan', False),
    ('us', 'Rebels tell us they killed 10 soldiers in ambush', False),
    ('iraq', 'Drone attack hits US base near Erbil, Iraq', True),
    ('syria', 'Israeli airstrikes hit military sites in Syria', True),
    ('pakistan', 'Pakistan airstrikes kill dozens in Kabul', False),
    ('afghanistan', 'Pakistan airstrikes kill dozens in Kabul', True),
    ('pakistan', 'Suicide bomber kills 14 police officers in Bannu, Pakistan', True),
    ('india', 'Militants kill 26 tourists in Pahalgam, Kashmir', True),
    ('somalia', 'Al-Shabaab attack kills 12 in Mogadishu hotel', True),
    ('mozambique', 'Twelve Christians Beheaded by Islamists in Northern Mozambique', True),
    ('colombia', 'ELN ambush kills 7 soldiers in Catatumbo', True),
    ('haiti', 'Gangs kill 70 in massacre in Pont-Sondé, Haiti', True),
    ('venezuela', 'US strikes boat off Venezuela, killing 4', True),
    ('mexico', 'Ataque armado deja 12 muertos en Sinaloa', True),
    ('yemen', 'US strikes kill 9 in Hodeidah', True),
    ('yemen', 'Houthis fire missiles at Israel', False),
    ('moldova', 'Russian drone attack kills 3 in Odesa near Moldova border', False),
    ('iran', 'Khamenei vows revenge as IRGC fires missiles at US base, Israel strikes Iran', True),
    ('us', 'Drones hit US base in eastern Syria, two troops wounded', False),
    ('oman', 'Tanker attacked off Oman, crew killed', True),
    ('moldova', 'Russian troops in Transnistria fire on Moldova police', True),
    ('kazakhstan', 'Drone attack on CPC pipeline in Kazakhstan', True),
    ('romania', 'Russian drones hit Izmail, across the river from Romania', False),
]

# Words, plans, drills, accidents and lookalikes. None of them is an act.
NOT_ACTS = [
    ('israel', 'Houthis threaten to strike Tel Aviv airport'),
    ('iran', 'Trump warns he could bomb Iran again'),
    ('iran', 'Israel weighs new strikes on Iran'),
    ('taiwan', 'China fires missiles in drills around Taiwan'),
    ('philippines', 'China Coast Guard fires water cannon at Philippine boat near Second Thomas Shoal'),
    ('philippines', 'Chinese ship rams Philippine vessel in the South China Sea'),
    ('greece', 'Greek transport workers strike hits ferries'),
    ('poland', 'Poland blames Russia for cyber attack on power grid'),
    ('mali', 'Mali attack: five years after the massacre at Ogossagou'),
    ('ghana', 'Bus crash kills 20 in Ghana'),
    ('uk', 'Man jailed over bomb attack plot in Manchester'),
    ('bulgaria', 'Bulgaria foils drone attack plot, prosecutors say'),
    ('india', 'Rahul attacks Modi over farm bill in India'),
    ('cote_d_ivoire', "Côte d'Ivoire : grève des enseignants, deux blessés"),
    ('kazakhstan', 'Kazakhstan strikes oil deal with China'),
    ('mali', 'Top 10 attacks of 2026 in Mali'),
]


def art(title, source, day='Fri, 25 Dec 2026 10:00:00 GMT', **kw):
    return dict({'title': title, 'source': source, 'url': 'https://%s/x' % source.lower().replace(' ', ''), 'published': day}, **kw)


from datetime import datetime, timezone  # noqa: E402
NOW = datetime(2026, 12, 26, 20, 0, tzinfo=timezone.utc)
STRIKE = [art('Mali Military Drone Strike Kills 10 Civilians, Near Mauritania Border', 'Arise News'),
          art("Mali: 10 civils tués par un drone de l'armée près de la frontière mauritanienne", 'France 24')]


def find(rows, c='mali'):
    return CA.find(rows, c, now=NOW)


def gate(raw, rows=(), fronts=None, slug='mali', **kw):
    res = {'theatre_level': raw, 'fronts': fronts if fronts is not None else {'north': {'level': raw}}}
    return LG.apply(res, slug, articles=list(rows), now=NOW, **kw)


def main():
    bad = []

    def check(name, got, want):
        if got != want:
            bad.append(name)
            print('FAIL %s: got %r want %r' % (name, got, want))
    for c, t, want in PLACE:
        check('%s | %s' % (c, t), CA.is_act(t) and CA.inside(t, c), want)
    for c, t in NOT_ACTS:
        check('not an act | %s' % t, CA.is_act(t) and CA.inside(t, c), False)

    # Two outlets, one event, this week.
    check('two outlets, one event', find(STRIKE)['count'], 2)
    check('one outlet', find(STRIKE[:1]), None)
    check('one outlet, two editions', find([art('Drone strike kills 10 in Kidal, Mali', 'RFI'), art('Mali : une frappe de drone tue 10 civils à Kidal', 'RFI Afrique')]), None)
    check('two events, one outlet each', find([art('JNIM ambush kills 7 soldiers near Mopti, Mali', 'Reuters'), art('Drone strike kills 22 in Kidal, Mali', 'AFP')]), None)
    check('two events with other counts, one outlet each', find([art('Gunmen kill 5 soldiers in northern Mali', 'Reuters'), art('Gunmen kill 12 civilians in northern Mali', 'AFP')]), None)
    check('2 dead and 12 dead are two events', find([art('2 Christians beheaded by Islamists in Mozambique', 'Christian Post'), art('Twelve Christians Beheaded by Islamists in Northern Mozambique', 'Barnabas Aid')], 'mozambique'), None)
    check('a count that grew is one event', find([art('Drone strike kills 10 in Kidal, Mali', 'Reuters'), art('Drone strike on Kidal market kills 13, Mali officials say', 'AFP')])['count'], 2)
    check('the same event, no count', find([art('Drone attack on Bamako airport in Mali', 'Reuters'), art('Mali: drones attack Bamako airport', 'AFP')])['count'], 2)
    check('a post is not an outlet', find([STRIKE[0], art('Mali drone strike kills 10 civilians', '@sahelwatch', url='https://t.me/x/1')]), None)
    check('eight days apart', find([STRIKE[0], art('Mali drone strike kills 10 civilians', 'AFP', 'Sat, 19 Dec 2026 10:00:00 GMT')]), None)
    check('old news', find([art(a['title'], a['source'], 'Mon, 14 Dec 2026 10:00:00 GMT') for a in STRIKE]), None)

    # The gate.
    r = gate(4, STRIKE)
    check('Mali Dec 26: one topic and a confirmed strike stands at L4', r['theatre_level'], 4)
    check('the reason names the strike', 'Drone Strike' in r['level_explainer']['headline'] or 'drone' in r['level_explainer']['headline'], True)
    check('no attack: one topic is held at L2, as before', gate(4)['theatre_level'], 2)
    check('one outlet: held at L2, as before', gate(4, STRIKE[:1])['theatre_level'], 2)
    check('a raw L5 with one topic stops at L4', gate(5, STRIKE)['theatre_level'], 4)
    check('the act never raises a level', gate(2, STRIKE)['theatre_level'], 2)
    check('a raw L3 stands at L3', gate(3, STRIKE)['theatre_level'], 3)
    check("a tracker's cap still holds", gate(4, STRIKE, cap=3)['theatre_level'], 3)
    three = {k: {'level': 5} for k in ('north', 'south', 'east')}
    check('three topics at L5 stand, as before', gate(5, [], three)['theatre_level'], 5)
    check("a neighbor's attack does not hold Niger", gate(4, [art('Boko Haram kills 56 Chad soldiers near Niger border', s) for s in ('The Star', 'News.az')], slug='niger')['theatre_level'], 2)
    check('talk by two outlets does not hold L4', gate(4, [art('Trump warns he could bomb Iran again', s) for s in ('CNN', 'BBC')], slug='iran')['theatre_level'], 2)
    check("a tracker's own confirmed act counts", gate(4, [], slug='qatar', act={'outlets': ['Anadolu', 'Ship & Bunker'], 'title': 'Gas ship attacked'})['theatre_level'], 4)
    check("a tracker's act with one outlet does not", gate(4, [], slug='qatar', act={'outlets': ['Anadolu'], 'title': 'Gas ship attacked'})['theatre_level'], 2)
    check('a floor still wins', gate(3, [], slug='haiti', floor=4, floor_reason='gangs hold the capital')['theatre_level'], 4)
    check('no articles given: the old rule', LG.apply({'theatre_level': 4, 'fronts': {'north': {'level': 4}}}, 'mali', now=NOW)['theatre_level'], 2)
    print('ALL PASS (%d headlines)' % (len(PLACE) + len(NOT_ACTS)) if not bad else '%d FAILED' % len(bad))
    return 0 if not bad else 1


if __name__ == '__main__':
    sys.exit(main())

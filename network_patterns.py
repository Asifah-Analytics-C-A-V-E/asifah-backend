"""
network_patterns.py -- Asifah Analytics -- ME backend (read by the GPI)
v1.0.1 -- 26 Dec 2026 (Syria, Iraq and Yemen are the front, not "abroad"); v1.0.0 -- 5 Dec 2026

PATTERN RECOGNITION FOR ARMED NETWORKS
The non-state wheels (spoke_wheel_reader v1.7.0: the Islamic State network,
the al-Qaeda network, Hizballah) say WHERE a network is lit. This module asks
the question a reader actually has: HAS THIS SHAPE HAPPENED BEFORE -- what
happened then, and what could it mean now?

    "Mozambique, the DRC and Somalia lit together" is a fact.
    "That is the footprint of the Islamic State's al-Karrar finance office,
     and the last time it lit this way the core was under pressure and
     re-branded Africa as proof it was 'remaining and expanding'" is the
     reading. This file holds the second sentence.

HOW IT WORKS
  1. conditions_from_panel(panel) turns the GPI's convergence panel into a
     small set of named CONDITIONS (multi_province_africa, karrar_triangle,
     rival_contest, hz_abroad_lit, hz_home_quiet, ramadan_window ...).
  2. Each PATTERN names the conditions it needs. A pattern MATCHES only when
     every 'requires' condition is present; 'supports' conditions add
     strength. No partial matches on the required set -- a pattern that half
     fits is a different pattern.
  3. A match returns the episode (what happened, with dates), a set of
     COMPETING readings (never one), what it does NOT imply, and what to watch.
     The reader completes the inference.

DISCIPLINE
  - Every episode is dated public record; attributions are kept (court,
    Treasury, UN Monitoring Team) -- never asserted in our own voice.
  - "Lit" never means coordinated command, and never means an attack is
    coming. Every pattern says so in not_implied.
  - Never scored. A pattern read rides beside the levels as context, exactly
    like the market analogs.
  - Pure function, no network calls, no Redis, no Claude.

Convergence, not prediction.
COPYRIGHT (c) 2025-2026 Asifah Analytics. All rights reserved.
"""

from datetime import date, datetime, timezone

__version__ = '1.0.1'
PATTERNS_AS_OF = '2026-12-05'

AFRICA_PROVINCES = ('mozambique', 'drc', 'somalia', 'niger', 'mali', 'burkina_faso', 'nigeria')
KARRAR_TRIANGLE = ('somalia', 'mozambique', 'drc')       # the al-Karrar office's reported span
HZ_HOME = 'lebanon'
# v1.0.1: the 1992/1994 and rebuilding episodes are about the finance and attack
# network far away (the Americas, West Africa). A rally in Baghdad is not that.
HZ_NEAR = {HZ_HOME, 'syria', 'iraq', 'yemen'}

# Ramadan start dates (approximate, by the astronomical calendar; local
# sighting can shift a day). Date-stamped table, extended as years pass.
RAMADAN_STARTS = {
    2026: date(2026, 2, 18), 2027: date(2027, 2, 8), 2028: date(2028, 1, 28),
    2029: date(2029, 1, 16), 2030: date(2030, 1, 6),
}
RAMADAN_DAYS = 30


def _in_ramadan(today=None):
    today = today or datetime.now(timezone.utc).date()
    start = RAMADAN_STARTS.get(today.year)
    return bool(start and 0 <= (today - start).days < RAMADAN_DAYS)


# ════════════════════════════════════════════════════════════════════
# PATTERN LIBRARY
# ════════════════════════════════════════════════════════════════════
PATTERNS = [
    # ── THE ISLAMIC STATE NETWORK ───────────────────────────────────
    {
        'id': 'iscap_debut_2019', 'hub': 'isis',
        'label': 'The Islamic State re-brands Africa as its frontier (2019)',
        'requires': ['multi_province_africa'],
        'supports': ['drc_lit', 'mozambique_lit', 'core_lit'],
        'when': 'Aug 2018 - Jun 2019',
        'what_happened': (
            'Abu Bakr al-Baghdadi first named a "Central Africa Province" in August 2018. The group claimed its '
            'first attack in the DRC on 18 April 2019; on 29 April, in his first video in five years -- weeks '
            'after losing its last territory at Baghouz, Syria -- Baghdadi was shown handling a file on the new '
            'province. The first Mozambique claim followed on 4 June 2019, under the same banner.'),
        'readings': [
            'Displacement: when the core is squeezed, claims and branding shift to the provinces to show the '
            'group is "remaining and expanding".',
            'Re-labelling: local insurgencies with their own grievances adopt -- or are given -- the IS brand; the '
            'violence on the ground may not change at all.',
            'Real integration: money, trainers and tactics move between provinces, and attacks become deadlier.',
        ],
        'tell_apart': ('Re-labelling changes the claims, not the casualty counts. Integration shows up as new '
                       'tactics (IEDs, drones, beheading videos with central production values) and better weapons.'),
        'not_implied': 'Several provinces lighting together does not mean a central command ordered it.',
        'watch': ['Claims counts in the group\'s weekly al-Naba vs. independently reported attacks',
                  'New tactics appearing in more than one province within weeks',
                  'Pressure on the core (Syria/Iraq) in the same weeks'],
        'source_url': 'https://ucdp.uu.se/additionalinfo/16022/4',
    },
    {
        'id': 'al_karrar_network', 'hub': 'isis',
        'label': 'The al-Karrar triangle: Somalia, the DRC and Mozambique',
        'requires': ['karrar_triangle'],
        'supports': ['somalia_lit', 'multi_province_africa'],
        'when': '2018 - present',
        'what_happened': (
            'UN sanctions monitors and researchers describe the al-Karrar office, run from IS-Somalia\'s base in '
            'Puntland, as the finance and coordination hub for the Islamic State in eastern, central and southern '
            'Africa, sending money to the DRC and Mozambique branches (evidence since at least 2018), partly '
            'through facilitators in South Africa, Kenya, Uganda and Tanzania. A US raid in northern Somalia on '
            '25 January 2023 killed Bilal al-Sudani, described as its key financier; the UN later reported that '
            'IS-Somalia leader Abdulqadir Mumin had been elevated to head the group\'s directorate of provinces.'),
        'readings': [
            'Network activation: the finance hub and the provinces it pays are busy at once -- money moving, '
            'recruitment, a joint media push.',
            'Pressure on the hub: an offensive or a strike in Puntland, answered by the provinces to show the '
            'network still works.',
            'Coincidence of local rhythms: three separate wars having a bad week; the data cannot rule this out.',
        ],
        'tell_apart': ('Hub activation leaves financial traces (designations, arrests of facilitators, seized '
                       'transfers); pressure on the hub shows up first in Puntland reporting.'),
        'not_implied': ('Lit spokes do not prove money moved, and do not mean Somalia directs operations in the '
                        'DRC or Mozambique.'),
        'watch': ['US Treasury / UN designations of facilitators (South Africa, Kenya, Uganda)',
                  'Puntland operations against IS-Somalia\'s mountain bases',
                  'Arrests of IS-linked cash couriers in East or Southern Africa'],
        'source_url': 'https://acleddata.com/report/ransom-gold-and-spoils-war-islamic-state-mozambiques-new-cash-flow',
    },
    {
        'id': 'leadership_pledge_wave_2019', 'hub': 'isis',
        'label': 'A central event, answered by every province at once (2019)',
        'requires': ['multi_province_africa', 'span_multi_region'],
        'supports': ['core_lit'],
        'when': 'Oct - Nov 2019',
        'what_happened': (
            'After Baghdadi was killed in a US raid on 27 October 2019 and a successor was named days later, '
            'provinces from West Africa to Somalia, Central Africa and Asia released pledges of allegiance to '
            'the new leader within weeks -- a synchronised media wave driven by one event at the centre.'),
        'readings': [
            'A central event (a leadership change, a named campaign, a call from the spokesman) is being answered '
            'across the network.',
            'Separate regional surges that happen to coincide.',
        ],
        'tell_apart': 'A central event has a single trigger date and identical messaging; coincidence does not.',
        'not_implied': 'A media wave is not an attack wave; the two can move separately.',
        'watch': ['Statements from the group\'s central media office',
                  'Reports of a leadership death or succession'],
        'source_url': 'https://en.wikipedia.org/wiki/Islamic_State_%E2%80%93_Central_Africa_Province',
    },
    {
        'id': 'ramadan_surge', 'hub': 'isis',
        'label': 'The Ramadan surge',
        'requires': ['ramadan_window', 'multi_province_africa'],
        'supports': [],
        'when': 'recurring',
        'what_happened': ('Islamic State spokesmen have repeatedly called for intensified attacks during Ramadan, '
                          'and claim counts across provinces have often risen in that month.'),
        'readings': ['A calendar-driven surge: expect it to ease after Eid.',
                     'A real escalation that happens to fall in Ramadan.'],
        'tell_apart': 'A calendar surge fades after Eid; an escalation does not.',
        'not_implied': 'The calendar does not make any single attack more likely to be planned.',
        'watch': ['Whether activity falls back after Eid'],
        'source_url': '',
    },
    {
        'id': 'is_aq_rivalry', 'hub': 'isis',
        'label': 'Islamic State vs al-Qaeda on the same ground',
        'requires': ['rival_contest'],
        'supports': [],
        'when': '2015 - present',
        'what_happened': (
            'In Somalia, al-Shabaab (al-Qaeda) has fought the Islamic State\'s local branch since that branch '
            'split away in 2015. In the Sahel, JNIM (al-Qaeda) and the Islamic State\'s Sahel branch coexisted '
            'for years -- researchers called it the "Sahelian exception" -- before open fighting broke out in '
            '2019-2020.'),
        'readings': [
            'Outbidding: rivals compete for recruits and money with bigger, bloodier attacks -- civilians pay.',
            'Defection: one side\'s negotiations or losses push its hardliners to the other.',
            'Turf war: the two fight each other, which can briefly lower attacks on the state.',
        ],
        'tell_apart': ('Outbidding raises attacks on civilians and the state; a turf war raises clashes between '
                       'the groups themselves.'),
        'not_implied': 'Rivalry does not mean either group is weakening overall.',
        'watch': ['Reported clashes between the two groups', 'Defections of commanders',
                  'Talks between al-Qaeda affiliates and governments (Sahel juntas, Mogadishu)'],
        'source_url': '',
    },

    # ── HIZBALLAH ───────────────────────────────────────────────────
    {
        'id': 'hz_rebuild_abroad', 'hub': 'hizballah',
        'label': 'Hizballah quiet at home, busy abroad: the rebuilding pattern',
        'requires': ['hz_abroad_lit', 'hz_home_quiet'],
        'supports': [],
        'when': '2011 (finance) and 2024-2025 (after the war)',
        'what_happened': (
            'In February 2011 the US Treasury named the Lebanese Canadian Bank a primary money-laundering concern '
            'for moving funds for a network it tied to Hizballah, including proceeds routed through West Africa\'s '
            'used-car trade. After the 2024 war and the fall of Assad in December 2024 cut the land route through '
            'Syria, reporting described the group leaning harder on cash couriers and networks abroad.'),
        'readings': [
            'Rebuilding: money, recruitment and procurement move outward while the group lies low at home -- a '
            'long-term strategy, not a short-term move.',
            'Pressure displacement: squeezed in Lebanon (disarmament, finance controls), the network shifts '
            'activity to where it is less watched.',
        ],
        'tell_apart': 'Rebuilding shows up as finance and logistics stories; displacement as enforcement at home.',
        'not_implied': 'Activity abroad does not mean attack planning abroad.',
        'watch': ['US Treasury designations (Latin America, West Africa)', 'Tri-Border Area arrests and seizures',
                  'Cash seizures at Beirut airport', 'Flights and finance links with Venezuela'],
        'source_url': 'https://en.wikipedia.org/wiki/Lebanese_Canadian_Bank',
    },
    {
        'id': 'hz_home_and_abroad', 'hub': 'hizballah',
        'label': 'Hizballah lit at home AND abroad: the retaliation-abroad precedent',
        'requires': ['hz_abroad_lit', 'hz_home_lit'],
        'supports': [],
        'when': '1992 and 1994',
        'what_happened': (
            'In February 1992 Israel killed Hizballah\'s secretary-general Abbas al-Musawi; the next month the '
            'Israeli embassy in Buenos Aires was bombed, and in July 1994 the AMIA Jewish community centre. '
            'Argentine prosecutors and courts attributed both to Hizballah, acting for Iran; both deny it.'),
        'readings': [
            'Network-wide mobilisation during a confrontation at home -- the precedent that makes the Tri-Border '
            'Area matter.',
            'Separate stories: a finance case abroad that coincides with tension at home.',
        ],
        'tell_apart': 'Mobilisation shows up as security alerts and arrests abroad; a finance case as designations.',
        'not_implied': 'The precedent does not mean an attack abroad is planned or likely now.',
        'watch': ['Security alerts for Israeli and Jewish sites in Latin America', 'Tri-Border Area arrests'],
        'source_url': 'https://en.wikipedia.org/wiki/AMIA_bombing',
    },
]


# ════════════════════════════════════════════════════════════════════
# CONDITIONS
# ════════════════════════════════════════════════════════════════════
def _lit(wheel):
    return {sp.get('country') for sp in (wheel.get('spokes') or [])
            if sp.get('state') == 'lit' and not sp.get('link_only')
            and sp.get('node_class') not in ('peer', 'patron', 'rival', 'sub_hub')}


def _reporting(wheel, country):
    for sp in (wheel.get('spokes') or []):
        if sp.get('country') == country:
            return sp.get('state') in ('lit', 'dark')
    return False


def conditions_from_panel(panel, today=None):
    """{hub: set(conditions)} from a convergence panel (resident_wheels +
    contested_spokes). Never raises."""
    out = {}
    try:
        wheels = {w.get('hub'): w for w in (panel or {}).get('resident_wheels', []) if w.get('readable', True)}
        rivals = {c.get('country') for c in (panel or {}).get('contested_spokes', []) if c.get('rival_contest')}
        ramadan = _in_ramadan(today)

        isw = wheels.get('isis')
        if isw:
            lit = _lit(isw)
            c = set()
            africa = [x for x in lit if x in AFRICA_PROVINCES]
            if len(africa) >= 2:
                c.add('multi_province_africa')
            if sum(1 for x in KARRAR_TRIANGLE if x in lit) >= 2 and 'somalia' in lit:
                c.add('karrar_triangle')
            for x in ('somalia', 'mozambique', 'drc'):
                if x in lit:
                    c.add('%s_lit' % x)
            if lit & {'syria', 'iraq'}:
                c.add('core_lit')
            if ((isw.get('breadth') or {}).get('span') or 0) >= 2:
                c.add('span_multi_region')
            if rivals:
                c.add('rival_contest')
            if ramadan:
                c.add('ramadan_window')
            out['isis'] = c

        hz = wheels.get('hizballah')
        if hz:
            lit = _lit(hz)
            c = set()
            if lit - HZ_NEAR:
                c.add('hz_abroad_lit')
            if HZ_HOME in lit:
                c.add('hz_home_lit')
            elif _reporting(hz, HZ_HOME):
                c.add('hz_home_quiet')          # reporting and quiet -- never "unread"
            out['hizballah'] = c
    except Exception as e:
        print('[network_patterns] conditions failed: %s' % str(e)[:120])
    return out


def match_patterns(panel, today=None):
    """Matched patterns, strongest first. Each carries the lit countries so the
    prose can name them."""
    conds = conditions_from_panel(panel, today)
    wheels = {w.get('hub'): w for w in (panel or {}).get('resident_wheels', [])}
    out = []
    for p in PATTERNS:
        have = conds.get(p['hub']) or set()
        if not all(r in have for r in p['requires']):
            continue
        sup = [s for s in p.get('supports', []) if s in have]
        lit = sorted(_lit(wheels.get(p['hub']) or {}))
        if p['hub'] == 'hizballah':
            lit = [x for x in lit if x == HZ_HOME or x not in HZ_NEAR]   # the front is not "abroad"
        out.append({
            'id': p['id'], 'hub': p['hub'], 'label': p['label'], 'when': p['when'],
            'strength': 'strong' if (not p.get('supports') or len(sup) >= 2) else 'partial',
            'conditions_met': sorted(set(p['requires']) | set(sup)),
            'lit_now': lit,
            'what_happened': p['what_happened'], 'readings': p['readings'],
            'tell_apart': p.get('tell_apart', ''), 'not_implied': p['not_implied'],
            'watch': p.get('watch', []), 'source_url': p.get('source_url', ''),
            'as_of': PATTERNS_AS_OF,
        })
    out.sort(key=lambda m: (m['strength'] != 'strong', -len(m['conditions_met'])))
    return out

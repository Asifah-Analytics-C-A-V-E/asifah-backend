"""
fingerprint_links.py -- Asifah Analytics -- Middle East backend only
v1.0.0 -- 27 December 2026.

THE MISSING WIRE. Seven Butterfly chains in convergence_registry.py never fired,
and not because the world was quiet. The Iran, China, Russia, Japan and Taiwan
trackers write what these chains need into the shared fingerprints. The chains
looked for it among the regions' published signals, where nobody puts it.

This file says which fingerprint fields each chain needs, and reads them.

WHAT A LIT CHAIN DOES: it adds one card at L3 to the global page. It never goes
above L3, never counts as news from several regions, and never lifts a country or
the world level. A neighbour's words alone do not lift anybody (Dec 24 2026 rule).
A fingerprint older than 24 hours, or with no date, does not count.

RETIRED chains could never fire: no tracker anywhere writes their trigger.
Congo cobalt and Morocco phosphate moved to supply_chains.py, which reads news.

COPYRIGHT (c) 2025-2026 Asifah Analytics. All rights reserved.
"""

from datetime import datetime, timezone

__version__ = '1.0.0'

MAX_AGE_H = 24
LEVEL = 3          # the level a field must reach, and the most a card may show
PRIORITY = 9

# id: how many fields must be lit, the fields (tracker, field, name), axis, headline, what it means
LINKS = {
    'financial_system_fragmentation': (2, [
        ('iran', 'iran_dedollarization_level', 'Iran'), ('china', 'china_mfa_dedollarization_level', 'China'), ('russia', 'russia_dedollarization_level', 'Russia')],
        ['economic', 'diplomatic'], '{who} push trade outside the US dollar at the same time',
        'Officials in {who} are talking about payment systems that avoid the US dollar. US sanctions work through the dollar, so they bite less on trade that does not use it. '
        'The dollar is still the main currency for world trade. This card reads what officials say, not how much trade has moved.'),
    'dedollarization_drumbeat': (1, [('china', 'china_yuan_internationalization_level', 'China')],
        ['economic', 'diplomatic'], "China's officials are pushing the yuan for world trade",
        "China wants more countries to pay in its own currency. That would make trade with China harder for US sanctions to reach. This card reads what officials say, not how much trade has moved."),
    'sanctions_evasion_cluster': (2, [
        ('iran', 'iran_gold_for_oil_level', 'Iran'), ('china', 'china_sanctions_facilitator_level', 'China'), ('russia', 'russia_shadow_fleet_level', 'Russia')],
        ['economic', 'diplomatic'], 'Reports of sanctions evasion are up in {who} at the same time',
        'The news names trade that avoids sanctions in {who} in the same period. Examples are oil paid for in gold, hidden tankers, and banks in third countries. '
        'Oil sold this way still reaches buyers, mostly in Asia, so it affects world supply and price.'),
    'arms_trade_realignment': (1, [('russia', 'russia_arms_export_level', 'Russia')],
        ['kinetic', 'diplomatic'], 'Russian weapons deals are prominent in the news',
        'Russia trades weapons with Iran and North Korea, and sells to other countries. Each deal can change a war or a balance of forces far from Russia. This card reads reports of deals. It does not confirm a delivery.'),
    'energy_bloc_consolidation': (1, [('iran', 'iran_opec_realignment_level', 'Iran')],
        ['economic', 'diplomatic'], "Iran's oil dealings with OPEC are prominent in the news",
        'OPEC countries agree how much oil to sell. When members leave or sell outside the deal, the group has less control over the price that everybody pays.'),
    'pla_pressure_japan_response': (2, [('china', 'outbound_max', 'China'), ('japan', 'outbound_max_level', 'Japan')],
        ['kinetic', 'diplomatic'], 'China raises pressure while Japan hardens its defense position',
        "Our China and Japan trackers both read L3 or higher in what each country says and does toward others. Japan hosts the largest group of US forces in Asia, so a dispute between the two would involve the United States."),
    'taiwan_alliance_convergence': (2, [('japan', 'taiwan_defense_active', 'Japan'), ('taiwan', 'us_alliance_level', 'Taiwan')],
        ['kinetic', 'diplomatic'], "Japan speaks of defending Taiwan while Taiwan and the US draw closer",
        "Japan's leaders speak of defending Taiwan, and our Taiwan tracker reads L3 or higher on US ties. China objects to both. Taiwan makes most of the world's advanced chips, so tension there reaches phone, car and computer makers everywhere."),
}

# Why each one cannot fire. They are taken out of the registry the readers walk.
RETIRED = {
    'cobalt_drc_active': 'moved to supply_chains.py (Congo, cobalt), which reads the news itself',
    'phosphate_food_security': 'moved to supply_chains.py (Morocco, phosphate), which reads the news itself',
    'diamonds_sanctions_regime': 'no tracker reads G7 diamond checks, and diamonds do not move other economies',
    'belt_and_road_resource_leverage': 'the global page already builds this card itself, under the same name',
}


def _fresh(fp, now):
    try:
        at = datetime.fromisoformat(str(fp.get('ts') or fp.get('updated_at')).replace('Z', '+00:00'))
        at = at if at.tzinfo else at.replace(tzinfo=timezone.utc)
        return -1 <= (now - at).total_seconds() / 3600 <= MAX_AGE_H
    except Exception:
        return False


def _lit(value):
    if isinstance(value, bool):
        return value
    try:
        return int(value or 0) >= LEVEL
    except Exception:
        return False


def _and(names):
    return names[0] if len(names) == 1 else '%s and %s' % (', '.join(names[:-1]), names[-1])


def state(chain_id, fingerprints, now=None):
    """None when the chain is not lit, else {'who', 'headline', 'detail', 'axes', 'level', 'priority'}."""
    link = LINKS.get(chain_id)
    if not link:
        return None
    now = now or datetime.now(timezone.utc)
    need, fields, axes, head, detail = link
    who = []
    for tracker, field, name in fields:
        fp = (fingerprints or {}).get(tracker)
        if isinstance(fp, dict) and _fresh(fp, now) and _lit(fp.get(field)):
            who.append(name)
    if len(who) < need:
        return None
    names = _and(who)
    return {'who': who, 'headline': head.replace('{who}', names), 'detail': detail.replace('{who}', names),
            'axes': axes, 'level': LEVEL, 'priority': PRIORITY}

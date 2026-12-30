"""
us_spoke_countries.py -- Asifah Analytics -- ME backend
v1.0.0 -- 24 December 2026

The US lines for the Middle East and North Africa: what kind of tie each one
is, and why it matters. us_spokes.py (shared) does the reading and grading.
Each tracker calls run('<country>', articles) once, on articles it already has.

`why` is shown to the reader under the headline. Facts were checked on
24 December 2026; a line that names a date should be read again when it ages.
"""
import us_spokes

COUNTRIES = {
    'iraq': {
        'node_class': 'contested_partner',
        'why': ('US troops finished leaving in September 2026, but Washington still trains and shares intelligence '
                'with Baghdad and still targets the Iran-backed militias inside Iraq. Both put pressure on Baghdad at home.'),
    },
    'syria': {
        'node_class': 're_engaging',
        'why': ('The last US troops left in April 2026. Washington has since made Damascus eligible for US military '
                'assistance, so the US tie now runs through the new government.'),
    },
    'yemen': {
        'node_class': 'adversary', 'plain_name': 'the Houthis in Yemen',
        'why': ('The US sanctions the Houthis as a terrorist organization and bombed them for seven weeks in 2025. '
                'What happens here reaches Red Sea shipping, Saudi Arabia and Israel.'),
    },
    'uae': {
        'node_class': 'security_partner',
        'why': ('US aircraft fly from Al Dhafra, and Abu Dhabi is a major buyer of US weapons. That makes the '
                'Emirates part of any US clash with Iran.'),
    },
    'lebanon': {
        'node_class': 'mediated_talks', 'mediates': True,
        'lines': {'talks': 'The US is mediating between Lebanon and Israel.'},
        'why': ('Washington brokered the June 2026 framework between Lebanon and Israel and sponsors the military talks. '
                'Israeli withdrawal and Hezbollah\u2019s weapons both turn on whether that channel holds.'),
    },
    'egypt': {
        'node_class': 'security_assistance',
        'why': ('Egypt receives about $1.3 billion a year in US military aid, tied to its peace with Israel. It also '
                'controls the Suez Canal and is a go-between on Gaza.'),
    },
    'qatar': {
        'node_class': 'base_host',
        'why': ('Al Udeid is the largest US base in the Middle East and the forward headquarters for US Central '
                'Command. Doha also talks to Hamas and Iran when Washington cannot.'),
    },
    'kuwait': {
        'node_class': 'base_host',
        'why': ('US forces use Camp Arifjan, Camp Buehring and Ali Al Salem Air Base. The bases protect Kuwait, and they are '
                'the reason that Iran and its partners in Iraq aim at it.'),
    },
    'oman': {
        'node_class': 'mediation', 'mediates': True,
        'lines': {'talks': 'Oman is a channel for messages between Washington and Tehran.'},
        'why': ('Oman carries messages between Washington and Tehran and sits on the Strait of Hormuz. When Muscat is '
                'busy, both sides are still talking.'),
    },
    'saudi_arabia': {
        'node_class': 'security_partner',
        'why': ('Riyadh is one of the largest buyers of US weapons and the biggest prize in US hopes for wider ties '
                'with Israel. Its oil, and its fight with the Houthis, reach world prices.'),
    },
    'israel': {
        'node_class': 'close_ally',
        'why': ('Israel is Washington\u2019s closest partner in the region. In November 2026 President Trump announced an end '
                'to US military aid, so watch whether support shifts to sales and joint programs or shrinks.'),
    },
    'libya': {
        'node_class': 'mediated_talks', 'mediates': True,
        'lines': {'talks': 'The US is pushing talks between Libya\u2019s eastern and western governments.'},
        'why': ('Washington wants Libya\u2019s rival armies under one command, which would limit Russia\u2019s hold in the '
                'east and T\u00fcrkiye\u2019s in the west and steady oil exports.'),
    },
}


def run(country, articles):
    """Write spoke:us:<country>. Never raises."""
    try:
        return us_spokes.update(country, articles, source='rhetoric_tracker_%s' % country, **COUNTRIES[country])
    except Exception as e:
        print('[US spokes] %s skipped: %s' % (country, str(e)[:120]))
        return None

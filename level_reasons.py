"""
level_reasons.py -- Asifah Analytics -- SHARED MODULE (the same file on the
Middle East and Europe backends)
v1.0.0 -- 24 December 2026

WHY A COUNTRY IS AT ITS LEVEL, in plain words, for the regional map panel, the
country cards and the regional summary. It follows the Asia module of the same
name (asifah-asia-backend PR #43).

The house rule: "Country X is at L3, which means that there is a
'confrontation' posture, and it's because of Y." The answer comes first, then
the reason, then the source. Short sentences, one idea in each, active voice,
common words (Minto order; ASD-STE100 style).

    Romania is at L3, a confrontation posture.
    The level comes from news on attacks on shipping off Sulina and the Danube mouth.
    Source: "Romania accuses Russia over Black Sea drone attacks on ships" (AFP).

    Saudi Arabia is at L3, a confrontation posture.
    Houthi threats against Saudi Arabia are rising. This week, the Houthis made
    5 separate threats. Their usual rate is about 1 a week. This pattern lifts
    Saudi Arabia to L3. A higher level needs an attack that two outlets report.

HOW IT STAYS HONEST
  * It reads only what the tracker saved with its result. No fetch, no scan.
  * The trackers here do not share one set of rules (Asia does), so it reads
    the result of each tracker's own rules: its threads (vectors, actors,
    fronts and the *_level numbers), each with the level the tracker gave it.
    The reason is the thread at the country's own level. A thread above the
    level is used only when none sits at it; then the level rule (level_gate)
    held the country lower, and the text says so.
  * When two or more threads at L2 or higher carry an L3 between them, the
    reason names them both: converging threads is what the level rule needs.
  * Each reason says only what the news is about ("the level comes from news
    on ..."). It never says more than the headline it cites: the source is a
    headline from that same thread, or none.
  * A neighbor's level never lifts a country (Dec 24 2026, SCORING_NOTES.md).
    Only Iran keeps its partner logic: it takes the levels of the groups it
    backs, and says so plainly. A floor (Ukraine's war) says so too.
  * Threats aimed at a country (rhetoric_pattern.py, saved as
    raw['rhetoric_pattern']): when a pattern of threats lifts the country,
    the pattern's own line is the reason; a watch flag adds one line.
  * Talks, mediation, ceasefires, allied anchors and calendar clocks are never
    the reason for a raised level. "Fewer stories than usual" is never a reason.
  * It changes no level. It reads the level the regional summary shows.

PUBLIC API
  build(theatre, raw, level, name=None, others=None)  -> dict or None
        {'level', 'label', 'lead', 'reason', 'source', 'headline', 'outlet',
         'url', 'thread', 'basis', 'lifted_by', 'text'}
  build_region({theatre: (raw, level, name)})         -> {theatre: dict}
        Two passes, so a lifted country can name its neighbor's reason.
Never raises.

COPYRIGHT (c) 2025-2026 Asifah Analytics. All rights reserved.
"""
import re
from datetime import datetime, timezone, timedelta

VERSION = '1.1.2'   # Dec 28 2026: a headline that only denies an attack is never the source | Dec 27 2026: two lines of news are about two subjects | 1.1.0: Dec 24 2026: no neighbor-level lifts; threats aimed at a country (rhetoric_pattern) | 1.0.1: a failed scan's scan_health note replaces the reason

# The site's ladder (level_gate.PLATFORM_LADDER), in lower case.
_WORD = {0: 'monitoring', 1: 'rhetoric', 2: 'warning', 3: 'confrontation', 4: 'coercion',
         5: 'active conflict', 6: 'red line breached'}

NAMES = {
    'uae': 'The UAE', 'uk': 'The UK', 'us': 'The US', 'saudi_arabia': 'Saudi Arabia',
    'baltics': 'The Baltic states', 'turkey': 'T\u00fcrkiye', 'lebanon': 'Lebanon', 'yemen': 'Yemen',
}
# Inside a sentence ("Iran's level lifts it", "it takes the UAE's").
_MID = {'uae': 'the UAE', 'uk': 'the UK', 'us': 'the US', 'baltics': 'the Baltic states'}


def display_name(theatre, name=None):
    if name and not name.isupper() and theatre not in NAMES:
        return name[:1].upper() + name[1:]
    t = str(theatre or '')
    return NAMES.get(t, t.replace('_', ' ').title())


def _mid(theatre, name=None):
    return _MID.get(theatre) or display_name(theatre, name)


# ── PARTNER LIFTS ──────────────────────────────────────────────────────────
# Dec 24 2026 (the user's rule, SCORING_NOTES.md): a neighbor's level no longer
# lifts any country. Iran alone keeps its partner logic (the IRGC directs the
# groups it backs), unchanged. 'own' = the fields of the country's own news;
# the level rests on the lift only when none of them reaches the level.
LIFTS = {
    'iran': {'cap': 4, 'field': 'proxy_activation_level', 'detail': ('proxy_activation_detail', 'elevated_proxies'),
             'own': ('irgc_direct_level', 'nuclear_level', 'domestic_level', 'regional_level')},
}
_PROXY_NAMES = {'yemen': 'Yemen', 'lebanon': 'Lebanon', 'iraq': 'Iraq', 'gaza': 'Gaza', 'west_bank': 'the West Bank',
                'syria': 'Syria'}
# Neighbor levels a tracker keeps as context. They are never a thread and
# never the reason for a level.
_CONTEXT_FIELDS = {
    'israel': {'iran_threat_level', 'hezbollah_threat_level', 'houthi_threat_level', 'syria_threat_level',
               'iraq_threat_level', 'threat_convergence_index'},
}
# A standing condition that holds a level up (level_gate floor).
_FLOORS = {'ukraine': 'Russia\u2019s war on Ukraine keeps it at L4 or higher.'}
_PLURAL = {'baltics'}

# ── THREAD TOPICS ──────────────────────────────────────────────────────────
# What each thread is about, as a noun phrase a general reader knows. The
# sentence is always "The level comes from news on <topic>." Keys are
# 'country:thread' or a bare thread id (used for any country). A *_level
# number is looked up without its '_level'. Spell it Hizballah.
TOPICS = {
    # Israel
    'israel:iran_threat': 'threats from Iran', 'israel:hezbollah_threat': 'Hizballah on Israel\u2019s northern border',
    'israel:houthi_threat': 'Houthi missiles and drones aimed at Israel', 'israel:hamas_gaza': 'Hamas and Gaza',
    'israel:west_bank_civil': 'the West Bank', 'israel:palestinian_financial_access': 'Palestinian banks, salaries and funds',
    'israel:syria_threat': 'Israel\u2019s border with Syria', 'israel:idf_military': 'the Israeli military',
    'israel:war_cabinet': 'the Israeli government\u2019s war decisions',
    'israel:annexation_bloc': 'Israeli ministers who call for annexing land',
    'israel:us_coordination': 'Israel\u2019s work with the US', 'israel:domestic_opposition': 'Israel\u2019s opposition and the hostage families',
    'israel:government_formation': 'efforts to form Israel\u2019s next government',
    'israel:coalition_durability': 'the strength of Israel\u2019s coalition',
    'israel:alert': 'rocket and missile alerts in Israel', 'israel:ballistic': 'missile fire at Israel',
    'israel:northern_front': 'fighting on Israel\u2019s northern border', 'israel:asymmetric': 'attacks in Gaza and the West Bank',
    'israel:strike_posture': 'Israeli threats or plans to strike', 'israel:annexation': 'calls to annex land',
    # Iran
    'iran:khamenei': 'statements by Iran\u2019s Supreme Leader', 'iran:irgc': 'Iran\u2019s Revolutionary Guard',
    'iran:irgc_direct': 'threats and orders from Iran\u2019s Revolutionary Guard', 'iran:iran_gov': 'Iran\u2019s government',
    'iran:iran_people': 'protests and public anger inside Iran', 'iran:hezbollah_iran': 'Iran\u2019s direction of Hizballah',
    'iran:houthi_iran': 'Iran\u2019s ties to the Houthis', 'iran:pmf_iran': 'Iran-backed militias in Iraq',
    'iran:china_iran_axis': 'China\u2019s support for Iran', 'iran:russia_iran_axis': 'Russia\u2019s support for Iran',
    'iran:israel_iran': 'Israel and Iran', 'iran:us_iran': 'the US and Iran', 'iran:nuclear': 'Iran\u2019s nuclear program',
    'iran:domestic': 'unrest inside Iran', 'iran:regional': 'Iran\u2019s pressure on its neighbors',
    'iran:iran_coordination': 'Iran\u2019s work with the armed groups it backs',
    'iran:hormuz': 'threats to shipping in the Strait of Hormuz',
    # Iraq
    'iraq:pmf_hashd': 'Iraq\u2019s Popular Mobilization Forces, mostly Iran-backed militias',
    'iraq:kataib': 'Kata\u2019ib Hizballah, an Iran-backed militia', 'iraq:sadr': 'Muqtada al-Sadr and his movement',
    'iraq:krg': 'the Kurdistan Region and its forces', 'iraq:iran_iraq': 'Iran\u2019s actions in Iraq',
    'iraq:us_centcom': 'US forces and strikes in Iraq', 'iraq:iraqi_gov': 'Iraq\u2019s government and security forces',
    'iraq:isis_iraq': 'Islamic State attacks in Iraq',
    # Lebanon (the tracker's own vectors; the wording of its level is PR #83's work)
    'lebanon:ground_ops': 'ground operations in Lebanon', 'lebanon:rockets': 'rocket fire and air strikes',
    'lebanon:crossborder': 'fire across the border between Israel and Lebanon',
    'lebanon:internal_fracture': 'the dispute between Hizballah and the Lebanese state',
    'lebanon:hezbollah_political': 'Hizballah\u2019s politicians', 'lebanon:hezbollah_military': 'Hizballah\u2019s armed wing',
    'lebanon:iran_lebanon': 'Iran\u2019s role in Lebanon', 'lebanon:israel_lebanon': 'Israel and Lebanon',
    'lebanon:lebanese_government': 'the Lebanese government', 'lebanon:unifil': 'the UN force in south Lebanon',
    'lebanon:syria_border': 'Lebanon\u2019s border with Syria',
    # Yemen
    'yemen:strike_saudi': 'Houthi strikes on Saudi Arabia', 'yemen:strike_israel': 'Houthi strikes on Israel',
    'yemen:strike_uae': 'Houthi strikes on the UAE', 'yemen:strike_us': 'Houthi strikes on US forces',
    'yemen:direct_strike': 'Houthi missile and drone strikes', 'yemen:maritime': 'Houthi attacks on ships at sea',
    'yemen:ground': 'ground fighting inside Yemen', 'yemen:somaliland': 'the Houthis and Somaliland',
    'yemen:inbound_saudi': 'Saudi strikes in Yemen', 'yemen:inbound_israel': 'Israeli strikes in Yemen',
    'yemen:inbound_us': 'US strikes in Yemen', 'yemen:houthis': 'the Houthis', 'yemen:usa': 'the US and Yemen',
    'yemen:israel': 'Israel and the Houthis', 'yemen:ksa': 'Saudi Arabia and the Houthis', 'yemen:uae': 'the UAE in Yemen',
    'yemen:iran': 'Iran and the Houthis', 'yemen:yemen_govt': 'Yemen\u2019s government forces',
    # Syria
    'syria:hts': 'Syria\u2019s government in Damascus', 'syria:sdf': 'the Kurdish-led SDF in the northeast',
    'syria:sna': 'Turkish-backed armed groups in the north', 'syria:israel': 'Israel and Syria',
    'syria:isis': 'Islamic State attacks in Syria', 'syria:iran_proxies': 'Iran-backed groups in Syria',
    'syria:turkey': 'T\u00fcrkiye in Syria', 'syria:us_envoy': 'the US envoy and US forces in Syria',
    # Libya
    'libya:gnu_tripoli': 'the government in Tripoli', 'libya:lna_hor': 'Haftar\u2019s forces in the east',
    'libya:unsmil': 'the UN mission in Libya', 'libya:russia_africacorps': 'Russian forces in Libya',
    'libya:turkey_libya': 'T\u00fcrkiye in Libya', 'libya:egypt_uae_libya': 'Egypt and the UAE in Libya',
    'libya:italy_eu_libya': 'Italy and the EU in Libya', 'libya:ground_ops': 'fighting on the ground in Libya',
    'libya:rockets': 'rocket and air attacks in Libya', 'libya:crossborder': 'Libya\u2019s borders',
    'libya:internal_fracture': 'splits between Libya\u2019s rival governments',
    # Egypt
    'egypt:gulf_defence': 'Egypt\u2019s support for the defense of Saudi Arabia',
    'egypt:suez_red_sea': 'shipping in the Suez Canal and the Red Sea', 'egypt:bread_balance': 'bread prices and Egypt\u2019s money troubles',
    'egypt:southern_flank': 'Sudan\u2019s war and the Nile', 'egypt:eastern_flank': 'Gaza, Sinai and gas from Israel',
    'egypt:western_flank': 'Libya, on Egypt\u2019s western border',
    # Oman
    'oman:omani_regime': 'the Sultan and his court', 'oman:omani_security': 'Oman\u2019s police and security services',
    'oman:external_threats_inbound': 'threats to Oman from abroad', 'oman:succession_watch': 'the Omani succession',
    'oman:ports_energy': 'Oman\u2019s ports, oil and gas', 'oman:hormuz_omani_waters': 'the Strait of Hormuz and Omani waters',
    # Qatar
    'qatar:hamas_gaza_file': 'Qatar\u2019s role on Gaza and Hamas', 'qatar:emir_leadership': 'Qatar\u2019s Emir',
    'qatar:qatarenergy_lng': 'Qatar\u2019s gas fields and gas exports', 'qatar:gas_infrastructure': 'Qatar\u2019s gas fields and gas exports',
    'qatar:iran_qatar': 'Iran and Qatar', 'qatar:al_udeid_us': 'the US air base at Al Udeid',
    'qatar:base_posture': 'foreign military bases in Qatar', 'qatar:turkey_qatar': 'T\u00fcrkiye\u2019s forces in Qatar',
    'qatar:gcc_relations': 'disputes among the Gulf states', 'qatar:gcc_cohesion': 'disputes among the Gulf states',
    # Kuwait
    'kuwait:iran': 'attacks and threats by Iran and its partners', 'kuwait:militias': 'armed groups in Iraq that Iran backs', 'kuwait:us': 'US forces in Kuwait',
    'kuwait:answer': 'Kuwait\u2019s answer to the attacks', 'kuwait:baghdad': 'the border with Iraq', 'kuwait:gulf': 'the Gulf states and Kuwait\u2019s partners',
    'kuwait:oil': 'Kuwait\u2019s oil, power and water', 'kuwait:home': 'the state at home in Kuwait',
    'kuwait:pressure': 'attacks and threats on Kuwait', 'kuwait:response': 'Kuwait, its neighbors and its partners', 'kuwait:economy': 'Kuwait\u2019s oil, power and water',
    # Saudi Arabia
    'saudi_arabia:kinetic_inbound': 'attacks on Saudi Arabia', 'saudi_arabia:houthi_yemen': 'the Houthis and Saudi Arabia',
    'saudi_arabia:energy_infrastructure': 'attacks or threats to Saudi oil sites',
    'saudi_arabia:aramco_energy': 'Saudi oil sites and Aramco', 'saudi_arabia:saudi_mod_airdefense': 'Saudi air defense',
    'saudi_arabia:royal_court_mbs': 'Crown Prince Mohammed bin Salman', 'saudi_arabia:vision2030_domestic': 'Saudi Arabia\u2019s plans at home',
    'saudi_arabia:domestic_transformation': 'Saudi Arabia\u2019s plans at home', 'saudi_arabia:gcc_saudi': 'Saudi Arabia and the Gulf states',
    'saudi_arabia:mecca_pact_turkiye': 'T\u00fcrkiye\u2019s defense pact with Saudi Arabia',
    'saudi_arabia:mecca_pact_pakistan': 'Pakistan\u2019s defense pact with Saudi Arabia',
    'saudi_arabia:guarantor_response': 'the Saudi defense pact with T\u00fcrkiye and Pakistan',
    'saudi_arabia:egypt_support': 'Egypt\u2019s support for Saudi Arabia', 'saudi_arabia:opec_policy': 'Saudi oil output',
    'saudi_arabia:iran_saudi': 'Iran and Saudi Arabia', 'saudi_arabia:accords_normalization': 'Saudi ties with Israel',
    'saudi_arabia:normalization_watch': 'Saudi ties with Israel', 'saudi_arabia:palestinian_file': 'the Saudi position on a Palestinian state',
    'saudi_arabia:us_saudi': 'US security ties with Saudi Arabia', 'saudi_arabia:us_security_anchor': 'US security ties with Saudi Arabia',
    # UAE
    'uae:kinetic_inbound': 'attacks on the UAE', 'uae:houthi_uae': 'Houthi threats to the UAE',
    'uae:uae_leadership_mbz': 'the UAE\u2019s president', 'uae:uae_mod_airdefense': 'the UAE\u2019s air defense',
    'uae:israel_uae_axis': 'UAE ties with Israel', 'uae:israel_axis': 'UAE ties with Israel', 'uae:iran_uae_dual': 'Iran and the UAE',
    'uae:iran_dual': 'Iran and the UAE', 'uae:adnoc_energy': 'the UAE\u2019s oil and gas', 'uae:dp_world_ports': 'the UAE\u2019s ports',
    'uae:economic_hub': 'the UAE\u2019s trade and money flows', 'uae:us_uae': 'US ties with the UAE',
    # Russia
    'russia:ground_ops': 'Russia\u2019s ground war in Ukraine', 'russia:gnd': 'Russia\u2019s ground war in Ukraine',
    'russia:nato_flank': 'Russian pressure on NATO\u2019s eastern members', 'russia:nat': 'Russian pressure on NATO\u2019s eastern members',
    'russia:nuclear': 'Russian nuclear threats', 'russia:nuc': 'Russian nuclear threats', 'russia:arctic': 'Russian forces in the Arctic',
    'russia:arc': 'Russian forces in the Arctic', 'russia:hybrid': 'sabotage, spying and cyber attacks blamed on Russia',
    'russia:hyb': 'sabotage, spying and cyber attacks blamed on Russia', 'russia:drone_incursion': 'Russian drones in other countries\u2019 airspace',
    'russia:black_sea': 'Russia and the Black Sea', 'russia:russia_military': 'the Russian military',
    'russia:russia_government': 'the Kremlin', 'russia:russia_gov': 'the Kremlin', 'russia:ukraine': 'Russia and Ukraine',
    'russia:nato_alliance': 'Russia and NATO', 'russia:united_states': 'Russia and the US', 'russia:baltic_flank': 'Russia and the Baltic states',
    'russia:arctic_watch': 'Russian forces in the Arctic', 'russia:belarus': 'Russia and Belarus',
    'russia:russia_iran_axis': 'Russia\u2019s support for Iran', 'russia:russia_shadow_fleet': 'Russia\u2019s shadow fleet of oil tankers',
    # Ukraine
    'ukraine:russia_pressure': 'Russian attacks on Ukraine', 'ukraine:russia': 'Russian attacks on Ukraine',
    'ukraine:nato_track': 'NATO and Western help for Ukraine', 'ukraine:us_vector': 'US help and pressure on Ukraine',
    'ukraine:us': 'US help and pressure on Ukraine', 'ukraine:crimea_posture': 'Crimea', 'ukraine:drone_diplomacy': 'Ukraine\u2019s drone deals abroad',
    'ukraine:ukrainian_government': 'the Ukrainian government', 'ukraine:ukrainian_armed_forces': 'the Ukrainian armed forces',
    'ukraine:russian_forces_in_ukraine': 'Russian forces in Ukraine', 'ukraine:us_government': 'the US government and Ukraine',
    'ukraine:nato_western_support': 'Western military help for Ukraine', 'ukraine:defense_industrial_base': 'arms production for Ukraine',
    'ukraine:occupied_territories_signals': 'the occupied parts of Ukraine',
    # Greece
    'greece:turkey_axis': 'Greece and T\u00fcrkiye', 'greece:migration_frontline': 'migrants at Greece\u2019s borders',
    'greece:domestic_pressure': 'pressure on the Greek government at home', 'greece:eu_anchor': 'Greece and the EU',
    'greece:nato_us': 'NATO and US forces in Greece', 'greece:regional_alignment': 'Greece\u2019s partners in the region',
    # Moldova
    'moldova:russia_pressure': 'Russian pressure on Moldova', 'moldova:russia': 'Russian pressure on Moldova',
    'moldova:moldovan_government': 'Moldova\u2019s government', 'moldova:russia_inbound': 'Russian pressure on Moldova',
    'moldova:transnistria': 'Transnistria, the Russian-backed breakaway region', 'moldova:gagauzia': 'Gagauzia, a pro-Russian region',
    'moldova:interference_shor': 'vote-buying and interference by the Shor network', 'moldova:energy_complex': 'Moldova\u2019s gas and power',
    # Poland
    'poland:hybrid_tempo': 'sabotage, spying and cyber attacks in Poland', 'poland:casualty_tripwire': 'attacks in Poland that could kill people',
    'poland:cohabitation': 'the dispute between Poland\u2019s president and government', 'poland:russia_spoke': 'Russian pressure on Poland',
    'poland:ukraine_wedge': 'disputes between Poland and Ukraine', 'poland:instrumentalized_migration': 'migrants pushed across the Belarus border',
    'poland:logistics_spine': 'Poland\u2019s role as the supply route to Ukraine', 'poland:polish_government': 'Poland\u2019s government',
    'poland:polish_presidency': 'Poland\u2019s president', 'poland:security_services': 'Poland\u2019s security services',
    'poland:russian_pressure': 'Russian pressure on Poland', 'poland:belarus_vector': 'Belarus and Poland',
    'poland:ukraine_relations': 'Poland and Ukraine', 'poland:airspace_strikes': 'drones and missiles over Poland',
    # Belarus
    'belarus:russia_spoke': 'Russia\u2019s use of Belarus', 'belarus:lukashenko_regime': 'Lukashenko\u2019s government',
    'belarus:russian_forces_in_belarus': 'Russian forces in Belarus', 'belarus:belarusian_opposition': 'the Belarusian opposition',
    'belarus:nato_border_states': 'Belarus and its NATO neighbors', 'belarus:iran_belarus_axis': 'Belarus and Iran',
    'belarus:china_belarus_axis': 'Belarus and China', 'belarus:ukraine_border_signals': 'Belarus\u2019s border with Ukraine',
    # T\u00fcrkiye
    'turkey:lebanon_vector': 'T\u00fcrkiye\u2019s growing role in Lebanon', 'turkey:mirror_friction': 'T\u00fcrkiye and Israel',
    'turkey:projection_node': 'T\u00fcrkiye\u2019s forces abroad', 'turkey:turkish_presidency': 'President Erdo\u011fan',
    'turkey:turkish_mfa_defense': 'T\u00fcrkiye\u2019s foreign and defense ministries', 'turkey:turkish_state_media': 'T\u00fcrkiye\u2019s state media',
    'turkey:turkish_opposition': 'T\u00fcrkiye\u2019s opposition', 'turkey:israel_on_turkey': 'Israel\u2019s view of T\u00fcrkiye',
    'turkey:nato_western_track': 'T\u00fcrkiye and NATO', 'turkey:east_alignment_track': 'T\u00fcrkiye\u2019s ties with Russia and China',
    'turkey:black_sea_straits': 'the Black Sea and the Turkish Straits',
    # Azerbaijan
    'azerbaijan:turkey_axis': 'Azerbaijan and T\u00fcrkiye', 'azerbaijan:russia_rupture': 'the break between Azerbaijan and Russia',
    'azerbaijan:iran_friction': 'Azerbaijan and Iran', 'azerbaijan:israel_axis': 'Azerbaijan and Israel',
    'azerbaijan:armenia_corridor': 'the planned transit route across southern Armenia',
    'azerbaijan:domestic_legitimacy': 'the government in Baku', 'azerbaijan:us_broker': 'the US role in the peace deal with Armenia',
    # Armenia
    'armenia:russia_pressure': 'Russian pressure on Armenia', 'armenia:westward_drift': 'Armenia\u2019s turn toward the EU and the US',
    'armenia:tripp_corridor': 'the planned transit route across southern Armenia', 'armenia:iran_buffer': 'Armenia and Iran',
    'armenia:armenian_government': 'Armenia\u2019s government', 'armenia:opposition_bloc': 'Armenia\u2019s opposition',
    'armenia:church_state_axis': 'the dispute between the church and the government',
    'armenia:azerbaijan_counterparty': 'Azerbaijan and the peace treaty', 'armenia:russia_inbound': 'Russian pressure on Armenia',
    'armenia:iran_inbound': 'Armenia and Iran', 'armenia:us_eu_anchor': 'Armenia\u2019s ties with the US and the EU',
    # Kazakhstan
    'kazakhstan:commodity_convergence': 'prices for Kazakhstan\u2019s oil, metals and grain',
    'kazakhstan:domestic_tripwire': 'unrest inside Kazakhstan', 'kazakhstan:middle_corridor': 'the trade route across the Caspian Sea',
    'kazakhstan:russia_levers': 'Russian pressure on Kazakhstan', 'kazakhstan:china_dual_track': 'China and Kazakhstan',
    'kazakhstan:kazakh_government': 'Kazakhstan\u2019s government', 'kazakhstan:domestic_pressure': 'unrest inside Kazakhstan',
    'kazakhstan:russia_inbound': 'Russian pressure on Kazakhstan', 'kazakhstan:china_inbound': 'China and Kazakhstan',
    'kazakhstan:corridor_logistics': 'the trade route across the Caspian Sea',
    # Cyprus
    'cyprus:turkey_posture': 'T\u00fcrkiye\u2019s stance on Cyprus', 'cyprus:trnc_politics': 'the Turkish Cypriot north',
    'cyprus:green_line': 'the UN buffer zone', 'cyprus:eez_maritime': 'disputes over Cyprus\u2019s waters and gas',
    'cyprus:eez': 'disputes over Cyprus\u2019s waters and gas', 'cyprus:settlement_track': 'talks to reunite Cyprus',
    'cyprus:iran_hezbollah_threat': 'threats to Cyprus from Iran or Hizballah', 'cyprus:iran_hezbollah': 'threats to Cyprus from Iran or Hizballah',
    'cyprus:trnc': 'the Turkish Cypriot north',
    # Hungary
    'hungary:hungary_government': 'Hungary\u2019s government', 'hungary:hungary_opposition': 'Orb\u00e1n and his party',
    'hungary:hungary_accountability': 'cases against officials of the former government',
    'hungary:orban_international': 'Orb\u00e1n\u2019s work abroad', 'hungary:china_investment': 'Chinese factories in Hungary',
    'hungary:hungary_eu_track': 'Hungary and the EU', 'hungary:hungary_russia_axis': 'Hungary and Russia',
    'hungary:hungary_ukraine_track': 'Hungary and Ukraine',
    # Greenland
    'greenland:us_pressure': 'US pressure on Greenland', 'greenland:greenland_inuit': 'Greenland\u2019s own leaders',
    'greenland:denmark_nato': 'Denmark and NATO', 'greenland:russia_arctic': 'Russia in the Arctic',
    'greenland:china_observer': 'China in the Arctic',
    # Shared ids, any country
    'hybrid': 'sabotage, spying and cyber attacks', 'airspace': 'drones and aircraft in the country\u2019s airspace',
}
# Engine trackers (UK, Romania, the Baltic states, Bulgaria, Finland) carry
# their own plain topic for each vector ('vectors_meta'); that wins.

# Threads that are not pressure threads, and keys that are not threads.
_CALMING = ('anchor', 'diplomat', 'mediation', 'deesc', 'de_esc', 'ceasefire', 'peace', 'green', 'stability',
            'resilience', 'cohesion_ok', 'talks', 'negotiat', 'normalization_track', 'turkey_normalization')
_CLOCKS = ('_clock', '_calendar', '_window', '_season')
_NOT_THREADS = {
    'so_what', 'red_lines', 'green_lines', 'diplomatic_track', 'delta', 'interpretation', 'articles_by_source',
    'source_counts', 'rumint', 'dyad_read', 'cross_theater_fingerprints', 'cross_theater_signals',
    'cross_theater_boosts', 'contradiction_flags', 'corpus_health', 'compound_layers', 'compound_convergence',
    'levels', 'spoke_reads', 'wheel_convergence', 'patron_subtags', 'raw', 'level_gate', 'level_explainer',
    'scan_cadence', 'spoke_fingerprint', 'framework_gates', 'gaza_framework_gates', 'l5_gate', 'alerts_24h',
    'proxy_activation_detail', 'strike_window', 'extras', 'alignment_drift', 'vectors_meta', 'vector_scores',
    'vector_levels', 'level_reason', 'greece_verifier_line', 'regime_signals', 'tempo', 'rhetoric_pattern',
}
_NOT_LEVEL_FIELDS = re.compile(
    r'^(?:theatre|theater|overall|composite|platform|peak|raw|max|display|target|baseline|previous|inbound_max|'
    r'outbound_max|influence|threat|green|dominant|escalation|regime_signals_max|volume|peak_vector|peak_wheel)'
    r'|_raw$|^level$|ceasefire')
_BOXES = ('vectors', 'actors', 'actor_results', 'actor_summaries', 'fronts', 'spokes', 'axes', 'lanes')
_INT_FIELDS = ('level', 'escalation_level', 'max_escalation_level', 'max_level', 'current_level', 'rung')
_BAND = {'quiet': 0, 'off': 0, 'none': 0, 'dormant': 0, 'baseline': 0, 'normal': 0, 'low': 0, 'stable': 0,
         'holding': 0, 'watch': 1, 'rhetorical': 1, 'friction': 1, 'tilting': 1, 'drifting': 1, 'approaching': 1,
         'contested': 2, 'simmering': 2, 'elevated': 2, 'warning': 2, 'strained': 2, 'high': 3, 'active': 3,
         'fracturing': 3, 'eroding': 3, 'acute': 4, 'severe': 4, 'critical': 4, 'breached': 4, 'rupture': 4,
         'surge': 5, 'conflict': 5, 'war': 5}
_ENGINE_BAND = {'low': 0, 'normal': 1, 'elevated': 2, 'high': 3, 'surge': 4}

_SOCIAL = ('t.me/', 'telegram', 'reddit', 'bsky', 'bluesky', 'twitter.com', 'x.com/')
_FEEDS = re.compile(r'^(?:googlenews|google news|gnews|gdelt|rss|newsapi|brave|bing|feed|web|unknown)\b', re.I)
_NONLATIN = re.compile(r'[\u0400-\u04ff\u0590-\u05ff\u0600-\u06ff\u3040-\u30ff\u3400-\u9fff\uac00-\ud7af]')
_LEADS = re.compile(r"^\s*(?:[(\[](?:LEAD|LD|URGENT|BREAKING|WATCH|VIDEO|UPDATED?)[)\]]|"
                    r"(?:BREAKING|WATCH|VIDEO|EXCLUSIVE|UPDATED?|LIVE NEWS)\s*[:|])\s*", re.I)
_DOUBT = re.compile(r"\b(?:den(?:y|ies|ied)|reject\w*|dismiss\w*|alleged\w*|fact.?check|rumou?r)\b", re.I)
_NAMES = {'reuters': 'Reuters', 'ap': 'AP', 'afp': 'AFP', 'afp.com': 'AFP', 'bbc': 'BBC', 'dw': 'DW', 'dw.com': 'DW',
          'aljazeera.com': 'Al Jazeera', 'timesofisrael.com': 'The Times of Israel', 'kyivindependent.com': 'The Kyiv Independent'}


# ── small helpers ──────────────────────────────────────────────────────────
def _s(x):
    if isinstance(x, dict):
        x = x.get('name')
    return ' '.join(str(x or '').split())


def _int(v):
    if isinstance(v, bool):
        return None
    if isinstance(v, (int, float)):
        return int(v)
    return None


def _calming(name):
    n = str(name).lower()
    return any(w in n for w in _CALMING) or n.endswith(_CLOCKS) or n.endswith('_corroboration')


def _date(v):
    if isinstance(v, (int, float)) and not isinstance(v, bool) and v > 1e9:
        return datetime.fromtimestamp(v / 1000 if v > 1e12 else v, timezone.utc)
    t = str(v or '').strip()
    if len(t) < 8:
        return None
    try:
        d = datetime.fromisoformat(t.replace('Z', '+00:00'))
    except ValueError:
        try:
            from email.utils import parsedate_to_datetime
            d = parsedate_to_datetime(t)
        except Exception:
            return None
    return d if d.tzinfo else d.replace(tzinfo=timezone.utc)


def outlet(item):
    """The paper's own name, never a feed's label."""
    title = _s(item.get('title') or item.get('headline'))
    tail = title.rsplit(' - ', 1)[1].strip() if ' - ' in title else ''
    own = _s(item.get('outlet')) or _s(item.get('source'))
    if own and not _FEEDS.match(own) and 'google' not in own.lower():
        name = own
    elif tail and len(tail) <= 60 and len(tail.split()) <= 6:
        name = tail
    else:
        host = re.sub(r'^https?://(?:www\.|en\.|m\.)?', '', _s(item.get('url') or item.get('link'))).split('/')[0]
        name = '' if 'google' in host else host
    name = re.sub(r'^Telegram @', '', name)
    return _NAMES.get(name.lower(), name)


def _headline(item):
    t = _LEADS.sub('', _s(item.get('title') or item.get('headline') or item.get('article_title')))
    if ' - ' in t:
        head, tail = t.rsplit(' - ', 1)
        if head and len(tail) <= 60 and len(tail.split()) <= 6:
            t = head
    first = re.match(r"(.{40,}?[a-z)]{3})\. [A-Z]", t)         # a post: its first sentence is the headline
    t = first.group(1) if first else t
    t = re.split(r'\s+https?://', t)[0].strip()
    return t if len(t) <= 150 else t[:150].rsplit(' ', 1)[0].rstrip(' ,;:') + '\u2026'


def _articles(node, depth=0, out=None):
    """Every article saved under one thread."""
    out = [] if out is None else out
    if depth > 5 or len(out) > 80:
        return out
    if isinstance(node, dict):
        title = node.get('title') or node.get('headline') or node.get('article_title')
        if isinstance(title, str) and title.strip() and (node.get('url') or node.get('link') or node.get('source')
                                                        or node.get('outlet')):
            out.append(node)
            return out
        for k, v in node.items():
            if isinstance(v, (dict, list)) and k not in ('lenses', 'relief', 'mooted'):
                _articles(v, depth + 1, out)
    elif isinstance(node, list):
        for v in node[:40]:
            _articles(v, depth + 1, out)
    return out


def _denial(title):
    """The headline only denies an attack ("chemical reaction, not Israeli strike, led to factory fire")
    and reports no other one, so it can not be the source of a level (Dec 28 2026, strike_denials.py)."""
    try:
        import strike_denials
        for rest in (strike_denials.without_denied(title), strike_denials.without_denied_attack(title)):
            if rest != title and not strike_denials._REAL.search(rest):
                return True
        return False
    except Exception:
        return False


def _best_article(arts, level, now):
    """The headline to quote: a dated, recent, non-social report, the one the
    tracker itself scored highest first."""
    def rank(a):
        when = next((_date(a.get(f)) for f in ('published', 'publishedAt', 'published_at', 'pubDate', 'date',
                                                 'seendate') if _date(a.get(f))), None)
        fresh = bool(when and timedelta(days=-1) <= now - when <= timedelta(days=7))
        own = _int(a.get('escalation_level'))
        link = (_s(a.get('url') or a.get('link')) + ' ' + _s(a.get('source'))).lower()
        title = _s(a.get('title') or a.get('headline'))
        return (fresh, own is None or own >= min(level, 3), not any(s in link for s in _SOCIAL),
                not _NONLATIN.search(title), not _DOUBT.search(title), len(title) <= 160,
                own or 0, when or datetime.min.replace(tzinfo=timezone.utc))
    arts = [a for a in arts if isinstance(a, dict) and _s(a.get('title') or a.get('headline'))
            and not _denial(_s(a.get('title') or a.get('headline')))]
    if not arts:
        return None
    best = max(arts, key=rank)
    r = rank(best)
    return best if r[0] or r[2] else None                       # never a stale social post alone


# ── threads ────────────────────────────────────────────────────────────────
def _engine(raw):
    return isinstance(raw.get('vectors_meta'), list) and isinstance(raw.get('actor_summaries'), dict)


def _level_of(v, engine=False):
    if isinstance(v, dict):
        for f in _INT_FIELDS:
            n = _int(v.get(f))
            if n is not None:
                return n
        for f in ('band', 'state', 'status', 'posture', 'threat_band', 'level'):
            w = v.get(f)
            if isinstance(w, str) and w.strip().lower() in (_ENGINE_BAND if engine else _BAND):
                return (_ENGINE_BAND if engine else _BAND)[w.strip().lower()]
        return None
    n = _int(v)
    if n is not None:
        return n
    if isinstance(v, str):
        return (_ENGINE_BAND if engine else _BAND).get(v.strip().lower())
    return None


def threads(theatre, raw):
    """[(id, level, articles, name, kind)] for every pressure thread in the result."""
    out, seen = [], set()
    engine = _engine(raw)
    lift = LIFTS.get(theatre, {})
    lift_fields = ({f for _, f in lift.get('from', ())} | ({lift['field']} if lift.get('field') else set())
                   | _CONTEXT_FIELDS.get(theatre, set()))

    def add(tid, lv, arts, name='', kind='vector'):
        tid = str(tid)
        if lv is None or tid in seen or _calming(tid) or tid in _NOT_THREADS:
            return
        seen.add(tid)
        out.append((tid, max(0, min(6, lv)), arts, name, kind))

    if engine:
        meta = {m.get('id'): m for m in raw['vectors_meta'] if isinstance(m, dict)}
        summ = raw['actor_summaries']
        for vid, word in (raw.get('vector_levels') or {}).items():
            m = meta.get(vid) or {}
            arts = []
            for aid in m.get('actors') or []:
                a = summ.get(aid) or {}
                arts += [i for t in a.get('tripwires') or [] if t.get('grade') == 'corroborated'
                         for i in t.get('items') or []]
                arts += a.get('top_articles') or []
            add(vid, _level_of(word, True), arts, m.get('plain') or '')
        return out
    for box in _BOXES:
        for tid, node in (raw.get(box) or {}).items() if isinstance(raw.get(box), dict) else []:
            if isinstance(node, dict):
                add(tid, _level_of(node), _articles(node), _s(node.get('name') or node.get('label')),
                    'actor' if box in ('actors', 'actor_results', 'actor_summaries', 'spokes') else 'vector')
    vl = raw.get('vector_levels') if isinstance(raw.get('vector_levels'), dict) else {}
    for k, v in vl.items():
        node = raw.get(k) if isinstance(raw.get(k), dict) else {}
        add(k, _level_of(v), _articles(node), '')
    for k, v in raw.items():
        if k in _NOT_THREADS or k in _BOXES:
            continue
        if isinstance(v, dict) and k not in lift_fields:
            lv = _level_of(v)
            if lv is not None:
                add(k, lv, _articles(v), _s(v.get('name') or v.get('label')))
        elif k.endswith('_level') and k not in lift_fields and not _NOT_LEVEL_FIELDS.search(k):
            if k == 'alert_level' and theatre != 'israel':
                continue
            add(k[:-6], _level_of(v), [], '')
    return out


def topic(theatre, tid, name=''):
    t = TOPICS.get('%s:%s' % (theatre, tid)) or TOPICS.get('%s:%s' % (theatre, re.sub(r'_max$', '', tid)))
    if t:
        return t
    if name and len(name) <= 80 and name[0].islower():          # an engine tracker's own plain phrase
        return name
    return TOPICS.get(tid)


def _pick(theatre, raw, level, now):
    """(basis, [(topic, article, tid)]) for the threads behind the level."""
    ths = [t for t in threads(theatre, raw) if topic(theatre, t[0], t[3])]
    if not ths or level < 2:
        return None, []

    keys = list(TOPICS)

    def order(t):
        # A rule's own thread (a vector, a front, a *_level number) before an
        # actor's tally; then one with a recent headline to quote; then more news.
        art = _best_article(t[2], t[1], now)
        key = '%s:%s' % (theatre, t[0])
        return (t[4] == 'vector', art is not None, len(t[2]), -keys.index(key) if key in keys else -9999)
    pool = [a for t in threads(theatre, raw) if t[1] >= min(level, 2) for a in t[2]]

    def one(t):
        tp = topic(theatre, t[0], t[3])
        art = _best_article(t[2], t[1], now)
        if art is None:
            # A rule's thread often keeps no headlines of its own. Borrow one
            # from another hot thread only when it is about the same thing.
            art = _best_article([a for a in pool if _about(a, tp)], t[1], now)
        return tp, art, t[0]

    at = sorted([t for t in ths if t[1] == level], key=order, reverse=True)
    if at:
        return 'thread', [one(at[0])]
    above = sorted([t for t in ths if t[1] > level], key=lambda t: (t[1],) + order(t), reverse=True)
    if above:
        return 'held', [one(above[0])]
    if level >= 3:
        below = sorted([t for t in ths if 2 <= t[1] < level], key=lambda t: (t[1],) + order(t), reverse=True)
        # Dec 27 2026: two lines of news must be about two subjects. Qatar's gas
        # company and the gas line it feeds are one, and the reason named it twice.
        by_topic = {}
        for t in below:
            by_topic.setdefault(topic(theatre, t[0], t[3]), t)
        if len(below) >= 2:
            return 'converging', [one(t) for t in list(by_topic.values())[:2]]
    return None, []


_STOP = {'news', 'this', 'that', 'with', 'from', 'their', 'there', 'about', 'against', 'into', 'over', 'across',
         'between', 'calls', 'plans', 'other', 'country', 'countries', 'role', 'ties', 'forces', 'government'}


def _stems(text):
    words = re.findall(r"[a-z]+", str(text or '').lower().replace('\u2019s', ''))
    return {w[:5] for w in words if len(w) >= 4 and w not in _STOP}


def _about(article, tp):
    """True when a headline shares the topic's key words (two, or the only one)."""
    want = _stems(tp)
    have = _stems(article.get('title') or article.get('headline'))
    return bool(want) and len(want & have) >= min(2, len(want))


def _lift(theatre, raw, level, others):
    """(sentences, neighbor ids) when the level rests on a neighbor's level."""
    spec = LIFTS.get(theatre)
    name = display_name(theatre)
    if theatre == 'oman':
        # Dec 24 2026: only reads aimed at Oman still lift it, to L2 at most
        # (Iranian threats against Salalah, pressure on the Dhofar border).
        boosts = [b for b in raw.get('cross_theater_boosts') or [] if isinstance(b, str)
                  and not b.startswith('Context, no lift')]
        acts = raw.get('actors') if isinstance(raw.get('actors'), dict) else {}
        ext = _level_of(acts.get('external_threats_inbound') or {}) or 0
        own = max([_level_of(v) or 0 for k, v in acts.items() if k != 'external_threats_inbound'
                   and not _calming(k)] or [0])
        if level == 2 and boosts and ext >= 2 and own < 2:
            what = []
            if any('Salalah' in b for b in boosts):
                what.append('Iranian threats against Salalah')
            if any('Yemen border' in b for b in boosts):
                what.append('pressure on Oman\u2019s border with Yemen')
            return (['The level comes from %s.' % (_join(what) or 'threats aimed at Oman'),
                     'A read from another tracker can lift Oman to L2 at most.'], [])
        return None
    if not spec:
        return None
    if spec.get('field'):
        lv = _int(raw.get(spec['field'])) or 0
        box = raw
        for k in spec.get('detail', ()):
            box = box.get(k) if isinstance(box, dict) else {}
        src = sorted(((n, _int(v) or 0) for n, v in (box or {}).items()), key=lambda x: -x[1])
        src = [(n, v) for n, v in src if v >= level]
    else:
        src = sorted(((n, _int(raw.get(f)) or 0) for n, f in spec['from']), key=lambda x: -x[1])
        src = [(n, v) for n, v in src if v >= level]
        lv = src[0][1] if src else 0
    own = max([_int(raw.get(f)) or 0 for f in spec.get('own', ())] or [0])
    if level < 1 or not src or min(lv, spec['cap']) < level or own >= level:
        return None
    top = src[0]
    words = ['%s %s it.' % (_join(["%s\u2019s" % _PROXY_NAMES.get(n, _mid(n)) for n, _ in src[:3]]),
                            'level lifts' if len(src[:3]) == 1 else 'levels lift'),
             '%s takes %s, up to L%d.' % (name, 'the levels of the groups it backs' if theatre == 'iran'
                                          else 'its neighbors\u2019 levels', spec['cap'])]
    nb = (others or {}).get(top[0]) or {}
    why = nb.get('topics')
    words.append('%s %s at L%d%s.' % (_PROXY_NAMES.get(top[0], display_name(top[0])),
                                      'are' if top[0] in _PLURAL else 'is', top[1],
                                      ' because of news on %s' % why[0] if why else ''))
    return words, [n for n, _ in src]


def _lifts(who):
    if not who:
        return 'A neighbor\u2019s level lifts it.'
    return '%s %s it.' % (_join(["%s\u2019s" % _mid(w) for w in who]), 'level lifts' if len(who) == 1 else 'levels lift')


def _join(xs):
    xs = [x for x in xs if x]
    if not xs:
        return ''
    return xs[0] if len(xs) == 1 else ', '.join(xs[:-1]) + ' and ' + xs[-1]


def _cap1(t):
    return t[:1].upper() + t[1:] if t else t


# ── the reason ─────────────────────────────────────────────────────────────
def build(theatre, raw, level, name=None, others=None, now=None):
    try:
        return _build(theatre, raw if isinstance(raw, dict) else {}, int(level or 0), name, others,
                      now or datetime.now(timezone.utc))
    except Exception as e:
        print('[Level reasons] %s skipped: %s' % (theatre, str(e)[:120]))
        return None


def _build(theatre, raw, level, name, others, now):
    level = max(0, min(6, level))
    word = _WORD[level]
    who = display_name(theatre, name)
    be = 'are' if theatre in _PLURAL else 'is'
    lead = ('%s %s at L0. The scan is running.' % (who, be) if level == 0 else
            '%s %s at L6. A red line is breached.' % (who, be) if level == 6 else
            '%s %s at L%d, %s %s posture.' % (who, be, level, 'an' if word[0] in 'aeiou' else 'a', word))
    # A failed or nearly empty scan (scan_health.py): its own sentence takes the
    # reason's place, so the page never explains a level from a scan that failed.
    _ex = raw.get('level_explainer') if isinstance(raw.get('level_explainer'), dict) else {}
    _sh = _ex.get('scan_health') if isinstance(_ex.get('scan_health'), dict) else {}
    if _s(_sh.get('note')):
        note = _s(_sh.get('note'))
        return {'level': level, 'label': word, 'lead': '', 'reason': note, 'source': '', 'headline': '',
                'outlet': '', 'url': '', 'thread': '', 'topics': [], 'basis': 'scan_health', 'lifted_by': [],
                'text': note, 'version': VERSION}
    gate = raw.get('level_gate') if isinstance(raw.get('level_gate'), dict) else {}
    held = bool(gate.get('held')) and (_int(gate.get('raw_level')) or 0) > level
    parts, item, basis, lifted, tops, tids = [], None, '', [], [], []

    if level == 0:
        parts.append('No report shows pressure above normal this week.')
        basis = 'quiet'
    else:
        floor = _int(gate.get('floor'))
        if theatre in _FLOORS and (floor is None or level <= floor):
            parts.append(_FLOORS[theatre])
            basis = 'floor'
        rp = raw.get('rhetoric_pattern') if isinstance(raw.get('rhetoric_pattern'), dict) else {}
        # Dec 27 2026: a leader's exit that set the level is the reason (leader_exit.py).
        fell, fell_too = None, ''
        try:
            import leader_exit
            fell, fell_too = leader_exit.reason(raw, level), leader_exit.also(raw, level)
        except Exception:
            pass
        by_pattern = not fell and bool(rp.get('lifted')) and level == _int(rp.get('lift')) and bool(_s(rp.get('page_line')))
        got = None if by_pattern or fell else _lift(theatre, raw, level, others)
        if fell:
            parts, basis, item = [fell[0]], 'leader_exit', fell[1]
        elif by_pattern:
            # A pattern of threats aimed at the country set the level.
            parts.append(_s(rp.get('page_line')))
            basis = basis or 'rhetoric_pattern'
            item = next((st for r in (rp.get('actors') or {}).values() if isinstance(r, dict)
                         and r.get('flag') == 'pattern' for st in r.get('statements') or []), None)
        elif got:
            parts += got[0]
            lifted = got[1]
            basis = basis or 'lift'
        else:
            how, picked = _pick(theatre, raw, level, now)
            if picked:
                tops = [p[0] for p in picked]
                tids = [p[2] for p in picked]
                item = next((p[1] for p in picked if p[1]), None)
                if how == 'converging' and len(tops) == 2:
                    parts.append('Two lines of news point the same way. The level comes from news on %s, and on %s.'
                                 % (tops[0], tops[1]))
                else:
                    parts.append('The level comes from news on %s.' % tops[0])
                basis = basis or how
        if not parts and level == 1:
            parts.append('Reports show talk, but no new threat or act this week.')
            basis = 'talk'
        if not parts:
            parts.append('This week\u2019s reports together set the level. No single story stands out.')
            basis = 'composite'
            ex = raw.get('level_explainer') if isinstance(raw.get('level_explainer'), dict) else {}
            if ex.get('headline'):
                item = {'title': ex['headline'], 'outlet': ex.get('outlet')}
        if held and level >= 2 and basis != 'rhetoric_pattern':
            parts.append('The level rule holds %s at L%d until more reports back a higher level.' % (
                _mid(theatre, name), level))
        if fell_too:
            parts.append(fell_too)
        if basis != 'rhetoric_pattern' and rp.get('flag') in ('watch', 'pattern') and _s(rp.get('short_line')):
            parts.append(_s(rp.get('short_line')))
    head = _headline(item) if item else ''
    paper = outlet(item) if item else ''
    source = 'Source: \u201c%s\u201d%s.' % (head.rstrip('.'), ' (%s)' % paper if paper else '') if head else ''
    url = _s(item.get('url') or item.get('link')) if item else ''
    reason = ' '.join(parts)
    return {'level': level, 'label': word, 'lead': lead, 'reason': reason, 'source': source, 'headline': head,
            'outlet': paper, 'url': url if url.startswith('https://') and 'news.google.com' not in url else '',
            'thread': tids[0] if tids else '', 'topics': tops, 'basis': basis, 'lifted_by': lifted,
            'text': ' '.join(x for x in (lead, reason, source) if x), 'version': VERSION}


def build_region(entries, now=None):
    """{theatre: (raw, level, name)} -> {theatre: reason}. A lifted country
    names its neighbor's own reason, so neighbors are built first."""
    now = now or datetime.now(timezone.utc)
    first = {t: build(t, *e, now=now) for t, e in entries.items()}
    out = {}
    for t, e in entries.items():
        if (first.get(t) or {}).get('lifted_by'):
            out[t] = build(t, *e, others={k: v for k, v in first.items() if v}, now=now) or first[t]
        else:
            out[t] = first[t]
    return out

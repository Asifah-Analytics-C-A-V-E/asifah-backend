"""
Lebanon Humanitarian Data Module v1.2.0
March 2026 (v1.2.0: October 31 2026; data refresh December 22 2026)

Dec 22 2026 -- DATA REFRESH ONLY (no logic change)
  * Casualties: MoPH 4,390 killed / 12,429 wounded since 2 March (5 Nov 2026).
  * Displacement headline: UNHCR "nearly 300,000" still displaced (20 Nov 2026).
  * Health care: WHO 216 attacks, 135 deaths, 416 injuries in 2026 (7 Dec 2026);
    UN peacekeeper deaths since 2 March now 7 (Serbian peacekeeper, 4 Jun 2026).
  * Food security: new IPC analysis (11 Nov 2026) -- 1.05M in Phase 3+ for
    Sep 2026 - Feb 2027, projected 1.15M by mid-2027. status is 'current' again.
  * Appeal successor: Lebanon Response Plan 2027 ($1.78bn, endorsed 10 Dec 2026).

v1.2.0 -- Oct 31 2026 (REFRESH + "CURRENT" vs "PEAK")
  * Figures refreshed from OCHA / UN (30 Oct 2026), IOM via Al Jazeera
    (13 Sep 2026), Lebanese MoPH (19 Jul 2026) and FEWS NET (Sep 2026 -
    Jan 2027). The block had sat at 30 Aug (61 days, "stale").
  * NEW displacement['headline'] = the number a consumer should quote NOW
    (currently displaced, with its date). The ME BLUF had been quoting
    total_displaced_registered -- the April PEAK (1.0M) -- as if current,
    and the plain-language voice repeated it. Peak and current are now
    separate, labelled fields.
  * The April-August IPC projection and the March-August Flash Appeal have
    LAPSED: each block now carries status 'lapsed' / 'closed' plus its
    successor (FEWS NET outlook; Lebanon Humanitarian Fund allocation), so a
    consumer can stop quoting the old numbers in the present tense.
  * Return is not recovery: ~970,000 returned by late October, many to
    demolished or occupied villages (50+ villages held beyond the ceasefire
    line; demolitions ongoing). The "returned" count measures location, not
    housing -- the note says so.
  All keys from v1.1.0 are kept (the stability page reads them).

Fetches humanitarian crisis data from:
  - IOM DTM API v3 (displacement/IDP tracking - DYNAMIC)
  - ReliefWeb API (OCHA flash updates - DYNAMIC)
  - Static reference data (casualties, shelters, healthcare - updated manually)

Provides a unified /api/lebanon/humanitarian endpoint for the Lebanon
stability page humanitarian dashboard cards.

Env vars required:
  - DTM_API_KEY: IOM DTM API v3 subscription key
  - RELIEFWEB_APPNAME: ReliefWeb-approved app name (API v2). Unset = ReliefWeb skipped quietly.
  - UPSTASH_REDIS_REST_URL: Redis cache URL
  - UPSTASH_REDIS_REST_TOKEN: Redis cache token
"""

import os
import json
import requests
from flask import request, jsonify
from datetime import datetime, timezone

# ========================================
# CONFIGURATION
# ========================================

DTM_API_KEY = os.environ.get('DTM_API_KEY')
DTM_BASE_URL = 'https://dtmapi.iom.int/v3'

# Dec 2026: ReliefWeb v1 is off. Calls go through reliefweb_v2 (API v2,
# appname from the RELIEFWEB_APPNAME env var, quiet skip while it's unset).
import reliefweb_v2

# Redis (shared with main lebanon_stability.py)
# Both spellings: Render has the short one, and reading only the long one meant
# this cache was never used (found Dec 26 2026).
UPSTASH_URL = os.environ.get('UPSTASH_REDIS_REST_URL') or os.environ.get('UPSTASH_REDIS_URL')
UPSTASH_TOKEN = os.environ.get('UPSTASH_REDIS_REST_TOKEN') or os.environ.get('UPSTASH_REDIS_TOKEN')
HUMANITARIAN_CACHE_KEY = 'lebanon_humanitarian'

# ========================================
# DTM API — IDP DISPLACEMENT DATA
# ========================================

def fetch_dtm_displacement():
    """
    Fetch Lebanon IDP data from IOM DTM API v3.
    Returns country-level and governorate-level displacement figures.
    """
    if not DTM_API_KEY:
        print("[DTM] ⚠️ No DTM_API_KEY configured")
        return None

    headers = {
        'Ocp-Apim-Subscription-Key': DTM_API_KEY,
        'Accept': 'application/json'
    }

    result = {
        'source': 'IOM DTM API v3',
        'source_url': 'https://dtm.iom.int/lebanon',
        'fetched_at': datetime.now(timezone.utc).isoformat(),
        'country_level': None,
        'governorate_level': [],
        'error': None
    }

    # Try country-level (Admin 0) data
    try:
        print("[DTM] Fetching Lebanon country-level IDP data...")
        params = {
            'CountryName': 'Lebanon',
            'FromReportingDate': '2025-01-01',
            'ToReportingDate': datetime.now().strftime('%Y-%m-%d')
        }
        response = requests.get(
            f'{DTM_BASE_URL}/displacement/admin0',
            headers=headers,
            params=params,
            timeout=15
        )

        if response.status_code == 200:
            data = response.json()
            if data and len(data) > 0:
                latest = sorted(data, key=lambda x: x.get('reportingDate', ''), reverse=True)
                if latest:
                    most_recent = latest[0]
                    result['country_level'] = {
                        'total_idps': most_recent.get('numPresentIdpInd', 0),
                        'reporting_date': most_recent.get('reportingDate', ''),
                        'round_number': most_recent.get('roundNumber', ''),
                        'operation': most_recent.get('operation', ''),
                        'displacement_reason': most_recent.get('displacementReason', ''),
                        'males': most_recent.get('numberMales', 0),
                        'females': most_recent.get('numberFemales', 0),
                    }
                    print(f"[DTM] ✅ Country-level: {most_recent.get('numPresentIdpInd', 0):,} IDPs (Round {most_recent.get('roundNumber', '?')})")
            else:
                print("[DTM] Country-level: No data returned")
        else:
            print(f"[DTM] Country-level: HTTP {response.status_code}")

    except Exception as e:
        result['error'] = f"DTM country-level error: {str(e)[:200]}"
        print(f"[DTM] ❌ Country-level error: {str(e)[:200]}")

    # Try governorate-level (Admin 1) data
    try:
        print("[DTM] Fetching Lebanon governorate-level IDP data...")
        params = {
            'CountryName': 'Lebanon',
            'FromReportingDate': '2025-01-01',
            'ToReportingDate': datetime.now().strftime('%Y-%m-%d')
        }
        response = requests.get(
            f'{DTM_BASE_URL}/displacement/admin1',
            headers=headers,
            params=params,
            timeout=15
        )

        if response.status_code == 200:
            data = response.json()
            if data and len(data) > 0:
                admin1_latest = {}
                for entry in data:
                    admin1 = entry.get('admin1Name', 'Unknown')
                    date = entry.get('reportingDate', '')
                    if admin1 not in admin1_latest or date > admin1_latest[admin1].get('reportingDate', ''):
                        admin1_latest[admin1] = entry

                for admin1, entry in sorted(admin1_latest.items()):
                    result['governorate_level'].append({
                        'governorate': admin1,
                        'idps': entry.get('numPresentIdpInd', 0),
                        'reporting_date': entry.get('reportingDate', ''),
                        'round': entry.get('roundNumber', ''),
                    })

                total_gov = sum(g['idps'] for g in result['governorate_level'])
                print(f"[DTM] ✅ Governorate-level: {len(result['governorate_level'])} governorates, {total_gov:,} total IDPs")
        else:
            print(f"[DTM] Governorate-level: HTTP {response.status_code}")

    except Exception as e:
        print(f"[DTM] Governorate-level error: {str(e)[:200]}")

    return result


# ========================================
# RELIEFWEB API — OCHA FLASH UPDATES
# ========================================

def fetch_reliefweb_updates():
    """
    Fetch latest OCHA Flash Updates for Lebanon from ReliefWeb API.
    Returns the most recent reports with key humanitarian data.
    """
    result = {
        'source': 'ReliefWeb API (OCHA)',
        'source_url': 'https://reliefweb.int/country/lbn',
        'fetched_at': datetime.now(timezone.utc).isoformat(),
        'reports': [],
        'error': None
    }

    if not reliefweb_v2.enabled():
        result['error'] = reliefweb_v2.note()
        return result

    try:
        print("[ReliefWeb] Fetching Lebanon flash updates...")
        search_params = {
            'query[value]': 'Lebanon flash update escalation hostilities',
            'query[operator]': 'AND',
            'sort[]': 'date:desc',
            'limit': 5,
            'fields[include][]': ['title', 'date.created', 'url_alias', 'source.name'],
        }

        response = reliefweb_v2.post(params=search_params, timeout=15, tag='Lebanon')
        if response is None:
            result['error'] = reliefweb_v2.note()
            return result

        if response.status_code == 200:
            data = response.json()
            reports = data.get('data', [])

            for report in reports[:5]:
                fields = report.get('fields', {})
                result['reports'].append({
                    'title': fields.get('title', ''),
                    'date': fields.get('date', {}).get('created', ''),
                    'url': reliefweb_v2.report_url(fields),
                    'source': fields.get('source', [{}])[0].get('name', 'OCHA') if fields.get('source') else 'OCHA',
                })

            print(f"[ReliefWeb] ✅ Found {len(result['reports'])} reports")
        else:
            print(f"[ReliefWeb] HTTP {response.status_code}")
            result['error'] = f"HTTP {response.status_code}"

    except Exception as e:
        result['error'] = str(e)[:200]
        print(f"[ReliefWeb] ❌ Error: {str(e)[:200]}")

    return result


# ========================================
# STATIC HUMANITARIAN DATA
# (Updated manually from OCHA Flash Updates)
# ========================================

# Last updated: March 24, 2026
# Sources:
#   OCHA Flash Update #10, March 19, 2026
#   OCHA Flash Update #9, March 16, 2026
#   OCHA Flash Update #8, March 12-13, 2026
#   DRM Unit / Lebanese PM Office daily report, March 21, 2026
#   MoPH via The Intercept, mid-March 2026
#   OCHA Security Council briefing (Tom Fletcher), March 10, 2026
#   OCHA Flash Appeal Lebanon March-May 2026, launched March 13, 2026
#   IOM global displacement update, March 2026

STATIC_HUMANITARIAN = {
    'last_manual_update': '2026-12-22',
    'data_period': 'March 2 – December 2026 (ceasefire nominally in effect since Apr 17; Israeli forces hold 50+ villages in the south, with strikes and house demolitions continuing)',
    'note': 'Static figures compiled from OCHA Flash Update #22 (30 April 2026), Lebanese MoPH, WHO, IOM DTM, UN Women, UNIFIL, French MoD reporting. Seven UN peacekeepers were killed between 2 March and 4 June 2026 (an April 18 ambush, attributed to Hezbollah, killed 2 French peacekeepers; an Indonesian died April 24 of March wounds; a Serbian died 4 June). The UN force\'s mandate runs to Dec 31 2026 and its troops leave during 2027. Dec 22 2026 refresh: MoPH casualty total (5 Nov), UNHCR displacement (20 Nov), WHO health-care attacks (7 Dec), IPC analysis (11 Nov), LRP 2027 (10 Dec). Blocks without a newer source keep their own older as_of. Updated manually.',

    'casualties': {
        'killed': 4390,                      # MoPH Emergency Operations Center, cumulative 2 Mar - 5 Nov 2026 (latest dated MoPH total found Dec 22); was 4,328 (19 Jul)
        'injured': 12429,
        'killed_latest_reported': '4,390 (MoPH Emergency Operations Center via MTV Lebanon, 5 Nov 2026)',
        'children_killed': 253,
        'children_injured': 1036,
        'women_killed': 392,
        'women_injured': 1450,
        'rescue_workers_killed': 135,        # health care professionals killed ON DUTY since 2 March
        'rescue_workers_injured': 406,
        'april8_single_day_killed': 203,
        'april8_single_day_wounded': 1150,
        'idf_soldiers_killed_in_lebanon': 16,
        'civilians_killed_in_israel': 2,
        'source': 'Lebanese Ministry of Public Health Emergency Operations Center via MTV Lebanon, 5 Nov 2026 (4,390 killed / 12,429 wounded since 2 March; QNA reported 4,389 / 12,428 on 30 Oct). Sub-totals (children, women, rescue workers) are OLDER: OCHA Flash Update #41, 6 July 2026 -- no newer breakdown found',
        'source_url': 'https://www.mtv.com.lb/en/news/1755475',
        'as_of': '2026-11-05',
        'note': 'Cumulative since March 2, 2026. April 8 was the deadliest single day of the war — 203 killed, 1,150+ wounded in strikes on central Beirut without warning. April 29: 3 civil defence rescue workers killed in Tyre District (consecutive strikes on same building during rescue operation). 28 March: 9 rescue workers killed in single ambulance strike in Bint Jbeil; 3 journalists killed in Jezzine same day. Two civilians killed in Israel by Hezbollah attacks; 16 IDF soldiers died in Lebanon per Israel.'
    },

    'displacement': {
        # v1.2.0 -- THE NUMBER TO QUOTE NOW. Consumers: use this, not the peak.
        'headline': {
            'currently_displaced': 300000,            # "nearly 300,000" -- UNHCR, 20 Nov 2026 (was "more than 300,000", OCHA 30 Oct)
            'label': 'nearly 300,000 still displaced',
            'as_of': '2026-11-20',
            'source': 'UNHCR (spokesperson Babar Baloch) via Prensa Latina, 20 Nov 2026',
            'source_url': 'https://www.plenglish.com/news/2026/11/20/about-300000-people-remain-displaced-in-lebanon-despite-ceasefire/',
        },
        'total_displaced_registered': 1000000,        # PEAK figure (registered) — the crisis high-water mark, NOT current
        'peak_displaced_iom_estimate': 1200000,       # IOM estimate, April 2026 (via Al Jazeera, 13 Sep 2026)
        'currently_displaced': 300000,                # UNHCR, 20 Nov 2026 ("nearly 300,000"); OCHA 30 Oct "more than 300,000"; was 360K mid-Aug
        'returned_to_areas_of_origin': 970000,        # UN Spokesperson, 30 Oct 2026 ("close to 970,000"); was 860K mid-Aug
        'returned_as_of': '2026-10-30',
        'villages_held_by_israel': '50+ (Al Jazeera, 13 Sep 2026)',
        'collective_sites': '17,566 people in 184 sites (IOM, Sep 2026)',
        'total_displaced_pct_population': 20,          # at peak
        'in_government_shelters': 22000,              # mid-Aug — collapsed from 119K in April
        'shelters_opened': 430,                       # OCHA FU#41, 6 July
        'shelters_at_capacity': 'Operating at limits — fluid as ceasefire enables tentative returns',
        'cross_border_to_syria': 147823,              # IOM — since 1 March (latest IOM aggregate)
        'cross_border_to_jordan': 1800,               # unchanged from prior
        'previously_displaced_2024': 65000,
        'children_displaced': 300000,                  # initial appeal estimate; ~nearly 300K registered
        'pct_idps_outside_formal_shelter': 94,        # 22K of ~360K in collective shelters, mid-Aug
        'returns_since_ceasefire': '860,000 returned to areas of origin by mid-August; returns decelerating',
        'return_quality_caveat': (
            'RETURN IS NOT RECOVERY. UXO contamination affects homes, agricultural land and public '
            'infrastructure and is cited by OCHA as a major impediment to safe, voluntary and '
            'sustainable return. A returnee counted as no-longer-displaced may be living on their '
            'land rather than in their house. The return figure measures location, not shelter.'),
        'source': 'UNHCR via Prensa Latina (20 Nov 2026); UN News (7 Dec 2026); OCHA / UN News (30 Oct 2026); IOM via Al Jazeera (13 Sep 2026); UNHCR (mid-Aug 2026)',
        'source_urls': [
            'https://www.plenglish.com/news/2026/11/20/about-300000-people-remain-displaced-in-lebanon-despite-ceasefire/',
            'https://news.un.org/en/story/2026/12/1168946',
            'https://news.un.org/en/story/2026/10/1168713',
            'https://www.aljazeera.com/features/2026/9/13/how-israels-destruction-of-south-lebanon-is-making-displacement-permanent',
            'https://www.unocha.org/publications/report/lebanon/lebanon-flash-update-22-escalation-hostilities-lebanon-30-april-2026',
            'https://dtm.iom.int/lebanon',
            'https://www.unocha.org/publications/report/lebanon/lebanon-flash-update-19-escalation-hostilities-lebanon-20-april-2026',
        ],
        'as_of': '2026-11-20',
        'note': (
            'NOV 20 2026: UNHCR says nearly 300,000 people remain displaced despite the ceasefire and '
            'many families cannot return to destroyed homes. DEC 7 2026 (UN News, figures not attributed '
            'to a named agency): about 1.2 million displaced since March, around 900,000 returned to their '
            'homes, and an estimated 200,000 unable to return to villages near areas now controlled by the '
            'Israeli military. '
            'OCT 30 2026: OCHA says more than 300,000 people displaced since early March remain '
            'displaced and the crisis is "far from over"; close to 970,000 have returned. '
            'RETURN IS NOT RECOVERY: Israeli forces hold more than 50 villages in the south and '
            'house demolitions continue (UN human rights chief called for them to end), so many '
            'returnees are back on their land with no house to return to -- displacement in all but '
            'the count, and increasingly permanent (Al Jazeera, 13 Sep 2026). '
            'EARLIER: Peak displacement exceeded 1M (~20% of population). By mid-August ~860,000 had returned '
            'to areas of origin and ~360,000 remained displaced, of whom only ~22,000 are in collective '
            'shelters — meaning roughly 94% of the still-displaced are outside formal shelter, absorbed '
            'by host families, in unfinished buildings, or in informal sites. That absorption is invisible '
            'in shelter statistics and is a deteriorating rather than stable arrangement. '
            'CRITICALLY: the return figure counts people back on their land, not people back in housing. '
            'OCHA identifies UXO contamination of homes, agricultural land and public infrastructure as a '
            'major impediment to safe and sustainable return; damage to health facilities, water systems '
            'and electricity networks continues to constrain basic services in return areas. '
            'Returns decelerated through July.')
    },

    'shelters': {
        'total_shelters': 626,
        'at_full_capacity': 'Operating at variable capacity post-ceasefire',
        'capacity_percentage': None,                 # variable post-ceasefire
        'schools_as_shelters': 472,
        'children_education_affected': None,
        'school_aged_idps': None,
        'government_designated_sites': None,
        'source': 'OCHA Flash Update #22',
        'source_urls': [
            'https://www.unocha.org/publications/report/lebanon/lebanon-flash-update-22-escalation-hostilities-lebanon-30-april-2026',
        ],
        'as_of': '2026-04-30',
        'note': '626 collective shelters with 119,000+ IDPs as of April 30. 472 schools converted to shelters. 87% of IDPs outside formal shelters — with relatives, in unfinished buildings, or informal sites. UN Women has flagged elevated GBV, harassment, and exploitation risks in informal/host arrangements. Flash Appeal: $308.3M for March-May 2026 — only 38% funded ($117M received).'
    },

    'evacuation_orders': {
        'active_orders': True,
        'territory_covered_sqkm': 1470,
        'territory_pct_lebanon': 14,
        'areas': [
            'Entire area south of the Litani River (~850 sq km, 500,000+ people)',
            'Litani to Zahrani river zone (expanded order)',
            'Beirut Southern Suburbs — multiple orders since March 2',
            'Central Beirut neighborhoods — April 8 orders (without warning)',
            '110+ towns and locations near the Blue Line',
            'Tyre district including Palestinian camps',
            'Masnaa Border Crossing area (April 3-8, now reopened)',
        ],
        'source': 'OCHA Flash Update #22 / Lebanese Civil Defence / IDF statements',
        'source_url': 'https://www.unocha.org/publications/report/lebanon/lebanon-flash-update-22-escalation-hostilities-lebanon-30-april-2026',
        'as_of': '2026-04-30',
        'note': 'Displacement orders cover ~14% of Lebanese territory. Continued shelling, airstrikes, demolitions and movement restrictions reported particularly in southern Lebanon and parts of Nabatieh and Bekaa governorates despite April 17 ceasefire. Conditions have not enabled safe and sustained returns.'
    },

    'healthcare': {
        'health_workers_killed_since_mar2': 135,        # WHO SSA via UN News, 7 Dec 2026 ("since the beginning of 2026"); was 103 (30 Apr)
        'health_workers_injured_since_mar2': 416,       # same source; was 234
        'healthcare_attacks_since_mar2': 216,           # same source; was 131
        'hospitals_closed': 3,                          # "fully non-operational" -- WHO Lebanon Situation Update #26, 4 Jun 2026; was 6 closed (30 Apr)
        'hospitals_damaged': 17,                        # WHO Situation Update #26, 4 Jun 2026; was 15
        'phccs_closed': 51,
        'phccs_damaged': 7,
        'phccs_emergency_only': None,
        'iom_patients_reached': 5922,
        'iom_tb_screening': 3173,
        'unifil_peacekeepers_killed': 7,                # UN News, 4 Jun 2026: "seven UN peacekeepers killed in Lebanon since hostilities began on 2 March" (4 Indonesian + 2 French + 1 Serbian)
        'unifil_peacekeepers_killed_indonesian': 4,
        'unifil_peacekeepers_killed_french': 2,
        'unifil_peacekeepers_killed_serbian': 1,        # died 4 Jun 2026 (UN News); no later deaths found as of Dec 22
        'unifil_peacekeepers_wounded_recent': 5,        # 3 Ghanaian (early March) + 2 French still wounded post-April 18
        'unifil_breakdown': (
            '4 Indonesian peacekeepers killed in late March (Ett-Taibe + Bani Hayyan IED + Israeli tank fire); '
            'one Indonesian (Cpl. Rico Pramudia) died April 24 from March 29 wounds. '
            '2 French peacekeepers killed in April 18 Ghandouriyeh ambush attributed to Hezbollah '
            '(SSgt Florian Montorio at scene; Cpl Anicet Girardin died April 22 in Paris). '
            'Multiple Ghanaian peacekeepers wounded by Israeli missile strikes in early March. '
            'A Serbian peacekeeper died on 4 June 2026, bringing UN peacekeeper deaths since 2 March to seven (UN News).'
        ),
        'source': ('WHO surveillance of attacks on health care via UN News, 7 Dec 2026 (attacks, deaths, injuries); '
                   'WHO Lebanon Situation Update #26, 4 Jun 2026 (hospitals); UN News, 4 Jun 2026 (peacekeepers); '
                   'PHCC and IOM figures still OCHA Flash Update #22, 30 Apr 2026'),
        'source_url': 'https://news.un.org/en/story/2026/12/1168946',
        'as_of': '2026-12-07',
        'note': (
            'WHO has recorded 216 incidents of attacks on health care, with 135 deaths and 416 injuries, since the '
            'beginning of 2026 (UN News, 7 Dec 2026). Hospitals: 17 damaged, 3 fully non-operational '
            '(Bint Jbeil Public, Mays al-Jabal Public, Salah Ghandour) per WHO on 4 June 2026. '
            'PHCC figures (51 closed, 7 damaged) are still from 30 April -- no newer count found. '
            'SEVEN UN peacekeepers killed since 2 March 2026 (4 Indonesian + 2 French + 1 Serbian) — '
            'France had about 600 troops in the force in April, and Macron said on April 22 that France will stay in Lebanon after UNIFIL. '
            'UNIFIL\'s mandate ends on Dec 31, 2026 and its troops leave during 2027 (UN Security Council resolution 2844, Dec 18, 2026). '
            'Hezbollah blamed by France/UNIFIL/Israel for April 18 ambush; Hezbollah denies. '
            'Three Ghanaian peacekeepers wounded by Israeli missile strikes early March. '
            'IOM emergency transportation funding exhausted — critical service gap. '
            'The April 8 mass casualty event (203 killed, 1,150+ wounded in central Beirut) overwhelmed surviving facilities.'
        )
    },

    'food_security': {
        # Dec 22 2026 -- a successor IPC analysis (Sep 2026, published 11 Nov 2026)
        # replaces the lapsed April-August projection. The figures below are the
        # CURRENT period (Sep 2026 - Feb 2027); the mid-2027 projection is in the note.
        'status': 'current',
        'current_outlook': {
            'summary': ('Crisis (IPC Phase 3) expected in South, El-Nabatieh, Bekaa, '
                        'Baalbek-El Hermel, Akkar and Beirut; Stressed (Phase 2) in most of '
                        'North and Mount Lebanon. No population figure published.'),
            'period': 'September 2026 – January 2027',
            'source': 'FEWS NET Key Message Update, September 2026',
            'source_url': 'https://fews.net/middle-east-and-europe/lebanon',
            'as_of': '2026-09-30',
        },
        'people_in_ipc_phase3_or_above': 1050000,     # current period Sep 2026 - Feb 2027; was 1.24M (Apr-Aug 2026 projection)
        'people_ipc_phase3': None,                     # not reported separately in the Nov 2026 release
        'people_ipc_phase4': 52000,
        'people_ipc_phase5': None,                     # not reported in the Nov 2026 release
        'pct_population_food_insecure': 21,
        'period': 'September 2026 – February 2027 (current); projected 1.15M (24%) by mid-2027',
        'projection_expires': '2027-02-28',
        'projection_mid_2027_phase3_or_above': 1150000,
        'projection_mid_2027_phase4': 97000,
        'worst_districts': ['Conflict-affected districts of southern Lebanon', 'Akkar', 'Baalbek-Hermel'],
        'worst_district_pct': None,                    # not reported in the Nov 2026 release (was 55-65%, Apr 2026)
        'fuel_price_change': 'diesel +83%, gasoline +41%, cooking gas +27% (mid-Feb to mid-Apr 2026)',
        'driver': 'Escalation since March, displacement, livelihood disruption, affordability collapse, aid reduction',
        'source': 'IPC acute food insecurity analysis (Ministry of Agriculture with FAO, WFP and partners), conducted Sep 2026, released 11 Nov 2026',
        'source_url': 'https://lebanon.un.org/en/326124-food-insecurity-persists-lebanon-fragile-conditions-stall-recovery-efforts-new-analysis',
        'as_of': '2026-11-11',
        'projection_expiry_warning': (
            'THE CURRENT-PERIOD WINDOW CLOSES 28 FEBRUARY 2027. After that date the 1.05M figure is '
            'out of period; the mid-2027 projection (1.15M) applies until a successor IPC analysis is '
            'published. Absence of a successor is itself a gap to surface.'),
        'note': (
            'NOV 11 2026 IPC: 1.05M people (21% of the analysed population) in IPC Phase 3 or above for '
            'September 2026 - February 2027, including 52,000 in Phase 4 (Emergency). Projected to rise to '
            '1.15M (24%) by mid-2027, with Phase 4 almost doubling to 97,000. Lebanese residents: 686,000 '
            '(18%) now, 805,000 (21%) by mid-2027; Phase 3+ shares are 28% of long-staying Syrian refugees, '
            '35% of Palestine refugees and 45% of people who arrived from Syria after December 2024. Worst in '
            'conflict-affected southern districts, Akkar and Baalbek-Hermel. The analysis warns that stable '
            'food consumption does not mean households have recovered. '
            'EARLIER (Apr 29 2026 IPC update, projection window closed 31 Aug 2026): 1.24M people (~24% of the analysed population) projected at IPC Phase 3 (Crisis) or above '
            'for April–August 2026: 1.14M in Phase 3 and 101,000 in Phase 4 (Emergency); none in Phase 5. '
            'Up from 874,000 (~17%) in Nov 2025–Mar 2026. Worst in the southern governorates — Bent Jbeil, '
            'Marjaayoun, El Nabatieh and Sour — where 55–65% of the population is affected. '
            'The constraint is AFFORDABILITY, not national availability: food is broadly present but '
            'households cannot buy it, with diesel up 83% and cooking gas up 27% in two months. '
            'FORWARD RISK: the spring planting window closed with farmland damaged, farming households '
            'displaced and agricultural areas access-restricted, so missed planting converts into '
            'production losses in the autumn and winter that follow — a deterioration already in train '
            'and not yet reflected in any published figure. Funding-driven pipeline breaks in the Food '
            'Security and Agriculture sector were flagged from 1 July.')
    },

    'flash_appeal': {
        # v1.2.0 -- the revised appeal's period ended 31 Aug 2026.
        'status':                  'closed',
        'successor': {
            'lebanon_humanitarian_fund_allocated_usd': 91000000,
            'lrp_2027_requirement_usd': 1780000000,
            'lrp_2027_people_targeted': 1300000,
            'lrp_2027_people_in_need': 2870000,
            'note': ('OCHA Lebanon Humanitarian Fund has allocated $91M for displaced people, '
                     'returnees, refugees and other affected communities (UN News, 30 Oct 2026). '
                     'The Lebanon Response Plan 2027, endorsed 10 Dec 2026 by the LRP Steering Committee '
                     '(Government of Lebanon and the UN), seeks $1.78bn to support 1.3M of an estimated '
                     '2.87M people in need.'),
            'source': 'UNDP Lebanon press release, 10 Dec 2026 (LRP 2027); UN News, 30 Oct 2026 (LHF)',
            'source_url': 'https://www.undp.org/lebanon/press-releases/lebanon-response-plan-2027-endorsed-seeking-178-billion-support-13-million-people',
            'as_of': '2026-12-10',
        },
        'amount_usd':              639900000,           # REVISED appeal, launched 5 June 2026
        'period':                  'March – August 2026 (revised)',
        'period_expires':          '2026-08-31',
        'original_amount_usd':     308300000,           # superseded March–May appeal
        'target_beneficiaries':    1000000,
        'launched':                '2026-06-05',
        'received_usd':            307000000,           # ~48% of 639.9M, mid-Aug
        'funded_pct':              48,
        'unfunded_usd':            332900000,
        'unhcr_operation_funded_pct': 24,               # of $472.3M for 2026
        'source':                  'UNHCR / UN News (mid-Aug 2026); revised Flash Appeal launched 5 June 2026',
        'source_url':              'https://www.unhcr.org/news/briefing-notes/lebanon-more-850-000-displaced-return-areas-origin-crisis-remains-far-over',
        'note':                    ('The March–May appeal ($308.3M) was superseded on 5 June by a revised appeal of '
                                    '$639.9M covering March–August 2026 — the requirement roughly DOUBLED while the '
                                    'funded share moved from 38% to 48%, so the absolute shortfall widened from $191M '
                                    'to ~$333M even as the percentage improved. Reporting the percentage alone '
                                    'understates the gap. UNHCR\'s own Lebanon operation is 24% funded against $472.3M. '
                                    'Funding-driven pipeline breaks were flagged in WASH, Health, and Food Security '
                                    'and Agriculture from 1 July. THE APPEAL PERIOD ENDS 31 AUGUST 2026.')
    },

    'ceasefire': {
        'in_effect':         True,
        'status_oct_2026':   ('Nominally in effect since 17 April. Israeli forces hold 50+ villages '
                              'in the south; strikes and house demolitions continue (Al Jazeera, '
                              '13 Sep 2026; UN human rights chief).'),
        'effective_date':    '2026-04-17',
        'initial_duration':  '10 days',
        'extension':         'Further 3 weeks (as of late April)',
        'compliance':        'Holding broadly; localized strikes in southern Lebanon, Nabatieh, Bekaa continue',
        'source':            'OCHA Flash Update #22',
        'source_url':        'https://www.unocha.org/publications/report/lebanon/lebanon-flash-update-22-escalation-hostilities-lebanon-30-april-2026',
        'as_of':             '2026-04-30',
        'note':              '10-day ceasefire took effect April 17, 2026; subsequently extended for further 3 weeks. Some return movements observed but largely limited and tentative. Continued shelling, airstrikes, demolitions reported particularly in southern Lebanon. Lebanese government has banned all Hezbollah military activities; Hezbollah has rejected demand to surrender weapons. Direct Lebanese-Israeli diplomatic engagement reportedly underway despite Hezbollah opposition.'
    },

    'source_links': {
        'ocha': {
            'label': 'OCHA Lebanon',
            'url': 'https://www.unocha.org/lebanon',
            'icon': '🏛️'
        },
        'iom_dtm': {
            'label': 'IOM DTM Lebanon',
            'url': 'https://dtm.iom.int/lebanon',
            'icon': '📊'
        },
        'reliefweb': {
            'label': 'ReliefWeb Lebanon',
            'url': 'https://reliefweb.int/country/lbn',
            'icon': '📰'
        },
        'unhcr': {
            'label': 'UNHCR Lebanon',
            'url': 'https://www.unhcr.org/lb/',
            'icon': '🛡️'
        },
        'icrc': {
            'label': 'ICRC Near East',
            'url': 'https://www.icrc.org/en/where-we-work/middle-east',
            'icon': '🔴'
        },
        'unfpa': {
            'label': 'UNFPA Lebanon Crisis',
            'url': 'https://www.unfpa.org/resources/lebanon-crisis-regional-crisis-flash-update',
            'icon': '👩'
        },
        'who': {
            'label': 'WHO Lebanon',
            'url': 'https://www.who.int/countries/lbn',
            'icon': '🏥'
        },
        'moph': {
            'label': 'Lebanese MoPH',
            'url': 'https://www.moph.gov.lb/',
            'icon': '🇱🇧'
        }
    }
}


# ========================================
# COMBINED HUMANITARIAN ENDPOINT
# ========================================

# ========================================
# STALENESS GUARD  (Aug 2026)
# ========================================
# STATIC_HUMANITARIAN is hand-maintained. It sat at 2026-05-03 for nearly four
# months while the ME BLUF published its figures at priority 12 -- leading the
# regional brief every cycle with April numbers, and nothing anywhere said so.
# The block was working exactly as designed; the design had no way to notice.
#
# Absence-honest fix: the module reports its own age and degrades its own
# confidence. Stale data is still served -- April figures beat no figures -- but
# it is served WITH its age attached so consumers can rank it accordingly.

STALENESS_FRESH_DAYS = 30      # normal manual-update cadence
STALENESS_AGING_DAYS = 60      # flag, keep publishing at full weight
STALENESS_STALE_DAYS = 90      # consumers should de-rank


def humanitarian_staleness():
    """How old is the hand-maintained block, and what should a consumer do?"""
    try:
        upd = datetime.strptime(STATIC_HUMANITARIAN['last_manual_update'], '%Y-%m-%d')
        upd = upd.replace(tzinfo=timezone.utc)
    except Exception:
        return {'age_days': None, 'tier': 'unknown', 'confidence': 0.5,
                'warning': 'last_manual_update unparseable -- treat figures as undated.',
                'lapsed_windows': []}

    age = (datetime.now(timezone.utc) - upd).days
    if age <= STALENESS_FRESH_DAYS:
        tier, conf, warn = 'fresh', 1.0, ''
    elif age <= STALENESS_AGING_DAYS:
        tier, conf = 'aging', 0.85
        warn = ('Humanitarian figures are %d days old. Still within a usable window, but a '
                'refresh from the latest OCHA Flash Update is due.' % age)
    elif age <= STALENESS_STALE_DAYS:
        tier, conf = 'stale', 0.6
        warn = ('Humanitarian figures are %d days old and should be read as INDICATIVE OF '
                'DIRECTION, not current magnitude. Casualty and displacement counts move '
                'materially over this interval.' % age)
    else:
        tier, conf = 'expired', 0.35
        warn = ('Humanitarian figures are %d days old. These are HISTORICAL, not current. '
                'Consumers should de-rank this signal rather than lead with it, and the block '
                'requires manual refresh from OCHA before it is quoted again.' % age)

    # Separate check: projection windows that have simply run out.
    lapsed = []
    for blk, key in (('food_security', 'projection_expires'),
                     ('flash_appeal', 'period_expires')):
        blk_d = STATIC_HUMANITARIAN.get(blk) or {}
        exp = blk_d.get(key)
        if not exp:
            continue
        # v1.2.0 -- a lapsed window that already carries its successor is
        # acknowledged, not a warning (consumers read the successor instead).
        if blk_d.get('current_outlook') or blk_d.get('successor'):
            continue
        try:
            if datetime.strptime(exp, '%Y-%m-%d').replace(tzinfo=timezone.utc) < datetime.now(timezone.utc):
                lapsed.append('%s (window ended %s)' % (blk, exp))
        except Exception:
            continue
    if lapsed:
        warn += (' LAPSED PROJECTION WINDOW: ' + '; '.join(lapsed) + '. These figures are no '
                 'longer forward-looking and must not be reported present-tense until a '
                 'successor analysis is published.')

    # v1.2.0 -- the block date is not the age of every figure. The casualty
    # total is the field most often quoted and the one most likely to lag.
    try:
        cas = STATIC_HUMANITARIAN.get('casualties') or {}
        c_age = (datetime.now(timezone.utc) -
                 datetime.strptime(cas.get('as_of', ''), '%Y-%m-%d').replace(tzinfo=timezone.utc)).days
        if c_age > STALENESS_AGING_DAYS:
            warn = (warn + ' ' if warn else '') + (
                'The casualty total (%s killed) was last confirmed on %s (%d days ago) and is '
                'rising: quote it with its date.' % (format(cas.get('killed', 0), ','),
                                                     cas.get('as_of'), c_age))
    except Exception:
        pass

    return {'age_days': age, 'tier': tier, 'confidence': conf, 'warning': warn,
            'lapsed_windows': lapsed,
            'last_manual_update': STATIC_HUMANITARIAN['last_manual_update']}


def get_humanitarian_data(force_refresh=False):
    """
    Fetch all humanitarian data, combining DTM API + ReliefWeb + static.
    Uses Redis cache with 6-hour TTL.
    """
    cache_key = HUMANITARIAN_CACHE_KEY

    # Check Redis cache first (unless force refresh)
    if not force_refresh and UPSTASH_URL and UPSTASH_TOKEN:
        try:
            response = requests.get(
                f"{UPSTASH_URL}/get/{cache_key}",
                headers={"Authorization": f"Bearer {UPSTASH_TOKEN}"},
                timeout=5
            )
            data = response.json()
            if data.get('result'):
                cached = json.loads(data['result'])
                cached_at = cached.get('fetched_at', '')
                # Figures typed in since this was saved must show at once, not in 6 hours.
                if cached.get('last_manual_update') != STATIC_HUMANITARIAN['last_manual_update']:
                    cached_at = ''
                if cached_at:
                    try:
                        cached_time = datetime.fromisoformat(cached_at.replace('Z', '+00:00'))
                        age_hours = (datetime.now(timezone.utc) - cached_time).total_seconds() / 3600
                        if age_hours < 6:
                            print(f"[Humanitarian] Using cached data ({age_hours:.1f}h old)")
                            cached['from_cache'] = True
                            cached['cache_age_hours'] = round(age_hours, 1)
                            return cached
                    except:
                        pass
        except Exception as e:
            print(f"[Humanitarian] Cache read error: {str(e)[:100]}")

    # Fetch fresh data
    print("[Humanitarian] Fetching fresh data...")

    dtm_data = fetch_dtm_displacement()
    reliefweb_data = fetch_reliefweb_updates()

    # If DTM returned fresh IDP numbers, overlay on static displacement card
    displacement_data = dict(STATIC_HUMANITARIAN['displacement'])
    if dtm_data and dtm_data.get('country_level'):
        dtm_idps = dtm_data['country_level'].get('total_idps', 0)
        if dtm_idps > 0:
            displacement_data['dtm_api_idps'] = dtm_idps
            displacement_data['dtm_reporting_date'] = dtm_data['country_level'].get('reporting_date', '')
            displacement_data['dtm_round'] = dtm_data['country_level'].get('round_number', '')
            displacement_data['dtm_source'] = 'IOM DTM API v3 (live)'

    result = {
        'success': True,
        'fetched_at': datetime.now(timezone.utc).isoformat(),
        'from_cache': False,
        'data_period': STATIC_HUMANITARIAN['data_period'],
        'last_manual_update': STATIC_HUMANITARIAN['last_manual_update'],
        'staleness': humanitarian_staleness(),   # consumers de-rank on this

        'casualties': STATIC_HUMANITARIAN['casualties'],
        'displacement': displacement_data,
        'shelters': STATIC_HUMANITARIAN['shelters'],
        'evacuation_orders': STATIC_HUMANITARIAN['evacuation_orders'],
        'healthcare': STATIC_HUMANITARIAN['healthcare'],
        'flash_appeal': STATIC_HUMANITARIAN['flash_appeal'],
        'food_security': STATIC_HUMANITARIAN.get('food_security', {}),
        'ceasefire': STATIC_HUMANITARIAN.get('ceasefire', {}),

        'dtm_raw': dtm_data,
        'reliefweb_reports': reliefweb_data.get('reports', []) if reliefweb_data else [],

        'source_links': STATIC_HUMANITARIAN['source_links'],
    }

    # Cache to Redis
    if UPSTASH_URL and UPSTASH_TOKEN:
        try:
            requests.post(
                f"{UPSTASH_URL}",
                headers={
                    "Authorization": f"Bearer {UPSTASH_TOKEN}",
                    "Content-Type": "application/json"
                },
                json=["SET", cache_key, json.dumps(result)],
                timeout=5
            )
            print("[Humanitarian] ✅ Cached to Redis")
        except Exception as e:
            print(f"[Humanitarian] Cache write error: {str(e)[:100]}")

    return result


# ========================================
# REGISTER FLASK ENDPOINTS
# ========================================

def register_humanitarian_endpoints(app):
    """Register humanitarian endpoints on the Flask app."""

    @app.route('/api/lebanon/humanitarian', methods=['GET'])
    def api_humanitarian():
        """
        Get Lebanon humanitarian crisis data.
        Returns displacement, casualties, shelter, evacuation, and healthcare data.
        Query params:
          ?force=true — bypass cache and fetch fresh data
        """
        force = request.args.get('force', 'false').lower() == 'true'

        try:
            data = get_humanitarian_data(force_refresh=force)
            return jsonify(data)
        except Exception as e:
            return jsonify({
                'success': False,
                'error': str(e)[:200],
                'static_fallback': STATIC_HUMANITARIAN
            }), 200

    @app.route('/api/lebanon/humanitarian/sources', methods=['GET'])
    def api_humanitarian_sources():
        """Return all humanitarian data source links."""
        return jsonify({
            'success': True,
            'sources': STATIC_HUMANITARIAN['source_links'],
            'note': 'These sources provide the latest humanitarian data for Lebanon. Visit them for the most current figures.'
        })

    @app.route('/debug/dtm', methods=['GET'])
    def debug_dtm():
        """Debug endpoint to test DTM API connection."""
        dtm_data = fetch_dtm_displacement()
        return jsonify({
            'dtm_api_key_set': bool(DTM_API_KEY),
            'dtm_base_url': DTM_BASE_URL,
            'reliefweb_status': reliefweb_v2.status(),  # never the appname itself (public payload)
            'result': dtm_data
        })

    print("[Lebanon] ✅ Humanitarian endpoints registered")

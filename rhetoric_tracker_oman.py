"""
Asifah Analytics -- Oman Rhetoric & Influence Tracker
ME Backend Module
v1.4 - Nov 11 2026: PORTS, OIL & LNG + HORMUZ & OMANI WATERS
  Two new threat-vector actors. Salalah, Duqm and Sohar are the Gulf's
  Hormuz BYPASS -- when Hormuz or the Red Sea is disrupted, cargo reroutes
  to them -- so their status matters to the whole region, not just Oman.
  Mina al Fahal (crude exports) and Oman LNG (Qalhat/Sur) are the budget.
  The Strait's shipping lanes run through Omani territorial waters off
  Musandam: a seizure or blockade there tests Omani sovereignty and its
  neutrality at the same time.
  Evidence rule applied: a tripwire now needs 2+ separate outlets for L4;
  one outlet is L2 ("reported, not confirmed"). It used to be L4 on one article.
v1.0 - April 2026

Oman Rhetoric Tracker -- DUAL-AXIS Stability Anchor Model

Oman is structurally different from every other tracker we've built:
  - It is a stable police state, but a benign one
  - Primary analytical interest is INFLUENCE (mediation, convening) not just instability
  - Vulnerability surfaces: succession architecture, Iran/Houthi targeting of Salalah/Duqm,
    Yemen border (Dhofar), Baloch spillover from Pakistan, oil price exposure
  - Cross-theater diplomatic node: hosts US-Iran back-channel, Yemen mediation,
    Hamas indirect contacts. When Oman is mediating, Iran tracker should de-escalate.

ANALYTICAL FRAME (3 questions answered every scan):

  1. THREAT VECTOR: Is Oman facing genuine destabilization?
     - Sultan Haitham health / public absence patterns
     - Iran or Houthi targeting Salalah container port or Duqm logistics
     - Yemen border (Dhofar) refugee or kinetic spillover
     - Baloch unrest spillover from Pakistan
     - Internal security crackdowns (low baseline, watch for change)

  2. INFLUENCE VECTOR: Is Oman successfully exercising soft power?
     - Iran-US back-channel activation (Witkoff in Muscat, Tehran envoys)
     - Yemen mediation (Houthi hostage releases via Oman)
     - Hamas indirect contacts (Doha-Muscat axis)
     - GCC convening role
     - Hosting heads of state, summits, dialogues

  3. SUCCESSION WATCH: Is the dynastic transition architecture healthy?
     - Sultan public appearance frequency
     - Theyazin bin Haitham (heir apparent) profile elevation
     - Asad bin Tariq (cousin, alternative dynastic figure) mentions
     - Royal decree volume / silence patterns

ACTORS (6) -- composite scoring across two vectors:

  THREAT VECTOR (0-5, higher = more concern):
    omani_regime              -- Sultan Haitham, Diwan, MOFA -- regime stress signals
    omani_security            -- Royal Oman Police, ISS -- internal security posture
    external_threats_inbound  -- Iran/Houthi targeting, Yemen spillover, Baloch
    succession_watch          -- Sultan health, heir profile, dynastic stability

  INFLUENCE VECTOR (0-5, higher = more diplomatic activity):
    mediation_activity        -- Iran-US channel, Yemen mediation, Hamas indirect
    regional_diplomatic_hub   -- GCC convening, summits, Gulf-China-India triangulation

DISPLAY LOGIC:
  if threat_level >= 3:        BANNER = THREAT MODE     (red/orange)
  elif influence_level >= 3:   BANNER = INFLUENCE MODE  (purple — diplomatic activity)
  elif threat_level >= 1:      BANNER = MONITORING      (blue)
  else:                        BANNER = QUIET STABLE    (green)

REDIS KEYS:
  Cache:         rhetoric:oman:latest
  History:       rhetoric:oman:history
  Cross-theater: rhetoric:crosstheater:fingerprints (READS + WRITES)
  Summary:       rhetoric:oman:summary

CROSS-THEATER ARCHITECTURE:
  READS from:
    iran:salalah_targeted        -> external_threats_inbound boost
    iran:duqm_logistics_active   -> external_threats_inbound boost
    iran:oman_diplomatic_active  -> mediation_activity boost (Oman IS the channel)
    yemen:dhofar_refugee_pressure -> external_threats_inbound (graceful fallback if absent)
    pakistan:balochistan_unrest  -> external_threats_inbound (graceful fallback)
    zanzibar:unrest              -> succession_watch boost (placeholder, future Africa)

  WRITES:
    oman.threat_level
    oman.influence_level
    oman.mediation_active        (boolean — Iran tracker reads this as de-escalator)
    oman.salalah_under_threat    (boolean — emits to global)
    oman.succession_watch_active (boolean — flagged for ME regional risk)

ENDPOINTS:
  GET /api/rhetoric/oman           -- full scan
  GET /api/rhetoric/oman/summary   -- compact summary
  GET /api/rhetoric/oman/history   -- last 120 scans, oldest first

SOURCE STRATEGY (per Rachel's directive — go broad):
  Primary RSS (English):    Reuters Middle East, Al Jazeera, Times of Oman EN, Muscat Daily
  Arabic RSS:               Al Mayadeen, Al-Manar (axis perspective on Oman),
                            Al Jazeera Arabic
  Iranian sources:          Iran International (English), Tasnim (English),
                            Press TV (Iranian state on Oman)
  GDELT:                    English, Arabic, Persian, Hebrew (4 languages)
  Brave Search fallback:    English + Arabic + Persian + Hebrew (multi-lang)

COPYRIGHT 2025-2026 Asifah Analytics. All rights reserved.
"""

import os
import re
import json
import threading
import time
import requests
import xml.etree.ElementTree as ET
import urllib.parse
from datetime import datetime, timezone, timedelta
from email.utils import parsedate_to_datetime
from flask import jsonify, request
import evidence_rules as _ER   # Dec 24 2026: fresh, whole words, two outlets (shared rules)
try:                           # Dec 24 2026: threats aimed at Oman (shared rule, SCORING_NOTES.md)
    import rhetoric_pattern as _RP
except Exception:
    _RP = None

# Signal interpreter (Red Lines + So What)
try:
    from oman_signal_interpreter import (
        check_red_lines,
        build_so_what,
        build_historical_matches,
        build_top_signals,
    )
    _INTERPRETER_AVAILABLE = True
except ImportError as e:
    print(f"[Oman Rhetoric] WARNING: oman_signal_interpreter not available ({e})")
    _INTERPRETER_AVAILABLE = False

# ── v2.4: Brave Search (multi-language fallback) ──
# Imports the Brave fetcher from app.py (the ME backend's main module).
# Fires when GDELT+RSS underperform. Critical for Arabic/Persian coverage of
# Iran rhetoric about Salalah and Persian-language IRGC commentary on Oman.
# ── Shared gateways (Sep 19 2026) ───────────────────────────────────
# GDELT: serialised + paced + circuit-broken across every caller in the
# process. Brave: one daily budget shared across every repo, with spend
# attributed per caller.
try:
    from gdelt_gateway import gdelt_fetch as _gw_gdelt
    _GDELT_GATEWAY = True
    print('[Oman Rhetoric] GDELT gateway loaded')
except ImportError as e:
    print(f'[Oman Rhetoric] gdelt_gateway unavailable ({e}); direct calls')
    _gw_gdelt = None
    _GDELT_GATEWAY = False

try:
    from brave_gateway import brave_fetch as _gw_brave, brave_stats as _gw_brave_stats
    _BRAVE_GATEWAY = True
    print('[Oman Rhetoric] Brave gateway loaded (shared daily budget)')
except ImportError as e:
    print(f'[Oman Rhetoric] brave_gateway unavailable ({e}); '
          f'direct Brave calls, NO shared budget')
    _gw_brave = None
    _gw_brave_stats = None
    _BRAVE_GATEWAY = False

try:
    from app import fetch_brave_news as _fetch_brave
    _BRAVE_AVAILABLE = True
    print("[Oman Rhetoric] ✅ Brave Search module loaded (multi-language)")
except ImportError as e:
    print(f"[Oman Rhetoric] WARNING: Brave fetch not available from app ({e})")
    _fetch_brave = None
    _BRAVE_AVAILABLE = False

# ── Feed health (Oct 4 2026) ─────────────────────────────────────────
# The twelve RSS feeds below reported NOTHING to feed_health. ME app.py and
# rss_monitor.py have reported theirs since Sep 27; this module was missed.
# That is the worst possible gap for a platform built on absence-honesty:
# all twelve could be dead right now and the health page would read green,
# because a tracker that finds no articles and a tracker whose sources are
# all gone produce the identical output -- a quiet Oman.
#
# Recorded under backend 'me' so these land in the same report as the rest
# of the ME backend rather than inventing a second namespace for one module.
try:
    from feed_health import record_fetch as _feed_record
    _FEED_HEALTH = True
    print('[Oman Rhetoric] feed_health loaded -- 12 RSS feeds now reporting')
except ImportError as e:
    _feed_record = None
    _FEED_HEALTH = False
    print(f'[Oman Rhetoric] feed_health unavailable ({e}) -- feed deaths will be SILENT')


# ============================================
# CONFIG
# ============================================
UPSTASH_REDIS_URL   = os.environ.get('UPSTASH_REDIS_URL') or os.environ.get('UPSTASH_REDIS_REST_URL')
UPSTASH_REDIS_TOKEN = os.environ.get('UPSTASH_REDIS_TOKEN') or os.environ.get('UPSTASH_REDIS_REST_TOKEN')
NEWSAPI_KEY         = os.environ.get('NEWSAPI_KEY')
GDELT_BASE_URL      = 'https://api.gdeltproject.org/api/v2/doc/doc'

# v1.2.0 (Oct 4 2026) -- derived UA, per the Oct 3 platform-wide pass.
# Was 'Mozilla/5.0 Asifah Analytics OSINT' -- honest in intent but carrying
# no version, in a spelling used nowhere else on the platform.
OMAN_TRACKER_VERSION = '1.5.0'   # Nov 15 2026: maritime context gate (no sea turtles), incident tripwires off Khasab, sharpest articles first, Hormuz chokepoint floor from the military tracker | 1.4.2: Nov 11 2026 (c): Iran spoke carries track='diplomatic' when the channel, not pressure, is what is lit | 1.4.1: writes spoke:iran:oman so the Muscat channel lights the Iran wheel | 1.4.0 Nov 11 2026: ports & energy + Hormuz & Omani waters actors; 2-outlet rule | v1.3.0 Nov 5 2026 (census): RSS parser fixed -- it had dropped every RSS article since launch; blocked feeds routed via Google News
OMAN_USER_AGENT = (f'AsifahAnalytics-ME-Oman/{OMAN_TRACKER_VERSION} '
                   f'(OSINT monitoring tool; +https://asifahanalytics.com)')

RHETORIC_CACHE_KEY  = 'rhetoric:oman:latest'
HISTORY_KEY         = 'rhetoric:oman:history'
SUMMARY_KEY         = 'rhetoric:oman:summary'
CROSSTHEATER_KEY    = 'rhetoric:crosstheater:fingerprints'

SCAN_INTERVAL_HOURS = 12
HISTORY_CAP_WEEKS   = 12

# Lock to prevent overlapping scans
_rhetoric_running = False


# ============================================
# 6-ACTOR MODEL — Dual-Vector Composite
# ============================================
ACTORS = {
    # ── THREAT VECTOR (0-5) — instability signals ──
    'omani_regime': {
        'name':        'Sultan Haitham & Diwan',
        'role':        'Royal Court / MOFA / Ministry of Royal Office',
        'icon':        '🏛️',
        'flag':        '🇴🇲',
        'color':       '#dc2626',
        'feeds_into':  'threat',
        'description': (
            'Sultan Haitham bin Tariq, Diwan of the Royal Court, Ministry of Foreign '
            'Affairs, official statements from Royal Office. Watch for: tone shift in '
            'state media (Oman News Agency / Times of Oman), royal decree volume, '
            'Sultan public appearance patterns, foreign policy posture changes.'
        ),
        'keywords': [
            'sultan haitham', 'haitham bin tariq', 'sultan of oman',
            'diwan oman', 'ministry of foreign affairs oman', 'mofa oman',
            'royal office oman', 'oman news agency', 'ona oman',
            'سلطان هيثم', 'هيثم بن طارق', 'الديوان السلطاني',
            'سلطان عمان',
            'omani statement', 'muscat statement', 'oman declared',
            'oman position', 'royal decree oman', 'مرسوم سلطاني',
        ],
        'tripwires': [
            'sultan dies', 'sultan dead', 'sultan haitham passes',
            'royal succession crisis', 'oman royal crisis',
            'diwan upheaval', 'sudden cabinet reshuffle oman',
            'وفاة السلطان', 'ازمة الخلافة',
        ],
    },
    'omani_security': {
        'name':        'Royal Oman Police & ISS',
        'role':        'Internal security, dissident management, port security',
        'icon':        '🛡️',
        'flag':        '🇴🇲',
        'color':       '#991b1b',
        'feeds_into':  'threat',
        'description': (
            'Royal Oman Police (ROP), Internal Security Service (ISS), Coast Guard. '
            'Oman is a benign police state — baseline noise is near zero. Watch for: '
            'protest suppression (rare), dissident detentions (rare), Dhofar tribal '
            'management, Salalah port security tightening, social media activist arrests. '
            'Crossing from baseline to active suppression is a major signal.'
        ),
        'keywords': [
            'royal oman police', 'rop oman', 'ross oman',
            'internal security service oman', 'iss oman',
            'oman security forces', 'oman coast guard',
            'الشرطة العمانية', 'الأمن الداخلي',
            'oman arrest', 'oman detained', 'oman dissident',
            'omani activist', 'oman crackdown', 'oman protest',
            'salalah security', 'dhofar security',
        ],
        'tripwires': [
            'mass arrests oman', 'protest dispersed muscat',
            'oman dissident jailed', 'oman activist detained',
            'salalah lockdown', 'dhofar curfew',
            'اعتقال جماعي عمان',
        ],
    },
    'external_threats_inbound': {
        'name':        'External Threats Inbound',
        'role':        'Iran/Houthi targeting, Yemen border, Baloch spillover',
        'icon':        '🚨',
        'flag':        '⚠️',
        'color':       '#ea580c',
        'feeds_into':  'threat',
        'description': (
            'Threats targeting Omani territory or assets. Salalah container port '
            '(US/UK logistics hub on Indian Ocean coast) and Duqm (UK base + dry dock, '
            'outside Strait of Hormuz) are the primary kinetic concern. Yemen border '
            '(Dhofar governorate) sees periodic refugee and Houthi spillover. Baloch '
            'unrest in Pakistan can spill into Omani Baloch communities.'
        ),
        'keywords': [
            'iran threatens oman', 'iran target oman',
            'salalah strike', 'salalah missile', 'salalah attack',
            'duqm strike', 'duqm attack', 'duqm british base',
            'houthi missile oman', 'yemen border oman', 'dhofar spillover',
            'tanker attack salalah', 'tanker attack duqm', 'tanker attack gulf of oman',
            'limpet mine oman', 'mine gulf of oman',
            'استهداف صلالة', 'استهداف الدقم', 'هجوم على عمان',
            'تهدید عمان', 'حمله به عمان',
            'baloch attack oman', 'baloch unrest dhofar',
        ],
        'tripwires': [
            'salalah hit', 'duqm hit', 'oman struck',
            'iran fires at oman', 'houthi strike oman',
            'tanker explosion gulf of oman',
            'استهداف مباشر صلالة', 'صلالة مستهدفة',
        ],
    },
    'succession_watch': {
        'name':        'Succession & Dynastic Watch',
        'role':        'Sultan health, heir profile, dynastic stability indicators',
        'icon':        '👑',
        'flag':        '🇴🇲',
        'color':       '#7c2d12',
        'feeds_into':  'threat',
        'description': (
            'Sultan Haitham assumed power in January 2020 after Qaboos died. Unlike '
            'Qaboos who left a sealed succession letter (opened the day he died), '
            'Haitham is the first sultan to publicly designate an heir: Theyazin bin '
            'Haitham (eldest son, Crown Prince since Jan 2021). Asad bin Tariq is '
            'Sultan Haitham\'s elder cousin, formerly seen as a dynastic alternative. '
            'Watch for: Sultan public absences >7 days, Theyazin profile elevation '
            'or eclipse, Asad bin Tariq mentions, decree volume drops (silence pattern).'
        ),
        'keywords': [
            'theyazin bin haitham', 'crown prince oman', 'crown prince theyazin',
            'asad bin tariq', 'asaad bin tariq',
            'sultan haitham health', 'sultan oman hospital',
            'sultan oman illness', 'sultan oman travel',
            'oman succession', 'oman dynasty', 'oman royal family',
            'ولي العهد عمان', 'صحة السلطان',
            'oman royal decree', 'royal court oman', 'sayyid theyazin',
        ],
        'tripwires': [
            'sultan haitham hospitalized', 'sultan unwell',
            'sultan absent', 'undisclosed travel',
            'crown prince elevated', 'crown prince emergency',
            'سلطان مريض', 'السلطان في المستشفى',
        ],
    },
    # ── v1.4 (Nov 11 2026): the commercial and maritime exposure ──
    'ports_energy': {
        'name':        'Ports, Oil & LNG',
        'role':        'Salalah, Duqm, Sohar ports; Mina al Fahal crude exports; Oman LNG',
        'icon':        '⚓',
        'flag':        '🇴🇲',
        'color':       '#b45309',
        'feeds_into':  'threat',
        'description': (
            'Oman\'s ports sit OUTSIDE the Strait of Hormuz (Salalah and Duqm on the Arabian Sea, Sohar on '
            'the Gulf of Oman), which makes them the region\'s bypass when Hormuz or the Red Sea is '
            'disrupted -- and a target for anyone who wants that bypass closed too. Mina al Fahal near '
            'Muscat carries the crude exports and Oman LNG at Qalhat the gas: together, most of the '
            'state budget. Watch for: port suspensions, attacks on terminals, export halts, insurers '
            'pulling cover, and cargo rerouting INTO Omani ports (a sign the wider region is stressed).'
        ),
        'keywords': [
            'port of salalah', 'salalah port', 'salalah terminal', 'port of duqm', 'duqm port',
            'duqm refinery', 'ras markaz', 'sohar port', 'port of sohar', 'sohar freezone',
            'mina al fahal', 'oman lng', 'qalhat', 'oman crude exports', 'oman oil exports',
            'omani crude', 'rerouted to salalah', 'diverted to salalah', 'rerouted to oman',
            'ميناء صلالة', 'ميناء الدقم', 'ميناء صحار', 'ميناء الفحل', 'الغاز الطبيعي المسال العماني',
        ],
        'tripwires': [
            'salalah port closed', 'salalah port suspended', 'port of salalah suspends',
            'duqm port closed', 'sohar port closed', 'port of sohar suspends',
            'mina al fahal halted', 'oman crude exports halted', 'oman oil exports suspended',
            'oman lng force majeure', 'oman lng halted', 'attack on salalah port',
            'drone strike salalah', 'drone strike duqm', 'drone strike sohar',
            'إغلاق ميناء صلالة', 'تعليق العمل في ميناء',
        ],
    },
    'hormuz_omani_waters': {
        'name':        'Hormuz & Omani Waters',
        'role':        'Musandam, the Strait\'s shipping lanes, the Gulf of Oman',
        'icon':        '🌊',
        'flag':        '🇴🇲',
        'color':       '#0e7490',
        'feeds_into':  'threat',
        'description': (
            'The Strait of Hormuz\'s inbound and outbound shipping lanes run through Omani territorial '
            'waters off Musandam (Khasab). A tanker seized, a mine laid or a blockade declared there is '
            'a test of Omani sovereignty AND of the neutrality that makes Muscat the channel everyone '
            'uses. Watch for: seizures or boardings in or near Omani waters, mines, GPS jamming, a '
            'declared closure, and Omani coast-guard or navy statements.'
        ),
        'keywords': [
            'musandam', 'khasab', 'omani waters', 'omani territorial waters', 'gulf of oman',
            'strait of hormuz oman', 'oman hormuz', 'royal navy of oman', 'oman navy',
            'مسندم', 'خصب', 'المياه الإقليمية العمانية', 'خليج عمان', 'مضيق هرمز',
        ],
        'tripwires': [
            'seized in omani waters', 'seized off oman', 'seized near musandam', 'boarded off oman',
            'tanker seized gulf of oman', 'hormuz blockade', 'blockade of hormuz', 'hormuz closed',
            'closure of the strait of hormuz', 'mines in the strait of hormuz', 'mine strait of hormuz',
            'gps jamming hormuz', 'gps jamming gulf of oman',
            'احتجاز ناقلة', 'إغلاق مضيق هرمز',
            # v1.5.0 -- incidents, not only declarations. They count ONLY when
            # an Omani-waters place name is in the same article (keyword gate
            # above), so 'tanker struck' alone never lights this actor.
            'tanker struck', 'tanker attacked', 'tanker hit', 'ship attacked', 'vessel attacked',
            'vessel struck', 'struck by a projectile', 'unidentified projectile', 'hit a mine',
            'struck a mine', 'mine strike', 'crew evacuated', 'tanker on fire', 'tanker ablaze',
            'tanker sank', 'vessel sank',
        ],
        # v1.5.0 -- a place name is not a story. 'Gulf of Oman' and 'Khasab'
        # also appear in sea-turtle, tourism and weather pieces; the article
        # must ALSO be about ships, security or the strait to count.
        'context_required': [
            'tanker', 'ship', 'vessel', 'shipping', 'navy', 'naval', 'coast guard', 'mine', 'seiz',
            'board', 'attack', 'strike', 'struck', 'drone', 'missile', 'projectile', 'blockade',
            'transit', 'ukmto', 'jmic', 'jamming', 'irgc', 'escort', 'convoy', 'strait', 'hormuz',
            'ناقلة', 'سفينة', 'هجوم', 'ألغام',
        ],
    },
    # ── INFLUENCE VECTOR (0-5) — diplomatic activity ──
    'mediation_activity': {
        'name':        'Diplomatic Mediation',
        'role':        'Iran-US channel, Yemen mediation, Hamas indirect, hostage releases',
        'icon':        '🕊️',
        'flag':        '🇴🇲',
        'color':       '#7c3aed',
        'feeds_into':  'influence',
        'description': (
            'Oman\'s historic and continuing role as the Gulf\'s diplomatic back-channel. '
            'Hosts US-Iran talks (Witkoff in Muscat 2024-2025 pattern), brokers Houthi '
            'hostage releases, maintains channels to Hamas. INVERSE polarity from threat '
            'vectors: high mediation activity is a STABILITY signal, not an alarm. The '
            'Iran tracker reads oman:mediation_active as a de-escalation modifier.'
        ),
        'keywords': [
            'oman mediation', 'omani mediation', 'oman brokered',
            'muscat talks', 'muscat channel', 'muscat back-channel',
            'oman us iran', 'witkoff muscat', 'witkoff oman',
            'oman hostage release', 'oman houthi release', 'omani envoy',
            'oman delegation tehran', 'iranian delegation muscat',
            'وساطة عمانية', 'محادثات مسقط',
            'oman yemen mediation', 'oman hamas channel',
            'oman saudi yemen', 'omani diplomacy',
        ],
        'tripwires': [
            'oman brokers ceasefire', 'oman secures release',
            'omani breakthrough', 'oman peace deal',
            'الوساطة العمانية تنجح', 'اتفاق وساطة عمان',
        ],
    },
    'regional_diplomatic_hub': {
        'name':        'Regional Convening',
        'role':        'GCC role, summits hosted, Gulf-China-India triangulation',
        'icon':        '🌐',
        'flag':        '🇴🇲',
        'color':       '#5b21b6',
        'feeds_into':  'influence',
        'description': (
            'Oman as convening venue and balanced regional actor. Hosts heads of state, '
            'GCC summits, Gulf-China-India triangulation, India-Oman strategic dialogue, '
            'UK-Oman defense cooperation. Independent foreign policy stance (didn\'t join '
            'Saudi-UAE blockade of Qatar 2017-2021) reinforces convening credibility.'
        ),
        'keywords': [
            'gcc summit muscat', 'oman hosts summit',
            'india oman strategic', 'oman china strategic',
            'oman uk defense', 'oman japan', 'oman korea',
            'visit muscat', 'visit oman', 'state visit oman',
            'oman foreign minister visit', 'sayyid badr',
            'بدر البوسعيدي',
            'oman convening', 'oman dialogue', 'oman conference',
            'oman india partnership', 'oman gulf cooperation',
        ],
        'tripwires': [
            'historic summit muscat', 'oman hosts unprecedented',
            'major breakthrough oman conference',
        ],
    },
}


# ============================================
# CROSS-THEATER FINGERPRINT READS
# ============================================
def _read_cross_theater_signals():
    """
    Reads other tracker fingerprints from shared Redis. Returns a dict of signals
    that boost or modify Oman vector levels. Graceful fallback on missing keys.
    """
    signals = {
        'iran_salalah_targeted':       False,
        'iran_duqm_logistics_active':  False,
        'iran_oman_diplomatic_active': False,
        'iran_command_node_level':     0,
        'yemen_dhofar_pressure':       0,
        'pakistan_balochistan_unrest': 0,
        'zanzibar_unrest':             0,  # placeholder for future Africa
        'hormuz_chokepoint':           '',   # v1.5.0: the military tracker's band
    }
    # v1.5.0 -- the Strait's shipping lanes run through Omani waters off
    # Musandam. When the military tracker reads Hormuz CONTESTED or DISRUPTED,
    # that is pressure in Omani waters whether or not a story names Khasab.
    try:
        _cp = _redis_get('military:chokepoint:hormuz') or {}
        signals['hormuz_chokepoint'] = str(_cp.get('alert_level') or '').lower()
    except Exception:
        pass
    try:
        fingerprints = _redis_get(CROSSTHEATER_KEY) or {}
    except Exception as e:
        print(f"[Oman Rhetoric] cross-theater read error: {e}")
        return signals

    # Dec 23 2026 banner rule: a read borrowed from another tracker counts
    # only while it is fresh (72 hours). Older fingerprints are ignored.
    try:
        from banner_gate import fingerprint_fresh as _fp_fresh
    except Exception:
        _fp_fresh = lambda fp, hours=72: False
    fingerprints = {k: v for k, v in (fingerprints or {}).items()
                    if isinstance(v, dict) and _fp_fresh(v)}

    iran_fp = fingerprints.get('iran', {}) or {}
    if iran_fp:
        signals['iran_salalah_targeted']       = bool(iran_fp.get('salalah_targeted', False))
        signals['iran_duqm_logistics_active']  = bool(iran_fp.get('duqm_logistics_active', False))
        signals['iran_oman_diplomatic_active'] = bool(iran_fp.get('oman_diplomatic_active', False))
        signals['iran_command_node_level']     = int(iran_fp.get('level', 0))

    yemen_fp = fingerprints.get('yemen', {}) or {}
    signals['yemen_dhofar_pressure'] = int(yemen_fp.get('dhofar_refugee_pressure', 0) or 0)

    pakistan_fp = fingerprints.get('pakistan', {}) or {}
    signals['pakistan_balochistan_unrest'] = int(pakistan_fp.get('balochistan_unrest', 0) or 0)

    zanzibar_fp = fingerprints.get('zanzibar', {}) or {}
    signals['zanzibar_unrest'] = int(zanzibar_fp.get('unrest_level', 0) or 0)

    return signals


def _apply_cross_theater_boosts(actor_levels, cross_signals):
    """
    Apply cross-theater fingerprint reads as boosts to actor levels.
    Returns updated actor_levels dict and a list of applied boost descriptions.
    """
    boosts = []
    # Dec 23 2026 level rule: a borrowed read can lift a level to L2 at most.
    # Dec 24 2026 (the user's rule, SCORING_NOTES.md): a neighbour's own level
    # or news no longer lifts Oman. Only what is aimed AT Oman does: Iranian
    # threats against Salalah, or pressure on Oman's own Dhofar border. A
    # neighbour's reading that is not aimed at Oman stays as context and
    # moves no level (the Duqm base mention carries no threat; Pakistan's
    # Balochistan unrest is Pakistan's news; the Hormuz band is the Strait's).

    # External threats inbound -- only reads aimed at Oman
    ext_boost = 0
    if cross_signals['iran_salalah_targeted']:
        ext_boost = max(ext_boost, 2)
        boosts.append("Iran rhetoric targeting Salalah → external_threats +2")
    if cross_signals['iran_duqm_logistics_active']:
        boosts.append("Context, no lift: the Iran tracker mentions the UK base at Duqm (no threat aimed at Oman).")
    if cross_signals['yemen_dhofar_pressure'] >= 3:
        ext_boost = max(ext_boost, 2)
        boosts.append(f"Yemen border pressure L{cross_signals['yemen_dhofar_pressure']} → external_threats +2")
    if cross_signals['pakistan_balochistan_unrest'] >= 3:
        boosts.append(f"Context, no lift: Pakistan's Balochistan reads L{cross_signals['pakistan_balochistan_unrest']} (Pakistan's own news).")

    if ext_boost > 0:
        actor_levels['external_threats_inbound'] = min(5, max(
            actor_levels.get('external_threats_inbound', 0),
            ext_boost
        ))

    # v1.5.0 -- Hormuz floor for Omani waters (a floor, never a ceiling-raiser
    # past L2 (Dec 23 2026): the chokepoint band is reporting density, and L3+ needs
    # a corroborated incident in Omani waters themselves).
    # Dec 24 2026: context only. The band describes the whole Strait, not an
    # incident in Omani waters; an incident there is Oman's own news (the
    # tripwires off Khasab and Musandam, two outlets).
    _band = cross_signals.get('hormuz_chokepoint', '')
    if _band in ('disrupted', 'contested'):
        boosts.append("Context, no lift: the military tracker reads the Strait of Hormuz %s; its shipping lanes run "
                      "through Omani waters off Musandam." % _band.lower())

    # Mediation — boosted when Iran tracker confirms Oman channel is active
    if cross_signals['iran_oman_diplomatic_active']:
        actor_levels['mediation_activity'] = min(5, max(
            actor_levels.get('mediation_activity', 0),
            2
        ))
        boosts.append("Iran tracker confirms Muscat channel active → mediation +2")

    return actor_levels, boosts


# ============================================
# RSS FEEDS — Per Rachel's directive: GO BROAD
# ============================================
RHETORIC_RSS_FEEDS = [
    # ── Western/Regional English ──
    {
        # Nov 5 2026 census: reuters.com RSS answers 401 -> Google News site: query
        'name': 'Reuters Middle East',
        'url':  'https://news.google.com/rss/search?q=site:reuters.com+oman+OR+gulf+OR+iran&hl=en&gl=US&ceid=US:en',
        'lang': 'en',
        'weight': 1.0,
    },
    {
        'name': 'Al Jazeera English (Mideast)',
        'url':  'https://www.aljazeera.com/xml/rss/all.xml',
        'lang': 'en',
        'weight': 0.95,
    },
    {
        # census: the site feed is malformed XML (unbound prefix) -> Google News
        'name': 'Times of Oman (English)',
        'url':  'https://news.google.com/rss/search?q=site:timesofoman.com&hl=en&gl=US&ceid=US:en',
        'lang': 'en',
        'weight': 0.95,
    },
    {
        # census: 403 -> Google News
        'name': 'Muscat Daily (English)',
        'url':  'https://news.google.com/rss/search?q=site:muscatdaily.com&hl=en&gl=US&ceid=US:en',
        'lang': 'en',
        'weight': 0.90,
    },
    # ── Arabic — axis-perspective on Oman ──
    {
        # census: 403 -> Google News (Arabic)
        'name': 'Al Mayadeen (Arabic)',
        'url':  'https://news.google.com/rss/search?q=site:almayadeen.net+%D8%B9%D9%85%D8%A7%D9%86&hl=ar&gl=LB&ceid=LB:ar',
        'lang': 'ar',
        'weight': 0.85,
    },
    {
        'name': 'Al-Manar (Arabic)',
        'url':  'https://news.google.com/rss/search?q=site:almanar.com.lb&hl=ar&gl=LB&ceid=LB:ar',   # census: /rss/feed/news/ was 404; /rss is healthy elsewhere
        'lang': 'ar',
        'weight': 0.80,
    },
    {
        'name': 'Al Jazeera Arabic',
        'url':  'https://www.aljazeera.net/aljazeerarss',
        'lang': 'ar',
        'weight': 0.95,
    },
    # ── Iranian sources — Iranian commentary on Oman channel ──
    {
        'name': 'Iran International (English)',
        'url':  'https://news.google.com/rss/search?q=site:iranintl.com/en&hl=en&gl=US&ceid=US:en',
        'lang': 'en',
        'weight': 0.85,
    },
    {
        # census: host does not resolve from Render -> Google News
        'name': 'Tasnim News (English)',
        'url':  'https://news.google.com/rss/search?q=site:tasnimnews.com+oman&hl=en&gl=US&ceid=US:en',
        'lang': 'en',
        'weight': 0.75,
    },
    {
        # census: connection reset -> Google News
        'name': 'Press TV (Iranian state, EN)',
        'url':  'https://news.google.com/rss/search?q=site:presstv.ir+oman&hl=en&gl=US&ceid=US:en',
        'lang': 'en',
        'weight': 0.70,
    },
    # ── Google News Oman-specific (English aggregator) ──
    {
        'name': 'Google News — Oman (EN)',
        'url':  'https://news.google.com/rss/search?q=oman+sultan+OR+muscat+OR+salalah&hl=en&gl=US&ceid=US:en',
        'lang': 'en',
        'weight': 0.85,
    },
    # ── v1.1 (Nov 11 2026): ports, energy and Omani waters ──
    {
        'name': 'Google News — Oman ports & energy',
        'url':  'https://news.google.com/rss/search?q=(Salalah+OR+Sohar+OR+Duqm+OR+%22Mina+al+Fahal%22+OR+%22Oman+LNG%22)+(port+OR+shipping+OR+terminal+OR+exports)&hl=en&gl=US&ceid=US:en',
        'lang': 'en',
        'weight': 0.85,
    },
    {
        'name': 'Google News — Hormuz & Omani waters',
        'url':  'https://news.google.com/rss/search?q=(%22Strait+of+Hormuz%22+OR+Musandam+OR+%22Gulf+of+Oman%22)+(Oman+OR+Omani)&hl=en&gl=US&ceid=US:en',
        'lang': 'en',
        'weight': 0.85,
    },
    # ── Google News Oman-specific (Arabic aggregator) ──
    {
        'name': 'Google News — Oman (AR)',
        'url':  'https://news.google.com/rss/search?q=%D8%B9%D9%85%D8%A7%D9%86+%D8%B3%D9%84%D8%B7%D8%A7%D9%86+OR+%D9%85%D8%B3%D9%82%D8%B7&hl=ar&gl=OM&ceid=OM:ar',
        'lang': 'ar',
        'weight': 0.85,
    },
]


# ============================================
# GDELT QUERIES — multi-language
# ============================================
GDELT_QUERIES = {
    'eng': '(oman OR muscat OR salalah OR duqm OR sohar OR musandam OR "sultan haitham") AND (mediation OR threat OR succession OR strike OR diplomacy OR port OR tanker OR blockade)',
    'ara': '(عمان OR مسقط OR صلالة OR الدقم OR "السلطان هيثم") AND (وساطة OR تهديد OR استهداف OR محادثات)',
    'fas': '(عمان OR مسقط OR صلاله OR الدقم OR "سلطان هیثم") AND (میانجیگری OR گفتگو OR تهدید)',
    'heb': '(עומאן OR מוסקט OR "סולטן הית\'אם") AND (תיווך OR איום OR שיחות)',
}


# ============================================
# REDIS HELPERS (Upstash REST)
# ============================================
def _redis_get(key):
    if not UPSTASH_REDIS_URL or not UPSTASH_REDIS_TOKEN:
        return None
    try:
        r = requests.get(
            f"{UPSTASH_REDIS_URL}/get/{key}",
            headers={'Authorization': f'Bearer {UPSTASH_REDIS_TOKEN}'},
            timeout=5,
        )
        if r.ok:
            data = r.json().get('result')
            if data:
                return json.loads(data) if isinstance(data, str) else data
    except Exception as e:
        print(f"[Oman Rhetoric Redis] GET error: {str(e)[:80]}")
    return None


def _redis_set(key, value, ttl=None):
    if not UPSTASH_REDIS_URL or not UPSTASH_REDIS_TOKEN:
        return False
    try:
        params = {}
        if ttl:
            params['EX'] = ttl
        r = requests.post(
            f"{UPSTASH_REDIS_URL}/set/{key}",
            headers={
                'Authorization': f'Bearer {UPSTASH_REDIS_TOKEN}',
                'Content-Type': 'application/json',
            },
            params=params,
            data=json.dumps(value),
            timeout=5,
        )
        return r.ok
    except Exception as e:
        print(f"[Oman Rhetoric Redis] SET error: {str(e)[:80]}")
        return False


def _redis_command(*parts):
    """One Upstash command. (ok, result)."""
    if not UPSTASH_REDIS_URL or not UPSTASH_REDIS_TOKEN:
        return False, None
    try:
        r = requests.post(UPSTASH_REDIS_URL,
                          headers={'Authorization': f'Bearer {UPSTASH_REDIS_TOKEN}',
                                   'Content-Type': 'application/json'},
                          json=list(parts), timeout=5)
        return r.ok, (r.json().get('result') if r.ok else None)
    except Exception as e:
        print(f"[Oman Rhetoric Redis] {parts[0]} error: {str(e)[:80]}")
        return False, None


def _save_history(result):
    """Dec 24 2026: the trail this file always promised. One line per scan,
    newest first, 336 kept, no expiry. theatre_level is the THREAT level, as the
    regional summary reads it; mediation is the influence level beside it."""
    ok, _ = _redis_command('LPUSH', HISTORY_KEY, json.dumps({
        'scanned_at': result.get('scanned_at'),
        'theatre_level': result.get('threat_level'),
        'influence_level': result.get('influence_level'),
        'raw_level': (result.get('level_gate') or {}).get('raw_level'),
        'banner_mode': result.get('banner_mode'),
    }))
    if ok:
        _redis_command('LTRIM', HISTORY_KEY, 0, 335)


# ============================================
# RSS FETCH
# ============================================
def _first_el(item, *tags):
    for t in tags:
        el = item.find(t)
        if el is not None:
            return el
    return None


_BAD_XML_CHARS = re.compile(r'[\x00-\x08\x0b\x0c\x0e-\x1f]')
_BARE_AMP = re.compile(r'&(?!#?[A-Za-z0-9]+;)')


def _lenient_root(content):
    """Parse a feed, tolerating the small faults real feeds have: a BOM or
    blank line before <?xml, control characters, bare '&'."""
    try:
        return ET.fromstring(content)
    except ET.ParseError:
        text = content.decode('utf-8', 'replace') if isinstance(content, bytes) else content
        text = _BAD_XML_CHARS.sub('', text.lstrip('\ufeff \r\n\t'))
        text = _BARE_AMP.sub('&amp;', text)
        return ET.fromstring(text.encode('utf-8'))


def _fetch_rss(url, source_name, weight=0.85, lang='en'):
    """Fetch and parse an RSS feed. Returns list of article dicts.

    Every exit path reports to feed_health (Oct 4 2026). There are four, and
    before today three of them returned quietly:
      - non-2xx          -> returned [] with no trace at all
      - unparseable XML  -> fell to the except, printed, no trace
      - network error    -> fell to the except, printed, no trace
      - success          -> no record either, so even a healthy feed was
                            invisible to the report
    A feed that 404s for a month now says so by name.
    """
    articles = []
    _t0 = time.time()
    _ms = lambda: (time.time() - _t0) * 1000
    try:
        r = requests.get(_ER.fresh_url(url), timeout=(5, 10), headers={
            'User-Agent': OMAN_USER_AGENT
        })
        if not r.ok:
            if _feed_record:
                _feed_record('me', url, items=0, http_status=r.status_code,
                             label=source_name, duration_ms=_ms())
            return []
        root = _lenient_root(r.content)
        items = root.findall('.//item') or root.findall('.//{http://www.w3.org/2005/Atom}entry')
        for item in items[:30]:
            # v1.3.0 (Nov 5 2026): `a or b` on XML elements is a trap -- an
            # element with no children is FALSE, so every found RSS <title>
            # was thrown away and every article dropped. Explicit None checks.
            title_el = _first_el(item, 'title', '{http://www.w3.org/2005/Atom}title')
            link_el  = _first_el(item, 'link', '{http://www.w3.org/2005/Atom}link')
            desc_el  = _first_el(item, 'description', '{http://www.w3.org/2005/Atom}summary')
            pub_el   = _first_el(item, 'pubDate', '{http://www.w3.org/2005/Atom}published')
            title = title_el.text if title_el is not None else ''
            link = link_el.text if link_el is not None and link_el.text else (
                link_el.get('href', '') if link_el is not None else ''
            )
            desc = desc_el.text if desc_el is not None else ''
            pub  = pub_el.text  if pub_el is not None  else ''
            if title and link:
                articles.append({
                    'title':       title.strip(),
                    'description': (desc or '').strip(),
                    'url':         link.strip(),
                    'publishedAt': pub.strip(),
                    'source':      {'name': source_name},
                    'feed_type':   'rss',
                    'language':    lang,
                    'source_weight_override': weight,
                })
        if _feed_record:
            # items=0 on a 200 is a FACT, not a failure -- feed_health
            # classifies 'reached but quiet' separately from 'refused'.
            _feed_record('me', url, items=len(articles),
                         http_status=r.status_code,
                         label=source_name, duration_ms=_ms())
    except Exception as e:
        print(f"[Oman RSS] {source_name} error: {str(e)[:100]}")
        if _feed_record:
            # Covers both a dead host and XML this parser cannot read.
            # Either way the feed yielded nothing and the reason is kept.
            _feed_record('me', url, items=0, error=e,
                         label=source_name, duration_ms=_ms())
    return articles


# ============================================
# GDELT FETCH
# ============================================
def _fetch_gdelt(query, language='eng', max_records=20):
    """Fetch one GDELT query.

    Routed through the shared gateway. The direct path below is kept only
    as a fallback for a backend without the module; note its timeout=8,
    which is one of the two faults the gateway exists to fix.
    """
    if _GDELT_GATEWAY and _gw_gdelt:
        raw = _gw_gdelt(query + ' sourcelang:' + language,
                        language=language, timespan='2d',
                        maxrecords=max_records, label=f'oman/{language}')
        return [{
            'title':       a.get('title', '') or '',
            'description': a.get('title', '') or '',
            'url':         a.get('url', '') or '',
            'publishedAt': a.get('published', '') or '',
            'source':      {'name': a.get('source') or 'GDELT'},
            'feed_type':   'gdelt',
            'language':    language[:2],
        } for a in (raw or [])]

    articles = []
    try:
        params = {
            'query':       query + ' sourcelang:' + language,
            'mode':        'ArtList',
            'format':      'JSON',
            'maxrecords':  max_records,
            'timespan':    '2d',
            'sort':        'DateDesc',
        }
        r = requests.get(GDELT_BASE_URL, params=params, timeout=8)
        if not r.ok:
            print(f"[Oman GDELT] {language} HTTP {r.status_code}")
            return []
        data = r.json()
        for art in data.get('articles', []):
            articles.append({
                'title':       art.get('title', ''),
                'description': art.get('title', ''),
                'url':         art.get('url', ''),
                'publishedAt': art.get('seendate', ''),
                'source':      {'name': art.get('domain', 'GDELT')},
                'feed_type':   'gdelt',
                'language':    language[:2],
            })
    except Exception as e:
        print(f"[Oman GDELT] {language} error: {str(e)[:100]}")
    return articles


# ============================================
# NEWSAPI FETCH (fallback)
# ============================================
def _fetch_newsapi(query, language='en', max_records=20):
    if not NEWSAPI_KEY:
        return []
    try:
        r = requests.get(
            'https://newsapi.org/v2/everything',
            params={
                'q':         query,
                'language':  language,
                'pageSize':  max_records,
                'sortBy':    'publishedAt',
                'apiKey':    NEWSAPI_KEY,
            },
            timeout=8,
        )
        if not r.ok:
            return []
        data = r.json()
        out = []
        for art in data.get('articles', []):
            out.append({
                'title':       art.get('title', '') or '',
                'description': art.get('description', '') or '',
                'url':         art.get('url', '') or '',
                'publishedAt': art.get('publishedAt', '') or '',
                'source':      art.get('source', {'name': 'NewsAPI'}),
                'feed_type':   'newsapi',
                'language':    language,
            })
        return out
    except Exception as e:
        print(f"[Oman NewsAPI] error: {str(e)[:100]}")
        return []


# ============================================
# AGGREGATE FETCH
# ============================================
def _fetch_all_articles():
    """Fetch from all sources. Returns deduplicated list."""
    articles = []

    # RSS feeds
    for src in RHETORIC_RSS_FEEDS:
        try:
            fetched = _fetch_rss(
                src['url'],
                src['name'],
                weight=src.get('weight', 0.85),
                lang=src.get('lang', 'en'),
            )
            articles.extend(fetched)
        except Exception as e:
            print(f"[Oman RSS] {src.get('name', 'unknown')} error: {str(e)[:80]}")

    # GDELT — all language queries
    gdelt_count = 0
    for language, query in GDELT_QUERIES.items():
        try:
            fetched = _fetch_gdelt(query, language=language)
            articles.extend(fetched)
            gdelt_count += len(fetched)
            time.sleep(0.5)  # polite spacing between languages
        except Exception as e:
            print(f"[Oman GDELT] {language} error: {str(e)[:80]}")

    # NewsAPI fallback if GDELT thin
    newsapi_count = 0
    if gdelt_count < 10:
        print(f"[Oman NewsAPI] GDELT returned only {gdelt_count} articles -- triggering fallback")
        newsapi_queries = [
            'Oman Sultan Haitham OR Muscat OR Salalah',
            '"Oman mediation" OR "Muscat channel" OR "Witkoff Oman"',
            'Duqm OR Dhofar OR "Sultan of Oman"',
        ]
        for q in newsapi_queries:
            try:
                fetched = _fetch_newsapi(query=q, language='en', max_records=20)
                articles.extend(fetched)
                newsapi_count += len(fetched)
                time.sleep(0.3)
            except Exception as e:
                print(f"[Oman NewsAPI] query error: {str(e)[:80]}")

    # ── Brave Search fallback (multi-language) ──
    # Per Rachel: EN + AR + FA + HE
    brave_count = 0
    # Prefer the shared gateway; fall back to app.fetch_brave_news only if
    # the gateway module is absent. The gateway is what keeps this
    # module's spend inside the platform's daily budget rather than
    # competing with every other tracker for the same monthly pool.
    _brave_call = None
    if _BRAVE_GATEWAY and _gw_brave:
        def _brave_call(q, count=15, freshness='pw', search_lang=None,
                        country=None):
            return _gw_brave(q, count=count, freshness=freshness,
                             search_lang=search_lang, country=country,
                             label=f'oman/{search_lang or "en"}')
    elif _BRAVE_AVAILABLE and _fetch_brave:
        _brave_call = _fetch_brave

    if _brave_call and (gdelt_count + newsapi_count) < 15:
        print(f"[Oman Brave] GDELT+NewsAPI returned {gdelt_count + newsapi_count} -- triggering Brave multi-lang fallback")
        # English
        for q in ['Oman Sultan Haitham mediation', 'Salalah Duqm Oman security']:
            try:
                fetched = _brave_call(q, count=15, freshness='pw',
                                      search_lang='en', country='us')
                articles.extend(fetched)
                brave_count += len(fetched)
                time.sleep(1.1)
            except Exception as e:
                print(f"[Oman Brave EN] query error: {str(e)[:80]}")
        # Arabic
        for q in ['عمان السلطان هيثم وساطة', 'صلالة الدقم عمان']:
            try:
                fetched = _brave_call(q, count=10, freshness='pw',
                                      search_lang='ar', country='us')
                articles.extend(fetched)
                brave_count += len(fetched)
                time.sleep(1.1)
            except Exception as e:
                print(f"[Oman Brave AR] query error: {str(e)[:80]}")
        # Persian
        for q in ['عمان مسقط مذاکرات']:
            try:
                fetched = _brave_call(q, count=10, freshness='pw',
                                      search_lang=None, country=None)
                articles.extend(fetched)
                brave_count += len(fetched)
                time.sleep(1.1)
            except Exception as e:
                print(f"[Oman Brave FA] query error: {str(e)[:80]}")
        # Hebrew
        for q in ['עומאן תיווך איראן']:
            try:
                fetched = _brave_call(q, count=10, freshness='pw',
                                      search_lang='he', country=None)
                articles.extend(fetched)
                brave_count += len(fetched)
                time.sleep(1.1)
            except Exception as e:
                print(f"[Oman Brave HE] query error: {str(e)[:80]}")

    print(f"[Oman Rhetoric] Total articles fetched: {len(articles)} "
          f"(GDELT={gdelt_count}, NewsAPI={newsapi_count}, Brave={brave_count})")

    # Deduplicate by URL
    seen = set()
    unique = []
    for art in articles:
        key = art.get('url') or art.get('title', '')
        if key and key not in seen:
            seen.add(key)
            unique.append(art)

    print(f"[Oman Rhetoric] After dedup: {len(unique)} articles")
    # Dec 24 2026: old stories never set a level (recency_gate.py, shared with Africa and Asia).
    unique, _recency = _ER.fresh(unique, 'Oman Rhetoric')
    return unique


# ============================================
# ARTICLE CLASSIFICATION
# ============================================
# Dec 24 2026 (correction, the Asia #37 lesson): a tripwire (L4) counts only
# when the HEADLINE, without the publisher's name, carries the tripwire AND
# names Oman or an Omani place. A tanker struck off Yemen, or another
# country's sultan, can share the words; the body often names Oman in passing.
# Bare Arabic 'عمان' is left out on purpose: it is also Amman, Jordan.
OMAN_HEADLINE_ANCHORS = [
    'oman', 'omani', 'muscat', 'salalah', 'duqm', 'sohar', 'musandam', 'khasab', 'dhofar',
    'haitham', 'theyazin', 'busaidi', 'sayyid badr', 'mina al fahal', 'qalhat', 'hormuz',
    'سلطنة عمان', 'سلطان عمان', 'خليج عمان', 'العماني', 'العمانية', 'عماني', 'عمانية',
    'مسقط', 'صلالة', 'الدقم', 'صحار', 'مسندم', 'خصب', 'ظفار', 'هيثم', 'هرمز',
]


def _score_article_for_actor(article, actor_key, actor_def):
    """Score an article for a specific actor. Returns (level, trigger_phrase)."""
    # Dec 24 2026 (correction): the headline without the publisher's name plus
    # the description, so "... - Oman Observer" never puts a story on Oman.
    text = _ER.match_text(article).lower()
    head = _ER.headline_of(article).lower()

    ctx = actor_def.get('context_required')
    if ctx and not any(c in text for c in ctx):
        return 0, None          # v1.5.0: the place matched, the subject did not
    for kw in actor_def.get('keywords', []):
        if _ER.phrase_in(kw.lower(), text):     # Dec 24 2026: whole words
            for tw in actor_def.get('tripwires', []):
                if (_ER.phrase_in(tw.lower(), text) and _ER.phrase_in(tw.lower(), head)
                        and any(_ER.phrase_in(k, head) for k in OMAN_HEADLINE_ANCHORS)):
                    return 4, tw
            return 1, kw
    return 0, None


def _classify_articles(articles):
    """Classify each article against the 6 actors. Returns per-actor result dict."""
    actor_results = {
        actor_id: {
            'statement_count': 0,
            'max_level': 0,
            'top_articles': [],
            'trigger_phrases': [],
        }
        for actor_id in ACTORS.keys()
    }

    # v1.1: tripwire corroboration -- (actor, phrase) -> set of outlet names
    tw_outlets = {}

    for article in articles:
        for actor_id, actor_def in ACTORS.items():
            level, phrase = _score_article_for_actor(article, actor_id, actor_def)
            if level >= 4:
                # Dec 24 2026, the shared evidence rule: the outlet is the one
                # that published the story (not the feed it came through), and
                # last year's event does not count as this week's.
                tw_outlets.setdefault((actor_id, phrase), set()).update(
                    _ER.tripwire_outlets(phrase, [article]))
            if level > 0:
                weight = article.get('source_weight_override', 0.85)
                level = min(5, int(round(level * weight + 0.4)))
                actor_results[actor_id]['statement_count'] += 1
                actor_results[actor_id]['max_level'] = max(
                    actor_results[actor_id]['max_level'], level
                )
                if phrase and phrase not in actor_results[actor_id]['trigger_phrases']:
                    actor_results[actor_id]['trigger_phrases'].append(phrase)
                art_copy = dict(article)
                art_copy['escalation_level'] = level
                art_copy['trigger_phrase']   = phrase
                actor_results[actor_id]['top_articles'].append(art_copy)

    # v1.5.0: keep the SHARPEST five, not the first five in feed order -- a
    # level-1 mention must never sit above a tripwire hit.
    for r in actor_results.values():
        r['top_articles'] = sorted(r['top_articles'], key=lambda a: -int(a.get('escalation_level') or 0))[:5]

    # v1.1 EVIDENCE RULE: L3+ needs 2+ separate outlets. A tripwire one outlet
    # reports is L2 ("reported, not confirmed") until a second carries it.
    for actor_id, r in actor_results.items():
        if r['max_level'] < 3:
            continue
        confirmed = [ph for (aid, ph), outs in tw_outlets.items() if aid == actor_id and len(outs) >= 2]
        if not confirmed:
            r['max_level'] = 2
            r['evidence'] = 'single_source'
        else:
            r['evidence'] = 'corroborated'
            r['confirmed_tripwires'] = confirmed[:5]
    return actor_results


# ============================================
# COMPOSITE VECTOR COMPUTATION
# ============================================
def _compute_vectors(actor_results, cross_signals):
    """
    Compute composite threat and influence vectors.
    Apply cross-theater fingerprint boosts to actor levels first.
    """
    actor_levels = {aid: actor_results[aid]['max_level'] for aid in ACTORS.keys()}
    # Dec 23 2026 banner rule: THREAT/INFLUENCE MODE needs Oman's own
    # corroborated reporting (two outlets at L3+). A boost borrowed from
    # another tracker can raise a level on the page, but it cannot switch
    # the banner into a mode by itself.
    own_levels = dict(actor_levels)
    actor_levels, boosts = _apply_cross_theater_boosts(actor_levels, cross_signals)

    # Re-write boosted levels back into actor_results for display
    for aid in ACTORS.keys():
        actor_results[aid]['max_level'] = actor_levels.get(aid, 0)

    threat_actors = [aid for aid, a in ACTORS.items() if a.get('feeds_into') == 'threat']
    influence_actors = [aid for aid, a in ACTORS.items() if a.get('feeds_into') == 'influence']

    threat_level    = max((actor_levels.get(aid, 0) for aid in threat_actors),    default=0)
    influence_level = max((actor_levels.get(aid, 0) for aid in influence_actors), default=0)
    own_threat_level    = max((own_levels.get(aid, 0) for aid in threat_actors),    default=0)
    own_influence_level = max((own_levels.get(aid, 0) for aid in influence_actors), default=0)

    # Display banner determination (Rachel's spec; Dec 23 2026: own reads only)
    if own_threat_level >= 3:
        banner_mode  = 'THREAT'
        banner_color = '#dc2626' if threat_level >= 4 else '#ea580c'
        banner_label = 'THREAT MODE'
    elif own_influence_level >= 3:
        banner_mode  = 'INFLUENCE'
        banner_color = '#7c3aed'
        banner_label = 'INFLUENCE MODE'
    elif threat_level >= 1:
        banner_mode  = 'MONITORING'
        banner_color = '#0ea5e9'
        banner_label = 'MONITORING'
    else:
        banner_mode  = 'QUIET'
        banner_color = '#16a34a'
        banner_label = 'QUIET — STABLE'

    return {
        'threat_level':       threat_level,
        'influence_level':    influence_level,
        'banner_mode':        banner_mode,
        'banner_color':       banner_color,
        'banner_label':       banner_label,
        'cross_theater_boosts': boosts,
        'actor_results':      actor_results,
    }


# ============================================
# CROSS-THEATER FINGERPRINT WRITE
# ============================================
def _write_crosstheater_signal(result):
    """Oman writes its fingerprint for other trackers to read."""
    try:
        existing = _redis_get(CROSSTHEATER_KEY) or {}
        actors = result.get('actors', {})

        threat_level    = result.get('threat_level', 0)
        influence_level = result.get('influence_level', 0)

        existing['oman'] = {
            'ts':                       datetime.now(timezone.utc).isoformat(),
            'theatre':                  'Oman',
            'node_class':               'mediation',
            'is_stability_anchor':      True,
            'threat_level':             threat_level,
            'influence_level':          influence_level,
            'mediation_active':         actors.get('mediation_activity', {}).get('max_level', 0) >= 3,
            'salalah_under_threat':     actors.get('external_threats_inbound', {}).get('max_level', 0) >= 3,
            'succession_watch_active':  actors.get('succession_watch', {}).get('max_level', 0) >= 2,
            'sultan_health_concern':    actors.get('succession_watch', {}).get('max_level', 0) >= 3,
            # v1.4: the bypass and the strait -- other trackers (Yemen, Iran, the
            # GPI chokepoint read) can see when Oman's own waters or ports are hit
            'ports_disrupted':          actors.get('ports_energy', {}).get('max_level', 0) >= 4,
            'omani_waters_pressure':    actors.get('hormuz_omani_waters', {}).get('max_level', 0),
            'banner_mode':              result.get('banner_mode', 'QUIET'),
            'actor_levels': {
                aid: actors.get(aid, {}).get('max_level', 0) for aid in ACTORS.keys()
            },
        }
        _redis_set(CROSSTHEATER_KEY, existing, ttl=8 * 3600)
        print(f"[Oman Rhetoric] ✅ Cross-theater fingerprint written "
              f"(threat={threat_level}, influence={influence_level})")
    except Exception as e:
        print(f"[Oman Rhetoric] Cross-theater write error: {e}")


SPOKE_TTL_HOURS = 30   # same as the WHA spoke writers; the reader calls >24h stale


def _write_iran_spoke(result):
    """v1.4.1 -- Oman's seat on the IRAN wheel.

    Until now the spoke reader found Oman only in the collective fingerprint,
    which carries threat_level / influence_level -- names the reader does not
    read as a level -- so Oman sat on the Iran wheel as DARK L0 every cycle,
    even with the Muscat channel busy. Wrong number, confidently displayed.

    The Iran-Oman relationship runs on two tracks, and the spoke takes the
    higher of them:
      * the channel  -- mediation_activity (Muscat hosting / carrying talks)
      * the pressure -- Iran rhetoric naming Salalah or Duqm (read from the
                        Iran tracker's own fingerprint) and pressure in Omani
                        waters at Hormuz
    The mediation level is the relationship being USED, not a threat. The
    node class ('mediation') tells the wheel how to colour that meaning.
    """
    try:
        actors = result.get('actors', {}) or {}
        cs     = result.get('cross_theater_signals', {}) or {}
        def _lvl(aid):
            try:
                return int(actors.get(aid, {}).get('max_level', 0) or 0)
            except (TypeError, ValueError):
                return 0

        channel  = _lvl('mediation_activity')
        waters   = _lvl('hormuz_omani_waters')
        pressure = max(3 if cs.get('iran_salalah_targeted') else 0,
                       2 if cs.get('iran_duqm_logistics_active') else 0,
                       waters)
        lvl = max(channel, pressure)

        parts = []
        if cs.get('iran_salalah_targeted'):
            parts.append('Iranian rhetoric is naming Salalah port')
        if cs.get('iran_duqm_logistics_active'):
            parts.append('Iranian rhetoric is naming the Duqm base')
        if waters >= 2:
            parts.append('pressure in Omani waters at Hormuz (L%d)' % waters)
        if channel >= 3:
            parts.insert(0, 'the Muscat channel is active (L%d)' % channel)
        elif channel >= 1:
            parts.insert(0, 'routine Muscat channel coverage (L%d)' % channel)

        n = sum(int(actors.get(a, {}).get('statement_count', 0) or 0)
                for a in ('mediation_activity', 'hormuz_omani_waters', 'external_threats_inbound'))
        if parts:
            top = 'Iran-Oman: ' + '; '.join(parts) + '.'
        elif n:
            top = 'Iran-Oman: routine coverage (%d items), no channel or pressure signal.' % n
        else:
            top = 'No Iran-Oman reporting reached the scanners this cycle -- unread, not calm.'

        key  = 'spoke:iran:oman'
        prev = _redis_get(key) or {}
        try:
            p = int(prev.get('level'))
            direction = 'expanding' if lvl > p else ('contracting' if lvl < p else 'holding')
        except (TypeError, ValueError):
            direction = 'holding'
        conf = 'corroborated' if lvl >= 3 else ('reported' if n else 'no_evidence')
        # v1.4.2 -- which track is lit. If the channel is at least as loud as
        # the pressure, the wheel draws this spoke as DIPLOMATIC (GPI blue) and
        # keeps it out of Iran's convergence count. If Iran is leaning on Oman
        # harder than it is talking through it, it is pressure, on the threat
        # palette, and it counts.
        track = 'diplomatic' if (channel >= 2 and channel >= pressure) else 'pressure'

        _redis_set(key, {
            'ts':           datetime.now(timezone.utc).isoformat(),
            'hub':          'iran',
            'country':      'oman',
            'level':        lvl,
            'channel_level':  channel,
            'pressure_level': pressure,
            'node_class':   'mediation',
            'top_signal':   top,
            'why':          'Muscat is the oldest working channel between Tehran and Washington -- '
                            'and Salalah, Duqm and the Musandam side of Hormuz are what Iran can lean on.',
            'items':        n,
            'relationship': 'mediation',
            'track':        track,
            'trajectory':   {'direction': direction, 'level': lvl, 'confidence': conf},
            'source':       'rhetoric_tracker_oman v%s' % OMAN_TRACKER_VERSION,
        }, ttl=SPOKE_TTL_HOURS * 3600)
        print(f"[Oman Rhetoric] ✅ spoke:iran:oman written (L{lvl}: channel={channel}, pressure={pressure})")
    except Exception as e:
        print(f"[Oman Rhetoric] Iran spoke write error: {e}")


# ============================================
# SOURCE COUNTS
# ============================================
def _compute_source_counts(articles):
    counts = {
        'gdelt':   0,
        'rss':     0,
        'newsapi': 0,
        'brave':   0,
    }
    for art in articles:
        ft = (art.get('feed_type') or '').lower()
        if ft in counts:
            counts[ft] += 1
        else:
            counts['rss'] += 1
    return counts


# ============================================
# MAIN SCAN
# ============================================
def run_oman_rhetoric_scan(force=False):
    global _rhetoric_running
    if _rhetoric_running and not force:
        cached = _redis_get(RHETORIC_CACHE_KEY)
        if cached:
            cached['scan_in_progress'] = True
            return cached
    _rhetoric_running = True

    try:
        scan_start = time.time()
        articles = _fetch_all_articles()
        # US spoke (Dec 24 2026): reads the articles above, no fetch of its own.
        try:
            import us_spoke_countries
            us_spoke_countries.run('oman', articles)
        except Exception as _us_err:
            print(f"[US spokes] oman skipped: {str(_us_err)[:80]}")
        # China's line (Dec 27 2026): the articles above and one search of its own. It never moves this country's level.
        try:
            import china_gulf_lines
            china_gulf_lines.run('oman', articles)
        except Exception as _cn_err:
            print(f"[China lines] oman skipped: {str(_cn_err)[:80]}")
        articles_classified = _classify_articles(articles)

        cross_signals = _read_cross_theater_signals()
        composite     = _compute_vectors(articles_classified, cross_signals)

        actors_out = {}
        for aid, defn in ACTORS.items():
            ar = articles_classified[aid]
            level = ar['max_level']
            actors_out[aid] = {
                'name':              defn['name'],
                'role':              defn['role'],
                'icon':              defn['icon'],
                'flag':              defn['flag'],
                'color':             defn['color'],
                'description':       defn['description'],
                'feeds_into':        defn['feeds_into'],
                'escalation_level':  level,
                'max_level':         level,
                'statement_count':   ar['statement_count'],
                'top_articles':      ar['top_articles'],
                'escalation_phrase': (ar['trigger_phrases'][0] if ar['trigger_phrases'] else None),
                'silence_alert':     ar['statement_count'] == 0,
                'evidence':          ar.get('evidence'),
                # v1.5.0 -- which cross-theater read moved this actor, in words
                'crosstheater_boost': next((b for b in (composite.get('cross_theater_boosts') or [])
                                            if aid in b or {'external_threats_inbound': 'external_threats',
                                                            'mediation_activity': 'mediation'}.get(aid, '#') in b), None),
            }

        result = {
            'success':              True,
            'theatre':              'Oman',
            'theatre_color':        '#0ea5e9',
            'version':              OMAN_TRACKER_VERSION,
            'feed_health_wired':     _FEED_HEALTH,

            # Composite scoring
            'threat_level':         composite['threat_level'],
            'influence_level':      composite['influence_level'],
            'banner_mode':          composite['banner_mode'],
            'banner_color':         composite['banner_color'],
            'banner_label':         composite['banner_label'],

            'actors':               actors_out,
            'articles_scanned':     len(articles),
            'source_counts':        _compute_source_counts(articles),
            'gdelt_gateway_in_use': _GDELT_GATEWAY,
            'brave_gateway_in_use': _BRAVE_GATEWAY,
            'brave_budget':         (_gw_brave_stats() if _gw_brave_stats
                                     else {'note': 'brave_gateway not installed'}),
            'cross_theater_boosts': composite['cross_theater_boosts'],
            'cross_theater_signals': cross_signals,
            'scan_time_seconds':    round(time.time() - scan_start, 2),
            'scanned_at':           datetime.now(timezone.utc).isoformat(),
            'timestamp':            datetime.now(timezone.utc).isoformat(),
            'total_articles':       len(articles),
        }

        # Signal interpreter — Red Lines + So What + Historical Matches + Top Signals (v2.0)
        if _INTERPRETER_AVAILABLE:
            try:
                result['red_lines']          = check_red_lines(result)
                result['so_what']            = build_so_what(result)
                result['historical_matches'] = build_historical_matches(result)
                # v2.0: emit top_signals[] for BLUF / GPI consumption
                result['top_signals']        = build_top_signals(result)
            except Exception as e:
                print(f"[Oman Interpreter] error: {str(e)[:120]}")
                result['red_lines']   = []
                result['so_what']     = None
                result['top_signals'] = []
        else:
            result['red_lines']   = []
            result['so_what']     = None
            result['top_signals'] = []

        # Dec 23 2026: the shared level rule (level_gate.py) has the last word on
        # the threat and influence levels, before anything is cached or written
        # for other trackers: volume reaches L2; L3 needs changing rhetoric or
        # converging threads; L4+ needs two kinds of support. The raw level stays
        # in result['level_gate'].
        try:
            import level_gate
            result = level_gate.apply(result, 'oman', ladder=None,
                                      level_keys=('threat_level', 'influence_level'), articles=articles)
        except Exception as _lg_err:
            print(f"[Oman Rhetoric] level gate skipped: {str(_lg_err)[:80]}")

        # Dec 24 2026 (the user's rhetoric rule): Iranian and Houthi threats
        # aimed at Oman, counted as statements against each actor's own
        # baseline. A pattern flags the page and can lift the threat level to
        # L3, never higher. After the level gate: the pattern is itself the
        # changing rhetoric the gate asks for.
        if _RP is not None:
            try:
                _rp = _RP.read_target(articles, 'oman', [('iran', None), ('houthis', 'iran')])
                result = _RP.apply_lift(result, _rp, 'oman', level_keys=('threat_level',))
            except Exception as _rp_err:
                print(f"[Oman Rhetoric] rhetoric pattern skipped: {str(_rp_err)[:80]}")

        # Cross-theater fingerprint write
        _write_crosstheater_signal(result)
        _write_iran_spoke(result)

        # Cache
        _redis_set(RHETORIC_CACHE_KEY, result, ttl=24 * 3600)
        _save_history(result)

        return result
    except Exception as e:
        import traceback
        print(f"[Oman Rhetoric] scan error: {e}")
        traceback.print_exc()
        return {'success': False, 'error': str(e)[:200]}
    finally:
        _rhetoric_running = False


def get_oman_rhetoric_cache():
    return _redis_get(RHETORIC_CACHE_KEY)


# ============================================
# BACKGROUND REFRESH
# ============================================
def _background_refresh():
    # Sep 27 2026 -- ONE instance scans. Render runs two instances of this
    # backend, and each one started its own copy of this thread: two full
    # Oman scans every 12h, hitting the same RSS, GDELT and Brave sources.
    try:
        from instance_lock import own_this_job as _own_job
    except ImportError:
        _own_job = None
        print("[Oman Rhetoric] instance_lock not installed -- "
              "this thread scans on EVERY instance (duplicated work)")
    time.sleep(90)  # boot delay
    while True:
        if _own_job and not _own_job('oman_rhetoric_scan'):
            time.sleep(300)     # standby: take over if the owner dies
            continue
        try:
            print("[Oman Rhetoric] Background refresh starting...")
            run_oman_rhetoric_scan(force=True)
        except Exception as e:
            print(f"[Oman Rhetoric] Background refresh error: {str(e)[:80]}")
        time.sleep(SCAN_INTERVAL_HOURS * 3600)


def start_background_refresh():
    t = threading.Thread(target=_background_refresh, daemon=True)
    t.start()
    print("[Oman Rhetoric] Background refresh thread started")


# ============================================
# FLASK ENDPOINTS
# ============================================
_OMAN_SCAN_GATE = threading.Lock()   # Nov 8 2026: one on-demand scan at a time


def register_oman_rhetoric_routes(app):
    """Register /api/rhetoric/oman endpoints on the Flask app."""

    @app.route('/api/rhetoric/oman', methods=['GET'])
    def oman_rhetoric():
        force = request.args.get('force', '').lower() in ('true', '1', 'yes')

        if not force:
            cached = _redis_get(RHETORIC_CACHE_KEY)
            if cached:
                cached['from_cache'] = True
                return jsonify(cached)

        # Nov 8 2026: ONE scan at a time. With an empty cache, every visitor
        # (and every ?force) used to start its own full scan -- a pile of
        # parallel scans is one suspect for the daily out-of-memory restart.
        if not _OMAN_SCAN_GATE.acquire(blocking=False):
            cached = _redis_get(RHETORIC_CACHE_KEY)
            if cached:
                cached['from_cache'] = True
                cached['scan_in_progress'] = True
                return jsonify(cached)
            return jsonify({'success': False, 'awaiting_scan': True,
                            'message': 'A scan is already running -- try again in a few minutes.'}), 202

        def _gated_scan():
            try:
                return run_oman_rhetoric_scan(True)
            finally:
                _OMAN_SCAN_GATE.release()

        # Non-blocking scan with 25s timeout — return cached if scan takes longer
        from concurrent.futures import ThreadPoolExecutor
        executor = ThreadPoolExecutor(max_workers=1)
        future = executor.submit(_gated_scan)
        executor.shutdown(wait=False)

        try:
            result = future.result(timeout=25)
            return jsonify(result)
        except Exception:
            cached = _redis_get(RHETORIC_CACHE_KEY)
            if cached:
                cached['from_cache'] = True
                cached['scan_triggered'] = True
                return jsonify(cached)
            return jsonify({'success': False, 'error': 'Scan timeout, no cache available'}), 503

    @app.route('/api/rhetoric/oman/history', methods=['GET'])
    def oman_rhetoric_history():
        ok, rows = _redis_command('LRANGE', HISTORY_KEY, 0, 119)
        history = [json.loads(x) for x in (rows or [])][::-1]      # oldest first
        return jsonify({'success': bool(ok), 'count': len(history), 'history': history})

    @app.route('/api/rhetoric/oman/summary', methods=['GET'])
    def oman_rhetoric_summary():
        cached = _redis_get(RHETORIC_CACHE_KEY)
        if not cached:
            return jsonify({'success': False, 'error': 'No data yet'}), 404
        actors = cached.get('actors', {})
        _threat = cached.get('threat_level', 0)
        _infl   = cached.get('influence_level', 0)
        return jsonify({
            'success':                True,
            'threat_level':           _threat,
            'influence_level':        _infl,
            'banner_mode':            cached.get('banner_mode', 'QUIET'),
            # ── Hub-render fields (Jul 25 2026) ────────────────────────────
            # The ME regional page rendered "L0 --- / -- articles" because this
            # endpoint published none of the fields a tracker banner needs.
            # Oman is dual-axis: the DOMINANT of threat/influence is the level
            # a single badge should show, since a quiet-threat/active-mediation
            # cycle is not a baseline cycle.
            'theatre_level':          max(int(_threat or 0), int(_infl or 0)),
            'theatre_escalation_level': max(int(_threat or 0), int(_infl or 0)),
            'theatre_label':          cached.get('banner_label')
                                      or cached.get('banner_mode', 'Quiet'),
            'theatre_color':          cached.get('banner_color', '#0ea5e9'),
            'article_count':          cached.get('articles_scanned',
                                                 cached.get('total_articles', 0)),
            'total_articles':         cached.get('total_articles', 0),
            'vector_levels': {
                k: (v or {}).get('escalation_level', 0)
                for k, v in (actors or {}).items()
                if isinstance(v, dict)
            },
            'mediation_active':       actors.get('mediation_activity',       {}).get('escalation_level', 0) >= 3,
            'salalah_under_threat':   actors.get('external_threats_inbound', {}).get('escalation_level', 0) >= 3,
            'succession_watch_active': actors.get('succession_watch',         {}).get('escalation_level', 0) >= 2,
            'scanned_at':             cached.get('scanned_at'),
        })

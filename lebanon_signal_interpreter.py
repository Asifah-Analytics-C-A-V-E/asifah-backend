"""
lebanon_signal_interpreter.py
Asifah Analytics -- ME Backend Module
v1.4.0 (Dec 5 2026)

v1.4.0 -- the internal axis, the week Hizballah supporters fought the army:
  - CIVIL PEACE scenario track (third track beside military + diplomatic):
    Contained -> Street pressure -> State paralysis -> Armed confrontation,
    with the Shia-house split as a modifier.
  - TWO-FRONT TEST: working assumption that a weakened Hizballah cannot fight
    Israel and the Lebanese state at once (Iran wants street pressure short of
    violence, strength held for the Blue Line). quiet / consistent / testing /
    contrary -- 'contrary' is an ALERT.
  - Berri on the INTERNAL axis, read separately from his framework posture.
  - Civil-war text names the active pattern (street vs armed vs 1975-style
    remilitarization) instead of one canned story.

Signal interpretation engine for the Lebanon Rhetoric Tracker.

Lebanon's analytical frame is now FIVE-WAY (v1.2.0):

  1. Is Hezbollah re-activating under Iranian direction
     (not in defense of Lebanon -- in service of the axis)?
  2. Is Israel going to stay in southern Lebanon, expand,
     or can conditions be created for withdrawal?
  3. Will the LAF/GOL ever actually enforce 1701 and give
     Israel confidence to pull back?
  4. Is there a genuine diplomatic off-ramp, and is Hezbollah
     escalating specifically to blow it up?
  5. [NEW v1.2.0] The Trilateral Framework is SIGNED -- is it being
     IMPLEMENTED (Lebanon trending sovereign) or rejected/stalled
     (foreign interference dominates)? Acceptance precedes disarmament.

Key contextual factors baked in:
  - Hezbollah entered the war March 2, 2026 on Iran direction
  - Radwan forces surrendered -- morale signal, sent to die
  - IDF is in south Lebanon creating a buffer zone (Gaza yellow zone model)
  - LAF is largely toothless -- deployment vs. enforcement is different
  - Lebanese Shia public opinion is diverging from Hezbollah
  - Post-Nasrallah Hezbollah is weaker but still armed
  - Syria corridor for re-arming is now contested (post-Assad HTS control)
  - APRIL 2026: Direct Israel-Lebanon talks opened at State Dept --
    first direct contact without diplomatic relations. Hezbollah is
    escalating rockets and street pressure specifically to derail talks.
    This is the dual-track moment: active war + active diplomacy.
  - JUNE 26, 2026: US-Israel-Lebanon TRILATERAL FRAMEWORK signed in
    Washington (14 points + Security Annex: MCG4L coordination cell,
    4-step pilot-zone clearance model, two initial pilot zones -- one
    south of the Litani, one in the northern security zone). GOL (Aoun/
    Salam/Amb. Hamadeh) signed; Israel (Amb. Leiter) signed; US (Rubio)
    mediated. The Framework defines sovereignty as a checklist: state
    monopoly on force, verified Hezbollah disarmament, GOL-only war/peace
    authority, full IDF withdrawal, reconstruction funds walled off from
    non-state groups.
  - REJECTION IS THE CURRENT REALITY (as of signing): Hezbollah SG Qassem
    rejects ("no normalization", weapons stay, unconditional IDF withdrawal);
    a Hezbollah MP warned authorities against enforcing it; Speaker Berri
    (Amal) also rejects. Israel (Netanyahu/Katz) will not withdraw until
    disarmament. US Treasury sanctions (e.g. Sleiman Frangieh) are coercive
    "sticks" meant to move fence-sitters (notably Berri) toward positive steps.
    Acceptance by Hezbollah + Iran is the gate that precedes disarmament.

CHANGELOG:
  v1.3.0 (2026-10-31):
    - Diplomatic scenario labels now carry the date the state began and fit
      the ME BLUF's 40-character slot. "FRAMEWORK SIGNED -- Rejected by
      Hezbollah/Amal, ..." was cut to "...Rejected by Hezbolla" and, undated,
      read as this week's news four months after the June rejection. Now:
      "Signed Jun 26; Hizballah still rejects" (house spelling), with the full
      sentence kept as scenario_detail.
    - framework_signals carries posture_basis: 'reported' when acceptance
      language was actually seen, 'standing since <date>' when the posture is
      the baseline carried forward from signing. Absence of new reporting is
      not new rejection.
  v1.2.0 (2026-06-30):
    - Added _detect_framework_signals() -- Trilateral Framework detection spine
      (signed event + Hezbollah/Iran/Berri acceptance-vs-rejection postures +
      US Treasury sanctions "sticks"). Acceptance-before-disarmament sequencing.
    - Added 4 framework GREEN_LINES (framework_signed, hezbollah_accepts_framework,
      iran_accepts_framework, berri_positive_shift)
    - Refreshed _score_diplomatic_track scenario labels for the post-signing era
    - Surfaced framework posture in _build_so_what (situation + watch)
    - framework_signals added to interpret_signals output (consumed by the Slice 2
      sovereignty-vs-interference implementation read)
  v1.1.0 (2026-04-10):
    - Added GREEN_LINES system (diplomatic off-ramp signals)
    - Added _score_green_lines() function
    - Added _score_diplomatic_track() -- 0-100 diplomatic momentum score
    - Added dual-track output to so_what: military_scenario + diplomatic_scenario
    - Added Hezbollah-disrupting-diplomacy detection
    - Updated interpret_signals() to surface diplomatic_track in output
    - Updated standalone test with diplomatic scenario

Author: RCGG / Asifah Analytics
"""

import re
from datetime import datetime, timezone


# ============================================================
# RED LINE DEFINITIONS (escalation triggers)
# ============================================================
RED_LINES = [
    # ── Category A: Hezbollah re-activation triggers ─────────
    {
        'id':       'hezbollah_military_reactivation',
        'label':    'Hezbollah Military Wing Re-Activation',
        'detail':   'Hezbollah military (Radwan/Islamic Resistance) resumes offensive operations after ceasefire',
        'severity': 3,
        'color':    '#dc2626',
        'icon':     '⚔️',
        'category': 'hezbollah_trigger',
        'source':   'Israeli doctrine -- Hezbollah offensive ops trigger automatic IDF response; ceasefire collapse signal',
    },
    {
        'id':       'litani_violation',
        'label':    'Hezbollah Armed Presence South of Litani',
        'detail':   'Hezbollah forces or weapons confirmed south of Litani River -- core Israeli red line under 1701',
        'severity': 3,
        'color':    '#dc2626',
        'icon':     '🌊',
        'category': 'hezbollah_trigger',
        'source':   'UNSCR 1701; Israeli stated red line -- Litani River is the IDF withdrawal condition',
    },
    {
        'id':       'iran_weapons_resupply',
        'label':    'Iranian Weapons Resupply to Hezbollah',
        'detail':   'Confirmed or credible report of Iranian weapons transfer through Syria corridor to Hezbollah',
        'severity': 3,
        'color':    '#dc2626',
        'icon':     '📦',
        'category': 'iran_coordination',
        'source':   'Pattern analysis -- resupply attempts historically preceded escalation cycles',
    },
    {
        'id':       'idf_buffer_zone_expansion',
        'label':    'IDF Buffer Zone Expansion in Lebanon',
        'detail':   'IDF expands beyond current buffer zone -- signals Israeli intent to hold territory longer',
        'severity': 2,
        'color':    '#f97316',
        'icon':     '🗺️',
        'category': 'israel_trigger',
        'source':   'Gaza yellow zone precedent -- expansion signals failure of diplomatic withdrawal conditions',
    },
    {
        'id':       'qassem_military_authorization',
        'label':    'Qassem Issues Military Authorization Signal',
        'detail':   'Naim Qassem shifts from political to military language -- authorization signal for operations',
        'severity': 2,
        'color':    '#f97316',
        'icon':     '👁️',
        'category': 'hezbollah_trigger',
        'source':   'Pattern analysis -- Qassem political-to-military language shift preceded Hezbollah ops in 2024',
    },
    {
        'id':       'laf_enforcement_failure',
        'label':    'LAF Fails to Deploy / Enforce 1701',
        'detail':   'Lebanese Armed Forces refuse or fail to deploy south of Litani -- removes Israeli withdrawal condition',
        'severity': 2,
        'color':    '#f97316',
        'icon':     '🏳️',
        'category': 'laf_signal',
        'source':   'Israeli withdrawal condition -- LAF enforcement of 1701 is the key diplomatic ask',
    },
    {
        'id':       'unifil_withdrawal',
        'label':    'Attack, Sudden Exit or Vacuum as UNIFIL Leaves',
        'detail':   'The UN force leaves on plan during 2027. That alone does not trip this line. An attack on '
                    'peacekeepers, a sudden exit, or an armed side in a post that they left does',
        'severity': 2,
        'color':    '#f97316',
        'icon':     '🇺🇳',
        'category': 'international_signal',
        'source':   'UN Security Council resolution 2844 (Dec 18, 2026) sets the planned departure; news reports for the rest (unifil_exit.py)',
    },
    {
        'id':       'shia_public_dissent',
        'label':    'Lebanese Shia Public Distancing from Hezbollah',
        'detail':   'Credible signals of Shia community dissent from Hezbollah -- weakens Hezbollah legitimacy claim',
        'severity': 1,
        'color':    '#06b6d4',
        'icon':     '👥',
        'category': 'domestic_signal',
        'source':   'Political analysis -- Hezbollah claims to protect Lebanon; Shia dissent undermines this framing',
    },
    {
        'id':       'idf_ultimatum_gol',
        'label':    'IDF/Israel Issues Ultimatum to GOL',
        'detail':   'Israel issues direct ultimatum to Lebanese government re: Hezbollah disarmament or LAF deployment',
        'severity': 2,
        'color':    '#f97316',
        'icon':     '⏱️',
        'category': 'israel_trigger',
        'source':   'Escalation pattern -- Israeli ultimatums to GOL historically preceded kinetic action',
    },
    {
        'id':       'laf_enforces_south',
        'label':    'LAF Actively Enforces South Lebanon',
        'detail':   'LAF deploys and actively enforces 1701 south of Litani -- key Israeli withdrawal condition met',
        'severity': 1,
        'color':    '#10b981',
        'icon':     '✅',
        'category': 'deescalation_signal',
        'source':   'Israeli withdrawal condition -- genuine LAF enforcement is the diplomatic off-ramp',
    },
]


# ============================================================
# GREEN LINE DEFINITIONS (diplomatic off-ramp signals)
# NEW v1.1.0 -- mirrors RED_LINES structure but tracks
# de-escalation and diplomatic momentum.
# ============================================================
# v1.6.4 (Dec 5 2026): US-led international support initiative, as REPORTED.
# Public reporting only: Asharq (4 Dec) reported a US-prepared "coordinated
# international initiative" to back the government and LAF on the state arms
# monopoly, plus economic recovery, reconstruction and humanitarian support;
# announcement possibly the following week. Its name, "Lebanon Sovereignty
# Initiative", is not secret (Rachel, 5 Dec) but not yet in reporting: track
# both the name and the reported wording.
INTL_SUPPORT_INITIATIVE_KEYWORDS = [
    'lebanon sovereignty initiative', 'lebanese sovereignty initiative', 'sovereignty initiative',
    'مبادرة السيادة', 'مبادرة سيادة لبنان', 'יוזמת הריבונות',
    'coordinated international initiative', 'international initiative to support lebanon',
    'international initiative to support the lebanese', 'us-led initiative for lebanon',
    'us initiative to support the lebanese army', 'international support initiative',
    'مبادرة دولية منسقة', 'مبادرة دولية لدعم لبنان', 'مبادرة دولية لدعم الحكومة', 'مبادرة أميركية لدعم',
    'مبادرة أمريكية لدعم', 'مبادرة دولية لدعم الجيش',
    'יוזמה בינלאומית לתמיכה בלבנון',
]
FRIENDS_OF_LEBANON_KEYWORDS = [
    'friends of lebanon', 'friends-of-lebanon', 'أصدقاء لبنان', 'مجموعة أصدقاء لبنان', 'ידידי לבנון',
]

GREEN_LINES = [
    # ── v1.6.4 (Dec 5 2026): reported follow-on to the framework ──
    {
        'id':       'intl_support_initiative',
        'label':    'Lebanon Sovereignty Initiative (US-led international support)',
        'detail':   'Reported by Asharq (4 Dec 2026): a US-prepared, coordinated international initiative to back '
                    'the Lebanese government and army on the state monopoly over arms, and to rally support for '
                    'economic recovery, reconstruction and humanitarian aid. Announcement reported as possible '
                    'the following week. Status is read from current reporting each scan.',
        'momentum': 3,
        'color':    '#10b981',
        'icon':     '🛡️',
        'category': 'framework',
        'source':   'Asharq News report, 4 Dec 2026; tracked from news reporting (EN/AR/HE). ACTIVE = 2+ outlets '
                    'this cycle; SIGNALED = 1.',
    },
    {
        'id':       'friends_of_lebanon',
        'label':    'Friends of Lebanon (like-minded states backing the state)',
        'detail':   'Group of governments publicly backing the Lebanese state on sovereignty and a state '
                    'monopoly on arms. First joint statement: UK, US, Australia, Canada and Japan embassies, '
                    'Beirut, 5 Nov 2026. Watch for new members and for Hizballah\'s response.',
        'momentum': 2,
        'color':    '#10b981',
        'icon':     '🤝',
        'category': 'international_backing',
        'source':   'U.S. Embassy Beirut statement, 5 Nov 2026; Hizballah MP Ali Ammar called it '
                    '"brazen interference" (Asharq Al-Awsat / Arab News). ACTIVE = 2+ outlets this cycle.',
    },
    {
        'id':       'direct_israel_lebanon_talks',
        'label':    'Direct Israel-Lebanon Diplomatic Contact',
        'detail':   'Ambassador-level or higher direct contact between Israel and Lebanon -- '
                    'unprecedented given lack of diplomatic relations',
        'momentum': 3,   # Momentum 3 = high diplomatic significance
        'color':    '#10b981',
        'icon':     '🤝',
        'category': 'direct_contact',
        'source':   'April 2026: Ambassadors Leiter (Israel), Issa (US/Lebanon), Hamadeh (Lebanon) '
                    'phone call + State Dept meeting April 15 -- first direct contact without diplomatic relations',
    },
    {
        'id':       'us_broker_active',
        'label':    'US Actively Brokering Israel-Lebanon Framework',
        'detail':   'United States is actively mediating between Israel and Lebanon with named envoys, '
                    'specific dates, and a diplomatic venue',
        'momentum': 3,
        'color':    '#10b981',
        'icon':     '🇺🇸',
        'category': 'us_mediation',
        'source':   'Historical pattern: US active brokerage (named envoys + venue + timeline) '
                    'is the prerequisite for any Lebanon ceasefire framework',
    },
    {
        'id':       'ceasefire_framework_proposed',
        'label':    'Formal Ceasefire Framework Under Discussion',
        'detail':   'A specific ceasefire proposal with terms is on the table -- '
                    'beyond general calls for de-escalation',
        'momentum': 2,
        'color':    '#22c55e',
        'icon':     '📋',
        'category': 'framework',
        'source':   'Nov 2024 ceasefire precedent -- framework required named conditions '
                    '(LAF south of Litani, IDF withdrawal timeline, Hezbollah disarmament)',
    },
    {
        'id':       'hezbollah_signals_openness',
        'label':    'Hezbollah Political Wing Signals Openness to Deal',
        'detail':   'Hezbollah political leadership uses language suggesting willingness to '
                    'negotiate or accept conditions -- distinct from military posture',
        'momentum': 2,
        'color':    '#22c55e',
        'icon':     '🕊️',
        'category': 'hezbollah_political',
        'source':   'Pattern: Hezbollah political softening historically preceded ceasefire '
                    'acceptance (Nov 2024 model)',
    },
    {
        'id':       'international_guarantor_active',
        'label':    'International Guarantor Engaged (France/EU/UN)',
        'detail':   'A credible international guarantor is actively participating in '
                    'Lebanon ceasefire architecture -- providing political cover for deal',
        'momentum': 1,
        'color':    '#4ade80',
        'icon':     '🌐',
        'category': 'international',
        'source':   'France played guarantor role in Nov 2024; any credible guarantor '
                    'reduces risk of Israeli rejection of deal',
    },
    {
        'id':       'laf_signals_willingness',
        'label':    'LAF Signals Willingness to Enforce South Lebanon',
        'detail':   'Lebanese Armed Forces leadership publicly commits to enforcement '
                    '(not just deployment) south of Litani -- the key Israeli condition',
        'momentum': 2,
        'color':    '#22c55e',
        'icon':     '🎖️',
        'category': 'laf_signal',
        'source':   'Israeli withdrawal condition: LAF enforcement (not just presence) '
                    'is the stated condition for IDF pullback from buffer zone',
    },
    # ── v1.2.0 Trilateral Framework green lines (acceptance precedes disarmament) ──
    {
        'id':       'framework_signed',
        'label':    'Trilateral Framework Agreement Signed',
        'detail':   'The US-Israel-Lebanon Trilateral Framework (14 points + Security '
                    'Annex) was signed in Washington June 26, 2026 -- the most significant '
                    'diplomatic event in the Lebanon file in a generation',
        'momentum': 3,
        'color':    '#10b981',
        'icon':     '📜',
        'category': 'framework',
        'source':   'U.S. Dept of State, signed 2026-06-26 (Leiter/Hamadeh/Holler, Rubio '
                    'mediating); corroborated Al Jazeera, Times of Israel, Arab News. A '
                    'signed framework is the diplomatic achievement; implementation is a '
                    'separate read (sovereignty-vs-interference).',
    },
    {
        'id':       'hezbollah_accepts_framework',
        'label':    'Hezbollah Accepts Framework / Disarmament',
        'detail':   'Hezbollah (SG Qassem) shifts from rejection to acceptance of the '
                    'Framework and disarmament -- the gate that must open before any '
                    'disarmament milestone can begin',
        'momentum': 3,
        'color':    '#10b981',
        'icon':     '🕊️',
        'category': 'framework_acceptance',
        'source':   'Acceptance precedes disarmament. Baseline as of signing: Hezbollah '
                    'REJECTS ("no normalization", weapons stay). This line fires only on a '
                    'detected shift toward acceptance -- absence is the honest current read.',
    },
    {
        'id':       'iran_accepts_framework',
        'label':    'Iran Signals Acceptance of Framework',
        'detail':   'Iran signals it will not obstruct the Framework / green-lights '
                    'Hezbollah accommodation -- woven via the US-Iran MoU (Lebanon was '
                    'reportedly an Iranian priority in that MoU)',
        'momentum': 3,
        'color':    '#10b981',
        'icon':     '🇮🇷',
        'category': 'framework_acceptance',
        'source':   'Iran is the patron; Hezbollah accommodation historically tracks Tehran '
                    'posture. Baseline: unclear (woven via MoU, no clean public framework '
                    'line). Fires only on a detected Iranian acceptance signal.',
    },
    {
        'id':       'berri_positive_shift',
        'label':    'Speaker Berri / Amal Tone Shift Toward Framework',
        'detail':   'Speaker Nabih Berri (Amal) shifts tone/language toward acceptance -- '
                    'the key Shia swing figure, more pragmatic than Hezbollah and the '
                    'target of US Treasury sanctions pressure ("sticks")',
        'momentum': 2,
        'color':    '#22c55e',
        'icon':     '⚖️',
        'category': 'framework_acceptance',
        'source':   'Berri is the institutional Shia interlocutor (Speaker since 1992). '
                    'Baseline as of signing: REJECTS. A Berri shift is a leading indicator '
                    'that Treasury "sticks" are working and the Shia bloc may move.',
    },
]


# ============================================================
# HISTORICAL PRECEDENT LIBRARY
# ============================================================
HISTORICAL_PRECEDENTS = [
    {
        'id':          'second_lebanon_war_2006',
        'label':       'Second Lebanon War (July 2006)',
        'description': 'Hezbollah cross-border raid and kidnapping triggered full IDF invasion',
        'source':      'IISS; ISW; Winograd Commission report 2008',
        'signals': {
            'hezbollah_military_min': 4,
            'israel_level_min':       4,
            'laf_enforcement':        False,
            'unifil_present':         True,
        },
        'outcome':      '34-day war. UNSCR 1701 adopted. Hezbollah survived but significantly degraded. LAF deployed but never enforced.',
        'window_hours': 48,
        'confidence':   'High',
    },
    {
        'id':          'nasrallah_assassination_2024',
        'label':       'Nasrallah Assassination and Lebanon War (Sept 2024)',
        'description': 'IDF killed Nasrallah, ground operation in south Lebanon, ceasefire Nov 2024',
        'source':      'ISW; INSS; IISS Strategic Comments 2024',
        'signals': {
            'hezbollah_military_min': 4,
            'israel_level_min':       5,
            'iran_coordination':      True,
            'laf_enforcement':        False,
        },
        'outcome':      'Hezbollah severely degraded. Nasrallah and most senior leadership killed. Ceasefire Nov 27, 2024. IDF remained in south.',
        'window_hours': 72,
        'confidence':   'High',
    },
    {
        'id':          'march_2026_reactivation',
        'label':       'Hezbollah Re-Activation (March 2, 2026)',
        'description': 'Hezbollah resumed missile fire on Israel on Iran direction -- not Lebanese defense',
        'source':      'Asifah Analytics current pattern; Radwan surrender signals; Iranian direction confirmed',
        'signals': {
            'hezbollah_military_min': 3,
            'iran_coordination':      True,
            'israel_level_min':       3,
            'laf_enforcement':        False,
        },
        'outcome':      'IDF operating in south Lebanon buffer zone. Hezbollah fighting on Iranian direction. Radwan morale degraded -- surrender signals.',
        'window_hours': 96,
        'confidence':   'Medium',
    },
    {
        'id':          'iran_resupply_interdiction',
        'label':       'Iran Weapons Resupply Attempts (2023-2025)',
        'description': 'Repeated Israeli strikes on Syria-Lebanon weapons corridor to interdict resupply',
        'source':      'CSIS; ISW; IDF statements 2023-2025',
        'signals': {
            'iran_coordination':      True,
            'hezbollah_military_min': 2,
            'israel_level_min':       2,
        },
        'outcome':      'IDF struck dozens of weapons transfers. Syria corridor degraded post-Assad but not eliminated. HTS now controls key routes.',
        'window_hours': 168,
        'confidence':   'High',
    },
    {
        'id':          'laf_1701_precedent',
        'label':       'LAF 1701 Deployment Without Enforcement (2006-2026)',
        'description': 'LAF deployed south after 2006 but never enforced against Hezbollah for 20 years',
        'source':      'UN Panel of Experts; Chatham House; Carnegie Endowment Lebanon analysis',
        'signals': {
            'laf_enforcement':        False,
            'hezbollah_military_min': 2,
            'unifil_present':         True,
        },
        'outcome':      'Two-decade pattern: LAF presence without enforcement enabled Hezbollah rebuild. Israel never withdrew conditions met.',
        'window_hours': 0,
        'confidence':   'High',
    },
]


# ============================================================
# CORE SCORING FUNCTIONS
# ============================================================

# v1.6.7 (Dec 26 2026): the "Military Wing Re-Activation" red line and
# the two-front alert need an ACT BY HIZBALLAH. Both had fired on Israeli strikes
# alone, because a strike on Hizballah reads L4 in the same place as a rocket from
# it. An act needs two outlets. One outlet, or a threat, is "approaching".
_HIZ_FIRE_RX = re.compile(
    r'hizballah attack|hezbollah (?:fires|fired|launched|barrage)|rockets? (?:hit|at|toward|volley|salvo)|'
    r'dozens of rockets|galilee rockets|missiles? (?:hit|at) israel|anti-ship missile fired|drone attack israel')
_HIZ_THREAT_RX = re.compile(
    r'will (?:fire|launch|strike|pay|not tolerate)|rocket (?:threat|fire|attacks)|missile threat|'
    r'aggression will be met|(?:devastating|crushing) response|playing with fire|(?:last|final) warning')


def _hizballah_acts(scan_data):
    """{'act', 'near', 'outlets', 'level', 'why'}: did Hizballah attack Israel this week?

    Read from the tracker's `who_acted` (every report kept this week, counted by
    outlet), or from `level_evidence` in a scan saved before that field existed.
    The military wing's own level counts only when the phrase behind it is its
    own fire or threat: "Israel struck Hezbollah's military wing" is not."""
    if 'who_acted' in scan_data:
        seen = (scan_data.get('who_acted') or {}).get('hizballah_attack') or {}
        outlets, level = int(seen.get('outlets', 0) or 0), int(seen.get('level', 0) or 0)
        act = outlets >= 2
    else:
        lv = [int(e.get('level', 0) or 0) for e in (scan_data.get('level_evidence') or [])
              if isinstance(e, dict) and e.get('kind') == 'hizballah_attack']
        outlets, level = len(lv), max(lv or [0])
        act = level >= 4
    wing = (scan_data.get('actors') or {}).get('hezbollah_military') or {}
    wing_level = int(wing.get('escalation_level', 0) or 0)
    phrase = str(wing.get('escalation_phrase') or '').lower()
    fire = wing_level >= 4 and (not phrase or bool(_HIZ_FIRE_RX.search(phrase)))
    threat = wing_level >= 3 and (not phrase or bool(_HIZ_FIRE_RX.search(phrase) or _HIZ_THREAT_RX.search(phrase)))
    # Dec 27 2026: 'hizballah attack' is the tracker's own label for the reports
    # counted in who_acted, so it is not a second source. On Dec 27 one misread
    # headline set the red line this way.
    if phrase == 'hizballah attack' and 'who_acted' in scan_data:
        fire = threat = False
    act = act or fire
    if act:
        why = 'Hizballah attacked Israel this week'
    elif outlets:
        why = 'one outlet reports a Hizballah attack on Israel, not yet confirmed by a second'
    elif threat:
        why = "Hizballah's military wing is threatening to attack"
    else:
        why = ''
    return {'act': act, 'near': not act and bool(outlets or threat), 'outlets': outlets,
            'level': max(level, wing_level if (fire or threat) else 0), 'why': why}


def _wing_level(scan_data):
    """The military wing's level, but L2 at most when what raised it was not its own act or threat."""
    lv = int((((scan_data.get('actors') or {}).get('hezbollah_military')) or {}).get('escalation_level', 0) or 0)
    h = _hizballah_acts(scan_data)
    return lv if h['act'] or h['near'] else min(lv, 2)


def _score_red_lines(scan_data):
    """Evaluate Lebanon signal state against red lines."""
    actors = scan_data.get('actors', {})

    hezb_pol_level  = actors.get('hezbollah_political', {}).get('escalation_level', 0)
    hezb_mil_level  = _wing_level(scan_data)
    iran_level      = actors.get('iran_lebanon',        {}).get('escalation_level', 0)
    israel_level    = actors.get('israel_lebanon',      {}).get('escalation_level', 0)
    laf_level       = actors.get('lebanese_government', {}).get('escalation_level', 0)

    ground_ops  = scan_data.get('ground_ops_level',  0)
    rockets     = scan_data.get('rockets_level',     0)
    ceasefire   = scan_data.get('ceasefire_level',   0)
    crossborder = scan_data.get('crossborder_level', 0)
    theatre_score = scan_data.get('rhetoric_score', scan_data.get('theatre_score', 0))

    def _scan_articles(actor_ids, keywords):
        for aid in actor_ids:
            for art in actors.get(aid, {}).get('top_articles', []):
                title = art.get('title', '').lower()
                if any(kw in title for kw in keywords):
                    return True
        return False

    resupply_signal = _scan_articles(
        ['iran_lebanon', 'syria_border', 'hezbollah_military'],
        ['weapons', 'arms', 'smuggling', 'resupply', 'transfer', 'corridor', 'shipment']
    )
    buffer_zone_signal = _scan_articles(
        ['israel_lebanon'],
        ['buffer zone', 'security zone', 'buffer', 'withdrawal', 'pullback', 'remains in']
    )
    qassem_military = _scan_articles(
        ['hezbollah_political'],
        ['qassem warns', 'qassem threatens', 'qassem military', 'resistance ready',
         'we will respond', 'resistance will not', 'open front']
    )
    shia_dissent = _scan_articles(
        ['lebanese_government'],
        ['shia protest', 'shia dissent', 'shia against hezbollah', 'sent to die',
         'hezbollah sacrifice', 'civilians against', 'lebanese against hezbollah',
         'radwan surrender', 'fighters surrender']
    )
    laf_active = _scan_articles(
        ['lebanese_government'],
        ['laf deploys south', 'army deploys litani', 'lebanese army south',
         'aoun orders', 'laf enforces', 'army arrests hezbollah']
    )
    idf_ultimatum = _scan_articles(
        ['israel_lebanon'],
        ['ultimatum', 'final warning', 'israel warns beirut', 'israel tells lebanon',
         'katz warns', 'deadline lebanon', 'israel demands']
    )

    triggered = []

    hizb = _hizballah_acts(scan_data)
    if hizb['act'] or hizb['near']:
        triggered.append({
            **next(r for r in RED_LINES if r['id'] == 'hezbollah_military_reactivation'),
            'status':  'BREACHED' if hizb['act'] else 'APPROACHING',
            'trigger': hizb['why'][0].upper() + hizb['why'][1:] + f" (L{hizb['level']})",
        })

    # Dec 27 2026: needs Hizballah's own men or weapons there (lebanon_war_rules.litani_state).
    # The word "Litani" in an Israeli headline and Israeli ground operations no longer break it.
    litani = scan_data.get('litani') or {}
    if litani.get('act') or litani.get('near'):
        triggered.append({
            **next(r for r in RED_LINES if r['id'] == 'litani_violation'),
            'status':  'BREACHED' if litani['act'] else 'APPROACHING',
            'trigger': litani['why'],
        })

    if resupply_signal and iran_level >= 2:
        triggered.append({
            **next(r for r in RED_LINES if r['id'] == 'iran_weapons_resupply'),
            'status':  'APPROACHING',
            'trigger': f'Weapons transfer/resupply language detected + Iran coordination L{iran_level}',
        })

    if buffer_zone_signal and israel_level >= 2:
        triggered.append({
            **next(r for r in RED_LINES if r['id'] == 'idf_buffer_zone_expansion'),
            'status':  'APPROACHING',
            'trigger': f'Buffer zone/withdrawal language + Israel L{israel_level} -- IDF southern Lebanon posture',
        })

    if qassem_military and hezb_pol_level >= 2:
        triggered.append({
            **next(r for r in RED_LINES if r['id'] == 'qassem_military_authorization'),
            'status':  'APPROACHING',
            'trigger': 'Qassem shifting to military authorization language -- political to operational signal',
        })

    if laf_level <= 1 and (hezb_mil_level >= 2 or ground_ops >= 2):
        triggered.append({
            **next(r for r in RED_LINES if r['id'] == 'laf_enforcement_failure'),
            'status':  'APPROACHING',
            'trigger': f'LAF L{laf_level} (minimal) while Hezbollah military L{hezb_mil_level} -- enforcement gap persists',
        })

    # Dec 31 2026: the force leaves on plan during 2027, so the word "withdraw" no longer trips this line.
    # It needs an attack, a sudden exit, or an armed side in a post that was left (unifil_exit.state).
    un_force = scan_data.get('unifil_watch') or {}
    if un_force.get('act') or un_force.get('near'):
        triggered.append({
            **next(r for r in RED_LINES if r['id'] == 'unifil_withdrawal'),
            'status':  'BREACHED' if un_force['act'] else 'APPROACHING',
            'trigger': un_force['why'],
        })

    if idf_ultimatum:
        triggered.append({
            **next(r for r in RED_LINES if r['id'] == 'idf_ultimatum_gol'),
            'status':  'BREACHED',
            'trigger': 'IDF/Israel issuing direct ultimatum to Lebanese government -- forces response',
        })

    if shia_dissent:
        triggered.append({
            **next(r for r in RED_LINES if r['id'] == 'shia_public_dissent'),
            'status':  'APPROACHING',
            'trigger': 'Lebanese Shia community distancing from Hezbollah -- legitimacy erosion signal',
        })

    if laf_active:
        triggered.append({
            **next(r for r in RED_LINES if r['id'] == 'laf_enforces_south'),
            'status':  'APPROACHING',
            'trigger': 'LAF actively deploying/enforcing south Lebanon -- Israeli withdrawal condition signal',
        })

    triggered.sort(key=lambda x: (
        0 if x['status'] == 'BREACHED' else 1,
        -x['severity'],
        0 if x['category'] != 'deescalation_signal' else 1
    ))
    return triggered


# ============================================================
# v1.2.0 -- TRILATERAL FRAMEWORK DETECTION SPINE
# ============================================================
# Standing framework postures as of 2026-06-26 (signing). Documented public
# positions: Hezbollah (SG Qassem) and Speaker Berri / Amal both REJECT the
# Framework and disarmament. Iran's posture is woven via the US-Iran MoU and is
# not a clean public framework line -> 'unclear'. REVIEW periodically: scan
# detection overrides the baseline toward acceptance when a shift is reported.
_FRAMEWORK_BASELINE = {
    'hezbollah': 'reject',
    'berri':     'reject',
    'iran':      'unclear',
}
_FRAMEWORK_SIGNED_DATE = '2026-06-26'


def _detect_framework_signals(scan_data):
    """
    v1.2.0 -- Trilateral Framework detection spine.

    The US-Israel-Lebanon Trilateral Framework was SIGNED in Washington on
    2026-06-26 (14 points + a Security Annex establishing the Military
    Coordination Group for Lebanon (MCG4L) and a 4-step pilot-zone clearance
    model; two initial pilot zones agreed). The Framework defines sovereignty as
    a checklist (state monopoly on force, verified Hezbollah disarmament, GOL-only
    war/peace authority, full IDF withdrawal, reconstruction funds walled off from
    non-state groups).

    The analytical question is no longer 'will there be a deal' -- it is whether
    the actors who must COMPLY move toward acceptance and then implementation, or
    reject it (the interference read). ACCEPTANCE PRECEDES DISARMAMENT, so we
    track, in order:
      1. Framework SIGNED            (done -- known fact, baseline ACTIVE)
      2. Hezbollah acceptance        (baseline REJECT; gate for disarmament)
      3. Iran acceptance             (baseline UNCLEAR; woven via US-Iran MoU)
      4. Berri / Amal posture shift  (baseline REJECT; key Shia swing, sanctions-pressured)
      5. (Slice 2) milestone implementation

    US Treasury sanctions (e.g. Sleiman Frangieh) are read as coercive "sticks"
    meant to move fence-sitters (notably Berri) toward positive steps.

    Returns a dict consumed by the green lines, the so-what, and the Slice 2
    sovereignty-vs-interference implementation read.

    Sources: U.S. Dept of State (state.gov, signed 2026-06-26); corroborated by
    Al Jazeera, Times of Israel, Arab News; Security Annex scoop (H. Nasr / Asharq).
    """
    actors = scan_data.get('actors', {})
    framework_pool = scan_data.get('framework_articles', []) or []

    def _scan(actor_ids, keywords):
        # actor top_articles (escalation-ranked)
        for aid in actor_ids:
            for art in actors.get(aid, {}).get('top_articles', []):
                title = art.get('title', '').lower()
                if any(kw in title for kw in keywords):
                    return True
        # Slice 1b: escalation-blind framework pool -- where the de-escalatory
        # acceptance / Berri / sanctions signals actually live (top_articles
        # squeezes them out, so we scan this dedicated pool too).
        for art in framework_pool:
            title = art.get('title', '').lower()
            if any(kw in title for kw in keywords):
                return True
        return False

    # -- Framework event / annex / mechanism mention (corroboration signal) --
    framework_mention = _scan(
        ['lebanese_government', 'israel_lebanon', 'hezbollah_political'],
        ['framework agreement', 'trilateral framework', 'washington agreement',
         'security annex', 'mcg4l', 'military coordination group',
         'pilot zone', 'pilot area', 'litani sector', '14-point', '14 point',
         'اتفاق الإطار', 'الإطار الثلاثي', 'اتفاق واشنطن', 'الملحق الأمني',
         'הסכם המסגרת', 'מסגרת משולשת']
    )

    # -- Hezbollah ACCEPTANCE vs REJECTION (acceptance overrides baseline reject) --
    hezb_accept = _scan(
        ['hezbollah_political'],
        ['hezbollah accepts framework', 'hezbollah backs agreement', 'qassem accepts',
         'hezbollah agrees to disarm', 'hand over weapons', 'hezbollah will disarm',
         'accepts disarmament', 'hezbollah endorses framework',
         'حزب الله يقبل الاتفاق', 'حزب الله يوافق', 'تسليم السلاح']
    )

    # -- Iran ACCEPTANCE vs REJECTION --
    iran_accept = _scan(
        ['iran_lebanon'],
        ['iran backs framework', 'iran supports lebanon deal', 'iran accepts',
         'tehran endorses', 'iran green light', 'tehran backs',
         'إيران تدعم', 'إيران تؤيد الاتفاق']
    )
    iran_reject = _scan(
        ['iran_lebanon'],
        ['iran rejects', 'iran condemns deal', 'tehran opposes', 'iran slams',
         'إيران ترفض', 'إيران تدين']
    )

    # -- Berri / Amal (Speaker; key Shia swing; sanctions-pressured) --
    berri_positive = _scan(
        ['lebanese_government', 'hezbollah_political'],
        ['berri accepts', 'berri backs', 'berri endorses', 'berri welcomes',
         'amal accepts', 'berri supports framework', 'berri open to',
         'بري يقبل', 'بري يرحب', 'بري يدعم']
    )

    # -- US Treasury sanctions as "sticks" --
    treasury_sticks = _scan(
        ['lebanese_government', 'hezbollah_political', 'israel_lebanon'],
        ['treasury sanctions', 'ofac', 'us sanctions', 'sanctioned', 'frangieh',
         'sanctions lebanese', 'designated by treasury',
         'عقوبات الخزانة', 'عقوبات أمريكية', 'فرنجية']
    )

    # Resolve postures: baseline stands unless a positive shift is detected.
    hezbollah_posture = 'accept' if hezb_accept else _FRAMEWORK_BASELINE['hezbollah']
    berri_posture     = 'accept' if berri_positive else _FRAMEWORK_BASELINE['berri']
    if iran_accept and not iran_reject:
        iran_posture = 'accept'
    elif iran_reject and not iran_accept:
        iran_posture = 'reject'
    else:
        iran_posture = _FRAMEWORK_BASELINE['iran']

    # Acceptance gate: has the disarmament gate (Hezbollah + Iran) opened at all?
    acceptance_gate_open = (hezbollah_posture == 'accept' and iran_posture == 'accept')

    return {
        'framework_signed':      True,
        'framework_signed_date': _FRAMEWORK_SIGNED_DATE,
        'framework_mention':     framework_mention,
        'hezbollah_posture':     hezbollah_posture,   # accept | reject
        'iran_posture':          iran_posture,        # accept | reject | unclear
        'berri_posture':         berri_posture,       # accept | reject
        'treasury_sticks':       treasury_sticks,
        'acceptance_gate_open':  acceptance_gate_open,
        # v1.3.0 -- WHY each posture reads as it does. 'reported' = acceptance
        # (or, for Iran, rejection) language seen this cycle; otherwise the
        # baseline posture carried forward unchanged since signing.
        'posture_basis': {
            'hezbollah': ('reported' if hezb_accept
                          else 'standing since %s, no acceptance reported' % _FRAMEWORK_SIGNED_DATE),
            'berri':     ('reported' if berri_positive
                          else 'standing since %s, no shift reported' % _FRAMEWORK_SIGNED_DATE),
            'iran':      ('reported' if (iran_accept or iran_reject)
                          else 'no clear reporting since %s' % _FRAMEWORK_SIGNED_DATE),
        },
        'source': ('U.S. Dept of State, signed 2026-06-26; corroborated Al Jazeera, '
                   'Times of Israel, Arab News'),
        'data_as_of': _FRAMEWORK_SIGNED_DATE,
    }


def _score_green_lines(scan_data):
    """
    NEW v1.1.0 -- Evaluate Lebanon diplomatic off-ramp signals.
    Returns list of triggered green lines with status and trigger text.
    Mirrors _score_red_lines() structure exactly.
    """
    actors = scan_data.get('actors', {})
    ceasefire = scan_data.get('ceasefire_level', 0)
    hezb_pol_level = actors.get('hezbollah_political', {}).get('escalation_level', 0)
    laf_level      = actors.get('lebanese_government', {}).get('escalation_level', 0)

    def _scan_articles(actor_ids, keywords):
        for aid in actor_ids:
            for art in actors.get(aid, {}).get('top_articles', []):
                title = art.get('title', '').lower()
                if any(kw in title for kw in keywords):
                    return True
        return False

    # Direct Israel-Lebanon contact signals
    direct_talks = _scan_articles(
        ['lebanese_government', 'israel_lebanon'],
        ['direct talks', 'direct negotiations', 'direct contact', 'first contact',
         'phone call israel lebanon', 'leiter', 'michel issa', 'hamadeh',
         'state department lebanon', 'washington talks',
         'اتصال لبناني إسرائيلي', 'مفاوضات مباشرة', 'أول اتصال',
         'שיחות ישירות לבנון', 'מגעים ישירים']
    )

    # US active mediation
    us_broker = _scan_articles(
        ['lebanese_government', 'israel_lebanon'],
        ['us envoy', 'us mediates', 'us broker', 'state department',
         'american mediator', 'us brokered', 'washington meeting',
         'rubio lebanon', 'us ambassador lebanon',
         'الوسيط الأمريكي', 'واشنطن وساطة']
    )

    # Ceasefire framework being discussed
    framework_signal = _scan_articles(
        ['lebanese_government', 'israel_lebanon', 'france'],
        ['ceasefire framework', 'peace framework', 'deal framework',
         'withdrawal terms', 'agreement terms', 'conditions for ceasefire',
         'إطار وقف إطلاق النار', 'بنود الاتفاق']
    )

    # Hezbollah political openness (distinct from military posture)
    hezb_political_soft = _scan_articles(
        ['hezbollah_political'],
        ['hezbollah open to', 'hezbollah considers', 'qassem ceasefire',
         'political solution', 'hezbollah accepts', 'resistance ceasefire',
         'حزب الله يقبل', 'حزب الله منفتح']
    )

    # International guarantor engaged
    guarantor_signal = _scan_articles(
        ['france', 'unifil'],
        ['france guarantees', 'france guarantee', 'eu guarantees',
         'un guarantees', 'french guarantee', 'international guarantee',
         'guarantor', 'ضامن دولي', 'فرنسا ضامن']
    )

    # LAF signals willingness to enforce
    laf_willing = _scan_articles(
        ['lebanese_government'],
        ['laf will enforce', 'army will enforce', 'deploy south of litani',
         'enforce 1701', 'army enforce', 'aoun promises enforcement',
         'الجيش يطبق', 'تطبيق القرار 1701']
    )

    triggered = []

    # Direct talks -- highest momentum signal
    if direct_talks or ceasefire >= 4:
        triggered.append({
            **next(g for g in GREEN_LINES if g['id'] == 'direct_israel_lebanon_talks'),
            'status': 'ACTIVE' if direct_talks else 'SIGNALED',
            'trigger': 'Direct Israel-Lebanon ambassador contact detected -- '
                       'first direct talks without diplomatic relations (April 2026)',
        })

    # US active brokerage
    if us_broker or ceasefire >= 3:
        triggered.append({
            **next(g for g in GREEN_LINES if g['id'] == 'us_broker_active'),
            'status': 'ACTIVE' if us_broker else 'SIGNALED',
            'trigger': 'US active mediation signals detected -- named envoys and diplomatic venue',
        })

    # Ceasefire framework
    if framework_signal or ceasefire >= 4:
        triggered.append({
            **next(g for g in GREEN_LINES if g['id'] == 'ceasefire_framework_proposed'),
            'status': 'ACTIVE' if framework_signal else 'SIGNALED',
            'trigger': f'Ceasefire framework language detected (ceasefire L{ceasefire})',
        })

    # Hezbollah political softening
    if hezb_political_soft and hezb_pol_level <= 3:
        triggered.append({
            **next(g for g in GREEN_LINES if g['id'] == 'hezbollah_signals_openness'),
            'status': 'SIGNALED',
            'trigger': 'Hezbollah political wing using non-military language -- softening signal',
        })

    # International guarantor
    if guarantor_signal:
        triggered.append({
            **next(g for g in GREEN_LINES if g['id'] == 'international_guarantor_active'),
            'status': 'ACTIVE',
            'trigger': 'International guarantor (France/EU/UN) actively engaged in Lebanon framework',
        })

    # LAF willingness
    if laf_willing or laf_level >= 3:
        triggered.append({
            **next(g for g in GREEN_LINES if g['id'] == 'laf_signals_willingness'),
            'status': 'ACTIVE' if laf_willing else 'SIGNALED',
            'trigger': f'LAF signaling willingness to enforce south Lebanon (LAF L{laf_level})',
        })

    # ── v1.2.0 Framework green lines (signed event + acceptance gate) ──
    framework = scan_data.get('framework_signals') or {}
    if framework.get('framework_signed'):
        triggered.append({
            **next(g for g in GREEN_LINES if g['id'] == 'framework_signed'),
            'status': 'ACTIVE',
            'trigger': ('Trilateral Framework signed in Washington '
                        + str(framework.get('framework_signed_date', '2026-06-26'))
                        + ' (14 points + Security Annex / MCG4L). Diplomatic '
                          'achievement secured; implementation is the open question.'),
        })
    if framework.get('hezbollah_posture') == 'accept':
        triggered.append({
            **next(g for g in GREEN_LINES if g['id'] == 'hezbollah_accepts_framework'),
            'status': 'ACTIVE',
            'trigger': 'Hezbollah acceptance language detected -- the disarmament gate '
                       'is opening (shift from the rejection baseline).',
        })
    if framework.get('iran_posture') == 'accept':
        triggered.append({
            **next(g for g in GREEN_LINES if g['id'] == 'iran_accepts_framework'),
            'status': 'ACTIVE',
            'trigger': 'Iranian acceptance / non-obstruction signal detected -- patron '
                       'green-light for Hezbollah accommodation.',
        })
    if framework.get('berri_posture') == 'accept':
        triggered.append({
            **next(g for g in GREEN_LINES if g['id'] == 'berri_positive_shift'),
            'status': 'ACTIVE',
            'trigger': 'Speaker Berri / Amal tone shift toward the Framework detected -- '
                       'leading indicator that Shia-bloc posture may be moving.',
        })

    # ── v1.6.4: reported international support initiative + Friends of Lebanon (reporting-driven) ──
    def _outlets(keywords):
        srcs, ex = set(), []
        pool = list(scan_data.get('framework_articles') or [])
        for aid in ('lebanese_government', 'israel_lebanon', 'france', 'hezbollah_political'):
            pool += actors.get(aid, {}).get('top_articles', []) or []
        for art in pool:
            t = (art.get('title', '') or '').lower()
            if any(k in t for k in keywords):
                src = str(art.get('source', '?')).lower()
                if src not in srcs and len(ex) < 2:
                    ex.append((art.get('title') or '')[:120])
                srcs.add(src)
        return len(srcs), ex
    for gid, kws in (('intl_support_initiative', INTL_SUPPORT_INITIATIVE_KEYWORDS),
                     ('friends_of_lebanon', FRIENDS_OF_LEBANON_KEYWORDS)):
        n, ex = _outlets(kws)
        if n:
            triggered.append({
                **next(g for g in GREEN_LINES if g['id'] == gid),
                'status': 'ACTIVE' if n >= 2 else 'SIGNALED',
                'trigger': ('Reported by %d outlet(s) this cycle%s' % (n, (': "' + ex[0] + '"') if ex else '')),
                'outlets': n,
            })

    # Sort by momentum descending
    triggered.sort(key=lambda x: -x['momentum'])
    return triggered


def _score_diplomatic_track(scan_data, green_lines_triggered):
    """
    NEW v1.1.0 -- Compute a 0-100 diplomatic momentum score.
    Also detects whether Hezbollah is escalating to DISRUPT diplomacy.

    Returns dict with:
      - score: 0-100
      - scenario: label string
      - scenario_color: hex
      - hezbollah_disrupting: bool (key analytical signal)
      - active_count: number of ACTIVE green lines
    """
    actors = scan_data.get('actors', {})
    hezb_mil_level = _wing_level(scan_data)
    hezb_pol_level = actors.get('hezbollah_political', {}).get('escalation_level', 0)
    ceasefire = scan_data.get('ceasefire_level', 0)
    rockets    = scan_data.get('rockets_level', 0)

    active_lines   = [g for g in green_lines_triggered if g['status'] == 'ACTIVE']
    signaled_lines = [g for g in green_lines_triggered if g['status'] == 'SIGNALED']

    # Momentum score: weighted sum of active and signaled green lines
    momentum = sum(g['momentum'] * 20 for g in active_lines)
    momentum += sum(g['momentum'] * 10 for g in signaled_lines)
    momentum += ceasefire * 5   # ceasefire vector adds context
    score = min(100, momentum)

    # Diplomatic scenario label.
    # v1.2.0: once the Framework is SIGNED the diplomatic ACHIEVEMENT is secured;
    # the live question becomes compliance/implementation. The label reflects the
    # signed phase + the acceptance gate; the full sovereignty-vs-interference band
    # is the Slice 2 implementation read.
    framework = scan_data.get('framework_signals') or {}
    scenario_detail = ''
    if framework.get('framework_signed'):
        _hez = framework.get('hezbollah_posture', 'reject')
        _irn = framework.get('iran_posture', 'unclear')
        # v1.3.0 -- short (<=40 chars: the ME BLUF slices there) and DATED.
        try:
            _sd = datetime.strptime(framework.get('framework_signed_date') or _FRAMEWORK_SIGNED_DATE,
                                    '%Y-%m-%d').strftime('%b %d').replace(' 0', ' ')
        except Exception:
            _sd = 'Jun 26'
        if _hez == 'accept' and _irn == 'accept':
            scenario       = 'Signed %s; acceptance gate opening' % _sd
            scenario_detail = 'FRAMEWORK SIGNED -- Compliance Gate Opening, Implementation Ahead'
            scenario_color = '#10b981'
        elif _hez == 'accept' or _irn == 'accept':
            scenario       = 'Signed %s; partial acceptance' % _sd
            scenario_detail = 'FRAMEWORK SIGNED -- Partial Acceptance, Compliance Incomplete'
            scenario_color = '#22c55e'
        else:
            scenario       = 'Signed %s; Hizballah still rejects' % _sd
            scenario_detail = ('FRAMEWORK SIGNED %s -- Hizballah/Amal rejection standing (%s); '
                               'implementation contested'
                               % (_sd, (framework.get('posture_basis') or {}).get(
                                   'hezbollah', 'no acceptance reported since signing')))
            scenario_color = '#f59e0b'
    elif score >= 75:
        scenario       = 'BREAKTHROUGH — Direct Talks Active, Framework Possible'
        scenario_color = '#10b981'
    elif score >= 50:
        scenario       = 'ACTIVE NEGOTIATION — US Brokering, Momentum Building'
        scenario_color = '#22c55e'
    elif score >= 30:
        scenario       = 'DIPLOMATIC SIGNALS — Off-Ramp Visible, Not Yet Real'
        scenario_color = '#84cc16'
    elif score >= 15:
        scenario       = 'LOW MOMENTUM — Calls for Talks, No Framework'
        scenario_color = '#f59e0b'
    else:
        scenario       = 'NO DIPLOMATIC TRACK — Military Logic Dominates'
        scenario_color = '#6b7280'

    # KEY DETECTION: Is Hezbollah escalating TO DISRUPT active diplomacy?
    # This fires when military track is high AND diplomatic track is active --
    # the exact dual-track pattern of April 2026.
    hezbollah_disrupting = (
        len(active_lines) >= 1 and   # diplomacy is real
        hezb_mil_level >= 4 and       # Hezbollah militarily active
        rockets >= 3                   # active rocket fire
    )

    return {
        'score':               score,
        'scenario':            scenario,
        'scenario_detail':     scenario_detail or scenario,
        'scenario_color':      scenario_color,
        'hezbollah_disrupting': hezbollah_disrupting,
        'active_count':        len(active_lines),
        'signaled_count':      len(signaled_lines),
        'framework_signed':    bool(framework.get('framework_signed')),
        'framework_posture':   {
            'hezbollah': framework.get('hezbollah_posture', 'reject'),
            'iran':      framework.get('iran_posture', 'unclear'),
            'berri':     framework.get('berri_posture', 'reject'),
        },
        'treasury_sticks':     bool(framework.get('treasury_sticks')),
    }


def _match_historical(scan_data):
    """Match Lebanon signal state against historical precedents."""
    actors = scan_data.get('actors', {})

    hezb_mil_level = _wing_level(scan_data)
    israel_level   = actors.get('israel_lebanon',      {}).get('escalation_level', 0)
    iran_level     = actors.get('iran_lebanon',        {}).get('escalation_level', 0)
    laf_level      = actors.get('lebanese_government', {}).get('escalation_level', 0)
    unifil_level   = actors.get('unifil',              {}).get('escalation_level', 0)
    ground_ops     = scan_data.get('ground_ops_level', 0)
    rockets        = scan_data.get('rockets_level',    0)

    iran_coord     = iran_level >= 2
    laf_enforce    = laf_level >= 3
    unifil_present = unifil_level >= 1

    matches = []

    for precedent in HISTORICAL_PRECEDENTS:
        sigs = precedent['signals']
        score = 0
        max_score = 0
        matched_signals = []
        missed_signals  = []

        def check(condition, label, weight=1):
            nonlocal score, max_score
            max_score += weight
            if condition:
                score += weight
                matched_signals.append(label)
            else:
                missed_signals.append(label)

        if 'hezbollah_military_min' in sigs:
            check(hezb_mil_level >= sigs['hezbollah_military_min'],
                  f'Hezbollah military L{hezb_mil_level} >= L{sigs["hezbollah_military_min"]}', weight=3)
        if 'israel_level_min' in sigs:
            check(israel_level >= sigs['israel_level_min'],
                  f'Israel L{israel_level} >= L{sigs["israel_level_min"]}', weight=2)
        if 'iran_coordination' in sigs:
            check(iran_coord == sigs['iran_coordination'],
                  'Iran coordination active', weight=2)
        if 'laf_enforcement' in sigs:
            check(laf_enforce == sigs['laf_enforcement'],
                  f'LAF enforcement: {laf_enforce}', weight=1)
        if 'unifil_present' in sigs:
            check(unifil_present == sigs['unifil_present'],
                  'UNIFIL present', weight=1)

        if max_score == 0:
            continue

        similarity = round((score / max_score) * 100)
        if similarity >= 50:
            matches.append({
                'id':              precedent['id'],
                'label':           precedent['label'],
                'description':     precedent['description'],
                'source':          precedent['source'],
                'outcome':         precedent['outcome'],
                'window_hours':    precedent['window_hours'],
                'confidence':      precedent['confidence'],
                'similarity':      similarity,
                'matched_signals': matched_signals,
                'missed_signals':  missed_signals,
            })

    matches.sort(key=lambda x: x['similarity'], reverse=True)
    return matches[:3]


def _build_so_what(scan_data, red_lines_triggered, historical_matches,
                   green_lines_triggered, diplomatic_track):
    """
    Generate Lebanon command node assessment.
    v1.1.0: Four-way analysis -- military, IDF buffer, LAF/GOL, + diplomatic track.
    """
    actors = scan_data.get('actors', {})

    hezb_pol_level  = actors.get('hezbollah_political', {}).get('escalation_level', 0)
    hezb_mil_level  = _wing_level(scan_data)
    iran_level      = actors.get('iran_lebanon',        {}).get('escalation_level', 0)
    israel_level    = actors.get('israel_lebanon',      {}).get('escalation_level', 0)
    laf_level       = actors.get('lebanese_government', {}).get('escalation_level', 0)
    unifil_level    = actors.get('unifil',              {}).get('escalation_level', 0)

    ground_ops    = scan_data.get('ground_ops_level',  0)
    rockets       = scan_data.get('rockets_level',     0)
    ceasefire     = scan_data.get('ceasefire_level',   0)
    theatre_score = scan_data.get('rhetoric_score', scan_data.get('theatre_score', 0))
    delta         = scan_data.get('delta', {}) or {}
    delta_dir     = delta.get('direction', 'stable')
    score_change  = delta.get('score_change', 0)

    breached_count   = sum(1 for r in red_lines_triggered if r['status'] == 'BREACHED')
    approaching_count = sum(1 for r in red_lines_triggered if r['status'] == 'APPROACHING')
    top_match        = historical_matches[0] if historical_matches else None

    laf_enforcement_gap   = laf_level <= 1 and hezb_mil_level >= 2
    iran_directing        = iran_level >= 2
    hezbollah_disrupting  = diplomatic_track.get('hezbollah_disrupting', False)
    diplomatic_score      = diplomatic_track.get('score', 0)

    # ── Military scenario label ──
    if hezb_mil_level >= 4 or rockets >= 4:
        # v1.6.6: an Israeli strike also reads L4, so say who acted.
        scenario       = ('ACTIVE CONFLICT -- Israeli Strikes in Lebanon'
                          if not _hizballah_acts(scan_data)['act'] and _southern_front(scan_data)['israel_only']
                          else 'ACTIVE CONFLICT -- Hezbollah Resumed Operations')
        scenario_color = '#dc2626'
        scenario_icon  = '🔴'
    elif hezb_mil_level >= 3 or (iran_level >= 3 and ground_ops >= 2):
        scenario       = 'ELEVATED -- Hezbollah Re-Activation Signals'
        scenario_color = '#f97316'
        scenario_icon  = '🟠'
    elif laf_enforcement_gap and israel_level >= 2:
        scenario       = 'WARNING -- LAF Enforcement Gap, IDF Buffer Holds'
        scenario_color = '#f59e0b'
        scenario_icon  = '🟡'
    elif ceasefire >= 2 or laf_level >= 2:
        scenario       = 'MONITORING -- Diplomatic Activity, Conditions Uncertain'
        scenario_color = '#3b82f6'
        scenario_icon  = '🔵'
    else:
        scenario       = 'MONITORING -- Below Escalation Threshold'
        scenario_color = '#6b7280'
        scenario_icon  = '⚪'

    # ── Situation ──
    situation_parts = []

    if hezb_mil_level >= 2:
        situation_parts.append(
            f'Hezbollah military wing at L{hezb_mil_level} -- '
            f'{"resumed active operations on Iranian direction (March 2, 2026)" if hezb_mil_level >= 3 else "monitoring for re-activation signals"}. '
            f'Note: Hezbollah is operating in service of the Iranian axis, not in defense of Lebanon despite their framing.'
        )

    if iran_directing:
        situation_parts.append(
            f'Iran coordination active at L{iran_level} -- '
            f'Hezbollah is receiving direction from Tehran, not acting independently. '
            f'Radwan Force morale signals are degraded -- surrender reports indicate troops were sent to die by leadership.'
        )

    if israel_level >= 2:
        situation_parts.append(
            f'IDF posture re: Lebanon at L{israel_level} -- '
            f'Israel remains in south Lebanon buffer zone (Gaza yellow zone model). '
            f'Israeli withdrawal is conditioned on LAF enforcement of 1701 and Hezbollah disarmament south of Litani.'
        )

    if laf_enforcement_gap:
        situation_parts.append(
            f'LAF at L{laf_level} -- deployment without enforcement remains the 20-year pattern. '
            f'The critical question: what would GOL and LAF need to DO for Israel to feel confident enough to withdraw?'
        )

    # v1.2.0: Framework situation (the headline now -- supersedes the April talks frame)
    framework = scan_data.get('framework_signals') or {}
    if framework.get('framework_signed'):
        _hez = framework.get('hezbollah_posture', 'reject')
        _berri = framework.get('berri_posture', 'reject')
        _iran = framework.get('iran_posture', 'unclear')
        _gate = (_hez == 'accept' and _iran == 'accept')
        situation_parts.append(
            'TRILATERAL FRAMEWORK SIGNED (Washington, June 26 2026): the 14-point framework '
            '+ Security Annex (MCG4L, 4-step pilot-zone clearance model, two initial pilot '
            'zones) is the most significant Lebanon diplomatic event in a generation. It '
            'defines Lebanese sovereignty as a checklist -- state monopoly on force, verified '
            'Hezbollah disarmament, GOL-only war/peace authority, full IDF withdrawal. The '
            'diplomatic achievement is secured; the open question is IMPLEMENTATION '
            '(sovereignty) vs. rejection (foreign interference).'
        )
        if not _gate:
            _rejecters = []
            if _hez != 'accept':
                _rejecters.append('Hezbollah (Qassem)')
            if _berri != 'accept':
                _rejecters.append('Speaker Berri/Amal')
            _stick = (' US Treasury sanctions (e.g. Frangieh) are active as coercive "sticks" '
                      'to move fence-sitters toward acceptance.'
                      if framework.get('treasury_sticks') else
                      ' US Treasury sanctions are positioned as coercive "sticks" to move '
                      'fence-sitters toward acceptance.')
            situation_parts.append(
                'ACCEPTANCE GATE CLOSED: ' + (' and '.join(_rejecters) or 'key actors') +
                ' reject the framework and disarmament -- and acceptance must precede '
                'disarmament. Israel will not withdraw until disarmament begins. The read '
                'leans contested/stalled, not sovereignty -- consistent with the 20-year '
                'pattern where Hezbollah retained its arms despite UNSCR 1701.' + _stick
            )
        else:
            situation_parts.append(
                'ACCEPTANCE GATE OPENING: Hezbollah and Iran acceptance signals detected -- '
                'the disarmament gate may be opening, an unprecedented break from the 20-year '
                'rejection pattern. Watch for first concrete pilot-zone clearance.'
            )

    # Diplomatic track context (momentum)
    if diplomatic_score >= 30:
        dipl_scenario = diplomatic_track.get('scenario', '')
        situation_parts.append(
            f'Diplomatic track active: {dipl_scenario}. '
            f'{diplomatic_track.get("active_count", 0)} green line(s) confirmed active.'
        )

    if hezbollah_disrupting:
        situation_parts.append(
            'DUAL-TRACK ALERT: Hezbollah is escalating rockets and street pressure '
            'SIMULTANEOUSLY with the opening of direct Israel-Lebanon diplomatic talks. '
            'This is Hezbollah classic playbook -- escalate militarily to blow up diplomacy '
            'that threatens their relevance. The Arabic press is already framing this: '
            '"Hezbollah plays with street fire through provocative moves" as talks open. '
            'Watch whether Israel pauses or escalates in response to the talks. '
            'A pause would signal US pressure working; continued strikes signal Netanyahu '
            'is using talks as cover while continuing military pressure.'
        )

    if delta_dir == 'rising' and score_change >= 8:
        situation_parts.append(
            'Rhetoric rising sharply against its recent average -- trajectory accelerating.'
        )

    # ── Key indicators ──
    indicators = []

    if hezbollah_disrupting:
        indicators.append(
            'HEZBOLLAH DISRUPTION PATTERN: Military escalation running simultaneously with the '
            'signed Framework is Hezbollah signalling it will not be implemented on its back. '
            'With Hezbollah rejecting disarmament, kinetic activity is the leverage to keep the '
            'acceptance gate shut and force Israel to stay -- preserving the "resistance" rationale.'
        )

    if laf_enforcement_gap:
        indicators.append(
            'LAF ENFORCEMENT GAP: Lebanese Armed Forces have not enforced 1701 in 20 years. '
            'Deployment south of Litani without active enforcement does not meet Israeli withdrawal conditions. '
            'Watch for: LAF arrests of Hezbollah members, confiscation of weapons, active patrols.'
        )

    if iran_directing:
        indicators.append(
            f'IRAN DIRECTION CONFIRMED: Hezbollah is not acting in Lebanese national interest -- '
            f'it entered the war March 2 on Iranian orders. This matters for Lebanese domestic politics: '
            f'Shia community is increasingly asking why Lebanon pays the price for Iranian strategy.'
        )

    if breached_count >= 1:
        indicators.append(
            f'{breached_count} red line(s) currently breached -- including signals that historically '
            f'precede Israeli military action in south Lebanon.'
        )

    if hezb_mil_level >= 2:
        indicators.append(
            'HEZBOLLAH RECONSTITUTION WATCH: Post-Nasrallah Hezbollah under Naim Qassem is weaker but '
            'still armed. Syria corridor resupply attempts are the key intelligence signal to watch. '
            'HTS now controls key Syria routes -- complicating but not eliminating Iranian resupply.'
        )

    if diplomatic_score >= 50:
        indicators.append(
            'SIGNED FRAMEWORK, CONTESTED IMPLEMENTATION: the June 26 2026 Trilateral Framework '
            'is the most significant Lebanon diplomatic event in a generation -- but the actors '
            'who must comply (Hezbollah, Berri/Amal) reject it. Acceptance precedes disarmament; '
            'until the acceptance gate opens, the sovereignty checklist (state monopoly on force, '
            'verified disarmament, full IDF withdrawal) stays aspirational. Israel will not '
            'withdraw until disarmament begins -- the chicken-and-egg that has held for 20 years.'
        )

    # ── Assessment ──
    assessment_parts = []

    if top_match and top_match['similarity'] >= 60:
        assessment_parts.append(
            f'Military pattern shows {top_match["similarity"]}% similarity to '
            f'{top_match["label"]}. In that case: {top_match["outcome"].lower()}'
        )
        assessment_parts.append(
            f'Confidence: {top_match["confidence"]}. '
            f'Historical response window: {top_match["window_hours"]}h. Analytical estimate only.'
        )

    # v1.2.0: Add framework/implementation read to assessment when diplomatic track active
    if diplomatic_score >= 30:
        assessment_parts.append(
            f'However: the Trilateral Framework (signed June 26 2026) '
            f'is a genuine off-ramp with no historical analog in prior '
            f'Lebanon escalation cycles -- a SIGNED, US-guaranteed sovereignty roadmap. The '
            f'decisive variable is no longer whether a deal exists but whether the acceptance '
            f'gate opens: Hezbollah and Iran moving from rejection to acceptance is the '
            f'precondition for any disarmament milestone. Until then the military and diplomatic '
            f'logics run in parallel rather than one collapsing the other. A Berri/Amal tone '
            f'shift -- the figure most exposed to US Treasury sanctions pressure -- is the '
            f'leading indicator to watch.'
        )

    # ── Watch list ──
    watch_items = []

    # v1.2.0: Framework implementation watch (acceptance precedes disarmament)
    if framework.get('framework_signed'):
        watch_items.append(
            'Hezbollah (Qassem) posture on the Framework + disarmament -- ACCEPTANCE is the '
            'gate that must open before any disarmament milestone; currently rejected'
        )
        watch_items.append(
            'Iran posture on the Framework (via the US-Iran MoU) -- patron green-light is the '
            'second half of the acceptance gate'
        )
        watch_items.append(
            'Speaker Berri / Amal tone shift -- key Shia swing figure under US Treasury '
            'sanctions pressure; a Berri move is the leading indicator the bloc may follow'
        )
        watch_items.append(
            'First concrete pilot-zone step (South Litani sector) -- LAF clearance, '
            'third-party verification, MCG4L activity = implementation actually beginning'
        )

    watch_items += [
        'LAF active enforcement south of Litani (arrests, weapons seizures) -- key Israeli withdrawal condition',
        'Iran/Syria corridor weapons transfer attempts -- Hezbollah reconstitution signal',
        'Qassem language shift from political to military framing -- operational authorization signal',
        'IDF northern command posture changes (buildup = preparation; drawdown = confidence in conditions)',
        'Lebanese Shia public opinion signals -- Hezbollah legitimacy erosion accelerating?',
    ]

    if unifil_level >= 2:
        watch_items.append('The posts that the UN force leaves during 2027 -- who takes each one: the Lebanese army, Hizballah or Israel')

    return {
        'scenario':                scenario,
        'scenario_color':          scenario_color,
        'scenario_icon':           scenario_icon,
        'situation':               ' '.join(situation_parts),
        'key_indicators':          indicators,
        'assessment':              ' '.join(assessment_parts),
        'watch_list':              watch_items[:6],   # Allow 6 items when diplomatic track active
        'laf_enforcement_gap':     laf_enforcement_gap,
        'iran_directing':          iran_directing,
        'hezbollah_disrupting':    hezbollah_disrupting,
        'diplomatic_score':        diplomatic_score,
        'diplomatic_scenario':     diplomatic_track.get('scenario', ''),
        'diplomatic_scenario_color': diplomatic_track.get('scenario_color', '#6b7280'),
        'generated_at':            datetime.now(timezone.utc).isoformat(),
        'confidence_note': (
            'Lebanon assessment generated from open-source signal data. '
            'Not a prediction. Verify through official channels. '
            'LAF enforcement gap and Iranian direction are analytical judgments based on documented patterns. '
            'Diplomatic track scoring reflects open-source signals only -- '
            'track record of talks matters more than announcements.'
        ),
    }


# ============================================================
# PUBLIC ENTRY POINT
# ============================================================

_CIVIL_WAR_PRECEDENTS = (
    "the 1975-1990 civil war (sectarian militias, parallel armed authority, "
    "state collapse along the Beirut Green Line)",
    "the May 2008 clashes (Hezbollah vs. government and Sunni factions, resolved "
    "only by the Doha Agreement)",
)

_CIVIL_WAR_DISCLAIMER = (
    "This is a CONVERGENCE indicator, NOT a prediction of civil war. It reports "
    "which internal-conflict precursors are present; the reader completes the inference."
)


def _score_civil_war_convergence(scan_data):
    """Lebanon Internal-Fracture / Civil War Pressure convergence read (Slice 2).

    Reads the internal_fracture rhetoric vector (the spine) together with three
    independent amplifier layers: active external-war spillover (displacement /
    sectarian blame pressure), the disarmament-conditioned ceasefire flashpoint
    (which forces a state-vs-Hezbollah confrontation), and state-authority
    weakness (LAF quiet while Hezbollah active = enforcement vacuum).

    Convergence = MULTIPLE independent layers co-moving, not one source echoing.
    Bands: Latent -> Elevated -> Acute -> Critical. Estimative, precedent-anchored.
    Rhetoric-grounded; IDP/humanitarian load + internal GDELT events fold in later.
    """
    fr = int(scan_data.get('internal_fracture_level', 0) or 0)      # the spine
    go = int(scan_data.get('ground_ops_level', 0) or 0)
    rk = int(scan_data.get('rockets_level', 0) or 0)
    cb = int(scan_data.get('crossborder_level', 0) or 0)
    cf = int(scan_data.get('ceasefire_level', 0) or 0)
    spillover = max(go, rk, cb)

    actors  = scan_data.get('actors', {}) or {}
    hez_mil = int(actors.get('hezbollah_military', {}).get('escalation_level', 0) or 0)
    laf_lvl = int(actors.get('lebanese_government', {}).get('escalation_level', 0) or 0)
    state_weak = (laf_lvl <= 1 and hez_mil >= 2)

    # Independent amplifier layers present this cycle
    layers = []
    if fr >= 2:        layers.append('internal_fracture')         # sectarian/militia rhetoric
    if spillover >= 4: layers.append('war_spillover')             # active external war
    if cf >= 3:        layers.append('disarmament_flashpoint')    # ceasefire forces confrontation
    if state_weak:     layers.append('state_authority_vacuum')    # enforcement gap
    amps = len([l for l in layers if l != 'internal_fracture'])

    # Band: internal_fracture is the spine; amplifier convergence escalates it.
    if fr >= 5 or (fr >= 4 and amps >= 2):
        band = 'Critical'
    elif fr >= 4 or (fr == 3 and amps >= 2):
        band = 'Acute'
    elif fr >= 2 or amps >= 2:
        band = 'Elevated'
    else:
        band = 'Latent'

    amp_phrases = {
        'war_spillover':          'active cross-border war driving displacement and sectarian blame',
        'disarmament_flashpoint': 'a disarmament-conditioned ceasefire forcing a state-vs-Hezbollah confrontation',
        'state_authority_vacuum': 'a state-authority vacuum (LAF unable to enforce against Hezbollah)',
    }
    active_amps = [amp_phrases[l] for l in layers if l in amp_phrases]
    amp_clause = ('; co-occurring with ' + '; '.join(active_amps)) if active_amps else ''

    if band == 'Latent':
        answer = 'Hypothetical murmurings: internal-fracture signals are isolated, not converging.'
        assessment = (
            'Internal-fracture signals read as background sectarian tension rather than a '
            'converging civil-war pattern this cycle. No broad non-Hezbollah remilitarization '
            'or state-vs-militia mobilization detected.'
        )
    elif band == 'Elevated':
        answer = 'Rising tension: communal friction present, short of the mobilization that precedes internal conflict.'
        assessment = (
            'Sectarian friction and vigilantism signals are present but not yet joined by broad '
            'non-Hezbollah remilitarization' + amp_clause + '. This is consistent with rising '
            'communal tension, short of the armed mobilization that preceded ' + _CIVIL_WAR_PRECEDENTS[1] + '.'
        )
    elif band == 'Acute':
        answer = 'Real push beginning: non-Hezbollah remilitarization and state-vs-militia signals are converging.'
        assessment = (
            'Non-Hezbollah remilitarization (e.g. Lebanese Forces / Druze / armed factions), calls '
            'to resist the state, and sectarian friction are converging' + amp_clause + '. This is '
            'consistent with the pre-conflict mobilization that preceded ' + _CIVIL_WAR_PRECEDENTS[0] + '.'
        )
    else:  # Critical
        answer = 'Actively being pushed toward internal conflict: multiple independent layers are converging.'
        assessment = (
            'Multiple independent layers -- armed mobilization, state-vs-militia confrontation' +
            amp_clause + ' -- are converging at a level consistent with pre-civil-war conditions. '
            'Both ' + _CIVIL_WAR_PRECEDENTS[0] + ' and ' + _CIVIL_WAR_PRECEDENTS[1] +
            ' followed a similar convergence of communal grievance, parallel armed authority, and state paralysis.'
        )

    # v1.4.0 (Dec 5 2026): say WHICH internal pattern is driving the band. The
    # Acute text above was written for non-Hezbollah remilitarization (the 1975
    # path); in Dec 2026 the driver was Hizballah's own supporters fighting the
    # army (the 2008 path), and the canned text described the wrong war.
    pattern = _internal_pattern(scan_data)
    if band in ('Acute', 'Critical') and pattern['id'] in ('street', 'armed'):
        answer = pattern['answer']
        assessment = pattern['assessment'] + amp_clause.replace('; co-occurring with', ' Co-occurring with') \
            + ('.' if amp_clause else '')
    elif band == 'Elevated' and pattern['id'] == 'street':
        answer = pattern['answer']
        assessment = pattern['assessment']

    return {
        'band':            band,                 # Latent / Elevated / Acute / Critical
        'level':           fr,                   # internal-fracture spine level (0-5)
        'pattern':         pattern['id'],        # v1.4.0: street | armed | remilitarization | diffuse
        'active_layers':   layers,
        'amplifier_count': amps,
        'answer':          answer,               # one-line murmurings-vs-push read
        'assessment':      assessment,           # estimative, precedent-anchored
        'precedent':       list(_CIVIL_WAR_PRECEDENTS),
        'disclaimer':      _CIVIL_WAR_DISCLAIMER,
        'coverage':        'rhetoric-grounded; IDP/humanitarian load and internal GDELT events not yet folded in (Slice 2b)',
    }


def _layer_n(scan_data, key):
    return int(((scan_data.get('internal_layers') or {}).get(key) or {}).get('outlets', 0) or 0)


def _layer_examples(scan_data, key, n=2):
    return [e for e in (((scan_data.get('internal_layers') or {}).get(key) or {}).get('examples') or [])][:n]


def _armed_confirmed(scan_data):
    """v1.5.1 -- armed Hizballah-vs-state counts as CONFIRMED only with 2+ outlets
    including at least one news outlet (not only Telegram channels)."""
    L = (scan_data.get('internal_layers') or {}).get('armed_hezbollah_vs_state') or {}
    n = int(L.get('outlets', 0) or 0)
    nt = int(L.get('non_telegram', n) or 0)
    return n >= 2 and nt >= 1


def _internal_pattern(scan_data):
    """v1.4.0 -- which KIND of internal pressure is driving the read."""
    armed = _layer_n(scan_data, 'armed_hezbollah_vs_state')
    street = _layer_n(scan_data, 'state_vs_hezbollah_street')
    remil = _layer_n(scan_data, 'non_hezbollah_remilitarization')
    if _armed_confirmed(scan_data):
        return {'id': 'armed',
                'answer': ('Armed confrontation: organised, armed Hizballah action against the state is '
                           'reported by two or more outlets.'),
                'assessment': ('Reports describe armed Hizballah members, not only supporters, acting against '
                               'the army or state institutions. This is consistent with the May 2008 clashes, '
                               'when Hizballah fighters took West Beirut after the cabinet moved against its '
                               'telecoms network (resolved only by the Doha Agreement).')}
    if street >= 2:
        return {'id': 'street',
                'answer': ('State vs Hizballah, in the street: Hizballah supporters are confronting the army '
                           'and the government, short of armed clashes.'),
                'assessment': ('Two or more outlets report Hizballah supporters clashing with the army and '
                               'security forces (road blocks, stones, fireworks, Molotovs; soldiers hurt). '
                               'This is a confrontation between the state and the armed party it is trying to '
                               'bring under its authority, not the communal remilitarization that preceded 1975. '
                               'The nearest precedent is May 2008, when a cabinet decision against Hizballah '
                               'brought its fighters into the streets.')}
    if remil >= 2:
        return {'id': 'remilitarization', 'answer': '', 'assessment': ''}
    return {'id': 'diffuse', 'answer': '', 'assessment': ''}


def _detect_berri_internal(scan_data):
    """v1.4.0 -- Berri / Amal on the INTERNAL axis (separate from the framework).

    The framework posture (accept/reject disarmament) and the internal posture
    (with the state and army vs with Hizballah's street campaign) are different
    questions. In Dec 2026 Berri still rejected the framework but backed the
    army and kept Amal off the streets -- the leading indicator the so-what had
    been watching for, on the axis it was not watching.
    """
    with_state = _layer_n(scan_data, 'berri_with_state')
    split = _layer_n(scan_data, 'shia_split')
    if with_state >= 2 or (with_state >= 1 and split >= 1) or split >= 2:
        posture, basis = 'with_state', 'reported'
    elif with_state or split:
        posture, basis = 'leaning_state', 'one outlet only -- held as thin'
    else:
        posture, basis = 'unclear', 'no reporting this cycle'
    return {'posture': posture, 'basis': basis, 'with_state_outlets': with_state,
            'split_outlets': split,
            'examples': _layer_examples(scan_data, 'berri_with_state') + _layer_examples(scan_data, 'shia_split'),
            'note': ('Internal axis only. Berri\'s FRAMEWORK posture (disarmament) is read separately and '
                     'can stay "reject" while he backs the army against Hizballah\'s street campaign.')}


_TWO_FRONT_DOCTRINE = (
    "Working assumption (analytic consensus, Dec 2026): a weakened Hizballah cannot fight Israel and the "
    "Lebanese state at the same time. Iran is assumed to prefer street pressure that stays short of real "
    "violence, so Hizballah keeps its strength for the Blue Line if that front reopens. This test alerts "
    "when the evidence starts to contradict that assumption."
)


# v1.6.6 (Dec 26 2026): the southern front is quiet only at L2 or lower. On Dec 26
# the page said "The southern front is quiet (L4)" while Israel was striking
# Hizballah. Every text that depends on a quiet south now asks this first.
_SOUTH_QUIET_MAX = 2


def _southern_front(scan_data):
    """{'level', 'quiet', 'state', 'why', 'israel_only'} for the front with Israel.
    `why` says what the tracker's own evidence reports, and who acted."""
    rockets = int(scan_data.get('rockets_level', 0) or 0)
    ground = int(scan_data.get('ground_ops_level', 0) or 0)
    level = max(rockets, ground)
    if 'who_acted' in scan_data:       # v1.6.7: every report this week, two outlets each
        kinds = {k for k, v in (scan_data.get('who_acted') or {}).items() if int(v.get('outlets', 0) or 0) >= 2}
    else:
        kinds = {e.get('kind') for e in (scan_data.get('level_evidence') or [])
                 if isinstance(e, dict) and int(e.get('level', 0) or 0) >= max(level, 3)}
    strikes, attacks = 'israeli_strike' in kinds, 'hizballah_attack' in kinds
    if strikes and attacks:
        why = 'Israel struck targets in Lebanon and Hizballah attacked Israel this week'
    elif strikes:
        why = 'Israel struck targets in Lebanon this week'
    elif attacks:
        why = 'Hizballah attacked Israel this week'
    elif ground > rockets:
        why = 'reports describe Israeli ground activity in Lebanon this week'
    else:
        why = 'reports describe strikes, rockets or missiles this week'
    return {'level': level, 'quiet': level <= _SOUTH_QUIET_MAX,
            'state': 'active' if level >= 4 else 'tense', 'why': why,
            'israel_only': strikes and not attacks}


# ── v1.6.5 (Dec 6 2026): INTERNAL FRONT PROSE ──────────────────────────────
# Answers the reader's real question when the internal track drives the read:
# "could this become a civil war?" -- which precedent the evidence matches, what
# would move it up the ladder (each item tied to a layer we count), what is
# holding it back, and the unasked question (why inward, why now).
_INTERNAL_DRIVING_BANDS = ('State paralysis', 'Armed confrontation')
_CW_DRIVING_BANDS = ('Acute', 'Critical')


def _internal_front_prose(scan_data, isc, cw, tf, berri, rs):
    try:
        isc, cw, tf, berri, rs = isc or {}, cw or {}, tf or {}, berri or {}, rs or {}
        if isc.get('band') not in _INTERNAL_DRIVING_BANDS and cw.get('band') not in _CW_DRIVING_BANDS:
            return None
        ev = tf.get('evidence') or {}
        street = int(ev.get('street_outlets', _layer_n(scan_data, 'state_vs_hezbollah_street')) or 0)
        paral = _layer_n(scan_data, 'state_paralysis')
        armed = int(ev.get('armed_outlets', 0) or 0)
        armed_news = int(ev.get('armed_news_outlets', 0) or 0)
        restraint = int(ev.get('restraint_outlets', 0) or 0)
        iran_med = int(ev.get('iran_mediation_outlets', 0) or 0)
        split = int(ev.get('shia_split_outlets', 0) or 0)
        front = _southern_front(scan_data)
        south = front['level']
        remil = _layer_n(scan_data, 'non_hezbollah_remilitarization')
        opp = (isc.get('opponents_targeted') or {})
        opp_n, opp_news = int(opp.get('outlets', 0) or 0), int(opp.get('news_outlets', 0) or 0)
        new_shifts = [x.get('label', '') for x in (rs.get('shifts') or []) if x.get('new') and x.get('firm')]

        if front['quiet']:
            sit = 'INTERNAL FRONT (this is what drives the read): '
        else:
            north = scan_data.get('north_strike') or {}      # Dec 31 2026: a strike in the north is told here, with the claims
            sit = ('Lebanon is under pressure on two fronts. The southern front is %s (L%d): %s. %sInside Lebanon, '
                   % (front['state'], south, front['why'], north['situation'] + ' ' if north.get('on') else ''))
        sit += ('Hizballah supporters are confronting the army and '
               'the government -- %d outlets report street clashes and %d report pressure on the government seat, '
               'the airport road or the cabinet. Civil peace reads %s; civil-war pressure reads %s. '
               % (street, paral, isc.get('band', 'unread'), cw.get('band', 'unread')))
        if new_shifts:
            sit += "Hizballah's leadership has changed how it frames the fight: %s. " % '; '.join(new_shifts[:3])
        if front['quiet']:
            sit += ('The southern front is quiet (L%d), so this is an inward turn, not a second front with Israel. '
                    % south)
        sit += 'The Trilateral Framework read continues below as background.'

        ladder = []
        ladder.append('armed members, not supporters, acting against the army (%s)' % (
            'NOT YET -- none reported' if armed == 0 else
            ('%d report(s), %s' % (armed, 'confirmed by a news outlet' if armed_news else 'Telegram only, unconfirmed'))))
        ladder.append("attacks widening from the state to Hizballah's political rivals (%s)" % (
            'none reported' if opp_n == 0 else
            ('%d report(s), %s' % (opp_n, 'confirmed by a news outlet' if opp_news else 'unconfirmed'))))
        ladder.append('other communities arming -- the 1975 path (%s)' % (
            'not present' if remil == 0 else '%d outlet(s)' % remil))
        ladder.append('Amal joining the street, or its ministers leaving the cabinet (%s)' % (
            'not reported' if split == 0 and berri.get('posture') in (None, '', 'unclear') else
            'Berri posture: %s' % berri.get('posture')))
        brakes = []
        if restraint:
            brakes.append('%d outlet(s) carry restraint messaging (e.g. "won\'t clash with the army")' % restraint)
        if iran_med:
            brakes.append('Iran is mediating inside the Shia house (%d outlet(s))' % iran_med)
        if berri.get('posture') in ('with_state', 'leaning_state'):
            brakes.append('Berri and Amal are keeping their distance from Hizballah')
        if south <= 1:
            brakes.append('the Blue Line is quiet, so Hizballah is not fighting on two fronts')

        asm = ('Could this become a civil war? The evidence does not show one yet, but the ladder is visible. The '
               'pattern is May 2008, not 1975: Hizballah\'s own base against the state that is trying to bring it '
               'under its authority, not communities arming against each other. In 2008 a cabinet decision against '
               'Hizballah turned street protest into an armed takeover of West Beirut within days (roughly 70 '
               'killed), ended only by the Doha Agreement. What would move this up the ladder: '
               + '; '.join('(%d) %s' % (i + 1, x) for i, x in enumerate(ladder)) + '. ')
        if brakes:
            asm += 'What is holding it back: ' + '; '.join(brakes) + '. '
        asm += ('Read restraint statements as claims to test against the street, not as reassurance. This is a '
                'CONVERGENCE read, NOT a prediction of civil war.')
        unasked = ('Why is Hizballah turning its pressure inward while the Blue Line is quiet? If it cannot fight '
                   'Israel and the state at once, choosing the state says it now sees disarmament through Lebanese '
                   'institutions as the nearer threat to its existence -- its own word. That makes the cabinet\'s '
                   'resolve and the army\'s cohesion, not the southern front, the variables to watch.')
        if not front['quiet']:
            unasked = (('Will Hizballah answer Israel\'s strikes while it confronts the Lebanese state? '
                        if front['israel_only'] else
                        'Can Hizballah handle pressure on two fronts at once? ')
                       + 'The working assumption is that it cannot fight Israel and the state at the same time. '
                       'Watch the Blue Line and the street together. The cabinet\'s resolve and the army\'s '
                       'cohesion matter as much as events in the south.')
        return {'situation': sit, 'assessment': asm, 'unasked_question': unasked}
    except Exception as e:
        print('[Lebanon Interpreter] internal-front prose error (non-fatal): %s' % str(e)[:120])
        return None


def _score_two_front_test(scan_data):
    """v1.4.0 (Dec 5 2026) -- the TWO-FRONT TEST (Rachel's doctrine).

    States:
      quiet       no street campaign against the state this cycle
      consistent  street pressure, restraint signals, no armed action, and Hizballah
                  is not attacking Israel
      testing     one contrary indicator (a single-outlet report of armed action
                  against the state, or of an attack on Israel)
      contrary    ALERT -- armed Hizballah action against the state on 2+ outlets,
                  or street confrontation while Hizballah attacks Israel
    v1.6.7: Israeli strikes alone are not Hizballah fighting on a second front.
    Convergence read, not prediction.
    """
    street = _layer_n(scan_data, 'state_vs_hezbollah_street')
    armed = _layer_n(scan_data, 'armed_hezbollah_vs_state')
    restraint = _layer_n(scan_data, 'restraint')
    iran_med = _layer_n(scan_data, 'iran_mediation')
    split = _layer_n(scan_data, 'shia_split')
    south = max(int(scan_data.get('rockets_level', 0) or 0),
                int(scan_data.get('ground_ops_level', 0) or 0))

    contrary, consistent = [], []
    # v1.5.1: an ALERT needs 2+ outlets AND at least one that is not a Telegram
    # channel. Telegram-only armed reports hold the test at "testing".
    armed_nt = int(((scan_data.get('internal_layers') or {}).get('armed_hezbollah_vs_state') or {})
                   .get('non_telegram', armed) or 0)
    if armed >= 2 and armed_nt >= 1:
        contrary.append('armed Hizballah action against the state reported by %d outlets' % armed)
    elif armed >= 1:
        contrary.append('%d Telegram/single-outlet report(s) of armed Hizballah action against the state '
                        '(unconfirmed by a news outlet)' % armed)
    hizb = _hizballah_acts(scan_data)
    if street >= 2 and hizb['act']:
        contrary.append('street confrontation in Beirut while Hizballah attacks Israel (L%d)' % hizb['level'])
    elif street >= 2 and hizb['outlets']:
        contrary.append('street confrontation in Beirut while ' + hizb['why'])
    if restraint:
        consistent.append('%d outlet(s) report restraint (e.g. "won\'t clash with the army", army-Hizballah liaison)' % restraint)
    if iran_med:
        consistent.append('Iran is mediating inside the Shia house (%d outlet(s))' % iran_med)
    if split:
        consistent.append('Amal/Berri is keeping its distance (%d outlet(s)), which limits how far Hizballah can push' % split)
    if street >= 2 and armed == 0:
        consistent.append('the pressure is supporters in the street, not fighters')
    if south <= _SOUTH_QUIET_MAX:
        consistent.append('the southern front is quiet (L%d)' % south)
    elif not (hizb['act'] or hizb['near']):
        consistent.append('Hizballah has not attacked Israel, though the southern front is active (L%d)' % south)

    if street < 2 and armed < 2:
        state = 'quiet'
    elif (armed >= 2 and armed_nt >= 1) or (street >= 2 and hizb['act']):
        state = 'contrary'
    elif contrary:
        state = 'testing'
    else:
        state = 'consistent'

    reading = {
        'quiet': 'No street campaign against the state this cycle; the test is not engaged.',
        'consistent': ('Consistent with the assumption: Hizballah is applying street pressure on the state '
                       'while keeping it short of armed confrontation, and %s. This '
                       'is the pattern expected if Tehran wants Hizballah\'s strength held for the Blue Line.'
                       % ('the southern front is quiet' if south <= _SOUTH_QUIET_MAX else
                          'it is not attacking Israel, although the southern front is active (L%d)' % south)),
        'testing': ('One indicator now cuts against the assumption (%s). Not yet a pattern: watch whether a '
                    'second outlet or a second indicator follows.' % '; '.join(contrary)),
        'contrary': ('ALERT: the evidence contradicts the assumption that Hizballah will not fight on two fronts '
                     '(%s). Either Hizballah judges itself stronger than assessed, or the decision is no longer '
                     'restrained by Tehran -- both change the regional read.' % '; '.join(contrary)),
    }[state]
    return {'state': state, 'reading': reading, 'doctrine': _TWO_FRONT_DOCTRINE,
            'contrary_indicators': contrary, 'consistent_indicators': consistent,
            'evidence': {'street_outlets': street, 'armed_outlets': armed, 'armed_news_outlets': armed_nt,
                         'restraint_outlets': restraint,
                         'iran_mediation_outlets': iran_med, 'shia_split_outlets': split,
                         'southern_front_level': south, 'hizballah_attack_outlets': hizb['outlets']},
            'armed_examples': _layer_examples(scan_data, 'armed_hezbollah_vs_state', 3),
            'watch': ['Armed members (not supporters) firing on the army, or Hizballah units deployed in Beirut',
                      'Rockets or ground fire across the Blue Line while the street campaign continues',
                      'Amal supporters joining the protests, or Berri\'s ministers resigning',
                      'Iranian official language endorsing confrontation with the Lebanese state',
                      'The airport, ports or main roads held rather than blocked'],
            'disclaimer': ('Convergence read, not prediction. It reports which indicators are present for and '
                           'against the working assumption; the reader completes the inference.')}


_INTERNAL_BANDS = {
    'Contained':           ('#22c55e', 1),
    'Street pressure':     ('#f59e0b', 2),
    'State paralysis':     ('#f97316', 3),
    'Armed confrontation': ('#dc2626', 4),
}


def _score_internal_scenario(scan_data, berri_internal):
    """v1.4.0 -- the third Lebanon scenario track: CIVIL PEACE.
    Contained -> Street pressure -> State paralysis -> Armed confrontation,
    with the Shia-house split as a modifier (it can cut both ways)."""
    street = _layer_n(scan_data, 'state_vs_hezbollah_street')
    armed = _layer_n(scan_data, 'armed_hezbollah_vs_state')
    paralysis = _layer_n(scan_data, 'state_paralysis')
    if _armed_confirmed(scan_data):
        band = 'Armed confrontation'
        detail = 'Armed Hizballah action against the state is reported by two or more outlets.'
    elif street >= 2 and paralysis >= 2:
        band = 'State paralysis'
        detail = ('The street campaign is aimed at stopping the state from working: the government seat, the '
                  'airport road and cabinet walk-outs (%d outlets on paralysis).' % paralysis)
    elif street >= 2:
        band = 'Street pressure'
        detail = 'Hizballah supporters are confronting the army and government in the street (%d outlets).' % street
    else:
        band = 'Contained'
        detail = 'No sustained street campaign against the state this cycle.'
    if berri_internal.get('posture') == 'with_state' and band != 'Contained':
        modifier = ('Berri and Amal are with the state on this one: that isolates Hizballah (de-escalatory for '
                    'civil war) but opens a rift inside the Shia community that Iran is now trying to close.')
    elif berri_internal.get('posture') == 'leaning_state' and band != 'Contained':
        modifier = 'One outlet reports Amal keeping its distance from Hizballah; held as thin.'
    else:
        modifier = ''
    # v1.6.4: attacks on the homes/offices of Hizballah's political opponents
    # (5 Dec 2026: Sunni MP Fouad Makhzoumi's home). That moves the fight from
    # "Hizballah vs the state" toward "Hizballah vs its rivals" -- the step that
    # made May 2008 sectarian (West Beirut, rival party offices).
    opp = _layer_n(scan_data, 'opponents_targeted')
    opp_L = (scan_data.get('internal_layers') or {}).get('opponents_targeted') or {}
    opp_nt = int(opp_L.get('non_telegram', opp) or 0)
    opponent_note = ''
    if opp >= 2 and opp_nt >= 1:
        opponent_note = ('Hizballah\'s political opponents are being targeted at home (%d outlets). That moves the '
                         'fight from the state toward rival communities, the step that made May 2008 sectarian.' % opp)
    elif opp >= 1:
        # v1.6.5: say how many reports there are -- it read "one outlet" over two Telegram posts
        opponent_note = ('%s an attack on a Hizballah opponent\'s home or office, not yet confirmed by a news '
                         'outlet; held as thin. If confirmed, the street campaign is widening from the state to '
                         'political rivals.' % ('One report describes' if opp == 1 else '%d Telegram reports describe' % opp))
    if opponent_note:
        modifier = (modifier + ' ' + opponent_note).strip()
    color, lvl = _INTERNAL_BANDS[band]
    next_step = {
        'Contained': 'Street pressure: supporters clashing with the army on two or more outlets.',
        'Street pressure': 'State paralysis: sustained blockade of the government seat or airport, or ministers resigning.',
        'State paralysis': 'Armed confrontation: armed members, not supporters, acting against the army.',
        'Armed confrontation': 'Wider fighting, or a Doha-style settlement under outside mediation.',
    }[band]
    return {'band': band, 'color': color, 'level': lvl, 'detail': detail, 'shia_modifier': modifier,
            'opponents_targeted': {'outlets': opp, 'news_outlets': opp_nt,
                                   'examples': _layer_examples(scan_data, 'opponents_targeted')[:3]},
            'next_step_indicator': next_step,
            'ladder': list(_INTERNAL_BANDS.keys()),
            'disclaimer': 'Convergence read, not prediction.'}


_FRAMEWORK_PRECEDENTS = (
    "UNSCR 1701 (2006): signed and internationally guaranteed, but never enforced -- "
    "the LAF deployed south of the Litani for two decades without disarming Hezbollah",
    "the Nov 2024 ceasefire: a withdrawal-and-disarmament framework that degraded into a "
    "contested buffer zone with Hezbollah's arms intact",
)

_FRAMEWORK_DISCLAIMER = (
    "This is a CONVERGENCE indicator of framework-IMPLEMENTATION trajectory, NOT a "
    "prediction that Lebanon will or will not achieve sovereignty. It reports which "
    "implementation milestones and interference signals are present; the reader completes "
    "the inference."
)

_FRAMEWORK_BAND_META = {
    'Implementing': ('#10b981', '\U0001f7e2'),   # green circle
    'Contested':    ('#f59e0b', '\U0001f7e1'),   # yellow circle
    'Stalled':      ('#94a3b8', '\u26aa'),        # white circle
    'Collapsing':   ('#dc2626', '\U0001f534'),   # red circle
}


# ── v1.5.0 (Dec 5 2026): BERRI SUCCESSION WATCH ──────────────────────────
# Public label "Succession Watch". Public reporting only -- never private
# knowledge, never medical inference beyond what outlets print.
BERRI_BORN = (1938, 1, 28)          # per standard biographies (Jan 1938)
BERRI_SPEAKER_SINCE = (1992, 10, 20)

_BERRI_RIPPLES = {
    'country': ('Amal has no agreed successor, so the movement faces an open leadership contest while '
                'Parliament must elect a new speaker (a post held by a Shia under Lebanon\'s power-sharing '
                'convention). Until it does, legislative business stalls. Hizballah gains a say over who '
                'inherits both roles, and the state loses the Shia figure it has used to talk to Hizballah.'),
    'region': ('Berri has been the channel for indirect talks with Israel (the Nov 2024 ceasefire ran through '
               'him). Iran loses a buffer that let it deny direct control of the Shia file; Gulf states and '
               'Egypt lose their established Shia interlocutor in Beirut.'),
    'continent': ('Lebanese Shia diaspora networks (West Africa, the Gulf, Latin America) have long divided '
                  'their loyalties between Amal and Hizballah. A succession fight would travel through them, '
                  'along with their money.'),
    'globe': ('Washington and Paris have used Berri as the Shia counterpart on ceasefire and framework '
              'implementation. His successor\'s posture on the Trilateral Framework would decide whether '
              'that channel survives.'),
}
_BERRI_QUESTIONS = [
    'Does Amal pick a successor from its own ranks, or does Hizballah shape the choice?',
    'Who chairs Parliament in the meantime, and can it legislate for the framework without a speaker?',
    'Does the Shia split visible in December 2026 widen without Berri, or does Iran close it?',
    'Who becomes the Shia channel for US and French envoys?',
]


def _years_since(y, m, d):
    t = datetime.now(timezone.utc).date()
    return t.year - y - ((t.month, t.day) < (m, d))


def _score_berri_succession(scan_data):
    """v1.5.0 -- Succession Watch on Speaker Berri. Convergence read, never a
    prediction and never a medical judgement.

    States:
      steady              no health / absence / succession reporting this cycle
                          (structural risk still shown: age, tenure, no successor)
      chatter             one thin signal (one health or absence report, or
                          succession commentary)
      health_watch        health reported by 2+ outlets, or health + absence
      unconfirmed_report  a single outlet reports his death, or reports are
                          met with denials -- held, not called
      reported            2+ outlets report his death and no denial is reported
    """
    health = _layer_n(scan_data, 'berri_health')
    absence = _layer_n(scan_data, 'berri_absence')
    succ = _layer_n(scan_data, 'berri_succession')
    reass = _layer_n(scan_data, 'berri_reassurance')
    death = _layer_n(scan_data, 'berri_death_report')

    if death >= 2 and reass == 0:
        state, color = 'reported', '#dc2626'
        reading = ('%d outlets report Speaker Berri\'s death. Confirm against an official Amal or Parliament '
                   'statement before acting on it.' % death)
    elif death >= 1:
        state, color = 'unconfirmed_report', '#f97316'
        reading = ('A report of Berri\'s death is circulating (%d outlet%s%s). Held as unconfirmed until a '
                   'second independent outlet or an official statement carries it.'
                   % (death, '' if death == 1 else 's', '; denials also reported' if reass else ''))
    elif health >= 2 or (health >= 1 and absence >= 1):
        state, color = 'health_watch', '#f59e0b'
        reading = ('Health or absence reporting on Berri from %d outlet(s)%s.'
                   % (max(health, absence), '; on-record reassurance also reported' if reass else ''))
    elif health or absence or succ:
        state, color = 'chatter', '#eab308'
        bits = []
        if health: bits.append('a health report (one outlet)')
        if absence: bits.append('a reported absence')
        if succ: bits.append('succession commentary from %d outlet(s)' % succ)
        reading = 'Thin signal: ' + ', '.join(bits) + '. Commentary about succession is not news about his health.'
    else:
        state, color = 'steady', '#6b7280'
        reading = 'No health, absence or succession reporting this cycle.'

    age = _years_since(*BERRI_BORN)
    tenure = _years_since(*BERRI_SPEAKER_SINCE)
    return {
        'state': state, 'color': color, 'reading': reading,
        'public_label': 'Succession Watch',
        'structural': ('Speaker since October 1992 (%d years) and Amal leader throughout; age %d; no agreed '
                       'successor has been named publicly.' % (tenure, age)),
        'age': age, 'tenure_years': tenure,
        'counts': {'health': health, 'absence': absence, 'succession_talk': succ,
                   'reassurance': reass, 'death_report': death},
        'examples': (_layer_examples(scan_data, 'berri_death_report') + _layer_examples(scan_data, 'berri_health')
                     + _layer_examples(scan_data, 'berri_absence') + _layer_examples(scan_data, 'berri_succession'))[:5],
        'ripples': _BERRI_RIPPLES,
        'follow_on_questions': _BERRI_QUESTIONS,
        'note': ('Public reporting only. Lebanese social media regularly circulates false reports about '
                 'senior figures, so a death report needs two independent outlets or an official statement. '
                 'Convergence read, not a prediction, and not a medical judgement.'),
    }


# ── v1.6.0 (Dec 5 2026): RHETORIC SHIFT WATCH ────────────────────────────
# Reports CHANGES in how Hizballah's leadership frames the fight. Never scored:
# rhetoric is the leading edge, not the event. "new" = first seen < 72h ago.
_SHIFT_META = {
    'existential': (
        'Existential framing',
        'The fight is being described as a battle for Hizballah\'s survival, not a political dispute. '
        'Existential language raises the price the base is asked to accept, and it usually comes before '
        'mobilisation rather than after it.'),
    'framework_as_surrender': (
        'Framework cast as surrender',
        'The state\'s framework is described as stripping Lebanon of its strength under Israeli and US '
        'dictate. That recasts the government as the foreign agent, which is the justification for '
        'street pressure on it.'),
    'amal_alliance_claim': (
        'Public claim on Amal',
        'Hizballah is publicly binding itself to Amal. A public claim on an ally usually means the alliance '
        'is under strain; Berri\'s answer, or his silence, is the tell.'),
    'us_blamed_for_rift': (
        'US blamed for the rift',
        'Hizballah blames Washington for setting the army and Amal against it. This can cut toward '
        'de-escalation: it lets Hizballah step back from the army without losing face, by naming an '
        'outside culprit.'),
}


def _score_rhetoric_shift(scan_data):
    layers = scan_data.get('internal_layers') or {}
    now = datetime.now(timezone.utc)
    shifts = []
    for key, (label, why) in _SHIFT_META.items():
        L = layers.get('shift_' + key) or {}
        n = int(L.get('outlets', 0) or 0)
        if n < 1:
            continue
        first = L.get('first_seen')
        new = False
        if first:
            try:
                fs = datetime.fromisoformat(str(first).replace('Z', '+00:00'))
                new = (now - fs).total_seconds() < 72 * 3600
            except Exception:
                pass
        shifts.append({'id': key, 'label': label, 'why': why, 'outlets': n,
                       'firm': n >= 2, 'new': new, 'first_seen': first,
                       'examples': (L.get('examples') or [])[:2]})
    shifts.sort(key=lambda x: (not x['new'], -x['outlets']))
    headline = ('No change in Hizballah\'s framing this cycle.' if not shifts else
                '%d framing shift(s) in Hizballah\'s rhetoric%s.' % (
                    len(shifts), (', %d new in the last 72 hours' % sum(1 for x in shifts if x['new']))
                    if any(x['new'] for x in shifts) else ''))
    return {'shifts': shifts, 'headline': headline,
            'note': ('Rhetoric is the leading edge, not the event. Never scored. One outlet is shown but held '
                     'as thin; "new" means first seen in the last 72 hours.')}


def _score_framework_implementation(scan_data):
    """Lebanon Trilateral Framework IMPLEMENTATION read (Slice 2).

    The Framework is SIGNED (Slice 1). This read answers the question that signing
    opened: is Lebanon trending toward SOVEREIGNTY (the framework being implemented)
    or is FOREIGN INTERFERENCE winning (rejection / re-arming / occupation persisting)?

    Doctrine -- ACCEPTANCE PRECEDES DISARMAMENT. The acceptance gate (Hezbollah +
    Iran) is the precondition: until it opens, LAF 'clearance' cannot target Hezbollah
    and milestones do not yet count as genuine sovereignty progress. We track milestone
    PRESENCE (not completion), name the precedent (20-year 1701 non-enforcement), and do
    NOT declare sovereignty. Absence stays honest: when nothing is moving, the read is
    Stalled, not optimistic.

    Bands (sovereignty trajectory, best -> worst):
      Implementing -> Contested -> Stalled -> Collapsing

    Reads from framework_signals (postures) + the escalation-blind framework pool +
    actor articles. Milestone keywords are ACTION-specific (actual events), not the
    framework merely DESCRIBING a step -- otherwise every framework article would read
    as a false 'milestone present'.
    """
    fw = scan_data.get('framework_signals') or {}
    actors = scan_data.get('actors', {}) or {}
    pool = scan_data.get('framework_articles', []) or []

    def _scan(keywords, actor_ids=None):
        for art in pool:
            t = (art.get('title', '') or '').lower()
            if any(k in t for k in keywords):
                return True
        if actor_ids:
            for aid in actor_ids:
                for art in actors.get(aid, {}).get('top_articles', []):
                    t = (art.get('title', '') or '').lower()
                    if any(k in t for k in keywords):
                        return True
        return False

    # ── Acceptance gate (the precondition) ──
    hez   = fw.get('hezbollah_posture', 'reject')
    iran  = fw.get('iran_posture', 'unclear')
    berri = fw.get('berri_posture', 'reject')
    gate_open    = (hez == 'accept' and iran == 'accept')
    gate_partial = (not gate_open) and (hez == 'accept' or iran == 'accept' or berri == 'accept')
    gate = 'open' if gate_open else ('partial' if gate_partial else 'closed')

    # ── Progress milestones (-> sovereignty). ACTION-specific keywords. ──
    milestones = {
        'pilot_zone_launch': _scan(
            ['pilot zone launched', 'pilot zone begins', 'clearance operation', 'clearance underway',
             'laf enters south', 'south litani clearance', 'إطلاق المنطقة', 'بدء التطهير']),
        'laf_clearance': _scan(
            ['laf clears', 'army clears', 'weapons seizure', 'seizes weapons', 'arrests hezbollah',
             'laf dismantles', 'army deploys south of litani', 'الجيش يصادر', 'الجيش يطبق',
             'مصادرة سلاح'], ['lebanese_government']),
        'verification': _scan(
            ['verification team', 'verified disarmament', 'third party verifies', 'inspectors confirm',
             # v1.6.2: bare 'تحقق' also means "be realised" -- Qassem's "we will not allow
             # the Israeli project to be realised (يتحقق)" was scoring as a verification
             # milestone. Only verification-body phrases count now.
             'فريق التحقق', 'لجنة التحقق', 'آلية التحقق', 'التحقق من نزع السلاح', 'التحقق من خلو']),
        'mcg_active': _scan(
            ['mcg4l meets', 'mcg4l session', 'coordination group convenes', 'deconfliction cell',
             'military coordination group meets', 'لجنة التنسيق العسكري']),
        'idf_redeploy': _scan(
            ['idf withdraws', 'israel withdraws', 'israeli pullback', 'idf redeploys', 'israel pulls back',
             'troops withdraw lebanon', 'israeli redeployment', 'بدء الانسحاب الإسرائيلي', 'انسحاب القوات الإسرائيلية من',
             'נסיגה מלבנון'], ['israel_lebanon']),
        'cbm': _scan(
            ['detainees released', 'prisoners released', 'remains returned', 'bodies handed over',
             'return of remains', 'الإفراج عن المعتقلين', 'إعادة الرفات']),
        'reconstruction': _scan(
            ['reconstruction begins', 'rebuilding begins', 'reconstruction underway',
             'بدء إعادة الإعمار', 'انطلاق ورشة إعادة الإعمار', 'انطلاق إعادة الإعمار']),
    }
    progress = [k for k, v in milestones.items() if v]

    # ── Stall / interference signals (-> foreign interference) ──
    stalls = {
        'hezbollah_reject':  (hez != 'accept'),
        'iran_rearming':     _scan(
            ['weapons transfer', 'arms smuggling', 'resupply', 'rearming hezbollah', 'iran rearm',
             'syria corridor weapons', 'نقل أسلحة', 'تهريب سلاح'],
            ['iran_lebanon', 'syria_border', 'hezbollah_military']),
        'idf_expansion':     _scan(
            ['israel expands', 'buffer zone expansion', 'seizes more territory', 'expands security zone',
             'new israeli positions', 'توسيع المنطقة العازلة'], ['israel_lebanon']),
        'framework_breach':  _scan(
            ['framework collapse', 'deal collapses', 'agreement breached', 'withdraws from agreement',
             'framework dead', 'abandons framework', 'انهيار الاتفاق', 'خرق الاتفاق']),
        'funds_to_hezbollah': _scan(
            ['funds reach hezbollah', 'reconstruction funds hezbollah', 'money to hezbollah']),
    }
    stall_signals = [k for k, v in stalls.items() if v]

    # ── Band logic. Acceptance gate gates the optimistic bands. ──
    active_reversal = (stalls['framework_breach'] or stalls['funds_to_hezbollah'] or
                       (stalls['iran_rearming'] and stalls['idf_expansion']))
    if active_reversal:
        band = 'Collapsing'
    elif gate_open and len(progress) >= 2:
        band = 'Implementing'
    elif gate_open or gate_partial or len(progress) >= 1:
        band = 'Contested'
    else:
        band = 'Stalled'

    band_color, band_icon = _FRAMEWORK_BAND_META[band]

    # ── Sovereignty-vs-interference framing + estimative assessment per band ──
    if band == 'Stalled':
        trajectory = 'interference frozen in place -- neither advancing nor receding'
        answer = ('Signed but frozen: the framework is on paper, the actors who must disarm '
                  'reject it, and nothing is moving toward sovereignty.')
        assessment = (
            'The Trilateral Framework is signed, but the acceptance gate is shut: Hezbollah '
            '(and Speaker Berri / Amal) reject disarmament, and acceptance must precede any '
            'disarmament milestone. No clearance, verification, MCG4L activity, or IDF '
            'redeployment is in evidence; Israel holds its positions pending disarmament. This '
            'is consistent with ' + _FRAMEWORK_PRECEDENTS[0] + '. The sovereignty checklist '
            'stays aspirational while Iranian patronage and Israeli occupation persist '
            'unchanged. US Treasury sanctions are positioned as coercive leverage on '
            'fence-sitters, but no posture shift has yet followed.')
    elif band == 'Contested':
        trajectory = 'sovereignty-vs-interference balance live and genuinely reversible'
        _movers = []
        if berri == 'accept':
            _movers.append('a Berri / Amal tone shift')
        if hez == 'accept':
            _movers.append('Hezbollah acceptance language')
        if iran == 'accept':
            _movers.append('an Iranian green-light signal')
        if progress:
            _movers.append('early implementation steps (' + ', '.join(progress) + ')')
        answer = ('Movement has begun: the framework is being tested against resistance, and '
                  'the sovereignty outcome is genuinely open.')
        assessment = (
            'Partial movement is appearing -- ' + ('; '.join(_movers) if _movers else 'early signals') +
            ' -- against continued Hezbollah resistance. The acceptance gate is cracking but not '
            'open, so this is not yet genuine disarmament progress. It is consistent with prior '
            'junctures where Shia institutional actors (Amal) shifted before Hezbollah, but no '
            'precedent exists for actual Hezbollah disarmament; ' + _FRAMEWORK_PRECEDENTS[1] +
            '. The balance is live and reversible.')
    elif band == 'Implementing':
        trajectory = 'trajectory toward sovereignty -- the state reclaiming its monopoly on force'
        answer = ('Trajectory toward sovereignty: the acceptance gate is open and concrete '
                  'milestones are moving.')
        assessment = (
            'Hezbollah and Iran acceptance signals are present and concrete milestones (' +
            ', '.join(progress) + ') are in evidence -- an unprecedented break from ' +
            _FRAMEWORK_PRECEDENTS[0] + '. This is the only configuration consistent with the '
            'Lebanese state reclaiming its monopoly on force. NOTE: presence of milestones is '
            'not completion -- sovereignty here is a process being observed, not a result being '
            'declared.')
    else:  # Collapsing
        trajectory = 'foreign interference ascendant -- the framework being hollowed out in practice'
        _rev = []
        if stalls['framework_breach']:
            _rev.append('framework-breach language')
        if stalls['iran_rearming']:
            _rev.append('Iranian re-arming via the Syria corridor')
        if stalls['idf_expansion']:
            _rev.append('IDF expansion')
        if stalls['funds_to_hezbollah']:
            _rev.append('reconstruction funds reaching Hezbollah')
        answer = ('Interference ascendant: the framework is being actively reversed or breached.')
        assessment = (
            'Active-reversal signals -- ' + '; '.join(_rev) + ' -- are converging. The framework '
            'is signed but being hollowed out in practice, consistent with ' +
            _FRAMEWORK_PRECEDENTS[1] + '. Foreign interference (Iranian patronage and/or Israeli '
            'occupation) is gaining rather than receding.')

    return {
        'band':             band,                  # Implementing / Contested / Stalled / Collapsing
        'band_color':       band_color,
        'band_icon':        band_icon,
        'sovereignty_trajectory': trajectory,
        'gate':             gate,                  # open / partial / closed
        'acceptance_gate_open': gate_open,
        'milestones_present': progress,
        'milestone_count':  len(progress),
        'stall_signals':    stall_signals,
        'answer':           answer,                # one-line sovereignty-vs-interference read
        'assessment':       assessment,            # estimative, precedent-anchored
        'precedent':        list(_FRAMEWORK_PRECEDENTS),
        'disclaimer':       _FRAMEWORK_DISCLAIMER,
        'framework_signed_date': fw.get('framework_signed_date', '2026-06-26'),
        'coverage':         'rhetoric + framework-pool grounded; pilot-zone/MCG4L OSINT will '
                            'deepen as implementation reporting matures',
    }


def interpret_signals(scan_data):
    """
    Main entry point. Called from rhetoric_tracker.py with full scan_data.
    Returns interpretation dict added as result['interpretation'].
    v1.1.0: Now includes green_lines and diplomatic_track in output.
    """
    try:
        # v1.2.0: framework detection runs FIRST and is stashed into scan_data so
        # green lines / diplomatic track / so-what all read the same posture spine.
        framework    = _detect_framework_signals(scan_data)
        scan_data['framework_signals'] = framework
        red_lines    = _score_red_lines(scan_data)
        green_lines  = _score_green_lines(scan_data)
        diplomatic   = _score_diplomatic_track(scan_data, green_lines)
        historical   = _match_historical(scan_data)
        civil_war    = _score_civil_war_convergence(scan_data)
        framework_impl = _score_framework_implementation(scan_data)
        so_what      = _build_so_what(scan_data, red_lines, historical,
                                      green_lines, diplomatic)
        # v1.4.0 (Dec 5 2026): internal track, two-front test, Berri on the internal axis
        berri_internal = _detect_berri_internal(scan_data)
        two_front      = _score_two_front_test(scan_data)
        internal_scn   = _score_internal_scenario(scan_data, berri_internal)
        berri_succ     = _score_berri_succession(scan_data)
        rhet_shift     = _score_rhetoric_shift(scan_data)
        if isinstance(so_what, dict):
            # v1.6.1: the headline scenario was written for the EXTERNAL front only,
            # so it read "MONITORING -- Below Escalation Threshold" above a page saying
            # civil peace = State paralysis. When the internal track is the driver and
            # the external read is only monitoring, the headline says so.
            if (internal_scn['band'] in ('State paralysis', 'Armed confrontation')
                    and str(so_what.get('scenario', '')).upper().startswith('MONITORING')):
                so_what['external_scenario'] = so_what.get('scenario')
                so_what['scenario'] = ('INTERNAL CRISIS -- %s%s' % (
                    internal_scn['band'], ' (Blue Line quiet)' if _southern_front(scan_data)['quiet'] else ''))
                so_what['scenario_color'] = internal_scn['color']
                so_what['scenario_icon'] = '\U0001f3db\ufe0f'
            so_what['internal_scenario'] = internal_scn['band']
            so_what['internal_scenario_color'] = internal_scn['color']
            so_what['two_front_state'] = two_front['state']
            _ki = list(so_what.get('key_indicators') or [])
            _wl = list(so_what.get('watch_list') or [])
            if internal_scn['band'] != 'Contained':
                _ki.insert(0, ('CIVIL PEACE -- %s: %s %s' % (internal_scn['band'].upper(), internal_scn['detail'],
                                                              internal_scn['shia_modifier'])).strip())
            if two_front['state'] in ('testing', 'contrary'):
                _ki.insert(0, 'TWO-FRONT TEST -- %s: %s' % (two_front['state'].upper(), two_front['reading']))
            if berri_internal['posture'] in ('with_state', 'leaning_state'):
                _wl = [w for w in _wl if not w.lower().startswith('speaker berri')]
                _wl.insert(0, ('Speaker Berri / Amal -- MOVED on the internal axis (backing the army, staying in '
                               'cabinet); still rejects the framework. Watch whether the internal break carries '
                               'over to disarmament, or Iran mends it.'))
            _wl.insert(0, 'Next step on the civil-peace ladder: ' + internal_scn['next_step_indicator'])
            _new_firm = [x for x in rhet_shift['shifts'] if x['new'] and x['firm']]
            if _new_firm:
                _ki.insert(0, 'RHETORIC SHIFT -- NEW: ' + '; '.join(
                    '%s (%d outlets): %s' % (x['label'], x['outlets'], x['why']) for x in _new_firm[:2]))
            if berri_succ['state'] in ('health_watch', 'unconfirmed_report', 'reported'):
                _ki.insert(0, 'BERRI SUCCESSION WATCH -- %s: %s' % (berri_succ['state'].replace('_', ' ').upper(),
                                                                    berri_succ['reading']))
            # v1.6.8 (Dec 28 2026): hidden explosives inside Lebanon (lebanon_weapons_watch.py).
            # It names who says what, and sets no level.
            _arms = scan_data.get('weapons_watch') or {}
            if _arms.get('on'):
                _ki.insert(0, 'WEAPONS WATCH -- %s' % _arms['line'])
                _wl.insert(0, _arms['watch'])
            # v1.7.1 (Dec 31 2026): an Israeli strike in north Lebanon (lebanon_north_watch.py). It sets no level.
            _north = scan_data.get('north_strike') or {}
            if _north.get('on'):
                _ki.insert(0, 'STRIKE IN THE NORTH -- %s' % ' '.join(x for x in (_north['act'], _north['detail'], _north['line']) if x))
                _wl.insert(0, _north['watch'])
            _l5 = scan_data.get('l5_rule') or {}
            if _l5.get('on'):
                _ki.insert(0, 'LEVEL 5 -- %s %s' % (_l5['reason'], _l5['comes_down']))
            elif _l5.get('waiting'):
                _ki.insert(0, 'LEVEL 5 WATCH -- %s' % _l5['waiting'])
            elif _l5.get('other_cause') or _l5.get('airport_note'):
                _air = _l5.get('other_cause') or _l5['airport_note']
                _ki.insert(0, '%s AIRPORT -- %s' % ('QLAYAAT' if _air.startswith('Qlayaat') else 'BEIRUT', _air))
            # v1.6.9 (Dec 28 2026): an attack on a senior official that is L4, or that waits for a second outlet.
            _off = _l5.get('official_line') or _l5.get('official_note')
            if _off and not (_l5.get('on') and _l5.get('event') == 'official_killed'):
                _ki.insert(0, 'ATTACKS ON OFFICIALS -- %s' % _off)
            if _l5.get('official_watch'):          # an attack on Hizballah's leader: what it can set off
                _wl.insert(0, _l5['official_watch'])
            so_what['key_indicators'] = _ki
            so_what['watch_list'] = _wl
            # v1.6.5 (Dec 6 2026): when the INTERNAL front drives the read, the
            # Situation and Assessment lead with it. Until now the headline said
            # "INTERNAL CRISIS" while the two paragraphs under it were the
            # framework narrative ("However: the Trilateral Framework...") -- a
            # reader saw the crisis named and then read about something else.
            _int_ctx = _internal_front_prose(scan_data, internal_scn, civil_war, two_front,
                                             berri_internal, rhet_shift)
            if _int_ctx:
                so_what['framework_situation'] = so_what.get('situation', '')
                so_what['framework_assessment'] = so_what.get('assessment', '')
                so_what['situation'] = _int_ctx['situation']
                so_what['assessment'] = _int_ctx['assessment']
                so_what['internal_front_driving'] = True
                so_what['unasked_question'] = _int_ctx['unasked_question']
            elif _north.get('on'):
                so_what['situation'] = ' '.join(x for x in (_north['situation'], so_what.get('situation')) if x)

        breached    = [r for r in red_lines if r['status'] == 'BREACHED']
        approaching = [r for r in red_lines if r['status'] == 'APPROACHING']
        active_gl   = [g for g in green_lines if g['status'] == 'ACTIVE']

        return {
            'so_what':             so_what,
            'red_lines': {
                'triggered':         red_lines,
                'breached_count':    len(breached),
                'approaching_count': len(approaching),
                'highest_severity':  max((r['severity'] for r in red_lines), default=0),
            },
            'green_lines': {
                'triggered':         green_lines,
                'active_count':      len(active_gl),
                'signaled_count':    len(green_lines) - len(active_gl),
                'diplomatic_score':  diplomatic['score'],
            },
            'diplomatic_track':    diplomatic,
            'framework_signals':   framework,
            'framework_implementation': framework_impl,
            'historical_matches':  historical,
            'civil_war_convergence': civil_war,
            'internal_scenario':   internal_scn,
            'two_front_test':      two_front,
            'berri_internal':      berri_internal,
            'berri_succession':    berri_succ,
            'rhetoric_shift':      rhet_shift,
            'interpreter_version': '1.7.1',
            'interpreted_at':      datetime.now(timezone.utc).isoformat(),
        }

    except Exception as e:
        print(f'[Lebanon Interpreter] Error: {str(e)[:120]}')
        return {
            'so_what':            {'scenario': 'Interpreter error', 'assessment': str(e)[:200]},
            'red_lines':          {'triggered': [], 'breached_count': 0, 'approaching_count': 0, 'highest_severity': 0},
            'green_lines':        {'triggered': [], 'active_count': 0, 'signaled_count': 0, 'diplomatic_score': 0},
            'diplomatic_track':   {'score': 0, 'scenario': 'Unknown', 'hezbollah_disrupting': False},
            'framework_signals':  {'framework_signed': True, 'framework_signed_date': '2026-06-26',
                                   'hezbollah_posture': 'reject', 'iran_posture': 'unclear',
                                   'berri_posture': 'reject', 'treasury_sticks': False,
                                   'acceptance_gate_open': False},
            'historical_matches': [],
            'framework_implementation': {'band': 'Stalled', 'band_color': '#94a3b8',
                                         'band_icon': '\u26aa', 'sovereignty_trajectory': '',
                                         'gate': 'closed', 'milestones_present': [],
                                         'milestone_count': 0, 'stall_signals': [],
                                         'answer': '', 'assessment': '', 'precedent': [],
                                         'disclaimer': '', 'coverage': ''},
            'civil_war_convergence': {'band': 'Latent', 'level': 0, 'active_layers': [],
                                      'amplifier_count': 0, 'answer': '', 'assessment': '',
                                      'precedent': [], 'disclaimer': '', 'coverage': ''},
            'interpreter_version': '1.5.0-error',
            'error':              str(e)[:200],
        }


# ============================================================
# CANONICAL SIGNAL EMITTER (v2.0)
# ============================================================
# Maps Lebanon's vectors -> canonical platform-wide signal categories
# consumed by me_regional_bluf.py and global_pressure_index.py.
#
# Categories used by Lebanon:
#   red_line_breached    (severity 3 red lines)
#   kinetic_pressure     (Hezbollah strikes/rockets at L4+)
#   theatre_high         (composite L4+ catch-all)
#   crosstheater_iran_lebanon  (Iran directing Hezbollah)
#   regime_fracture      (LAF enforcement gap, GOL paralysis)
#   silence_anomaly      (suspicious silence from key actor)
#   diplomatic_active    (ceasefire/negotiation track live)
#   red_line_breached    (Hezbollah disrupting diplomacy -- special flavor)
# ============================================================

LEBANON_FLAG = '\U0001f1f1\U0001f1e7'  # 🇱🇧

# Universal escalation labels (matches platform standard)
_LEB_ESC_LABELS = {
    0: 'Monitoring',
    1: 'Routine',
    2: 'Elevated Rhetoric',
    3: 'Heightened Posture',
    4: 'Active Signaling',
    5: 'Active Conflict',
}


def build_top_signals(scan_data):
    """
    Convert Lebanon scan_data into canonical top_signals[] for the regional BLUF
    and the Global Pressure Index. Schema:

        {
          'priority':   int 0-15 (higher == more urgent),
          'category':   str (canonical bucket),
          'theatre':    'lebanon',
          'level':      int 0-5,
          'icon':       str (emoji),
          'color':      str (hex),
          'short_text': str (<=80 char headline),
          'long_text':  str (<=200 char tooltip / detail),
        }

    Always returns a list (possibly empty). Sorted by priority desc.
    """
    signals = []

    interp        = scan_data.get('interpretation') or {}
    so_what       = interp.get('so_what') or {}
    rl_block      = interp.get('red_lines') or {}
    gl_block      = interp.get('green_lines') or {}
    dipl          = interp.get('diplomatic_track') or {}
    triggered_rls = rl_block.get('triggered') or []
    triggered_gls = gl_block.get('triggered') or []

    theatre_level   = int(scan_data.get('theatre_level', 0) or 0)
    theatre_score   = int(scan_data.get('rhetoric_score',
                          scan_data.get('theatre_score', 0)) or 0)
    rockets_level   = int(scan_data.get('rockets_level', 0) or 0)
    ground_ops_lvl  = int(scan_data.get('ground_ops_level', 0) or 0)

    # -- Turkey Levant-vector signal (Jun 11 2026): reads the Turkey
    # swing-state fingerprint. Reportable from the economic rung upward;
    # the security rung is the Libya-model tripwire.
    _tk_band  = str(scan_data.get('turkey_lebanon_vector', 'dormant'))
    _tk_stage = int(scan_data.get('turkey_lebanon_vector_stage', 0) or 0)
    if _tk_band in ('economic', 'security', 'kinetic_risk'):
        _tk_map = {'economic':    (8, 2, '💰'),
                   'security':    (11, 4, '⚔️'),
                   'kinetic_risk': (13, 5, '🚨')}
        _prio, _lvl, _icon = _tk_map[_tk_band]
        signals.append({
            'priority':   _prio,
            'category':   'crosstheater_turkey_lebanon',
            'theatre':    'lebanon',
            'level':      _lvl,
            'icon':       _icon,
            'color':      '#e11d48',
            'short_text': (f'🇱🇧 LEBANON: Turkey vector '
                           f'L{_tk_stage} ({_tk_band})'),
            'long_text':  (f'LEBANON: Turkey Levant-vector reads '
                           f'{_tk_band.replace("_", " ")} (stage L{_tk_stage}) on '
                           f'the documented playbook ladder. On the Libya-model '
                           f'precedent, security-cooperation class signals have '
                           f'historically preceded presence by invitation. '
                           f'Watch items: port concessions, defense MOU language, '
                           f'buffer-zone framing. Convergence read, not prediction.'),
        })
    crossborder_lvl = int(scan_data.get('crossborder_level', 0) or 0)
    ceasefire_lvl   = int(scan_data.get('ceasefire_level', 0) or 0)
    internal_fracture_lvl = int(scan_data.get('internal_fracture_level', 0) or 0)

    # ── Civil War Pressure convergence (Slice 2) -> BLUF / GPI ──
    cw = interp.get('civil_war_convergence') or {}
    if cw.get('band') in ('Elevated', 'Acute', 'Critical'):
        _cw_prio  = {'Elevated': 7, 'Acute': 10, 'Critical': 13}[cw['band']]
        _cw_color = {'Elevated': '#f59e0b', 'Acute': '#f97316', 'Critical': '#dc2626'}[cw['band']]
        signals.append({
            'priority':   _cw_prio,
            'category':   'civil_war_convergence',
            'theatre':    'lebanon',
            'level':      internal_fracture_lvl,
            'icon':       '🔥',
            'color':      _cw_color,
            'short_text': (f'🇱🇧 LEBANON: Civil-war pressure {cw["band"]} '
                           f'(internal fracture L{internal_fracture_lvl})'),
            'long_text':  ((cw.get('answer', '') + ' ' + cw.get('assessment', '') + ' '
                            + cw.get('disclaimer', '')).strip())[:480],
        })

    # ── v1.4.0: Two-front test + civil-peace track -> BLUF / GPI ──
    tf = interp.get('two_front_test') or {}
    if tf.get('state') in ('testing', 'contrary'):
        _alert = tf['state'] == 'contrary'
        signals.append({
            'priority':   14 if _alert else 9,
            'category':   'two_front_test',
            'theatre':    'lebanon',
            'level':      4 if _alert else 3,
            'icon':       '🚨' if _alert else '⚖️',
            'color':      '#dc2626' if _alert else '#f59e0b',
            'short_text': ('🇱🇧 LEBANON: Two-front test %s' % ('CONTRARY -- alert' if _alert else 'being tested')),
            'long_text':  (tf.get('reading', '') + ' ' + tf.get('disclaimer', ''))[:480],
        })
    isc = interp.get('internal_scenario') or {}
    if isc.get('band') and isc['band'] != 'Contained':
        signals.append({
            'priority':   {'Street pressure': 9, 'State paralysis': 11, 'Armed confrontation': 13}.get(isc['band'], 8),
            'category':   'internal_scenario',
            'theatre':    'lebanon',
            'level':      isc.get('level', 2) + 1,
            'icon':       '🏛️',
            'color':      isc.get('color', '#f59e0b'),
            'short_text': '🇱🇧 LEBANON: Civil peace -- %s' % isc['band'],
            'long_text':  ('%s %s Next step: %s' % (isc.get('detail', ''), isc.get('shia_modifier', ''),
                                                    isc.get('next_step_indicator', '')))[:480],
        })

    # ── v1.6.7: an event inside Lebanon that sets L5 leads the civil-peace line ──
    l5 = scan_data.get('l5_rule') or {}
    if l5.get('on'):
        signals = [x for x in signals if x['category'] != 'internal_scenario'] + [{
            'priority':   14,
            'category':   'internal_scenario',
            'theatre':    'lebanon',
            'level':      5,
            'icon':       '🏛️',
            'color':      '#dc2626',
            'short_text': '🇱🇧 LEBANON: %s' % (l5.get('short') or l5.get('reason', '').rstrip('.')),
            'long_text':  ('%s Reported by %s. %s' % (l5.get('reason', ''), ', '.join((l5.get('outlets') or [])[:3]),
                                                      l5.get('official_watch') or l5.get('comes_down', '')))[:480],
        }]

    # ── v1.6.0: Rhetoric shift -> BLUF (new AND firm only) ──
    rs = interp.get('rhetoric_shift') or {}
    for x in [y for y in (rs.get('shifts') or []) if y.get('new') and y.get('firm')][:1]:
        signals.append({
            'priority':   10,
            'category':   'rhetoric_shift',
            'theatre':    'lebanon',
            'level':      3,
            'icon':       '🗣️',
            'color':      '#a855f7',
            'short_text': '🇱🇧 LEBANON: Rhetoric shift -- %s' % x['label'],
            'long_text':  ('%s (%d outlets, first seen in the last 72h). %s' % (x['label'], x['outlets'], x['why']))[:480],
        })

    # ── v1.5.0: Berri Succession Watch -> BLUF / GPI (only when it moves) ──
    bs = interp.get('berri_succession') or {}
    if bs.get('state') in ('health_watch', 'unconfirmed_report', 'reported'):
        _p = {'health_watch': 9, 'unconfirmed_report': 11, 'reported': 14}[bs['state']]
        signals.append({
            'priority':   _p,
            'category':   'berri_succession',
            'theatre':    'lebanon',
            'level':      {'health_watch': 2, 'unconfirmed_report': 3, 'reported': 4}[bs['state']],
            'icon':       '🏛️',
            'color':      bs.get('color', '#f59e0b'),
            'short_text': '🇱🇧 LEBANON: Berri Succession Watch -- %s' % bs['state'].replace('_', ' '),
            'long_text':  ('%s %s' % (bs.get('reading', ''), bs.get('structural', '')))[:480],
        })

    # ── Framework Implementation (Slice 2/3) -> BLUF / GPI ──
    # A signed sovereignty framework is BLUF-worthy at every band. The detail
    # carries the spoke/wheel read: where Lebanon sits relative to the Iran axis.
    fi = interp.get('framework_implementation') or {}
    if fi.get('band'):
        _fi_prio = {'Stalled': 8, 'Contested': 9, 'Implementing': 11, 'Collapsing': 12}.get(fi['band'], 8)
        _fi_lvl  = {'Implementing': 1, 'Stalled': 2, 'Contested': 3, 'Collapsing': 4}.get(fi['band'], 2)
        _delink  = {
            'Implementing': 'Spoke read: Lebanon de-linking from the Iran axis as the state reclaims monopoly on force.',
            'Contested':    'Spoke read: Lebanon spoke wobbling -- de-linking contested, not yet real.',
            'Stalled':      'Spoke read: Lebanon remains an active Iran proxy; the framework is a latent off-ramp, not yet pulling the spoke loose.',
            'Collapsing':   'Spoke read: Lebanon firmly in the Iran axis; the framework is being hollowed out.',
        }.get(fi['band'], '')
        signals.append({
            'priority':   _fi_prio,
            'category':   'framework_implementation',
            'theatre':    'lebanon',
            'level':      _fi_lvl,
            'icon':       '\U0001f4dc',  # scroll
            'color':      fi.get('band_color', '#94a3b8'),
            'short_text': (f'{LEBANON_FLAG} LEBANON: Trilateral Framework signed -- '
                           f'implementation {fi["band"]}'),
            'long_text':  ((fi.get('answer', '') + ' ' + _delink + ' '
                            + fi.get('assessment', '') + ' '
                            + fi.get('disclaimer', '')).strip())[:480],
        })

    actors          = scan_data.get('actors') or {}
    silence_alerts  = scan_data.get('silence_anomalies') or []
    laf_gap         = bool(so_what.get('laf_enforcement_gap', False))
    iran_directing  = bool(so_what.get('iran_directing', False))
    hez_disrupting  = bool(dipl.get('hezbollah_disrupting',
                           so_what.get('hezbollah_disrupting', False)))

    # ── Color helpers ────────────────────────────────────────────────
    def lvl_color(lvl):
        return {0:'#6b7280', 1:'#16a34a', 2:'#facc15', 3:'#f59e0b',
                4:'#f97316', 5:'#dc2626'}.get(int(lvl), '#6b7280')

    # ── 1. Red lines BREACHED (severity 3) ───────────────────────────
    for rl in triggered_rls:
        if not isinstance(rl, dict):
            continue
        if rl.get('status') != 'BREACHED':
            continue
        sev   = int(rl.get('severity', 0) or 0)
        label = str(rl.get('label', 'Red line'))[:55]
        signals.append({
            'priority':   12 if sev >= 3 else 10,
            'category':   'red_line_breached',
            'theatre':    'lebanon',
            'level':      max(theatre_level, 4),
            'icon':       rl.get('icon', '🚨'),
            'color':      '#dc2626',
            'short_text': f'{LEBANON_FLAG} LEBANON: BREACH — {label}',
            'long_text':  (f'{LEBANON_FLAG} LEBANON red line breached: '
                           f'{rl.get("label", "")[:140]}'),
        })

    # ── 2. Hezbollah disrupting diplomacy (special breach flavor) ────
    if hez_disrupting and ceasefire_lvl >= 2:
        signals.append({
            'priority':   11,
            'category':   'red_line_breached',
            'theatre':    'lebanon',
            'level':      max(theatre_level, 4),
            'icon':       '🪓',
            'color':      '#dc2626',
            'short_text': (f'{LEBANON_FLAG} LEBANON: Hezbollah escalating to '
                           f'derail talks'),
            'long_text':  (f'{LEBANON_FLAG} LEBANON dual-track: Hezbollah escalating '
                           f'kinetics specifically while diplomatic channel L'
                           f'{ceasefire_lvl} active. Spoiler dynamic.'),
        })

    # ── 3. Kinetic pressure — Hezbollah strikes / rockets L4+ ────────
    kinetic_lvl = max(rockets_level, ground_ops_lvl, crossborder_lvl)
    if kinetic_lvl >= 4:
        # Identify the most active vector
        if rockets_level >= max(ground_ops_lvl, crossborder_lvl):
            vec_name = 'rocket fire'
        elif ground_ops_lvl >= crossborder_lvl:
            vec_name = 'ground operations'
        else:
            vec_name = 'cross-border activity'
        israel_only = vec_name == 'rocket fire' and _southern_front(scan_data)['israel_only']
        signals.append({
            'priority':   9 + kinetic_lvl,   # L4=13, L5=14
            'category':   'kinetic_pressure',
            'theatre':    'lebanon',
            'level':      kinetic_lvl,
            'icon':       '🚀' if rockets_level == kinetic_lvl else '⚔️',
            'color':      lvl_color(kinetic_lvl),
            'short_text': (f'{LEBANON_FLAG} LEBANON: Israeli strikes L{kinetic_lvl}' if israel_only else
                           f'{LEBANON_FLAG} LEBANON: Active {vec_name} '
                           f'L{kinetic_lvl}'),
            'long_text':  (f'{LEBANON_FLAG} LEBANON kinetic vector at L{kinetic_lvl} '
                           f'({_LEB_ESC_LABELS.get(kinetic_lvl, "")}). '
                           + ((str((scan_data.get('level_act') or {}).get('say') or '') or 'Israel struck targets in Lebanon this week.') + ' '
                              if israel_only else '') +
                           f'Strikes and rockets L{rockets_level}, ground L{ground_ops_lvl}, '
                           f'cross-border L{crossborder_lvl}.'),
        })

    # ── 4. Cross-theater: Iran directing Hezbollah ───────────────────
    if iran_directing:
        iran_actor = actors.get('iran_lebanon') or {}
        iran_lvl   = int(iran_actor.get('escalation_level',
                          iran_actor.get('max_escalation_level', 0)) or 0)
        signals.append({
            'priority':   10,
            'category':   'crosstheater_iran_lebanon',
            'theatre':    'lebanon',
            'level':      max(iran_lvl, 3),
            'icon':       '🕌',
            'color':      '#7c3aed',
            'short_text': (f'{LEBANON_FLAG} LEBANON: Iran directing Hezbollah '
                           f'reactivation'),
            'long_text':  (f'{LEBANON_FLAG} LEBANON Iran-Hezbollah axis active — '
                           f'IRGC direction signals detected. Hezbollah operating '
                           f'in service of axis, not Lebanese national interest.'),
        })

    # ── 5. Theatre composite high (catch-all) ────────────────────────
    if theatre_level >= 4 or theatre_score >= 70:
        signals.append({
            'priority':   9,
            'category':   'theatre_high',
            'theatre':    'lebanon',
            'level':      theatre_level,
            'icon':       '🔴' if theatre_level >= 4 else '🟠',
            'color':      lvl_color(theatre_level),
            'short_text': (f'{LEBANON_FLAG} LEBANON L{theatre_level} — '
                           f'{_LEB_ESC_LABELS.get(theatre_level, "")}'),
            'long_text':  (f'{LEBANON_FLAG} LEBANON at L{theatre_level} '
                           f'{_LEB_ESC_LABELS.get(theatre_level, "")}.'),
        })

    # ── 6. Regime fracture: LAF enforcement gap ──────────────────────
    if laf_gap:
        signals.append({
            'priority':   9,
            'category':   'regime_fracture',
            'theatre':    'lebanon',
            'level':      max(theatre_level - 1, 3),
            'icon':       '🪖',
            'color':      '#f97316',
            'short_text': (f'{LEBANON_FLAG} LEBANON: LAF (Lebanese Armed Forces) '
                           f'enforcement gap'),
            'long_text':  (f'{LEBANON_FLAG} LEBANON LAF cannot/will not enforce '
                           f'1701 disarmament. Deployment without enforcement -- '
                           f'Israel will not pull back without LAF teeth.'),
        })

    # ── 7. Silence anomalies (suspicious quiet from key actor) ───────
    for sa in silence_alerts[:2]:  # cap at 2 to avoid flooding
        if not isinstance(sa, dict):
            continue
        actor_id   = sa.get('actor_id', 'actor')
        actor_name = sa.get('actor_name', actor_id)
        signals.append({
            'priority':   9,
            'category':   'silence_anomaly',
            'theatre':    'lebanon',
            'level':      3,
            'icon':       '🔇',
            'color':      '#f59e0b',
            'short_text': (f'{LEBANON_FLAG} LEBANON: Silence anomaly — '
                           f'{actor_name[:35]}'),
            'long_text':  (f'{LEBANON_FLAG} LEBANON unusual silence from '
                           f'{actor_name}. Could indicate operational planning, '
                           f'internal crisis, or message coordination.'),
        })

    # ── 8. Diplomatic active (ceasefire / negotiation track) ─────────
    if ceasefire_lvl >= 2:
        dipl_score = int(dipl.get('score', 0) or 0)
        dipl_scen  = str(so_what.get('diplomatic_scenario', dipl.get('scenario', ''))
                         or '')[:60]
        # Higher priority when score is climbing — this is a real off-ramp
        prio = 6 + min(ceasefire_lvl, 3)   # L2=8, L3=9, L4=9, L5=9
        signals.append({
            'priority':   prio,
            'category':   'diplomatic_active',
            'theatre':    'lebanon',
            'level':      ceasefire_lvl,
            'icon':       '🕊️',
            'color':      '#10b981',
            'short_text': (f'{LEBANON_FLAG} LEBANON: Diplomatic track L'
                           f'{ceasefire_lvl}'),
            'long_text':  (f'{LEBANON_FLAG} LEBANON diplomatic momentum '
                           f'L{ceasefire_lvl} -- {dipl_scen or "negotiation channel active"}.'),
        })

    # ── Sort and return ──────────────────────────────────────────────
    signals.sort(key=lambda s: s.get('priority', 0), reverse=True)
    return signals


# ============================================================
# STANDALONE TEST
# ============================================================
if __name__ == '__main__':
    # Test with April 2026 dual-track scenario
    test_data = {
        'rhetoric_score':    76,
        'ground_ops_level':  1,
        'rockets_level':     5,
        'ceasefire_level':   3,
        'crossborder_level': 1,
        'delta': {'direction': 'stable', 'score_change': 2},
        'actors': {
            'hezbollah_political': {'escalation_level': 5, 'statement_count': 88, 'top_articles': [
                {'title': 'أول اتصال لبناني إسرائيلي يمهد لإطلاق المفاوضات حزب الله يلعب بنار الشارع عبر تحركات استفزازية', 'published': ''},
                {'title': 'Hezbollah fires rockets at Kiryat Shmona as Lebanon Israel talks announced', 'published': ''},
            ]},
            'hezbollah_military': {'escalation_level': 5, 'statement_count': 131, 'top_articles': [
                {'title': 'Islamic Resistance fires rocket barrage at Kiryat Shmona settlement statement 58', 'published': ''},
                {'title': 'Hezbollah drones target Israeli barracks in northern Israel', 'published': ''},
            ]},
            'iran_lebanon': {'escalation_level': 1, 'statement_count': 1, 'top_articles': []},
            'israel_lebanon': {'escalation_level': 1, 'statement_count': 18, 'top_articles': [
                {'title': 'Netanyahu authorizes direct talks with Lebanon at State Department', 'published': ''},
            ]},
            'lebanese_government': {'escalation_level': 1, 'statement_count': 299, 'top_articles': [
                {'title': 'اول اتصال لبناني إسرائيلي يمهد لإطلاق المفاوضات direct talks state department', 'published': ''},
                {'title': 'وقف النار في لبنان مفتاح المحادثات مع إسرائيل هل يبدأ التفاوض', 'published': ''},
                {'title': 'Hamadeh Leiter phone call paves way for Washington talks', 'published': ''},
            ]},
            'unifil': {'escalation_level': 1, 'statement_count': 1, 'top_articles': []},
            'france': {'escalation_level': 0, 'statement_count': 0, 'top_articles': []},
            'cyprus': {'escalation_level': 0, 'statement_count': 0, 'top_articles': []},
            'syria_border': {'escalation_level': 0, 'statement_count': 0, 'top_articles': []},
        },
    }

    result = interpret_signals(test_data)

    print('\n' + '='*70)
    print('MILITARY SCENARIO:', result['so_what']['scenario'])
    print('DIPLOMATIC SCENARIO:', result['so_what'].get('diplomatic_scenario', 'None'))
    print(f'DIPLOMATIC SCORE: {result["so_what"].get("diplomatic_score", 0)}/100')
    print(f'HEZBOLLAH DISRUPTING DIPLOMACY: {result["so_what"].get("hezbollah_disrupting", False)}')
    print('LAF ENFORCEMENT GAP:', result['so_what'].get('laf_enforcement_gap'))
    print('IRAN DIRECTING:', result['so_what'].get('iran_directing'))
    print('='*70)
    print('\nSITUATION:')
    print(result['so_what']['situation'][:600])
    print('\nKEY INDICATORS:')
    for ind in result['so_what']['key_indicators']:
        print(f'  -- {ind[:120]}')
    print('\nWATCH LIST:')
    for item in result['so_what']['watch_list']:
        print(f'  -> {item[:100]}')
    print('\nRED LINES:')
    for rl in result['red_lines']['triggered']:
        print(f'  {rl["icon"]} [{rl["status"]}] {rl["label"]} (Sev {rl["severity"]})')
    print('\nGREEN LINES:')
    for gl in result['green_lines']['triggered']:
        print(f'  {gl["icon"]} [{gl["status"]}] {gl["label"]} (Momentum {gl["momentum"]})')
    print('\nHISTORICAL MATCHES:')
    for hm in result['historical_matches']:
        print(f'  {hm["similarity"]}% -- {hm["label"]} | Confidence: {hm["confidence"]}')
    print(f'\nDIPLOMATIC TRACK: score={result["diplomatic_track"]["score"]}, '
          f'active={result["diplomatic_track"]["active_count"]}, '
          f'disrupting={result["diplomatic_track"]["hezbollah_disrupting"]}')

"""
syria_signal_interpreter.py
Asifah Analytics -- ME Backend Module
v1.2.0

v1.2.0 (Dec 26 2026): six flashpoints (syria_flashpoints.py) feed the red lines. A red
line needs a headline that names the event: one outlet shows it as approaching, two
outlets breach it. Loose words ("federal", "collapse", "appointed") and counts of mentions
no longer light a line. New line: Syrian forces and Hizballah on the Lebanon border. The
page says that a quiet week is not a low risk.

v1.1.0 (Dec 26 2026): the Turkish-offensive red line needs a Turkish offensive in the
headline, from two outlets. One word ("operation") no longer makes an offensive, and
named past campaigns (Euphrates Shield, Peace Spring) are no longer read as new ones.
Old stories that Google News re-dates are left out (redated.py).

Signal interpretation engine for the Syria Rhetoric Tracker.

Syria's analytical frame is fundamentally different from Lebanon/Yemen/Iran.
Syria post-Assad is NOT an active conflict theatre -- it is a
TRANSITION STABILITY tracker. The key questions are:

  1. Is HTS consolidating legitimate governance or fragmenting?
  2. Is Turkey making territorial moves (SDF/Kurdish question)?
  3. Is Israel striking to prevent Iranian re-entry?
  4. Is ISIS exploiting the governance vacuum?
  5. Are the Druze (Suwayda) moving toward autonomy/independence?
  6. Will Syria normalize with Israel? (Abraham Accords angle)
  7. Is there a Kurdish political settlement or partition dynamic?

A QUIET WEEK IS NOT A LOW RISK. A low level means that this week's headlines
carry no confirmed event. Six flashpoints stay open under it, and each one can
start a wider conflict (syria_flashpoints.py).

Key contextual factors:
  - HTS (Hayat Tahrir al-Sham) controls Damascus post-Assad Dec 2024
  - Ahmad al-Sharaa (Abu Mohammad al-Jolani) is interim leader
  - Israel has struck Syria 400+ times since Assad fell
  - The SDF dissolved in Aug 2026; its fighters are joining the state, unfinished
  - Druze in Suwayda historically sought autonomy
  - US sanctions partially lifted -- economic normalization signals
  - Iran's forces left Syria in Dec 2024; smuggling toward Lebanon goes on (seizures Nov 2026)
  - Russia base status uncertain (Tartus/Hmeimim)

Author: RCGG / Asifah Analytics
"""

from datetime import datetime, timezone

try:
    import evidence_rules as _ER
except Exception:                       # the red line then reads nothing, never a false breach
    _ER = None
try:
    from redated import is_redated as _is_redated
except Exception:
    def _is_redated(_a):
        return False

try:
    import syria_flashpoints as _FP
except Exception as _fp_err:            # no flashpoints: the red lines below read nothing, never a false breach
    _FP = None
    print('[Syria Interpreter] flashpoints not available: %s' % str(_fp_err)[:80])

INTERPRETER_VERSION = '1.2.0'

# Dec 26 2026 ruling: an offensive is a Turkish offensive named in a headline, from two
# outlets. "Operation" alone also means police, de-mining and anti-ISIS raids, and
# Euphrates Shield / Peace Spring are the names of past campaigns.
TURKEY_OFFENSIVE_PHRASES = [
    'turkish offensive', 'turkish ground offensive', 'turkish military offensive',
    'turkish military operation', 'turkish ground operation', 'turkish cross-border operation',
    'turkey launches offensive', 'turkey launches operation', 'turkey launches military operation',
    'turkey launches ground operation', 'turkey begins offensive', 'turkey begins operation',
    'ankara launches offensive', 'ankara launches operation', 'new turkish operation',
    'turkey attacks sdf', 'turkish forces advance', 'turkish troops advance',
    'turkish troops enter', 'turkish forces enter',
    'هجوم تركي', 'عملية عسكرية تركية', 'توغل تركي',
]
BREACH_OUTLETS = 2


def turkey_offensive_outlets(actors):
    """{outlet: headline} for this week's headlines that name a Turkish offensive.
    Re-dated old stories are left out. Reads the Turkey and SNA actors' articles."""
    out = {}
    if _ER is None:
        return out
    for aid in ('turkey', 'sna'):
        for art in (actors.get(aid, {}) or {}).get('top_articles', []) or []:
            if _is_redated(art):
                continue
            head = _ER.headline_of(art).lower()
            if any(_ER.phrase_in(p, head) for p in TURKEY_OFFENSIVE_PHRASES):
                out.setdefault(_ER.outlet_of(art), _ER.headline_of(art)[:120])
    return out


# ============================================================
# RED LINE DEFINITIONS
# Syria frame: transition stability, not active conflict
# ============================================================
RED_LINES = [
    # ── Category A: HTS/Governance collapse ──────────────────
    {
        'id':       'hts_governance_collapse',
        'label':    'HTS Governance Collapse / Fragmentation',
        'detail':   'HTS loses control of Damascus or major cities -- transition collapses into factional war',
        'severity': 3,
        'color':    '#dc2626',
        'icon':     '🏛️',
        'category': 'governance_trigger',
        'source':   'ISW; Carnegie Endowment Syria analysis -- governance vacuum historically triggers ISIS resurgence',
    },
    {
        'id':       'isis_major_resurgence',
        'label':    'ISIS Major Resurgence / Territory Seizure',
        'detail':   'ISIS seizes significant territory or conducts mass casualty attack in major city',
        'severity': 3,
        'color':    '#dc2626',
        'icon':     '☠️',
        'category': 'isis_trigger',
        'source':   'CENTCOM; ISW -- ISIS exploits governance vacuums; Deir ez-Zor and desert routes are key watch zones',
    },
    # ── Category B: Turkish/Kurdish escalation ────────────────
    {
        'id':       'turkish_major_offensive',
        'label':    'New Turkish Offensive in Northern Syria',
        'detail':   'Turkey starts a new ground offensive in northern Syria',
        'severity': 3,
        'color':    '#dc2626',
        'icon':     '🇹🇷',
        'category': 'turkey_trigger',
        'source':   'Why it matters: the Kurdish areas would be the target, and the deal to join the Syrian army would probably fail',
    },
    {
        'id':       'kurdish_partition_declaration',
        'label':    'Kurdish Deal With Damascus Breaks',
        'detail':   'Government and Kurdish forces fight again, or Kurdish leaders leave the deal or declare autonomy',
        'severity': 2,
        'color':    '#f97316',
        'icon':     '🗺️',
        'category': 'kurdish_trigger',
        'source':   'Why it matters: Turkey could use it as a reason to attack, and ISIS gains when the forces that hunt it fight each other',
    },
    # ── Category C: Israeli strikes ───────────────────────────
    {
        'id':       'israel_escalation_beyond_strikes',
        'label':    'Israel Strikes the Syrian State or Pushes Deeper',
        'detail':   'Israel strikes the Syrian army or Damascus, or its troops push past the southern border area',
        'severity': 2,
        'color':    '#f97316',
        'icon':     '🔷',
        'category': 'israel_trigger',
        'source':   'Why it matters: it can end the security talks, bring Israel and Turkey closer to a clash, and put pressure on Lebanon from the east',
    },
    {
        'id':       'iran_reentry_syria',
        'label':    'Iranian Forces / Proxies Re-Enter Syria',
        'detail':   'Confirmed IRGC or Iran-backed forces re-establish presence in Syria',
        'severity': 3,
        'color':    '#dc2626',
        'icon':     '🕌',
        'category': 'iran_trigger',
        'source':   'Israel red line -- Iran expulsion from Syria is core Israeli strategic achievement post-Assad',
    },
    # ── Category D: Druze / minority signals ─────────────────
    {
        'id':       'druze_armed_uprising',
        'label':    'Battle for Suwayda',
        'detail':   'Government and Druze forces start a real battle, or government troops enter Suwayda city',
        'severity': 2,
        'color':    '#f97316',
        'icon':     '🏔️',
        'category': 'druze_trigger',
        'source':   'Why it matters: Israel says that it protects the Druze, and it struck Damascus over Suwayda in July 2025',
    },
    # ── Category E: Normalization signals (positive) ─────────
    {
        'id':       'syria_israel_normalization',
        'label':    'Syria-Israel Normalization Signal',
        'detail':   'HTS/Syrian government signals willingness to normalize with Israel -- Abraham Accords precedent',
        'severity': 1,
        'color':    '#3b82f6',
        'icon':     '🤝',
        'category': 'normalization_signal',
        'source':   'Diplomatic analysis -- al-Sharaa has signaled pragmatism; normalization would be transformative for region',
    },
    {
        'id':       'us_sanctions_lift',
        'label':    'US Full Sanctions Lift / Economic Normalization',
        'detail':   'US lifts Caesar Act sanctions -- enables economic reconstruction and HTS legitimization',
        'severity': 1,
        'color':    '#10b981',
        'icon':     '💰',
        'category': 'normalization_signal',
        'source':   'Economic analysis -- sanctions are primary obstacle to Syrian reconstruction and HTS governance legitimacy',
    },
    {
        'id':       'hts_governance_consolidation',
        'label':    'HTS Governance Consolidation Signal',
        'detail':   'HTS demonstrates effective governance -- elections, constitution, minority protections',
        'severity': 1,
        'color':    '#10b981',
        'icon':     '✅',
        'category': 'deescalation_signal',
        'source':   'Transition analysis -- governance consolidation is the key variable for Syria long-term stability',
    },
    # -- Category F: Transition legitimacy / regional pressure -----
    {
        'id':       'foreign_fighter_integration',
        'label':    'Foreign Fighters Formalized into Syrian Military',
        'detail':   'Foreign jihadist factions folded into the new defense ministry -- institutionalizes an ex-AQ-rooted force as the state army',
        'severity': 2,
        'color':    '#f97316',
        'icon':     '🎖️',
        'category': 'legitimacy_trigger',
        'source':   'Transition analysis -- HTS core emerged from the al-Qaeda Syrian affiliate; foreign-fighter integration is the central Western-recognition and sanctions-relief question',
    },
    {
        'id':       'syria_lebanon_pressure',
        'label':    'Syria Pressed Toward Lebanon / Hezbollah Disarmament Role',
        'detail':   'US pressure for Syria to assist Hezbollah disarmament or assert a Lebanon role -- opposed by both Beirut and Jerusalem',
        'severity': 2,
        'color':    '#f97316',
        'icon':     '🇱🇧',
        'category': 'regional_pressure_trigger',
        'source':   'Regional analysis -- historically precedes Syrian-Lebanese friction; Lebanon and Israel both oppose a Syrian security role in Lebanon',
    },
    {
        'id':       'syria_lebanon_border',
        'label':    'Syrian Forces and Hizballah Fight on the Lebanon Border',
        'detail':   'Syrian forces and Hizballah fight on the border, or Syrian troops enter Lebanon',
        'severity': 2,
        'color':    '#f97316',
        'icon':     '🇱🇧',
        'category': 'border_trigger',
        'source':   'Why it matters: Syrian forces are there to stop weapons for Hizballah. A fight would pull in the Lebanese army, and Israel strikes this border when it sees weapons move',
    },
]


# ============================================================
# HISTORICAL PRECEDENT LIBRARY
# ============================================================
HISTORICAL_PRECEDENTS = [
    {
        'id':          'isis_2014_emergence',
        'label':       'ISIS Territorial Emergence (2013-2014)',
        'description': 'ISIS exploited Syrian civil war governance vacuum to seize Raqqa and vast territory',
        'source':      'ISW; RAND Corporation; UN Security Council reports',
        'signals': {
            'governance_fragmented': True,
            'isis_level_min':        2,
            'us_engagement':         False,
        },
        'outcome':      'ISIS controlled 8M people across Syria/Iraq. Required 5-year military campaign to defeat. 100,000+ killed.',
        'window_hours': 720,
        'confidence':   'High',
    },
    {
        'id':          'assad_fall_dec_2024',
        'label':       'Assad Regime Collapse (December 2024)',
        'description': 'HTS-led offensive captured Damascus in 11 days -- 54-year Assad dynasty ended',
        'source':      'ISW; BBC; AP reporting December 2024',
        'signals': {
            'hts_offensive':         True,
            'governance_fragmented': True,
            'iran_present':          False,
            'russia_supporting':     False,
        },
        'outcome':      'HTS controls Damascus. Al-Sharaa interim leader. Iran expelled. Russia bases uncertain. Israel struck 400+ targets.',
        'window_hours': 0,
        'confidence':   'High',
    },
    {
        'id':          'israel_post_assad_strikes',
        'label':       'Israeli Systematic Strikes Post-Assad (Dec 2024-present)',
        'description': 'IDF struck Syrian military infrastructure to prevent weapons falling to hostile actors',
        'source':      'IDF statements; ISW; INSS analysis 2024-2025',
        'signals': {
            'israel_strike_level_min': 2,
            'iran_present':            False,
            'hts_governing':           True,
        },
        'outcome':      'Israel destroyed 80% of Syrian military assets. No HTS retaliation. De facto security understanding emerging.',
        'window_hours': 0,
        'confidence':   'High',
    },
    {
        'id':          'turkish_operation_euphrates',
        'label':       'Turkish Military Operations vs SDF (2016-present)',
        'description': 'Repeated Turkish operations against SDF/YPG in northern Syria',
        'source':      'RAND; ISW; Carnegie -- Turkey views SDF as PKK extension',
        'signals': {
            'turkey_level_min':  2,
            'sdf_territory':     True,
            'us_pressure_low':   True,
        },
        'outcome':      'Turkey seized Afrin (2018), northeast corridor (2019). SDF degraded but survives with US protection.',
        'window_hours': 168,
        'confidence':   'High',
    },
    {
        'id':          'druze_suwayda_protests',
        'label':       'Druze Suwayda Protests / Autonomy Signals (2023)',
        'description': 'Druze in Suwayda held sustained protests against Assad, signaling autonomy desire',
        'source':      'Chatham House; Syria Justice and Accountability Centre',
        'signals': {
            'druze_signals':         True,
            'governance_fragmented': True,
        },
        'outcome':      'Protests sustained for months. Druze maintained self-governance. No armed conflict. Autonomy question unresolved.',
        'window_hours': 336,
        'confidence':   'Medium',
    },
]


# ============================================================
# SCORING FUNCTIONS
# ============================================================

def _score_red_lines(scan_data):
    """Evaluate Syria signal state against red lines."""
    actors = scan_data.get('actors', {})

    turkey_level = actors.get('turkey', {}).get('escalation_level', 0)
    sdf_level    = actors.get('sdf',    {}).get('escalation_level', 0)

    def _scan(actor_ids, keywords):
        for aid in actor_ids:
            for art in actors.get(aid, {}).get('top_articles', []):
                title = art.get('title', '').lower()
                if any(kw in title for kw in keywords):
                    return True
        return False

    # v1.2.0: every line below reads {outlet: headline}, from headlines that name the event.
    flash = scan_data.get('flashpoints') or {}
    _other = flash.get('other') or {}

    def _flash(fid):
        return _FP.line(flash, fid) if _FP is not None else {}

    def _by(rid):
        got = _other.get(rid) or {}
        return got, len(got) >= BREACH_OUTLETS

    def _says(got, what):
        head = next(iter(got.values()))
        return (f'{len(got)} outlets report {what}: "{head}"' if len(got) >= BREACH_OUTLETS else
                f'one outlet reports {what}, not yet confirmed: "{head}"')

    gov_by, gov_collapse = _by('hts_governance_collapse')
    iran_by, iran_reentry = _by('iran_reentry_syria')
    ff_by, ff_formalized = _by('foreign_fighter_integration')
    leb_role_by, _ = _by('syria_lebanon_pressure')
    # v1.1.0: headline phrases only, two outlets to breach (see TURKEY_OFFENSIVE_PHRASES).
    turkey_offensive_by = turkey_offensive_outlets(actors)
    turkey_offensive = (len(turkey_offensive_by) >= BREACH_OUTLETS
                        or _flash('turkey').get('status') == 'breached')
    normalization = _scan(['israel', 'us_envoy', 'hts'], [
        'normalize', 'normalization', 'peace deal', 'recognition israel',
        'abraham accords', 'syria israel talks', 'diplomatic relations',
        'partnership with syria', 'unprecedented partnership', 'syria against hezbollah',
        'israel syria cooperation', 'security cooperation syria', 'syria israel deal',
    ])
    sanctions_lift = _scan(['us_envoy', 'hts'], [
        'sanctions lifted', 'caesar act', 'sanctions relief',
        'economic normalization', 'remove sanctions', 'waive sanctions'
    ])
    hts_consolidating = _scan(['hts'], [
        'constitution', 'elections', 'minority protection',
        'reconciliation', 'governance', 'institution', 'legitimacy'
    ])
    triggered = []

    # ── HTS governance collapse ──
    if gov_by:
        triggered.append({
            **next(r for r in RED_LINES if r['id'] == 'hts_governance_collapse'),
            'status':  'BREACHED' if gov_collapse else 'APPROACHING',
            'trigger': _says(gov_by, 'that the government is losing power'),
            'outlets': sorted(gov_by),
        })

    # ── The flashpoints: Suwayda, Israel, ISIS, the Kurds, the Lebanon border ──
    # `observed` is what WAS SEEN; `label` stays the watch definition. Category 1 of
    # build_top_signals publishes `observed`, so breach words appear only after a breach.
    for _fid, _rid, _seen in (
            ('isis', 'isis_major_resurgence', 'ISIS takes ground, frees prisoners or kills five or more'),
            ('israel', 'israel_escalation_beyond_strikes', 'Israel strikes the Syrian state or pushes deeper'),
            ('suwayda', 'druze_armed_uprising', 'Battle in Suwayda'),
            ('kurds', 'kurdish_partition_declaration', 'Kurdish deal with Damascus breaks'),
            ('lebanon_border', 'syria_lebanon_border', 'Syrian forces fight on the Lebanon border')):
        _f = _flash(_fid)
        if _f.get('status') not in ('reported', 'active', 'breached'):
            continue
        _h = (_f.get('headlines') or [{}])[0]
        _quote = f' "{_h.get("title", "")}" ({_h.get("outlet", "")}).' if _h.get('title') else ''
        _crossed = _f['status'] == 'breached'
        _line = {
            **next(r for r in RED_LINES if r['id'] == _rid),
            'status':  'BREACHED' if _crossed else 'APPROACHING',
            'trigger': _f.get('this_week', '') + _quote + ('' if _crossed else f' The line is crossed when: {_f.get("spark", "")}'),
        }
        if _crossed:
            _line['observed'] = _seen
        triggered.append(_line)

    # ── Turkish offensive ──
    _tf = _flash('turkey')
    if (turkey_offensive or turkey_offensive_by or (turkey_level >= 3 and sdf_level >= 2)
            or _tf.get('status') in ('reported', 'active', 'breached')):
        if _tf.get('status') in ('reported', 'active', 'breached') and len(turkey_offensive_by) < BREACH_OUTLETS:
            _th = (_tf.get('headlines') or [{}])[0]
            _why = f'{_tf.get("this_week", "")} "{_th.get("title", "")}" ({_th.get("outlet", "")}).'
        elif turkey_offensive:
            _why = (f'{len(turkey_offensive_by)} outlets report a Turkish offensive: '
                    f'"{next(iter(turkey_offensive_by.values()))}"')
        elif turkey_offensive_by:
            _why = (f'one outlet reports a Turkish offensive, not yet corroborated: '
                    f'"{next(iter(turkey_offensive_by.values()))}"')
        else:
            _why = f'Turkey L{turkey_level}, SDF L{sdf_level} -- tension on the contact lines, no offensive reported'
        triggered.append({
            **next(r for r in RED_LINES if r['id'] == 'turkish_major_offensive'),
            'status':  'BREACHED' if turkey_offensive else 'APPROACHING',
            'trigger': _why,
            'outlets': sorted(turkey_offensive_by),
        })

    # ── Iran re-entry ──
    if iran_by:
        triggered.append({
            **next(r for r in RED_LINES if r['id'] == 'iran_reentry_syria'),
            'status':  'BREACHED' if iran_reentry else 'APPROACHING',
            'trigger': _says(iran_by, 'Iranian or Iran-backed forces moving into Syria'),
            'outlets': sorted(iran_by),
        })

    # ── Foreign-fighter / ex-AQ integration ──
    if ff_by:
        triggered.append({
            **next(r for r in RED_LINES if r['id'] == 'foreign_fighter_integration'),
            'status':  'BREACHED' if ff_formalized else 'APPROACHING',
            'trigger': _says(ff_by, 'foreign fighters in the new army'),
            'outlets': sorted(ff_by),
        })

    # ── Syria-into-Lebanon / Hezbollah disarmament ──
    if leb_role_by:
        triggered.append({
            **next(r for r in RED_LINES if r['id'] == 'syria_lebanon_pressure'),
            'status':  'APPROACHING',      # pressure is words: only the border line can be breached
            'trigger': _says(leb_role_by, 'a Syrian role in Lebanon or in disarming Hizballah'),
            'outlets': sorted(leb_role_by),
        })

    # ── Normalization signal (blue -- informational) ──
    if normalization:
        triggered.append({
            **next(r for r in RED_LINES if r['id'] == 'syria_israel_normalization'),
            'status':  'APPROACHING',
            'trigger': 'Syria-Israel normalization language detected -- diplomatic track signal',
        })

    # ── Sanctions lift (green) ──
    if sanctions_lift:
        triggered.append({
            **next(r for r in RED_LINES if r['id'] == 'us_sanctions_lift'),
            'status':  'APPROACHING',
            'trigger': 'US sanctions relief language -- Caesar Act / economic normalization signal',
        })

    # ── HTS consolidation (green) ──
    if hts_consolidating:
        triggered.append({
            **next(r for r in RED_LINES if r['id'] == 'hts_governance_consolidation'),
            'status':  'APPROACHING',
            'trigger': 'HTS governance consolidation signals -- constitution/elections/minority language',
        })

    triggered.sort(key=lambda x: (
        0 if x['status'] == 'BREACHED' else 1,
        -x['severity'],
        0 if x['category'] not in ('normalization_signal', 'deescalation_signal') else 1
    ))
    return triggered


def _match_historical(scan_data):
    """Match Syria signal state against historical precedents."""
    actors = scan_data.get('actors', {})

    isis_vec     = scan_data.get('isis_level',            0)
    factional    = scan_data.get('factional_level',       0)
    israel_vec   = scan_data.get('israeli_strike_level',  0)
    turkey_level = actors.get('turkey', {}).get('escalation_level', 0)
    sdf_level    = actors.get('sdf',    {}).get('escalation_level', 0)
    iran_level   = actors.get('iran_proxies', {}).get('escalation_level', 0)
    # the news names the Druze every week: only an event in Suwayda makes a match
    druze        = len(scan_data.get('druze_signals', [])) if any(
        l.get('id') == 'suwayda' and l.get('status') in ('reported', 'active', 'breached')
        for l in (scan_data.get('flashpoints') or {}).get('lines') or []) else 0
    hts_level    = actors.get('hts', {}).get('escalation_level', 0)

    gov_fragmented = factional >= 2      # v1.2.0: a quiet government is not a broken one
    hts_governing  = hts_level >= 1
    iran_present   = iran_level >= 2
    us_engaged     = actors.get('us_envoy', {}).get('statement_count', 0) >= 3

    matches = []

    for precedent in HISTORICAL_PRECEDENTS:
        sigs = precedent['signals']
        score = 0
        max_score = 0
        matched = []
        missed = []

        def check(condition, label, weight=1):
            nonlocal score, max_score
            max_score += weight
            if condition:
                score += weight
                matched.append(label)
            else:
                missed.append(label)

        if 'governance_fragmented' in sigs:
            check(gov_fragmented == sigs['governance_fragmented'],
                  f'Governance fragmented: {gov_fragmented}', weight=2)
        if 'isis_level_min' in sigs:
            check(isis_vec >= sigs['isis_level_min'],
                  f'ISIS L{isis_vec} >= L{sigs["isis_level_min"]}', weight=3)
        if 'us_engagement' in sigs:
            check(us_engaged == sigs['us_engagement'],
                  f'US engagement: {us_engaged}', weight=1)
        if 'hts_governing' in sigs:
            check(hts_governing == sigs['hts_governing'],
                  f'HTS governing: {hts_governing}', weight=2)
        if 'iran_present' in sigs:
            check(iran_present == sigs['iran_present'],
                  f'Iran present: {iran_present}', weight=2)
        if 'israel_strike_level_min' in sigs:
            check(israel_vec >= sigs['israel_strike_level_min'],
                  f'IDF strikes L{israel_vec}', weight=2)
        if 'turkey_level_min' in sigs:
            check(turkey_level >= sigs['turkey_level_min'],
                  f'Turkey L{turkey_level}', weight=2)
        if 'sdf_territory' in sigs:
            check(sdf_level >= 1, 'SDF active', weight=1)
        if 'druze_signals' in sigs:
            check(druze >= 1, f'{druze} Druze signals', weight=1)

        # v1.2.0: a signal that no check reads is a missing match, not a silent pass. Without
        # this, any quiet week was a "100% match" to the fall of Assad.
        for key in sigs:
            if key in ('hts_offensive', 'russia_supporting', 'us_pressure_low'):
                max_score += 2
                missed.append(key.replace('_', ' ') + ': not seen')

        if max_score == 0:
            continue
        similarity = round((score / max_score) * 100)
        if similarity >= 40:
            matches.append({
                'id':              precedent['id'],
                'label':           precedent['label'],
                'description':     precedent['description'],
                'source':          precedent['source'],
                'outcome':         precedent['outcome'],
                'window_hours':    precedent['window_hours'],
                'confidence':      precedent['confidence'],
                'similarity':      similarity,
                'matched_signals': matched,
                'missed_signals':  missed,
            })

    matches.sort(key=lambda x: x['similarity'], reverse=True)
    return matches[:3]


def _build_so_what(scan_data, red_lines_triggered, historical_matches):
    """
    Syria command node assessment.
    v1.2.0: answer first, in simple English. A quiet week is not a low risk, so the
    six flashpoints and what each would mean lead the text (syria_flashpoints.py).
    """
    actors = scan_data.get('actors', {})

    isis_vec     = scan_data.get('isis_level',            0)
    factional    = scan_data.get('factional_level',       0)
    israel_vec   = scan_data.get('israeli_strike_level',  0)
    turkey_level = actors.get('turkey', {}).get('escalation_level', 0)
    iran_level   = actors.get('iran_proxies', {}).get('escalation_level', 0)
    theatre      = scan_data.get('theatre_score', 0)
    gulf_contest_count    = scan_data.get('gulf_contest_count', 0)
    foreign_fighter_count = scan_data.get('foreign_fighter_count', 0)

    delta = scan_data.get('delta', {}) or {}
    delta_dir    = delta.get('direction', 'stable')
    score_change = delta.get('score_change', 0)

    breached_count   = sum(1 for r in red_lines_triggered if r['status'] == 'BREACHED')
    approaching_count= sum(1 for r in red_lines_triggered if r['status'] == 'APPROACHING')
    top_match        = historical_matches[0] if historical_matches else None

    normalization_active = any(r['id'] == 'syria_israel_normalization' for r in red_lines_triggered)
    flash        = scan_data.get('flashpoints') or {}
    flash_lines  = flash.get('lines') or []
    live_flash   = [l for l in flash_lines if l.get('status') in ('reported', 'active', 'breached')]
    active_flash = [l for l in flash_lines if l.get('status') in ('active', 'breached')]
    sanctions_active     = any(r['id'] == 'us_sanctions_lift'          for r in red_lines_triggered)
    hts_consolidating    = any(r['id'] == 'hts_governance_consolidation' for r in red_lines_triggered)
    iran_expelled        = iran_level <= 1

    # ── Scenario label ──
    # CRITICAL = collapse-level (severity-3) breach, OR a broad multi-front breach.
    # Severity-2 stress signals (foreign-fighter, Syria-Lebanon, Druze, Israel-ground)
    # escalate to ELEVATED but do NOT, on their own, read as transition collapse.
    sev3_breached = sum(
        1 for r in red_lines_triggered
        if r['status'] == 'BREACHED' and r.get('severity', 0) >= 3
    )
    if sev3_breached >= 1 or breached_count >= 3 or factional >= 4 or isis_vec >= 4:
        scenario       = 'CRITICAL -- A Red Line Is Crossed'
        scenario_color = '#dc2626'
        scenario_icon  = '🔴'
    elif breached_count >= 1 or factional >= 2 or turkey_level >= 3:
        scenario       = 'ELEVATED -- The Transition Is Under Stress'
        scenario_color = '#f97316'
        scenario_icon  = '🟠'
    elif active_flash:
        scenario       = 'WATCH -- Calmer Front, Live Flashpoints'
        scenario_color = '#f59e0b'
        scenario_icon  = '🟡'
    elif normalization_active or sanctions_active or hts_consolidating:
        scenario       = 'IMPROVING -- Talks or Reforms in the News, Flashpoints Still Open'
        scenario_color = '#10b981'
        scenario_icon  = '🟢'
    elif theatre <= 10 and delta_dir in ('stable', 'falling'):
        scenario       = 'QUIET -- Not a Low Risk, Six Flashpoints Open'
        scenario_color = '#6b7280'
        scenario_icon  = '⚪'
    else:
        scenario       = 'WATCH -- No Red Line Crossed, Six Flashpoints Open'
        scenario_color = '#3b82f6'
        scenario_icon  = '🔵'

    # ── Situation ──
    situation_parts = []

    # Answer first: what this week shows, and that quiet is not the same as safe.
    situation_parts.append(flash.get('top_line') or (
        'A quiet week in Syria is not a low risk. The flashpoints could not be read in this scan.'))

    if iran_expelled:
        situation_parts.append(
            'Iran\'s forces left Syria when Assad fell in December 2024. That broke the main supply road to '
            'Hizballah, but smuggling goes on: Syria reported seizures of weapons bound for Lebanon in November 2026.'
        )

    if delta_dir == 'falling':
        # delta compares the 0-100 signal score, not the number of articles.
        situation_parts.append('The warning signals are weaker than in recent scans. That is not proof of calm.')

    # ── Contested-arena synthesis (Turkey + Gulf + Israel + absent Iran) ──
    external_stakes = []
    if turkey_level >= 2:
        external_stakes.append('Turkey, with troops and bases in the north')
    if gulf_contest_count >= 1:
        external_stakes.append('Gulf states, with money to rebuild')
    if israel_vec >= 2:
        external_stakes.append('Israel, with troops in the south')

    if len(external_stakes) >= 2:
        arena = ('Several outside powers want a say in Syria: ' + '; '.join(external_stakes) + '. '
                 'Their aims clash, so an event with one of them can draw in another.')
        situation_parts.append(arena)
    elif gulf_contest_count >= 1:
        situation_parts.append('Gulf states are in the news this week with money to rebuild Syria. That money is '
                               'also influence, and Turkey wants the same influence.')

    # ── Foreign-fighter / ex-AQ legitimacy ──
    if foreign_fighter_count >= 2:
        situation_parts.append(
            'Foreign fighters in the new Syrian army are in the news. Western states watch this closely, because '
            'it affects recognition and sanctions relief.'
        )

    # ── Syria's role in Lebanon ──
    if any(r['id'] == 'syria_lebanon_pressure' for r in red_lines_triggered):
        situation_parts.append(
            'Pressure on Syria to help disarm Hizballah is in the news. Lebanon and Israel both oppose a Syrian '
            'security role in Lebanon.'
        )

    # ── Key indicators ──
    indicators = []

    # What each live flashpoint would mean for the neighbors; the page lists all six.
    for l in (live_flash or flash_lines)[:3]:
        n = (l.get('neighbors') or [{}])[0]
        indicators.append(f"{l.get('name', '')}: {l.get('this_week', '')} If it gets worse, "
                          f"{n.get('name', '')} {'feel' if str(n.get('name', '')).endswith('areas') else 'feels'} it first. {n.get('effect', '')}")
    if normalization_active:
        indicators.append('Syria-Israel talks are in the news. A deal would calm the south. While there is no deal, '
                          'Israeli raids go on.')

    # ── Assessment ──
    assessment_parts = []

    if top_match and top_match['similarity'] >= 50:
        assessment_parts.append(
            f'Current pattern shows {top_match["similarity"]}% similarity to {top_match["label"]}. '
            f'In that case: {top_match["outcome"]}'
        )

    assessment_parts.append(
        'The level shows what happened this week. It does not show how fast things can change. Syria can go from '
        'quiet to a regional crisis in days: in July 2025, local fighting in Suwayda led to Israeli strikes on '
        'Damascus in the same week.'
    )

    # ── Watch list (dynamic: active dimensions surface first) ──
    _rank = {'breached': 0, 'active': 1, 'reported': 2, 'talk': 3, 'quiet': 4}
    watch_items = [f"{l.get('name', '')}. The line is crossed when: {l.get('spark', '')}"
                   for l in sorted(flash_lines, key=lambda l: _rank.get(l.get('status'), 5))]
    watch_items.append('Iran. The line is crossed when: Iranian or Iran-backed forces go back into Syria.')

    return {
        'scenario':                scenario,
        'scenario_color':          scenario_color,
        'scenario_icon':           scenario_icon,
        'situation':               ' '.join(situation_parts),
        'key_indicators':          indicators[:4],
        'assessment':              ' '.join(assessment_parts),
        'watch_list':              watch_items[:7],
        'iran_expelled':           iran_expelled,
        'normalization_active':    normalization_active,
        'low_signal_is_positive':  False,     # v1.2.0: quiet is not the same as safe (the page's old banner reads this)
        'generated_at':            datetime.now(timezone.utc).isoformat(),
        'confidence_note': (
            'This text comes from open sources. It is not a prediction. The level shows what this week\'s news '
            'confirms. A low level does not mean a low risk. Check with official channels.'
        ),
    }


# ============================================================
# PUBLIC ENTRY POINT
# ============================================================

def interpret_signals(scan_data):
    """Main entry point. Called from rhetoric_tracker_syria.py."""
    try:
        red_lines  = _score_red_lines(scan_data)
        historical = _match_historical(scan_data)
        so_what    = _build_so_what(scan_data, red_lines, historical)

        breached    = [r for r in red_lines if r['status'] == 'BREACHED']
        approaching = [r for r in red_lines if r['status'] == 'APPROACHING']

        return {
            'so_what':             so_what,
            'red_lines': {
                'triggered':         red_lines,
                'breached_count':    len(breached),
                'approaching_count': len(approaching),
                'highest_severity':  max((r['severity'] for r in red_lines), default=0),
            },
            'historical_matches':  historical,
            'interpreter_version': INTERPRETER_VERSION,
            'interpreted_at':      datetime.now(timezone.utc).isoformat(),
        }

    except Exception as e:
        print(f'[Syria Interpreter] Error: {str(e)[:120]}')
        return {
            'so_what':            {'scenario': 'Interpreter error', 'assessment': str(e)[:200]},
            'red_lines':          {'triggered': [], 'breached_count': 0, 'approaching_count': 0, 'highest_severity': 0},
            'historical_matches': [],
            'interpreter_version': INTERPRETER_VERSION,
            'error':              str(e)[:200],
        }


# ============================================================
# CANONICAL TOP_SIGNALS BUILDER — v2.0 (April 2026)
# ============================================================
# Emits the canonical schema for Syria signals that feeds:
#   - ME Regional BLUF (me_regional_bluf.py)
#   - Global Pressure Index (global_pressure_index.py)
#
# NOTE (v1.2.0): a quiet Syria is not good news by itself. When nothing else
# fires, the signal says that the week was quiet and that six flashpoints stay open.
#
# Signals are escalation-driven only when actual instability triggers fire.
#
# Signal shape (canonical across platform):
# {
#     'priority':   int,
#     'category':   str,        # red_line_breached / kinetic_pressure / theatre_high /
#                               #   regime_fracture / diplomatic_active / silence_anomaly /
#                               #   crosstheater_iran_syria
#     'theatre':    'syria',
#     'level':      int,        # 0-5
#     'icon':       str,
#     'color':      str,
#     'short_text': str,        # ≤80 char
#     'long_text':  str,        # ≤200 char
# }

SYRIA_FLAG = '\U0001f1f8\U0001f1fe'  # 🇸🇾


def build_top_signals(result):
    """
    Build Syria's top_signals[] for BLUF/GPI consumption.
    Reads from a fully-built scan result (with interpretation attached).
    Returns sorted list (descending priority); BLUF/GPI dedupes globally.
    """
    signals = []

    theatre_level = result.get('theatre_level',
                    result.get('theatre_escalation_level', 0)) or 0
    theatre_score = result.get('theatre_score', 0) or 0

    # Syria-specific vectors
    factional_lvl = result.get('factional_level',      0) or 0
    strikes_lvl   = result.get('israeli_strike_level', 0) or 0
    isis_lvl      = result.get('isis_level',           0) or 0

    actors = result.get('actors', {}) or {}
    hts_lvl          = actors.get('hts',          {}).get('escalation_level', 0)
    sdf_lvl          = actors.get('sdf',          {}).get('escalation_level', 0)
    sna_lvl          = actors.get('sna',          {}).get('escalation_level', 0)
    turkey_lvl       = actors.get('turkey',       {}).get('escalation_level', 0)
    israel_lvl       = actors.get('israel',       {}).get('escalation_level', 0)
    iran_proxies_lvl = actors.get('iran_proxies', {}).get('escalation_level', 0)
    us_envoy_lvl     = actors.get('us_envoy',     {}).get('escalation_level', 0)


    # Pull interpretation block
    interp = result.get('interpretation', {}) or {}
    so_what = interp.get('so_what', {}) or {}
    rl_obj  = interp.get('red_lines', {}) or {}

    iran_expelled         = so_what.get('iran_expelled', False)
    normalization_active  = so_what.get('normalization_active', False)

    # One event counts once: a live flashpoint has its own signal (Category 1 or 6), so
    # the older signal for the same reading stays silent.
    live = {l.get('id') for l in ((result.get('flashpoints') or {}).get('lines') or [])
            if l.get('status') in ('active', 'breached')}

    # ============================================
    # CATEGORY 1: RED LINES BREACHED (highest priority)
    # ============================================
    for rl in rl_obj.get('triggered', []):
        if rl.get('status') == 'BREACHED':
            severity = int(rl.get('severity', 0) or 0)
            signals.append({
                'priority':   12 if severity >= 3 else 11,
                'category':   'red_line_breached',
                'theatre':    'syria',
                # A policy fact (foreign fighters in the army) is not an act: L3 at most.
                'level':      max(theatre_level, 3 if rl.get('category') == 'legitimacy_trigger' else severity * 2),
                'icon':       rl.get('icon', '🚨'),
                'color':      '#dc2626',
                'short_text': (f'{SYRIA_FLAG} SYRIA: '
                               f'{(rl.get("observed") or rl.get("label", "Red line breached"))[:70]}'),
                'long_text':  (f'SYRIA red line breached -- '
                               f'{rl.get("observed") or rl.get("label", "")}: '
                               f'{rl.get("trigger", "")[:200]}'),
            })

    # ============================================
    # CATEGORY 2: TURKEY-SDF KINETIC PRESSURE (Kurdish question)
    # ============================================
    if turkey_lvl >= 3 and sdf_lvl >= 2 and not live & {'turkey', 'kurds'}:
        signals.append({
            'priority':   11,
            'category':   'kinetic_pressure',
            'theatre':    'syria',
            'level':      max(turkey_lvl, sdf_lvl),
            'icon':       '⚔️',
            'color':      '#dc2626',
            'short_text': f'{SYRIA_FLAG} SYRIA: Turkey-SDF tension (L{max(turkey_lvl, sdf_lvl)})',
            'long_text':  (f'SYRIA: Turkish military posture vs Syrian Democratic Forces (SDF) '
                           f'elevated. Northeastern Syria Kurdish question reactivating; '
                           f'potential offensive prep language detected.'),
        })

    # ============================================
    # CATEGORY 3: ISRAELI STRIKES (Iran prevention vector)
    # ============================================
    if strikes_lvl >= 3 and 'israel' not in live:
        signals.append({
            'priority':   10,
            'category':   'kinetic_pressure',
            'theatre':    'syria',
            'level':      strikes_lvl,
            'icon':       '🎯',
            'color':      '#f97316',
            'short_text': f'{SYRIA_FLAG} SYRIA: Israeli airstrikes elevated (L{strikes_lvl})',
            'long_text':  (f'SYRIA: Israeli airstrike tempo at L{strikes_lvl} -- southern '
                           f'Syria / Damascus periphery. Iranian Revolutionary Guard Corps '
                           f'(IRGC) re-entry prevention posture; Golan-proximity activity.'),
        })

    # ============================================
    # CATEGORY 4: ISIS RECONSTITUTION (governance vacuum exploitation)
    # ============================================
    if isis_lvl >= 3 and 'isis' not in live:
        signals.append({
            'priority':   10,
            'category':   'kinetic_pressure',
            'theatre':    'syria',
            'level':      isis_lvl,
            'icon':       '⚫',
            'color':      '#1f2937',
            'short_text': (f'{SYRIA_FLAG} SYRIA: ISIS insurgent activity L{isis_lvl} '
                           f'(ungoverned pockets)'),
            'long_text':  (f'SYRIA: Islamic State insurgent-activity reporting at L{isis_lvl}, '
                           f'concentrated in the Badiya desert, the Deir ez-Zor countryside and '
                           f'other terrain outside effective HTS or SDF control. Pattern is '
                           f'persistent low-level insurgency -- cells, ambushes and IEDs in '
                           f'ungoverned areas -- not territorial control; ISIS has held no '
                           f'significant territory in Syria since 2019. Watch zones per CENTCOM '
                           f'and ISW: Badiya desert routes, Deir ez-Zor, and the detention '
                           f'facilities the SDF guards in the northeast.'),
        })

    # ============================================
    # CATEGORY 5: HTS FRAGMENTATION (regime fracture)
    # ============================================
    if factional_lvl >= 4 and not live & {'suwayda', 'turkey', 'kurds', 'lebanon_border'}:
        signals.append({
            'priority':   10,
            'category':   'regime_fracture',
            'theatre':    'syria',
            'level':      factional_lvl,
            'icon':       '⚡',
            'color':      '#ef4444',
            'short_text': f'{SYRIA_FLAG} SYRIA: HTS factional stress (L{factional_lvl})',
            'long_text':  (f'SYRIA: Hayat Tahrir al-Sham (HTS) factional fragmentation '
                           f'signals at L{factional_lvl}. Damascus governance consolidation '
                           f'failing; competing factions visible.'),
        })

    # ============================================
    # CATEGORY 6: LIVE FLASHPOINTS (v1.2.0; before, three mentions of the Druze made an L3
    # signal, and two of Hizballah's weapons made another)
    # ============================================
    # Two outlets, an event this week: shown at L2 until the country level uses the
    # flashpoints (syria_flashpoints.USE_FOR_LEVEL), then at the flashpoint's own level.
    _use = bool(getattr(_FP, 'USE_FOR_LEVEL', False)) if _FP is not None else False
    for _l in ((result.get('flashpoints') or {}).get('lines') or []):
        if _l.get('status') != 'active':
            continue                       # a breached one is in Category 1
        _n = (_l.get('neighbors') or [{}])[0]
        signals.append({
            'priority':   9,
            'category':   'kinetic_pressure',
            'theatre':    'syria',
            'level':      _l.get('level', 0) if _use else min(2, _l.get('level', 0)),
            'icon':       _l.get('icon', '⚠️'),
            'color':      '#f59e0b',
            'short_text': f'{SYRIA_FLAG} SYRIA: {_l.get("name", "")}, {_l.get("outlets", 0)} outlets'[:80],
            'long_text':  (f'SYRIA: {_l.get("name", "")}. {_l.get("this_week", "")} Why it matters: '
                           f'{_n.get("name", "")}. {_n.get("effect", "")}'),
        })

    # ============================================
    # CATEGORY 7B: TURKEY VECTOR (swing-state fingerprint, Jun 11 2026)
    # Syria is Turkey's lead-indicator vector. New-operation language
    # from Ankara reads here before it reads anywhere else.
    # ============================================
    _tk_esc = str(result.get('turkey_syria_escalation', 'normal'))
    if _tk_esc in ('elevated', 'critical'):
        signals.append({
            'priority':   12 if _tk_esc == 'critical' else 10,
            'category':   'crosstheater_turkey_syria',
            'theatre':    'syria',
            'level':      4 if _tk_esc == 'critical' else 3,
            'icon':       '🇹🇷',
            'color':      '#e11d48',
            'short_text': (f'{SYRIA_FLAG} SYRIA: Turkish operation signals '
                           f'{_tk_esc.upper()}'),
            'long_text':  (f'SYRIA: Turkey swing-state fingerprint reads Syria '
                           f'escalation {_tk_esc} -- new-operation class language '
                           f'(troop massing, SDF ultimatums, buffer-zone framing). '
                           f'On Turkey\'s documented pattern this language has '
                           f'historically preceded cross-border operations; Syria '
                           f'is the lead indicator for broader Levant ambition.'),
        })

    # ============================================
    # CATEGORY 8: THEATRE COMPOSITE HIGH (catch-all when escalating)
    # ============================================
    if theatre_level >= 4 or theatre_score >= 70:
        signals.append({
            'priority':   9,
            'category':   'theatre_high',
            'theatre':    'syria',
            'level':      theatre_level,
            'icon':       '🔴',
            'color':      '#dc2626',
            'short_text': f'{SYRIA_FLAG} SYRIA: Theatre composite L{theatre_level}',
            'long_text':  (f'SYRIA composite rhetoric at L{theatre_level}. '
                           f'Multi-vector escalation; transition '
                           f'stability at risk.'),
        })

    # ============================================
    # CATEGORY 9: QUIET WEEK (only when nothing above fired)
    # ============================================
    if not signals and theatre_level <= 1:
        signals.append({
            'priority':   5,
            'category':   'diplomatic_active',
            'theatre':    'syria',
            'level':      0,
            'icon':       '👁️',
            'color':      '#6b7280',
            'short_text': f'{SYRIA_FLAG} SYRIA: quiet week, six flashpoints still open',
            'long_text':  ('SYRIA: a quiet week is not a low risk. Six flashpoints stay open: Suwayda, Israel in the '
                           'south, ISIS, Turkey, the Kurds and the Lebanon border.'),
        })

    # ============================================
    # CATEGORY 10: IRAN EXPELLED (positive structural signal)
    # ============================================
    if iran_expelled:
        signals.append({
            'priority':   7,
            'category':   'diplomatic_active',
            'theatre':    'syria',
            'level':      0,
            'icon':       '✅',
            'color':      '#10b981',
            'short_text': f'{SYRIA_FLAG} SYRIA: Iran\'s forces are out, smuggling goes on',
            'long_text':  ('SYRIA: Iran\'s forces left when Assad fell. That broke the main supply road to Hizballah. '
                           'Smaller weapons shipments still move toward Lebanon.'),
        })

    # ============================================
    # CATEGORY 11: NORMALIZATION TRACK (Syria-Israel dialogue)
    # ============================================
    if normalization_active:
        signals.append({
            'priority':   8,
            'category':   'diplomatic_active',
            'theatre':    'syria',
            'level':      0,
            'icon':       '🤝',
            'color':      '#10b981',
            'short_text': f'{SYRIA_FLAG} SYRIA: Normalization track signals (positive)',
            'long_text':  (f'SYRIA: Tacit Syria-Israel normalization signals detected. '
                           f'Abraham Accords angle opening; US envoy facilitation '
                           f'(Caesar Act sanctions discussion) supportive.'),
        })

    # Sort descending by priority
    signals.sort(key=lambda s: s.get('priority', 0), reverse=True)
    return signals


# ============================================================
# STANDALONE TEST
# ============================================================
if __name__ == '__main__':
    test_data = {
        'theatre_score':         5,
        'factional_level':       0,
        'isis_level':            0,
        'israeli_strike_level':  1,
        'druze_signals':         [],
        'hezbollah_nexus_count': 0,
        'delta': {'direction': 'falling', 'score_change': -27},
        'actors': {
            'hts':          {'escalation_level': 0, 'statement_count': 0, 'top_articles': []},
            'isis':         {'escalation_level': 0, 'statement_count': 0, 'top_articles': []},
            'turkey':       {'escalation_level': 0, 'statement_count': 2, 'top_articles': []},
            'sdf':          {'escalation_level': 0, 'statement_count': 1, 'top_articles': []},
            'sna':          {'escalation_level': 0, 'statement_count': 0, 'top_articles': []},
            'israel':       {'escalation_level': 0, 'statement_count': 0, 'top_articles': []},
            'iran_proxies': {'escalation_level': 0, 'statement_count': 0, 'top_articles': []},
            'us_envoy':     {'escalation_level': 0, 'statement_count': 1, 'top_articles': [
                {'title': 'US discusses lifting Caesar Act sanctions on Syria with HTS', 'published': ''},
            ]},
        },
    }

    result = interpret_signals(test_data)
    sw = result['so_what']
    print('\n' + '='*65)
    print(f'SCENARIO: {sw["scenario"]}')
    print(f'IRAN EXPELLED: {sw.get("iran_expelled")}')
    print(f'LOW SIGNAL POSITIVE: {sw.get("low_signal_is_positive")}')
    print('='*65)
    print('\nSITUATION:')
    print(sw['situation'][:500])
    print('\nKEY INDICATORS:')
    for ind in sw['key_indicators']:
        print(f'  -- {ind[:100]}')
    print('\nWATCH LIST:')
    for item in sw['watch_list']:
        print(f'  -> {item}')
    print('\nRED LINES:')
    for rl in result['red_lines']['triggered']:
        print(f'  {rl["icon"]} [{rl["status"]}] {rl["label"]} [{rl["category"]}]')
    print('\nHISTORICAL MATCHES:')
    for hm in result['historical_matches']:
        print(f'  {hm["similarity"]}% -- {hm["label"]}')

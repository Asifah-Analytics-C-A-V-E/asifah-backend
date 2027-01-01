"""
Asifah Analytics — Military Signal Interpreter v1.2.0
May 11, 2026 (v1.1.1 Oct 31 2026: CENTCOM/AFRICOM baselines no longer assert
an unmeasured calm or a dated May-2026 situation report; v1.2.0 Nov 3 2026: the
same fix for INDOPACOM, EUCOM, WHA and NORTHCOM, and Argentina, Paraguay, Chile,
Peru and Canada join the Western Hemisphere)

Analytical prose layer for the Military Tracker. Consumes scan_result data
(target_postures, theatre_groupings, chokepoint data, evacuation_alerts) and
produces bounded, FSO-grade analytical prose for the military.html frontend
and downstream consumers (GPI, rhetoric trackers reading mil-fingerprints).

ARCHITECTURAL PATTERN:
  Mirrors peru_signal_interpreter.py / chile_signal_interpreter.py shape:
    - build_theater_prose(scan_result)        → dict {theater_id: prose}
    - build_chokepoint_prose(scan_result)     → dict {chokepoint_id: prose}
    - build_convergence_prose(scan_result)    → dict {convergence_label: prose}
    - build_evacuation_prose(scan_result)     → str (single block, all evacs)
    - build_top_signals(scan_result)          → list[dict] canonical schema
    - build_executive_summary(scan_result)    → str (1-paragraph top-line)

DESIGN PRINCIPLES:
  1. STRICTLY BOUNDED — every prose block is 2-3 sentences max. No unbounded
     generation. Templates drive structure; dynamic data injection fills slots.
  2. ANALYTICAL ONLY — never market translation. No tickers (XLE/RTX/etc.).
     No "watch defense primes." No CAVE-territory output.
  3. APOLITICAL — no partisan coloring on US posture. Same analytical frame
     regardless of which administration directs the posture.
  4. PER-OPTION-C STRATEGY — baseline prose for 5 major regions ALWAYS;
     escalatory prose conditional on elevated+ alert level.
  5. FSO-GRADE TONE — diplomatic-watch-officer voice. Active actors named.
     Specific signals quoted. Implications clear without speculation.

COPYRIGHT © 2025-2026 Asifah Analytics. All rights reserved.
"""

# ============================================================
# IMPORTS
# ============================================================

# No external dependencies — pure Python. Interpreter is a stateless
# transformation layer over scan_result data.


# ============================================================
# CONFIGURATION CONSTANTS
# ============================================================

# Regional zones we ALWAYS emit baseline prose for (per Option C).
# Maps theatre_id (from REGIONAL_THEATRES in military_tracker.py)
# → display name + baseline-prose template.
REGIONAL_BASELINE_TEMPLATES = {
    'middle_east': {
        'display': 'Middle East / CENTCOM',
        # Oct 31 2026 -- this used to say "Routine ME naval-air posture",
        # asserting a calm the scan never measured (it printed through the US
        # blockade and the Hormuz mine strikes). A baseline line now says only
        # what the scan saw: no theatre-wide escalation signal this scan.
        'baseline': (
            'CENTCOM AOR: no theatre-wide escalation signal in this scan. Chokepoint and '
            'actor-level readings below may still be elevated.'
        ),
        'context_actors': ['iran', 'israel', 'iraq', 'saudi_arabia', 'uae', 'jordan'],
    },
    'asia_pacific': {
        'display': 'Asia-Pacific / INDOPACOM',
        'baseline': (
            'INDOPACOM AOR: no theatre-wide escalation signal in this scan. Chokepoint and '
            'actor-level readings below may still be elevated.'
        ),
        'context_actors': ['china', 'taiwan'],
    },
    'europe': {
        'display': 'Europe / EUCOM',
        'baseline': (
            'EUCOM AOR: no theatre-wide escalation signal in this scan beyond the established '
            'Russia-Ukraine war. Actor-level readings below may still be elevated.'
        ),
        'context_actors': ['russia', 'ukraine', 'nato', 'poland', 'greenland'],
    },
    'western_hemisphere': {
        'display': 'Western Hemisphere / SOUTHCOM-NORTHCOM',
        'baseline': (
            'Western Hemisphere: no theatre-wide escalation signal in this scan. Caribbean, '
            'Andean and Southern Cone actor readings below may still be elevated.'
        ),
        'context_actors': ['venezuela', 'cuba', 'haiti', 'panama', 'colombia',
                           'mexico', 'brazil', 'argentina', 'paraguay', 'chile',
                           'peru', 'canada', 'el_salvador', 'nicaragua'],
    },
    'global_northcom': {
        'display': 'Global / NORTHCOM',
        'baseline': (
            'NORTHCOM / US anchor: no homeland-defence escalation signal in this scan. US '
            'activity abroad is read in each regional theatre.'
        ),
        'context_actors': ['us'],
    },
    # ── AFRICA THEATER (May 22 2026) ──
    'africa': {
        'display': 'Africa / AFRICOM',
        # Oct 31 2026 -- the baseline here was a hand-written May 2026 situation
        # report (El Obeid siege, Machar detained, Ebola PHEIC "May 2026" ...)
        # served as if current. Those facts belong to the trackers that date
        # them; the baseline only states what this scan measured.
        'baseline': (
            'AFRICOM AOR: no theatre-wide escalation signal in this scan. Country-level '
            'armed-group and humanitarian readings are carried by the Africa trackers.'
        ),
        'context_actors': ['nigeria', 'somalia', 'sudan', 'south_sudan', 'libya', 'mali',
                           'djibouti', 'drc', 'wagner_africa', 'niger',
                           'burkina_faso', 'ethiopia', 'kenya',
                           'central_african_republic', 'chad', 'mozambique', 'rwanda',
                           'madagascar', 'equatorial_guinea', 'guinea', 'south_africa'],
    },
}

# Critical-event keywords surfaced by chokepoint prose builder.
# Each key maps to phrasing inserted into the prose when present.
# Order matters — most severe phrasing first.
CHOKEPOINT_CRITICAL_PHRASES = [
    ('mining',                    'naval mining activity'),
    ('mine threat',               'naval mining activity'),
    ('vessel struck',             'kinetic strikes on commercial vessels'),
    ('tanker attacked',           'kinetic strikes on commercial tankers'),
    ('tanker struck',             'kinetic strikes on commercial tankers'),
    ('ship attacked',             'attacks on commercial shipping'),
    ('anti-ship missile',         'anti-ship missile activity'),
    ('blockade',                  'blockade signaling'),
    ('closed to traffic',         'transit closure to commercial traffic'),
    ('closed to commercial',      'transit closure to commercial traffic'),
    ('closed to shipping',        'transit closure to commercial shipping'),
    ('cape of good hope',         'commercial rerouting via the Cape of Good Hope'),
    ('rerouting',                 'commercial rerouting underway'),
    ('jwc listed',                'Lloyd\'s JWC war-risk listing'),
    ('joint war committee',       'Lloyd\'s JWC war-risk listing'),
    ('war risk',                  'war-risk insurance escalation'),
    ('convoy escort',             'convoy escort operations'),
    ('escorted transit',          'escorted commercial transit'),
    ('seized vessel',             'vessel seizure'),
    ('vessel boarded',            'vessel boarding incidents'),
    ('hijacked',                  'vessel hijacking'),
]

# Chokepoint display names for prose (more readable than slugs).
CHOKEPOINT_DISPLAY = {
    'hormuz':           'Strait of Hormuz',
    'bab_el_mandeb':    'Bab el-Mandeb',
    'suez':             'Suez Canal',
    'taiwan_strait':    'Taiwan Strait',
    'south_china_sea':  'South China Sea',
    'luzon_strait':     'Luzon Strait / Bashi Channel',
    'malacca':          'Strait of Malacca',
    'sunda_strait':     'Sunda Strait',
    'bosporus':         'Turkish Straits / Bosporus',
    'gibraltar':        'Strait of Gibraltar',
    'sicily_strait':    'Strait of Sicily',
    'panama_canal':     'Panama Canal',
    'magellan':         'Strait of Magellan',
    'baltic':           'Baltic Sea approaches',
    'arctic':           'Arctic GIUK / Greenland Sea',
    'bering_strait':    'Bering Strait',
    'black_sea':        'Black Sea',
    'mediterranean':    'Eastern Mediterranean',
    'caribbean':        'Caribbean Basin / Florida Straits',
}

# Country display names (richer than the slug). Falls back to slug.title() if missing.
COUNTRY_DISPLAY = {
    'us':            'the United States',
    'iran':          'Iran',
    'israel':        'Israel',
    'iraq':          'Iraq',
    'russia':        'Russia',
    'china':         'China',
    'taiwan':        'Taiwan',
    'japan':         'Japan',
    'philippines':   'the Philippines',
    'ukraine':       'Ukraine',
    'venezuela':     'Venezuela',
    'cuba':          'Cuba',
    'haiti':         'Haiti',
    'el_salvador':   'El Salvador',
    'nicaragua':     'Nicaragua',
    'panama':        'Panama',
    'colombia':      'Colombia',
    'mexico':        'Mexico',
    'brazil':        'Brazil',
    'argentina':     'Argentina',
    'paraguay':      'Paraguay',
    'chile':         'Chile',
    'peru':          'Peru',
    'canada':        'Canada',
    'saudi_arabia':  'Saudi Arabia',
    'uae':           'the UAE',
    'jordan':        'Jordan',
    'qatar':         'Qatar',
    'kuwait':        'Kuwait',
    'egypt':         'Egypt',
    'turkey':        'Turkey',
    'greenland':     'Greenland',
    'poland':        'Poland',
    'nato':          'NATO',
    # ── AFRICA THEATER (May 22 2026) ──
    'nigeria':                  'Nigeria',
    'south_africa':             'South Africa',
    'somalia':                  'Somalia',
    'mali':                     'Mali',
    'niger':                    'Niger',
    'burkina_faso':             'Burkina Faso',
    'drc':                      'the DR Congo',
    'sudan':                    'Sudan',
    'south_sudan':              'South Sudan',
    'libya':                    'Libya',
    'ethiopia':                 'Ethiopia',
    'kenya':                    'Kenya',
    'djibouti':                 'Djibouti',
    'central_african_republic': 'the Central African Republic',
    'chad':                     'Chad',
    'mozambique':               'Mozambique',
    'rwanda':                   'Rwanda',
    'madagascar':               'Madagascar',
    'equatorial_guinea':        'Equatorial Guinea',
    'guinea':                   'Guinea',
    'wagner_africa':            'Wagner / Africa Corps',
}

# Alert-level phrasing maps. Used to inject correct severity wording.
COUNTRY_LEVEL_PHRASES = {
    'normal':   'baseline activity',
    'elevated': 'elevated posture',
    'high':     'high-tempo posture',
    'surge':    'surge-level posture',
}

CHOKEPOINT_LEVEL_PHRASES = {
    'open':       'open',
    'monitored':  'monitored',
    'contested':  'contested',
    'disrupted':  'disrupted',
}

# Numeric ranks for sorting/comparing severity.
COUNTRY_LEVEL_RANK    = {'normal': 0, 'elevated': 1, 'high': 2, 'surge': 3}
CHOKEPOINT_LEVEL_RANK = {'open': 0, 'monitored': 1, 'contested': 2, 'disrupted': 3}


# ============================================================
# HELPERS
# ============================================================

def _safe_dict(d):
    """Return d if dict, else {}."""
    return d if isinstance(d, dict) else {}


def _safe_list(l):
    """Return l if list, else []."""
    return l if isinstance(l, list) else []


def _country_display(country_id):
    """Resolve country display name."""
    if not country_id:
        return ''
    return COUNTRY_DISPLAY.get(country_id, country_id.replace('_', ' ').title())


def _chokepoint_display(cp_id):
    """Resolve chokepoint display name."""
    if not cp_id:
        return ''
    return CHOKEPOINT_DISPLAY.get(cp_id, cp_id.replace('_', ' ').title())


def _extract_critical_phrases_for_signals(top_signals):
    """Inspect a chokepoint's top_signals and return a list of unique critical
    phrases present (deduplicated by topic, ordered by severity).

    Topic-grouping prevents redundancy like 'rerouting via cape of good hope,
    commercial rerouting underway' — both keywords fire on the same article
    but they describe the same phenomenon."""
    # Group keywords by topic so same-topic matches dedupe to one phrase
    KEYWORD_TOPICS = {
        'mining':                 ('mining', 'naval mining activity'),
        'mine threat':            ('mining', 'naval mining activity'),
        'vessel struck':          ('vessel_strike', 'kinetic strikes on commercial vessels'),
        'tanker attacked':        ('vessel_strike', 'kinetic strikes on commercial tankers'),
        'tanker struck':          ('vessel_strike', 'kinetic strikes on commercial tankers'),
        'ship attacked':          ('vessel_strike', 'attacks on commercial shipping'),
        'anti-ship missile':      ('vessel_strike', 'anti-ship missile activity'),
        'blockade':               ('closure', 'blockade signaling'),
        'closed to traffic':      ('closure', 'transit closure to commercial traffic'),
        'closed to commercial':   ('closure', 'transit closure to commercial traffic'),
        'closed to shipping':     ('closure', 'transit closure to commercial shipping'),
        'cape of good hope':      ('rerouting', 'commercial rerouting via the Cape of Good Hope'),
        'rerouting':              ('rerouting', 'commercial rerouting underway'),
        'jwc listed':             ('insurance', 'Lloyd\'s JWC war-risk listing'),
        'joint war committee':    ('insurance', 'Lloyd\'s JWC war-risk listing'),
        'war risk':               ('insurance', 'war-risk insurance escalation'),
        'convoy escort':          ('escort', 'convoy escort operations'),
        'escorted transit':       ('escort', 'escorted commercial transit'),
        'seized vessel':          ('boarding', 'vessel seizure'),
        'vessel boarded':         ('boarding', 'vessel boarding incidents'),
        'hijacked':               ('boarding', 'vessel hijacking'),
    }

    found = []
    seen_topics = set()
    for sig in top_signals or []:
        title = (sig.get('title') or '').lower()
        # Match keywords in declaration order (most severe first when iterating
        # the original CHOKEPOINT_CRITICAL_PHRASES list)
        for kw, phrase in CHOKEPOINT_CRITICAL_PHRASES:
            if kw in title:
                topic = KEYWORD_TOPICS.get(kw, (kw, phrase))[0]
                if topic not in seen_topics:
                    found.append(phrase)
                    seen_topics.add(topic)
                # Once we've matched a keyword for this signal,
                # continue scanning OTHER keywords on this same signal —
                # different topics might also be present in the same headline.
    return found


def _truncate(text, max_chars=200):
    """Truncate text to a max length, breaking on word boundary."""
    if not text or len(text) <= max_chars:
        return text or ''
    cut = text[:max_chars].rsplit(' ', 1)[0]
    return cut + '…'


# ============================================================
# THEATER PROSE BUILDER
# ============================================================

def build_theater_prose(scan_result):
    """
    Build per-theater analytical prose. Returns:
        {
            'middle_east': {'level': 'surge', 'prose': '...', 'display': '...'},
            'asia_pacific': {...},
            ...
        }

    Always emits baseline + display for ALL 5 regions per Option C strategy.
    Layers escalatory prose when theatre alert_level is elevated+.
    """
    scan_result = _safe_dict(scan_result)
    theatre_groupings = _safe_dict(scan_result.get('theatre_groupings'))
    actor_summaries   = _safe_dict(scan_result.get('actor_summaries'))

    output = {}

    for theatre_id, tmpl in REGIONAL_BASELINE_TEMPLATES.items():
        theatre_data = _safe_dict(theatre_groupings.get(theatre_id))
        alert_level = theatre_data.get('alert_level', 'normal')
        display = tmpl['display']

        # Default — baseline prose
        prose = tmpl['baseline']

        # If theatre is escalating, layer in actor-specific phrasing
        if alert_level in ('elevated', 'high', 'surge'):
            actors_in_theatre = _safe_dict(theatre_data.get('actors'))
            elevated_actors = []
            for actor_id, actor_data in actors_in_theatre.items():
                actor_data = _safe_dict(actor_data)
                if actor_data.get('alert_level') in ('elevated', 'high', 'surge'):
                    elevated_actors.append((actor_id, actor_data.get('alert_level')))
            elevated_actors.sort(
                key=lambda x: COUNTRY_LEVEL_RANK.get(x[1], 0), reverse=True)

            if elevated_actors:
                # Build "Actor (level), Actor (level)" phrasing for top 3
                actor_phrases = []
                for actor_id, lvl in elevated_actors[:3]:
                    actor_phrases.append(
                        f"{_country_display(actor_id)} at {COUNTRY_LEVEL_PHRASES.get(lvl, lvl)}"
                    )
                actor_str = ', '.join(actor_phrases[:-1])
                if len(actor_phrases) > 1:
                    actor_str += f', and {actor_phrases[-1]}'
                else:
                    actor_str = actor_phrases[0]

                # Theater-level severity phrasing
                if alert_level == 'surge':
                    prose = (
                        f"{tmpl['display']} at SURGE-LEVEL ESCALATION — "
                        f"{actor_str}. Multi-actor military pressure converging "
                        f"in the AOR; watch for cascade across adjacent theaters."
                    )
                elif alert_level == 'high':
                    prose = (
                        f"{tmpl['display']} at HIGH-TEMPO posture — "
                        f"{actor_str}. Sustained military pressure across multiple "
                        f"actors; track for further escalation triggers."
                    )
                else:  # elevated
                    prose = (
                        f"{tmpl['display']} elevated above baseline — "
                        f"{actor_str}. Above-routine posture without crossing into "
                        f"high-tempo or surge thresholds."
                    )

        output[theatre_id] = {
            'level':   alert_level,
            'prose':   prose,
            'display': display,
        }

    return output


# ============================================================
# CHOKEPOINT PROSE BUILDER
# ============================================================

def build_chokepoint_prose(scan_result):
    """
    Build per-chokepoint analytical prose. Returns:
        {
            'hormuz':        {'level': 'disrupted', 'prose': '...', 'display': '...'},
            'bab_el_mandeb': {...},
            ...
        }

    Only includes chokepoints at 'monitored' or higher per Option C
    (baseline prose for 5 regions; conditional for chokepoints).
    'disrupted' and 'contested' get full critical-signal callouts.
    'monitored' gets a brief watch-prose without alarmist phrasing.

    NOTE: The fingerprint write logic is in military_tracker.py — this
    interpreter is read-only over the scan_result. Chokepoint data is
    expected to live at scan_result['chokepoint_postures'][cp_id] which
    the tracker will populate on the next refresh after wiring this in.
    """
    scan_result = _safe_dict(scan_result)
    chokepoint_postures = _safe_dict(scan_result.get('chokepoint_postures'))

    output = {}

    for cp_id, cp_data in chokepoint_postures.items():
        cp_data = _safe_dict(cp_data)
        level = cp_data.get('alert_level', 'open')

        # Skip 'open' chokepoints — no prose (per Option C, conditional only)
        if level == 'open':
            continue

        display = _chokepoint_display(cp_id)
        signal_count = cp_data.get('signal_count', 0)
        critical_count = cp_data.get('critical_signal_count', 0)
        top_signals = _safe_list(cp_data.get('top_signals'))

        critical_phrases = _extract_critical_phrases_for_signals(top_signals)

        if level == 'disrupted':
            # Most severe — name specific critical phenomena
            if critical_phrases:
                phrase_str = ', '.join(critical_phrases[:3])
                prose = (
                    f"{display} DISRUPTED — {phrase_str} detected this scan "
                    f"({signal_count} total signals, {critical_count} critical-event "
                    f"signals). Commercial transit risk at peak; monitor adjacent "
                    f"chokepoints for cascade disruption."
                )
            else:
                prose = (
                    f"{display} DISRUPTED — {signal_count} signals this scan "
                    f"crossing the disruption threshold. Active interruption to "
                    f"normal commercial transit pattern."
                )

        elif level == 'contested':
            if critical_phrases:
                phrase_str = ', '.join(critical_phrases[:3])
                prose = (
                    f"{display} CONTESTED — {phrase_str} reported "
                    f"({signal_count} signals). Active confrontation pattern "
                    f"elevating commercial transit risk; watch for shift to "
                    f"disrupted-level signals."
                )
            else:
                prose = (
                    f"{display} CONTESTED — {signal_count} signals indicating "
                    f"active confrontation activity. Above-routine pressure on "
                    f"commercial transit through the corridor."
                )

        else:  # monitored
            prose = (
                f"{display} monitored — {signal_count} signals above baseline "
                f"this scan, no kinetic-event indicators yet. Routine "
                f"watch-state for the corridor."
            )

        # Jan 1 2027: mines laid, or a ship hit (strait_reports). The text names who says it.
        claim = _safe_dict(cp_data.get('strait_claim')).get('text')
        if claim and level != 'disrupted':
            prose = claim

        # Nov 15 2026: when SHIP COUNTS set the level (chokepoint_transits),
        # say so. "Detected this scan" is wrong for a strait that has been
        # near-halted for months -- that is a standing condition.
        if cp_data.get('level_basis') == 'ship_counts' and cp_data.get('ship_traffic'):
            prose = (f"{display} {level.upper()} on ship counts, not reporting -- "
                     + cp_data['ship_traffic'])
        elif cp_data.get('ship_traffic') and level != 'open':
            prose += ' Ship counts: ' + cp_data['ship_traffic']
        if claim and level == 'disrupted':
            prose += ' ' + claim

        output[cp_id] = {
            'level':   level,
            'prose':   prose,
            'display': display,
            'standing': bool(cp_data.get('standing')),
        }

    return output


# ============================================================
# CONVERGENCE PROSE BUILDER
# ============================================================

def build_convergence_prose(scan_result):
    """
    Build per-convergence-pair analytical prose. Returns:
        {
            'hormuz_bam': {'level': 'contested', 'prose': '...', 'display': '...'},
            ...
        }

    Convergences are populated in scan_result['chokepoint_convergences']
    by the tracker. Each entry has the rationale prose pre-written in
    military_tracker.py's CHOKEPOINT_CONVERGENCE_PAIRS dict — we surface
    it here with severity framing.
    """
    scan_result = _safe_dict(scan_result)
    convergences = _safe_dict(scan_result.get('chokepoint_convergences'))

    output = {}

    for label, conv_data in convergences.items():
        conv_data = _safe_dict(conv_data)
        if not conv_data.get('active'):
            continue

        level = conv_data.get('level', 'contested')
        chokepoint_levels = _safe_dict(conv_data.get('chokepoint_levels'))
        rationale = conv_data.get('rationale', '')

        cp_phrases = []
        for cp_id, cp_lvl in chokepoint_levels.items():
            cp_phrases.append(f"{_chokepoint_display(cp_id)} at "
                              f"{CHOKEPOINT_LEVEL_PHRASES.get(cp_lvl, cp_lvl)}")
        cp_str = ' + '.join(cp_phrases)

        if level == 'disrupted':
            prose = (
                f"COUPLED-DISRUPTION FINGERPRINT: {cp_str}. "
                f"{rationale} Both chokepoints simultaneously crossing the disruption "
                f"threshold — track upstream/downstream commercial-traffic impact."
            )
        else:
            prose = (
                f"Coupled-pressure fingerprint active: {cp_str}. "
                f"{rationale} Watch for shift toward simultaneous disruption."
            )

        output[label] = {
            'level':   level,
            'prose':   prose,
            'display': label.replace('_', ' / ').upper(),
        }

    return output


# ============================================================
# EVACUATION PROSE BUILDER
# ============================================================

def build_evacuation_prose(scan_result):
    """
    Build prose summarizing active NEO/embassy-drawdown signals.
    Returns single paragraph string, or empty string if no evac signals.
    """
    scan_result = _safe_dict(scan_result)
    evac_alerts = _safe_list(scan_result.get('evacuation_alerts'))

    if not evac_alerts:
        return ''

    # Group by actor/country
    by_actor = {}
    for evac in evac_alerts:
        evac = _safe_dict(evac)
        actor = evac.get('actor', 'unknown')
        if actor not in by_actor:
            by_actor[actor] = []
        by_actor[actor].append(evac)

    actors_with_count = []
    subtypes_seen = set()
    for actor, evacs in by_actor.items():
        actors_with_count.append((actor, len(evacs)))
        for e in evacs:
            sub = e.get('subtype', 'unspecified')
            if sub != 'unspecified':
                subtypes_seen.add(sub.replace('_', ' '))

    actor_str = ', '.join(f"{a} ({n})" for a, n in actors_with_count[:4])
    sub_str = ', '.join(sorted(subtypes_seen)[:5]) if subtypes_seen else ''

    if sub_str:
        return (
            f"ACTIVE NEO / DRAWDOWN SIGNALS: {len(evac_alerts)} signals across "
            f"{len(by_actor)} actor(s) — {actor_str}. Signal types: {sub_str}. "
            f"FSOs and embassy staff in affected AORs should track parent-cable cadence."
        )
    return (
        f"ACTIVE NEO / DRAWDOWN SIGNALS: {len(evac_alerts)} signals across "
        f"{len(by_actor)} actor(s) — {actor_str}. FSOs and embassy staff in "
        f"affected AORs should track parent-cable cadence."
    )


# ============================================================
# TOP SIGNALS — CANONICAL SCHEMA (for GPI consumption)
# ============================================================

# ============================================================
# WARLORD / NON-STATE-ARMED INSTABILITY (Africa convergence layer)
# ============================================================
# The military interpreter's contribution to the warlord x humanitarian x health
# convergence read. GDELT (kinetic axis) sees WHERE armed events happen; this
# registry names WHO -- the warlord/militia actors whose elevation is the
# instability half of a compound (e.g. CODECO instability + Ebola in Ituri).
# Emitted as category 'mil_warlord_instability' into top_signals so the regional
# BLUF and GPI can compose it with the humanitarian/health axes.
WARLORD_INSTABILITY_ACTORS = {
    'sudan':                    'RSF / SAF (Janjaweed lineage) -- Darfur, Kordofan / El Obeid siege',
    'south_sudan':              'White Army / SSPDF factional split (Kiir-Machar) -- Upper Nile & Jonglei',
    'drc':                      'CODECO / ADF / Wazalendo / M23 -- Ituri & Kivus (Ebola-zone overlap)',
    'central_african_republic': 'CPC coalition (ex-Seleka / anti-balaka / UPC / 3R)',
    'mali':                     'JNIM / ISGS + Dozo & ethnic militias',
    'burkina_faso':             'JNIM / ISGS + Koglweogo & VDP auxiliaries',
    'niger':                    'ISGS / JNIM + community militias (three-borders)',
    'somalia':                  'al-Shabaab / ISIS-Somalia',
    'mozambique':               'ISCAP / Ansar al-Sunna -- Cabo Delgado',
    'nigeria':                  'Boko Haram / ISWAP + bandit militias',
    'chad':                     'FACT rebels + Lake Chad ISWAP',
    'madagascar':               'Dahalo armed banditry',
    'guinea':                   'junta security forces / opposition crackdown',
}
# Health/humanitarian-overlap flag: actors whose theatres coincide with active
# Ebola/Marburg/health-emergency zones -- the convergence detector reads these
# as the kinetic half of a warlord x health compound.
WARLORD_HEALTH_OVERLAP = frozenset({
    'drc',                       # Ituri/N.Kivu -- Ebola Bundibugyo PHEIC zone
    'sudan',                     # famine + cholera + Ebola-strain risk
    'central_african_republic',  # mpox + measles + displacement
    'equatorial_guinea',         # Marburg 2023 history
    'mozambique',                # cholera + Cabo Delgado displacement
})


def build_top_signals(scan_result):
    """
    Build a canonical-schema signals list compatible with the WHA / ME / Asia
    regional BLUF synthesis pattern. Each signal has short_text + long_text
    + level + priority + theatre + category fields.

    Mirrors peru_signal_interpreter.build_top_signals shape so the GPI can
    consume military signals identically to rhetoric signals.
    """
    scan_result = _safe_dict(scan_result)
    theatre_groupings   = _safe_dict(scan_result.get('theatre_groupings'))
    chokepoint_postures = _safe_dict(scan_result.get('chokepoint_postures'))
    convergences        = _safe_dict(scan_result.get('chokepoint_convergences'))
    evac_alerts         = _safe_list(scan_result.get('evacuation_alerts'))
    actor_summaries     = _safe_dict(scan_result.get('actor_summaries'))

    signals = []

    # 1. Theater signals (only escalated)
    for theatre_id, tmpl in REGIONAL_BASELINE_TEMPLATES.items():
        td = _safe_dict(theatre_groupings.get(theatre_id))
        lvl = td.get('alert_level', 'normal')
        rank = COUNTRY_LEVEL_RANK.get(lvl, 0)
        if rank < 1:    # only elevated+
            continue

        actors_in = _safe_dict(td.get('actors'))
        active_count = sum(1 for _id, ad in actors_in.items()
                            if _safe_dict(ad).get('alert_level') in
                                ('elevated', 'high', 'surge'))

        signals.append({
            'priority':   8 + rank,
            'category':   'mil_theatre',
            'theatre':    theatre_id,
            'level':      rank,
            'level_name': lvl,
            'icon':       '🪖',
            'color':      '#dc2626' if rank >= 2 else '#f59e0b',
            'short_text': f"🪖 {tmpl['display']}: {COUNTRY_LEVEL_PHRASES.get(lvl)}",
            'long_text':  (f"{tmpl['display']} at {lvl} — {active_count} actors "
                            f"above baseline."),
        })

    # 1b. WARLORD / NON-STATE-ARMED INSTABILITY (per Africa actor, elevated+).
    #     The named-actor military instability signal -- the convergence layer's
    #     kinetic half for the warlord x humanitarian x health compound read.
    africa_group = _safe_dict(theatre_groupings.get('africa'))
    africa_actors = _safe_dict(africa_group.get('actors'))
    for actor_id, group_desc in WARLORD_INSTABILITY_ACTORS.items():
        ad = _safe_dict(africa_actors.get(actor_id))
        lvl = ad.get('alert_level', 'normal')
        rank = COUNTRY_LEVEL_RANK.get(lvl, 0)
        if rank < 1:    # elevated+ only
            continue
        health_overlap = actor_id in WARLORD_HEALTH_OVERLAP
        # Health overlap raises priority: this is the convergence-critical case.
        base_pri = 9 + rank + (2 if health_overlap else 0)
        overlap_tag = (' | HEALTH-EMERGENCY ZONE OVERLAP -- read against '
                       'humanitarian axis for compound risk' if health_overlap else '')
        signals.append({
            'priority':    base_pri,
            'category':    'mil_warlord_instability',
            'theatre':     actor_id,
            'level':       rank,
            'level_name':  lvl,
            'icon':        '☠️' if health_overlap else '🔫',
            'color':       '#b91c1c' if (rank >= 2 or health_overlap) else '#f59e0b',
            'health_overlap': health_overlap,
            'short_text':  f"🔫 {_country_display(actor_id)}: armed-group instability {lvl.upper()}",
            'long_text':   (f"{_country_display(actor_id)} non-state-armed instability at "
                            f"{lvl} -- {group_desc}.{overlap_tag}"),
        })

    # 2. Chokepoint signals (contested+ only — Option C strategy)
    for cp_id, cp_data in chokepoint_postures.items():
        cp_data = _safe_dict(cp_data)
        lvl = cp_data.get('alert_level', 'open')
        rank = CHOKEPOINT_LEVEL_RANK.get(lvl, 0)
        if rank < 2:    # contested+
            continue

        critical_count = cp_data.get('critical_signal_count', 0)
        signal_count = cp_data.get('signal_count', 0)

        signals.append({
            'priority':    9 + rank,    # chokepoints rank slightly higher than theatres
            'category':    'mil_chokepoint',
            'theatre':     cp_id,
            'level':       rank,
            'level_name':  lvl,
            'icon':        '🚢' if lvl != 'disrupted' else '🛑',
            'color':       '#dc2626' if rank >= 3 else '#f59e0b',
            'short_text':  f"🚢 {_chokepoint_display(cp_id)}: {lvl.upper()}",
            'long_text':   (f"{_chokepoint_display(cp_id)} {lvl} — {signal_count} "
                            f"signals ({critical_count} critical-event)."),
        })

    # 3. Convergence signals (active only)
    for label, conv_data in convergences.items():
        conv_data = _safe_dict(conv_data)
        if not conv_data.get('active'):
            continue
        lvl = conv_data.get('level', 'contested')
        rank = CHOKEPOINT_LEVEL_RANK.get(lvl, 2)

        signals.append({
            'priority':    11 + rank,    # highest priority — convergences are rarest signals
            'category':    'mil_convergence',
            'theatre':     label,
            'level':       rank,
            'level_name':  lvl,
            'icon':        '⚡',
            'color':       '#dc2626',
            'short_text':  f"⚡ COUPLED CHOKEPOINTS: {label.replace('_', ' / ').upper()}",
            'long_text':   (f"Chokepoint convergence — {label} active at {lvl}. "
                            f"{conv_data.get('rationale', '')[:150]}"),
        })

    # 4. Evacuation signal (single signal if any active)
    if evac_alerts:
        actor_set = set()
        for e in evac_alerts:
            a = _safe_dict(e).get('actor', '')
            if a:
                actor_set.add(a)
        signals.append({
            'priority':    12,    # NEO is always a top signal
            'category':    'mil_evacuation',
            'theatre':     'global',
            'level':       3,
            'level_name':  'active',
            'icon':        '🚨',
            'color':       '#dc2626',
            'short_text':  f"🚨 NEO / DRAWDOWN: {len(evac_alerts)} signals",
            'long_text':   (f"Active NEO / embassy-drawdown signals — "
                            f"{len(evac_alerts)} alerts across "
                            f"{len(actor_set)} actor(s)."),
        })

    # Sort by priority desc, then return top 10
    signals.sort(key=lambda s: s.get('priority', 0), reverse=True)
    return signals[:10]


# ============================================================
# EXECUTIVE SUMMARY
# ============================================================

def build_executive_summary(scan_result):
    """
    Build top-line 1-paragraph executive summary surfacing only the
    highest-priority items across theaters, chokepoints, convergences, NEOs.
    """
    scan_result = _safe_dict(scan_result)

    theatre_groupings   = _safe_dict(scan_result.get('theatre_groupings'))
    chokepoint_postures = _safe_dict(scan_result.get('chokepoint_postures'))
    convergences        = _safe_dict(scan_result.get('chokepoint_convergences'))
    evac_alerts         = _safe_list(scan_result.get('evacuation_alerts'))

    # Surge or high theatres
    hot_theatres = [
        (tid, td) for tid, td in theatre_groupings.items()
        if _safe_dict(td).get('alert_level') in ('high', 'surge')
    ]
    # Disrupted or contested chokepoints
    hot_chokepoints = [
        (cp, cd) for cp, cd in chokepoint_postures.items()
        if _safe_dict(cd).get('alert_level') in ('contested', 'disrupted')
    ]
    # Active convergences
    active_convergences = [
        (lab, cd) for lab, cd in convergences.items()
        if _safe_dict(cd).get('active')
    ]

    # ── Build summary from highest-priority items down ──
    parts = []

    # Lead with NEO if active (biggest FSO concern)
    if evac_alerts:
        parts.append(
            f"⚠️ {len(evac_alerts)} active NEO / embassy-drawdown signal(s) "
            f"across {len({_safe_dict(e).get('actor', '') for e in evac_alerts})} actor(s)."
        )

    # Convergences next (rare and load-bearing)
    if active_convergences:
        conv_names = [lab.replace('_', '+').upper() for lab, _ in active_convergences[:2]]
        parts.append(
            f"Coupled-pressure fingerprint(s) firing: {', '.join(conv_names)}."
        )

    # Hot chokepoints
    if hot_chokepoints:
        cp_phrases = []
        # Disrupted first
        for cp, cd in hot_chokepoints:
            if _safe_dict(cd).get('alert_level') == 'disrupted':
                cp_phrases.append(f"{_chokepoint_display(cp)} DISRUPTED")
        for cp, cd in hot_chokepoints:
            if _safe_dict(cd).get('alert_level') == 'contested':
                cp_phrases.append(f"{_chokepoint_display(cp)} contested")
        if cp_phrases:
            parts.append(f"Chokepoint pressure: {'; '.join(cp_phrases[:3])}.")

    # Hot theatres (only if no chokepoint or convergence already implies them)
    if hot_theatres and not hot_chokepoints and not active_convergences:
        t_phrases = []
        for tid, td in hot_theatres:
            tmpl = REGIONAL_BASELINE_TEMPLATES.get(tid, {})
            display = tmpl.get('display', tid)
            lvl = _safe_dict(td).get('alert_level', '')
            t_phrases.append(f"{display} at {COUNTRY_LEVEL_PHRASES.get(lvl, lvl)}")
        parts.append(f"Theatre pressure: {'; '.join(t_phrases[:3])}.")

    # Default if nothing above baseline
    if not parts:
        active_actors = scan_result.get('active_actors', [])
        if active_actors:
            return (
                f"Global military posture at baseline. {len(active_actors)} actor(s) "
                f"with above-routine signal activity but no theatre-wide escalation, "
                f"chokepoint contestation, or NEO signals."
            )
        return (
            "Global military posture at baseline. No theatre-wide escalation, "
            "chokepoint contestation, or NEO signals detected this scan."
        )

    return ' '.join(parts)


# ============================================================
# UMBRELLA BUILDER — single call returns full prose package
# ============================================================

# ════════════════════════════════════════════════════════════════════════
# IRAN KINETIC RE-HEATING PROSE (May 22 2026)
# ════════════════════════════════════════════════════════════════════════
# Surfaces high-signal Iran-escalation patterns that should NOT blend into
# generic CENTCOM volume. Specifically:
#   - Israeli air bases serving as US launch hubs (Ben Gurion, Nevatim)
#   - B-2/B-21 staging at Israeli AB
#   - US troop surge keyword cluster
#   - Diego Garcia bomber forward-deployment
# Each pattern gets its own analytical voice in the prose layer.

# Phrases (lowercase) that signal "US using Israel as strike-staging hub"
_IRAN_KINETIC_LAUNCH_PHRASES = [
    'ben gurion launch', 'us bombers ben gurion', 'us bombers israel',
    'b-2 israel', 'b-2 nevatim', 'b-2 staging israel',
    'b-21 israel', 'b-21 staging', 'kc-46 nevatim',
    'us tankers israel', 'us aircraft staging israel', 'tanker bridge israel',
]

# Phrases that signal "US force flow toward CENTCOM"
_IRAN_KINETIC_SURGE_PHRASES = [
    'troop deployment iran', 'us forces surge centcom', 'us forces surge middle east',
    'army flowing middle east', 'us military prepositioning iran',
    'pentagon orders deployment', 'pre-strike posture', 'pre-strike positioning',
    'kinetic preparation iran', 'kinetic prep iran',
    'strike package iran', 'strike package centcom',
]

# Phrases that signal "Diego Garcia bomber posture"
_IRAN_KINETIC_BOMBER_PHRASES = [
    'diego garcia bomber', 'diego garcia b-2', 'diego garcia b-52',
    'diego garcia b-1', 'bomber forward deployed diego garcia',
]


def build_iran_kinetic_prose(scan_result):
    """Detect Iran kinetic re-heating patterns in top signals.

    Returns dict:
        {
            'active':           bool,
            'severity':         'elevated' | 'high' | 'surge',
            'pattern_detected': str   ('launch_hub' | 'troop_surge' | 'bomber_posture' | 'multi'),
            'prose':            str,
            'matched_phrases':  list[str],
        }

    Returns {'active': False, 'prose': ''} when no kinetic patterns detected.
    """
    scan_result = _safe_dict(scan_result)
    top_signals = _safe_list(scan_result.get('top_signals'))
    actor_summaries = _safe_dict(scan_result.get('actor_summaries'))

    # Also pull all signals from the scan if available
    all_signals_text = ''
    for sig in top_signals:
        all_signals_text += ' ' + (sig.get('short_text') or '') + ' ' + (sig.get('long_text') or '')
    # Iran actor's own signals if we have them
    iran_data = _safe_dict(actor_summaries.get('iran'))
    for sig in _safe_list(iran_data.get('top_signals')):
        all_signals_text += ' ' + str(sig)
    all_signals_text = all_signals_text.lower()

    matched_launch = [p for p in _IRAN_KINETIC_LAUNCH_PHRASES if p in all_signals_text]
    matched_surge  = [p for p in _IRAN_KINETIC_SURGE_PHRASES  if p in all_signals_text]
    matched_bomber = [p for p in _IRAN_KINETIC_BOMBER_PHRASES if p in all_signals_text]

    total_matches = len(matched_launch) + len(matched_surge) + len(matched_bomber)
    if total_matches == 0:
        return {'active': False, 'prose': '', 'severity': 'normal',
                'pattern_detected': None, 'matched_phrases': []}

    # Determine severity
    if total_matches >= 5 or (matched_launch and matched_surge and matched_bomber):
        severity = 'surge'
    elif total_matches >= 3 or (matched_launch and matched_surge):
        severity = 'high'
    else:
        severity = 'elevated'

    # Determine dominant pattern
    counts = {
        'launch_hub':     len(matched_launch),
        'troop_surge':    len(matched_surge),
        'bomber_posture': len(matched_bomber),
    }
    nonzero = [(p, c) for p, c in counts.items() if c > 0]
    if len(nonzero) >= 2:
        pattern = 'multi'
    else:
        pattern = nonzero[0][0] if nonzero else None

    # Compose prose
    pieces = []
    if matched_launch:
        pieces.append(
            'Israeli air bases — particularly Nevatim, Ben Gurion, and Ramat David — are '
            'showing signal patterns consistent with US strike-staging activity. '
            'B-2/B-21 staging or KC-46 tanker positioning at Israeli AB is the canonical '
            'signature of US-Iran pre-kinetic posture.'
        )
    if matched_surge:
        pieces.append(
            'US force-flow language detected in CENTCOM AOR — troop deployment orders, '
            'army prepositioning, or pre-strike positioning signals. This pattern '
            'preceded Operation Absolute Resolve (Jan 2026).'
        )
    if matched_bomber:
        pieces.append(
            'Diego Garcia bomber forward-deployment signals active. B-2/B-52/B-1 '
            'staging at the BIOT base is a long-range strike-readiness indicator.'
        )

    if severity == 'surge':
        prefix = 'IRAN KINETIC RE-HEATING — SURGE PATTERN. '
    elif severity == 'high':
        prefix = 'IRAN KINETIC RE-HEATING — HIGH-TEMPO. '
    else:
        prefix = 'IRAN KINETIC RE-HEATING — EARLY INDICATORS. '

    prose = prefix + ' '.join(pieces)

    return {
        'active':           True,
        'severity':         severity,
        'pattern_detected': pattern,
        'prose':            prose,
        'matched_phrases':  matched_launch + matched_surge + matched_bomber,
    }


# ════════════════════════════════════════════════════════════════════════
# ASSET MOVEMENT PROSE (May 22 2026)
# ════════════════════════════════════════════════════════════════════════
# Reads asset movement-history fingerprints (when available) and constructs
# prose for named US Navy ships showing multi-position movement patterns.

def build_asset_movement_prose(scan_result):
    """Prose for named ships (v3.15, Nov 2 2026).

    PRIMARY: scan_result['asset_movement_summary'] (military_tracker v3.15),
    which reads each ship's stored 30-day history back from Redis. Paths are
    CHRONOLOGICAL (oldest -> newest), so an arrow means "then".

    FALLBACK (older tracker, or Redis down): headlines from this scan only.
    Those places are NOT ordered in time, so they are listed with a middle
    dot and the word "reported at" -- never with arrows. (Before v3.15 they
    were sorted alphabetically and drawn as a voyage.)

    Returns {'active', 'movements': [{ship, positions, prose, moved}],
             'sightings': [{ship, location, prose}], 'prose', 'ordering'}
    """
    scan_result = _safe_dict(scan_result)
    summary = _safe_dict(scan_result.get('asset_movement_summary')) or {}
    ships = _safe_dict(summary.get('ships'))
    movements, sightings, pieces = [], [], []

    if ships:
        ordering = 'chronological'
        for sid, rec in ships.items():
            rec = _safe_dict(rec)
            name = rec.get('display') or sid.replace('_', ' ').upper()
            positions = [p for p in _safe_list(rec.get('positions')) if p]
            if rec.get('moved') and len(positions) >= 2:
                path = ' → '.join(positions)
                sentence = f"{name}: {path}"
                movements.append({'ship': name, 'positions': positions, 'prose': sentence, 'moved': True})
                pieces.append(sentence)
            elif rec.get('latest'):
                sightings.append({'ship': name, 'location': rec['latest'],
                                  'prose': f"{name}: reported at {rec['latest']}"})
    else:
        ordering = 'unordered'
        seen = {}
        for sig in _safe_list(scan_result.get('top_signals')):
            text = ((sig.get('short_text') or '') + ' ' + (sig.get('long_text') or '')).lower()
            import re as _re
            for m in _re.finditer(r'(uss\s+[a-z][a-z\s\.]{3,30})', text):
                ship = m.group(1).strip(' .,;')
                loc = sig.get('hotspot_location') or sig.get('theatre') or ''
                if ship and loc:
                    seen.setdefault(ship, [])
                    if loc not in seen[ship]:
                        seen[ship].append(loc)
        for ship, locs in list(seen.items())[:5]:
            name = ship.upper()
            if len(locs) >= 2:
                sentence = f"{name}: reported at " + ' · '.join(locs[:3])
                movements.append({'ship': name, 'positions': locs[:3], 'prose': sentence, 'moved': False})
                pieces.append(sentence)
            else:
                sightings.append({'ship': name, 'location': locs[0], 'prose': f"{name}: reported at {locs[0]}"})

    movements = movements[:6]
    sightings = sightings[:8]
    if not movements and not sightings:
        return {'active': False, 'movements': [], 'sightings': [], 'prose': '', 'ordering': ordering}

    if pieces:
        lead = ("Named ships that changed position across scans (oldest to newest) — "
                if ordering == 'chronological' else
                "Named ships reported in more than one place this scan (order not known) — ")
        prose = lead + '; '.join(pieces) + "."
    else:
        prose = "Named ships reported this scan: " + '; '.join(x['prose'] for x in sightings[:4]) + "."

    return {
        'active':    True,
        'movements': movements,
        'sightings': sightings,
        'prose':     prose,
        'ordering':  ordering,
    }


# ════════════════════════════════════════════════════════════════════════
# HUMANITARIAN-PANDEMIC CONVERGENCE PROSE (May 22 2026)
# ════════════════════════════════════════════════════════════════════════
# When the tracker detects hospital-ship + pandemic co-occurrence, this
# builds the analytical voice for that convergence. High-fidelity signal —
# the US committing a strategic 1,000-bed asset indicates official
# recognition of severe humanitarian crisis.

def build_humanitarian_convergence_prose(scan_result):
    """Build prose for humanitarian-pandemic convergence signal.

    Reads scan_result['humanitarian_convergences'] (written by the tracker's
    _detect_humanitarian_convergence()).

    Returns:
        {
            'active':      bool,
            'convergences': list (raw),
            'prose':       str (paragraph for each convergence),
        }
    """
    scan_result = _safe_dict(scan_result)
    convergences = _safe_list(scan_result.get('humanitarian_convergences'))

    if not convergences:
        return {'active': False, 'convergences': [], 'prose': ''}

    pieces = []
    for conv in convergences:
        conv = _safe_dict(conv)
        severity = conv.get('severity', 'elevated')
        ship = conv.get('hospital_ship_name', 'US hospital ship')
        region = conv.get('region', 'unspecified region').replace('_', ' ').title()
        pandemic_kws = conv.get('pandemic_keywords', [])
        h_count = conv.get('hospital_signal_count', 0)
        p_count = conv.get('pandemic_signal_count', 0)

        if severity == 'surge':
            severity_prefix = 'CRITICAL HUMANITARIAN CONVERGENCE'
        elif severity == 'high':
            severity_prefix = 'HUMANITARIAN CONVERGENCE — HIGH SIGNAL'
        else:
            severity_prefix = 'HUMANITARIAN CONVERGENCE — EARLY INDICATOR'

        sentence = (
            f"{severity_prefix}: {ship} deployment co-occurring with active pandemic/"
            f"disease signals in {region}. {h_count} hospital-ship signal(s), "
            f"{p_count} pandemic signal(s)"
        )
        if pandemic_kws:
            kw_str = ', '.join(kw for kw in pandemic_kws[:3] if kw)
            if kw_str:
                sentence += f" (detected: {kw_str})"
        sentence += (
            ". US committing strategic 1,000-bed humanitarian asset is a high-fidelity "
            "indicator that Washington recognizes the health emergency as severe enough "
            "to warrant naval-scale response. Watch for: CDC/WHO declarations, AFRICOM "
            "support announcements, evacuation activity, and downstream regional "
            "stability implications."
        )
        pieces.append(sentence)

    prose = ' '.join(pieces)

    return {
        'active':       True,
        'convergences': convergences,
        'prose':        prose,
    }


def build_full_interpretation(scan_result):
    """
    One-call wrapper that returns the complete interpretation package.

    Returns:
        {
            'executive_summary':   str,
            'theater_prose':       dict,
            'chokepoint_prose':    dict,
            'convergence_prose':   dict,
            'evacuation_prose':    str,
            'top_signals':         list[dict],
            'interpreter_version': '1.0.0',
        }
    """
    return {
        'executive_summary':            build_executive_summary(scan_result),
        'theater_prose':                build_theater_prose(scan_result),
        'chokepoint_prose':             build_chokepoint_prose(scan_result),
        'convergence_prose':            build_convergence_prose(scan_result),
        'evacuation_prose':             build_evacuation_prose(scan_result),
        'top_signals':                  build_top_signals(scan_result),
        # ── May 22 2026 additions ──
        'iran_kinetic_prose':           build_iran_kinetic_prose(scan_result),
        'asset_movement_prose':         build_asset_movement_prose(scan_result),
        'humanitarian_convergence_prose': build_humanitarian_convergence_prose(scan_result),
        'interpreter_version':          '1.2.0',  # Nov 3 2026: no asserted calm in any baseline; WHA actors
    }


# ============================================================
# SELF-TEST
# ============================================================

if __name__ == '__main__':
    """Quick self-test with synthetic scan_result."""
    print("[Military Interpreter] Self-test running...")

    synthetic = {
        'theatre_groupings': {
            'middle_east': {
                'alert_level': 'surge',
                'actors': {
                    'iran': {'alert_level': 'surge'},
                    'us':   {'alert_level': 'high'},
                },
            },
            'asia_pacific': {
                'alert_level': 'elevated',
                'actors': {
                    'china':  {'alert_level': 'elevated'},
                    'taiwan': {'alert_level': 'elevated'},
                },
            },
            'europe':             {'alert_level': 'normal', 'actors': {}},
            'western_hemisphere': {'alert_level': 'normal', 'actors': {}},
            'global_northcom':    {'alert_level': 'high',
                                   'actors': {'us': {'alert_level': 'high'}}},
        },
        'chokepoint_postures': {
            'hormuz': {
                'alert_level':           'disrupted',
                'signal_count':          4,
                'critical_signal_count': 2,
                'top_signals': [
                    {'title': 'IRGC mining strait of hormuz reported'},
                    {'title': 'Tanker attacked near Hormuz'},
                ],
            },
            'bab_el_mandeb': {
                'alert_level':           'contested',
                'signal_count':          3,
                'critical_signal_count': 3,
                'top_signals': [
                    {'title': 'Houthi anti-ship missile attack on commercial vessel'},
                    {'title': 'Shippers rerouting via cape of good hope'},
                ],
            },
        },
        'chokepoint_convergences': {
            'hormuz_bam': {
                'active':            True,
                'level':             'contested',
                'chokepoint_levels': {'hormuz': 'disrupted', 'bab_el_mandeb': 'contested'},
                'rationale':         ('Iran-coupled — IRGC at Hormuz + Houthi proxies at '
                                       'BAM. Simultaneous contestation = supply-chain black swan.'),
            },
        },
        'evacuation_alerts': [
            {'subtype': 'embassy_drawdown', 'actor': 'United States',
             'title': 'US embassy Baghdad orders nonessential staff drawdown'},
        ],
        'active_actors': ['iran', 'us', 'china', 'taiwan'],
    }

    pkg = build_full_interpretation(synthetic)

    print("\n=== EXECUTIVE SUMMARY ===")
    print(pkg['executive_summary'])
    print("\n=== THEATER PROSE ===")
    for tid, td in pkg['theater_prose'].items():
        print(f"  [{td['level'].upper()}] {tid}: {td['prose']}")
    print("\n=== CHOKEPOINT PROSE ===")
    for cpid, cpd in pkg['chokepoint_prose'].items():
        print(f"  [{cpd['level'].upper()}] {cpid}: {cpd['prose']}")
    print("\n=== CONVERGENCE PROSE ===")
    for label, cd in pkg['convergence_prose'].items():
        print(f"  [{cd['level'].upper()}] {label}: {cd['prose']}")
    print("\n=== EVACUATION PROSE ===")
    print(f"  {pkg['evacuation_prose']}")
    print("\n=== TOP SIGNALS ===")
    for s in pkg['top_signals'][:5]:
        print(f"  [P{s['priority']}] {s['short_text']}")
        print(f"        long: {s['long_text'][:120]}")

    print("\n✅ SELF-TEST COMPLETE")

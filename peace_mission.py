"""
peace_mission.py -- Asifah Analytics -- Middle East backend -- v1.0.0 (24 December 2026)

PEACEKEEPING, MONITORING AND VERIFICATION ARE NOT ESCALATION
Rachel's rule (Dec 24 2026): if a country commits troops or civilians to be
third-party verifiers under the Trilateral Framework, that is a diplomatic
move toward peace, not an escalation. The same holds for UNIFIL or its
successor, UNDOF, observers and monitors, and the Gaza stabilization force.

A tracker's L3+ trigger words often describe moving forces ("forces
deployed", "troops to", "military buildup"). In a story about a peace,
monitoring or verification mission, those words must not raise a level.

    blocks(phrase, text) -> True when `phrase` is a force-movement phrase
                            AND `text` is about a peace / monitoring /
                            verification mission.

Narrow on purpose: an attack ON peacekeepers, or a battle phrase in a story
that mentions UNIFIL, still scores. Only the deployment words are set aside.

No network calls, no Redis, no cost.
"""

import re

__version__ = '1.0.0'

# The mission: words that say a story is about keeping, watching or verifying
# a peace. Whole words via evidence_rules.phrase_in (5+ letter endings are
# allowed: 'peacekeep' finds 'peacekeepers', 'verifier' finds 'verifiers').
MISSION_PHRASES = [
    'peacekeep', 'peace-keep', 'peace keeping', 'blue helmets',
    'unifil', 'undof', 'unmha', 'untso', 'minurso', 'unmiss',
    'observer mission', 'observer force', 'monitoring mission', 'monitoring force',
    'monitoring team', 'monitoring mechanism', 'ceasefire monitor', 'truce monitor',
    'verification mission', 'verification team', 'verification force',
    'verification mechanism', 'verification body', 'verification committee',
    'third-party verif', 'third party verif', 'verifier',
    'stabilization force', 'stabilisation force', 'international stabilization',
    'multinational force and observers',
    # Arabic / Hebrew
    'حفظ السلام', 'اليونيفيل', 'قوات دولية لمراقبة', 'بعثة مراقبة', 'آلية التحقق', 'قوة الاستقرار',
    'שמירת שלום', 'יוניפי"ל', 'כוח ייצוב', 'מנגנון פיקוח',
]

# Force-movement words inside a trigger phrase.
_DEPLOY_RX = re.compile(
    r"troop|deploy|forces?\b|buildup|build-up|massing|mobiliz|mobilis|boots on|"
    r"soldiers|sends? (?:jets|warships)|نشر|قوات|כוחות|פריסה")


def is_mission(text):
    """The (lower-cased) text is about a peace, monitoring or verification mission."""
    try:
        from evidence_rules import phrase_in
    except Exception:
        def phrase_in(p, t):
            return p in t
    t = (text or '').lower()
    return any(phrase_in(p, t) for p in MISSION_PHRASES)


def is_deploy_phrase(phrase):
    return bool(_DEPLOY_RX.search((phrase or '').lower()))


def blocks(phrase, text):
    """True when a force-movement trigger sits in a peace-mission story."""
    return is_deploy_phrase(phrase) and is_mission(text)

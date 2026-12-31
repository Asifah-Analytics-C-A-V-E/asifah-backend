"""
baseline_text.py -- Asifah Analytics (shared by all five backends)
v1.0.0 -- Dec 31 2026

A page must not call a country "at baseline" or "quiet" when the country is
at L3 or higher. The signal interpreters write their text BEFORE the shared
level rules (level_gate.py, the war floor, the threat pattern) set the final
level. So an interpreter can write "Signals are at baseline" for a country
that the level rules then put at L4 or L5 (Sudan, Dec 31 2026).

fix() runs after the final level is known. When that level is L3 or higher,
it replaces each baseline sentence that the interpreters write, and each
baseline scenario label, with a sentence that gives the real level. It
changes text only: never a level, a score or a flag. Below L3 it changes
nothing. It is safe to call more than once. It never raises an error.

Callers: level_gate.apply(), rhetoric_pattern.apply_lift() and
war_floor.hold() call it after they set a level. A tracker that writes its
text after those calls (Japan writes its So What card when the page asks
for it) calls it itself.
"""
import re

__version__ = '1.0.0'

MIN_LEVEL = 3        # at L3 and above, "baseline" is false

# Keys that hold news items or quotes. Their text is not ours, so we leave it.
_SKIP_KEY = re.compile(r'article|headline|statement|quote|items|sources|evidence|title|url', re.I)
_MAX_DEPTH = 8

# (sentence as the interpreters write it, replacement). {who} is the country
# as it reads inside a sentence ("the UAE"), {Who} at the start of one, {n} the level.
_SENTENCES = [
    # Sudan (sudan_signal_interpreter.py)
    (r"Signals are at baseline for this cycle\. No compound convergence, no patron-axis "
     r"hardening, and no claiming-actor anomaly detected\.",
     "No new compound signal stands out in this scan, but this is not a calm period: {who} is at L{n}."),
    # Somalia (somalia_signal_interpreter.py)
    (r"Signals are at baseline\. No cross-wheel convergence and no claiming-actor anomaly detected this cycle;",
     "No new cross-wheel signal stands out in this scan, but {who} is at L{n};"),
    # Any other "Signals are at baseline" first sentence
    (r"Signals are at baseline(?: for this cycle)?\.",
     "No new signal stands out in this scan, but {who} is at L{n}."),
    # UAE, Qatar, Saudi Arabia, Afghanistan, Burkina Faso (summaries and So What bullets)
    (r"All (?:four )?vectors at baseline(?: this scan)?\.",
     "No vector rose in this scan, but {who} is at L{n}."),
    # Oman (oman_signal_interpreter.py)
    (r"Threat and influence vectors at baseline\. Oman is in quiet stable mode \u2014 no major signals, "
     r"no kinetic concerns, no active mediation visibility above noise\.",
     "Threat and influence vectors show no new rise in this scan, but {who} is at L{n}."),
    (r"Oman's default state\. The Sultanate's stability anchor function is operating normally\.",
     "{Who} is at L{n}, so this is not its default state."),
    # Japan (japan_signal_interpreter.py)
    (r"Japan's posture is at baseline\. No actionable signals above routine institutional traffic\.",
     "Japan's own defence rhetoric shows no new rise in this scan, but {who} is at L{n}."),
    (r"Japan posture at baseline \u2014 no significant defense rhetoric spike\.",
     "Japan's own defence rhetoric shows no spike in this scan, but {who} is at L{n}."),
    (r"No high-priority indicators above baseline\. Routine institutional rhetoric only\.",
     "No single indicator stands out in this scan, but {who} is at L{n}."),
    (r"No active escalation; routine institutional rhetoric\.",
     "Japan's own rhetoric shows no new escalation in this scan, but {who} is at L{n}."),
    # Afghanistan (afghanistan_signal_interpreter.py)
    (r"Afghanistan's rhetoric environment is at baseline across all four analytical vectors "
     r"\(domestic stability, resource-sector politics, US alignment, China alignment\)\. "
     r"No structural pressure events detected this scan\.",
     "Afghanistan's rhetoric shows no rise on any of the four vectors in this scan, but {who} is at L{n}."),
    # United States (us_signal_interpreter.py, Middle East and WHA)
    (r"U\.S\. rhetoric across all branches is at baseline\. Coherent posture, low partisan "
     r"divergence, allies aligned with messaging\. The view from DC may feel quieter than "
     r"usual; the view from the rest of the country is normalcy\.",
     "U.S. rhetoric across the branches shows no new rise in this scan, but {who} is at L{n}."),
    # Cyprus (cyprus_signal_interpreter.py)
    (r"Inbound pressure on the Cyprus status quo at baseline; the Republic of Cyprus holds as "
     r"the calm anchor, no vector converging\.",
     "No inbound vector rose in this scan, but {who} is at L{n}."),
    (r"Inbound pressure on the Cyprus status quo is at baseline this cycle; no vector is converging\.",
     "No inbound vector rose in this scan, but {who} is at L{n}."),
    # Azerbaijan (azerbaijan_signal_interpreter.py)
    (r"All wheels at baseline intensity; Baku holding active-balancer equilibrium with no wheel converging\.",
     "No wheel rose in this scan, but {who} is at L{n}."),
    (r"Azerbaijan remains in active-balancer equilibrium\.",
     "No wheel rose in this scan, but {who} is at L{n}."),
]
_SENTENCES = [(re.compile(p), r) for p, r in _SENTENCES]

# Scenario labels that mean "baseline". Only an exact match is replaced.
_LABELS = {
    'Baseline monitoring':        'No new signal this scan',
    'Baseline division posture':  'No new signal this scan',
    'Baseline balancing posture': 'No new signal this scan',
    'Baseline Posture':           'No new signal this scan',
    'QUIET STABILITY':            'NO NEW SIGNAL THIS SCAN',
    'Quiet Week':                 'No new rise this scan',
}


def _names(tracker, name):
    try:
        import level_gate
        who = level_gate._display_name(tracker, name)
    except Exception:
        who = str(name or tracker or 'This country').replace('_', ' ').title()
    inside = ('the ' + who[4:]) if who.startswith('The ') else who
    start = inside[0].upper() + inside[1:] if inside else inside
    return inside, start


def level_of(result):
    """The country level that the page shows, or None."""
    try:
        import level_gate
        level, _ = level_gate._raw_level(result, level_gate.LEVEL_KEYS)
        return level
    except Exception:
        vals = [result.get(k) for k in ('theatre_level', 'theatre_escalation_level', 'overall_level',
                                        'escalation_level', 'theater_level')]
        vals = [int(v) for v in vals if isinstance(v, (int, float)) and not isinstance(v, bool)]
        return max(vals) if vals else None


def sentence(text, who, start, level):
    """One string with each baseline sentence and label replaced. Returns (text, count)."""
    if not isinstance(text, str) or not text:
        return text, 0
    if text in _LABELS:
        return _LABELS[text], 1
    count = 0
    for rx, rep in _SENTENCES:
        new, k = rx.subn(rep.format(who=who, Who=start, n=level), text)
        if k:
            text, count = new, count + k
    return text, count


def _walk(node, who, start, level, depth):
    if depth > _MAX_DEPTH:
        return node, 0
    total = 0
    if isinstance(node, dict):
        for k in list(node.keys()):
            if isinstance(k, str) and _SKIP_KEY.search(k):
                continue
            new, c = _walk(node[k], who, start, level, depth + 1)
            if c:
                node[k] = new
                total += c
        return node, total
    if isinstance(node, list):
        for i, v in enumerate(node):
            new, c = _walk(v, who, start, level, depth + 1)
            if c:
                node[i] = new
                total += c
        return node, total
    if isinstance(node, str):
        return sentence(node, who, start, level)
    return node, 0


def fix(result, tracker=None, name=None):
    """Replace baseline text on a result whose final level is L3 or higher. Returns the result."""
    if not isinstance(result, dict):
        return result
    try:
        level = level_of(result)
        if level is None or level < MIN_LEVEL:
            return result
        who, start = _names(tracker or result.get('theatre') or result.get('country'), name)
        _, count = _walk(result, who, start, int(level), 0)
        if count:
            note = result.get('baseline_text') if isinstance(result.get('baseline_text'), dict) else {}
            result['baseline_text'] = {'version': __version__, 'level': int(level),
                                       'replaced': int(note.get('replaced') or 0) + count}
    except Exception as e:
        try:
            print('[Baseline text] %s skipped (%s)' % (tracker, str(e)[:80]))
        except Exception:
            pass
    return result

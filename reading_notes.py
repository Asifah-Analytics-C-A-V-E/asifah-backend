"""
reading_notes.py -- Asifah Analytics -- saved readings that can't be trusted
v1.0.0 -- 24 December 2026  |  ME backend (read by gpi_countries)

WHY THIS EXISTS
Some saved levels moved because a scan went wrong, not because a country did.
On Dec 21 2026 Google News refused the Africa server for one scan. Niger read
L0 from one usable article, ten minutes after it read L4 from 74. The daily
record kept the L0. Lebanon jumped between L2 and L5 for a week, at
times with the same score. A newsletter must not report either one as news.

WHAT IT DOES
It marks those readings when they are read back. The saved days are never
changed, so a note can be corrected or taken out at any time. A level move that
starts or ends on a marked reading is reported as 'unreliable', not as news.

HOW TO USE IT
Add one entry to NOTES. Say what the scan logs show, not what you suspect. If
the cause isn't known, say so.

  countries  the ones it touches
  start, end the scan times it covers (UTC, both included)
             end None = still open. It closes by itself when a scoring rule in
             scoring_rules.py names the country, touches levels and goes live
             after `start`.
  kind       'empty scan'  the scan got little or no news
             'unsteady'    the level jumped from scan to scan
             'unexplained' the level left and came back, and no cause was found
  why        one plain sentence, for the reader
"""

from datetime import datetime, timezone

import scoring_rules

__version__ = '1.0.0'

NOTES = [
    {'id': '2026-12-18-lebanon', 'countries': ['lebanon'], 'kind': 'unsteady',
     'start': '2026-12-18T00:00:00+00:00', 'end': None,
     'why': ('Lebanon\u2019s level jumped between L2 and L5 from scan to scan, at times with the same score. '
             'Its scoring is being fixed.')},
    {'id': '2026-12-19-americas', 'countries': ['canada', 'panama'], 'kind': 'empty scan',
     'start': '2026-12-19T15:27:00+00:00', 'end': '2026-12-19T15:40:00+00:00',
     'why': 'This scan got no articles at all, so its level says nothing about the country.'},
    {'id': '2026-12-19-americas-thin', 'countries': ['mexico', 'paraguay'], 'kind': 'empty scan',
     'start': '2026-12-19T15:27:00+00:00', 'end': '2026-12-19T15:40:00+00:00',
     'why': ('This scan ran while news sources were refusing requests. Its score was about 25, '
             'and 100 on the days before and after.')},
    {'id': '2026-12-21-africa', 'kind': 'empty scan',
     'countries': ['burkina_faso', 'car', 'cote_d_ivoire', 'drc', 'ghana', 'mali', 'mozambique', 'niger', 'rwanda'],
     'start': '2026-12-21T22:36:00+00:00', 'end': '2026-12-21T22:45:00+00:00',
     'why': 'Google News refused this scan, so it read far fewer articles than the scan ten minutes before.'},
    {'id': '2026-12-20-syria', 'countries': ['syria'], 'kind': 'unsteady',
     'start': '2026-12-20T13:00:00+00:00', 'end': '2026-12-23T15:00:00+00:00',
     'why': 'Syria\u2019s level jumped between L1 and L4 from scan to scan, once within 20 minutes.'},
    {'id': '2026-12-20-uae', 'countries': ['uae'], 'kind': 'unexplained',
     'start': '2026-12-20T13:00:00+00:00', 'end': '2026-12-21T02:00:00+00:00',
     'why': 'The UAE read L2 for half a day on a score under 9 of 100, then went back to L0. No cause was found.'},
    {'id': '2026-12-21-iraq', 'countries': ['iraq'], 'kind': 'unexplained',
     'start': '2026-12-21T21:40:00+00:00', 'end': '2026-12-22T05:00:00+00:00',
     'why': 'Iraq read L1 for three scans on almost the same score, then went back to L3. No cause was found.'},
    {'id': '2026-12-21-iran', 'countries': ['iran'], 'kind': 'unexplained',
     'start': '2026-12-21T22:30:00+00:00', 'end': '2026-12-22T11:00:00+00:00',
     'why': 'Iran read L3 for three scans, then went back to L5. No cause was found.'},
    {'id': '2026-12-23-israel', 'countries': ['israel'], 'kind': 'unsteady',
     'start': '2026-12-23T19:42:00+00:00', 'end': '2026-12-23T23:59:59+00:00',
     'why': 'Israel\u2019s own tracker read L4 all day. The new shared level rule held the saved reading at L2.'},
]


def _open_until(note, country):
    """When an open note closes: the first later levels rule that names the country."""
    start = scoring_rules._when(note['start'])
    ends = [scoring_rules._when(r['at']) for r in scoring_rules.RULES
            if 'levels' in r['scope'] and r['countries'] and country in r['countries']
            and scoring_rules._when(r['at']) > start]
    return min(ends) if ends else None


def note_for(country, at):
    """The note on this country's reading taken at `at`, or None."""
    when = scoring_rules._when(at)
    if when is None:
        return None
    for note in NOTES:
        if country not in note['countries'] or when < scoring_rules._when(note['start']):
            continue
        end = scoring_rules._when(note['end']) if note['end'] else _open_until(note, country)
        if end is None or when <= end:
            return {'id': note['id'], 'kind': note['kind'], 'why': note['why']}
    return None

"""
hub_spoke_countries.py -- Asifah Analytics -- Middle East backend
v1.1.0 -- 27 December 2026 (attacks on Chinese ships and workers join the Iran line: china_gulf_lines.py)

China lines for the Middle East trackers: what kind of tie each one is, and why it
matters. hub_spokes.py (shared) does the reading and grading, on articles each
tracker has already fetched.

`why` is shown to the reader under the headline. Facts checked 24 December
2026; a line that names a date should be read again when it ages.
"""
import hub_spokes

LINES = {
    ('china', 'iran'): {
        'node_class': 'peer',
        'why': ('China was the main buyer of Iran’s oil until the 2026 war and the US naval blockade choked it off. '
                'What Beijing still buys or ships shows how alone Tehran really is.'),
    },
}


def run(hub, country, articles, **extra):
    """Write spoke:<hub>:<country>. Returns the payload, or None. Never raises."""
    try:
        cfg = dict(LINES.get((hub, country), {}), **extra)
        p = hub_spokes.build(hub, country, articles, source=extra.get('source') or 'hub_spoke_countries', **{k: v for k, v in cfg.items() if k != 'source'})
        if (hub, country) == ('china', 'iran'):
            import china_gulf_lines              # Dec 27 2026: Chinese ships and workers hit, or let through
            p = china_gulf_lines.for_iran(p, articles)
        hub_spokes.save(p)
        return p
    except Exception as e:
        print('[Hub spokes] %s:%s skipped: %s' % (hub, country, str(e)[:120]))
        return None

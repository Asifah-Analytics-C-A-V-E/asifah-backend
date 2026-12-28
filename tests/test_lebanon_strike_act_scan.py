"""Run: python3 -I tests/test_lebanon_strike_act_scan.py   (no network)

Lebanon's whole scan with the headlines of Dec 26 to 28 2026: the strike on Hizballah's military chief is saved
as an event, a denial is not a source anywhere, and no level moves."""
import os
import sys

sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__))))
import test_lebanon_l5_scan as T  # noqa: E402

WEEK = [T.art('Israeli air strike near Beirut kills Hezbollah military chief', 'Morning Star', 3),
        T.art("Hezbollah confirms chief of staff killed in Israeli strike south of Beirut", 'i24NEWS', 40),
        T.art("Israel says struck Hezbollah 'chief of staff' south of Beirut", 'Naharnet', 46),
        T.art("Israeli Strike Reportedly Kills Hezbollah Chief At His Mistress\u2019s Home", 'i24NEWS', 24),
        T.art("Israeli army says did not conduct 'any strikes overnight' in Beirut", 'Naharnet', 17),
        T.art('Lebanon: Hezbollah claims chemical reaction, not Israeli strike, led to factory fire in Beirut', 'Webindia', 6)]
if __name__ == '__main__':
    r = T.scan(WEEK)
    act, says = r.get('level_act') or {}, r['level_explainer']['sentence']
    T.check('L4, as before', r['theatre_level'] == 4 and r['level_gate']['level'] == 4, r['theatre_level'])
    T.check('the event is saved', act.get('say', '').startswith('An Israeli strike near Beirut killed Hizballah\u2019s military chief.') and act.get('killed') == 'chief', act)
    T.check('the page names it first', 'posture. An Israeli strike near Beirut killed Hizballah\u2019s military chief. Israel struck' in says, says)
    T.check('its report is the source', 'Morning Star' in r['level_explainer']['outlet'] or 'i24' in r['level_explainer']['outlet'], r['level_explainer'])
    T.check('no denial behind the level', not [e['title'] for e in r['level_evidence'] + r['top_headlines'] if 'chemical' in e['title'] or 'did not conduct' in e['title']], r['level_evidence'])
    sig = [s for s in (r.get('top_signals') or r['interpretation'].get('top_signals') or []) if s.get('category') == 'kinetic_pressure']
    T.check('the signal tells it too', bool(sig) and 'killed Hizballah\u2019s military chief' in sig[0]['long_text'], sig)
    import me_regional_bluf as B
    why = B._level_reasons({'lebanon': {'raw': r, 'levels': {'threat': 4}}})['lebanon']
    T.check('the regional summary gets the event, with its report', why['reason'].startswith('An Israeli strike near Beirut') and 'chemical' not in why['headline'] and why['headline'], why)
    r = T.scan(T.STRIKES)
    T.check('strikes with no such killing: the strikes are the event', r['theatre_level'] == 4 and r['level_act']['say'].startswith('Israel struck targets in') and not r['level_act']['killed'], r.get('level_act'))
    r = T.scan([a for a in WEEK if 'chemical' in a['title'] or 'did not' in a['title']])
    T.check('denials alone: L3, where Lebanon rests, and no event', r['theatre_level'] == 3 and 'level_act' not in r, (r['theatre_level'], r.get('level_act')))
    r = T.scan(T.STRIKES + T.CLOSED + T.QLAYAAT)
    T.check('L5 keeps its own reason', r['theatre_level'] == 5 and 'level_act' not in r, r.get('level_act'))
    print('%d failed' % T.fails)
    sys.exit(1 if T.fails else 0)

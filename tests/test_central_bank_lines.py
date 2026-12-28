"""python3 tests/test_central_bank_lines.py -- no network, no store, no web framework."""
import os
import re
import sys
from datetime import date, datetime, timedelta, timezone

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
import central_bank_lines as L

NOW = datetime(2026, 12, 30, 15, 0, tzinfo=timezone.utc)
bad = []


def check(name, ok):
    if not ok:
        bad.append(name)


YES = {
    'libya': {
        'head_left': ["Libya's central bank governor Abu Khazam resigns", "Libyan central bank governor sacked by parliament",
                      "Eastern parliament dismisses central bank of Libya governor", "Fawzi Abu Khazam steps down",
                      "Libya parliament accepts resignation of central bank governor Abu Khazam", "Abu Khazam removed from post",
                      "\u0627\u0633\u062a\u0642\u0627\u0644\u0629 \u0645\u062d\u0627\u0641\u0638 \u0645\u0635\u0631\u0641 \u0644\u064a\u0628\u064a\u0627"[:0] + "\u0627\u0633\u062a\u0642\u0627\u0644 \u0645\u062d\u0627\u0641\u0638 \u0645\u0635\u0631\u0641 \u0644\u064a\u0628\u064a\u0627 \u0627\u0644\u0645\u0631\u0643\u0632\u064a",
                      "\u0645\u062c\u0644\u0633 \u0627\u0644\u0646\u0648\u0627\u0628 \u064a\u0642\u064a\u0644 \u0645\u062d\u0627\u0641\u0638 \u0645\u0635\u0631\u0641 \u0644\u064a\u0628\u064a\u0627",
                      "\u0625\u0642\u0627\u0644\u0629 \u0645\u062d\u0627\u0641\u0638 \u0645\u0635\u0631\u0641 \u0644\u064a\u0628\u064a\u0627 \u0627\u0644\u0645\u0631\u0643\u0632\u064a", "\u0639\u0627\u062c\u0644 | \u0625\u0642\u0627\u0644\u0629 \u0645\u062d\u0627\u0641\u0638 \u0645\u0635\u0631\u0641 \u0644\u064a\u0628\u064a\u0627 \u0627\u0644\u0645\u0631\u0643\u0632\u064a", "#\u0639\u0627\u062c\u0644: \u0627\u0633\u062a\u0642\u0627\u0644\u0629 \u0645\u062d\u0627\u0641\u0638 \u0627\u0644\u0645\u0635\u0631\u0641 \u0627\u0644\u0645\u0631\u0643\u0632\u064a"],
        'fed_back': ["US Fed resumes transactions with Libya's central bank", "Fed lifts suspension on Libya central bank dollar access",
                     "Washington restores dollar access for Libya's central bank",
                     "Fed ends suspension of dollar dealings with Libya central bank", "US lifts ban on dollar transfers to Libya's central bank",
                     "Fed lifts block on Libya central bank", "US unfreezes Libya central bank accounts", "Libya's central bank regains access to dollars",
                     "Federal Reserve resumes dollar transfers to Libya", "US ends freeze on Libya's central bank"],
    },
    'lebanon': {
        'head_left': ["Lebanon's central bank governor Karim Souaid resigns", "Souaid quits as Banque du Liban governor",
                      "Cabinet dismisses BDL governor Karim Souaid", "Lebanon fires central bank governor Souaid",
                      "\u0627\u0633\u062a\u0642\u0627\u0644 \u062d\u0627\u0643\u0645 \u0645\u0635\u0631\u0641 \u0644\u0628\u0646\u0627\u0646 \u0643\u0631\u064a\u0645 \u0633\u0639\u064a\u062f",
                      "\u0627\u0644\u062d\u0643\u0648\u0645\u0629 \u062a\u0642\u064a\u0644 \u062d\u0627\u0643\u0645 \u0645\u0635\u0631\u0641 \u0644\u0628\u0646\u0627\u0646",
                      "\u0627\u0633\u062a\u0642\u0627\u0644\u0629 \u062d\u0627\u0643\u0645 \u0645\u0635\u0631\u0641 \u0644\u0628\u0646\u0627\u0646 \u0643\u0631\u064a\u0645 \u0633\u0639\u064a\u062f", "\u0639\u0627\u062c\u0644: \u0627\u0633\u062a\u0642\u0627\u0644\u0629 \u062d\u0627\u0643\u0645 \u0645\u0635\u0631\u0641 \u0644\u0628\u0646\u0627\u0646", "\u0625\u0642\u0627\u0644\u0629 \u062d\u0627\u0643\u0645 \u0645\u0635\u0631\u0641 \u0644\u0628\u0646\u0627\u0646 \u0643\u0631\u064a\u0645 \u0633\u0639\u064a\u062f"],
        'gap_law': ["Lebanon's parliament passes financial gap law", "Lebanese lawmakers approve gap law to repay depositors",
                    "Parliament adopts the financial gap law"],
    },
    'united_states': {
        'head_left': ["Trump fires Fed Chair Kevin Warsh", "Fed Chair Warsh resigns", "Kevin Warsh steps down as Fed chair",
                      "Trump ousts Warsh", "Warsh, Fed chair since May, resigns", "Trump removes Warsh as Fed chairman"],
        'cook_out': ["Trump fires Fed Governor Lisa Cook", "Lisa Cook resigns from Federal Reserve board",
                     "Trump removes Fed's Lisa Cook", "Fed Governor Cook steps down", "Trump dismisses Lisa Cook from Fed"],
    },
}
NO = {
    'libya': ["Fed ends dollar dealings with Libya central bank", "Fed resumes suspension of Libya central bank dealings",
              "US ends Libya bank's dollar access", "Fed restores freeze on Libya central bank", "Fed restores freeze on transfers to Libya",
              "Fed ends dollar transfers and restores freeze on Libya", "US reinstates Libya bank account freeze",
              "Treasury resumes ban on Libya central bank transactions", "Washington cancels dollar shipments to Libya",
              "Fed keeps Libya suspension", "US lifts travel ban on Libya", "US restores embassy access in Libya", "US eases restrictions on Libya oil firm", "US reinstates curbs on dollar access for Libya",
              "\u062f\u0639\u0648\u0627\u062a \u0644\u0625\u0642\u0627\u0644\u0629 \u0645\u062d\u0627\u0641\u0638 \u0645\u0635\u0631\u0641 \u0644\u064a\u0628\u064a\u0627 \u0627\u0644\u0645\u0631\u0643\u0632\u064a",
              "\u0631\u0641\u0636 \u0627\u0633\u062a\u0642\u0627\u0644\u0629 \u0645\u062d\u0627\u0641\u0638 \u0645\u0635\u0631\u0641 \u0644\u064a\u0628\u064a\u0627",
              "\u0639\u0627\u062c\u0644: \u0646\u0641\u064a \u0627\u0633\u062a\u0642\u0627\u0644\u0629 \u0645\u062d\u0627\u0641\u0638 \u0645\u0635\u0631\u0641 \u0644\u064a\u0628\u064a\u0627",
              "\u0625\u0642\u0627\u0644\u0629 \u0646\u0627\u0626\u0628 \u0645\u062d\u0627\u0641\u0638 \u0645\u0635\u0631\u0641 \u0644\u064a\u0628\u064a\u0627",
              "\u0627\u0633\u062a\u0642\u0627\u0644\u0629 \u0645\u062d\u0627\u0641\u0638 \u0645\u0635\u0631\u0641 \u0644\u064a\u0628\u064a\u0627 \u0645\u0631\u0641\u0648\u0636\u0629",
              "\u0647\u0644 \u0625\u0642\u0627\u0644\u0629 \u0645\u062d\u0627\u0641\u0638 \u0645\u0635\u0631\u0641 \u0644\u064a\u0628\u064a\u0627 \u0642\u0627\u0646\u0648\u0646\u064a\u0629",
              "Libya's eastern parliament approves central bank governor's resignation, urges talks",
              "UN envoy warns on Libya central bank governor row", "Libya's central bank governor denies resignation reports",
              "Libya's central bank suspends letters of credit", "Fed suspends transactions with Libya's central bank",
              "Libya's central bank governor suspends official over fraud", "US could restore dollar access to Libya's central bank",
              "Libya calls on Fed to lift suspension on central bank", "Libya's central bank governor fires deputy",
              "Abu Khazam replaces board members at Libya central bank", "Former Libya central bank governor Kabir arrested",
              "Libya central bank governor's aide arrested", "Libya's Issa replaced as central bank governor two months ago",
              "\u0645\u0637\u0627\u0644\u0628 \u0628\u0625\u0642\u0627\u0644\u0629 \u0645\u062d\u0627\u0641\u0638 \u0645\u0635\u0631\u0641 \u0644\u064a\u0628\u064a\u0627",
              "\u0645\u062d\u0627\u0641\u0638 \u0645\u0635\u0631\u0641 \u0644\u064a\u0628\u064a\u0627 \u064a\u0646\u0641\u064a \u0627\u0633\u062a\u0642\u0627\u0644\u062a\u0647"],
    'lebanon': ["\u062d\u0632\u0628 \u0627\u0644\u0644\u0647 \u064a\u0637\u0627\u0644\u0628 \u0628\u0625\u0642\u0627\u0644\u0629 \u062d\u0627\u0643\u0645 \u0645\u0635\u0631\u0641 \u0644\u0628\u0646\u0627\u0646", "\u0646\u0641\u064a \u0627\u0633\u062a\u0642\u0627\u0644\u0629 \u062d\u0627\u0643\u0645 \u0645\u0635\u0631\u0641 \u0644\u0628\u0646\u0627\u0646", "\u0634\u0627\u0626\u0639\u0627\u062a \u0627\u0633\u062a\u0642\u0627\u0644\u0629 \u062d\u0627\u0643\u0645 \u0645\u0635\u0631\u0641 \u0644\u0628\u0646\u0627\u0646", "\u0627\u0633\u062a\u0642\u0627\u0644\u0629 \u062d\u0627\u0643\u0645 \u0645\u0635\u0631\u0641 \u0644\u0628\u0646\u0627\u0646 \u0627\u0644\u0633\u0627\u0628\u0642 \u0631\u064a\u0627\u0636 \u0633\u0644\u0627\u0645\u0629", "\u0627\u0633\u062a\u0642\u0627\u0644\u0629 \u062d\u0627\u0643\u0645 \u0645\u0635\u0631\u0641 \u0644\u0628\u0646\u0627\u0646 \u063a\u064a\u0631 \u0645\u0637\u0631\u0648\u062d\u0629",
                "Hezbollah supporters block Lebanon's central bank as protests expand", "Hezbollah calls for Souaid to resign",
                "Souaid refuses to resign", "Former Lebanon central bank governor Salameh arrested", "Ex-governor Riad Salameh released",
                "Souaid suspends exchange licenses", "Cabinet approves draft financial gap law", "Parliament committee approves gap law",
                "Parliament could pass gap law in January", "Lebanon parliament approves 2027 budget",
                "Souaid: central bank removed restrictions on withdrawals", "Souaid fired back at Hezbollah critics",
                "Salam replaces minister after Souaid remarks", "Souaid replaces Mansouri as governor of central bank of Lebanon",
                "\u062d\u0632\u0628 \u0627\u0644\u0644\u0647 \u064a\u0637\u0627\u0644\u0628 \u0628\u0625\u0642\u0627\u0644\u0629 \u062d\u0627\u0643\u0645 \u0645\u0635\u0631\u0641 \u0644\u0628\u0646\u0627\u0646",
                "\u0639\u0648\u0646 \u0627\u0633\u062a\u0642\u0628\u0644 \u062d\u0627\u0643\u0645 \u0645\u0635\u0631\u0641 \u0644\u0628\u0646\u0627\u0646 \u0643\u0631\u064a\u0645 \u0633\u0639\u064a\u062f"],
    'united_states': ["Trump 'disappointed so far' with Fed's Warsh", "Trump threatens to fire Warsh", "Could Trump fire Fed Chair Warsh?",
                      "Trump says he would like to fire Lisa Cook", "White House holds hearing on Fed Governor Lisa Cook",
                      "Supreme Court blocks Trump from firing Fed's Cook", "Warsh won't resign, says Fed independence matters",
                      "Trump removes tariffs as Warsh warns on inflation", "Warsh replaced Powell as Fed chair in May",
                      "Fed Chair Warsh suspends bank stress tests", "Fed Chair Warsh fires back at critics", "Trump fires Fed chair critic",
                      "Tim Cook steps down as Apple CEO", "Tim Cook resigns; Fed holds rates", "Fed raises rates for second time under Warsh",
                      "Powell steps down from Fed board", "Fed removes Cook speech from calendar", "Trump fires labor chief, praises Warsh",
                      "Warsh dismisses recession talk", "Warsh dismissed concerns about independence", "Fed Chair Warsh removed key phrase from statement",
                      "Trump to get recommendation on whether to remove Fed's Lisa Cook", "Stocks fall after Warsh fired up inflation hawks",
                      "Former Fed chair Powell dies", "Warsh suspended rate guidance", "Trump replaces Fed Chair Warsh's top aide"],
}
for country, sets in YES.items():
    for cid, heads in sets.items():
        for h in heads:
            check('%s should be %s: %s -> %s' % (country, cid, h, L.change_of(country, h)), L.change_of(country, h) == cid)
for country, heads in NO.items():
    for h in heads:
        check('%s should be nothing: %s -> %s' % (country, h, L.change_of(country, h)), L.change_of(country, h) is None)


def story(title, outlet, days=0, url='https://example.com/a'):
    return {'title': '%s - %s' % (title, outlet), 'url': url, 'published': (NOW - timedelta(days=days)).strftime('%a, %d %b %Y %H:%M:%S GMT')}


# One outlet is not enough, twice the same outlet is one, two outlets are.
h = 'Trump fires Fed Chair Kevin Warsh'
one = L.read_news('united_states', [story(h, 'Reuters'), story(h + ' today', 'Reuters')], None, NOW)
check('one outlet moves nothing', not one['changes'])
two = L.read_news('united_states', [story(h, 'Reuters'), story('Fed Chair Warsh resigns', 'BBC')], None, NOW)
check('two outlets', list(two['changes']) == ['head_left'] and two['changes']['head_left']['outlets'] == 2)
page = L.build('united_states', two, NOW)
check('the change leads and the text is marked as older', page['changes'] and page['older_text'] and page['review_due'])
kept = L.read_news('united_states', [], two, NOW + timedelta(days=30))
check('a change stays when the headlines fade', 'head_left' in kept['changes'])
old = dict(two, changes={'head_left': dict(two['changes']['head_left'], date='2026-12-20')})
check('a change from before the review goes', not L.read_news('united_states', [], old, NOW)['changes'] and not L.build('united_states', old, NOW)['changes'])
ar = "\u0625\u0642\u0627\u0644\u0629 \u0645\u062d\u0627\u0641\u0638 \u0645\u0635\u0631\u0641 \u0644\u064a\u0628\u064a\u0627 \u0627\u0644\u0645\u0631\u0643\u0632\u064a"
before = [dict(story(ar, o), published='Thu, 22 Oct 2026 12:00:00 GMT') for o in ('Al Wasat', 'Reuters')]
check('the October resignation stays out', not L.read_news('libya', before, None, datetime(2026, 10, 23, tzinfo=timezone.utc))['changes'])
check('old and undated stories are out', not L.read_news('united_states', [story(h, 'Reuters', 20), dict(story(h, 'BBC'), published='')], None, NOW)['news'])

# Headlines: newest first, three outlets, English before Arabic, on the bank only, safe links only.
rows = L.read_news('lebanon', [
    story('Souaid meets president', 'L\'Orient Today', 2), story('Lebanon central bank keeps pound stable', 'Reuters', 1),
    story('Lebanon central bank keeps pound steady', 'Reuters', 0), story('Beirut weather', 'BBC', 0),
    story('\u062d\u0627\u0643\u0645 \u0645\u0635\u0631\u0641 \u0644\u0628\u0646\u0627\u0646 \u064a\u0644\u062a\u0642\u064a \u0648\u0641\u062f\u0627', 'Al-Modon', 0),
    story('Souaid speaks', 'Bad', 0, 'javascript:alert(1)')], None, NOW)['news']
check('headlines shown', [r['outlet'] for r in rows] == ['Reuters', "L'Orient Today", 'Al-Modon'])

# Old stories that Google News dated this week (the first live read, Dec 28 2026).
OLD = [('libya', "Libya central bank 'suspends all operations' after official abducted", 'Manila Standard'),
       ('libya', "Libya central bank 'suspends all operations' after official abducted", 'Reuters'),
       ('lebanon', "Lebanon\u2019s foreign reserves reach \u2018red line\u2019: Central bank chief", 'Yeni Safak English'),
       ('lebanon', "Lebanon's central bank governor Riad Salameh resigns", 'AP News'), ('united_states', 'Fed Chair Powell steps down', 'CNN'),
       ('united_states', 'Forget Trumpflation! Fed Chair Kevin Warsh has a new worry', 'The Motley Fool')]
for c, h, o in OLD:
    check('old or unknown: %s (%s)' % (h, o), not L.read_news(c, [story(h, o)], None, NOW)['news'])
    stored = {'news': [{'headline': h, 'outlet': o, 'url': 'https://x.y', 'date': '2026-12-28', 'language': 'English'}], 'changes': {}}
    check('stored: %s (%s)' % (h, o), not L.build(c, stored, NOW)['news'])
for c, h, o in [('libya', 'Libya burns through reserves as US Fed cuts off its central bank from two-thirds of them', 'EnterpriseAM'),
                ('united_states', "Trump calls Federal Reserve the 'biggest' enemy of the US, ahead of China and Russia, as he demands rate cuts", 'Yahoo Finance Singapore'),
                ('lebanon', '\u0645\u0635\u0631\u0641 \u0644\u0628\u0646\u0627\u0646 \u064a\u062c\u0645\u062f \u0623\u0635\u0648\u0644', '\u0627\u0644\u0634\u0631\u0642 \u0627\u0644\u0623\u0648\u0633\u0637')]:
    check('shown: %s' % h, len(L.read_news(c, [story(h, o)], None, NOW)['news']) == 1)
for o in ('Reuters', 'reuters.com', 'BBC News', 'AP News', 'The Guardian', "L'Orient Today", 'L\u2019Orient Today', 'Bloomberg.com', 'The National', 'Libya Herald', 'PBS NewsHour', 'WSJ'):
    check('known: ' + o, L.known_outlet(o))
for o in ('Manila Standard', 'Yeni Safak English', 'ClashReport', 'The Motley Fool', 'The National Interest', 'Time Out Beirut', 'BBC Knowledge Hub Fake', ''):
    check('unknown: ' + o, not L.known_outlet(o))
two = L.read_news('libya', [story('Libyan central bank governor sacked by parliament', 'Paper A'), story("Libya's central bank governor Abu Khazam resigns", 'Paper B')], None, NOW)
check('a change needs outlets that we know', not two['changes'])
two = L.read_news('libya', [story('Libyan central bank governor sacked by parliament', 'Reuters'), story("Libya's central bank governor Abu Khazam resigns", 'AP News')], None, NOW)
check('two known outlets make a change', 'head_left' in two['changes'])

# Dates
us = L.build('united_states', None, datetime(2026, 12, 28, tzinfo=timezone.utc))
check('term and next decision', '1,240 days left' in us['facts'] and 'Jan 27, 2027' in us['facts'] and not us['review_due'])
late = L.build('united_states', None, datetime(2027, 1, 28, tzinfo=timezone.utc))
check('a passed decision asks for a review', late['review_due'] and 'Mar 17, 2027' in late['facts'])
check('no dates left', '{' not in L.build('united_states', None, datetime(2031, 1, 1, tzinfo=timezone.utc))['facts'])
check('unknown country', L.build('atlantis') is None)

# Page text: every line complete, short sentences, safe links, no pronoun guess.
for k, line in L.LINES.items():
    text = [line['topline'], re.sub(r'\{[^}]*\}', '', line['facts'])] + [t for _, t in line['why']] + line['reported'] + line['watch']
    check(k + ' has three places', [w for w, _ in line['why']] == ['At home', 'In the region', 'In the world'])
    for t in text:
        for s in re.split(r'(?<=[.?!])\s+(?=[A-Z])', re.sub(r'\([^)]*\)', '', t)):
            check('%s long sentence (%d): %s' % (k, len(s.split()), s), len(s.split()) <= 26)
        check('%s pronoun: %s' % (k, t), not re.search(r'\b(he|she|his|her|him)\b', t, re.I))
        check('%s dash: %s' % (k, t), '\u2014' not in t and '\u2013' not in t)
    check(k + ' links', all(re.match(r'https://[^"\'<>\s]+$', u) for _, u in line['sources']))
    check(k + ' no level', 'does not change' in line['note'])

feed = b'<rss><channel><item><title>A - B</title><link>https://x.y/z</link><pubDate>Mon, 28 Dec 2026 10:00:00 GMT</pubDate></item></channel></rss>'
check('feed', L.parse_feed(feed) == [{'title': 'A - B', 'url': 'https://x.y/z', 'published': 'Mon, 28 Dec 2026 10:00:00 GMT'}])
try:
    L.parse_feed(b'<html><body/></html>')
    check('a web page is not a feed', False)
except ValueError:
    pass

# A failed read keeps what is stored, and an unreadable store is never written over.
calls = []
L._MEMORY.clear()
L._fetch, L._redis = (lambda c: ([], 0)), (lambda cmd: calls.append(cmd[0]) or (True, None))
L.refresh('libya')
check('no search worked: nothing written', 'SET' not in calls)
L._fetch, L._redis = (lambda c: ([], 2)), (lambda cmd: calls.append(cmd[0]) or (False, None))
L.refresh('libya')
check('store unreadable: nothing written', 'SET' not in calls)

if bad:
    print('\n'.join(bad))
    sys.exit('%d checks failed' % len(bad))
print('central bank lines: all checks passed')

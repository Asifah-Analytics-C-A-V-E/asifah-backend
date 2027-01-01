# Hidden explosives inside Lebanon (lebanon_weapons_watch.py): headlines, whole events, and a whole Lebanon scan.
# Run: python3 -I tests/test_lebanon_weapons_watch.py
import json, os, sys
from datetime import datetime, timedelta, timezone
HERE = os.path.dirname(os.path.abspath(__file__))
sys.path[:0] = [os.path.dirname(HERE), HERE]
sys.dont_write_bytecode = True
import test_lebanon_l5_scan as T
import lebanon_weapons_watch as W
RT, check, NOW = T.RT, T.check, datetime.now(timezone.utc)

for line in open(os.path.join(HERE, 'lebanon_weapons_headlines.txt'), encoding='utf-8'):
    if line.strip() and line[0] != '#':
        family, must, head = [x.strip() for x in line.rstrip('\n').split('|', 2)]
        r = W.read(head.lstrip('*'), 'MTV Lebanon' if 'منع فوج' in head else '')
        check('%s: %s' % (family, head), (r['family'] if r else '-') == family and {c for c in must.split(',') if c} <= set(r['claims'] if r else ()), r)


def rep(head, outlet, hours=6, own=True, telegram=False):
    url = 'https://t.me/x/1' if telegram else 'https://%s.example/a' % outlet.replace(' ', '').lower() if own else 'https://news.google.com/rss/articles/x'
    return W.report(head, url, NOW - timedelta(hours=hours), ('telegram @' if telegram else '') + outlet.lower(), outlet)


def show(*reports):
    return W.state(W.keep([], reports, NOW), NOW)


def row(s, claim):
    return next((c for e in s.get('events', []) for c in e['claims'] if c['claim'] == claim), {})


BLASTS = [rep('Blasts rock Beirut\'s southern suburbs, large fire seen', 'Reuters'), rep('Explosions in south Beirut caused by factory chemical reaction, Hezbollah says', 'Arab News')]
DENIAL = [rep('Israel denies strike on Beirut suburbs after fire triggers explosions', 'Business Standard'), rep("Israeli army says did not conduct 'any strikes overnight' in Beirut", 'Naharnet', own=False)]
KEPT = [rep('منع فوج الهندسة من معاينة موقع انفجار مخزن أسلحة ومفرقعات', 'MTV Lebanon', 4),
        rep('مصدر عسكري لـ"الجديد": فوج الهندسة في الجيش اللبناني حاول الدخول إلى موقع الانفجار في الضاحية من دون أن يتمكن من المباشرة بمهامه', 'Al Jadeed', 5)]
IN = [rep('Lebanese army engineers enter blast site in Beirut\'s southern suburbs', 'Naharnet', 1), rep('فوج الهندسة يدخل موقع الانفجار في الضاحية', 'LBCI', 1)]

s = show(*BLASTS + DENIAL + KEPT)
ev = s['events'][0]
check('Dec 28: one card, for a site in the southern suburbs', s['on'] and len(s['events']) == 1 and ev['kind'] == 'site' and 'suburbs' in ev['area'], s)
check('... the cause is not called confirmed', 'cause is not confirmed' in s['short'] and row(s, 'accident')['label'] == 'claimed', s['short'])
check('... Hizballah, not Israel, is the source for the fire', row(s, 'accident')['who'] == 'Hizballah', row(s, 'accident'))
check('... Israel is the source for "not a strike"', row(s, 'not_strike')['who'] == 'Israel' , row(s, 'not_strike'))
check('... one outlet reports a weapons store and names no source: not confirmed', row(s, 'depot')['label'] == 'not confirmed' and 'MTV Lebanon' in row(s, 'depot')['who'], row(s, 'depot'))
check('... two outlets report that the engineers were kept out: confirmed', row(s, 'kept_out')['label'] == 'confirmed', row(s, 'kept_out'))
check('... the first line: nobody has proved the cause, and the state could not check',
      s['answer'] == 'Nobody has proved what exploded. The larger question is why the state could not check at once.', s['answer'])
says = ' '.join(ev['targets'])
check('... who could be a target: Israeli forces, or officials as a marked reading, and no report names one',
      'Israeli forces. Hizballah said that the explosives in the truck' in says and "officials who push for disarmament would have the most to fear. This is Asifah's reading" in says
      and 'No report that this page reads names a target' in says and not row(s, 'car'), ev['targets'])
bare = show(*BLASTS + DENIAL)
check('no report of a blocked site: the first line does not ask why the state could not check', bare['answer'] == 'Nobody has proved what exploded.', bare['answer'])
check('... and with no report of weapons there is no part on targets', bare['events'][0]['targets'] == [] and "stood under" not in ' '.join(bare['events'][0]['why']), bare['events'][0])
done = show(*BLASTS + DENIAL + KEPT + [rep('Lebanese army confirms weapons depot caused Beirut suburb blast', 'Reuters', 1)])
check('the army confirms a cause: the first line names it, and no longer says that nobody has proved it',
      done['answer'].startswith('The Lebanese army says that weapons or explosives were stored there.') and 'the state names a cause' in done['short'], done['answer'])
early = show(*BLASTS + DENIAL + KEPT + [rep('Army says preliminary investigations suggest Dahiyeh blasts caused by fire', 'Naharnet', 2)])
check('a first statement by the army is not proof', early['answer'].startswith('Nobody has proved'), early['answer'])
maybe = show(*BLASTS + DENIAL + [rep('Lebanese army does not rule out car bomb in Beirut suburb blast', 'Naharnet', 2)])
check('"does not rule out a car bomb": possible, not a claim by the army', row(maybe, 'car').get('label') == 'not confirmed', row(maybe, 'car'))
for head, claim, who in (('Hezbollah MP: shoe factory chemicals caused Beirut blast', 'accident', 'hizballah'), ('Hezbollah MP Ibrahim al-Moussawi: factory fire caused Beirut blasts', 'accident', 'hizballah'),
                         ('MP from Hezbollah says factory fire caused Beirut blast', 'accident', 'hizballah'), ("Plot to assassinate Lebanon's prime minister foiled, army says", 'plot', 'army'),
                         ('Lebanese army says it foiled plot to kill judge', 'plot', 'army'), ('Plot to kill Lebanese minister foiled, security source says', 'plot', 'source'),
                         ('Interior minister says plot to assassinate Lebanese officials foiled', 'plot', 'government'), ('الجيش: إحباط مخطط لاغتيال رئيس الحكومة نواف سلام', 'plot', 'army'),
                         ('إحباط مخطط لاغتيال رئيس الحكومة نواف سلام', 'plot', ''), ('Israel denies strike on Beirut suburbs after fire triggers explosions', 'accident', ''),
                         # another country's army, government or source is never Lebanon's
                         ('Israeli army says did not conduct any strikes overnight in Beirut', 'not_strike', 'israel'), ("Israeli army says did not conduct 'any strikes overnight' in Beirut", 'not_strike', 'israel'),
                         ('IDF says it did not strike Beirut suburb', 'not_strike', 'israel'), ("Israel's army: no strikes in Beirut", 'not_strike', 'israel'),
                         ('الجيش الإسرائيلي ينفي شن غارات على بيروت', 'not_strike', 'israel'), ('جيش الاحتلال: لم نشن غارات على الضاحية', 'not_strike', 'israel'), ('جيش العدو الإسرائيلي ينفي شن غارات على الضاحية', 'not_strike', 'israel'),
                         ('الجيش اللبناني: لا غارات على الضاحية', 'not_strike', 'army'), ('Lebanese army says Beirut blast was not an Israeli strike', 'not_strike', 'army'),
                         ("Israeli government says Hezbollah weapons depot caused Beirut blast", 'depot', 'israel'), ("Israel's prime minister says Beirut blast was at Hezbollah arms depot", 'depot', 'israel'),
                         ('Israeli defense minister says Beirut blast was at Hezbollah arms depot', 'depot', 'israel'), ('Netanyahu says Beirut blast was at Hezbollah weapons depot', 'depot', 'israel'),
                         ('Beirut blast was at Hezbollah arms depot, Israeli security source says', 'depot', 'israel'), ('مصدر أمني إسرائيلي: انفجار الضاحية في مخزن أسلحة لحزب الله', 'depot', 'israel'),
                         ('وزير الدفاع الإسرائيلي: انفجار الضاحية في مخزن أسلحة', 'depot', 'israel'), ('رئيس الحكومة الإسرائيلية يعلن أن انفجار الضاحية وقع في مخزن أسلحة', 'depot', 'israel'),
                         ('Trump says Beirut blast was at Hezbollah arms depot', 'depot', 'foreign'), ('US president says Beirut blast was at Hezbollah arms depot', 'depot', 'foreign'),
                         ('US official says Hezbollah arms depot exploded in Beirut', 'depot', 'foreign'), ('Syrian army says Hezbollah arms depot exploded in Beirut', 'depot', 'foreign'),
                         ('الرئيس الأميركي يعلن أن انفجار الضاحية وقع في مخزن أسلحة', 'depot', 'foreign'),
                         ('Lebanese foreign minister says Beirut blast was at Hezbollah arms depot', 'depot', 'government'), ("Lebanon's foreign minister says weapons depot caused Beirut blast", 'depot', 'government'),
                         ('وزير الخارجية اللبناني: مخزن أسلحة سبب انفجار الضاحية', 'depot', 'government'), ('US says Beirut blast was at Hezbollah arms depot', 'depot', 'foreign'),
                         ('US-backed Lebanese government says weapons depot caused Beirut blast', 'depot', 'government'), ('UN envoy says weapons depot caused Beirut blast', 'depot', 'foreign'),
                         ('Iranian foreign minister says plot to assassinate Lebanese officials foiled', 'plot', 'foreign'),
                         ('MP Adib Abdel Massih says explosives were stored in Beirut suburb building that blew up', 'depot', 'lawmaker')):
    got = (W.read(head) or {'by': {}})['by'].get(claim)
    check('who says it: %s -> %s' % (head, who or 'no one named'), got == who, W.read(head))
check('... it sets no level, and it says so', s['level_effect'] == 'none' and 'sets no level' in s['level_note'])
s2 = show(*BLASTS + DENIAL + KEPT + IN)
check('later the engineers get in: the text says both, in order', 'kept out at first' in s2['events'][0]['detail'] and 'entered the site' in s2['events'][0]['detail'], s2['events'][0]['detail'])
s3 = show(*BLASTS + DENIAL + [rep('Car bomb may have exploded early in Beirut\'s southern suburbs, unconfirmed reports say', 'The National')])
check('a car bomb "may have exploded": on the page as not confirmed', row(s3, 'car').get('label') == 'not confirmed' and 'possible, not proved' in row(s3, 'car')['note'], row(s3, 'car'))
s4 = show(*BLASTS + DENIAL + [rep('Car bomb exploded early in Beirut\'s southern suburbs', 'rumors', telegram=True), rep('Was it a car bomb? The Beirut suburb blast', 'The961')])
r = W.read('Blasts rock Beirut suburbs as Hezbollah mourns commander killed in Israeli strike')
check('the blasts are not mixed with the strike of two days before', r and r['family'] == 'site' and 'strike' not in r['claims'], r)
r = W.read('Explosions in Beirut suburb two days after Israeli strike killed Hezbollah chief of staff')
check('... nor here', r and r['family'] == 'site' and 'strike' not in r['claims'], r)
r = W.read('Israeli strike kills Hezbollah commander in Beirut suburb, explosions heard')
check('... and a real strike with explosions is still a strike', r and r['claims'] == ['strike'], r)
r = W.read("Hezbollah's account of a shoe factory fire turned explosion in Beirut fails to convince")
check('an outlet that doubts an account does not make that claim', r and r['question'], r)
check('Arabic vowel marks do not hide a report', 'accident' in W.read('الجيش: حريق تسبّب بانفجارات حيّ ماضي')['claims'])
for head, claim in (('Hezbollah denies explosion in munitions warehouse in Beirut suburb', 'depot'), ('Hezbollah denies weapons depot caused Beirut blast', 'depot'), ('Hezbollah denies blocking army from entering Beirut blast site', 'kept_out'),
                    ('حزب الله ينفي وجود مخزن أسلحة في موقع انفجار الضاحية', 'depot'), ('Lebanese army denies car bomb caused Beirut blast', 'car')):
    r = W.read(head)
    check('a denial is not the claim: ' + head, not r or claim not in r['claims'], r)
check('... and it is shown as what it is', W.read('Hezbollah denies weapons depot caused Beirut blast')['by'].get('no_depot') == 'hizballah')
r = W.read('Hezbollah denies strike, says weapons depot exploded in Beirut suburb')
check('... a denial of something else leaves the claim', r and 'depot' in r['claims'], r)
r = W.read('مصادر: مجموعات تستعد لتنفيذ سلسلة اغتيالات في لبنان ضد سياسيين')
check('"to carry out" is not "to deny" in Arabic', not r or 'no_plot' not in r['claims'], r)
for head in ('Israeli army enters building in south Lebanon', 'Israeli troops inspect site in south Lebanon after blast', 'Israeli prosecutor opens investigation into Beirut blast'):
    r = W.read(head)
    check('Israel acts, not the Lebanese state: ' + head, not r or not {'got_in', 'probe'} & set(r['claims']), r)
for head in ('Syria seizes explosives bound for Lebanon', 'Syrian army finds explosives near Lebanon border', 'Kuwait foils plot, seizes explosives linked to Hezbollah', 'Jordan seizes explosives sent by Hezbollah from Lebanon'):
    check('another state finds explosives, not Lebanon: ' + head, not W.read(head) or W.read(head)['family'] != 'found', W.read(head))
foe = show(*BLASTS + DENIAL + KEPT + [rep('Israeli army confirms Hezbollah weapons depot caused Beirut suburb blast', 'Reuters', 1), rep('US president confirms Hezbollah arms depot exploded in Beirut', 'AP', 1)])
check('Israel or the US "confirms" a cause: a claim, not proof by the state', foe['answer'].startswith('Nobody has proved') and row(foe, 'depot')['label'] == 'claimed'
      and 'army' not in row(foe, 'depot')['who'] and 'Israel' in row(foe, 'depot')['who'] and 'a foreign official' in row(foe, 'depot')['who'], row(foe, 'depot'))
check('a car bomb only on Telegram, or only as a question: not on the page', s4['on'] and not row(s4, 'car'), row(s4, 'car'))
old = rep('الضاحية: الحزب رفض دخول الجيش ولبنان تبلغ', 'Kataeb', 3, own=False)
s5 = show(*BLASTS + DENIAL + [old])
check('one report with only Google\'s date (an old story can come back): its claim stays off', s5['on'] and not row(s5, 'kept_out'), row(s5, 'kept_out'))

s6 = show(*BLASTS + DENIAL + [rep('مصدران أمنيان لبنانيان: 3 غارات إسرائيلية على الضاحية الجنوبية لبيروت ومصدر عسكري إسرائيلي ينفي', 'Al Mamlaka TV')])
check('a first report of a strike: named as a claim by a source, with the denial next to it', row(s6, 'strike')['label'] == 'claimed' and 'unnamed source' in row(s6, 'strike')['who'] and 'den' in row(s6, 'strike')['note'], row(s6, 'strike'))
check('one outlet: no card', not show(BLASTS[0], KEPT[0])['on'] or len({BLASTS[0]['outlet'], KEPT[0]['outlet']}) == 2)
check('the same story in one newsroom twice: no card', not show(KEPT[0], rep('MTV: army kept from blast site in Dahiyeh, arms depot suspected', 'MTV Lebanon (EN)'))['on'])
check('all links from Google: no card', not show(*[dict(r, own=False) for r in BLASTS + DENIAL])['on'])
check('Telegram only: no card', not show(rep('Explosion at Hezbollah arms depot in Dahiyeh', 'a', telegram=True), rep('Blast at weapons store in Beirut suburb', 'b', telegram=True))['on'])
check('eight days old: no card', not show(*[dict(r, pub=(NOW - timedelta(days=8)).isoformat()) for r in BLASTS + DENIAL + KEPT])['on'])
for name, reports in {
    'a gas explosion': [rep('Gas cylinder explosion kills three in Tripoli restaurant', 'Naharnet'), rep('Three dead in Tripoli gas blast', 'LBCI'), rep('انفجار قارورة غاز في طرابلس', 'NNA')],
    'a fuel tank': [rep('Fuel tank explosion kills 28 in Akkar, north Lebanon', 'Reuters'), rep('Lebanon: tanker blast in Akkar leaves dozens burned', 'BBC')],
    'a fireworks warehouse': [rep('Fireworks warehouse explosion in Sidon injures five', 'Naharnet'), rep('انفجار مستودع مفرقعات في صيدا', 'LBCI')],
    'a factory fire': [rep('Factory fire in Beirut suburb under control after blasts', 'Naharnet'), rep('حريق كبير في معمل في الضاحية', 'LBCI')],
    'an Israeli strike on a weapons store': [rep('Israel strikes Hezbollah weapons depot in Beirut suburb', 'Reuters'), rep('Israeli airstrike hits arms depot in Dahiyeh', 'AP'), rep('Explosions heard as Israeli strikes hit Beirut suburb', 'BBC')],
    'the port blast anniversary': [rep('Beirut port blast: families mark anniversary', 'Reuters'), rep('ذكرى انفجار مرفأ بيروت', 'NNA')],
    'the court case over the October truck': [rep('Judicial Council opens hearing in Dahr al-Baidar explosives case', 'Naharnet'), rep('المجلس العدلي يتسلم ملف متفجرات ضهر البيدر', 'NNA')],
    'explosives that Israeli forces find': [rep('IDF finds explosives and weapons cache in south Lebanon tunnel', 'Times of Israel'), rep('Israeli troops seize explosives in south Lebanon', 'JPost')],
    'a car bomb in Damascus': [rep('Car bomb explodes in Damascus, kills two', 'Reuters'), rep('انفجار سيارة مفخخة في دمشق', 'Al Jadeed')],
    'a blocked UN patrol': [rep('Residents block UNIFIL patrol from entering village in south Lebanon', 'Naharnet'), rep('الأهالي يمنعون دورية لليونيفيل من الدخول إلى بلدة جنوبية', 'NNA')],
}.items():
    check('no card for ' + name, not show(*reports)['on'], show(*reports).get('answer'))

# Jan 1 2027: reports of other events were listed under the blasts in Beirut's suburbs
OTHERS = [rep('انفجار درون اسرائيلية انتحارية على طريق عام شوكين - ميفدون في محيط سنتر درويش', 'Elnashra', 1), rep('Hezbollah Supporter Dies As Grenade Explodes In Beirut', 'Kurdistan24', 1),
          rep('انفجار في مبنى في بلدة عين عرب اللبنانية', 'Al Jadeed', 1)]
mixed, alone = show(*BLASTS + DENIAL + KEPT + OTHERS), show(*BLASTS + DENIAL + KEPT)
text = json.dumps(mixed, ensure_ascii=False)
check('a drone in the south, a grenade and a blast in another town: not on the Beirut card', mixed['on'] and len(mixed['events']) == 1 and not any(w in text for w in ('شوكين', 'Grenade', 'عين عرب')), text[:300])
check('... and the card reads the same as without them', {k: v for k, v in mixed.items()} == {k: v for k, v in alone.items()})
# Jan 1 2027, after the first fix: two more, in Arabic. A bomb in the hand of a man at a clash, and explosions in Iran.
MORE = [rep('مصدر: انفجار قنبلة بيد مناصر لحزب الله خلال مواجهات مع القوى الأمنية في بيروت', 'Elaph', 1),
        rep('هنا لبنان انفجارات تهز إيران مع انطلاقة 2027... واشنطن تنفي وترامب يدرس خياراته العسكرية', 'Howl.Link', 1)]
check('a bomb in a hand at a clash, and explosions in Iran: the card reads the same as without them', show(*BLASTS + DENIAL + KEPT + MORE) == alone)
for head, want in (('Bomb explodes in hand of Hezbollah supporter during clashes in Beirut', None), ('إلقاء قنبلة على مركز للقوات اللبنانية في زحلة', None), ('Lebanon 24: explosions rock Tehran', None),
                   ('انفجارات تهز الضاحية الجنوبية لبيروت', 'site'), ('انفجار قنبلة في الضاحية الجنوبية لبيروت', 'site'), ('Explosions rock Beirut suburb as Israel denies strike', 'site'),
                   ('Hezbollah says explosion in Dahiyeh has no link to Iran', 'site')):
    got = W.read(head, 'X')
    check('%s: %s' % (want, head), (got or {}).get('family') == want, got)
check('... a report with no place still joins it', 'Fox News' in json.dumps(show(*BLASTS + DENIAL + KEPT + [rep('Hezbollah blamed a shoe factory, but its drone site blew up, Fox News reports', 'Inquisitr', 1)])))
s = show(rep('Blast at Hezbollah weapons depot in south Lebanon', 'AP'), rep('انفجار مستودع ذخيرة لحزب الله في بلدة عين عرب', 'NNA'))
check('a blast outside Beirut: a report that names only the town still counts for it', s['on'] and s['events'][0]['outlets'] == 2, s)

# The next events of this kind
s = show(rep('Six Lebanese soldiers killed in blast at Hezbollah weapons depot near Tyre', 'AP'), rep('انفجار مستودع ذخيرة لحزب الله قرب صور', 'NNA'))
check('a blast at an arms depot in the south: a card for that place', s['on'] and s['events'][0]['area'] == 'south Lebanon' and row(s, 'depot'), s)
s = show(rep('Lebanese army seizes 300 kg of explosives in Bekaa truck', 'Naharnet'), rep('الجيش يضبط كمية من المتفجرات في البقاع', 'NNA'))
check('explosives seized in the Bekaa: a card of its own kind', s['on'] and s['events'][0]['kind'] == 'found' and 'the Bekaa' in s['short'], s)
s = show(rep('Lebanese army defuses booby-trapped car in Baalbek', 'Naharnet'), rep('تفكيك سيارة مفخخة في بعلبك', 'LBCI'))
check('a rigged car defused', s['on'] and 'rigged vehicle' in s['short'], s)
s = show(rep('Lebanon foils plot to assassinate Prime Minister Salam', 'Reuters'), rep('إحباط مخطط لاغتيال رئيس الحكومة نواف سلام', 'LBCI'), rep('Hezbollah denies plot to assassinate Lebanese officials', 'AP'))
check('a plot against officials: a card, with the denial', s['on'] and s['events'][0]['kind'] == 'plot' and 'Hizballah denies it' in s['answer'], s)
s = show(rep('Hezbollah blocks army from searching building in Beirut suburb', 'LBCI'), rep('حزب الله يمنع الجيش من تفتيش مبنى في الضاحية', 'MTV Lebanon'))
check('the army kept from a building, no blast: a card that says so', s['on'] and 'kept from a site' in s['short'], s)

# In a whole scan
def art(head, outlet, hours=6):
    a = T.art(head, outlet, hours)
    return dict(a, url='https://%s.example/a%d' % (outlet.lower().replace(' ', ''), len(head)))
FEED = [art(r['title'], r['outlet_name']) for r in BLASTS + KEPT] + [art("Israel denies strike on Beirut suburbs after fire triggers explosions", 'Business Standard')]
base = T.scan(T.STRIKES)
check('no such news: the field is there, and off', base['weapons_watch']['on'] is False and not any('WEAPONS WATCH' in k for k in base['interpretation']['so_what']['key_indicators']))
real_scan_fetch = {'Lebanon explosives news': FEED}
def scan(articles, feed, keep=False):
    if not keep:
        T.store.clear()
    RT.fetch_lebanon_articles = lambda days=3: [dict(a) for a in articles]
    RT._fetch_rss = lambda url, name, n=20: [dict(a) for a in feed] if name == 'Lebanon explosives news' else []
    import contextlib, io
    with contextlib.redirect_stdout(io.StringIO()):
        return RT.run_rhetoric_scan()
r = scan(T.STRIKES, FEED)
check('the search finds the event: the card is on', r['weapons_watch']['on'], r['weapons_watch'])
check('... level, score, actors and level evidence are the same as without it',
      all(r.get(k) == base.get(k) for k in ('theatre_level', 'rhetoric_score', 'who_acted', 'total_articles'))
      and [e.get('title') for e in r.get('level_evidence') or []] == [e.get('title') for e in base.get('level_evidence') or []]
      and {k: v['statement_count'] for k, v in r['actors'].items()} == {k: v['statement_count'] for k, v in base['actors'].items()}, (r['theatre_level'], r['rhetoric_score']))
so = r['interpretation']['so_what']
check('... the key indicators and the watch list name it', so['key_indicators'][0].startswith('WEAPONS WATCH -- Explosion in') and so['watch_list'][0] == r['weapons_watch']['watch'], so['key_indicators'][:2])
check('... no signal is sent to other pages', not any('weapon' in str(x.get('category', '')) for x in r.get('top_signals') or []))
r = scan(T.STRIKES, [], keep=True)
check('the next scan misses the reports: the card stays, because the week is kept', r['weapons_watch']['on'])
json.dumps(r['weapons_watch'])
W_state, W.state = W.state, lambda *a, **k: 1 / 0
r = scan(T.STRIKES, FEED)
W.state = W_state
check('the reader fails: the scan goes on without the card', r['theatre_level'] == base['theatre_level'] and r['weapons_watch']['on'] is False)

print('%d failed' % T.fails)
sys.exit(1 if T.fails else 0)

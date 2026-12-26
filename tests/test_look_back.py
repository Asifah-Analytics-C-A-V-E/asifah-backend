"""Run: python tests/test_look_back.py   (no network, no Redis)"""
import os, sys
sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), '..'))
sys.dont_write_bytecode = True
from look_back import is_look_back, drop_look_backs

YES = """Top 10 events of Vietnam in 2026 selected by VNA
Vietnam's top ten news stories of 2026
Top 10 world events in 2026 - VietnamPlus
VNA selects ten outstanding events of Vietnam in 2026
2026 in review: Africa's coups and wars
Year in Review: How the war in Sudan spread - Al Jazeera
The year in pictures - AFP
2026 in photos: Gaza, Sudan, Ukraine
The biggest stories of 2026 in Asia
Looking back at 2026: China and Japan's worst year
A look back at the year in Haiti
Yearender: China-Vietnam ties grow in 2026 - Xinhua
Year-ender 2026: India's border tensions
Year End Review 2026: Ministry of Defence - PIB
10 stories that shaped Africa in 2026
Five conflicts that defined 2026
Moments that shook the world in 2026
2026: The year that was
How 2026 changed the Sahel
What we learned from 2026
Most read stories of 2026
2026's biggest news stories
Timeline of 2026
2026 Year in Review: How Khamenei's assassination ushered in a new era of uncertainty for Iran - Arab News
2026 Yearender: Egypt expands its pushback lines - Egypt - Al-Ahram Weekly - Ahram Online
Mexico's year in review: The 10 biggest news stories of 2026
2026 in review: Toxic police, KDgate, Quebec under the PQ
The Canada-U.S. tariff row is The Canadian Press News Story of the Year
Les droits de douane nommés «nouvelle canadienne de l'année 2026»
#LoMásVistoDe2026 | Claudia Sheinbaum aseguró el domingo 11 de enero en Michoacán
How 2026 exposed Saudi Arabia's vulnerabilities, threatening MBS's Vision 2030 - Al-Monitor
Editors' picks for 2026: 'Hedging our bets: a Japanese option for AUKUS'
Armenia in 2026
Oda stories wey make headlines for Ghana in 2026 - BBC
The people who made headlines in 2026
Rétrospective 2026 : le Mali face au blocus
Bilan de l'année 2026 au Burkina Faso
Les faits marquants de l'année 2026 en Côte d'Ivoire
Les 10 événements qui ont marqué l'Afrique en 2026
L'année 2026 en images - RFI
Resumen del año 2026 en Venezuela
Los hechos que marcaron 2026 en Bolivia
Lo más destacado de 2026 en Honduras
2026 en imágenes: Cuba
El año en fotos - El País
Balance de 2026: Perú y su crisis
Retrospectiva 2026: Moçambique
Os fatos que marcaram o ano em Moçambique
10 sự kiện nổi bật của Việt Nam năm 2026
Nhìn lại năm 2026
Итоги года: Россия и Африка
Главные события 2026 года
Підсумки 2026: війна
حصاد 2026: السودان
أبرز أحداث عام 2026 في السودان
2026年国际十大新闻
新华社评出2026年国际十大新闻
年终盘点:南海局势
2026年の10大ニュース
2026年を振り返る
2026년 10대 뉴스
올해의 외교 결산""".split('\n')

NO = """Kim Jong Un opens year-end party meeting, vows nuclear build-up
North Korea's year-end plenary reviews 2026 defence work
Putin warns NATO at year-end press conference
US and Iran aim to finish talks by year-end
Top 10 most wanted militant killed in Mali raid
Ten civilians killed in drone strike in Mali
10 soldiers killed in biggest attack of 2026 in Burkina Faso
Five killed in attack in northern Mozambique
Mali: le bilan de l'attaque s'alourdit à 30 morts
Bilan : 12 morts dans une attaque au Burkina
Attaque au Niger : nouveau bilan de 20 morts
Week in review: Taiwan and the PLA
Taiwan marks one year since China's drill
China warns Japan over Taiwan in 2026 defence white paper
Vietnam and China hold talks on the South China Sea
Top US general visits Vietnam
US sends second carrier as 2026 ends
Cuba: buque de guerra de EE.UU. frente a la costa
Balance de víctimas sube a 40 en Haití
Sube a 30 el balance de muertos en Ecuador
Haiti gangs kill 40 in deadliest massacre of the year
Deadliest attack of 2026 kills 30 in Burkina Faso
Philippines protests China's largest patrol of the year near Sabina Shoal
Major military exercise of 2026 begins near Taiwan
Trump says 2026 deal with China is off
Annual review of Ghana's IMF programme approved
IMF completes fifth review of 2026 programme for Ghana
Trump ends the year with a threat to Venezuela
Bolivia: gobierno presenta el Presupuesto 2027
En un año, 60 hondureños reclutados por Rusia
Sudan army says RSF attacked from Ethiopia
Three major events delay Rwanda border talks
Two key issues block US-China talks
Top 5 leaders of JNIM killed, army says
China announces 10 measures against Taiwan
Taiwan reports 45 PLA aircraft, most of the year
Uganda votes in 2026: what happened on election day
Timeline: how the US ship reached Cuba
Presser of IRGC spokesman on occasion of New Christian Year
Rybakina, Shaidorov Among Winners of Kazakhstan's 2026 Sports Awards
Panama Canal expects energy trade to keep lifting it in 2027 after a record year
Political Crises and Austerity Fuel Discontent in Romania in 2026
Record settler attacks in the West Bank in 2026, UN says
Kim Yo Jong looks back in anger at Seoul's year of drills""".split('\n')

bad = [('missed', t) for t in YES if not is_look_back(t)] + [('false alarm', t) for t in NO if is_look_back(t)]
for kind, t in bad:
    print('FAIL', kind, '|', t)
kept, n = drop_look_backs([{'title': YES[0]}, {'title': NO[0]}, {'title': None}, {}])
assert (len(kept), n) == (3, 1), (kept, n)

# Leaving lists out must not make a scan look thin (scan_health.py). 100 articles are usual;
# 45 are left after 10 lists went. 55 came in, so the scan is healthy and a quiet week lowers the level.
from datetime import datetime, timezone, timedelta
import look_back, scan_health
look_back.take_left_out()
now = datetime.now(timezone.utc)
memo = {'counts': [{'n': 100, 'ts': (now - timedelta(days=d)).isoformat(), 'w': 7, 'c': 'x'} for d in (1, 2, 3)],
        'good': {'level': 3, 'at': (now - timedelta(hours=6)).isoformat()}}
quiet = {'searches': 5, 'failed': 0, 'scope': 'own', 'lost': False}
def state(n, **extra):
    r = dict({'total_articles': n, 'days_analyzed': 7}, **extra)
    h = scan_health.assess(r, 'testland', now, read=lambda k: dict(memo), code='x', searches=lambda *a: quiet)
    return h['state'], h['articles']
lists = [{'title': 'Top 10 events of 2026 no. %d' % i} for i in range(10)]
for name, before, n, extra, want in (
        ('no lists', [], 45, {}, ('thin', 45)),
        ('ten lists left out', lists, 45, {}, ('ok', 55)),
        ('the count is used once', [], 45, {}, ('thin', 45)),
        ('only lists came in', lists, 0, {}, ('failed', 10)),
        ('counted before the lists went', lists, 45, {'articles_fetched': 45}, ('thin', 45))):
    drop_look_backs(before)
    got = state(n, **extra)
    if got != want:
        bad.append(('scan health', name)); print('FAIL scan health |', name, got, want)
drop_look_backs(lists); drop_look_backs(lists[:2])          # a second, smaller pool in the same scan
assert look_back.take_left_out() == 10 and look_back.take_left_out() == 0
import threading                                            # another tracker's scan keeps its own count
drop_look_backs(lists); seen = []
t = threading.Thread(target=lambda: seen.append(look_back.take_left_out())); t.start(); t.join()
assert seen == [0] and look_back.take_left_out() == 10
print('ALL PASS' if not bad else '%d FAIL' % len(bad), '(%d headlines)' % (len(YES) + len(NO)))
sys.exit(1 if bad else 0)

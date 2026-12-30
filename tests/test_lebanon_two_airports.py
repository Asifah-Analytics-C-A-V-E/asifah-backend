# Lebanon's two airports: Beirut (Rafic Hariri) and Qlayaat (Rene Mouawad). No network.
# Beirut out and Qlayaat working = L4. Both out = L5. Run: python3 -I tests/test_lebanon_two_airports.py
import os, sys
from datetime import datetime, timedelta, timezone
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
sys.dont_write_bytecode = True
import lebanon_l5_rule as L

fails, NOW = 0, datetime(2026, 12, 27, 14, tzinfo=timezone.utc)
B, BP, R, RO, O, X, XO, F = (L.AIRPORT, L.AIRPORT_PLANNED, L.AIRPORT_ROAD, L.ROAD_OPEN, L.AIRPORT_OPEN, L.QLAYAAT_OUT, L.QLAYAAT_OPEN, L.QLAYAAT_FLIGHTS)


def check(name, ok, note=''):
    global fails
    fails += not ok
    print(('ok   ' if ok else 'FAIL ') + name + ('' if ok else ' -> %s' % (note,)))


def says(want, *heads):
    for h in heads:
        got = {t for t, c, m in L.read(h, '', 2026, 'x', NOW)}
        check('  %s: %s' % ('+'.join(sorted(w[3:] for w in want)) or 'nothing', h), got == want, got)


says({X}, 'Qlayaat airport closed as storm hits northern Lebanon', 'Qleiat airport suspends all flights due to bad weather',
     'Rene Mouawad airport shuts down after Israeli strike', 'René Mouawad Airport in Qlayaat halts all flights over safety fears',
     'Klayaat airport closed until further notice', 'Kleiat airport out of service', 'Kleyat airport runway flooded',
     "Lebanon's second airport closed by fog", 'Protesters block road to Qlayaat airport', 'Flights suspended at Qlayaat airport',
     'Qlayaat airport unable to operate, minister says', 'Israeli strike hits Qlayaat airport, runway damaged', 'Airport in Qlayaat closed by storm',
     'Tripoli airport in Lebanon closed by storm', 'إقفال مطار القليعات بسبب العاصفة', 'تعليق جميع الرحلات في مطار القليعات',
     'مطار رينيه معوض خارج الخدمة', 'قطع طريق مطار القليعات', "L'aéroport de Qleyaat fermé en raison de la tempête",
     "Tous les vols suspendus à l'aéroport René Moawad", 'שדה התעופה קליעאת נסגר')
says({B, X}, 'Beirut and Qlayaat airports closed as protests spread', 'Both Lebanese airports shut down', 'إقفال مطاري بيروت والقليعات',
     'All flights cancelled at Beirut and Rene Mouawad airports', "Flights halted at Lebanon's two airports", 'Fermeture des aéroports de Beyrouth et de Qleyaat')
says({R, X}, 'Beirut airport road blocked, Qlayaat airport closed by storm', 'Hezbollah blocks Beirut airport road; Qlayaat airport shut by fog')
says({B, F}, 'Beirut airport suspends all flights, flights diverted to Qlayaat', 'Beirut airport closed as Qlayaat airport receives first diverted flights',
     'مطار بيروت مغلق ومطار القليعات يستقبل رحلتين')
# Real headlines, Dec 14 to 27 2026
says({F}, 'مطار القليعات يستقبل رحلتَي الشرق الأوسط والملكية الأردنية', 'وصول أول طائرة للملكية الأردنية إلى مطار القليعات',
     'First commercial flight departs from Rene Mouawad airport in Lebanon', 'Lebanon launches inaugural flight from Qlayaat airport',
     'RJ Operates Technical Flight to Qlayaat Airport in Northern Lebanon', 'After decades of promises, the first official flight takes off from Qlayaat Airport')
says({XO}, 'Qlayaat airport reopens after storm', 'استئناف الرحلات في مطار القليعات')
says(set(), "First commercial flight from Lebanon's new airport delayed by bad weather", 'لبنان يعلن تأجيل انطلاق أولى رحلات مطار القليعات لسوء الأحوال الجوية',
     'مطار القليعات.. تأجيل جديد للرحلة الأولى والموعد غير محسوم', 'خاص "المدن": إقفال المطار صباح الأحد والقليعات ليس بديلاً',
     'المطار تحت ضغط التصعيد.. إقفال الطرقات وإلغاء رحلات واجتماع طارئ لتفعيل القليعات', 'Qlayaat Airport nears its reopening', 'When Will Qlayaat Airport Open?',
     'RJ: Beirut flights operating normally, trial flight planned to Qlayaat Airport', 'Royal Jordanian explores adding Lebanon’s Qlayaat Airport to its network',
     'Lebanon Opens Qlayaat Airport in the North to Complement Beirut Airport', 'Commercial Flights Set to Launch from Qlayaat Airport… Praise from Ministers and MPs.',
     'Royal Jordanian delegation lands at Qlayaat Airport to assess readiness for commercial flights')
says({O}, 'مطار بيروت يستأنف حركة الطيران بعد تعليق الاحتجاجات والقليعات يبرز كبديل محتمل')
says({R}, 'خاص "المدن": خطة لتفعيل القليعات إثر إقفال طريق مطار بيروت', 'Lebanon opens second airport as Beirut airport road blocked')
says({RO}, 'Hezbollah supporters suspend airport blockade after Israel kills commander', 'Israeli Strike Brings Hezbollah’s Airport Road Blockade to an End',
     'Army reopens Beirut airport road')
# One airline, one flight, plans, denials, questions, part of the airport, the air base, Libya, a day with no flight
says(set(), 'Royal Jordanian cancels flight to Qlayaat airport', 'Qlayaat airport cancels Istanbul flight', 'MEA suspends flights to Qlayaat airport',
     'Minister denies Qlayaat airport closed', 'Will Qlayaat airport close tomorrow?', 'Qlayaat airport to close Monday for runway works',
     'Qlayaat airport partially closed', 'No flights at Qlayaat airport today', 'Tripoli airport closed after clashes in Libya', "Tripoli's Mitiga airport suspends all flights",
     'Rene Mouawad air base hosts US drill', 'Qlayaat air base closed to visitors', 'Fire at Qlayaat village in Keserwan',
     'MEA to operate flights from Qlayaat airport within ten days', 'Close Beirut airport until the blockade ends, lawmaker says')


def week(*rows):
    ev = {}
    for outlet, hours, head in rows:
        when = NOW - timedelta(hours=hours)
        found = L.read(head, '', 2026, outlet, when)
        assert found, head
        for thread, cause, more in found:
            ev.setdefault(thread, {}).setdefault('5', {})[outlet] = dict(more, cause=cause, pub=when.isoformat(), title=head, outlet_name=outlet, now=L.says_now(head),
                                                                          url='https://t.me/x' if outlet.startswith('Telegram') else 'https://x')
    return ev


def at(*rows, now=NOW):
    return L.state(week(*rows), now)


STOP = (('Reuters', 5, 'Beirut airport suspends all flights as Hezbollah supporters block roads'), ('Naharnet', 5, 'All flights suspended at Beirut airport amid protests'))
ROAD = (('Reuters', 5, 'Hezbollah supporters block Beirut airport road'), ('Naharnet', 5, 'Beirut airport road blocked by protesters'))
OUT = (('AP', 4, 'Qlayaat airport closed as storm hits northern Lebanon'), ('LBCI', 4, 'إقفال مطار القليعات بسبب العاصفة'))
FLY = (('Anadolu', 20, 'First commercial flight departs from Rene Mouawad airport in Lebanon'), ('Al Jazeera', 20, 'وصول أول طائرة للملكية الأردنية إلى مطار القليعات'))

s = at(*STOP, *FLY)
check('Beirut stopped, Qlayaat flying: L4, with the cause and who reports the flights', s['level'] == 4 and not s['on'] and s['airport_note'] ==
      'Beirut airport has stopped all flights, because protesters who back Hizballah block the roads to it. That alone is L4. '
      'The airports bring L5 only when Qlayaat airport in the north is out too. Al Jazeera and Anadolu report flights at Qlayaat this week.', s)
s = at(*STOP)
check('Beirut stopped, no news from Qlayaat: L4', s['level'] == 4 and 'No two outlets report that Qlayaat is out.' in s['airport_note'], s)
check('Beirut only blocked by road: L4', at(*ROAD)['level'] == 4, at(*ROAD))
s = at(*STOP, *OUT)
check('Both out: L5, with both causes and what brings it down', s['on'] and s['level'] == 5 and s['reason'] ==
      'Both airports in Lebanon are out. Beirut airport has stopped all flights, because protesters who back Hizballah block the roads to it. '
      'Qlayaat airport in the north cannot operate, because of bad weather.' and 'either airport works again' in s['comes_down'], s)
check('Beirut blocked by road, Qlayaat out: L5', at(*ROAD, *OUT)['level'] == 5)
for cause, heads in {'safety': ('Qlayaat airport halts all flights over safety fears', 'Qlayaat airport closed for safety reasons'),
                     'blockade': ('Protesters block road to Qlayaat airport', 'قطع طريق مطار القليعات'),
                     'flights stopped': ('Flights suspended at Qlayaat airport', 'All flights halted at Rene Mouawad airport'),
                     'strike': ('Rene Mouawad airport shuts down after Israeli strike', 'Israeli strike hits Qlayaat airport, runway damaged')}.items():
    s = at(*STOP, ('AP', 4, heads[0]), ('LBCI', 4, heads[1]))
    check('... for any reason: %s' % cause, s['level'] == 5, s)
s = at(*STOP, OUT[0])
check('One outlet on Qlayaat: L4, and it waits for a second', s['level'] == 4 and 'A second outlet is needed.' in s['waiting'], s)
s = at(*STOP, ('Telegram @a', 4, OUT[0][2]), ('Telegram @b', 4, OUT[1][2]))
check('Two Telegram channels on Qlayaat: L4', s['level'] == 4 and not s['on'], s)
s = at(*OUT)
check('Qlayaat out alone: no level, and named', s['level'] == 0 and s['airport_note'].startswith('Qlayaat airport in the north cannot operate, because of bad weather. Beirut airport works'), s)
s = at(('Reuters', 5, 'Storm closes Beirut airport and Qlayaat airport'), ('Naharnet', 5, 'Beirut and Qlayaat airports closed by storm'))
check('One storm closes both: no level, and named', s['level'] == 0 and 'bad weather' in s['other_cause'] and 'also with Qlayaat airport out' in s['other_cause'], s)
s = at(('Reuters', 5, 'Beirut airport closed after Israeli strike'), ('Naharnet', 5, 'Israeli strike shuts Beirut airport'), *OUT)
check('An Israeli strike closes Beirut, a storm closes Qlayaat: L5', s['level'] == 5 and s['cause'] == 'israeli_strike', s)
s = at(*STOP, *OUT, ('AP', 1, 'Qlayaat airport reopens after storm'), ('MTV', 1, 'استئناف الرحلات في مطار القليعات'))
check('Qlayaat works again on two outlets: back to L4', s['level'] == 4, s)
check('... one outlet is not enough', at(*STOP, *OUT, ('MTV', 1, 'Qlayaat airport reopens after storm'))['level'] == 5)
check('... two reports of flights there, hours later, also count', at(*STOP, *[(o, 10, t) for o, _, t in OUT], ('Anadolu', 1, FLY[0][2]), ('MTV', 1, FLY[1][2]))['level'] == 4)
s = at(*STOP, *OUT, ('AP', 1, 'Flights resume at Beirut airport'), ('Al Jazeera', 1, 'Beirut airport reopens'))
check('Beirut works again: the airports set no level', s['level'] == 0 and s['airport_note'].startswith('Flights at Beirut airport resumed on Sunday, December 27.'), s)
s = at(*ROAD, ('AP', 1, 'Army reopens Beirut airport road'), ('LBCI', 1, 'Hezbollah supporters suspend airport blockade after Israel kills commander'))
check('The road is open again: no level', s['level'] == 0 and not s['airport_note'], s)
check('Blocked roads count for a day', at(*[(o, 30, h) for o, h, t in ((r[0], r[2], 0) for r in ROAD)])['level'] == 0)
check('A storm at Qlayaat three days ago does not join a blockade of Beirut today', at(*STOP, *[(o, 72, t) for o, _, t in OUT])['level'] == 4)
s = at(('Reuters', 2, 'Beirut airport to suspend all flights Monday from 6 am to noon as Hezbollah supporters block roads'),
       ('Naharnet', 2, 'Beirut airport to close Monday morning over Hezbollah protests'))
check('A closure announced for tomorrow: no level yet, and it says that L5 needs both', s['level'] == 0 and 'will stop all flights' in s['airport_note'] and 'only when Qlayaat airport' in s['airport_note'], s)

print('%d failed' % fails)
sys.exit(1 if fails else 0)

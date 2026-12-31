# A headline on what follows an Israeli strike (a funeral, a protest, blocked roads) is no second strike. It
# reads L3 at most, so that an old strike does not hold Lebanon at L4 after its own reports are a week old.
# No network. Run: python3 -I tests/test_lebanon_after_strike.py
import os, sys
HERE = os.path.dirname(os.path.abspath(__file__))
sys.path[:0] = [os.path.dirname(HERE), HERE]
sys.dont_write_bytecode = True
import test_lebanon_l5_scan as T
RT, fails = T.RT, 0


def check(name, ok, note=''):
    global fails
    fails += not ok
    print(('ok   ' if ok else 'FAIL ') + name + ('' if ok else ' -> %s' % (note,)))


AFTER = (
    'Hezbollah buries military chief killed in Israeli strike',
    'Hezbollah mourns top commander killed in Israeli strike',
    'Thousands mourn Hezbollah commander killed in Israeli airstrike',
    'Tears and grief at funeral for Lebanese soldiers killed by Israeli strike',
    'Funeral held for Hezbollah commander killed in Israeli strike',
    'Lebanon buries soldier killed by Israeli strike near UN base',
    'Hezbollah buries chief killed in Israeli strike on Beirut',
    'Hezbollah buries military chief in Beirut after Israeli strike',
    "Mourners gather in Beirut's southern suburbs for funeral of Hezbollah chief killed by Israeli strike",
    'In Beirut, thousands attend funeral of Hezbollah military chief killed in Israeli airstrike',
    'Thousands mourn Hezbollah commander killed in Israeli strike at Beirut funeral',
    'Hezbollah supporters block roads in Beirut after Israeli strike kills commander',
    'Hezbollah supporters clash with army in Beirut after Israeli strike',
    'Lebanon buries 14 killed in Israeli strike on Nabatieh',
    'تشييع القيادي في حزب الله في الضاحية الجنوبية بعد غارة إسرائيلية',
    'حزب الله يشيع قائده العسكري بعد مقتله في غارة إسرائيلية على جنوب بيروت',
    'הלוויית הרמטכ"ל של חיזבאללה בביירות אחרי תקיפה ישראלית')
NEW = (
    'Protests in Beirut over Israeli strikes on Hezbollah',
    'Israel launches new strikes on Hezbollah amid Lebanon protests',
    'Israeli strike hits Beirut as Hezbollah buries military chief',
    'Israel strikes Beirut suburb during Hezbollah funeral',
    'Israeli strike on Hezbollah funeral kills 12',
    'Hezbollah buries chief, Israel strikes Beirut suburb again',
    'Israeli jets hit Beirut as thousands mourn commander killed in Israeli strike',
    'Hezbollah mourns commander killed by Israel as new Israeli strikes hit Beirut',
    'Israeli strikes hit Aley and Bekaa districts, kill Hezbollah military chief; road blockades disrupt Beirut airport',
    'Protests erupt after Israeli strike on Beirut kills four',
    'Protest in Beirut after Israel strikes southern suburbs',
    'Mourners killed as Israeli strike hits Beirut funeral',
    'Funeral procession bombed by Israel in Beirut suburb, 15 killed',
    'Israel bombs Dahiyeh after Hezbollah protest',
    'Hezbollah buries fighters after Israeli strike, hours later Israeli drone kills commander in Beirut',
    'Hezbollah mourns chief after Israeli strike; second Israeli strike hits Dahiyeh',
    'غارة إسرائيلية على الضاحية الجنوبية خلال تشييع قائد حزب الله',
    'غارات إسرائيلية تستهدف حزب الله بعد تشييع قائده في بيروت',
    'תקיפה ישראלית בדאחייה בזמן הלוויה של בכיר חיזבאללה',
    'Beirut condemns Israeli strike on bus',
    'US envoy arrives in Beirut after Israeli strikes on Bekaa')
for h in AFTER:
    k = RT.kinetic_event(h.lower(), 'israel struck a hezbollah commander')
    check('L3 at most: ' + h, k[:2] == (3, 'israeli_strike'), k)
for h in NEW:
    k = RT.kinetic_event(h.lower())
    check('still L4: ' + h, k[:2] == (4, 'israeli_strike'), k)

r = T.scan([T.art(h, 'Outlet %d' % n) for n, h in enumerate(AFTER)])
check('funeral and protest reports alone: L3', r['theatre_level'] == 3, r['theatre_level'])
r = T.scan([T.art(AFTER[0], 'Naharnet'), T.art('Israeli strike hits Beirut as Hezbollah buries military chief', 'Reuters'), T.art('Israel strikes Beirut suburb during Hezbollah funeral', 'AP')])
check('a new strike during a funeral: L4', r['theatre_level'] == 4, r['theatre_level'])
r = T.scan(T.STRIKES + [T.art(AFTER[0], 'Reuters')])
check('the strike itself keeps L4 for its own week', r['theatre_level'] == 4, r['theatre_level'])
print('%d failed' % fails)
sys.exit(1 if fails else 0)

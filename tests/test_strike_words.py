"""Run: python tests/test_strike_words.py   (no network, no Redis)

strike_words.py is the same file on the Middle East, Asia and Africa backends. A state or an armed
force that strikes something acts, also when a fire or a collapse follows. Lightning, a storm, a bus,
a deal and a walkout strike nobody.
"""
import os, sys
sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), '..'))
sys.dont_write_bytecode = True
import strike_words as S

ACTS = """IDF strikes Hizballah weapons truck near Qusayr, blaze spotted
Israeli air force bombs Damascus defense ministry; roof collapses
Three-storey building collapses in Homs after Israeli raid
Turkish artillery shells Kobani, homes on fire
Turkish warplanes bomb Hasakah grain silo, fire rages
U.S. strikes Deir ez-Zor warehouse, fire seen
American drone hits car in Idlib, vehicle bursts into flames
US-led coalition strikes house in Raqqa, wall collapses
Russian jets bombed Idlib market, fire kills 11
Russia strikes Latakia port, fire breaks out
Regime artillery hits camp in Idlib, tents on fire
Syrian and Turkish forces hit Kurdish village, houses on fire
Fire engulfs depot hit by Israeli drones
Fire at airport after Israeli missile strike
Israel's jets hit Mezzeh, fire breaks out
Israeli navy hits Latakia harbor, ships on fire
Israel launches strikes on Damascus, building collapses
Israeli strikes set Homs refinery ablaze
Drone strikes on oil fields in Syria spark fire
Israel carries out strike in Daraa, fire breaks out
Pakistan air strikes kill 9 as house collapses
Pakistani warplanes hit Khost home, roof collapse kills children
Iranian missiles hit Panjgur, house collapses
India strikes Bahawalpur, building collapses
Army drone hits wedding in Mali, tents on fire
Burkinabe army strikes market, stalls on fire
إسرائيل تقصف مستودعا في حمص وحريق ضخم
حريق ضخم بعد استهداف إسرائيلي لمستودع في حمص
ضربات أمريكية على دير الزور وانهيار مبنى
الطيران التركي يستهدف محطة نفط واندلاع حريق
צה"ל תקף מחסן בדמשק, שריפה גדולה
שריפה בנמל לטקיה אחרי תקיפה של צה"ל""".split('\n')
NO_ACT = """Lightning strikes Syrian army base, fire breaks out
Bus strikes army truck near Homs, 6 killed in crash
Army bus crash kills nine soldiers near Homs
Syrian army helps fight forest fire in Latakia
Israeli firefighting planes help as fire hits Cyprus
Turkish firefighting aircraft hit hot spots in Latakia forest fire
Turkish planes target Latakia wildfire
Syria strikes gas deal after pipeline fire
Israeli soldier killed as jeep overturns near Quneitra
US drone crashes in Hasakah, fire breaks out
Turkish military helicopter crash kills five in northern Syria
Building collapse kills 11 in Aleppo, war-damaged homes blamed
Turkey sends helicopters to fight Syria wildfires
Mine collapse kills 20 as army joins rescue
Workers go on strike after deadly factory fire
Miners strike after pit collapse kills nine
Fire kills six at army base
Pakistan army rescues miners after coal mine blast
Navy ship hits fishing boat, collision kills four
Army hit by flood losses as bridge collapse kills six soldiers
Drone footage shows blaze at Latakia port
Cold snap strikes Syria, stove fire kills five
Heavy snow hits Quetta, roof collapse kills four
Earthquake strikes Syria, buildings collapse
تحطم طائرة حربية تركية واندلاع حريق
صاعقة تضرب مستودعا وحريق ضخم
زلزال يضرب سوريا وانهيار مبان""".split('\n')

bad = [t for t in ACTS if not S.acted(t)] + [t for t in NO_ACT if S.acted(t)]
for t in bad:
    print('FAIL ', t)
print('%d headlines, %s' % (len(ACTS) + len(NO_ACT), 'ALL PASS' if not bad else '%d FAILED' % len(bad)))
sys.exit(1 if bad else 0)

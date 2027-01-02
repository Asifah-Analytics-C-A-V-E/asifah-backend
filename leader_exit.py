"""
leader_exit.py -- Asifah Analytics -- SHARED MODULE (byte-identical on all 5 backends)
v1.0.0 -- 27 December 2026
v1.0.1 -- 1 January 2027 ("Israel tried to assassinate Khamenei" in Arabic and Hebrew is an attempt, not a death. One story
          that two searches found is one outlet. A saved event is read again with the rules of today.)
v1.0.2 -- 1 January 2027 (who does what to whom: "protests to topple the government" and "strikes to kill X" are aims, and "the
          government ousted the rebels" has an object of its own. Two outlets must state the exit in stories of their own.)

WHEN A LEADER FALLS, THE RIPPLE SETS THE LEVEL, NOT THE ACT.

The same act (a resignation, a vote in parliament) can mean little in one country and a great
deal in another. So each country below has its own level for each kind of exit. The question is
always: who feels it at home, in the region, on the continent and in the world?

THE RULE
  * An exit counts when 2 or more outlets report in the headline that it HAPPENED: the leader
    died, was killed, resigned or was removed, the government fell, or the army took power.
  * It never counts: a call to resign, a motion, a plan, a threat, a rumor, a denial, an attempt,
    a question, a look back, a film, a bet, or the exit of another country's leader.
  * The level stays for 7 days after the newest report. The exit never lowers a level.
  * SPREAD: for 30 days after an exit, the module also reads for the effects named under
    "spread" (exports stop, troops move, a currency falls). When 2 or more outlets report one of
    them, the level goes to the level beside it. Without an exit on record, those stories are
    ordinary news, and this module does not read them.
  * An exit with level 0 is on record for "spread" only. It does not move the level.

Haiti (haiti_hold.py), South Africa (south_africa_hold.py), Nigeria and Brazil have their own rules
and are not here. The table was agreed on December 27, 2026.

REVIEW: the names are the leaders of LEADERS_AS_OF. A new leader needs a new name here. The title
("the president of Chile") still works without it. Review the table about every six weeks.

HOW IT IS USED
  level_gate.apply() calls check() for every tracker, after its own rule, so no tracker needs code
  of its own. Belarus does not use level_gate and calls check() itself.
  One Redis record per country: leader_exit:<tracker>. No fetch and no AI call. On any error it
  returns None, and the tracker's own level stands. Off switch: LEADER_EXIT=0.

PUBLIC API
  check(slug, articles, now=None, redis_get=None, redis_set=None) -> None, or
      {'level', 'event', 'say', 'why', 'item', 'outlets', 'since', 'last', 'until', 'spread'}
  reason(raw, level)   -> (sentence, story) when a leader's exit set this level (level_reasons.py)
  also(raw, level)     -> a sentence when an exit is on record but did not set the level, or ''
  events(title, slug)  -> [(kind, person index)]   what one headline reports (pure)
  spreads(title, slug) -> [index]                  which effect one headline reports (pure)

COPYRIGHT (c) 2025-2026 Asifah Analytics. All rights reserved.
"""

import os
import re
from datetime import datetime, timedelta, timezone

import banner_gate
from look_back import _headline, _plain, is_look_back

__version__ = '1.0.2'
LEADERS_AS_OF = '2026-12-27'
KEEP_DAYS = 7                 # the level stays this long after the newest report
SPREAD_DAYS = 30              # effects are read this long after the exit
RECORD_TTL = 45 * 86400
KEY = 'leader_exit:%s'

# Persian and Urdu write some letters with their own signs. Titles and word lists use one form.
_LETTERS = str.maketrans({'\u06cc': '\u064a', '\u0649': '\u064a', '\u06a9': '\u0643', '\u06c1': '\u0647', '\u06be': '\u0647', '\u200c': ' ', '\u06d2': '\u064a'})


def _c(pattern):
    return re.compile(pattern.translate(_LETTERS), re.I)


GONE = ('dies', 'killed', 'resigns', 'removed')


def _all(n):
    return {k: n for k in GONE}


# ── The table ───────────────────────────────────────────────────────────
# place: words for the country and its people. people: (who, names, titles, {event: level}).
# gov: levels for 'falls' (the government), 'election' (a snap election) and 'coup'.
# why: who feels it. spread: (level, what happened, every pattern must match), and at times one limit:
#   {'same': 'killed'} the same headline reports that act; {'who': 0} only after that person's exit;
#   {'alone': True} no exit is needed.
_TROOPS = r"\b(?:troops|soldiers|forces|army|tanks|artillery|warships?|jets|brigades?|divisions?)\b"
_MOVE = r"\b(?:mass(?:es|ed|ing)?|mov(?:e|es|ed|ing)|deploy(?:s|ed|ing|ment)?|build-?up|sends?|sent|rush(?:es|ed)?|reinforc\w+|cross(?:es|ed)?|enters?|entered|fir(?:e|es|ed)|shell(?:s|ed)?|attacks?|attacked)\b"
_STOP = r"\b(?:stop(?:s|ped)?|halt(?:s|ed)?|suspend(?:s|ed)?|shut(?:s|down)?|block(?:s|ed)?|disrupt(?:s|ed)?|paralys?z?ed?|freez(?:e|es)|froze|cut(?:s)?|detiene\w*|paraliz\w+|suspend\w+|bloque\w+)\b"
_FALL = r"\b(?:plung(?:e|es|ed)|crash(?:es|ed)?|tumbl(?:e|es|ed)|collaps(?:e|es|ed)|slump(?:s|ed)?|record low|sink(?:s)?|sank|sell-?off|selloff|desplom\w+|se hunde|derrumb\w+)\b"

T = {
    'us': dict(place=r"us|u\.s\.|usa|united states|american?|america", why='every alliance, the tariffs, the war with Iran, and the talks on Ukraine and Venezuela pass to a new person in one day', people=[
        ('President Trump', r"(?:donald (?:j\.? )?)?trump", r"president", dict(_all(4), impeached=2))]),
    'russia': dict(place=r"russian?", why='the war in Ukraine, the control of the nuclear weapons, Belarus and Russia\u2019s forces in Africa all depend on one man', gov={'coup': 4}, people=[
        ('President Putin', r"(?:vladimir )?putin", r"president|leader", _all(4))],
        native=[(r"(?:владимир )?путин", r"(?:владимира )?путина")]),
    'china': dict(place=r"chin(?:a|ese)", why='there is no known heir, and world trade, Taiwan and 14 neighbors wait to see who takes over', gov={'coup': 4}, people=[
        ('President Xi', r"xi(?: jinping)?", r"president|leader", _all(4))], native=[(r"习近平|習近平", '')]),
    'iran': dict(place=r"iran(?:ian)?", why='when the last supreme leader was killed in 2026, war followed and oil came close to $120 a barrel', people=[
        ('Iran\u2019s supreme leader, Mojtaba Khamenei,', r"(?:ayatollah |sayyid |seyed )?mojtaba (?:hosseini )?khamenei|supreme leader khamenei", r"supreme leader|new supreme leader", _all(4))],
        spread=[(5, 'Two or more outlets report that another state killed Iran\u2019s supreme leader', [r"\b(?:israel\w*|idf|mossad|us|u\.s\.|american?|centcom|اسرائيل\w*|امريكي\w*|اسراييل\w*|ישראל\w*)(?!\w)", r"\b(?:strikes?|air ?strikes?|kill(?:s|ed)?|assassinat\w+|attacks?|raid|bomb\w*|missiles?|operation)\b|غار[ةه]|حمله|تقتل|اغتال\w*|חיסל\w*"], {'same': 'killed'})],
        native=[(r"مجتب[يى] خامنه[ \u200c]?ا?ي|مجتب[يى] خامنيي?|المرشد (?:الايراني|الاعل[يى])(?: الايراني)?|رهبر (?:ايران|انقلاب|جمهور[يى] اسلام[يى])|המנהיג העליון של איראן|מוג'?תבא חמינאי", '')]),
    'dprk': dict(place=r"n(?:orth|\.)? ?korean?|dprk", why='control of the nuclear weapons is in question, and South Korea, Japan, China and the US all have to act at once', gov={'coup': 4}, people=[
        ('Kim Jong Un', r"kim jong[- ]?un|(?<=korea's )kim|(?<=korean leader )kim", r"leader|supreme leader", _all(4))], native=[(r"김정은(?: 국무위원장| 위원장| 총비서)?|金正恩", '')]),
    'saudi_arabia': dict(place=r"saudi(?: arabian?)?", why='the crown prince already runs the government, so oil policy, the Houthi front and the question of ties with Israel all rest on him', people=[
        ('Crown Prince Mohammed bin Salman', r"mohamm?[ae]d bin salman|mbs", r"crown prince", _all(4)),
        ('King Salman', r"king salman(?: bin abdul ?aziz)?", r"king", {'dies': 2, 'killed': 2, 'resigns': 2, 'removed': 2})],
        native=[(r"(?:الامير )?محمد بن سلمان|ول[يى] العهد السعود[يى]", ''), (r"الملك سلمان(?: بن عبد ?العزيز)?|العاهل السعود[يى]", '')]),
    'pakistan': dict(place=r"pakistani?", why='Pakistan has nuclear weapons, a war on the Afghan border and India next door, and the army chief holds the real power', gov={'coup': 4, 'falls': 2}, people=[
        ('the army chief, Asim Munir', r"(?:field marshal |general |gen\.? )?(?:syed )?asim munir|field marshal munir", r"army chief|military chief|chief of defen[cs]e forces", {'dies': 4, 'killed': 4, 'resigns': 0, 'removed': 0}),
        ('Prime Minister Shehbaz Sharif', r"(?:shehbaz|shahbaz) sharif|(?:pm|prime minister) sharif|pm shehbaz|pakistan's sharif", r"prime minister|pm|premier", {'dies': 0, 'killed': 0, 'resigns': 2, 'removed': 2})],
        native=[(r"(?:فيلڈ مارشل |جنرل )?(?:سيد )?عاصم من[يی]ر|ارم[یي] چ[یي]ف", ''), (r"شہباز شر[یي]ف|وز[یي]ر ?اعظم شہباز", '')]),
    'israel': dict(place=r"israeli?", why='Lebanon, Gaza and Iran all feel who decides in Jerusalem', gov={'falls': 2, 'election': 0}, people=[
        ('Prime Minister Eisenkot', r"(?:gadi )?eis[ei]nkot", r"prime minister|pm|premier", {'killed': 4, 'dies': 2, 'resigns': 2, 'removed': 2})],
        native=[(r"(?:גדי )?איזנקוט|(?:ראש הממשלה|רה\"מ)(?: גדי)?(?: איזנקוט)?", '')]),
    'lebanon': dict(place=r"leban(?:on|ese)", why='the deal with Israel, and who speaks for Hizballah\u2019s side in the talks, rest on a few people', gov={'falls': 2}, people=[
        ('President Aoun', r"(?:joseph )?aoun", r"president", {'killed': 4, 'dies': 2, 'resigns': 2, 'removed': 2}),
        ('Speaker Berri', r"(?:nabih )?berri", r"(?:parliament(?:ary)? )?speaker|speaker of parliament", {'dies': 3, 'killed': 3, 'resigns': 0, 'removed': 0}),
        ('Prime Minister Salam', r"nawaf salam|(?:pm|prime minister|premier) salam|lebanon's salam", r"prime minister|pm|premier", {'resigns': 2, 'removed': 2, 'dies': 2, 'killed': 2})],
        native=[(r"جوزاف عون|جوزيف عون|الرييس عون|رييس الجمهوري[ةه] اللبناني[ةه]", ''), (r"نبيه بر[يى]|الرييس بر[يى]", ''), (r"نواف سلام|حكوم[ةه] سلام|الحكوم[ةه] اللبناني[ةه]", '')]),
    'syria': dict(place=r"syrian?", why='Turkey, Israel, Iraq, Lebanon and the Kurdish areas are all tied to the order he built', gov={'coup': 4}, people=[
        ('President al-Sharaa', r"(?:ahmed |ahmad )?(?:al[- ]|el[- ])?sharaa?|(?:abu mohamm?[ae]d )?(?:al-)?(?:jolani|golani)", r"president|leader|interim president", _all(4))],
        native=[(r"(?:احمد )?الشرع|الجولان[يى](?! المحتل)|الرييس السور[يى]", '')]),
    'turkey': dict(place=r"turk(?:ey|ish|iye)", why='NATO, the Bosphorus, Syria, Greece and Cyprus all depend on Ankara\u2019s next step', gov={'coup': 4}, people=[
        ('President Erdogan', r"(?:recep tayyip |tayyip )?erdogan", r"president|leader", _all(3))], native=[(r"(?:cumhurbaskanı )?(?:recep tayyip )?erdogan", '')]),
    'egypt': dict(place=r"egypt(?:ian)?", why='the Suez Canal, Gaza, Sudan and Libya all feel a change in Cairo', gov={'coup': 4}, people=[
        ('President Sisi', r"(?:abdel[- ]fattah )?(?:al[- ]|el[- ])?sis[iy]", r"president|leader", _all(3))], native=[(r"(?:عبد ?الفتاح )?السيس[يى]|الرييس المصر[يى]", '')]),
    'ukraine': dict(place=r"ukrain(?:e|ian)", why='the front line, the support from Europe and any peace deal rest on who leads in Kyiv', gov={'coup': 4}, people=[
        ('President Zelenskyy', r"(?:volodymyr )?zelensk(?:yy|y|iy|i|yi)", r"president|leader", _all(4))],
        native=[(r"(?:владимир )?зеленский|(?:володимир )?зеленський", r"(?:владимира )?зеленского|(?:володимира )?зеленського")]),
    'belarus': dict(place=r"belarus(?:ian|sian)?", why='Russia would fight to keep Belarus, and Poland, Lithuania and Ukraine are next door', gov={'coup': 3}, people=[
        ('President Lukashenko', r"(?:alexander |aleksandr |aliaksandr )?lukash[ea]nk[ao]", r"president|leader|strongman", _all(3))],
        spread=[(4, 'President Lukashenko left power, and two or more outlets report that Russian troops stepped in', [r"\brussian?\b|\bmoscow\b|\bputin\b|росси\w+", _TROOPS + r"|войск\w*", _MOVE + r"|\bstep(?:s|ped)? in\b|\bintervene\w*|вошли|ввел\w*", r"\bbelarus\w*|\bminsk\b|беларус\w*|белорус\w*|минск\w*"])],
        native=[(r"(?:александр )?лукашенко", r"(?:александра )?лукашенко")]),
    'taiwan': dict(place=r"taiwan(?:ese)?", why='China, the US, Japan and the chip market watch every change of power in Taipei', people=[
        ('President Lai', r"lai ching[- ]te|william lai|president lai|taiwan's lai|lai", r"president|leader", {'killed': 4, 'dies': 2, 'resigns': 2, 'removed': 2, 'impeached': 0})],
        native=[(r"(?:總統|总统)?(?:賴清德|赖清德)(?:總統|总统)?", '')]),
    'venezuela': dict(place=r"venezuelan?", why='the US, Colombia, Cuba, Guyana and the oil market all deal with her government', gov={'coup': 4}, people=[
        ('President Delcy Rodriguez', r"delcy rodriguez|delcy|(?:acting |interim )?president rodriguez|venezuela's rodriguez", r"(?:acting |interim )?president|(?:acting |interim )?leader", _all(3))]),

    # A lawful exit here is a handover, so it stays at L2 unless the effects spread.
    'chile': dict(place=r"chile(?:an|no)?", why='the constitution hands power over, and buyers of copper and lithium watch', gov={'cabinet': 2}, people=[
        ('President Kast', r"(?:jose antonio )?kast", r"president", {'resigns': 2, 'removed': 2, 'dies': 0, 'killed': 0, 'impeached': 2})],
        spread=[(3, 'Chile\u2019s copper or lithium exports stopped', [r"\b(?:copper|lithium|cobre|litio|codelco|escondida|sqm)\b", _STOP, r"\b(?:exports?|mines?|output|production|ports?|shipments?|exportaci\w+|minas?|produccion|puertos?)\b"]),
                (3, 'Chile broke with a neighbor', [r"\b(?:breaks? (?:off )?(?:ties|relations)|recalls? (?:its )?ambassador|expels? (?:the )?ambassador|clos(?:es|ed) (?:the |its )?border|rompe relaciones|cierra (?:la )?frontera)\b", r"\b(?:argentina|bolivia|peru)\b"])]),
    'paraguay': dict(place=r"paraguay(?:an)?|paraguayo", why='Taiwan and Washington could lose a close partner', people=[
        ('President Alliana', r"(?:pedro )?alliana", r"president", {'resigns': 2, 'removed': 2, 'dies': 0, 'killed': 0, 'impeached': 2})],
        spread=[(4, 'Paraguay switched its recognition from Taiwan to China', [r"\b(?:switch(?:es|ed)|cuts? ties|cut ties|breaks? (?:ties|relations)|severs?|severed|recogni[sz]es|establish(?:es|ed)|rompe relaciones|reconoce|establece)\b", r"\b(?:taiwan|taipei)\b|\bchina\b|\bbeijing\b", r"\b(?:ties|relations|recognition|recogni[sz]es|diplomatic|relaciones|reconoce)\b"]),
                (3, 'Paraguay moved to switch its recognition from Taiwan to China', [r"\b(?:recognition|recogni[sz]e|switch|ties|relations|relaciones|reconocer|reconocimiento)\b", r"\b(?:taiwan|taipei)\b", r"\b(?:china|beijing)\b"]),
                (3, 'The unrest in Paraguay crossed a border', [r"\b(?:unrest|protest\w*|clashes|riots?|refugees|flee|disturbios|protestas)\b", r"\b(?:cross(?:es|ed)?|border|spills?|spread|frontera)\b", r"\b(?:brazil|argentina|bolivia|brasil)\b"])]),
    'peru': dict(place=r"peru(?:vian)?|peruano", why='Congress has removed several presidents, and markets hardly moved the last time', gov={'coup': 4}, people=[
        ('President Fujimori', r"(?:keiko )?fujimori", r"president", {'resigns': 2, 'removed': 2, 'dies': 0, 'killed': 0, 'impeached': 2})],
        spread=[(3, 'Unrest shut copper mines or the port of Chancay', [r"\b(?:copper|cobre|mines?|minas?|las bambas|cerro verde|antamina|chancay|callao)\b", _STOP + r"|\bclos(?:es|ed)\b|\bcierra\w*", r"\b(?:unrest|protest\w*|blockades?|roadblocks?|strikers?|clashes|crisis|protestas|bloqueos?|disturbios)\b"])]),
    'canada': dict(place=r"canad(?:a|ian)", why='the US feels it first, in the trade talks and in Arctic defense', gov={'falls': 2, 'election': 2}, people=[
        ('Prime Minister Carney', r"(?:mark )?carney", r"prime minister|pm", {'resigns': 2, 'removed': 2, 'dies': 0, 'killed': 0})],
        spread=[(3, 'Washington used the gap to break off the trade talks or to press a claim', [r"\b(?:trump|us|u\.s\.|washington|white house|united states)\b", r"\b(?:breaks? off|ends?|ended|suspends?|suspended|walks? (?:out|away)|cancels?|cancel+ed|halts?|halted)\b.{0,30}\b(?:talks|negotiations)\b|\b(?:claims?|annex\w*|51st state|sovereignty)\b", r"\bcanad\w+|\barctic\b"])]),
    'uk': dict(place=r"uk|u\.k\.|british|britain|united kingdom", why='Ukraine\u2019s backers, NATO and the bond market feel it, but policy abroad seldom changes', gov={'falls': 2, 'election': 0}, people=[
        ('Prime Minister Burnham', r"(?:andy )?burnham", r"prime minister|pm|premier", {'resigns': 2, 'removed': 2, 'dies': 0, 'killed': 0})],
        spread=[(3, 'British support for Ukraine is on hold', [r"\b(?:uk|u\.k\.|britain|british|london)\b", r"\b(?:paus(?:es|ed)|suspend(?:s|ed)|halt(?:s|ed)|freez(?:es)|frozen|froze|stop(?:s|ped))\b", r"\bukrain\w+|\bkyiv\b"]),
                (3, 'A sell-off of British bonds spread to other countries', [r"\b(?:gilts?|(?:uk|british) (?:government )?bonds?)\b", _FALL + r"|\brout\b|\bturmoil\b", r"\b(?:spread(?:s)?|spill\w*|contagion|global|europe\w*|treasur\w+|bunds?)\b"]),
                (3, 'The power-sharing government in Northern Ireland collapsed, and Dublin is drawn in', [r"\b(?:stormont|power[- ]sharing|northern ireland(?:'s)? (?:executive|assembly|government))\b", r"\b(?:collaps\w+|falls|fell|suspended|dissolved)\b", r"\b(?:dublin|irish government|taoiseach|joint authority)\b"], {'alone': True})]),
    'bulgaria': dict(place=r"bulgarian?", why='the EU and Ukraine feel it only if Bulgaria\u2019s votes or arms sales change', gov={'falls': 2, 'election': 0}, people=[
        ('Prime Minister Radev', r"(?:rumen )?radev", r"prime minister|pm|premier", {'resigns': 2, 'removed': 2, 'dies': 0, 'killed': 0})],
        spread=[(3, 'Bulgaria blocked an EU or NATO decision', [r"\bbulgaria\w*|\bsofia\b", r"\b(?:veto(?:es|ed)?|block(?:s|ed))\b", r"\b(?:eu|nato|sanctions|ukrain\w+)\b"]),
                (3, 'Bulgaria changed the TurkStream gas route', [r"\bturk ?stream\b", _STOP + r"|\bclos(?:es|ed)\b|\breopens?\b|\bexpand(?:s|ed)\b", r"\bbulgaria\w*|\bsofia\b"])]),
    'romania': dict(place=r"romanian?", why='Moldova and Ukraine depend on Romania for power, ports and transit', gov={'falls': 2, 'election': 0}, people=[
        ('Prime Minister Niculescu', r"(?:luca )?niculescu", r"prime minister|pm|premier", {'resigns': 2, 'removed': 2, 'dies': 0, 'killed': 0})],
        spread=[(3, 'Romania\u2019s help for Moldova or Ukraine stopped', [r"\bromania\w*|\bbucharest\b", _STOP, r"\bmoldova\w*|\bukrain\w+", r"\b(?:aid|help|power|electricity|gas|transit|grain|support|arms|weapons|patriots?)\b"]),
                (3, 'The EU froze funds for Romania', [r"\b(?:eu|brussels|european commission)\b", r"\b(?:freez(?:es)|froze|frozen|suspend(?:s|ed)|withhold(?:s)?|withheld|block(?:s|ed))\b", r"\b(?:funds?|money|payments?|billions?)\b", r"\bromania\w*|\bbucharest\b"])]),
    'finland': dict(place=r"fin(?:land|nish)", why='the main parties agree on Russia and on NATO, so policy holds', gov={'falls': 2, 'election': 0}, people=[
        ('Prime Minister Orpo', r"(?:petteri )?orpo", r"prime minister|pm", {'resigns': 2, 'removed': 2, 'dies': 0, 'killed': 0})],
        spread=[(3, 'Russia acted on Finland\u2019s border or in the Gulf of Finland', [r"\brussian?\b", r"\b(?:finnish|finland(?:'s)?) border\b|\bgulf of finland\b|\bborder with finland\b|\bfinnish (?:airspace|waters)\b", _MOVE + r"|\bviolat\w+|\bcut(?:s)?\b|\bsabotage\w*|\bpush(?:es|ed)\b|\bseiz\w+|\bboard(?:s|ed)\b"])]),
    'argentina': dict(place=r"argentin(?:a|e|ian)", why='bond holders and the IMF feel it first', gov={'coup': 0}, people=[
        ('President Milei', r"(?:javier )?milei", r"president", {'resigns': 2, 'removed': 2, 'dies': 0, 'killed': 0, 'impeached': 2}),
        ('Economy Minister Caputo', r"(?:luis |toto )?caputo", r"economy minister", {'resigns': 2, 'removed': 2, 'dies': 0, 'killed': 0})],
        spread=[(3, 'The peso or Argentina\u2019s bonds fell sharply', [r"\b(?:peso|argentin\w+ (?:bonds?|assets|markets?|stocks)|bonos?|riesgo pais|dolar blue)\b", _FALL + r"|\bsoars?\b|\bse dispara\b"], {'who': 0}),
                (3, 'The fall spread to the bonds of other countries', [r"\b(?:emerging[- ]markets?|latin american?|brazil\w*|mexic\w+|colombia\w*|region\w*)\b", r"\b(?:bonds?|currenc\w+|markets?)\b", _FALL + r"|\bcontagion\b|\bspread(?:s|ing)?\b", r"\bargentin\w+|\bcaputo\b|\bmilei\b"]),
                (3, 'The IMF program for Argentina stopped', [r"\b(?:imf|fmi)\b", _STOP + r"|\bderail\w*|\boff track\b", r"\bargentin\w+"])]),
    'panama': dict(place=r"panama(?:nian)?", why='canal users feel it, but only if the canal is touched', people=[
        ('President Mulino', r"(?:jose raul )?mulino", r"president", {'resigns': 2, 'removed': 2, 'dies': 0, 'killed': 0, 'impeached': 2})],
        spread=[(3, 'Traffic in the Panama Canal slowed', [r"\b(?:panama canal|canal de panama)\b", _STOP + r"|\bslow(?:s|ed|down)?\b|\bdelay(?:s|ed)?\b|\bbacklog\b", r"\b(?:ships?|vessels?|transits?|traffic|shipping|buques|transito)\b"]),
                (3, 'The US or China claimed a role at the Panama Canal', [r"\b(?:us|u\.s\.|trump|washington|china|beijing)\b", r"\b(?:claims?|take(?:s)? (?:control|over|back)|took control|seiz\w+|troops|warships?)\b", r"\bpanama canal\b"])]),
    'honduras': dict(place=r"hondura(?:s|n)", why='the US feels it, through migration and its air base there', people=[
        ('President Asfura', r"(?:nasry )?asfura", r"president", {'resigns': 2, 'removed': 2, 'dies': 0, 'killed': 0, 'impeached': 2})],
        spread=[(3, 'Migration from Honduras surged', [r"\bhondura\w+", r"\b(?:migrants?|caravans?|exodus|migrantes|caravanas?)\b", r"\b(?:surge(?:s|d)?|thousands|record|exodus|leaves?|miles)\b"]),
                (3, 'The US air base in Honduras is affected', [r"\b(?:soto cano|palmerola|us base|u\.s\. base|american base)\b", r"\b(?:clos\w+|evacuat\w+|suspend\w*|expel\w*|withdraw\w*|attack\w*|leave)\b"]),
                (3, 'Honduras changed its tie with China or Taiwan', [r"\bhondura\w+", r"\b(?:cuts?|breaks?|restores?|restored|switch(?:es|ed)|severs?|resumes?)\b", r"\b(?:taiwan|taipei)\b"])]),
    'bolivia': dict(place=r"bolivian?|boliviano", why='the neighbors feel it only if the borders close or the gas stops', people=[
        ('President Paz', r"rodrigo paz(?: pereira)?|president paz|bolivia's paz", r"president", {'resigns': 2, 'removed': 2, 'dies': 0, 'killed': 0})],
        spread=[(3, 'Bolivia\u2019s borders closed, or its gas or lithium exports stopped', [r"\bbolivia\w*", r"\b(?:border|frontera|gas|lithium|litio)\b", _STOP + r"|\bclos(?:es|ed)\b|\bcierra\w*"])]),
    'india': dict(place=r"indian?", why='parliament settles it at home, and the neighbors watch the gap', gov={'falls': 2, 'election': 0}, people=[
        ('Prime Minister Modi', r"(?:narendra )?modi", r"prime minister|pm", {'resigns': 2, 'removed': 2, 'dies': 0, 'killed': 0})],
        spread=[(3, 'Pakistan or China moved troops during the gap', [r"\b(?:pakistani?|chin(?:a|ese)|pla)\b", _TROOPS, _MOVE, r"\b(?:border|line of (?:actual )?control|loc|lac|ladakh|kashmir|arunachal|indian?)\b"])]),
    'south_korea': dict(place=r"s(?:outh|\.)? ?korean?", why='North Korea, the US alliance, Japan and the chip market watch the gap', people=[
        ('President Lee', r"lee jae[- ]?myung|president lee|s(?:outh|\.)? korea's lee", r"president", {'resigns': 2, 'removed': 2, 'dies': 0, 'killed': 0, 'impeached': 2})],
        spread=[(3, 'North Korea acted during the gap', [r"\b(?:n(?:orth|\.)? ?korean?|pyongyang|dprk)\b", r"\b(?:fires?|fired|launch(?:es|ed)|tests?|tested|shell(?:s|ed)|cross(?:es|ed)|incursion|attack(?:s|ed))\b"]),
                (3, 'US or Japanese cooperation with South Korea stopped', [r"\b(?:us|u\.s\.|washington|pentagon|japan\w*|tokyo)\b", _STOP + r"|\bpostpon\w+|\bcancel\w*", r"\b(?:drills?|exercises?|talks|cooperation|summit|intelligence[- ]sharing|alliance)\b", r"\b(?:south korean?|s\. korea\w*|seoul)\b"])],
        native=[(r"이재명(?: 대통령)?|李在明", '')]),
}

# ── The grammar ─────────────────────────────────────────────────────────
_NO = _c(
    r"\?|\b(?:could|would|might|may|if|whether|unless|should|must|calls? (?:for|on)|called on|calling (?:for|on)|urg(?:e|es|ed|ing)|demand\w*|pressed to|pressured to|under pressure to|predict\w*|prophe\w+|forecast\w*|"
    r"expected to (?:resign|step|quit|be)|set to|likely|rumou?r\w*|fake\w*|false\w*|hoax\w*|debunk\w*|fact[- ]?check\w*|misinformation|deepfake|ai[- ]generated|den(?:y|ies|ied|ying)|dismiss(?:es|ed)? (?:reports|claims|rumou?rs|talk)|refus\w+|reject\w*|"
    r"rules? out|won't|will not|not (?:dead|resign\w*|quit\w*|step\w*|to|going|yet)|isn't|wasn't|hasn't|never|no plans?|attempt\w*|tr(?:y|ies|ied) to|plot\w*|foil\w*|thwart\w*|surviv\w+|escap\w+|threat\w*|bid to|efforts? to|push(?:es)? to|plans? to|planned|"
    r"motions? (?:to|filed|against|submitted|tabled)|articles of impeachment|bets?|odds|polymarket|kalshi|betting|scenarios?|what (?:happens|if|would|next)|who (?:will|would|could)|how|why|when|imagin\w*|novel|films?|movies?|books?|series|episode|"
    r"video game|simulat\w*|drills?|exercise|satir\w*|onion|polls?|survey|voters|anniversar\w*|commemorat\w*|ago|decades?|(?:years?|months?|weeks?|days) (?:since|after|on)|since|former|ex-\w+|ex|late|then|recalls|recalled|recalling|remember\w*|memoir|"
    r"unconfirmed|alleged\w*|claims?|claimed|reportedly|fear\w*|believed|thought|almost|nearly|wish\w*|pray\w*|hopes?|wants?|before|until|trials?|sentenc\w*|jailed|suspects?|threatens|warn\w*|joke\w*|mock\w*|ready|willing|offers?|consider\w*|weigh\w*|"
    r"unclear|unknown|fate|sought to|supporters?|lookalike|impersonator|statue|effigy|career|politically|dream|last (?:january|february|march|april|may|june|july|august|september|october|november|december|year|month)|in (?:january|february|march|april|june|july|august|september|october|november|december)|"
    r"19\d\d|20[01]\d|202[0-5]|202[7-9]|20[3-9]\d)\b"
    # Spanish, French, Turkish
    r"|\b(?:podria\w*|si|piden?|pide|pedido|exig\w+|llaman?|rumor\w*|falso\w*|bulo|niega\w*|desmient\w+|descart\w+|intento|amenaz\w*|hace \w+ anos|aniversario|ex|expresident\w*|pourrait|reclam\w+|appel\w* a|exige\w*|dement\w*|rumeur\w*|tentative|menac\w*|ancien\w*|il y a|"
    r"iddia\w*|yalan\w*|istifa(?:ya)? (?:cagr\w+|et\b|etsin|etmeli|edecek mi)|girisimi\w*|eger|cagrisi)\b"
    # Russian, Ukrainian
    r"|если|якщо|может|могут|може\b|слух|чутк|фейк|опроверг|спростув|покуш|замах|попытк|спроб|призва|заклик|требу|вимага|предсказ|пророч|прогноз|годовщин|річниц|бывш|колишн|когда|коли\b|кто |хто |угроз|погроз|после смерти|сериал|фильм|кино|соболезн|співчутт|\bне\b|якобы|нібито"
    # Arabic, Persian, Urdu, Hebrew
    r"|محاول[ةه]|(?<!\w)[وف]?(?:[تي]?حاول\w*|[تي]?سع[يى](?!\w)|سعت(?!\w)|فشل\w*|مصير\w*|مجهول\w*|نافرجام|ناكام\w*|تلاش\w*|سرنوشت|نامعلوم)|احباط|شايع|اشاع|ينف[يى]|نف[يى]|تنف[يى]|ذكر[يى]|(?<!\w)(?:هل|لو|اذا|قد) |يدعو|تدعو|دعوات|مطالب|يطالب|تطالب|يطلب|تهديد|يهدد|نجا|مزاعم|انباء عن|السابق|الراحل|يعز[يى]|تعاز[يى]|تعزي[ةه]|عزاء|تسليت|پيام|تكذيب|اگر|شايعه|تكذيب|سالگرد|تهد[يی]د|ترد[یي]د|افواہ|مطالبہ|سابق|"
    r"ניסיון|(?<!\w)(?:ניסתה|ניסו|ניסה|מנסה|ניסינו|נכשל\w*) |(?<!\w)(?:אם|לא|האם) |שמועות|הכחיש|מכחיש|קורא |קוראים|דורש|אזכרה|לזכר|רבין|לשעבר|איום|האם|עלול|עשוי|יתפטר אם"
    # Chinese, Korean
    r"|传闻|傳聞|谣|謠|若|如果|假如|是否|可能|促|要求|呼吁|呼籲|未|没有|沒有|不会|不會|拒|否认|否認|图谋|圖謀|未遂|周年|週年|唁电|唁電|致电|致電|慰问|慰問|조의|조문|前總統|前总统|预言|預言|후계|만약|설\b|촉구|요구|부인|가짜|루머|시도|전 대통령|기각|부결|될까|하나|추진")

_END = (r"(?=\s*(?:$|[.,;:!|()\"'\u2013\u2014]|-\s)|\s(?:%s)\b)")
_AFTER = r"at|presidency(?! of)|the presidency(?! of)|aged|citing|due|because|in|on|by|near|after|following|amid|as|and|over|under|during|with|while|today|overnight|suddenly|unexpectedly|hours|days|weeks|just|state|reports?|sources|officials?|kremlin|white|along|alongside|despite|early|peacefully|minutes|sparking|leaving|triggering|plunging|deputy|vice"
_LEADIN = (r"(?:(?:the|breaking|breaking news|live|live updates|just in|urgent|update|flash|watch|video|photos|mr|president|prime minister|pm|premier|leader|supreme leader|crown prince|king|speaker|parliament speaker|army chief|military chief|economy minister|"
           r"field marshal|general|gen\.?|ayatollah|sheikh|strongman|ruler|dictator|chinese|embattled|longtime|long-time|veteran|ailing|acting|interim|new|\d\d-year-old|%s)(?:'s)?:? )*")
_START = (r"(?:^|[:;,.!|()\"\u2013\u2014] ?|- |\b(?:as|and|with|that|but|while|says?|said|confirms?|confirmed|announces?|announced|reports?|reported|declares?|declared|media|tv)\b )")
_BE = r"(?:has been |have been |is |was |been |being )?"
_NOTFROM = r"(?! from (?!office|power|the presidency|presidency|post\b|the post|premiership|a |heart|cancer|illness|complications|injuries))"
_JOB = r"(?! as (?:mps?\b|mayor|governor|senator|lawmaker|member of|party|anc|chair\w*|head of (?!state|government)|director|commander|minister of|finance|foreign|defen[cs]e|interior|military|host|ceo|captain|coach|(?:(?!(?:prime|president|premier|pm|and)\b)[a-z]+ ){1,3}(?:party|minister|chief|chair\w*)\b(?<!prime minister)))"
_V = {
    'dies': r"(?:(?:has |have |suddenly |reportedly )?(?:died|dies|passed away|passes away)|(?:is |found |pronounced |declared |confirmed )?dead(?! (?:in the water|on arrival|wrong|set|last|heat|end|serious|against|at odds|ahead|silence|line|lock|weight|cat|man))|succumbs)" + _NOTFROM,
    'killed': _BE + r"(?:killed(?! (?:off|time|it|in (?:polls?|ratings|debate)))|assassinated|shot dead|shot and killed|fatally shot|murdered|slain|killed)",
    'resigns': r"(?:has |have |abruptly |suddenly |finally |formally |officially )*(?:resigns|resigned(?! to\b)|quits|quit|steps down|stepped down|stands down|stood down|abdicates|abdicated|tenders (?:\w+ )?resignation|submits (?:\w+ )?resignation|submitted (?:\w+ )?resignation|hands in (?:\w+ )?resignation|"
               r"announces (?:\w+ )?(?:shock |surprise |immediate )?resignation|announced (?:\w+ )?resignation|(?:says|announces|announced) (?:he|she|that he|that she) (?:is resigning|will resign|is stepping down|will step down|resigns)|to resign(?! (?:by|only|soon))|to step down(?! (?:by|only|soon|from (?!office|power|the presidency))))" + _NOTFROM + _JOB,
    'removed': _BE + r"(?:removed (?:from (?:office|power|the presidency|presidency|post)|as (?:president|prime minister|pm|leader))|ousted|deposed|overthrown|toppled|unseated|impeached and (?:removed(?: from (?:office|power))?|convicted)|convicted (?:by|in) (?:the )?(?:us )?senate|convicted and removed|dismissed as (?:president|prime minister|pm)|"
               r"sacked as (?:president|prime minister|pm)|voted out of office|stripped of (?:the |all )?(?:presidency|powers?|office|titles)|loses (?:the |a |crucial |key |historic )*(?:no[- ])?confidence (?:vote|motion)|lost (?:the |a |crucial |key )*(?:no[- ])?confidence (?:vote|motion)|purged)" + _NOTFROM,
    'impeached': _BE + r"impeached(?! and (?:removed|convicted))",
}
_BODY = r"(?:(?:us |the )?(?:house|senate|congress|parliament|national assembly|assembly|lawmakers|legislators|deputies|mps|chamber|legislature|cabinet|constitutional court|top court|supreme court|court|legislative yuan|politburo|central committee|party))"
_REMOVES = r"(?:convicts?|convicted|removes?|removed|ousts?|ousted|topples?|toppled|unseats?|deposes?|deposed|votes? (?:\d+-\d+ )?to (?:remove|oust|convict|unseat)|voted to (?:remove|oust|convict)|upholds? (?:the )?(?:impeachment|removal|ouster) of)"
_KILLS = r"(?:kills?|killed|assassinates?|assassinated|murders|murdered|shoots dead|shot dead)"
_ARMY = r"(?:army|military|troops|soldiers|generals?|junta|officers|coup leaders|armed forces|guard units|presidential guard)"

# Words for each act in other languages: before the name, and after it. Written plain (no accents, no hamza).
_N = {
    'dies': (r"وفا[ةه]|رحيل|درگذشت|مرگ|умер|скончался|помер|פטירת|מותו של|انتقال", r"توف[يى]|درگذشت|انتقال کر|وفات پا|умер|скончался|помер|мертв|מת\b|נפטר|הלך לעולמו|逝世|去世|病逝|死亡|身亡|사망|별세|급사|öldu|oldu(?= mu)|hayatını kaybetti|vefat etti"),
    'killed': (r"مقتل|اغتيال|استشهاد|ترور|شهادت|убит|убили|погиб|вбито|вбили|убито|загинув|נרצח|נהרג|חוסל|רצח", r"قتل\b|كشته شد|به شهادت رسيد|ترور شد|جاں بحق|شہید|убит|убили|погиб|вбито|вбили|убито|загинув|נרצח|נהרג|חוסל|遇刺身亡|被杀|被殺|遭暗杀身亡|遭暗殺身亡|遇害|피살|암살|öldürüldü|oldürüldü|olduruldu|suikast sonucu"),
    'resigns': (r"استقال[ةه]|تنح[يى]|استعف[اى]\w*|отставка|התפטר\w*", r"يستقيل|استقال(?!\w)|يقدم استقالته|يعلن استقالته|تستقيل|استعفا داد|استعف[یيى] دے|مستعف[یيى]|подал в отставку|ушел в отставку|уходит в отставку|пішов у відставку|подав у відставку|התפטר\w*|מתפטר|הודיע על התפטרותו|辞职|辭職|辞任|下台|请辞|請辭|辞去总统|辭去總統|사임|하야|사퇴|istifa etti"),
    'removed': (r"عزل|اقال[ةه]|الاطاح[ةه] ب|حجب الثق[ةه] عن|отстранен|свергнут|усунут|הדחת", r"برکنار شد|отстранен|свергнут|отстранили|свергли|усунуто|הודח|遭罢免|遭罷免|被罢免|被罷免|被免职|被免職|罷免案通過|罢免案通过|彈劾案成立|파면|실각|축출|برطرف|عدم اعتماد کامياب"),
    'impeached': (r"", r"탄핵소추안 가결|탄핵안 가결|탄핵소추안 국회 통과|弹劾案通过|彈劾案通過"),
}
_NTITLE = r"(?:العاهل|الرييس|رييس الجمهوري[ةه]|رييس الوزراء|رييس الحكوم[ةه]|رييس مجلس النواب|المرشد|القايد|الملك|الامير|ول[يى] العهد|الجنرال|السور[يى]|المصر[يى]|اللبنان[يى]|السعود[يى]|السيد|قايد الجيش|ايت ?الله|سيد|президент\w*|лидер\w*|глава\s\w+|росси[ий]|беларуси|украины|украiни|україни|владимир|александр|ראש הממשלה|נשיא|של|אירא[ןנ])"
_NAFTER = r"(?:\s*(?:$|[.,;:!|()\"'\u2013\u2014\-،؛…])|\s|$)"
_NCOUP = {
    'egypt': r"انقلاب عسكر[يى] ف[يى] مصر|الجيش المصر[يى] يستول[يى] عل[يى] السلط[ةه]|الجيش يطيح بالسيس[يى]", 'syria': r"انقلاب عسكر[يى] ف[يى] (?:سوريا|دمشق)|انقلاب ف[يى] سوريا",
    'turkey': r"\b(?:ordu|tsk|turk silahlı kuvvetleri) yonetime el koydu|\bturkiye'de (?:askeri )?darbe\b", 'russia': r"военный переворот в (?:россии|москве)|переворот в россии", 'belarus': r"(?:военный )?переворот в (?:беларуси|белоруссии|минске)",
    'pakistan': r"مارشل لا\w* نافذ|فوج نے اقتدار سنبھال", 'china': r"中国(?:发生|發生)?政变|北京(?:发生|發生)政变|中國(?:發生)?政變", 'dprk': r"북한(?:서|에서)? (?:군부 )?쿠데타",
    'venezuela': r"\bgolpe (?:de estado|militar) en venezuela\b|\b(?:ejercito|militares|fuerza armada) (?:toman?|tomo) el poder en venezuela\b", 'peru': r"\bgolpe (?:de estado|militar) en (?:el )?peru\b|\b(?:ejercito|militares|fuerzas armadas) (?:toman?|tomaron) el poder en (?:el )?peru\b",
}
_NFALL = {
    'israel': r"הממשלה נפלה|נפילת הממשלה|ממשלת איזנקוט נפלה|הכנסת התפזרה|פיזור הכנסת אושר|אושר פיזור הכנסת", 'lebanon': r"استقال[ةه] (?:حكوم[ةه] (?:نواف )?سلام|الحكوم[ةه] اللبناني[ةه])|حكوم[ةه] (?:نواف )?سلام تستقيل|سقوط (?:حكوم[ةه] (?:نواف )?سلام|الحكوم[ةه] اللبناني[ةه])",
    'pakistan': r"عدم اعتماد (?:کي )?(?:تحر[یي]ک )?کام[یي]اب",
}
# Spanish and French, in the same clause as the name.
_LV = {
    'dies': r"(?:ha muerto|murio|muere|fallece|fallecio|ha fallecido|est mort|est decede|meurt|decede)(?= (?:en|a|tras|a l|des|de|apres|dans)\b|\s*(?:$|[.,;:]))",
    'killed': r"(?:es |fue |ha sido |est |a ete )?(?:asesinado|asesinada|assassine|assassinee|tue|tuee)(?= (?:en|a|tras|por|par|dans|apres)\b|\s*(?:$|[.,;:]))",
    'resigns': r"(?:renuncia|renuncio|dimite|dimitio|presenta su renuncia|presento su renuncia|anuncia su renuncia|demissionne|a demissionne|annonce sa demission|presente sa demission)(?= (?:a la presidencia|a su cargo|al cargo|como president[ae]|tras|en medio|apres|sous)\b|\s*(?:$|[.,;:]))",
    'removed': r"(?:es |fue |ha sido |queda )?(?:destituid[oa]|removid[oa] del cargo|vacad[oa]|derrocad[oa]|est destitue|est renverse)(?= (?:en|tras|por|como|de la presidencia|del cargo|par|apres)\b|\s*(?:$|[.,;:]))",
}
_LREM = r"(?:congreso|senado|parlamento|asamblea|parlement|assemblee|camara)\b(?: (?:de )?(?:\w+))?(?: aprueba| vota)? (?:destituye|destituyo|destituir|vaca|vaco|remueve|removio|destitue)(?: a| al)?"


# "The government falls short of its target" is no fall.
_IDIOM = (r"(?! (?:short|behind|foul|silent|quiet|flat|ill|asleep|victim|prey|back|below|under|within|down|further|deeper|away|from grace|out (?:with|over|of)|in (?:line|step|love|with|(?:the )?(?:\w+ )?(?:polls?|ratings?|rankings?|popularity|esteem|approval))|"
          r"into (?:line|step|debt|deficit|recession|arrears|(?:a |the )?(?:\w+ )?trap)|to (?:(?:a |an |its |the )?(?:new |record |all-time |historic |lowest |low\b|third|second|fourth|last)|\d)|for (?:a |an |the )?(?:\w+ )?(?:scam|hoax|trick|trap|bait|lie|lies))\b)")

# "The government was ousted", not "the government ousted the rebels": no object follows.
_SUFFERS = (r"(?=\s*(?:$|[.,;:!|()\"'\u2013\u2014-])|\s(?:by|in|on|after|as|amid|over|at|following|because|due|with|and|when|today|tonight|overnight|just|hours|days|weeks|months)\b)")
# A leader who gives up the post of party chair and stays in office. Used for every country but
# China and North Korea, where the party post is the power.
_PARTY = (r"(?:(?:[\w'-]+ ){0,4}(?:party|parti)|dpp|kmt|tpp|anc|da|ldp|bjp|congress|labour|labor|tor(?:y|ies)|conservatives?|liberals?|lib dems?|ndp|bloc|snp|plaid(?: cymru)?|dup|sinn fein|gop|republicans?|democrats?|democratic|maga|akp|chp|likud|amal(?: movement)?|"
          r"pml-?n|pti|ppp|united russia|servant of the people|fuerza popular|gerb|pnl|psd|usr|ncp|national coalition|la libertad avanza|psuv|coalition|(?:[\w'-]+ ){0,2}(?:movement|alliance|caucus))")
_POST = r"(?:(?:parliamentary |national |federal |interim |acting |top |party |vice |deputy )*(?:chair\w*|leader(?:ship)?(?! (?:challenge|contest|race|crisis|battle|election|vote|rival|bid|hopeful|calls|says))|head|heads|chief|president|presidency|general secretary|secretary general|boss|helm|posts?|roles?|positions?|jobs?|duties))"
_GIVES_UP = r"\b(?:resign\w*|quits?|step(?:s|ped|ping)? down|stand(?:s|ing)? down|stood down|gives? up|gave up|relinquish\w*|leaves|left|hands? over|remov\w+|oust\w*|dismissed|sacked|replaced|deposed|unseated|toppled|stripped of)"
_PARTY_POST = _c(_GIVES_UP + r"(?: [\w'-]+){0,4}?(?: (?:as|from|of|over))?(?: (?:the|his|her|its|their|ruling|governing|own|post of|position of|role of|job of|[a-z]+'s))* (?:" + _PARTY + r"(?:'s)? " + _POST + r"|" + _POST + r" (?:of|in|at|for) (?:the |his |her |its |their |ruling |governing |[a-z]+'s )*" + _PARTY + r")\b"
                 r"|" + _GIVES_UP + r"(?: [\w'-]+){0,4}? as (?:the |his |her )?(?:chair\w*|party (?!leadership (?:challenge|contest|race|crisis|battle|election|vote))\w+)\b"
                 r"|\b(?:president[ea]|presidencia|jefatura|liderazgo|direccion|lider|cargo) (?:de|del|de la|en el|en la) (?:su )?(?:partido|fuerza popular|libertad avanza|psuv|coalicion|movimiento)|\b(?:presidence|direction|tete) (?:du|de son|de la) (?:parti|formation|mouvement)|\b(?:parti|akp|partisi)\w* (?:genel )?baskan"
                 r"|رياس[ةه] (?:ال)?(?:حزب|حرك[ةه]|تيار)|رييس\w* (?:لل|ل|ال)?(?:حزب|حرك[ةه]|تيار)|پارٹی (?:کی )?صدارت|پارٹی صدر|ראשות (?:ה)?(?:מפלגה|מפלגת|ליכוד|תנועה)|יו[\"״]ר (?:ה)?(?:מפלגה|מפלגת|ליכוד)"
                 r"|(?:лидер|председател|глав|руководител)\w* (?:политической )?(?:партии|единой россии|партiї|партії)|(?:民进党|民進黨|国民党|國民黨|执政党|執政黨|党|黨)(?:中央)?(?:主席|魁|内职务|內職務)|당\s?대표|당\s?총재|당수")
_OFFICE = _c(r"\bas (?:(?!" + _PARTY + r"\b)[\w'-]+ ){0,2}?(?:president(?! of (?:the )?" + _PARTY + r"\b)|pm|prime minister|premier|speaker)\b|\b(?:quits?|resigns|resigned|gives up|leaves|from) (?:the |his |her )?presidency\b(?! of)|\bas head of (?:state|government)\b|\bfrom (?:office|power)\b|\bdowning street\b"
             r"|\b(?:president[ea]|presidencia) de (?:chile|peru|argentina|paraguay|panama|honduras|bolivia|venezuela|la republica|la nacion)\b|总统(?:职务|职位|及|和)|總統(?:職務|職位|及|和)|대통령직|президент\w* (?:россии|украины|беларуси)")


def _build(slug, c):
    place = c['place']
    adj = r"(?:(?:%s)(?:'s)?)" % place
    lead = _LEADIN % place
    out = {'people': [], 'gov': [], 'spread': []}
    stop = _END % _AFTER
    obj = _END % (_AFTER + r"|for|from (?:office|power|the presidency|presidency|post)")       # after "Senate removes X"
    for i, (who, names, titles, ev) in enumerate(c['people']):
        of = r"(?:(?:the )?(?:%s) of (?:the )?(?:%s))" % (titles, place)
        subj = r"(?:(?:%s)(?: of (?:the )?(?:%s))?|%s (?:%s)|%s)" % (names, place, adj, titles, of)
        sub = _START + lead + subj + r"(?:, (?:\d\d|[^,]{2,45}),)? "
        rx = {}
        # The last Khamenei was killed in 2026, so the bare name counts only for an exit that is not a death.
        named = sub.replace(names, names + '|khamenei') if slug == 'iran' else sub
        for kind, verb in _V.items():
            if slug in ('china', 'dprk'):            # the party post is the power there
                verb = verb.replace(_JOB, '').replace(r'as (?:president|prime minister|pm|leader)', r'as (?:president|leader|party leader|party chief|(?:party )?general secretary)', 1)
            if kind in ev or kind == 'removed':
                rx.setdefault(kind, []).append((named if kind in ('resigns', 'removed') else sub) + verb + (_END % (_AFTER + '|of')if kind == 'dies' else stop))
        rx.setdefault('killed', []).append(r"\b" + _KILLS + " " + lead + subj + stop)
        rx['killed'].append(r"\b(?:confirms?|confirmed|announces?|announced|condemns?|mourns?) (?:the )?(?:killing|assassination|murder) of " + lead + subj + stop)
        rx.setdefault('dies', []).append(r"\b(?:confirms?|confirmed|announces?|announced|mourns?|mourning) (?:the )?(?:sudden )?(?:death|passing) of " + lead + subj + stop)
        rx['dies'].append(sub[:-1].replace(r"(?:, (?:\d\d|[^,]{2,45}),)?", '') + r"'s (?:death|passing) (?:confirmed|announced)\b")
        rx['removed'].append(r"\b" + _BODY + r" " + _REMOVES + r" " + lead + subj + obj)
        if 'impeached' in ev:
            rx['impeached'].append(r"\b" + _BODY + r" (?:votes? (?:\d+-\d+ )?to impeach|voted to impeach|impeaches|impeached) " + lead + subj + obj)
        for kind, verb in _LV.items():
            rx.setdefault(kind, []).append(r"(?:^|[:;,.!|\"] ?|\b(?:presidente?a?|president|premier ministre|primer ministro|ministro|que|y|et)\b )(?:de \w+ |del \w+ )?" + r"(?:%s),? " % names + verb)
        rx['removed'].append(r"\b" + _LREM + r" (?:(?:la |el )?president[ea] )?(?:%s)" % names + r"(?=\s*(?:$|[.,;:])| (?:por|tras|de|en|con|y)\b)")
        for kind, verb in (('resigns', 'renuncia|dimite|renuncio|dimitio'), ('dies', 'muere|fallece|murio|fallecio'), ('killed', 'asesinan a|matan a|asesinad[oa]'), ('removed', 'destituyen a|destituid[oa]')):
            rx[kind].append(r"^(?:%s) (?:(?:el|la) )?(?:president[ea] |primer ministro |ministro de economia )?(?:%s)(?=\s*(?:$|[.,;:])| (?:tras|por|en|de|a)\b)" % (verb, names))
        if c.get('native') and i < len(c['native']):
            nom, acc = c['native'][i]
            for kind, (pre, post) in _N.items():
                if pre:
                    rx.setdefault(kind, []).append(r"(?<!\w)(?:%s)\s?(?:%s\s)*(?:%s)(?=%s)(?!\s?(?:'|ابن|نجل|شقيق))" % (pre, _NTITLE, '|'.join(x for x in (nom, acc) if x), _NAFTER))
                rx.setdefault(kind, []).append(r"(?:%s)(?:이|가|은|는)?\s?(?:%s)" % ('|'.join(x for x in (nom, acc) if x), post))
        if slug == 'us':
            rx['removed'] += [r"\b(?:jd |j\.d\. )?vance (?:is |was )?(?:sworn in|takes (?:the )?oath|inaugurated|becomes president)\b(?! as vice)", r"\bcabinet (?:invokes?|invoked) (?:the )?25th amendment\b"]
        out['people'].append((who, {k: [_c(p) for p in v] for k, v in rx.items()}))
    gov, names = c.get('gov') or {}, '|'.join(p[1] for p in c['people'])
    g = {}
    if 'falls' in gov:
        g['falls'] = [r"\b(?:%s|(?:%s)(?:'s)?) (?:coalition |minority |ruling )*government (?:has |is |was )?(?:(?:falls|fell|fallen)" % (adj, names) + _IDIOM + r"|collapses|collapsed|(?:toppled|ousted|brought down|dissolved)" + _SUFFERS + r"|resigns(?! itself)|resigned(?! to\b)|defeated(?= (?:in|on|over|by|at|as|after)\b.{0,30}\bconfidence\b)|loses (?:\w+ ){0,2}(?:no[- ])?confidence (?:vote|motion)|lost (?:\w+ ){0,2}(?:no[- ])?confidence (?:vote|motion))\b",
                      r"\b%s (?:parliament|lawmakers|mps|legislature) (?:topples|toppled|brings down|brought down|ousts|ousted) (?:the )?(?:\w+ )?government\b" % adj,
                      r"\bgovernment (?:falls|collapses|resigns|toppled) in (?:%s)\b(?!'s )" % place, r"\b(?:topples?|toppled|brings? down|brought down) (?:%s|(?:%s)(?:'s)?) (?:coalition |minority |ruling )*government\b(?!'s| (?:\w+ )?(?:debts?|borrowing|bonds?|yields?|spending|costs?|deficit|websites?|servers?|plans?|bills?|policy|policies|sites?|systems?|ban|rules?|appeal)\b)" % (adj, names),
                      r"\b(?:no[- ])?confidence (?:vote|motion) (?:topples|ousts|brings down|unseats) .{0,20}(?:%s)" % names]
        if slug == 'israel':
            g['falls'].append(r"\bknesset (?:dissolves|dissolved|votes to dissolve|passes (?:\w+ )?dissolution bill|is dissolved)\b")
    if gov.get('election'):
        g['election'] = [r"\b(?:%s) (?:calls|triggers|announces) (?:a |an )?(?:snap|early) (?:federal |general |parliamentary )?election" % names, r"\b(?:%s) (?:calls|heads (?:to|for|into)|to hold|faces) (?:a |an )?(?:snap|early) (?:federal |general |parliamentary )?election" % place,
                         r"\b(?:snap|early) (?:federal |general )?election (?:is |has been )?called in (?:%s)\b" % place]
    if 'coup' in gov:
        tail = r"(?:(?:seizes?|seized|takes?|took|grabs?|grabbed|assumes?) (?:over |full )?(?:power|control(?: of (?:the )?(?:country|government|state|capital))?|(?:the )?government)(?! (?:plant|grid|station|line|of (?!the (?:country|government|state|capital))))|(?:topples?|toppled|ousts?|ousted|overthrows?|overthrew|deposes?|deposed|arrests?|arrested|detains?|detained) (?:(?:%s) |the )?(?:president|government|leader|prime minister|supreme leader|(?:%s)%s))(?!'| (?:of|building|buildings|office|offices|headquarters|forces|troops|positions?|sites?|convoys?)\b)" % (adj, names, stop)
        g['coup'] = [r"\b(?:military |army |palace )?coup (?:is |was )?(?:under ?way |unfolds |takes place |launched |hits |rocks )?in (?:%s)\b(?! (?:trial|case|plot))" % place, r"\bcoup (?:topples|ousts|overthrows|removes|deposes) %s(?:%s|(?:%s) (?:president|government|leader))\b(?!')" % (lead, names, adj),
                     r"\b%s (?:%s) %s" % (adj, _ARMY, tail), r"\b%s (?:[\w']+ ){0,7}?(?:seizes?|seized|takes?|took) (?:over |power )in (?:%s)\b" % (_ARMY, place), r"\b(?:%s) coup(?=:| topples| ousts| underway| under way)" % place, r"\bcoup: .{0,40}\b(?:%s)%s" % (names, stop),
                     r"\b%s (?:detains?|detained|arrests?|arrested) %s(?:%s)%s" % (_ARMY, lead, names, stop), r"\b%s (?:topples?|ousts?|ousted|overthrows?|overthrew|deposes?|deposed) %s(?:%s)%s" % (_ARMY, lead, names, stop), r"\b%s (?:removes?|removed) %s(?:%s) from (?:power|office)\b" % (_ARMY, lead, names),
                     r"\b(?:%s) %s(?:ousted|overthrown|deposed|toppled|removed|detained|arrested) (?:in|by) (?:a |an |the )?(?:military |army |palace )?(?:coup|army|military|soldiers|troops|junta|generals)\b" % (names, _BE), r"\bmartial law (?:declared|imposed) (?:in|across) (?:%s)\b(?=.*\b(?:army|military|general)\b)" % place]
        if slug in _NCOUP:
            g['coup'].append(_NCOUP[slug])
    if slug in _NFALL and 'falls' in gov:
        g['falls'].append(_NFALL[slug])
    out['gov'] = {k: [_c(p) for p in v] for k, v in g.items()}
    out['spread'] = [[_c(p) for p in row[2]] for row in c.get('spread') or []]
    return out


_RX = {}


def _rx(slug):
    if slug not in _RX:
        _RX[slug] = _build(slug, T[slug])
    return _RX[slug]


def _clean(title):
    return re.sub(r"\s[|\u2013\u2014-]\s(?=[^|\u2013\u2014-]{2,40}$)(?=[a-z .]*(?:news|times|post|tv|\.com|reuters|bbc|cnn)\b).*$", '', _plain(title).translate(_LETTERS))


def _hedged(t):
    return bool(_NO.search(t))


# An aim is not an exit: "Netanyahu mobilizes protests to topple the government". The clause goes, and the rest of the
# headline is read. A vote is the act itself: "parliament votes to remove X", "votes 61-59 to oust X".
_AIM = _c(r"\b(?:to|will|shall|can|cannot|can't|let's|lets?|helps?|helped) (?:\w+ly |also |soon |now |finally |then )?(?:topple|(?:bring|take)(?= (?:\S+ ){0,5}?down\b)|oust|overthrow|depose|unseat|remove|dismiss|sack|impeach|"
          r"kill|assassinate|murder|eliminate|seize|grab|take (?:over|power|control)|arrest|detain|defeat|dissolve|replace|fall|collapse|die)\b"
          r"(?:(?!\b(?:as|but|while|after|before|says?|said)\b)[^.;:!?|])*")
_VOTED = _c(r"\bvot(?:e|es|ed) (?:\S+ ){0,3}$")


def _no_aims(t):
    return _AIM.sub(lambda m: m.group(0) if m.group(0).split()[0] == 'to' and _VOTED.search(t[:m.start()]) else ' ', t)


# A quick look first: a headline with none of these words reports no exit, so the long lists are not read.
_QUICK = _c(r"\b(?:die|dead|death|passing|passes|passed|succumb|kill|assassin|murder|slain|shot|shoot|resign|quit|step|stood|stand|abdicat|remov|oust|depos|overthr|toppl|unseat|convict|dismiss|sack|vot|strip|los|purg|impeach|"
            r"coup|power|military|army|troop|soldier|general|junta|officer|martial|govern|collaps|fall|fell|knesset|election|vance|cabinet|bring|brought|renunc|dimit|muer|muri|falle|asesin|mata|destitu|vaca|derroc|golpe|ejercit|militares|fuerza|"
            r"meurt|mort|dece|tue|demission|renvers|istifa|oldu|hayat|vefat|suikast|darbe|ordu|tsk|turk silah)|[^\x00-\u024f]")


def events(title, slug):
    """What one headline reports: [(event, person index)]. The person index is None for the government."""
    if slug not in T:
        return []
    t = _clean(title)
    if len(t) < 4 or not _QUICK.search(t) or _hedged(t) or is_look_back(title):
        return []
    t = _no_aims(t)
    rx, out = _rx(slug), []
    party_only = slug not in ('china', 'dprk') and _PARTY_POST.search(t) and not _OFFICE.search(t)
    for i, (_, kinds) in enumerate(rx['people']):
        for kind in ('killed', 'dies', 'resigns', 'removed', 'impeached'):
            if any(p.search(t) for p in kinds.get(kind, ())):
                if kind not in ('resigns', 'removed') or not party_only:
                    out.append((kind, i))
                break
    for kind in ('coup', 'falls', 'election'):
        if any(p.search(t) for p in rx['gov'].get(kind, ())):
            out.append((kind, None))
    return out


def spreads(title, slug):
    """Which effects one headline reports, by their place in the country's list."""
    t = _clean(title)
    # "Recalls its ambassador" is no look back, and a drill that stops is a real effect.
    said = re.sub(r"\brecall(?:s|ed)(?= (?:its |the |their )?(?:ambassador|envoy))|\b(?:drills?|exercises?)\b", '', t)
    if slug not in T or _hedged(said) or is_look_back(title):
        return []
    return [i for i, rxs in enumerate(_rx(slug)['spread']) if all(p.search(t) for p in rxs)]


# ── Reading a scan ──────────────────────────────────────────────────────
_SAYS = {'dies': '{who} died', 'killed': '{who} was killed', 'resigns': '{who} resigned', 'removed': '{who} was removed from office', 'impeached': 'parliament impeached {who}',
         'coup': 'the army took power in {c}', 'falls': 'the government of {c} fell', 'election': 'an early election was called in {c}'}
_COUNTRY = {'us': 'the United States', 'uk': 'the United Kingdom', 'dprk': 'North Korea', 'saudi_arabia': 'Saudi Arabia', 'south_korea': 'South Korea'}


def _country(slug):
    return _COUNTRY.get(slug, slug.replace('_', ' ').title())


def _level(slug, kind, i):
    c = T[slug]
    return int((c['people'][i][3] if i is not None else c.get('gov') or {}).get(kind) or 0)


def _say(slug, kind, i):
    if slug == 'us' and kind == 'impeached':
        return 'the House impeached President Trump'
    return _SAYS[kind].format(who=T[slug]['people'][i][0] if i is not None else '', c=_country(slug))


def _ts(v):
    try:
        d = datetime.fromisoformat(str(v))
        return d if d.tzinfo else d.replace(tzinfo=timezone.utc)
    except Exception:
        return None


def _rows(articles, now):
    """[(title, time, outlet, article)]: dated, from the last week, from a news outlet."""
    out, seen = [], set()
    for a in articles or []:
        if not isinstance(a, dict) or not a.get('title') or banner_gate.is_social(a):
            continue
        at, key = banner_gate._item_time(a), str(banner_gate.outlet_of(a) or '').strip().lower()
        key = re.sub(r"^the |\.(?:com|net|org|co\.\w+)$", '', key)
        if key == 'rss':                      # a tracker's name for its own feeds: the link names the outlet
            key = banner_gate._host(banner_gate._url(a)) or key
        if not at or not key or at - now > timedelta(days=1) or now - at > timedelta(days=KEEP_DAYS):
            continue
        title = _headline(a)
        if (key, title) not in seen:
            seen.add((key, title))
            out.append((title, at, key, a))
    return out


def _item(row):
    a = row[3]
    return {'title': row[0][:240], 'url': str(a.get('url') or a.get('link') or ''), 'source': row[2][:60], 'outlet': row[2][:60], 'published': row[1].isoformat()}


# Jan 1 2027: two false exits in one night rested on small sites that a news search found. An exit now needs two outlets with
# the story on their own address. A missed exit for some hours is better than a false one. False = the rule before that.
OWN_STORIES = True


def _own(a):
    host = banner_gate._host(banner_gate._url(a))
    return bool(host) and not re.search(r'(?:^|\.)(?:google|bing|msn|yahoo)\.', host)


def _backed(rows, own=False):
    """The newest report and the outlets, when 2 or more outlets carry it. own: only stories on the outlet's own address."""
    if own and OWN_STORIES:
        rows = [r for r in rows if _own(r[3])]
    outs = list(dict.fromkeys(r[2] for r in rows))
    if len(outs) < 2:
        return None
    newest = max(rows, key=lambda r: r[1])
    return {'since': min(r[1] for r in rows).isoformat(), 'last': newest[1].isoformat(), 'item': _item(newest), 'outlets': outs[:6]}


def _merge(old, new, now, days):
    """The stored event with this scan's reports added. None when it is too old."""
    if old and (_ts(old.get('last')) is None or now - _ts(old['last']) > timedelta(days=days)):
        old = None
    if not new:
        return old
    if old:
        new = dict(new, since=min(old.get('since') or new['since'], new['since']), last=max(old['last'], new['last']))
    return new


def check(slug, articles, now=None, redis_get=None, redis_set=None):
    """The level that a leader's exit gives this country now, or None. Never raises."""
    try:
        if slug not in T or os.environ.get('LEADER_EXIT', '1') == '0':
            return None
        now = now or datetime.now(timezone.utc)
        rec = redis_get(KEY % slug) if redis_get else None
        rec = rec if isinstance(rec, dict) else {}
        rows = _rows(articles, now)
        hits = {}
        for r in rows:
            for kind, i in events(r[0], slug):
                hits.setdefault((kind, i), []).append(r)
        # Outlets that name different acts for one exit ("dies", "killed") back each other, at the lower level.
        fresh = {}
        for (kind, i), rs in hits.items():
            lv = _level(slug, kind, i)
            same = rs + [r for (k2, i2), r2 in hits.items() if (k2, i2) != (kind, i) and (i2 == i or i2 is None or i is None) and _level(slug, k2, i2) >= lv and k2 != 'impeached' and kind != 'impeached' for r in r2]
            got = _backed(same, own=True)
            # Each headline that reads as an exit goes to the log, so that a wrong one is found before a second outlet has it.
            print('[Leader Exit] %s: %s%s: %s' % (slug, kind, '' if got else ' (not two own stories)', ' | '.join('%s%s: %s' % (banner_gate.outlet_of(r[3]) or '?', '*' if _own(r[3]) else '', r[0][:140]) for r in rs[:4])))
            if got:
                fresh['%s:%s' % (kind, '' if i is None else i)] = dict(got, item=_item(max(rs, key=lambda r: r[1])))
        kept = rec.get('events') if isinstance(rec.get('events'), dict) else {}
        # A saved event whose own headline does not say it by the rules of today goes.
        kept = {k: v for k, v in kept.items() if not (v.get('item') or {}).get('title') or k.split(':')[0] in {e for e, _ in events(v['item']['title'], slug)}}
        live = {}
        for k in set(kept) | set(fresh):
            row = _merge(kept.get(k), fresh.get(k), now, SPREAD_DAYS)
            if row and k.split(':')[0] in _SAYS:
                live[k] = row
        old = rec.get('spread') if isinstance(rec.get('spread'), dict) else {}
        # A saved effect that rests on a death goes too, when its headline does not report that death.
        for k, v in list(old.items()):
            row = (T[slug].get('spread') or [])[int(k):int(k) + 1]
            same = row[0][3].get('same') if row and len(row[0]) > 3 else None
            title = (v.get('item') or {}).get('title')
            if same and title and same not in {e for e, _ in events(title, slug)}:
                old = {x: y for x, y in old.items() if x != k}
        effects = {}
        for i, row in enumerate(T[slug].get('spread') or []):
            limit = row[3] if len(row) > 3 else {}
            gone = [_ts(v['since']) for k, v in live.items() if 'who' not in limit or (k.split(':')[1] == str(limit['who']) and not k.startswith('impeached'))]
            got = None
            if gone or limit.get('alone'):
                pool = [r for r in rows if (limit.get('alone') or r[1] >= min(gone) - timedelta(hours=1)) and i in spreads(r[0], slug)
                        and ('same' not in limit or any(k == limit['same'] for k, _ in events(r[0], slug)))]
                got = _backed(pool)
            hit = _merge(old.get(str(i)), got, now, KEEP_DAYS)
            if hit:
                effects[str(i)] = hit
        if redis_set and (live or effects or rec):
            redis_set(KEY % slug, {'events': live, 'spread': effects, 'at': now.isoformat(), 'version': __version__}, RECORD_TTL)
        best = None
        for i, hit in effects.items():
            row = T[slug]['spread'][int(i)]
            if best is None or row[0] > best['level']:
                best = {'level': row[0], 'event': 'spread', 'say': row[1] + '.', 'spread': True, 'row': hit}
        for k, hit in live.items():
            kind, i = k.split(':')
            i = int(i) if i else None
            lv = _level(slug, kind, i)
            if lv and now - _ts(hit['last']) <= timedelta(days=KEEP_DAYS) and (best is None or (lv, hit['last']) > (best['level'], best['row']['last'])):
                best = {'level': lv, 'event': kind, 'say': 'Two or more outlets report that %s.' % _say(slug, kind, i), 'spread': False, 'row': hit}
        if not best:
            return None
        row = best.pop('row')
        why = T[slug]['why']
        until = _ts(row['last']) + timedelta(days=KEEP_DAYS)
        return dict(best, why='It matters because ' + why + '.', item=row['item'], outlets=row['outlets'], since=row['since'], last=row['last'], until=until.isoformat(), version=__version__, leaders_as_of=LEADERS_AS_OF)
    except Exception as e:
        print('[Leader Exit] %s: skipped (%s)' % (slug, str(e)[:120]))
        return None


# ── For the page ────────────────────────────────────────────────────────
def _of(raw):
    raw = raw if isinstance(raw, dict) else {}
    e = raw.get('leader_exit') or (raw.get('level_gate') or {}).get('leader_exit')
    if not (isinstance(e, dict) and e.get('say') and isinstance(e.get('item'), dict)):
        return None
    # A result saved before this rule changed: an attempt is not shown as a death, also before the next scan.
    return None if e.get('event') in GONE and _hedged(_clean(e['item'].get('title') or '')) else e


def reason(raw, level):
    e = _of(raw)
    return (e['say'] + ' ' + e['why'], e['item']) if e and e.get('level') == level else None


def also(raw, level):
    e = _of(raw)
    return e['say'] if e and int(e.get('level') or 0) < int(level or 0) else ''

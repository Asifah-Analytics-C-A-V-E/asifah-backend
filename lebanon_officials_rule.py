"""
lebanon_officials_rule.py -- attacks on senior officials in Lebanon. No network, no storage.

THE RULE (agreed Dec 28 2026). Two news outlets for each.
  L5  a senior official, or a leader on the list below, is killed on purpose.
  L4  an attempt on one of them fails, or the Lebanese state confirms a plot.
  A weapons store, seized explosives or a site closed to the state changes nothing by itself
  (lebanon_weapons_watch.py tells of those).

WHO COUNTS, by title and not only by name
  - The president, the speaker, the prime minister, ministers, members of parliament.
  - The army commander and the heads of the security services.
  - Senior judges: the title must say so (top prosecutor, military judge, head of a court).
  - Foreign ambassadors posted to Lebanon, of any country.
  - The UN Special Coordinator for Lebanon (UNSCOL). This post stays.
  - The commander of UNIFIL, for as long as there is one. UNIFIL's mandate ends on Dec 31 2026
    and it leaves during 2027. No date is needed here: when the post is gone, no news names it.
  - Hizballah's members of parliament count like all the others, whoever attacks them.

AND BY NAME (v1.2.0). The list is LEADERS below: change it when a post changes hands.
  - The former presidents who are alive. On Dec 28 2026: Amine Gemayel, Emile Lahoud, Michel Sleiman, Michel Aoun.
  - The former prime ministers who are alive. On Dec 28 2026: Najib Mikati, Fouad Siniora, Tammam
    Salam, Saad Hariri, Hassan Diab.
  - Party leaders: Samir Geagea (Lebanese Forces), Samy Gemayel (Kataeb), Taymour Joumblatt
    (Progressive Socialist Party, since May 25 2023) and his father Walid Joumblatt, who led it before,
    and Sleiman Frangieh (Marada). Not his son Tony, who counts as a member of parliament, and not his
    grandfather of the same name, the president who died in 1992.
  - The head of Hizballah: Naim Qassem, or whoever is its secretary-general. His death would set off
    other events, so the page says what to watch, and Lebanon's lines to Israel and Iran light up.
    No level in those countries changes because of it.
  Not in the rule: other former officials and former ministers, other party leaders, Hizballah's
  military chief and its commanders, Lebanon's ambassadors abroad, ambassadors in other countries,
  bodyguards, family, and people with the same family name.

HIZBALLAH'S LEADER, AND WHO IS NOT
  Headlines use "Hezbollah chief" and "Hezbollah leader" for commanders too. On Dec 26 2026 one said
  "Israeli strike reportedly kills Hezbollah chief" about the military chief. So those words count only
  when another outlet names Qassem or says "secretary-general". Israel's word alone does not count:
  one of the outlets must tell it without "Israel says".

WHAT DOES NOT COUNT
  - A natural death, an illness or an accident.
  - A rumor, a warning, a threat, a question or a denial.
  - A plot that only an unnamed source, one party or another country speaks of. The page says
    that it waits for the state.
  - Old stories: Rafik Hariri, Nasrallah, the tribunal, anniversaries, court cases about earlier killings.
  - Sharp words: "attacks the minister over the budget" is not an attack.
  - An attack on an embassy, an office or a home with no attempt on the person.
  - Peacekeepers and patrols: the UNIFIL rules in rhetoric_tracker.py read those.

WHOSE DATE
  Google News can give an old killing a new date. A killing needs two outlets with their own link
  and date, the same as an invasion. An attempt or a plot needs one.

WHEN IT COMES DOWN
  Seven days after the last report that the event happened. Reports about a funeral, a trial or an
  inquiry do not renew it, so the level does not stay up for as long as people write about it.
  Then Lebanon goes back to what its other news says, and never below L3 while the war goes on.

HOW A HEADLINE IS READ
  In clauses, English and Arabic. The official must be the one who is hit: "PM condemns killing
  of soldier" names an official and is not this rule.

read(headline, ...) and state(week_ev, l5, now) are pure; tests/test_lebanon_officials_rule.py runs them.
"""
import re
from datetime import datetime, timezone

import lebanon_l5_rule as _L5
import lebanon_weapons_watch as _ARMS

__version__ = '1.2.0'
KILLED, ATTEMPT, PLOT = 'official:killed', 'official:attempt', 'official:plot'
PLOT_CLAIM = 'official:plot_claim'
LEVELS = {KILLED: 5, ATTEMPT: 4, PLOT: 4, PLOT_CLAIM: 3}
_OWN_LINKS = {KILLED: 2, ATTEMPT: 1, PLOT: 1}


def _rx(*p):
    return re.compile('|'.join(p), re.I)


# ── Leaders by name ─────────────────────────────────────────────────────
# Each one becomes a single word in the headline ("ldrgeagea") before it is read, with the titles in
# front of the name. So "former" in "former prime minister Mikati" is not read as "a former official".
_HEZ = r"(?:hez?boll?ah|hiz?ball?ah|hizbull?ah|hezball?ah|hizboll?ah)"
LEADERS = {     # key: (first names, family name, the family name alone is enough, Arabic, how the page names the person)
    'agemayel': (r"amine?", r"(?:al-|el-)?(?:g[ae]mayel|jumayyil)", False, r"أمين الجميّ?ل", 'Former president Amine Gemayel'),
    'lahoud': (r"[eé]mile?", r"lah+oud", False, r"(?:الرئيس|الجمهورية)\s+(?:(?:السابق|الأسبق|العماد|للجمهورية|اللبناني)\s+)*[إا]ميل لحود", 'Former president Emile Lahoud'),
    'sleiman': (r"michel", r"s(?:[ou]|ou)?l[ea]i?man", False, r"ميشال سليمان", 'Former president Michel Sleiman'),
    'maoun': (r"michel", r"aoun", False, r"ميشال عون", 'Former president Michel Aoun'),
    'frangieh': (r"s(?:[ou]|ou)?l[ea]i?man", r"fran[gj]i(?:y?eh?|[eé])", True, r"(?:سليمان )?فرنجي[ةه]", 'Sleiman Frangieh, the leader of the Marada Movement'),
    'mikati': (r"na[jg]ib", r"mi[kq]ati", True, r"(?:نجيب )?ميقاتي", 'Former prime minister Najib Mikati'),
    'siniora': (r"fou?ad|fuad", r"(?:al-|el-)?s[aei]nior[ae]", True, r"(?:فؤاد )?السنيورة", 'Former prime minister Fouad Siniora'),
    'tsalam': (r"tam+am", r"salam", False, r"تمام سلام", 'Former prime minister Tammam Salam'),
    'shariri': (r"sa['’]?ad(?:eddine)?", r"(?:al-|el-)?hariri", False, r"سعد (?:الدين )?الحريري", 'Former prime minister Saad Hariri'),
    'diab': (r"has+an", r"diab", False, r"حسان دياب", 'Former prime minister Hassan Diab'),
    'geagea': (r"sam[ie]r", r"(?:gea?gea|jaa?['’]?jaa?['’]?)", True, r"(?:سمير )?جعجع", 'Samir Geagea, the leader of the Lebanese Forces party'),
    'gemayel': (r"sam[iy]", r"(?:al-|el-)?(?:g[ae]mayel|jumayyil)", False, r"سامي الجميّ?ل", 'Samy Gemayel, the leader of the Kataeb party'),
    'tjoumblatt': (r"ta[iy]?mou?r|teymou?r", r"j[ou]+[mn]bl+at+", False, r"تيمور جنبلاط", 'Taymour Joumblatt, the leader of the Progressive Socialist Party'),
    'wjoumblatt': (r"walid", r"j[ou]+[mn]bl+at+", False, r"وليد جنبلاط", 'Walid Joumblatt, the former leader of the Progressive Socialist Party'),
    'joumblatt': (r"(?!)", r"j[ou]+[mn]bl+at+", True, r"جنبلاط", 'Walid or Taymour Joumblatt'),
    'qassem': (r"na[iy]e?m|sheikh|sheikh na[iy]e?m", r"[qk]as+[ei]m", False, r"(?:الشيخ )?نعيم قاسم|الشيخ قاسم", 'Hizballah\u2019s leader, Naim Qassem'),
}
_TITLE = (r"(?:(?:the|lebanon(?:['’]s)?|lebanese|former|ex|ex-lebanese|one-time|veteran|druze|christian|sunni|maronite|opposition|psp|progressive|socialist|party|forces|lf|kataeb(?:['’]s)?|phalang\w+|marada(?:['’]s)?|fpm|founder|president|general|gen\.?|army|commander|presidential|candidate|hopeful|future|movement|" + _HEZ +
          r"(?:['’]s)?|leader|chief|head|boss|politician|figure|mp|secretary[- ]general|prime|minister|premier|pm|dr\.?|sheikh)[\s-]+)*")
# What a comma sets apart after a name: ", former president of Lebanon,", ", the leader of Marada,", ", who led the PSP,".
_POST_WAS = (r"(?:the\s+)?(?:lebanon['’]s\s+|lebanese\s+)?(?:former|ex|one-time)[- ](?:lebanese\s+)?(?:prime minister|premier|pm|president|head of (?:state|government)|(?:[\w-]+\s+){0,3}(?:leader|chief|head))"
             r"(?:\s+(?:of|and)\s[^,;:()–—]{3,50}?)?")
_APART = (r"(?:,\s*" + _POST_WAS + r"(?:,|(?=\s*$))|\s+[–—-]\s+" + _POST_WAS + r"\s+[–—-](?=\s)|\s*\(" + _POST_WAS + r"\)"
          r"|,\s*(?:the\s+)?(?:leader|head|chief|founder|president)\s+of\s[^,;:]{3,50}(?:,|$)|,\s*who\s[^,;:]{3,60},)?")
# "Michel Sleiman Khoury" is somebody else. "Michel Sleiman Killed in Blast" is a headline in capitals.
_NOT_MORE = (r"(?!\s+(?-i:(?!(?:Kill|Dead|Dies|Died|Assassin|Murder|Slain|Shot|Surviv|Escap|Wound|Injur|Unhurt|Unharmed|Safe|Target|Attack|Gunned|Narrowly|Reported|Among|After|And|As|Is|Was|Has|In|By|Convoy|Motorcade|Car|Hurt|Hit|Ambush|Blown|Stabbed|Eliminat|Says|To|From|At|On|With|Of|For)[a-z]*\b)[A-Z][a-z]+\b))")
_LEAD = r"(?:leader|chief|head|president)"
_POSTS = (      # the post without the name. "Lebanese Forces leader in Jbeil" is a local one.
    ('geagea', r"(?:lebanese forces(?: party)?|lf)\s+" + _LEAD + r"(?!\s+(?:in|of|for)\b)|" + _LEAD + r" of (?:the )?lebanese forces\b(?! (?:in|for)\b)|رئيس (?:حزب )?القوات اللبنانية"),
    ('gemayel', r"(?:kataeb|phalange)(?: party)?\s+" + _LEAD + r"(?!\s+(?:in|of|for)\b)|" + _LEAD + r" of (?:the )?(?:kataeb|phalange)(?: party)?\b|رئيس حزب الكتائب(?: اللبنانية)?"),
    ('tjoumblatt', r"(?:psp|progressive socialist party)\s+" + _LEAD + r"(?!\s+(?:in|of|for)\b)|" + _LEAD + r" of (?:the )?(?:psp|progressive socialist party)\b|رئيس الحزب التقدمي الاشتراكي"),
    ('frangieh', r"marada(?: movement| party)?\s+" + _LEAD + r"(?!\s+(?:in|of|for)\b)|" + _LEAD + r" of (?:the )?marada(?: movement| party)?\b|رئيس تيار المردة"),
    ('hezsg', _HEZ + r"(?:['’]s)?\s+secretary[- ]general|secretary[- ]general of " + _HEZ + r"|(?:ال)?[أا]مين (?:ال)?عام (?:ل|لل)?حزب الله"),
    ('hezchief', _HEZ + r"(?:['’]s)?\s+(?:top\s+|overall\s+)?(?:leader|chief|head|boss)\b(?!\s+(?:in(?!\s+(?:an?\s+)?(?:beirut|israeli|air|deadly|overnight))|of|for|on)\b)|(?:leader|head) of " + _HEZ + r"\b|زعيم حزب الله"),
)
# In front of a family name that stands alone: any other capital word is somebody else's first name ("Azmi Mikati").
_BEFORE_OK = re.compile(r"(?:^|[^\w'’.-])(?:(?-i:[a-z])[\w'’-]*|on|of|to|by|for|with|against|after|as|and|in|at|kills?|killed|kill|assassinates?|assassinated|assassinate|murders?|targets?|targeted|targeting|hits?|strikes?|shoots?|guns?|attack|"
                        r"attempt|attacks?|ambush|blast|bomb|down|foils?|plot|survives?|say|says|lebanon['’]s|lebanese|beirut|breaking|gunmen|eliminates?)\s+$", re.I)
_KNOWN = re.compile(r"\bldr(agemayel|lahoud|sleiman|maoun|frangieh|mikati|siniora|tsalam|shariri|diab|geagea|gemayel|[tw]?joumblatt|qassem|hezsg|hezchief)\b")
# The president of the same name died in 1992, and an MP Frangieh is the son, Tony. They are not the leader of Marada.
_OTHER_FRANGIEH = (re.compile(r"\b((?:(?:mps?|lawmaker|(?<!marada )(?<!movement )(?<!party )president|tony|samir|hamid|antoine|bassel|vera)\s+)+)(?:s(?:[ou]|ou)?l[ea]i?man\s+)?fran[gj]i(?:y?eh?|[eé])\b", re.I),
                   re.compile(r"(?<!\w)([ولب]?(?:(?:(?:ال)?نائب|الرئيس|رئيس الجمهورية|طوني|سمير|حميد|أنطوان|باسل)\s+(?:(?:السابق|الراحل|الأسبق)\s+)?)+)(?:سليمان\s+)?فرنجي[ةه](?!\w)"))
_AR_CLITIC = r"(?<!\w)(?P<pre>[ولب]?)"


def _tag(head):
    """The headline with each leader as one word."""
    def alone(m):
        before = head[:m.start()]
        word = re.search(r"([\w'’.-]+)\s+$", before)
        same = not word or not word.group(1)[:1].isupper() or _BEFORE_OK.search(before)
        return 'ldr' + key if same else m.group(0)
    for rx in _OTHER_FRANGIEH:
        head = rx.sub(lambda m: m.group(1) + 'Frnjh', head)
    for key, (first, family, bare, arabic, _) in LEADERS.items():
        full = r"(?<![\w'’])" + _TITLE + r"(?:" + first + r")\s+" + family + r"\b" + (_NOT_MORE if key in ('agemayel', 'sleiman', 'maoun', 'frangieh') else '') + _APART
        if key == 'diab':        # a professor in Canada has the same name
            full = r"(?<![\w'’])" + _TITLE + r"(?:prime minister|premier|pm)\s+(?:has+an\s+)?diab\b|(?<![\w'’])has+an diab\b(?=.*\b(?:prime minister|premier|pm)\b)" + _APART
        elif key == 'tsalam':    # the prime minister today is a Salam too
            full += r"|(?<![\w'’])" + _TITLE + r"(?:former|ex)[- ](?:lebanese )?(?:prime minister|premier|pm) salam\b"
        elif key == 'qassem':
            full += r"|(?<![\w'’])" + _TITLE + _HEZ + r"(?:['’]s)?\s+(?:leader|chief|head|boss|secretary[- ]general)\s+(?:sheikh\s+)?" + family + r"\b(?!\s+[A-Z][a-z]+(?<!Killed)(?<!Dead))"
        elif key == 'lahoud':    # his son, a former member of parliament, has the same name
            full = r"(?<![\w'’])" + _TITLE + r"president\s+(?:[eé]mile?\s+)?lah+oud\b(?!\s+jr)" + _APART + r"|(?<![\w'’])[eé]mile? lah+oud,\s*(?:the\s+)?(?:lebanon['’]s\s+|lebanese\s+)?(?:former|ex)[- ](?:lebanese\s+)?president\b(?:\s+of\s+(?:the\s+)?(?:lebanon|(?:lebanese\s+)?republic)\b)?,?"
        elif key in ('agemayel', 'sleiman', 'maoun'):     # "President Aoun" alone is the president today
            full += r"|(?<![\w'’])" + _TITLE + r"(?:former|ex)[- ](?:lebanese )?president\s+(?:general\s+)?" + family + r"\b" + _NOT_MORE
        elif key == 'gemayel':
            full += r"|(?<![\w'’])" + _TITLE + r"(?:kataeb|phalange)(?: party)?\s+" + _LEAD + r"\s+" + family + r"\b"
        if key in ('lahoud', 'sleiman', 'maoun'):         # all three led the army before
            head = re.sub(r"\b(?:former|ex)[- ](?:lebanese )?(?:army (?:chief|commander)|general) and (?=(?:former )?president (?:[eé]mile?|michel)\b)", '', head, flags=re.I)
        head = re.sub(full, 'ldr' + key, head, flags=re.I)
        if bare:
            head = re.sub(r"(?<![\w'’-])(?:" + _TITLE[:-1] + r"+)" + family + r"\b" + _APART, 'ldr' + key, head, flags=re.I)
            head = re.sub(r"(?<![\w'’-])" + family + r"\b" + _APART, alone, head, flags=re.I)
        ar = r"(?:(?:الرئيس|الزعيم|الدكتور|الشيخ|النائب|رئيس|الحكومة|الوزراء|السابق|الأسبق|الجمهورية|للجمهورية|الجنرال|العماد|الوزير|تيار|المردة|زعيم|حزب|الحزب|القوات|اللبنانية|اللبناني|الكتائب|التقدمي|الاشتراكي|الدرزي|[أا]مين عام|ال[أا]مين العام (?:ل|لل)?حزب الله|زعيم حزب الله|السيد)\s+)*"
        not_kin = r"(?<!ستريدا )(?<!كمال )(?<!نورا )(?<!داليا )(?<!أصلان )(?<!عزمي )(?<!طه )(?<!ماهر )" if bare else ''
        head = re.sub(_AR_CLITIC + ar + not_kin + r"(?:" + arabic + r")(?!\w)", lambda m: (m.group('pre') or '') + 'ldr' + key, head)
    if re.search(_HEZ + r"|\bnasrallah\b|\bdahi\w+", head, re.I):     # "Hezbollah's Qassem", "Qassem ... joins Nasrallah"
        key = 'qassem'
        head = re.sub(r"(?<![\w'’-])(?:" + _HEZ + r"(?:['’]s)?\s+)?[qk]as+[ei]m\b(?!['’]?\s+(?:sole?imani|sulaimani|taj\w*|(?-i:[A-Z][a-z]+)\s+(?-i:[A-Z][a-z]+)))", alone, head, flags=re.I)
    for key, rx in _POSTS:
        if key == 'hezchief':    # "Hezbollah chief Bilal Abu Issa" is somebody else, and "Hezbollah chief of staff" is not the leader
            rx = r"(?:" + rx + r")(?!\s+(?-i:[A-Z][a-z]+\s+[A-Z][a-z]+)(?<!Killed In)(?<!In Israeli)(?<!In Beirut)(?<!Israeli Strike)|['’]s)"
        en = r"(?<![\w'’-])(?:(?:the|lebanon's|lebanese)\s+)?(?:" + rx + r")"
        head = re.sub(en, 'ldr' + key, head, flags=re.I)
    return re.sub(r"\s+", ' ', head)


# ── Who is an official ──────────────────────────────────────────────────
_ABROAD = (r"(?:israel|syria|iran|iraq|u\.?s\.?a?|united states|america|france|britain|uk|germany|italy|spain|russia|china|turkey|t[uü]rkiye|egypt|jordan|saudi arabia|qatar|kuwait|the uae|cyprus|greece|yemen|libya|tunisia|"
           r"algeria|morocco|sudan|pakistan|ukraine|india|washington|paris|london|moscow|tehran|damascus|baghdad|cairo|amman|riyadh|doha|ankara|berlin|rome|madrid|nicosia|athens|tunis|algiers|brussels|geneva|new york|the un\b|the united nations|"
           r"venezuela|haiti|colombia|mexico|nigeria|somalia|mali|serbia|slovakia|poland|japan|korea|ecuador)")
_ADJ = (r"(?:israeli|syrian|iranian|iraqi|u\.?s\.?|american|french|british|german|italian|spanish|russian|chinese|turkish|egyptian|jordanian|saudi|qatari|kuwaiti|emirati|cypriot|greek|yemeni|libyan|tunisian|algerian|moroccan|sudanese|"
        r"pakistani|ukrainian|indian|palestinian|dutch|belgian|swiss|swedish|norwegian|danish|austrian|polish|czech|hungarian|romanian|bulgarian|japanese|south korean|korean|canadian|australian|brazilian|argentin\w+|mexican|armenian|irish|"
        r"portuguese|finnish|serbian|venezuelan|colombian|haitian|nigerian|somali|slovak|eu|european(?: union)?|vatican|papal|foreign|arab|western|gulf|omani|bahraini)")
_FAR = r"(?:israel|syria|iran|iraq|france|britain|germany|italy|russia|china|turkey|egypt|jordan|qatar|kuwait|cyprus|yemen|libya|tunisia|algeria|pakistan|ukraine|india|america|haiti|colombia|slovakia)(?:'s|’s)"
_NAMES = r"(?:joseph aoun|president aoun|nawaf salam|pm salam|nabih berri|speaker berri|rodolphe haykal|general haykal|aoun(?=\s+and\s+salam)|salam(?=\s+and\s+aoun))"
_SEC = r"(?:general security|state security|internal security forces|internal security|isf|army intelligence|military intelligence|information branch|judicial police)"
_HEAD_OF = r"(?:head|chief|director(?:[ -]general)?|commander|boss)"
_STATE_EN = (r"(?:(?:the\s+)?(?:lebanese\s+|lebanon(?:'s|’s)?\s+)?(?:president|(?:parliament\s+|house\s+)?speaker|prime minister|premier|pm|"
             r"(?:(?:caretaker|foreign|interior|defen[cs]e|justice|finance|health|energy|economy|information|labou?r|education|culture|environment|agriculture|industry|displaced|social affairs|telecoms?|public works|cabinet|deputy prime|state|youth(?: and sports)?|tourism|administrative development)\s+)*minister|"
             r"mp|lawmaker|member of parliament|army (?:chief|commander)|commander of the (?:lebanese )?army|" + _SEC + r"\s+" + _HEAD_OF + r"|" + _HEAD_OF + r"\s+of\s+(?:the\s+)?(?:lebanese\s+|lebanon(?:'s|’s)\s+)?" + _SEC +
             r"|(?:top|senior|chief|state|public|general|military|lead|supreme court|cassation)\s+(?:lebanese\s+)?(?:public\s+)?(?:prosecutor|judge|magistrate)|chief justice|(?:investigating|investigative)\s+judge|judge (?:tarek )?bitar|judge (?:claude )?ghanem"
             r"|head of the (?:judicial council|higher judicial council|military court|constitutional council|state council))|" + _NAMES + r")")
_AMB_EN = (r"(?:(?:the\s+)?(?:" + _ADJ + r"\s+)?(?:ambassador|apostolic nuncio|nuncio|envoy(?=\s+(?:to|in)\s+(?:lebanon|beirut)))(?:\s+(?:to|in)\s+(?:lebanon|beirut))?|" + _FAR + r"\s+(?:ambassador|nuncio)|vatican(?:'s|’s)?\s+(?:ambassador|nuncio)|(?:ambassador\s+)?michel issa)")
_UN_EN = (r"(?:(?:the\s+)?(?:un|united nations|u\.n\.)\s+special coordinator(?:\s+for\s+lebanon)?|special coordinator for lebanon|unscol (?:chief|head|coordinator)|(?:un|u\.n\.)\s+(?:envoy|coordinator)\s+(?:to|for|in)\s+lebanon|(?:jeanine )?hennis[- ]plasschaert|"
          r"unifil(?:'s|’s)?\s+(?:force\s+)?(?:commander|chief|head)|(?:commander|head|chief) of unifil)")
_WHO_EN = r"(?P<who>ldr[a-z]+|" + _STATE_EN + r"|" + _AMB_EN + r"|" + _UN_EN + r")"
# A name after the title: "minister Joe Raggi", "MP from Zahle", never a verb or another person.
_GAP = (r"(?:,?\s+(?!(?:and|or|as|after|amid|over|on|at|with|who|that|whose|says?|said|told|tells|vow\w*|urge\w*|call\w*|meet\w*|visit\w*|condemn\w*|mourn\w*|den(?:y|ies|ied)|warn\w*|slam\w*|blame\w*|announce\w*|confirm\w*|order\w*|"
        r"bodyguards?|guards?|aides?|advis\w+|driver|sons?|daughter|brothers?|wife|cousin|nephew|relatives?|family|office|home|house|residence|supporters?|staff|bill|party|bloc|deputy|\w+ing|\w+(?<!\bs)es|killed|assassinated|survive\w*|escape\w*|unhurt|soldiers?|people|civilians?|hezbollah|israel\w*)\b)"
        r"[\w'’.-]+){0,4}?")
_POSS = r"(?!(?:'s|’s))"
_KILL = r"(?:assassinated|killed(?!\s+(?:the|any|all|off|his|her|its|hopes?|talks)\b)|shot dead|gunned down|murdered|slain|shot and killed|fatally shot|blown up|stabbed to death|dies? (?:in|after) (?:an? )?(?:\w+ )?(?:attack|bombing|blast|explosion|shooting|ambush|assassination|strike|airstrike)|dead (?:in|after) (?:an? )?(?:\w+ )?(?:attack|bombing|blast|explosion|shooting|ambush|strike)|dead after (?:gunmen|gunfire|shots|a? ?bomb|attackers)|dies? (?:of|from) (?:gunshot |his |her |bullet )?wounds|died (?:of|from) (?:gunshot |his |her |bullet )?wounds)"
_KILLED_EN = _rx(
    r"(?<![\w'’])" + _WHO_EN + _POSS + _GAP + r",?\s+(?:(?:is|was|has been|been|reportedly|among(?: those)?|and \w+ others?|and (?:two|three|four|five|several) \w+)\s+){0,3}" + _KILL + r"\b",
    r"\b(?:kills?|assassinates?|claims? (?:the )?life of|claimed (?:the )?life of|fells?|killed|assassinated|murders|shoots? dead|guns? down)\s+(?:a\s+|an\s+|the\s+)?" + _WHO_EN.replace('?P<who>', '?P<who2>') + _POSS + r"(?!\s+(?:bill|vote|deal|proposal|aide|guard|bodyguard|driver|son|brother|adviser|relative|supporter|staff|and wound))")
_NEED = r"(?:shots|gunshots?|grenade|rpg|landmine|assassination (?:attempt|bid)|attempt(?:ed)? (?:assassination|on (?:his|her|their) life)|attack|ambush|bomb(?:ing)?|blast|explosion|shooting|gunfire|car bomb|drone strike|air ?strike|strike|gunmen|gun attack|drone attack|roadside bomb)"
_ATTEMPT_EN = _rx(
    r"(?<![\w'’])" + _WHO_EN + _POSS + _GAP + r",?\s+(?:(?:is|was|has|narrowly|reportedly)\s+){0,3}(?:survives?|survived|escapes?|escaped|unhurt|unharmed|safe|shot and (?:wounded|injured)|wounded|injured|hurt|targeted|in critical condition|critically (?:hurt|wounded|injured))\s+(?:\w+\s+){0,2}?(?:(?:in|after|by|from|as)\s+)?(?:an?\s+|the\s+)?(?:\w+\s+){0,2}?" + _NEED + r"\b",
    r"(?<![\w'’])" + _WHO_EN.replace('?P<who>', '?P<who6>') + _POSS + _GAP + r",?\s+(?:(?:is|was|has been)\s+)?(?:shot and (?:wounded|injured|hurt)|(?:narrowly\s+)?escapes? (?:death|assassination)|(?:narrowly\s+)?survives? (?:being shot|assassins?))\b",
    r"\b(?:failed hit|assassination attempt|attempted assassination|attempt on the life|failed (?:bid|attempt|plot) to (?:kill|assassinate)|(?:bid|attempt) to (?:kill|assassinate)|(?:tr(?:y|ies|ied) to|fail(?:s|ed)? to) (?:kill|assassinate))\s*(?:on|against|of|targeting|targets)?\s+(?:the\s+)?"
    + _WHO_EN.replace('?P<who>', '?P<who2>') + _POSS + r"(?!\s+(?:aide|guard|driver|son|brother))",
    r"\b(?:gunmen|attackers?|assailants?|bomb(?:er)?|car bomb|roadside bomb|explosive device|blast|explosion|shots|drone(?: strike)?|air ?strike|strike|ambush|rocket|armed men|gunfire|sniper|rpg|grenade|mortar|landmine|attack|shooting)\b(?:\s+(?:open(?:s|ed)?|fire[ds]?|on|at|attack\w*|hits?|target\w*|ambush\w*|strikes?|struck|shoot|shot|against|thrown|\w+ly))*\s+(?:the\s+)?(?:convoy|motorcade|car|vehicle)\s+(?:of|carrying)\s+(?:the\s+)?"
    + _WHO_EN.replace('?P<who>', '?P<who3>'),
    r"\b(?:gunmen|attackers?|assailants?|bomb(?:er)?|car bomb|roadside bomb|explosive device|blast|explosion|shots|drone(?: strike)?|air ?strike|strike|ambush|rocket|armed men|gunfire|sniper|rpg|grenade|mortar|landmine|attack|shooting)\b(?:\s+(?:open(?:s|ed)?|fire[ds]?|on|at|attack\w*|hits?|target\w*|ambush\w*|strikes?|struck|shoot|shot|against|thrown|\w+ly))*\s+(?:the\s+)?"
    + _WHO_EN.replace('?P<who>', '?P<who4>') + r"(?:\s+(?!for|over|on|as|after)[\w'’.-]+){0,2}?(?:'s|’s)?\s+(?:convoy|motorcade|car|vehicle)\b",
    r"(?<![\w'’])" + _WHO_EN.replace('?P<who>', '?P<who7>') + _POSS + _GAP + r"[^,;:]{0,30}?\bas\s+(?:(?:his|her|the)\s+)?(?:convoy|motorcade|car|vehicle)\s+(?:is|was|comes?|came)\s+(?:under (?:fire|attack)|attacked|ambushed|hit|bombed)",
    r"(?<![\w'’])" + _WHO_EN.replace('?P<who>', '?P<who5>') + r"(?:\s+[\w'’.-]+){0,2}?(?:'s|’s)\s+(?:convoy|motorcade|car|vehicle)\s+(?:(?:is|was|comes?|came|has been)\s+)?(?:under (?:fire|attack)|attacked|ambushed|shot at|bombed|targeted|hit by|struck by|fired (?:on|at|upon))")
# An Israeli strike that was aimed at one of the leaders, or that killed one ("eliminates" is Israel's word).
_AIMED = _rx(r"\b(?:air ?strikes?|strikes?|raids?|bomb(?:s|ing)?|missiles?|drones?)\b(?:\s+(?!but|and|after|as|kill)[\w'’-]+){0,5}?\s+(?:targets?|targeted|targeting|aimed at|meant for)\s+(?P<who>ldr[a-z]+)\b" + _POSS,
             r"\b(?:targets?|targeted|bombs?|bombed|strikes?|struck|hits?)\s+(?P<who2>ldr[a-z]+)\b" + _POSS + r"(?:\s+[\w'’-]+){0,3}?\s+(?:in|with|during)\s+(?:an?\s+|the\s+)?(?:[\w'’-]+\s+){0,3}?(?:air ?strikes?|strikes?|raids?|attack|bombing)\b",
             r"\b(?:bomb|car bomb|blast|explosion|device|grenade)\b(?:\s+[\w-]+){0,3}?\s+(?:near|next to|beside|under)\s+(?P<who4>ldr[a-z]+)(?:['’]s)?\s+(?:convoy|motorcade|car|vehicle)\b",
             r"\b(?P<who7>ldr[a-z]+)\s+(?:escapes?|escaped|survives?|survived|unhurt after|unharmed after|safe after)\s+(?:an?\s+)?(?:israeli\s+)?(?:sniper|raid|air ?raid|strike|shots|bomb)\b",
             r"(?<!\w)(?:قناص|مسلح|مسلحون|مسيرة|عبوة|انفجار|كمين|محاولة)\s+(?:\S+\s+)?(?:(?:ي|ت)?ستهدف(?:ون)?|استهدف(?:ت|وا)?)\s+(?P<who5>ldr[a-z]+)",
             r"(?<!\w)إصابة\s+(?P<who6>ldr[a-z]+)\s+بجروح(?:\s+\S+){0,3}?\s+(?:إطلاق|انفجار|هجوم|تفجير|كمين|محاولة)",
             r"(?<!\w)(?:غارة|غارات|ضربة|قصف)(?:\s+\S+){0,3}?\s+(?:(?:ي|ت)?ستهدف|استهدفت?)\s+(?P<who3>ldr[a-z]+)")
_ELIMINATED = _rx(r"\b(?:eliminates?|eliminated|takes? out|took out|slays?|slain)\s+(?P<who>ldr[a-z]+)\b" + _POSS, r"\b(?P<who7>ldr[a-z]+)\s+(?:is |was )?slain (?:in|by)\b", r"\b(?:after|following) (?:the )?(?:assassination|killing|murder) of (?P<who8>ldr[a-z]+)\b(?=\s*(?:$|[,;.]|(?:in|by|near)\b))" + _POSS,
                  r"\b(?P<who2>ldr[a-z]+)\s+(?:is\s+|was\s+|has been\s+)?eliminated(?=\s+(?:in|by)\b|\s*[,.;]|$)",
                  r"(?<!\w)(?P<who5>ldr[a-z]+)\s+(?:\S+\s+){0,2}?(?:بعد|إثر|في)\s+(?:استشهاده|اغتياله|مقتله)(?!\w)", r"(?<!\w)(?:ينعى|تنعى|نعى|نعت)\s+(?:\S+\s+){0,3}?(?P<who9>ldr[a-z]+)\s+(?:إثر|في|بعد)\s+(?:غارة|انفجار|هجوم|تفجير|إطلاق)",
                  r"\b(?:killing|assassination|death) of (?P<who3>ldr[a-z]+)\b(?=.*\b(?:strike|raid|attack|bombing|israel\w*|confirm\w*)\b)" + _POSS,
                  r"\b(?:announces?|announced|confirms?|confirmed|declares?|after)\s+(?:the\s+)?elimination of (?P<who6>ldr[a-z]+)\b" + _POSS,
                  r"\bconfirms?\s+(?:the\s+)?(?:death|killing|assassination|martyrdom) of (?P<who4>ldr[a-z]+)\b" + _POSS)
_ISRAEL_SAYS = _rx(r"\b(?:israel|israeli (?:army|military|pm|prime minister|defen[cs]e minister|minister|officials?|media)|idf|netanyahu|katz)\b[^,;:]{0,25}\b(?:says?|said|announces?|announced|confirms?|confirmed|declares?|believes?|reports?)\b", r"[,:-]\s*(?:israel|idf|israeli \w+)\s+(?:says?|said|announces?|confirms?)\b",
                   r"^\W*(?:israel|idf|israeli army|netanyahu|katz)\s*:", r"(?:إسرائيل|الجيش الإسرائيلي|نتنياهو|كاتس|جيش الاحتلال)\s*(?::|(?:ي|ت)?علن|أعلن\S*|(?:ي|ت)?ؤكد|أكد\S*|(?:ي|ت)قول)|(?:أعلن|أعلنت)\s+(?:إسرائيل|الجيش الإسرائيلي|نتنياهو|كاتس)")
_PLOT_FIRST = _rx(r"\b(?:plots?|plan(?:s|ned)?)\s+to\s+(?:bomb|attack|ambush|blow up|hit)\b")
_PLOT_EN = _rx(r"\b(?:plots?|plotting|plotted|plann(?:ed|ing)|plan|scheme|conspir\w+|cell|network|gang)\b[^.;:]{0,45}?\b(?:to\s+)?(?:assassinat\w+|kill|murder|blow up)\s+(?:of\s+)?(?:the\s+|a\s+|an\s+|top\s+|senior\s+|several\s+|key\s+)*" + _WHO_EN.replace('?P<who>', '?P<who>'),
               r"\bassassination plots?\s+(?:against|targeting|on)\s+(?:the\s+|a\s+)?" + _WHO_EN.replace('?P<who>', '?P<who2>'),
               r"\bassassination of\s+(?:the\s+)?" + _WHO_EN.replace('?P<who>', '?P<who4>') + r"\s+(?:\w+\s+)?(?:averted|foiled|thwarted|prevented|stopped)\b",
               r"\b(?:plann(?:ed|ing)|ordered|plott?(?:ed|ing)?)\s+(?:an?\s+)?hit on\s+(?:the\s+|an?\s+)?" + _WHO_EN.replace('?P<who>', '?P<who5>'),
               r"\bplots?\s+(?:against|targeting)\s+(?:the\s+|a\s+)?(?P<who3>" + _AMB_EN + r"|" + _UN_EN + r")")
_MANY_EN = _rx(r"\b(?:plots?|plotting|plann(?:ed|ing)|cell|network|scheme)\b[^.;:]{0,45}?\b(?:assassinat\w+|kill|murder)\s+(?:of\s+)?(?:\w+\s+){0,2}?(?:officials|ministers|mps|lawmakers|judges|ambassadors|diplomats)\b")

# Arabic
_NAT_AR = r"(?:ال)?(?:أميركي|أمريكي|امريكي|فرنسي|بريطاني|سعودي|إيراني|ايراني|مصري|قطري|كويتي|إماراتي|ألماني|إيطالي|إسباني|روسي|صيني|تركي|أردني|سوري|عراقي|يوناني|قبرصي|كندي|أسترالي|هولندي|بلجيكي|سويسري|ياباني|أوروبي|بابوي|عماني|بحريني|مغربي|تونسي|جزائري|أرمني|برازيلي|أرجنتيني|هندي|باكستاني|فلسطيني|يمني|ليبي|سوداني)(?:ة)?"
_WHO_AR = (r"(?P<who>ldr[a-z]+|رئيس الجمهورية|الرئيس (?:اللبناني|جوزيف عون|جوزاف عون|عون|نبيه بري|بري|نواف سلام|سلام)|جوز(?:ي|ا)ف عون|رئيس (?:مجلس النواب|البرلمان)|نبيه بري|رئيس (?:الحكومة|الوزراء|مجلس الوزراء)|نواف سلام|(?:ال)?وزير(?:ة|ا)?(?: (?:ال)?\S+)?|"
           r"(?:ال)?نائب(?:ة|ا)?(?! (?:العام|رئيس|مدير|قائد))(?: (?:في البرلمان|اللبناني|لبناني))?|قائد الجيش|العماد (?:رودولف )?هيكل|(?:ال)?مدير(?: عام)?(?: العام)? (?:لل|ل|ال)?(?:أمن العام|الأمن العام|أمن الدولة|قوى الأمن الداخلي|مخابرات|المخابرات)(?: في الجيش)?|رئيس (?:شعبة المعلومات|فرع المعلومات)|"
           r"(?:ال)?(?:مدعي|نائب) (?:ال)?عام(?: التمييزي| المالي)?|مفوض الحكومة|رئيس (?:مجلس القضاء الأعلى|المجلس العدلي|المحكمة العسكرية)|المحقق العدلي|قاضي التحقيق(?: الأول| العسكري)?|(?:ال)?رئيس مجلس النواب|القاضي (?:طارق )?(?:ال)?بيطار|"
           r"(?:ال)?سفير(?:ة)? (?!لبنان(?!\w)|(?:ال)?لبناني)(?:" + _NAT_AR + r"(?!\w)|\S+ (?:في|لدى) (?:لبنان|بيروت))|(?:السفير )?ميشال عيسى|"
           r"(?:ال)?منسق(?:ة)? (?:ال)?خاص(?:ة)?(?: للأمم المتحدة| الأممي(?:ة)?)?|(?:جينين )?هينيس[- ]?بلاسخارت|قائد (?:قوات |قوة )?(?:ال)?يونيفيل|القائد العام لليونيفيل)")
_KILLED_AR = _rx(r"(?<!\w)(?:اغتيال|مقتل|استشهاد|قتل)\s+" + _WHO_AR,
                 r"(?<!\w)(?:(?:ي|ت)غتال(?:ون)?|اغتالوا|اغتالت|(?:ي|ت)قتل(?:ون)?|قتلت|قتلوا|(?:تودي|يودي|أودت|أودى|أودوا) بحياة)\s+" + _WHO_AR.replace('?P<who>', '?P<who3>'),
                 r"(?<!\w)وفاة\s+" + _WHO_AR.replace('?P<who>', '?P<who4>') + r"(?:\s+\S+){0,4}?\s+(?:متأثرا|متأثرة) بجروح\S*",
                 r"(?<!\w)" + _WHO_AR.replace('?P<who>', '?P<who5>') + r"(?:\s+\S+){0,4}?\s+مقتول(?:ا|ة)?(?!\w)",
                 r"(?<!\w)(?:اغتيل|قتل|استشهد|قضى)\s+" + _WHO_AR.replace('?P<who>', '?P<who2>'))
_ATTEMPT_AR = _rx(r"(?<!\w)(?:انفجار|عبوة|تفجير|إطلاق (?:ال)?نار)(?:\s+\S+){0,2}?\s+(?:لدى|أثناء|عند|خلال)\s+مرور\s+(?:موكب|سيارة)\s+" + _WHO_AR.replace('?P<who>', '?P<who9>'),
                  r"(?<!\w)" + _WHO_AR.replace('?P<who>', '?P<who5>') + r"(?:\s+\S+){0,4}?\s+(?:(?:ي|ت)نجو|نجا|نجت)\s+(?:بأعجوبة\s+)?من\s+(?:محاولة|انفجار|تفجير|إطلاق|كمين|هجوم|عبوة|غارة|الاغتيال|اغتيال)",
                  r"(?<!\w)" + _WHO_AR.replace('?P<who>', '?P<who6>') + r"(?:\s+\S+){0,3}?\s+(?:(?:ي|ت)تعرض|تعرض(?:ت)?)\s+(?:ل|إلى\s+)(?:محاولة اغتيال|كمين|إطلاق نار|هجوم مسلح|انفجار)",
                  r"(?<!\w)" + _WHO_AR.replace('?P<who>', '?P<who7>') + r"(?:\s+\S+){0,3}?\s+(?:بخير|سالم|سالما)\s+بعد\s+(?:استهداف|انفجار|تفجير|إطلاق|محاولة|هجوم|كمين)",
                  r"(?<!\w)(?:انفجار|عبوة(?: ناسفة)?|تفجير|هجوم(?: مسلح)?|كمين(?: مسلح)?|قذيفة|مسيرة|مسلحون|مجهولون|غارة(?: إسرائيلية)?)\s+(?:(?:ي|ت)?ستهدف(?:ون)?|استهدف(?:ت|وا)?|(?:ي|ت)طلقون (?:ال)?(?:نار|رصاص) على|أطلقوا (?:ال)?(?:نار|رصاص) على|(?:ي|ت)هاجم(?:ون)?)\s+(?:موكب|سيارة)\s+" + _WHO_AR.replace('?P<who>', '?P<who8>'),
                  r"(?<!\w)محاولة\s+(?:فاشلة\s+)?(?:ل)?اغتيال\s+(?:فاشلة\s+)?(?:استهدفت\s+|تستهدف\s+|ل)?" + _WHO_AR,
                  r"(?<!\w)(?:نجاة|نجا|ينجو)\s+" + _WHO_AR.replace('?P<who>', '?P<who2>') + r"(?:\s+\S+){0,4}?\s+من\s+(?:محاولة|انفجار|تفجير|إطلاق|كمين|هجوم|عبوة|غارة)",
                  r"(?<!\w)(?:استهداف|تفجير|إطلاق (?:ال)?نار على|هجوم على|هجوم مسلح على|كمين ل|عبوة (?:ناسفة )?تستهدف|مسلحون يهاجمون|غارة (?:على|تستهدف))\s*(?:موكب|سيارة)\s+" + _WHO_AR.replace('?P<who>', '?P<who3>'),
                  r"(?<!\w)إصابة\s+" + _WHO_AR.replace('?P<who>', '?P<who4>') + r"(?:\s+\S+){0,4}?\s+(?:في|ب)\s*(?:محاولة اغتيال|انفجار|تفجير|إطلاق نار|هجوم|كمين)")
_PLOT_AR = _rx(r"(?:شبكة|خلية)[^،:;.]{0,40}?" + _WHO_AR.replace('?P<who>', '?P<who2>') + r"(?:\s+\S+){0,3}?\s+لاغتياله(?:ا)?(?!\w)",
               r"(?:(?:ال)?تخطيط|(?:ال)?تحضير|خطط(?:ت|وا)?|(?:ي|ت)خطط(?:ون)?|مخطط(?:ا)?|مخططات|خطة|مؤامرة|خلية|شبكة)\s+(?:\S+\s+){0,4}?(?:ل|بال|ال)?(?:اغتيال|تصفية|تفجير موكب|تفجير سيارة)\s+(?:" + _WHO_AR + r"|(?:\S+\s+)?(?:مسؤولين|وزراء|نواب|قضاة|سفراء|شخصيات (?:سياسية|رسمية)))")

# ── What is not this rule ───────────────────────────────────────────────
_HARIRI = _rx(r"\b(?:rafi[kc]|rafiq) (?:al-)?hariri\b|\bhariri(?:'s|’s)? (?:assassination|murder|killing|death|trial|case|tribunal)|\b(?:kamal|kemal) jumblatt?\b|\bbachir gemayel\b|\bpierre gemayel\b|\bren[eé] moua?wad\b|\bchatah\b|\bwissam (?:al-)?hassan\b|\bg[ei]bran tueni\b|\bsamir kassir\b|\bnasrallah\b|\bsafieddine\b"
              r"|\bgeorges? hawi\b|\brashid karam[ei]h?\b|\bdelamare\b|\bmeloy\b|\btribunal\b",
              r"رفيق الحريري|اغتيال الحريري|كمال جنبلاط|بشير الجميل|بيار الجميل|رينيه معوض|محمد شطح|وسام الحسن|جبران تويني|نصر الله(?!\w)|صفي الدين|سمير قصير|جورج حاوي|رشيد كرامي|المحكمة الدولية|المحكمة الخاصة")
_NOT = _rx(r"\b(?:den(?:y|ies|ied)|rumou?rs?|rumou?red|false|fake|hoax|untrue|baseless|unfounded|no truth|debunk\w*|if|would|could|may|might|fears?|feared|warns?|warned|warnings?|threat\w*|vows?|calls? for(?! (?:calm|restraint|unity))|risk|possible|alleged(?:ly)?|unconfirmed|claims?(?! (?:the )?life)|claimed(?! (?:the )?life)|drill|exercise|film|series|novel|book|"
           r"remember\w*|anniversar\w*|years? (?:ago|after|since|on)|last (?:week|month|year)|(?:weeks|months|years) after|commemorat\w*|funeral|buried|burial|mourners|trial|convict\w*|sentenc\w*|probe|inquiry|investigat\w*|court|indict\w*|case|verdict|justice for|who killed|"
           r"former|ex|late|then|retired|would-be)\b|\?",
           r"؟|(?<!\w)(?:ينفي|نفى|نفي|شائعة|شائعات|إشاعة|كاذب|مفبرك|لا صحة|إذا|تحذير|يحذر|حذر|تهديد|تهديدات|مخاوف|هاجس|احتمال|ذكرى|تشييع|جنازة|محاكمة|تحقيق|التحقيق|تحقيقات|قضية|ملف|جريمة|متهم|المتهم|متهمين|حكم|السابق|سابق|سابقا|الراحل|الأسبق|مسلسل|فيلم|بعد مرور)(?!\w)")
_PLOT_NOT = _rx(r"\b(?:den(?:y|ies|ied)|rumou?rs?|false|fake|hoax|untrue|baseless|if|fears?|former|ex|anniversar\w*|years? (?:ago|after|since|on)|trial|sentenc\w*|convict\w*|verdict|tribunal|last year)\b|\?", r"؟|(?<!\w)(?:ينفي|نفى|شائعة|شائعات|لا صحة|إذا|ذكرى|محاكمة|السابق|سابق|الراحل|قضية)(?!\w)")
_CHANCE = _rx(r"\b(?:car|road|traffic|train|plane|helicopter|boat|ski\w*|hunting) (?:crash|accident|collision)\b|\bcrash\b|\baccident\w*\b|\bheart attack\b|\billness\b|\bcancer\b|\bstroke\b|\bnatural causes\b|\bhospital\b|\bheart\b|\bfire at\b|\bdrown\w*\b|\bearthquake\b|\bfall\b|\bvirus\b|\bin (?:his|her) sleep\b",
              r"حادث سير|حادث|حادثة سير|مرض|نوبة قلبية|سكتة|وفاة|توفي|غرق|زلزال")
_TITLES = _rx(r"\binvestigat\w+ (?:judge|magistrate)\b|\b(?:military|supreme|cassation|criminal) court (?=judge|chief|head|president|prosecutor|commissioner)|\bhead of the (?:\w+ ){0,2}court\b", r"قاضي التحقيق|رئيس المحكمة")
_WOUNDS = _rx(r"\bwounds\b|\bshot\b|\bshooting\b|\bbomb\w*|\bassassinat\w*", r"بجروح|إطلاق (?:ال)?(?:نار|رصاص)|مقتول|اغتيال|تفجير")
_FORMER = _rx(r"\b(?:former|ex|late|retired|one-time|then)[- ]*$")
_NOT_LEB_AMB = _rx(r"\b(?:lebanon(?:'s|’s)|lebanese)\s+(?:\w+\s+)?ambassador\b|\bambassador to (?!lebanon|beirut)\w+", r"سفير(?:ة)? لبنان|(?:ال)?سفير(?:ة)? (?:ال)?لبناني")
_LEB = _rx(r"\b(?:leban(?:on|ese)|beirut|sidon|tyre|tripoli|bekaa|beqaa|baalbek|dahiyeh|jounieh|awkar|baabda|naqoura|unifil|unscol|hazmieh|yarz[eé]h?|zahle|dbaye[h]?|harissa|akkar|marjayoun|nabatieh|chouf|aley|metn|keserwan|achrafieh|hamra|jbeil|batroun|hermel|bint jbeil|saida|jal el[ -]dib|sin el[ -]fil|antelias|verdun|ain el[ -]tineh|bkerke|zgh?arta|ehden|bikfaya|rabieh|maarab|amchit|internal security forces|isf|general security)\b|" + _NAMES + r"|\bmichel issa\b|\bhennis", r"لبنان|اللبناني|بيروت|صيدا|طرابلس|البقاع|بعلبك|الضاحية|عوكر|بعبدا|عين التينة|السراي|الحازمية|اليرزة|زحلة|ضبية|حريصا|عكار|مرجعيون|النبطية|الشوف|عاليه|المتن|كسروان|الأشرفية|الحمرا|جونية|جبيل|البترون|الهرمل|بنت جبيل|زغرتا|إهدن|بكفيا|الرابية|معراب|عمشيت|صور(?!\w)|أمن الدولة|قوى الأمن الداخلي|الوكالة الوطنية|الناقورة|يونيفيل|نواف سلام|جوزيف عون|جوزاف عون|نبيه بري|ميشال عيسى|بلاسخارت")
_ELSEWHERE = _rx(r"\b(?:in|near|at|outside)\s+(?:the\s+)?(?:\w+\s+)?" + _ABROAD + r"\b", r"(?:في|قرب)\s+(?:سوريا|دمشق|العراق|بغداد|تونس|ليبيا|تركيا|أنقرة|مصر|القاهرة|الأردن|عمان|إيران|طهران|فرنسا|باريس|اليمن|صنعاء|السودان|الخرطوم|باكستان|قبرص|موسكو|لندن|واشنطن)(?!\w)")
_CLAUSE = re.compile(r"\s*(?:[;|؛]|\s[-–—]\s|\.\s|(?<=\w):\s)\s*")
_ISRAELI_UNIT = _rx(r"\b(?:israel\w*|idf)(?:'s|’s)?\s+(?:(?:army|military|defen[cs]e|foreign|senior|top|prime|air force|navy)\s+){0,2}$")
_AROUND = _rx(r"\b(?:bodyguards?|guards?|aides?|advis[eo]rs?|drivers?|sons?|daughter|brothers?|wife|husband|cousin|nephew|relatives?|family|supporters?|staff|secretary|assistant|colleague|member of (?:the )?\w+ team|soldiers?|people)\s+(?:of|to|for)\s+(?:the\s+|a\s+)?$", r"(?:مرافق|حارس|حراس|سائق|شقيق|نجل|ابن|مستشار|قريب|مناصر)\s*$")
# The state confirms a plot: its own words, or its own act in the outlet's words.
_STATE_ACTS = _rx(r"\b(?:lebanon|lebanese (?:army|authorities|security forces|police|judiciary|government|state|intelligence|officials)|army|isf|general security|state security|internal security forces|army intelligence|(?:isf\s+)?information branch|security forces|police|authorities|judge|prosecutors?|military court|(?:interior|justice|defen[cs]e) ministry)\s+(?:has\s+|have\s+)?"
                  r"(?:foil\w*|thwart\w*|uncover\w*|bust\w*|dismantl\w*|arrest\w*|detain\w*|charg\w*|confirm\w*|announc\w*|reveal\w*|seiz\w*|break\w* up|broke up|says?|said)\b",
                  r"(?:الجيش(?: اللبناني)?|مخابرات الجيش|الأمن العام|أمن الدولة|قوى الأمن(?: الداخلي)?|شعبة المعلومات|القضاء(?: العسكري)?(?: اللبناني)?|لبنان|السلطات اللبنانية|وزير الداخلية|رئيس الحكومة)\s*(?::|(?:ي|ت)?(?:علن|حبط|كشف|وقف|ؤكد|فكك|ضبط)\S*|أعلن\S*|أحبط\S*|كشف\S*|أوقف\S*|أكد\S*|يدعي|ادعى)|(?:أعلن|أحبط|كشف|أوقف|أكد)(?:ت)?\s+(?:الجيش|مخابرات الجيش|الأمن العام|أمن الدولة|قوى الأمن|شعبة المعلومات|القضاء|السلطات)")


def _pick(m):
    return next((v for k, v in m.groupdict().items() if k.startswith('who') and v), '') if m else ''


def _is_ours(who, m, part, head, outlet):
    """The official serves in Lebanon: a Lebanese office, an ambassador posted here, or the UN's top people here."""
    start = m.start() + m.group(0).find(who)
    before = part[:start]
    if _KNOWN.fullmatch(who):
        return not _AROUND.search(before) and not re.search(r"\b(?:[\w-]*in-law|father|mother|sister|uncle|grandson|friend|ally|successor|predecessor|rival|critic|follower|member|commander|official)\s+(?:of|to)\s+$|\b(?:named|called|identified as|namesake(?: of)?)\s+$|(?:يدعى|اسمه|المدعو)\s+$", before, re.I)
    if _FORMER.search(before) or _ISRAELI_UNIT.search(before) or _AROUND.search(before):
        return False
    lebanese_outlet = _ARMS._LEBANESE_OUTLET.search(str(outlet))
    away = _ELSEWHERE.search(head)
    named = _LEB.search(head)
    if re.search(r"ambassador|nuncio|سفير|(?<!un )(?<!nations )\benvoy", who, re.I) and not re.search(r"michel issa|ميشال عيسى", who, re.I):
        # An ambassador "to Lebanon", or the headline places the event in Lebanon.
        if _NOT_LEB_AMB.search(part) or re.search(r"\bisraeli\b", who, re.I):
            return False
        # The place must stand in the same statement: "Italian ambassador killed in Nairobi; Lebanon offers condolences".
        here = _LEB.search(part) or lebanese_outlet and not re.search(r"\b(?:in|near|outside)\s+[A-Z]|(?<!\w)في\s", part)
        return bool(here and not (away and not re.search(r"\b(?:to|in) (?:lebanon|beirut)\b|(?:في|لدى) (?:لبنان|بيروت)", head, re.I)))
    if re.search(_UN_EN + r"|يونيفيل|منسق|بلاسخارت", who, re.I):
        return bool(re.search(r"leban|unscol|unifil|beirut|hennis", who + head, re.I) or named or lebanese_outlet)
    # A Lebanese office. "Iraqi minister", "US president" and "Slovakia's prime minister" are not.
    if re.search(r"(?:\b" + _ADJ + r"|" + _FAR + r")\s+(?:\w+\s+)?$", before, re.I) or re.match(r"[^,;:]{0,6}\s+of\s+" + _ABROAD, part[start + len(who):], re.I):
        return False
    if re.match(r"\s*(?:\S+\s+)?" + _NAT_AR + r"(?!\w)", part[start + len(who):]) or re.search(_NAT_AR + r"$|إسرائيلي", who):
        return False
    return bool(named or (lebanese_outlet and not away))


def read(headline, summary='', year=None, outlet='', when=None):
    """[(thread, who)] for one headline: at most one."""
    head = _tag(re.sub(r'\s+', ' ', _ARMS._clean(headline, rename=False)))
    if not head:
        return []
    this_year = int(year or (when or datetime.now(timezone.utc)).year)
    # "Naim Qassem, who took over from Nasrallah, ..." is about today.
    if _HARIRI.search(re.sub(r"\bnasrallah\b|نصر الله(?!\w)", ' ', head, flags=re.I) if re.search(r"\bldr(?:qassem|hezsg)\b", head) else head) or any(int(y) != this_year for y in re.findall(r'\b(?:19|20)\d\d\b', head)):
        return []
    parts = [p.strip() for p in _CLAUSE.split(head) if p.strip()]
    if not _PLOT_NOT.search(head):
        for part in [head]:
            m = _PLOT_EN.search(part) or _PLOT_AR.search(part)
            many = _MANY_EN.search(part) or (m and not _pick(m))
            if (m and _pick(m) and _is_ours(_pick(m), m, part, head, outlet)) or (many and (_LEB.search(head) or _ARMS._LEBANESE_OUTLET.search(str(outlet))) and not _ELSEWHERE.search(head)):
                renamed = _ARMS._rename_foreign(head)
                speaker = _ARMS._speaker(renamed, 'plot', _ARMS._at('plot', renamed))
                state = (speaker in _ARMS._STATE_VOICE or _STATE_ACTS.search(renamed) and speaker not in ('source', 'israel', 'foreign', 'hizballah', 'lawmaker')) and not re.search(r"\b(?:alleged|suspected (?:plot|plan)|possible|warn\w*|may|might|could)\b|تحذير|يحذر|احتمال", head, re.I)
                return [(PLOT if state else PLOT_CLAIM, _pick(m) if m else 'officials')]
            if m or many:
                return []
    if _NOT.search(_TITLES.sub(' ', head)) or (_CHANCE.search(head) and not _WOUNDS.search(head)):
        return []
    for part in parts:
        for thread, rxs in ((ATTEMPT, (_ATTEMPT_EN, _ATTEMPT_AR)), (KILLED, (_KILLED_EN, _KILLED_AR, _ELIMINATED)), (ATTEMPT, (_AIMED,))):
            for rx in rxs:
                m = rx.search(part)
                if m and _is_ours(_pick(m), m, part, head, outlet):
                    if thread == ATTEMPT and _PLOT_FIRST.search(head):      # "plan to bomb the minister's convoy thwarted"
                        thread = PLOT if _STATE_ACTS.search(head) and not re.search(r"\bsources?\b", head, re.I) else PLOT_CLAIM
                    who = _pick(m)
                    return [(thread, who + ' (Israel says)' if who.startswith('ldr') and _ISRAEL_SAYS.search(head) else who)]
    return []


# ── What the page says ──────────────────────────────────────────────────
_KINDS = (
    (r"ambassador|nuncio|(?<!un )(?<!nations )\benvoy|michel issa|سفير|ميشال عيسى", 'A foreign ambassador in Lebanon'), (r"unifil|يونيفيل", 'The commander of UNIFIL'),
    (r"coordinator|unscol|envoy|hennis|منسق|بلاسخارت", 'The UN Special Coordinator for Lebanon'), (r"prime minister|premier|\bpm\b|salam|الحكومة|الوزراء|سلام", "Lebanon's prime minister"),
    (r"speaker|berri|مجلس النواب|البرلمان|بري", 'The speaker of parliament'), (r"minister|وزير", 'A Lebanese minister'),
    (r"security|isf|intelligence|information branch|judicial police|الأمن|أمن الدولة|مخابرات|المعلومات", 'The head of a Lebanese security service'),
    (r"army|haykal|الجيش|هيكل", "Lebanon's army commander"), (r"president|aoun|الجمهورية|الرئيس|عون", "Lebanon's president"),
    (r"judge|prosecutor|magistrate|justice|judicial|court|council|مدعي|النائب العام|نائب عام|مفوض|القضاء|القاضي|العدلي|المحكمة", 'A senior Lebanese judge'), (r"\bmp\b|lawmaker|parliament|نائب", 'A member of the Lebanese parliament'),
)
_SHORT = {KILLED: '%s was killed', ATTEMPT: '%s survived an attack', PLOT: 'The Lebanese state confirmed a plot to kill %s'}


_HEAD_OF_HEZ = 'Hizballah\u2019s leader'
WATCH = ('Watch what his death sets off: Hizballah\u2019s answer and who takes his place, Iran\u2019s next step, the militias in Iraq and the Houthis in Yemen, '
         'and the talks between Israel and Lebanon.')
WATCH_ATTEMPT = 'Watch Hizballah\u2019s answer, Iran\u2019s next step, and the talks between Israel and Lebanon.'


def _of_hez(i):
    return bool(re.match(r"ldr(?:qassem|hez)", str(i.get('official') or '')))


def _sure(reports):
    """Without the reports that do not say enough. "Hezbollah chief" alone can be a commander, so it needs
    a report that names Qassem or the secretary-general. Israel's word needs one that tells it as a fact."""
    named = any(re.match(r"ldr(?:qassem|hezsg)", str(i.get('official') or '')) for i in reports.values())
    out = {o: i for o, i in reports.items() if named or not str(i.get('official') or '').startswith('ldrhezchief')}
    known = [i for i in out.values() if str(i.get('official') or '').startswith('ldr')]
    return out, bool(known) and len(known) == len(out) and all('(Israel says)' in i['official'] for i in known)


def _title(reports):
    """The office as the page names it: from the reports, the most common one."""
    hez = [i for i in reports.values() if _of_hez(i)]
    if hez and 2 * len(hez) >= len(reports):
        return LEADERS['qassem'][4] if any('ldrqassem' in i['official'] for i in hez) else _HEAD_OF_HEZ
    known = [_KNOWN.match(str(i.get('official') or '')) for i in reports.values()]
    known = [m.group(1) for m in known if m]
    if known:                              # "Joumblatt" alone: another report can say which one
        exact = [k for k in known if k != 'joumblatt'] or known
        return LEADERS[max(sorted(set(exact)), key=exact.count)][4]
    kinds = [next((name for rx, name in _KINDS if re.search(rx, str(i.get('official') or ''), re.I)), 'A senior official') for i in reports.values()]
    return max(sorted(set(kinds)), key=kinds.count) if kinds else 'A senior official'


def _low(name):
    return name[0].lower() + name[1:] if name.startswith(('A ', 'The ', 'Former ')) else name


def _say(thread, who):
    if thread != PLOT and ', ' in who:
        who += ','                         # "Samir Geagea, the leader of the Lebanese Forces party, was killed"
    return _SHORT[thread] % (_low(who) if thread == PLOT else who)


def _lines(level, what, rows):
    """Lebanon's lines on the Israel and Iran wheels while this event counts (spoke_wheel_reader.py). They
    show how far the event reaches. No level in Israel or Iran changes because of them."""
    item = rows[0][1]
    why = {'israel': 'Israel and Hizballah are at war. An attack on Hizballah\u2019s leader puts the talks between Israel and Lebanon at risk, and Hizballah can answer across the border.',
           'iran': 'Iran built Hizballah and arms it. An attack on its leader is an attack on Iran\u2019s closest partner, so Tehran must decide how to answer.'}
    return {hub: {'hub': hub, 'country': 'lebanon', 'spoke': 'lebanon', 'node_class': cls, 'relationship': cls, 'level': level, 'items': len(rows), 'lean': 'pressure', 'track': 'pressure',
                  'plain': what + '.', 'why': why[hub], 'signal_url': item.get('url', ''), 'top_signal': ('Lebanon: "%s" (%s)' % (item.get('title', ''), item.get('outlet_name') or rows[0][0]))[:180],
                  'source': 'lebanon_officials_rule ' + __version__, 'event': 'hizballah_leader'} for hub, cls in (('israel', 'adversary'), ('iran', 'proxy'))}


DOWN = 'The level comes down seven days after the last report that this happened.'


def state(week_ev, l5, now=None):
    """`l5` (from lebanon_war_rules.state) with these events added, in the same fields. L5 for a killing.
    L4 for a failed attempt or a plot that the state confirms: `official_line` says why."""
    week_ev, l5 = week_ev or {}, dict(l5)
    l5.setdefault('official_line', '')
    l5.setdefault('official_note', '')
    l5.setdefault('official_watch', '')
    got = {t: _L5._reports(week_ev, t) for t in LEVELS}
    l5['official_reports'] = {t.split(':')[1]: _L5._rows(_L5._sorted(r), 20) for t, r in got.items() if r}
    for thread in (KILLED, ATTEMPT, PLOT):
        reports, only_israel = _sure(got[thread])
        if not reports:
            continue
        what = _say(thread, _title(reports))
        if thread == KILLED and only_israel:
            l5['official_note'] = l5['official_note'] or 'Israel says that it killed %s. No outlet reports it as a fact yet, so it does not change the level.' % _low(_title(reports))
            continue
        if not _L5._sets(reports, _OWN_LINKS[thread]):
            line = _L5._wait_for_own(reports, what + '.', _OWN_LINKS[thread]) if _L5._confirmed(reports) else _L5._one_says(reports, what + '.')
            l5['official_note'] = l5['official_note'] or line
            continue
        rows = _L5._sorted(reports)
        if thread == KILLED:
            if l5['on']:                       # another event already holds L5: both are named
                l5['reason'] += ' ' + what + '.'
            else:
                l5.update(on=True, level=5, event='official_killed', short=what, reason=what + '.', evidence_grade='corroborated', comes_down=DOWN,
                          outlets=list(dict.fromkeys(str(i.get('outlet_name') or o) for o, i in rows)), reports=_L5._rows(rows))
            if any(_of_hez(i) for i in reports.values()):
                l5['official_watch'], l5['official_lines'] = WATCH, _lines(5, what, rows)
        elif not l5['official_line']:
            names = _L5._two_names(reports)
            l5['official_line'] = '%s. %s report this. That is L4. L5 needs the death of the person who was the target.' % (what, names)
            l5['official_event'] = thread.split(':')[1]
            l5['official_rows'] = _L5._rows(rows)
            l5['level'] = max(int(l5.get('level') or 0), 4)
            if any(_of_hez(i) for i in reports.values()):
                l5['official_watch'], l5['official_lines'] = WATCH_ATTEMPT, _lines(4, what, rows)
    if got[PLOT_CLAIM] and not l5['official_line'] and not l5['official_note'] and not (l5['on'] and l5['event'] == 'official_killed') and any(not _L5._telegram(o, i) for o, i in got[PLOT_CLAIM].items()):
        l5['official_note'] = 'Reports speak of a plot to kill %s. The army, the judiciary or the government has not confirmed it, so it does not change the level.' % _low(_title(got[PLOT_CLAIM])).replace('a senior official', 'senior officials')
    return l5

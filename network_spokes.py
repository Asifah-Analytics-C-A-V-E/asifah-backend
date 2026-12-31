"""
network_spokes.py -- Asifah Analytics -- SHARED MODULE
v1.4.1 -- 31 December 2026 (a headline that only asks a question is quoted last).
v1.4.0 the same day (a site's own name, and a country far away, place a story).
v1.3.0 -- 27 December 2026 (more Arabic wordings of a total; a total that hides a new attack).
v1.2.0 -- 26 December 2026 (totals and leftover weapons no longer light a line).
v1.1.0 the same day: one search of its own for each al-Qaeda line. v1.0.0 the same day.
The same file on the Middle East and Asia backends.

THE EIGHT ARMED-GROUP LINES THAT NOTHING WROTE TO.

  Islamic State   Iraq, Syria, Afghanistan
  al-Qaeda        Yemen, Afghanistan
  Hizballah       Iraq, Syria, Yemen

Writes spoke:<hub>:<country> for spoke_wheel_reader (and so the GPI) from the
articles a tracker has ALREADY fetched. No extra scans.
It never touches a country's own level.

ONE EXCEPTION (v1.1.0): the Yemen and Afghanistan trackers never search for
al-Qaeda, so each al-Qaeda line has ONE free Google News search. It runs inside
the tracker's own scan and is kept for 5 hours, so a restart does not repeat it.
Only the al-Qaeda line reads what it finds. The tracker and the other lines
never see those articles, so they cannot move a country's level.

WHY hub_spokes.py IS NOT USED HERE
  A government either acts or it does not. With an armed group the question is
  WHO acted. "ISIS kills an officer" and "officers kill an ISIS leader" use the
  same words, and only the first is the group's own signal.

WHAT COUNTS
  One headline, or one sentence, must name BOTH the group and the country, and
  the event must not be placed in another country. News is 7 days old at most.
  Undated items never count.
  Named, but never counted (v1.2.0): a running total ("874 arrested in 10
  months"), weapons the group left behind, and an encyclopedia page.
  v1.4.0: the name of the site at the end of a headline ("| Syria TV") does not
  place the story. Nor does the nationality of a suspect ("Syrian arrested over a
  plot in the Netherlands"). A page that only collects links is no outlet.
  v1.3.0: a headline that repeats a big count from a running total is the same
  total. A new attack that shares its headline with a yearly toll still counts.

  Islamic State and al-Qaeda
    attack     the group attacked. Read from headlines only.
    threat     the group threatens, or declares war
    crackdown  raids, arrests and strikes AGAINST the group
    presence   fighters, camps, recruits, prisons, UN counts
  Hizballah (the LEBANESE group; Kataib Hizballah is its own group)
    joint      it fights beside the partner, or clashes with Syrian forces
    backing    the partner speaks or rallies for it
    supply     weapons, money, trainers
    crackdown  arrests, seizures, foiled plots, denials
  A Houthi or Kataib Hizballah act alone stays on the Iran wheel. It is on
  Hizballah's wheel only when the story ties it to Hizballah.

THE LEVEL (level_gate.rule_level, the house rule)
  L1  named, or one outlet
  L2  one thread on 2 outlets, or 5 items from 2 or more outlets
  L3  an attack (or a joint attack) on 2 outlets
  L4  an attack on 3 outlets AND the group's threats on 2
  Crackdowns, presence, backing and supply never pass L2.
  A line is lit only with a headline, its outlet and its link behind it.

The log names each headline that counted, so a lit line can be checked.
Every function fails quietly: a spoke problem must never stop a scan.

COPYRIGHT (c) 2025-2026 Asifah Analytics. All rights reserved.
"""

import json
import re
import xml.etree.ElementTree as ET
from datetime import datetime, timezone, timedelta

import us_spokes as _us
import hub_spokes as _hub

VERSION = '1.4.1'
WINDOW_DAYS = 7
SHOWN = 140
LOG_MAX = 6                    # headlines a line may write to the log in one scan
G = ' GRP '                    # stands in for the group's name while a line is read


def _rx(*parts):
    return re.compile('|'.join(parts), re.I)


# ── The groups ──────────────────────────────────────────────────────────
_KH = _rx(
    # Kataib Hizballah and its Arabic, Persian and Hebrew names: never the Lebanese group.
    r"\bkat[a-z']*[ -]+(?:hezbollah|hizbollah|hizballah|hizbullah|hezballah)\b", r"\b(?:hezbollah|hizballah|hizbullah)[ -]+(?:brigades?|battalions)\b",
    r"\biraq(?:['’]s|i)?[ -]+(?:hezbollah|hizballah|hizbullah)\b(?! (?:and|allies|support))", r"\b(?:hezbollah|hizballah|hizbullah) (?:in|of) iraq\b",
    r"كتائب\s+[\"«]?حزب الله[\"»]?(?:\s+العراق\w*)?", r"حزب الله العراق\w*", r"کتائب\s+حزب‌?\s?الله", r"כתאא?ב חיזבאללה")
_GROUP = {
    'isis': (_rx(
        r"\b(?:so-called |self-styled )?islamic state(?:[ -]khorasan(?: province)?)?(?:\s*\((?:is|isis|isil|iskp|is-?k|isis-?k)\))?(?! of (?:afghanistan|iran|pakistan))(?: group)?\b",
        r"\bisis(?:[ -]?kp?)?\b", r"\bisil(?:-?k)?\b", r"\biskp\b", r"\bis-?kp?\b(?=[ '’,-])(?<!is)", r"\bda['’]?esh(?:-?k)?\b", r"\bdaech\b", r"\bdea[sş]\b", r"\bi[sş][iİ]d\b(?= )",
        r"[ولبك]{0,2}ـ?\s?[\"«“”]*(?:تنظيم\s+)?[\"«“”]*(?:داعش|الدولة الإسلامية)[\"»“”]*", r"خلايا (?:ال)?تنظيم(?: الدولة)?", r"تنظيم الدولة", r"דאעש", r"\bигил\b"),
        # The bare "IS" is a verb everywhere else, so it is read with its capitals.
        re.compile(r"\bIS\b(?=[ -](?:militants?|fighters?|attacks?|cells?|group|claims?|members?|leaders?|jihadists?|gunmen|bomber|suspects?|remnants|insurgents?|affiliate)\b)|\bIS-K(?:P)?\b")),
    'aq': (_rx(
        r"\bal[- ]?q[a']*[ae]+[' ]?i?da(?:[' ]?s)? in the arabian peninsula(?:\s*\(aqap\))?", r"\baqap\b", r"\baqis\b", r"\bal[- ]?qa+['’]?[ei]da\b", r"\bansar al[- ]shari['’]?a\b",
        # The bare Arabic word also means "the base", so it needs a word beside it.
        r"[ولبك]{0,2}ـ?\s?[\"«“”]*تنظيم\s+[\"«“”]*القاعدة[\"»“”]*(?:\s+في\s+(?:شبه\s+)?جزيرة العرب)?", r"القاعدة في (?:شبه\s+)?جزيرة العرب", r"(?:عناصر|مسلحي|مقاتلي|قيادي في|خلية) (?:ال)?القاعدة", r"أنصار الشريعة", r"القاعده", r"אל[- ]קאעידה"),),
    'hizballah': (_rx(
        r"\bhe[sz]bollah(?:['’]s)?\b", r"\bhi[zs]b[aou]llah(?:['’]s)?\b", r"[ولبك]{0,2}ـ?\s?[\"«“”]*حزب الله[\"»“”]*", r"\bnaim qass?em\b", r"نعيم قاسم", r"חיזבאללה", r"\bхезболл\w*"),),
}
# AQAP is al-Qaeda's Yemen branch: its name places it.
_AQAP = _rx(r"\baqap\b", r"in the arabian peninsula", r"جزيرة العرب")
_ELSE_GROUP = {'aq': _rx(r"\bshabaa?b\b", r"\bjnim\b", r"\bnusra\b", r"\bhts\b", r"\b9/11\b", r"\bseptember 11\b", r"\bbin laden\b", r"\bguantanamo\b", r"\bsahel\b", r"\bmali\b", r"الشباب", r"بن لادن")}

# ── The places ──────────────────────────────────────────────────────────
_PLACE = {
    'iraq': _rx(_us.WORDS['iraq'], r"\b(?:kirkuk|diyala|anbar|nineveh|ninewa|mosul|sala[hd]+[ aeiu-]*d+in|hawija|hamrin|makhmo?ur|samarra|ramadi|fallujah|tuz khurmatu)\b", r"كركوك|ديالى|الأنبار|نينوى|الموصل|صلاح الدين|الحويجة|حمرين|سامراء"),
    'syria': _rx(_us.WORDS['syria'], r"\b(?:deir[ -]?(?:ez|al|ezz)?[ -]?zor|raqqa|hasakah?|aleppo|homs|hama|idlib|palmyra|badia|daraa|suwayda|sweida|qamishli|quneitra|qusayr|al-?hol|latakia|tartus|manbij)\b", r"دير الزور|الرقة|الحسكة|حلب|حمص|حماة|إدلب|ادلب|تدمر|البادية|درعا|السويداء|القنيطرة|القصير|الهول|اللاذقية"),
    'yemen': _rx(_us.WORDS['yemen'], r"\b(?:abyan|shabwah?|hadh?ram[ao]w?u?t|mar[i']+b|bayda|mukalla|taiz|mudiyah|lahj)\b", r"أبين|شبوة|حضرموت|مأرب|البيضاء|المكلا|تعز|مودية|لحج"),
    'afghanistan': _rx(_us.WORDS['afghanistan'], r"\b(?:nangarhar|kunar|badakhshan|kunduz|herat|kandahar|jalalabad|paktika|khost|balkh|mazar[ -]i[ -]sharif|baghlan|bamiyan)\b", r"ننگرهار|کنر|کونړ|بدخشان|قندوز|کندز|هرات|قندهار|کندهار|بلخ|بغلان|بامیان"),
}
_NOT_PLACE = {'afghanistan': _rx(r"\b(?:pakistani? taliban|tehree?k[ -]i?e?[ -]?taliban(?: pakistan)?|ttp)\b", r"تحریک طالبان\s*(?:پاکستان)?|طالبان پاکستان")}
# The partner a Hizballah line is about, beyond the country's own name.
_FACTIONS = _rx(r"\biraqi?\b", r"\bbaghdad\b", r"\bnujaba\b", r"\bkata['’]?[ie]b\b", r"\bislamic resistance in iraq\b", r"\bpopular mobili[sz]ation\b", r"\bpmf\b", r"\bhashd\b", r"\bbadr\b", r"العراق|بغداد|النجباء|الحشد|كتائب")

_IN = re.compile(r"(?:\b(?:in|across|inside|near|into)|في|بـ|در|په)\s+(?:\S+\s+){0,2}$", re.I)
_ACROSS = re.compile(r"\b(?:hits?|strikes?|struck|bombs?|targets?|attacks?)\s+(?:\w+\s+){0,3}?pakistan|\bpakistan\w*\b(?=[^.]*\b(?:strikes?|taliban)\b)(?![^.]*\b(?:afghan\w*|kabul)\b)", re.I)
_PERSON = re.compile(r"\b(?:syrian|iraqi|afghan|yemeni)[ -](?:man|men|woman|national|citizen|refugee|asylum|migrant|teen\w*|suspects?|born|american|origin|student|immigrant)s?\b"
                     r"|(?:\b(?:a|the|two|three|four|five|\d+) syrians?\b|^syrians?\b)(?=[^.]{0,40}\b(?:arrested|jailed|charged|detained|sentenced|held|suspected)\b)"
                     r"|(?:اعتقال|توقيف|القبض على|سجن|محاكمة|ترحيل|شاب|رجل|لاجئ|مواطن|طالب|متهم|مشتبه به)\s+(?:\S+\s+)?(?:ال)?(?:سوري|عراقي|يمني|أفغاني)(?:ين|ان|ة)?(?!\w)", re.I)
# A country that no tracker covers can still be where it happened. Read as "in <place>".
_FAR = re.compile(r"\b(?:netherlands|germany|france|belgium|austria|sweden|denmark|norway|spain|italy|switzerland|britain|uk|england|london|paris|berlin|vienna|brussels|amsterdam|canada|australia|india|malaysia|indonesia|"
                  r"europe|kenya|somalia|mali|niger|nigeria|mozambique|congo)\b|هولندا|ألمانيا|فرنسا|بلجيكا|النمسا|السويد|الدنمارك|النرويج|إسبانيا|إيطاليا|سويسرا|بريطانيا|كندا|أستراليا|أوروبا|الصومال|مالي|النيجر|نيجيريا", re.I)

# Google News puts this week's date on this outlet's old English pages. On Dec
# 26 2026 its stories from 2016 to 2018 ("24 Daesh terrorists killed in Syria
# operation", "Afrin operation...") sat in the Syria feed as news of the day.
_REDATED = re.compile(r"\byeni ?[sş]afak\b|\byenisafak\b", re.I)
_OLD = re.compile(
    r"\beuphrates shield\b|\bolive branch\b|\bafrin (?:op|operation|offensive)\b|\b(?:battle|liberation|recapture|fall) (?:of|for) (?:mosul|raqqa|kobani|baghouz|tikrit)\b|\bal-?baghdadi\b|\bcaliphate falls\b"
    r"|\bsinjar\b|\byazidi\w*|\bspeicher\b|\bmass graves?\b|\bgenocide\b|\banniversary\b|\b(?:years?|decades?) (?:after|since|ago|on)\b|\b(?:in|since|from|of) 20(?:0\d|1\d|2[0-4])\b"
    r"|\bdocumentary\b|\bmemoir\b|\bnovel\b|\bmuseum\b|الإيزيدي\w*|مقبرة جماعية|سبايكر|الذكرى", re.I)
_COURT = re.compile(r"\b(?:sentenc\w+|convict\w+|trial|on trial|jailed for|pleads?|pleaded|extradit\w+|court)\b|محاكمة|الحكم على", re.I)

# ── What is happening: Islamic State and al-Qaeda ───────────────────────
_WHO = r"GRP(?:['’]s)?(?:[ -](?:linked|affiliated|inspired|suspected|militants?|fighters?|gunm[ae]n|cells?|terrorists?|insurgents?|jihadists?|members?|affiliates?|branch|group|suicide|bombers?|remnants|snipers?))*"
_STOPPED = re.compile(r"\b(?:foil\w*|thwart\w*|prevent\w*|avert\w*|disrupt\w*|dismantl\w*|arrest\w*|captur\w+|detain(?:s|ed|ing)?\b|bust\w*|plot(?:s|ted|ting)?|planning|planned)\b|إحباط|أحبط\w*|تحبط|تفكيك|اعتقال|القبض|توقيف|ضبط|بازداشت", re.I)
_ATTACK = [re.compile(p, re.I) for p in (
    _WHO + r"\s+(?:\w+\s+){0,2}?(?:kills?|attacks?|ambush(?:es)?|bombs?|storms?|raids?|assassinates?|executes?|beheads?|abducts?|wounds?|targets?|strikes?|detonates?|shoots?|shells?|hits?|claims?|carr(?:y|ies) out|launch(?:es|ed)?|claimed|attacked|ambushed|assassinated|executed|abducted|beheaded|stormed)\b(?! (?:in|by|during|after|as|near|hideouts?|on GRP))",
    _WHO + r"\s+(?:has |have )?(?:killed|wounded)\s+(?!in\b|by\b|during\b|after\b|as\b|near\b|when\b|and\b|,)",
    _WHO + r"\s+(?:suicide |car |roadside |deadly |drone |gun )?(?:attacks?|bombings?|ambush(?:es)?|blasts?|assaults?|explosions?|ied|killings?|assassinations?)\b",
    r"\b(?:attacks?|bombings?|blasts?|explosions?|ambush(?:es)?|shootings?|assaults?|killings?|killed|wounded|assassinat\w+)\b[^.]{0,60}?\b(?:claimed by|blamed on|attributed to|carried out by|by|responsibility)\s+(?:the |suspected |a )*GRP",
    r"\bsuspected GRP\b[^.]{0,30}\b(?:attacks?|kills?|ambush|bomb\w*|gunmen)\b",
    r"GRP\s+(?:يعلن مسؤول\w*|يتبن\w*|تبن\w*|يقتل|يهاجم|يستهدف|يغتال|يفجر|يشن|ينفذ)", r"(?:هجوم\w*|هجمات|كمين|تفجير|اغتيال|عبوة)[^.]{0,40}GRP", r"GRP.{0,16}(?:هجوم\w*|هجمات)", r"GRP[^.]{0,20}(?:مسئولیت|حمله)", r"حمله\S*\s+(?:\S+\s+){0,2}GRP", r"(?:د\s+)?GRP[^.]{0,14}برید")]
_ON_GROUP = re.compile(
    r"\b(?:airstrikes?|air strikes?|strikes?|raids?|operations?|attacks?|offensive|campaign|assault|bombs?|warplanes?)\b[^.]{0,30}?\b(?:on|against|targets?|targeting|hits?|at)\s+(?:\w+\s+){0,3}?GRP"
    r"|\b(?:strikes?|struck|targets?|targeted|bombs?|bombed|kills?|killed|eliminates?|eliminated|neutrali[sz]\w+)\s+(?:\w+\s+){0,4}?GRP|\b(?:anti|counter)[- ]*GRP|\bagainst\s+(?:\w+\s+){0,2}?GRP"
    r"|" + _WHO + r",?\s+(?:\w+\s+){0,3}?(?:killed|arrested|captured|detained|nabbed|eliminated|dead)\b(?! (?:\d|\w+ (?:soldiers|officers|civilians|police)))"
    r"|GRP[^.]{0,60}\bkilled in (?:\w+ ){0,3}?(?:air ?strikes?|strikes?|raids?|operations?)\b"
    r"|(?:مقتل|تصفية|تحييد|غارة|غارات|ضربة|ضربات|قصف|مداهمة|عملية (?:أمنية )?(?:ضد|تستهدف))\s*(?:(?!بهجوم|بكمين|بتفجير|بعبوة|هجوم|هجمات|كمين|تفجير|عبوة|برصاص|يد|في هجوم)\S+\s+){0,4}GRP|کشته شدن (?:\S+\s+){0,3}GRP", re.I)
_TAKES = re.compile(_WHO + r"\s+(?:captures?|captured|seizes?|seized|overruns?|overran|takes? control|took control|takes over)\b(?! (?:in|by|during|after|as|near)\b)", re.I)
# Not this week's act. A running total ("874 arrested in 10 months") adds up old
# events, and a find of weapons the group left behind says nothing about the group
# today. Both are named, and neither one lights a line or adds to its volume.
_TALLY = re.compile(
    r"\bsince (?:the )?(?:start|beginning|january)\b|\b(?:so far )?this year\b|\b\d{2,} attacks\b|\byear in review\b|\bannual (?:report|review|toll)\b|\bend[- ]of[- ]year\b"
    r"|\b(?:in|over|within|during) (?:the )?(?:(?:past|last) )?(?:\d+|two|three|four|five|six|seven|eight|nine|ten|eleven|twelve|several) (?:months|years)\b|\b(?:in|over|during) (?:the )?(?:past|last) (?:month|year)\b"
    r"|(?<!\bearly )(?<!\blate )\b(?:in|during|throughout) 20\d\d\b"
    r"|منذ (?:مطلع|بداية)|خلال (?:شهر|عام|العام|سنة|20\d\d|كانون|تشرين|\d+ (?:أشهر|شهر))|(?:في|خلال) (?:عام )?20\d\d|حصيلة (?:العام|عام|سنوية)"
    r"|(?:في|خلال|منذ|طوال|على مدى|على مدار) (?:نحو |آخر |أكثر من )?(?:\d+|ثلاثة|أربعة|خمسة|ستة|سبعة|ثمانية|تسعة|عشرة|عدة) (?:أشهر|شهرا|شهرًا|شهراً|شهر|سنوات|أعوام)|(?:في|خلال) (?:شهرين|عامين|سنتين)", re.I)
_COUNT = re.compile(r"(?<![\d.,])(\d{3,}|\d{1,3}(?:,\d{3})+)(?![\d.,]*\d)")
# "ISIS bomb kills 6 in Syria, more than 200 dead this year": the first part is one new attack.
_CLAUSE = re.compile(r"[,;:،؛]|\s[-\u2013\u2014|]\s|\.\.+|\u2026")
_SINGLE = re.compile(r"(?<!\d )\b(?:bomb|bombing|attack|ambush|blast|explosion|assault|shooting|suicide bomber|gunmen|hits?|kills?)\b|هجوم|تفجير|كمين|عبوة", re.I)
# "Third attack this year" and "first attack in 10 months" are one new event.
_ONE_EVENT = re.compile(r"\b(?:first|second|third|fourth|fifth|\d+(?:st|nd|rd|th)|latest|another|deadliest|biggest|largest|worst)\b|(?<!\w)(?:أول|ثاني|ثالث|أعنف|أكبر)(?!\w)|الأول|الثاني|الثالث|الأكبر|الأعنف|الأكثر دموية", re.I)
_LEFT_BEHIND = re.compile(
    r"\bleft(?:[- ]over|[- ]behind)?\s+(?:behind\s+)?(?:by|from)\s+(?:the )?GRP|\bleftover\b|\babandoned by (?:the )?GRP|\bGRP[- ]?era\b|\bexplosive remnants\b|\bunexploded\b|\b(?:landmines?|mines?|remnants?) (?:of war|left)\b"
    r"|\bdat(?:es?|ing) (?:back )?to\b[^.]{0,30}GRP|مخلفات", re.I)
_REFERENCE = re.compile(r"\bbritannica\b|\bwikipedia\b|\bhowl\.link\b|\blinktr\.ee\b", re.I)
_DONE = re.compile(r"\bkill(?:s|ed)?\b|\bwound(?:s|ed)?\b|\bdead\b|\bclaim(?:s|ed)\b", re.I)
_DENIED = re.compile(r"\b(?:no evidence|rules? out|ruled out|den(?:y|ies|ied)|hoax|fake|not (?:behind|linked|involved)|no)\b[^.]{0,30}\bGRP|\bfalse flag\b", re.I)
_THREAT = re.compile(
    _WHO + r"\s+(?:\w+\s+){0,2}?(?:threat\w*|warns?|vows?|calls? (?:for|on)|urges?|declares?|pledges?|promises?|incites?)\b(?! (?:remains?|persists?|grows?|level))|GRP\s+(?:يهدد|يتوعد|يدعو|يحرض)|GRP[^.]{0,30}ويتوعد|GRP[^.]{0,14}تهدید", re.I)
_PRESENCE = re.compile(
    r"\b(?:resurg\w+|regroup\w*|rebuild\w*|re-?emerg\w+|comeback|return of|rise|rising|spread\w*|expan\w+|weaken\w*|remains?|threat|recruit\w*|camps?|train(?:s|ed|ing)?|safe haven|sanctuary|foothold|presence|alliance|cooperat\w+|stronghold|estimates?|monitoring team|security council|un report|appoints?|leader(?:ship)?|network|prisons?|prisoners?|detainees?|detention|families|repatriat\w+|escape\w*|financ\w+|warn(?:s|ed|ing)?|sleeper)\b"
    r"|عودة|تصاعد|نشاط|خطر|تحذير\w*|تحذر|معسكر\w*|سجون|سجناء|مخيم|تمویل|تهدید|خطر|حضور|اردوگاه", re.I)

# ── What is happening: Hizballah's own ties ─────────────────────────────
_BACKED = re.compile(r"\b(?:iran|tehran|iranian)[ -]+(?:backed|aligned|supported|allied|linked|funded)\b|\bbacked by (?:iran|tehran)\b|\bGRP[ -]+(?:backed|aligned)\b|المدعوم\w* من (?:إيران|ايران)", re.I)
_JOINT = re.compile(r"\b(?:joint|coordinated|simultaneous|combined)\b[^.]{0,30}\b(?:attacks?|strikes?|operations?|launch\w*|barrage|assault|salvo)\b|\b(?:unity of (?:the )?fronts)\b|\b(?:join|joins|joined|enter|enters|entered)\b[^.]{0,20}\b(?:war|fight|battle|front)\b|(?:عملية|هجوم|هجمات|ضربة) مشترك\w*|وحدة الساحات", re.I)
_CLASH = re.compile(r"\bclash\w*|\bexchanges? (?:of )?(?:gun)?fire\b|\bskirmish\w*|\bGRP (?:\w+ ){0,2}?(?:kills?|killed|attacks?|fires?|shells?|ambush\w*)\b(?! (?:in|by))[^.]{0,30}\bsyrian\b|\bsyrian (?:\w+ ){0,3}killed\b[^.]{0,20}\bby GRP|اشتباك\w*", re.I)
_BACKING = re.compile(
    r"\b(?:support(?:s|ed|ing|ers)?|solidarity|back(?:s|ed|ing)|stands? (?:with|by|beside|behind)|ral(?:ly|lies|lied)|alongside|vows? to|pledg\w+|affirm\w*|in defen[cs]e of|praise[sd]?|salutes?|ready to (?:fight|help|intervene|join)|readiness|mourn(?:s|ed)?|condemn(?:s|ed)? (?:the |israel['’]s )?(?:killing|assassination|strikes?|attacks?)(?: on| against| of)?)\b[^.]{0,40}\bGRP"
    r"|\bGRP\b[^.]{0,60}\b(?:solidarity|thanks|praises?)\b|\b(?:readiness|ready|solidarity)\b[^.]{0,60}\b(?:with|for|to)\b[^.]{0,20}GRP|(?:دعم|تضامن\w*|مساند\w*|نصرة|إلى جانب|يؤيد|تأييد|جاهزية)[^.]{0,30}GRP", re.I)
_SUPPLY = re.compile(
    r"\b(?:smuggl\w+|shipments?|transfer\w*|suppl(?:y|ies|ied|ying)|deliver\w*|sends?|sent|train(?:s|ed|ing|ers?)|advis[eo]rs?|experts?|fund(?:s|ed|ing)?|financ\w+|cash|money|corridors?|weapons? route|rebuild\w*|jihad council)\b"
    r"|تهريب|شحنة|تسليح|تدريب|خبراء|مستشار\w*|تمويل", re.I)
_CRACK = re.compile(
    r"\b(?:arrest\w*|detain\w*|foil\w*|thwart\w*|dismantl\w*|seiz\w+|intercept\w*|bust\w*|captur\w+|plots?|cells?|den(?:y|ies|ied)|accus\w+|expel\w*|ban(?:s|ned)?|disarm\w*|dissol\w+|warn(?:s|ed)?)\b"
    r"|اعتقال|القبض|توقيف|تفكيك|ضبط|إحباط|خلية|ينفي|نفى|يتهم|تتهم", re.I)
_BY_ISRAEL = re.compile(r"\b(?:israeli?|idf)(?:['’]s)?\b[^.]{0,40}\b(?:strikes?|struck|kills?|killed|hits?|bombs?|raids?|targets?|airstrikes?)\b|غارة إسرائيلية|غارات إسرائيلية|קיפה", re.I)

THREADS = {'isis': ('attack', 'threat', 'crackdown', 'presence'), 'aq': ('attack', 'threat', 'crackdown', 'presence'),
           'hizballah': ('joint', 'clash', 'supply', 'backing', 'crackdown')}
KINETIC = ('attack', 'joint', 'clash')
NAMES = {'isis': 'the Islamic State', 'aq': 'al-Qaeda', 'hizballah': 'Hizballah'}

# ── The eight lines ─────────────────────────────────────────────────────
# `why` is shown under the headline: what a lit line means, near and far. It
# must hold at any level. Facts checked 26 December 2026.
LINES = {
    ('isis', 'iraq'): {
        'node_class': 'core_remnant',
        'plain': {'attack': 'The Islamic State is attacking in Iraq again.',
                  'threat': 'The Islamic State is threatening new attacks in Iraq.',
                  'crackdown': 'Iraqi forces are hunting Islamic State cells. This is pressure on the group, not by it.',
                  'presence': 'The Islamic State’s remaining cells in Iraq are in the news.'},
        'why': 'The last US troops left Iraq in September 2026. More attacks would show that Iraq cannot contain the group alone. They would also give cells in Syria a safe rear area.',
    },
    ('isis', 'syria'): {
        'node_class': 'core_remnant',
        'plain': {'attack': 'The Islamic State is attacking in Syria.',
                  'threat': 'The Islamic State is threatening Syria’s new government.',
                  'crackdown': 'Syrian or allied forces are hunting Islamic State cells. This is pressure on the group, not by it.',
                  'presence': 'The Islamic State’s cells, prisons or camps in Syria are in the news.'},
        'why': 'The group declared war on Syria’s new government in 2026. Attacks test whether Damascus can hold the east and its prisons. A breakout would send fighters into Iraq and beyond.',
    },
    ('isis', 'afghanistan'): {
        'node_class': 'province',
        'plain': {'attack': 'The Islamic State’s Afghan branch, ISKP, is attacking in Afghanistan.',
                  'threat': 'The Islamic State’s Afghan branch, ISKP, is threatening new attacks.',
                  'crackdown': 'The Taliban are hunting the Islamic State’s Afghan branch, ISKP. This is pressure on the group, not by it.',
                  'presence': 'The strength of the Islamic State’s Afghan branch, ISKP, is in the news.'},
        'why': 'UN monitors count about 2,000 ISKP fighters. The branch plans attacks far from Afghanistan. Its activity also feeds the quarrel between the Taliban and Pakistan.',
    },
    ('aq', 'yemen'): {
        'node_class': 'affiliate',
        'plain': {'attack': 'Al-Qaeda’s Yemen branch, AQAP, is attacking in Yemen.',
                  'threat': 'Al-Qaeda’s Yemen branch, AQAP, is threatening new attacks.',
                  'crackdown': 'Forces in Yemen, or US drones, are hunting al-Qaeda’s branch there. This is pressure on the group, not by it.',
                  'presence': 'The strength of al-Qaeda’s Yemen branch, AQAP, is in the news.'},
        'why': 'AQAP gains ground when Yemen’s other forces fight each other. It holds out in the south, near the Gulf of Aden, and it has tried to attack aircraft and cities abroad.',
        'search': '(AQAP OR "al-Qaeda") Yemen when:7d',
    },
    ('aq', 'afghanistan'): {
        'node_class': 'sanctuary',
        'plain': {'attack': 'Al-Qaeda is attacking in Afghanistan.',
                  'threat': 'Al-Qaeda is making threats from Afghanistan.',
                  'crackdown': 'Al-Qaeda members in Afghanistan are being hunted. This is pressure on the group, not by it.',
                  'presence': 'Al-Qaeda’s safe haven under the Taliban is in the news.'},
        'why': 'UN monitors say that al-Qaeda members live and train under Taliban protection. They are few. The risk is that branches elsewhere can use Afghanistan to train and plan.',
        'search': '"al-Qaeda" (Afghanistan OR Taliban) when:7d',
    },
    ('hizballah', 'iraq'): {
        'node_class': 'sister_network',
        'plain': {'joint': 'Hizballah and Iraqi factions are acting together.',
                  'supply': 'Weapons, money or trainers between Hizballah and Iraqi factions are in the news.',
                  'backing': 'Iraqi factions are backing Hizballah in public.',
                  'crackdown': 'Hizballah’s links in Iraq are under pressure.'},
        'why': 'Iran backs both sides of this line. When Iraqi factions act for Hizballah, a crisis in Lebanon can reach Iraq and the US sites there. Kataib Hizballah’s own acts are on Iran’s wheel.',
    },
    ('hizballah', 'syria'): {
        'node_class': 'ruptured',
        'plain': {'clash': 'Hizballah and Syrian forces are clashing.',
                  'joint': 'Hizballah is part of fighting in Syria.',
                  'supply': 'Hizballah’s weapons and supply links to Syria are in the news.',
                  'backing': 'Support for Hizballah inside Syria is in the news.',
                  'crackdown': 'Syria and Hizballah are at odds, with arrests, seizures or denials in the news.'},
        'why': 'Syria was Hizballah’s supply road from Iran until Assad fell in 2024. If the road stays shut, Hizballah cannot easily rearm. If it opens, Israel is likely to strike in Syria.',
    },
    ('hizballah', 'yemen'): {
        'node_class': 'sister_network',
        'plain': {'joint': 'Hizballah and the Houthis are acting together.',
                  'supply': 'Weapons, money or trainers between Hizballah and the Houthis are in the news.',
                  'backing': 'The Houthis are backing Hizballah in public.',
                  'crackdown': 'Hizballah’s links in Yemen are under pressure.'},
        'why': 'Hizballah helped train the Houthis, and Iran backs both. If the Houthis act for Hizballah, a crisis in Lebanon can reach Red Sea shipping. The Houthis’ own attacks are on Iran’s wheel.',
    },
}


# ── Reading ─────────────────────────────────────────────────────────────
def _mark(hub, text):
    """The text with the group's name replaced by GRP, or '' when it is not named."""
    t = ' '.join(str(text or '').split())
    if hub == 'hizballah':
        t = _KH.sub(' kataib ', t)
    n = 0
    for rx in _GROUP[hub]:
        t, k = rx.subn(G, t)
        n += k
    if not n:
        return ''
    t = re.sub(r"\s+", ' ', t)
    return re.sub(r"(?:GRP[\s\"«»“”']*){2,}", G, t)


def _placed_here(hub, country, raw, marked):
    """True when the line names this country and does not put the event in another."""
    text = _us._placed(marked)
    if country in _NOT_PLACE:
        text = _NOT_PLACE[country].sub(' ', text)
    text = _PERSON.sub(' ', text)
    if country == 'afghanistan' and _ACROSS.search(text):
        return False                   # the Taliban hitting a site in Pakistan is Pakistan's event
    here = _FACTIONS if (hub, country) == ('hizballah', 'iraq') else _PLACE[country]
    if not here.search(text):
        return hub == 'aq' and country == 'yemen' and bool(_AQAP.search(raw))
    if hub == 'hizballah':
        return True                    # a tie between two places: Lebanon is often named too
    # Where it happened is the first "in <place>": "attack in Syria raises fears in Iraq" is Syria's.
    where = lambda rx: min([m.start() for m in rx.finditer(text) if _IN.search(text[max(0, m.start() - 30):m.start()])], default=10 ** 6)
    return where(here) <= min([where(rx) for k, rx in _hub._COUNTRY.items() if k not in (country, 'us')] + [where(_FAR)])


def _group_threads(t):
    if _COURT.search(t):
        return set()
    if _TAKES.search(t):
        return {'attack'}
    if _STOPPED.search(t):
        return {'crackdown'}
    if any(rx.search(t) for rx in _ATTACK) and not re.search(r"\b(?:anti|counter)[- ]*GRP|\b(?:on|against|targets?|targeting)\s+(?:\w+\s+){0,3}?GRP|(?:مقتل|تصفية|تحييد|غارة|غارات|ضربة|قصف)\s*(?:(?!بهجوم|بكمين|بتفجير|بعبوة|هجوم|هجمات|كمين|تفجير|عبوة|برصاص|يد)\S+\s+){0,3}GRP", t, re.I):
        if _us._MAYBE.search(t) and not _DONE.search(t) or _DENIED.search(t):
            return {'presence'}        # feared, possible or denied: it did not happen
        return {'attack', 'threat'} if _THREAT.search(t) else {'attack'}
    if _THREAT.search(t):
        return {'threat'}
    if _ON_GROUP.search(t):
        return {'crackdown'}
    return {'presence'} if _PRESENCE.search(t) else set()


def _hz_threads(country, t):
    t = _BACKED.sub(' ', t)
    if country == 'iraq' and not (_BACKING.search(t) or re.search(r"\bleban\w*|\bbeirut\b|لبنان|بيروت|\bqass?em\b", t, re.I)):
        return set()                   # in Iraq the bare name often means Kataib Hizballah
    out = set()
    if country == 'syria' and _CLASH.search(t) and not _BY_ISRAEL.search(t):
        out.add('clash')
    if _JOINT.search(t):
        out.add('backing' if _us._MAYBE.search(t) or re.search(r"\bready|readiness|vow|pledg|threat", t, re.I) else 'joint')
    if _BACKING.search(t):
        out.add('backing')
    if _CRACK.search(t) and country != 'yemen':
        out.add('crackdown')
    elif _SUPPLY.search(t):
        out.add('supply')
    if country == 'syria':
        out.discard('backing') if out - {'backing'} else None
    return out


def _background(marked):
    """True for a running total, or for weapons the group left behind."""
    return bool(_LEFT_BEHIND.search(marked) or _TALLY.search(marked) and not _ONE_EVENT.search(marked))


def _new_attack(hub, country, text, marked):
    """An attack that shares its headline with a running total, or an empty set."""
    if hub == 'hizballah' or _LEFT_BEHIND.search(marked):
        return set()
    for part in _CLAUSE.split(text):
        m = _mark(hub, part)
        if not m or _background(m) or _counts(part) or not _SINGLE.search(m) or not _placed_here(hub, country, part, m):
            continue
        if 'attack' in _group_threads(m):
            return {'attack'}
    return set()


def _counts(text):
    """The big counts in a text (100 and up), without the years."""
    found = {int(x.replace(',', '')) for x in _COUNT.findall(str(text or ''))}
    return {n for n in found if n >= 100 and not 1900 <= n <= 2100}


def _totals(hub, items):
    """The counts that this week's running totals carry. Another headline with one is the same total."""
    out = set()
    for it in items or []:
        if isinstance(it, dict):
            title = _us._split_title(it)[0]
            marked = _mark(hub, title)
            if marked and _TALLY.search(marked) and not _ONE_EVENT.search(marked):
                out |= _counts(title)
    return out


def threads_in(hub, country, text):
    """The threads in one headline or sentence. Empty when it does not count."""
    marked = _mark(hub, text)
    if not marked or not _placed_here(hub, country, text, marked) or _OLD.search(marked) or _hub._NOT_NEWS.search(marked):
        return None
    if hub in _ELSE_GROUP and _ELSE_GROUP[hub].search(marked):
        return None
    if _background(marked):
        return _new_attack(hub, country, text, marked)
    return _hz_threads(country, marked) if hub == 'hizballah' else _group_threads(marked)


def _no_site(title, outlet):
    """The headline without the name of its site at the end: "... | Syria TV"."""
    head, bar, tail = title.rpartition(' | ')
    if bar and len(head) >= 20 and (tail.strip().lower() == str(outlet or '').strip().lower() or len(tail.split()) <= 4):
        return head.strip()
    return title


def _outlet_key(name):
    n = re.sub(r"\.(?:com|net|org|co|tv|info|news)\b.*$", '', str(name or '').lower())
    return re.sub(r"\b(?:the|news|english|agency|online)\b|[\W_]+", '', n) or 'unnamed'


def read(hub, country, items, now=None):
    now = now or datetime.now(timezone.utc)
    out = {'read': 0, 'named_both': 0, 'on_topic': 0, 'undated': 0, 'old': 0, 'redated': 0,
           'outlets': {t: set() for t in THREADS[hub]}, 'all_outlets': set(), 'items': []}
    seen, totals = set(), _totals(hub, items)
    for it in items or []:
        if not isinstance(it, dict):
            continue
        out['read'] += 1
        title, outlet = _us._split_title(it)
        title = _no_site(title, outlet)
        key = re.sub(r'\W+', '', title.lower())[:80]
        if not key or key in seen:
            continue
        seen.add(key)
        body = ' '.join(_us._s(it.get(k)) for k in ('description', 'summary', 'content', 'text') if it.get(k))
        if _REDATED.search(outlet or '') or 'yenisafak' in _us._s(it.get('url')).lower():
            out['redated'] += 1
            continue
        if _REFERENCE.search(outlet or '') or _REFERENCE.search(title):
            continue                   # an encyclopedia page is not news, whatever its date
        head = threads_in(hub, country, title) if len(title) <= SHOWN else None
        if len(title) > SHOWN:
            # A Telegram post arrives as one long title: quote the sentence that counts.
            for x in _us._sentences(title):
                got = threads_in(hub, country, _us._cut(x, SHOWN))
                if got is not None and (head is None or (got and not head)):
                    title, head = _us._cut(x, SHOWN), got
        said = [threads_in(hub, country, s) for s in _us._sentences(body)[:6]]
        said = [s for s in said if s is not None]
        if head and 'attack' not in head and _counts(title) & totals:
            head = set()               # the same total, in a headline that does not give the period
        if head is not None and (_background(_mark(hub, title)) or _counts(title) & totals):
            said = []                  # the text under such a headline only spells out the old count
        if head is None and not said:
            continue
        when = _us._when(it)
        if when is None:
            out['undated'] += 1
            continue
        if when < now - timedelta(days=WINDOW_DAYS):
            out['old'] += 1
            continue
        out['named_both'] += 1
        threads = set(head or ())
        for s in said:                 # background sentences recall old attacks, so an act needs a headline
            threads |= s - set(KINETIC)
        if threads:
            out['on_topic'] += 1
            out['all_outlets'].add(_outlet_key(outlet))
        for t in threads:
            out['outlets'][t].add(_outlet_key(outlet))
        out['items'].append({'title': title, 'outlet': outlet, 'url': _us._safe_url(it.get('url') or it.get('link')),
                             'when': when, 'threads': threads, 'head': set(head or ())})
    return out


def _grade(hub, ev):
    n, live = ev['on_topic'], [t for t in THREADS[hub] if len(ev['outlets'][t]) >= 2]
    hit = set().union(*[ev['outlets'][t] for t in KINETIC if t in ev['outlets']])
    gate = (['kinetic'] if len(hit) >= 2 else []) + (['threat'] if 'threat' in live else [])
    if hub == 'hizballah' and gate and 'supply' in live:
        gate.append('supply')
    try:
        import level_gate
        level, basis = level_gate.rule_level(n, gate, len(hit), cap=4, volume_for_l2=5)
    except Exception:
        level, basis = (3 if len(hit) >= 2 else 2 if n >= 5 else 1 if n else 0), 'level_gate not available'
    if level == 2 and len(ev['all_outlets']) < 2:
        level, basis = 1, '%d items from one outlet' % n
    if level < 2 and live:
        level, basis = 2, 'a live thread on 2+ outlets: %s' % ', '.join(live)
    if not n:
        basis = 'named together, no act reported' if ev['named_both'] else 'no item named both this week'
    return level, basis, live


_ASKS = '?'                    # "Does Hezbollah have chemical weapons? ..." reports less than a plain headline


def _best(hub, ev, level, live):
    """The headline to show, and the thread it stands for. An L3 line must quote an act."""
    order = [t for t in THREADS[hub] if (t in live or not live)]
    if level >= 3:
        order = [t for t in THREADS[hub] if t in KINETIC]
    for strict in (True, False):
        for t in (order if strict else THREADS[hub]):
            pool = [i for i in ev['items'] if t in i['head'] and (i['outlet'] and i['url'] or level < 2)]
            if pool:
                return min(pool, key=lambda i: (0 if _us._english(i['title']) else 1, _ASKS in i['title'], -i['when'].timestamp())), t
        if level >= 3:
            break
    return None, ''


def _lean(hub, country, thread):
    if hub != 'hizballah':
        return 'pressure' if thread in ('attack', 'threat') else ''
    return 'pressure' if thread in ('clash', 'crackdown') else 'support'


def build(hub, country, items, now=None, source='', search_failed=False):
    """One line, from a tracker's articles. Pure, no I/O."""
    now = now or datetime.now(timezone.utc)
    cfg = LINES[(hub, country)]
    ev = read(hub, country, items, now)
    level, basis, live = _grade(hub, ev)
    top, thread = _best(hub, ev, level, live)
    if level >= 3 and not top:
        level, basis = 2, basis + '; held at L2 because no headline shows the act with its outlet and link'
        top, thread = _best(hub, ev, level, live)
    if level >= 2 and not top:
        level, basis = 1, basis + '; held at L1 because no headline names both with an outlet and a link'
        top, thread = _best(hub, ev, level, live)
    name, group = _us._name(country), NAMES[hub]
    label = name[:1].upper() + name[1:]
    if top:
        signal = '%s: "%s"%s' % (label, _us._cut(top['title'], SHOWN), (' (%s)' % top['outlet']) if top['outlet'] else '')
        conf = 'corroborated' if thread in live else 'reported'
    elif ev['named_both']:
        signal, conf = '%s: %s is named this week, with no act reported.' % (label, group[:1].upper() + group[1:]), 'reported'
    elif ev['read']:
        signal = 'No reporting this week named both %s and %s.' % (group, name)
        signal, conf = signal + (' The search for %s did not answer, so this line hears less than usual.' % group if search_failed else ''), 'no_evidence'
    else:
        signal, conf = 'The tracker read no articles this cycle: unread, not calm.', 'no_evidence'
    rows = sorted([i for i in ev['items'] if i['head'] and i['url']], key=lambda i: (i is not top, thread not in i['head'], -i['when'].timestamp()))
    return {
        'ts': now.isoformat(), 'hub': hub, 'country': country, 'spoke': country, 'level': level, 'basis': basis,
        'node_class': cfg['node_class'], 'relationship': cfg['node_class'],
        'lean': _lean(hub, country, thread) if level >= 2 else '', 'track': '',
        'plain': cfg['plain'].get(thread, '') if level >= 2 else '',
        'top_signal': _us._cut(signal, 220), 'signal_url': top['url'] if top and level >= 1 else '',
        'why': _us._cut(cfg['why'], 240), 'items': ev['on_topic'], 'live_threads': live,
        'thread_outlets': {k: len(v) for k, v in ev['outlets'].items() if v},
        'evidence': [{'title': _us._cut(i['title'], 200), 'outlet': i['outlet'], 'url': i['url'], 'published': i['when'].isoformat()} for i in rows[:3]],
        'trajectory': {'direction': 'holding', 'level': level, 'confidence': conf},
        'read': {k: ev[k] for k in ('read', 'named_both', 'on_topic', 'undated', 'old', 'redated')},
        'source': source or 'network_spokes', 'builder': 'network_spokes ' + VERSION,
        # Every item that counted, for the log only: run() takes it off before the line is saved.
        'counted': [(i['title'], i['outlet'], sorted(i['threads']), 'headline' if i['head'] else 'text') for i in ev['items'] if i['threads']],
    }


# ── The one search each al-Qaeda line has ────────────────────────────────
SEARCH_KEEP = 5 * 3600         # shorter than the trackers' scan interval
SEARCH_MAX = 40


def _search(hub, country):
    """This line's own articles, or None when the search did not answer. The
    answer is kept, so two servers or a restart do not ask Google again."""
    query = LINES[(hub, country)].get('search')
    if not query:
        return []
    key = 'network_spokes:search:%s:%s' % (hub, country)
    try:
        kept = _us._cmd(['GET', key])
        kept = json.loads(kept) if isinstance(kept, str) else None
        if isinstance(kept, dict) and kept.get('query') == query and isinstance(kept.get('items'), list):
            return kept['items']
    except Exception:
        pass
    try:
        import requests
        resp = requests.get('https://news.google.com/rss/search', timeout=10, headers={'User-Agent': 'Mozilla/5.0'},
                            params={'q': query, 'hl': 'en-US', 'gl': 'US', 'ceid': 'US:en'})
        if resp.status_code != 200:
            print('[Network spokes] %s:%s search refused (HTTP %s)' % (hub, country, resp.status_code))
            return None
        found = [{'title': i.findtext('title', ''), 'url': i.findtext('link', ''), 'published': i.findtext('pubDate', ''),
                  'source': i.findtext('source', '') or '', 'description': ''} for i in ET.fromstring(resp.content).findall('.//item')[:SEARCH_MAX]]
    except Exception as e:
        print('[Network spokes] %s:%s search failed: %s' % (hub, country, str(e)[:100]))
        return None
    print('[Network spokes] %s:%s search read %d headlines' % (hub, country, len(found)))
    try:
        _us._cmd(['SET', key, json.dumps({'query': query, 'items': found}), 'EX', SEARCH_KEEP])
    except Exception:
        pass
    return found


def run(country, articles):
    """Build and save every line this module holds for a country. Never raises."""
    out = {}
    for hub, c in LINES:
        if c != country:
            continue
        try:
            own = _search(hub, c)
            # A new list: the tracker's own articles stay as they were.
            p = build(hub, c, list(articles or []) + (own or []), search_failed=own is None)
            counted = p.pop('counted', [])
            _hub.save(p)
            out[hub] = p
            for title, outlet, threads, where in counted[:LOG_MAX]:
                print('[Network spokes] %s:%s counted (%s, %s): "%s" (%s)' % (hub, c, '+'.join(threads), where, _us._cut(title, SHOWN), outlet or 'no outlet'))
        except Exception as e:
            print('[Network spokes] %s:%s skipped: %s' % (hub, c, str(e)[:120]))
    return out

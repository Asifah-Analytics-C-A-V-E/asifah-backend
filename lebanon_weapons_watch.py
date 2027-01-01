"""
lebanon_weapons_watch.py -- hidden explosives inside Lebanon: what is known, who says it, why it matters.
v1.0.0 (Dec 28 2026)

WHY
On Dec 28 2026 three blasts shook a building in Hay Madi, in Beirut's southern suburbs.
Israel said that it did not strike. Hizballah said that a factory burned. Other reports
spoke of stored weapons, and of army engineers kept from the site. The rhetoric page had
no line for this: it knew strikes, attacks, clashes and protests.

WHAT IT READS (headlines only, English and Arabic)
  site    an explosion that is not explained, at a suspected weapons store, or the state
          kept away from a site that it wants to inspect
  found   the state finds or seizes explosives, or a rigged vehicle
  plot    a plot to kill Lebanese officials, reported or foiled

WHAT DOES NOT COUNT
  - An accident that is only an accident: gas, fuel, a generator, fireworks, a factory fire.
    A blast needs two news outlets that report weapons, a car bomb, sabotage, a blocked
    inspection, or a dispute about a strike.
  - An Israeli strike that two outlets report and nobody denies. The level rules read those.
  - Old stories: the 2020 port blast, Hariri, tribunals, anniversaries, years gone by.
  - Court news about an earlier case (the Dahr al-Baidar truck of October 2026).
  - Explosives that Israeli forces find, bombs left from the war, controlled explosions.
  - Blocked roads, the airport and UN patrols: other rules read those.
  - Threats, questions ("Was it a car bomb?"), opinion.

WHAT THE PAGE SAYS
  Two newsrooms, one of them not on Telegram, must report the event. One report must have
  the outlet's own link and date, because Google can give an old story a new date.
  Every claim names who makes it, with its reports, under one of three labels:
    confirmed      a state body says it, or it is the event itself on two newsrooms
    claimed        a named side, or a source that the outlet cites, says it
    not confirmed  an outlet carries it, and the headline names no source
  A claim that only Telegram channels carry stays off. A claim from one newsroom needs the
  outlet's own link and date.

IT SETS NO LEVEL. Its reports are kept apart from the evidence for the level.

read(...), keep(...) and state(...) use no network and no storage.
"""
import re
from datetime import datetime, timedelta, timezone

import lebanon_l5_rule as _L5
import strike_place as _PLACE

__version__ = '1.3.1'      # Jan 1 2027: a bomb in a man's hand at a clash, and explosions in Iran, do not join either | Jan 1 2027: an Israeli drone that blows up, a grenade, and a blast in another town do not join the event in Beirut | Dec 31 2026: court news of the 2020 port blast, Israeli demolitions in the south and "danger of explosion" as a figure of speech are not this event | the start of an event is remembered, and each side's claims stay on the card

DAYS = 7
STORE_KEY = 'rhetoric:lebanon:weapons_watch:week'
MOST_KEPT = 240


def _rx(*p):
    return re.compile('|'.join(p), re.I)


# ── Where ───────────────────────────────────────────────────────────────
_AREAS = (
    ("Beirut's southern suburbs", _rx(r"\b(?:southern suburbs?|south beirut|southern beirut|beirut(?:'s|’s)? (?:southern )?suburbs?|suburbs? of beirut|beirut'?s? south|dah?i(?:ye|ya|e)h?|haret hreik|hay m(?:aa?di|oawad)|laylaki|lailaki|hadath|galerie semaan|bir al-?abed|ghobeiry|choueifat|rouwais)\b",
                                      r"الضاحية|حي ماضي|حي معوض|حارة حريك|الليلكي|الحدث\b|بئر العبد|الغبيري|الشويفات|الرويس", r"banlieue[ -]sud")),
    ('Beirut', _rx(r"\bbeirut\b|\bbeyrouth\b|بيروت")),
    ('south Lebanon', _rx(r"\b(?:south(?:ern)? lebanon|sud[ -]liban|tyre|sidon|saida|nabatieh|marjayoun|bint jbeil|khiam|jezzine|ain qana|litani|burj (?:al|el)-?shemali|(?:sh|ch)ou?kin|may?fadoun|naqoura|aitaroun|aita al-shaab|hasbaya|shebaa|kfar ?kila|qana|houla|maroun al-ras|yaroun|tebnine|nabatiyeh|kfar ?tebnit|zawtar)\b",
                          r"جنوب لبنان|الجنوب|صيدا|النبطية|(?<!\w)صور(?!\w)|عين قانا|البرج الشمالي|برج الشمالي|مرجعيون|جزين|شوكين|ميفدون|الناقورة|عيترون|عيتا الشعب|حاصبيا|شبعا|كفركلا|بنت جبيل|الخيام|مارون الراس|يارون|تبنين|كفرتبنيت|زوطر")),
    ('the Bekaa', _rx(r"\b(?:beqaa|bekaa|bekka|baalbek|hermel|zahle|dahr (?:al|el)-?baidar|qasr|arsal|chtaura)\b", r"البقاع|بعلبك|الهرمل|زحلة|ضهر البيدر|ظهر البيدر|عرسال|شتورا")),
    ('north Lebanon', _rx(r"\b(?:north(?:ern)? lebanon|tripoli|akkar|zgharta|koura)\b", r"شمال لبنان|طرابلس|عكار|زغرتا")),
    ('Mount Lebanon', _rx(r"\b(?:mount lebanon|aley|chouf|jounieh|metn|keserwan|jbeil)\b", r"جبل لبنان|عاليه|الشوف|جونية|المتن|كسروان|جبيل")),
)
_LEBANON = _rx(r"\b(?:lebanon|lebanese|liban|libanais\w*|hezbollah|hizballah|hizbullah)\b|لبنان|اللبناني|حزب الله|الحزب(?!\w)|فوج الهندسة|نواف سلام|جوزيف عون|(?<!\w)بري(?!\w)")
_LEBANESE_OUTLET = _rx(r"naharnet|lbc|\bmtv\b|l['’]?orient|nna\b|an-?nahar|al-?modon|lebanon ?24|imlebanon|al-?jadeed|kataeb|al-?akhbar|al-?manar|the961|beirut ?24|lebanon debate|elnashra|sawt beirut|janoubia",
                       r"النهار|المدن|لبنان|الجديد|الكتائب|الأخبار|المنار|النشرة|بيروت|جنوبية")
_AWAY = _rx(r"\b(?:syrian?|damascus|homs|aleppo|idlib|daraa|iraqi?|baghdad|gaza|yemen|sanaa|tehran|isfahan|pakistan|libyan?|kuwaiti?|bahrain|cyprus|argentin\w+|"
            r"west bank|golan|haifa|tel aviv|northern israel|galilee|egypt|cairo|algeria|tunisia|morocco|sudan)\b|سوريا|دمشق|حمص|حلب|العراق|بغداد|غزة|اليمن|طهران|باكستان|ليبيا|الكويت|(?<![ء-ي])(?:في |ب)?مصر(?![ء-ي])|القاهرة|الجزائر|(?<![ء-ي])تونس|المغرب|السودان")


def _area(head):
    return next((name for name, rx in _AREAS if rx.search(head)), '')


# On Jan 1 2027 the card listed "an Israeli suicide drone exploded on the Choukine to Mayfadoun road" as
# a report of the blasts in Beirut's suburbs. No rule knew those two towns, and a report with no known
# place joins the main event. A headline that speaks of a town or of a road between towns has a place.
_TOWN = _rx(r"\b(?:town|village)s?\b|\b(?:road|highway) (?:between|from|near|linking)\b|\b\w+[-–]\w+ road\b", r"(?<!\w)[وفبل]{0,2}(?:بلدة|بلدات|قرية|قرى|قضاء)(?!\w)|طريق\s+(?:عام\s+)?[ء-ي]+\s*[-–]\s*[ء-ي]+|طريق عام")
# The drone is the weapon. This is an Israeli attack, and the level rules read it.
_ISRAEL_DRONE = _rx(r"\b(?:israeli|idf)\s+(?:[\w-]+\s+){0,3}?(?:drones?|quadcopters?|uavs?)\b[^,;:]{0,25}\b(?:explod\w*|detonat\w*|blew up|blows up)\b|\b(?:explosion|detonation|blast) of (?:an? |the )?israeli (?:[\w-]+\s+){0,2}(?:drone|quadcopter|uav)\b",
                    r"(?:انفجار|انفجرت|انفجر|تنفجر|سقوط وانفجار)\s+(?:\S+\s+){0,2}?(?:ال)?(?:درون|مسير(?:ة|ات)|محلق(?:ة|ات)|طائرة)\s+(?:\S+\s+){0,2}?(?:(?:ال)?[إا]سرائيلي\S*|معادي\S*|للعدو|للاحتلال)|(?<!\w)(?:ال)?(?:درون|مسير(?:ة|ات)|محلق(?:ة|ات))\s+(?:\S+\s+){0,2}?(?:(?:ال)?[إا]سرائيلي\S*|معادي\S*|للعدو|للاحتلال)\s+(?:\S+\s+){0,2}?(?:انفجر\S*|تنفجر)")
# A grenade that someone throws, or that goes off in a street, a flat or a protest, is its own event.
# Grenades that were stored, found, seized or named as the cause are news of the blast itself.
_GRENADE = _rx(r"\b(?:hurl\w*|throw(?:s|n|ing)?|threw|toss\w*|lobb\w*|drop(?:s|ped)?)\b[^.;]{0,30}\bgrenades?\b|\bgrenades?\s+(?:\w+\s+){0,2}?(?:attacks?|blasts?|explosions?|explod\w+|detonat\w+|goes off|went off|accident|kill\w*|wound\w*|injur\w*|thrown|hurled|tossed)\b"
               r"|\b(?:kill(?:s|ed)|dies|died|dead|wound(?:s|ed)|injur(?:es|ed)|hurt)\b[^.;]{0,40}\bgrenades?\b",
               r"(?:انفجار|انفجرت|تنفجر|انفجر|إلقاء|ألقى|(?:ي|ت)?لقي|رمي|رمى|مقتل|جرح|إصابة)\s+(?:\S+\s+){0,4}?(?:قنبلة|رمانة|قنابل|رمانات) يدوية",
               # with no word for "hand grenade": "a bomb goes off in the hand of a Hizballah supporter during clashes"
               r"\b(?:bomb|device|explosive)\b[^.;]{0,30}\bin (?:the |his |her |their )?hands?\b|قنبلة\s+(?:كانت\s+)?(?:بيد(?:ه|يه|هم)?|في يد(?:ه)?|بين يدي(?:ه)?)(?!\w)"
               r"|(?:إلقاء|ألقى|ألقوا|(?:ي|ت)لقي|رمي|رمى)\s+(?:\S+\s+){0,2}?(?:قنبلة|قنابل)(?!\w)|(?:قنبلة|قنابل)\s+(?:\S+\s+){0,5}?(?:خلال|أثناء)\s+(?:\S+\s+)?(?:مواجهات|اشتباك\S*|تظاهر\S*|احتجاج\S*|تشييع)")
_GRENADE_HERE = _rx(r"\b(?:stor(?:ed|ing|age)|stock\w*|stash\w*|hidden|found|finds?|discover\w*|seiz\w*|caus(?:e|es|ed|ing)|behind|set off|trigger\w*|trace\w*|rockets?|missiles?|ammunition|munitions?|ammo|boxes|crates?)\b",
                    r"مخزن\S*|تخزين|مخزون|عثر|(?:ي|ت)عثر|العثور|ضبط|سبب\S*|تسبب\S*|مخبأ\S*|صواريخ|ذخائر|ذخيرة")


# "Explosions shake Iran": a blast that the headline puts in another country. The name of a Lebanese outlet in the
# headline ("Houna Loubnan | ...") made such a report look Lebanese.
_ABROAD = (r"(?:iran|tehran|isfahan|israel|tel aviv|haifa|syria|damascus|homs|iraq|baghdad|erbil|gaza|yemen|sanaa|kuwait|bahrain|doha|qatar|dubai|riyadh)", r"(?:[إا]يران|طهران|أصفهان|[إا]سرائيل|تل أبيب|حيفا|سوريا|دمشق|حمص|العراق|بغداد|أربيل|غزة|اليمن|صنعاء|الكويت|البحرين|الدوحة|قطر|دبي|الرياض)")
_BLAST_ABROAD = _rx(r"\b(?:explosions?|blasts?)\s+(?:\w+\s+){0,2}?(?:in|near|at|across|rocks?|rocked|shakes?|shook|hits?)\s+(?:\w+\s+)?%s\b" % _ABROAD[0],
                    r"انفجار(?:ات)?\s+(?:\S+\s+){0,2}?(?:تهز|تهزّ|يهز|يهزّ|هزت|هزّت|هز|في|قرب|وسط|غرب|شرق|جنوب|شمال)\s+(?:(?:مدينة|العاصمة|محيط|وسط)\s+)?%s(?!\w)" % _ABROAD[1])


# ── Not this week, not this subject ─────────────────────────────────────
_OLD = _rx(r"\banniversar\w+|\byears? (?:ago|after|since|on|later)\b|\bdecades?\b|\bremember\w*\b|\bcommemorat\w+|\btribunal\b|\bhariri(?:'s|’s)? (?:assassination|murder|killing|trial|case)|\bassassination of (?:rafi[kc]|bachir|kamal|gebran)"
           r"|\b(?:19[789]\d|20(?:0\d|1\d|2[0-5]))\b|\bport (?:blast|explosion|probe|victims|case)|\bbeirut port\b|\bport de beyrouth\b|\bgrechushkin\b|\brhosus\b|\bammonium nitrate\b|\bjudge bitar\b|\baugust 4\b|\btimeline\b|\bexplainer\b|\bhistory of\b|\bopinion\b|\banalysis\b",
           r"ذكرى|قبل \S+ (?:عام|سنة|سنوات|أعوام)|سنوات على|عام[اًا]* على|انفجار (?:ال)?مرفأ|غريتشوشكين|نيترات الأمونيوم|القاضي (?:طارق )?(?:ال)?بيطار|انفجار 4|4 آب|المحكمة الخاصة|المحكمة الدولية|اغتيال (?:رفيق|الحريري|بشير|كمال|جبران|رينيه)")
_COURT = _rx(r"\b(?:trials?|sentenc\w+|convict\w+|jail(?:s|ed)?|indict\w+|charg(?:es|ed)|court|judicial council|hearing|protests? (?:over|against)|case|warrants?|summon\w*|mandats?)\b", r"المجلس العدلي|محاكمة|محكمة|ادعى|ادعاء|الادعاء|قضية|ملف|حكم(?:ت|ا)?(?!\w)")
_SEIZED_CASE = _rx(r"\bdahr (?:al|el)-?baidar\b|ضهر البيدر|ظهر البيدر|(?:explosives?|c-?4)[ -](?:laden )?(?:truck|case|file)|شاحنة (?:ال)?متفجرات")
_CASE_SINCE = datetime(2026, 10, 12, tzinfo=timezone.utc)      # the truck of Oct 5 2026: later reports are about the case
_FRESH = _rx(r"\b(?:new|another|second|third|more|again)\b|جديد|ثاني|أخرى|مجددا")
_ISRAEL_ACTS = _rx(r"\b(?:israel(?:i (?:army|military|forces|troops|soldiers|jets|warplanes|drones?|air ?strikes?|strikes?|raids?|attacks?|airstrikes?))?|idf)\b(?:\s+[\w'’-]+){0,4}?\s+(?:strik\w+|struck|hits?|bomb\w*|destroy\w*|demolish\w*|raid\w*|target\w*|attack\w*|pound\w*|blows? up|blew up|find\w*|found|discover\w*|uncover\w*|locat\w+|seiz\w+|detonat\w+|block\w*|prevent\w*)\b",
                   r"\bisraeli\s+(?:air ?)?(?:strikes?|raids?|airstrikes?|attacks?)\b|\bidf (?:strikes?|soldiers|troops)\b|\bby (?:israel|the idf|israeli (?:forces|troops|soldiers|army))\b",
                   r"غارة|غارات|(?:إسرائيل|الاحتلال|العدو|الجيش الإسرائيلي)\s+(?:\S+\s+){0,2}?(?:ي|ت)?(?:قصف|استهدف|ستهدف|فجر|فجّر|دمر|عثر|منع|هاجم)|(?:ي|ت)?(?:قصف|ستهدف|فجر|فجّر|دمر|عثر|منع)\s+(?:الجيش )?(?:ال)?(?:إسرائيل\S*|احتلال|عدو)",
                   # Israeli soldiers blow up houses in a border town: "the enemy's forces carry out a demolition between Markaba and Tallouseh"
                   r"^(?!.*(?:الضاحية|بيروت)).*(?:(?:إسرائيل|الاحتلال|العدو)\s+(?:\S+\s+){0,2}?(?:ي|ت)?نفذ\S*|(?:ي|ت)?نفذ\S*\s+(?:\S+\s+){0,2}?(?:إسرائيل|الاحتلال|العدو))\s+(?:\S+\s+){0,3}?تفجير\S*",
                   r"\b(?:israel(?:i (?:army|military|forces|troops|soldiers))?|idf)\s+(?:carr(?:y|ies|ied) out|conducts?|conducted)\s+(?:\w+\s+){0,2}?(?:demolitions?|(?:controlled )?detonations?)\b")
_LEFTOVER = _rx(r"\bunexploded\b|\bwar remnants?\b|\bleftover\b|\bland ?mines?\b|\bcluster (?:bomb|munition)s?\b|\bcontrolled (?:explosion|detonation|blast)s?\b|\bdemining\b|\bdispos(?:e|es|ed|ing|al) of\b|\bpagers?\b|\bwalkie",
                r"غير (?:ال)?منفجرة|مخلفات|من مخلفات|لغم|ألغام|عنقودية|تفجير ذخائر|تفجير متحكم|يفجر الجيش|البيجر")
_OTHER_RULES = _rx(r"\bunifil\b|\bpeacekeep\w+|\bun patrol|\bairport\b|\b(?:roads?|highway|street) (?:to|block\w*|clos\w*)\b|\bblock\w* (?:the )?(?:airport )?(?:roads?|highway|street)|\bdisplaced\b|\bvillagers\b|\breturn(?:ing)? to\b",
                   r"اليونيفيل|يونيفيل|المطار|مطار|قطع (?:ال)?(?:طريق|طرق|طرقات)|النازحين|الأهالي من العودة")
_FUTURE = _rx(r"\b(?:will|would|could|may|might|threaten\w*|vows?|fears?) (?:to )?(?:strike|bomb|blow|explode)\b")

# "Russian Cypriot indicted over Beirut blast" (Dec 31 2026): with no suburb and no Hizballah in it, a court
# case about "the Beirut blast" is the one about the port in 2020.
_PORT_CASE = _rx(r"\b(?:indict\w*|charg(?:es|ed)|trials?|extradit\w+|convict\w+|sentenc\w+|arrest(?:s|ed)?|warrants?|court)\b.*\bbeirut (?:blast|explosion)\b", r"\bbeirut (?:blast|explosion)\b.*\b(?:indict\w*|charg(?:es|ed)|trials?|extradit\w+|convict\w+|sentenc\w+|warrants?|court|case)\b")
_THIS_ONE = _rx(r"\b(?:suburbs?|dah?i(?:ye|ya|e)h?|haret hreik|hay madi|hezbollah|hizballah|drones?|depot|warehouse|weapons?|factory)\b")
# "Lebanon faces the danger of explosion": a figure of speech, not a blast.
_FIGURE = _rx(r"\b(?:(?:brink|edge|verge|danger|risk) of (?:an? )?(?:\w+ )?explosion|(?:social|political|street|popular) explosion)\b", r"(?:خطر|حافة|شفير|شفا|وشك|مرحلة|صاعق)\s+(?:ال)?[اإ]نفجار|[اإ]نفجار\s+(?:ال)?(?:اجتماعي|شعبي|سياسي|وضع|أوضاع|شارع)(?!\w)")

# ── What happened ───────────────────────────────────────────────────────
_BLAST = _rx(r"\b(?:explosions?|blasts?|explode[sd]?|exploding|detonat\w+|blew up|blown up|blow(?:s|ing)? up|go(?:es)? off|went off|rips? through|ripped through)\b", r"انفجار|انفجارات|انفجر|تنفجر|ينفجر|دوي|تفجير(?!ي)", r"\bexplosions?\b|\bdéflagrations?\b")
_FIRE = _rx(r"\b(?:factory|warehouse|building|depot|workshop) (?:fire|blaze)\b|\bfire (?:at|in|rips|hits|tears|caused|sparks|triggers)\b|\bchemical reaction\b", r"حريق")
_ARMS = r"(?:weapons?|arms|grenades?|ammunition|ammo|munitions?|explosives?|missiles?|rockets?|tnt|c-?4)"
_STORE = r"(?:depots?|stores?|storage(?: (?:site|facility|room))?|stockpiles?|caches?|warehouses?|dumps?|hideouts?|stash(?:es)?|arsenal)"
_DEPOT = _rx(r"\b" + _ARMS + r"(?:[ -](?:and|or) \w+)?[ -]" + _STORE + r"\b", r"\b" + _STORE + r"\s+(?:\w+\s+){0,3}?(?:of|for|with|holding|housing|containing|used to store|full of)\s+(?:\w+\s+){0,3}?" + _ARMS + r"\b",
             r"\b" + _ARMS + r"\s+(?:(?:was|were|had been|being|are)\s+)?(?:stored|hidden|kept|stockpiled)\b", r"\b(?:stored|hidden|storing|hous(?:ed|ing))\s+(?:\w+\s+){0,3}?" + _ARMS + r"\b",
             r"(?:مخزن|مخازن|مستودع|مستودعات|مخبأ|مخابئ|تخزين|معمل|ورشة)\S*\s+(?:\S+\s+){0,3}?(?:ل|لل|ال)?(?:أسلحة|سلاح|ذخيرة|ذخائر|متفجرات|صواريخ|عبوات|الأسلحة|الذخيرة|الذخائر|المتفجرات)|(?:أسلحة|ذخائر|متفجرات|صواريخ) (?:مخزنة|مخبأة)",
             r"(?:dépôt|entrepôt|cache)s? (?:d['’]armes|de munitions|d['’]explosifs)")
_CAR = _rx(r"\b(?:car|truck|vehicle|van|motorcycle|scooter)[ -]bombs?\b|\b(?:booby[ -]trapped|rigged|bomb-laden|explosives?-(?:laden|rigged|packed))\s+(?:\w+\s+)?(?:cars?|vehicles?|trucks?|vans?|motorcycles?|scooters?)\b|\bvbied\b",
           r"(?:سيارة|سيارات|شاحنة|آلية|دراجة)\s+(?:\S+\s+)?(?:مفخخة|ملغومة|ملغمة)", r"voitures? piégées?")
_SABOTAGE = _rx(r"\bsabotage\b|\bsecurity operation\b|\bintelligence operation\b|\bcovert\b|\bdeliberate\b", r"عمل(?:ية)? أمني(?:ة)?|عمل تخريبي|تخريب|عملية استخبار\S+|خرق أمني|بفعل فاعل|مدبر")
_ACCIDENT = _rx(r"\b(?:chemical reaction|thinner|short[ -]circuit|electrical|factory|shoe|fire|technical (?:error|fault)|accident\w*|gas (?:leak|cylinder|canister|tank)|fireworks?|generator|fuel)\b", r"حريق|تفاعل كيميائي|مواد كيميائية|مادة كيميائية|ماس كهربائي|احتكاك كهربائي|معمل أحذية|مصنع|خطأ تقني|خلل فني|عرضي|قارورة غاز|مفرقعات|تنر")
_STRIKE = _rx(r"\b(?:air ?)?(?:strikes?|raids?)\b|\bairstrikes?\b", r"غارة|غارات|قصف|استهداف|ضربة")
_NOT_STRIKE = _rx(
    r"(?:\bnot|n['’]t)\s+(?:(?:conduct\w*|carr(?:y|ied) out|launch\w*|perform\w*|caused by|due to|from|the result of|a result of)\s+)?(?:[\w'’\"“‘]+\s+){0,3}?['\"‘“]?(?:any |an )?(?:israeli )?(?:air ?)?(?:strikes?|raids?|airstrikes?|attack)\b",
    r"\bno\s+(?:israeli\s+)?(?:air ?)?(?:strikes?|raids?|airstrikes?)\b|\b(?:den(?:y|ies|ied)|rul(?:es|ed|ing) out)\s+(?:[\w'’]+\s+){0,5}?(?:strik\w+|raids?|airstrikes?|attack\w*|involvement|responsibility|role|link)\b",
    r"(?<!\w)(?:و|ل)?(?:استبعاد|استبعد(?:ت|وا)?|(?:ي|ت)ستبعد(?:ون)?|مستبعد(?:ا|اً|ة)?)\s+(?:\S+\s+){0,3}?\S*(?:غارة|غارات|قصف|استهداف|ضربة)",      # ruled out
    r"\bisrael\s+(?:not|denies|did not|didn['’]t)\b|\bnot (?:behind|israel)\b",
    r"(?:ليس|ليست|لم [يت]كن|غير ناجم\S*|لا علاقة)\s+(?:\S+\s+){0,3}?\S*(?:غارة|غارات|قصف|استهداف|ضربة)|(?:ي|ت)?نف(?:ي|ى|ت)\s+(?:\S+\s+){0,5}?\S*(?:غارة|غارات|قصف|استهداف|ضربات|علاقت\S+|مسؤوليت\S+|هجوم)|لم (?:ن|ي|ت)(?:نفذ|شن|قصف|هاجم)|(?:استبعد|يستبعد)\s+(?:\S+\s+){0,3}?(?:غارة|غارات|قصف|استهداف)|لا (?:غارات|غارة|قصف)")

_DENIED_LATER = _rx(r"\bisrael\w*(?: \w+)? den(?:y|ies|ied)(?: it| them| this| involvement| responsibility)?\s*$", r"إسرائيل\S*\s+(?:ينفي|تنفي|نفى|نفت)(?:\s+ذلك)?\s*$")

_STATE = (r"(?:lebanese (?:army|troops|soldiers|forces|authorities|state|security forces|security personnel|police|judiciary)|(?:the )?army(?: engineers?| engineering (?:unit|regiment)| experts?| unit| patrol)?|laf\b|isf\b|state security|"
          r"security (?:forces|personnel|agencies|services|apparatuses)|official security \w+|engineers?|engineering (?:unit|regiment)|investigators?|forensic (?:teams?|experts?)|inspectors?|police|judge|judges|prosecutors?|the state|authorities|soldiers|troops)")
_ENTER = r"(?:enter\w*|access\w*|reach\w*|inspect\w*|search\w*|examin\w*|investigat\w*|approach\w*|get(?:ting)? (?:in|to|into)|site|scene|building|work\w*|samples?|raid\w*)"
_KEPT_OUT = _rx(
    r"\b(?:prevent(?:s|ed|ing)?|block(?:s|ed|ing)?|bar(?:s|red|ring)?|stop(?:s|ped|ping)?|den(?:y|ies|ied|ying)|refus(?:e|es|ed|ing)|keep(?:s|ing)?|kept|obstruct(?:s|ed|ing)?|hinder(?:s|ed)?|turn(?:s|ed)? (?:back|away))\s+(?:the\s+|a\s+)?" + _STATE + r"\b[^.;]{0,45}?\b" + _ENTER,
    r"\b(?:detain(?:s|ed)?|h(?:olds?|eld)|expel(?:s|led)?)\s+(?:the\s+|a\s+)?" + _STATE + r"\b[^.;]{0,30}?\b(?:seeking|trying|who (?:tried|sought)|for trying)\b[^.;]{0,20}\b" + _ENTER,
    r"\bobstruct(?:s|ed|ing)?\s+(?:[\w'’]+\s+){0,3}?(?:raids?|search\w*|inspections?|investigations?|probe)\b",
    r"\b" + _STATE + r"\s+(?:\w+\s+){0,2}?(?:prevented|blocked|barred|stopped|denied|refused|kept|turned (?:back|away)|unable|obstructed)\b[^.;]{0,40}?\b" + _ENTER,
    r"\b(?:refus\w+|den\w+|block\w*)\s+(?:to (?:let|allow)\s+)?(?:the\s+)?(?:entry|access)?[^.;]{0,20}\b" + _STATE + r"\b[^.;]{0,30}?\b(?:entry|access|enter|in)\b",
    r"(?:منع|يمنع|تمنع|منعت|رفض|يرفض|رفضت|عرقل|يعرقل|عرقلة|أعاق)\S*\s+(?:\S+\s+){0,3}?(?:ال|لل|ل)?(?:جيش|فوج الهندسة|فوج الاشغال|أجهزة|الأجهزة|أدلة|الأدلة|قضاء|القضاء|محققين|المحققين|قوى|القوى|خبراء|الخبراء|دولة|الدولة|أمن|الأمن)[^.;]{0,55}?(?:دخول|الدخول|وصول|الوصول|معاينة|الكشف|كشف|مباشرة|المباشرة|تفتيش|التفتيش|موقع|الموقع|مكان|المكان|العمل|التحقيق|تحقيق|مهام\S*)",
    r"(?:رفض|يرفض|منع|يمنع|عرقل)\s+(?:دخول|وصول|تفتيش)\s+(?:\S+\s+){0,2}?(?:ال)?(?:جيش|أجهزة|قوى|محققين|دولة|قضاء)",
    r"(?:فوج الهندسة|الجيش(?: اللبناني)?|المحققون|الأدلة الجنائية)[^.;]{0,50}?(?:من دون أن يتمكن|دون أن يتمكن|لم يتمكن|لم يستطع|عجز|تعذر)")
_DELAYED = _rx(r"\bdelay(?:s|ed|ing)?\s+(?:[\w'’]+\s+){0,3}?(?:entry|access|inspect\w*|approval|" + _STATE + r")\b", r"(?:تأخر|أخر|تأخير|يؤخر|تريث)\S*\s+(?:\S+\s+){0,4}?(?:دخول|الدخول|موافقة|الموافقة|الكشف|المعاينة|العينات)")
_GOT_IN = _rx(
    r"\b" + _STATE + r"\s+(?:\w+\s+){0,2}?(?:enters?|entered|inspects?|inspected|inspecting|reach(?:es|ed)?|gains? access|gained access|examines?|examined|collects? samples|begins? (?:work|inspecti\w+)|began (?:work|inspecti\w+)|allowed (?:in|to enter|access))\b[^.;]{0,50}",
    r"(?:دخل|يدخل|دخول|عاود|يعاود|باشر|يباشر|يعاين|عاين|تعاين|يكشف على|كشف على|بدأ)\S*\s+(?:\S+\s+){0,2}?(?:فوج الهندسة|الجيش|الأدلة الجنائية|المحققون|خبير|الخبراء)[^.;]{0,50}|(?:فوج الهندسة|الجيش(?: اللبناني)?|الأدلة الجنائية|خبراء الجيش)\s+(?:\S+\s+){0,2}?(?:يدخل|دخل|يعاين|عاين|يباشر|باشر|يبدأ|بدأ|عاود)[^.;]{0,50}")
_SITE = _rx(r"\b(?:site|scene|blast|explosion|building|warehouse|depot|facility)\b|موقع|مكان|مبنى|مستودع|مخزن|انفجار")
_PROBE = _rx(r"\b(?:judge|prosecutor|judiciary|military court|military judiciary|army|authorities)\b[^.;]{0,40}\b(?:open\w*|launch\w*|order\w*|begin\w*|start\w*|assign\w*|probes?|investigat\w+)\b|\b(?:investigation|probe|inquiry)\s+(?:opened|launched|ordered|begins|under ?way)\b",
             r"(?:القاضي|القضاء|مفوض الحكومة|النيابة|المدعي العام|النائب العام)[^.;]{0,40}(?:يتحرك|تحرك|فتح|يفتح|تحقيق|يحقق|كلف|يكلف|استناب)|(?:فتح|يفتح|تحقيق)\s+(?:\S+\s+){0,3}?(?:القضاء|عسكري|قضائي)|تحقيق عسكري")
_TARGET_NO = _rx(r"\b(?:no|not an?|rul(?:es|ed) out(?: an)?|den(?:y|ies|ied)(?: an)?)\s+(?:\w+\s+){0,2}?(?:assassination|targeted killing)", r"(?:ليس|ليست|لا|نفي|ينفي|نفى|استبعد|يستبعد|استبعاد)\s+(?:\S+\s+){0,3}?(?:عملية )?(?:اغتيال|الاغتيال)")

_FIND = (r"(?:seiz(?:e|es|ed|ing)|find(?:s|ing)?|found|discover(?:s|ed)?|uncover(?:s|ed)?|intercept(?:s|ed)?|foil(?:s|ed)?|dismantl(?:e|es|ed)|defus(?:e|es|ed)|confiscat(?:e|es|ed)|recover(?:s|ed)?|thwart(?:s|ed)?|bust(?:s|ed)?|captur(?:es|ed)|raids?|seizure|arrest(?:s|ed)?)")
_EXPL = r"(?:explosives?|tnt|c-?4|rdx|semtex|tetryl|explosive (?:devices?|belts?|charges?)|bombs?|detonators?|car bombs?|rigged \w+|booby[ -]trapped \w+|bomb-laden \w+|explosives?-\w+ \w+)"
_FOUND = _rx(r"\b" + _FIND + r"\b[^.;]{0,55}?\b" + _EXPL + r"\b", r"\b" + _EXPL + r"\b[^.;]{0,45}?\b(?:seized|found|discovered|uncovered|intercepted|defused|confiscated|dismantled|recovered)\b",
             r"\b(?:laf|army|soldiers|isf|police|experts?)\b[^.;]{0,20}\b(?:blows? up|blew up|detonat\w+|destroys?)\b[^.;]{0,15}\b(?:booby|rigged|car bomb|explosives?-)",
             r"(?:متفجرات|عبوات|عبوة|سيارة مفخخة)[^.;]{0,30}(?:توقيف|ضبط|مصادرة|تفكيك)", r"\bexplosifs?\b[^.;]{0,40}\bsaisi\w*",
             r"(?:ضبط|يضبط|ضبطت|تضبط|عثر|يعثر|العثور|مصادرة|يصادر|صادر|توقيف|يوقف|إحباط|يحبط|أحبط|تفكيك|يفكك|فكك|كشف|يكشف|اكتشاف)\S*\s+[^.;]{0,55}?(?:متفجر|عبوة|عبوات|مفخخ|تي أن تي|تي ان تي|سي فور|سي 4|مواد شديدة الانفجار|صواعق)",
             r"\b(?:saisi\w*|découv\w+|déjou\w+)\b[^.;]{0,50}?\b(?:explosifs?|voitures? piégées?|bombes?)\b")

_OFFICIAL = _rx(r"\b(?:aoun|salam|berri|haykal|president|prime minister|premier|\bpm\b|ministers?|army (?:chief|commander)|speaker|judges?|prosecutor|mps?|lawmakers?|politicians?|officials?|leaders|officers?|geagea|jumblatt?|gemayel|rifi|hariri|siniora|patriarch|figures|personalities|political assassinations|assassination list)\b",
                r"عون|سلام(?!ة)|بري|هيكل|رئيس|الرئيس|وزير|وزراء|قائد الجيش|نائب|نواب|قاض|قضاة|مسؤول|مسؤولين|شخصي(?:ة|ات)|جعجع|جنبلاط|الجميل|ريفي|سياسي(?:ين|ة)?|ضباط|الحريري|السنيورة|البطريرك")
_PLOT = _rx(r"\b(?:plots?|plotting|plotted|scheme|conspiracy|plan(?:s|ned|ning)?|attempt(?:s|ed)?|bid|cell|threats?|warn\w*|fears?|alert\w*)\b[^.;]{0,60}?\b(?:assassinat\w+|kill|murder|target(?:ing)?|blow up)\b", r"\bassassination (?:plots?|attempts?|plans?|bids?|threats?|fears?|warnings?|campaign|scheme|list)\b", r"\bcarry(?:ing)? out\b[^.;]{0,25}\bassassinations?\b",
            r"(?:مخطط|مخططات|محاولة|محاولات|خطة|إحباط|تحذير\S*|يحذر|مؤامرة|تهديد\S*|معلومات عن|مخاوف|هاجس|خلية)\s+(?:\S+\s+){0,5}?(?:ل|بال|ال|با|من )?(?:اغتيال|الاغتيال|اغتيالات|الاغتيالات|لاغتيال|تصفية)")
_NO_PLOT = _rx(r"\b(?:den(?:y|ies|ied|ying)|no|rejects?|dismiss\w*|baseless|false)\b[^.;]{0,45}?\b(?:assassinat\w+|plots?|kill)\b|\bassassinat\w+[^.;]{0,40}\b(?:baseless|denied|false|untrue)\b", r"(?<!\w)(?:و)?(?:ينفي|نفى|تنفي|نفت|لا صحة|يرفض|باطل)(?!\w)(?:\s+\S+){0,6}?\s+\S*(?:اغتيال|الاغتيال|اغتيالات|مخطط)")
_ISRAEL_KILLS = _rx(r"\bisrael\w*\b[^.;]{0,50}\b(?:assassinat|kill|target)\w*|\bassassinat\w+ of (?:hezbollah|hizballah|a hezbollah|senior hezbollah)|\bafter (?:the )?(?:israeli )?assassination|\b(?:hezbollah|hizballah)(?:'s|’s)? (?:chief|commander|leader|official)\b", r"(?:إسرائيل|الاحتلال|العدو|إسرائيلي\S*)[^.;]{0,50}(?:اغتيال|تغتال|اغتالت)|اغتيال\s+(?:\S+\s+){0,2}?(?:قيادي|القيادي|قائد في|رئيس أركان)")

# ── Who says it ─────────────────────────────────────────────────────────
# "Blasts rock Beirut suburbs as Hezbollah mourns commander killed in Israeli strike": the strike is an earlier event.
_EARLIER_STRIKE = _rx(r"\b(?:kill\w*|slain|dead|died|wounded|assassinat\w*|martyred|hit|targeted)\s+(?:\w+\s+){0,3}?(?:in|by|during)\s+(?:an?\s+|the\s+)?(?:\w+\s+){0,2}?(?:air ?)?(?:strikes?|raids?|airstrikes?)\b",
                      r"\b(?:(?:hours|days?|week)\s+after|after|following|since|in the wake of)\s+(?:an?\s+|the\s+)?(?:[\w'’]+\s+){0,2}?israel\w*\s+(?:\w+\s+)?(?:air ?)?(?:strikes?|raids?|airstrikes?|kill\w*|assassinat\w*)\b[^,;]*",
                      r"\b(?:mourns?|buries|funeral)\b[^,;]*", r"(?:بعد|عقب|إثر)\s+(?:\S+\s+){0,3}?(?:غارة|غارات|قصف|اغتيال)[^،,;:]*|(?:يشيع|تشييع|ينعى|تنعى)[^،,;:]*")
# "The danger of the stores equals the terror of the raids": a comparison or a fear, not a raid.
_LIKENED = _rx(r"\b(?:(?:sounded |felt |feels )?like|as (?:loud|bad|deadly) as|fears? of|feared|memor(?:y|ies) of|reminiscent of|mistaken for|thought (?:it was|to be))\s+(?:an?\s+|the\s+)?(?:\w+\s+){0,2}?(?:air ?)?(?:strikes?|raids?|airstrikes?)\b",
               r"(?:رعب|شبح|خوف|هلع|كابوس|ذكرى|أجواء|صوت|يضاهي|تضاهي|(?:ي|ت)?شبه|أشبه)\s+(?:\S+\s+){0,2}?(?:ب)?(?:ال)?(?:غارات|غارة|قصف|ضربات)(?!\S*\s+(?:ال)?إسرائيل)")
_DOUBT = _rx(r"\bfails? to convince\b|\bdoubts?\b|\bskeptic\w*|\bquestions? (?:over|about|grow|remain)\b|\bcontradict\w*", r"يشكك|تشكك|تشكيك|شكوك حول|علامات استفهام|لا تقنع|غير مقنع")
_QUESTION = _rx(r"[?؟]\s*$|^\s*(?:was|is|did|could|who|why|how|what)\b|^\s*(?:هل|ماذا|لماذا|من يقف|ما الذي|كيف)\b")
_RUMOR = _rx(r"\bunconfirmed\b|\brumou?rs?\b|\bspeculat\w+|\bpossib(?:le|ly|ility)\b|\bsuspicions?\b|\bmay have\b|\bmight have\b", r"غير مؤكد\S*|شائعات|تكهنات|فرضي(?:ة|ات)|احتمال\S*|شكوك")
_SAY = r"(?:says?|said|claims?|claimed|denies|denied|den(?:y|ying)|insists?|statement|rules? out|ruled out|blames?|cites?|did not|didn['’]t|announces?|confirms?|:)"
_SPEAKERS = (
    ('israel', _rx(r"\b(?:israel(?:i (?:army|military|official|source)s?)?|idf)\b[^,;]{0,25}?" + _SAY, r"\baccording to (?:the )?(?:israeli|idf)", r"(?:الجيش الإسرائيلي|إسرائيل|مصدر إسرائيلي|أدرعي)[^,;]{0,15}?(?::|ينفي|تنفي|نفى|نفت|يقول|تقول|أعلن|يعلن)|(?:تنفي|نفت|ينفي|نفى) (?:إسرائيل|الجيش الإسرائيلي)")),
    ('hizballah', _rx(r"\b(?:hezbollah|hizballah|hizbullah)(?:'s|’s)?(?:\s+(?:mp|lawmaker|official|media|source|spokes\w+)s?(?:\s+[\w-]+){0,3})?(?:\s*:|\s+" + _SAY + r")", r"\b(?:mp|lawmaker)s? (?:from|of|for|with) (?:hezbollah|hizballah)", r"\bmouss?awi\b|\bfadlallah\b|\bqassem\b", r"الموسوي|فضل الله|نعيم قاسم|حزب الله\S*\s*(?::|ينفي|نفى|يقول|يوضح|أعلن|يعلن)|(?:ينفي|نفى) حزب الله|نائب (?:في |عن )?حزب الله")),
    ('foreign', _rx(r"\bforeign officials?\b[^,;]{0,25}?" + _SAY, r"\b(?:us|u\.s\.|washington|uk|london|france|paris|syria|damascus|iran|tehran|iraq|egypt|jordan|saudi arabia|un|unifil)\s+(?:envoy\s+|spokes\w+\s+|coordinator\s+)?(?:says?|said|claims?|claimed|denies|denied|confirms?|insists?)\b", r"مسؤول أجنبي[^,;]{0,20}?(?::|ينفي|نفى|يقول|أعلن|يعلن|أكد|يؤكد)|(?:قال|أعلن|أكد|ينفي|نفى) مسؤول أجنبي")),
    ('judiciary', _rx(r"\b(?:judge|prosecutors?|judicial sources?|judiciary|military court|military tribunal)\b", r"القاضي|القضاء|مصدر قضائي|مصادر قضائية|مفوض الحكومة|النيابة العامة|المدعي العام")),
    ('source', _rx(r"\b(?:security|military|lebanese|informed|western|diplomatic|unnamed|official) (?:security )?sources?\b|\bsources?\b[^,;]{0,12}?(?:say|says|said|tell|tells|told|:)|\bsources?\s*$|\bsecurity official\b|\bto (?:reuters|afp|ap)\b", r"مصدر|مصادر")),
    ('army', _rx(r"\b(?:lebanese army|lebanon(?:'s|’s)? army|army|laf)\b[^,;]{0,15}?" + _SAY, r"\b(?:lebanese army|lebanon(?:'s|’s)? army)\s+(?:find|found|seiz|foil|dismantl|discover|defus|inspect|enter|open|arrest|confiscat|intercept|raid)\w*", r"(?:الجيش(?: اللبناني)?|قيادة الجيش|مديرية التوجيه)\s*(?::|يعلن|أعلن|يوضح|يضبط|ضبط|يعثر|عثر|يصادر|يوقف|يداهم)|بيان (?:ال)?جيش")),
    ('government', _rx(r"\b(?:prime minister|minister|pm|president|cabinet|government|isf|state security|general security)\b[^,;]{0,25}?(?:" + _SAY + r"|vow\w*|seiz\w*|foil\w*|arrest\w*)", r"(?:رئيس الحكومة|وزير \S+|الحكومة|رئيس الجمهورية|قوى الأمن(?: الداخلي)?|أمن الدولة|الأمن العام|شعبة المعلومات)[^,;]{0,15}?(?::|يقول|تقول|(?:أ|ي|ت)?علن|أعلنت|أكد|يؤكد|تؤكد|ينفي|نفى|تنفي|ضبط\S*|(?:ي|ت)ضبط|أحبط\S*|(?:ي|ت)حبط|(?:أ|ي|ت)وقف\S*|(?:ي|ت)فكك|كشف\S*)|(?:أعلن\S*|أكد\S*|ضبط\S*|أحبط\S*|أوقف\S*|كشف\S*|(?:ي|ت)ضبط|(?:ي|ت)حبط) (?:رئيس الحكومة|وزير \S+|الحكومة|رئيس الجمهورية|قوى الأمن|أمن الدولة|الأمن العام|شعبة المعلومات)")),
    ('lawmaker', _rx(r"\b(?:mp|lawmaker)\b", r"النائب|نائب")),
)
_STATE_VOICE = ('army', 'judiciary', 'government')
# Who can say what. "Israel denies strike after fire" does not make Israel the source of the fire,
# and "army denied access" is not the army speaking.
_CANNOT = {'accident': {'israel'}, 'strike': {'israel', 'hizballah'}, 'not_strike': {'lawmaker'}, 'no_plot': {'lawmaker'}}
_ACTS = ('kept_out', 'delayed', 'got_in', 'probe')           # things people do at the site, not opinions on the cause
_ARMY_SPEAKS = _rx(r"\b(?:army|laf)(?: \w+)? (?:says?|said|statement|announces?|confirms?)\b|\barmy:", r"الجيش(?: اللبناني)?\s*(?::|يعلن|أعلن|يوضح)|بيان (?:ال)?جيش")


# The person whom a plot is about does not speak: "Plot to assassinate Lebanon's prime minister foiled, army says".
_VICTIM = _rx(r"\b(?:assassinat\w+|kill\w*|murder\w*|target\w*|attack(?: on)?|plot against|threats? (?:to|against))\b(?:\s+(?:attempt|bid|plot))?[^,;:.]{0,60}",
              r"(?:ل|ال|ب)?(?:اغتيال|تصفية|استهداف|قتل)\S*[^,،;؛:.]{0,60}")


def _speakers(head):
    about = [m.span() for m in _VICTIM.finditer(head)]
    return [(who, m.start(), m.end()) for who, rx in _SPEAKERS for m in rx.finditer(head)
            if who not in ('government', 'judiciary', 'lawmaker') or not any(a <= m.start() < b for a, b in about)]


def _speaker(head, claim, at):
    """The one who makes this claim: the nearest speaker in the headline who can make it."""
    near = []
    for who, a, b in _speakers(head):
        if who in _CANNOT.get(claim, ()):
            continue
        if claim in _ACTS and (who in ('israel', 'hizballah', 'foreign') or who == 'judiciary' and claim == 'probe'
                               or who in ('army', 'government') and not _ARMY_SPEAKS.search(head)):
            continue
        near.append((0 if a <= at <= b else min(abs(at - b), abs(a - at)), who))
    names = {w for _, w in near}
    # "Hezbollah lawmaker says": one speaker, not a lawmaker too. "Security source in the judiciary": a source.
    near = [(d, w) for d, w in near if not (w == 'lawmaker' and 'hizballah' in names)]
    return min(near)[1] if near else ''


# ── Reading one headline ────────────────────────────────────────────────
def read(headline, outlet='', when=None):
    """{'family', 'area', 'claims': [...], 'by': {claim: speaker}, 'blast', 'question', 'rumor'} or None."""
    out = _read(headline, outlet, when)
    if out:
        head = _clean(headline)
        out['by'] = {c: _speaker(head, c, _at(c, head)) for c in out['claims']}
    return out


# "Does not rule out a car bomb" keeps it open. It is no denial, and no claim that it was one.
_KEPT_OPEN = _rx(r"(?:\b(?:does|do|did|has|have|had|is|are|was|can|could|will|would)\s?(?:not|n['’]t)|\bcannot|\bwon['’]t|\bnot|\bnever|\bwithout|\b(?:refus|declin)\w+ to)\s+(?:rul(?:e|es|ed|ing) out|exclud(?:e|ed|ing))",
                 r"(?<!\S)(?:لا|لم|لن) (?:ي|ت|ن)ستبعد")
_NOR_DENIES = _rx(r"\b(?:neither confirm\w*(?: or| nor)? den\w+|(?:does|did)\s?(?:not|n['’]t) deny|nor den\w+)\b", r"(?<!\S)(?:لا|لم) (?:ي|ت)نف(?:ي)?(?!\w)")


# Another country's army, government or source is not Lebanon's. "Israeli army says" once read as
# "the Lebanese army says". These phrases are renamed before anything else reads the headline.
_NATION = (r"(?:syrian?|iranian?|iraqi?|u\.?s\.?a?|american?|french|france|british|uk|german|italian|spanish|russian?|chinese|turkish|t[uü]rkiye|egyptian?|jordan(?:ian)?|saudi|qatari?|kuwaiti?|emirati|uae|"
           r"cypriot|cyprus|greek|european|eu|nato|yemeni|houthi|palestinian|hamas|pakistani|ukrainian?|indian?)")
_OFFICE = (r"(?:(?:the|new|former|senior|top|deputy|acting|state|national|prime|foreign|defen[cs]e|security|interior|finance|energy|health|military|army|intelligence|air|navy|police|government|supreme)\s+){0,4}"
           r"(?:army|military|forces?|troops|soldiers|navy|air force|president|pm|premier|minister|ministry|cabinet|government|govt|officials?|lawmakers?|mps?|senators?|congress\w*|parliament|judges?|courts?|prosecutors?|police|intelligence|"
           r"state department|white house|pentagon|centcom|spokes\w+|sources?|envoy|ambassador|leader|authorities|chief of staff|army chief|embassy)\b")
_ISRAEL_NAMES = r"\b(?:benjamin netanyahu|bibi netanyahu|netanyahu|israel katz|gideon sa['’]?ar|eyal zamir|avichay adraee|adraee)\b(?:['’]s\b)?"
_FOREIGN_NAMES = r"\b(?:(?:donald )?trump|(?:marco )?rubio|hegseth|witkoff|barrack|macron|barrot|(?:al-?)?sharaa|araghchi|pezeshkian|(?:mojtaba |ali )?khamenei|putin|erdogan|guterres)\b(?:['’]s\b)?"
_AR_OFFICE = (r"(?:(?:ال)?(?:جيش|قوات|حكومة|رئيس|خارجية|شرطة|استخبارات|قضاء|سفير(?:ة)?|مبعوث)|وزير(?:\s+\S+)?|وزارة\s+\S+|رئيس\s+\S+|رئيس\s+هيئة\s+\S+|(?:ال)?مسؤول(?:ون|ين|ان)?(?:\s+\S+)?|مصدر(?:ان)?(?:\s+\S+)?|مصادر(?:\s+\S+)?|"
              r"(?:ال)?(?:متحدث|ناطق)(?:\s+باسم\s+\S+)?)")
_AR_NATION = r"(?:ال)?(?:أميركي|أمريكي|امريكي|سوري|إيراني|ايراني|عراقي|فرنسي|بريطاني|ألماني|إيطالي|روسي|تركي|مصري|أردني|سعودي|قطري|كويتي|إماراتي|قبرصي|يوناني|أوروبي|فلسطيني|غربي|أجنبي)(?:ة|ون|ين|ان)?(?!\w)"
_RENAMED = (
    (_rx(r"\b(?:israel(?:i|['’]s)?|idf)\s+" + _OFFICE, _ISRAEL_NAMES), 'Israel'),
    (_rx(_AR_OFFICE + r"\s+(?:ال)?(?:إ|ا)سرائيلي(?:ة|ون|ين|ان)?(?!\w)", r"(?:جيش|قوات|طيران)\s+(?:الاحتلال|العدو)(?:\s+ال(?:إ|ا)سرائيلي(?:ة)?)?", r"(?:بنيامين\s+)?نتنياهو|يسرائيل كاتس|أفيخاي أدرعي|أدرعي"), 'إسرائيل'),
    (_rx(r"\b" + _NATION + r"(?:['’]s)?\s+" + _OFFICE, _FOREIGN_NAMES), 'Foreign official'),
    (_rx(_AR_OFFICE + r"\s+" + _AR_NATION, r"(?:دونالد\s+)?ترامب|ترمب|روبيو|ماكرون|الشرع|عراقجي|بزشكيان|خامنئي|بوتين|أردوغان|غوتيريش"), 'مسؤول أجنبي'),
)
_FOREIGN_FINDS = _rx(r"\b(?:" + _NATION + r"|foreign official|syria|iraq|iran|jordan|kuwait|turkey|egypt|germany|france|greece|bahrain|israel)\b(?:\s+\w+){0,2}\s+(?:seiz\w*|find\w*|found|intercept\w*|foil\w*|discover\w*|confiscat\w*|captur\w*|uncover\w*|thwart\w*|arrest\w*)\b"
                     r"|\b(?:seized|found|intercepted|confiscated|discovered)\s+(?:in|by|at)\s+(?:the\s+)?(?:\w+\s+)?(?:syria|iraq|iran|jordan|kuwait|turkey|egypt|cyprus|germany|greece|bahrain|foreign official|israel)\b",
                     r"(?:سوريا|دمشق|الأردن|العراق|الكويت|تركيا|قبرص|إسرائيل|مسؤول أجنبي)\s*:?\s*(?:\S+\s+){0,2}(?:ضبط|(?:ي|ت)ضبط|(?:ي|ت)حبط|إحباط|أحبط|العثور|(?:ي|ت)عثر|مصادرة)")


def _rename_foreign(head):
    for rx, name in _RENAMED:
        head = rx.sub(name, head)
    return head


def _clean(headline, rename=True):
    head = re.sub(r'[\u200e\u200f\u0640\u064b-\u0652]', '', str(headline or '')).strip()
    head = _NOR_DENIES.sub('asks about', _KEPT_OPEN.sub('sees as possible', head))
    return _rename_foreign(head) if rename else head


def _at(claim, head):
    """Where the headline makes this claim."""
    m = _MARKS[claim].search(head)
    return m.start() if m else len(head)


_DENIES = _rx(r"\b(?:den(?:y|ies|ied|ying)|rejects?|rejected|dismiss\w*|refut\w+|no evidence of|false (?:claims?|reports?) of)\b", r"(?<!\w)(?:و)?(?:ينفي|نفى|تنفي|نفت|لا صحة)(?!\w)")


def _denied(head, at):
    """True when a denial comes before this place in the same statement."""
    found = [m for m in _DENIES.finditer(head) if m.start() <= at]
    return bool(found) and not re.search(r"[,،;؛:]|\b(?:but|as|after|while|over)\b|(?<!\S)(?:لكن|بعد|و(?:ي|ت)ؤكد)(?!\S)", head[found[-1].end():at])


def _read(headline, outlet, when):
    head, raw = _FIGURE.sub(' ', _clean(headline)), _clean(headline, rename=False)
    if not head or _LEFTOVER.search(head) or _OTHER_RULES.search(head) or _FUTURE.search(head) or _OLD.search(_this_year_out(head, when)):
        return None
    if _PORT_CASE.search(head) and not _THIS_ONE.search(head):
        return None
    area = _area(head)
    if not area and not _LEBANON.search(head) and (_AWAY.search(raw) or not _LEBANESE_OUTLET.search(str(outlet))):
        return None
    if _AWAY.search(raw) and not area and not re.search(r"\bleban|لبنان", head, re.I):
        return None
    if not area and _BLAST_ABROAD.search(head):
        return None
    if re.search(r"\b(?:explosions?|blasts?)\b[^.;]{0,30}\b(?:in|near|at) (?:syria|damascus|homs|iraq|baghdad|gaza|tehran)\b", head, re.I):
        return None
    out = {'area': area, 'claims': [], 'blast': False,
           'question': bool(_QUESTION.search(head) or _DOUBT.search(head)), 'rumor': bool(_RUMOR.search(head))}
    not_strike = bool(_NOT_STRIKE.search(head))
    now_head = _LIKENED.sub(' ', _EARLIER_STRIKE.sub(' ', head)) if _BLAST.search(head) else head
    now_head = _PLACE.without_elsewhere(now_head)          # "protests in Beirut, Israeli strikes in Gaza"
    israel = bool(_ISRAEL_ACTS.search(now_head)) and not not_strike
    if _ISRAEL_DRONE.search(head) and not not_strike and not _QUESTION.search(head):
        return dict(out, family='strike', claims=['strike']) if area else None
    if _GRENADE.search(head) and not (_GRENADE_HERE.search(head) or _DEPOT.search(head) or _KEPT_OUT.search(head)):
        return None
    if israel and area and _STRIKE.search(head) and _DENIED_LATER.search(head):      # "Sources: 3 Israeli strikes on Beirut, Israel denies"
        return dict(out, family='site', claims=['strike', 'not_strike'])
    claims = out['claims']

    # A plot against officials
    about_blast = bool(_BLAST.search(head) and _TARGET_NO.search(head))
    if about_blast:
        pass
    elif _PLOT.search(head) and _OFFICIAL.search(head) and not _ISRAEL_KILLS.search(head) and not _COURT.search(head) or (_NO_PLOT.search(head) and not _BLAST.search(head) and not israel and not _COURT.search(head)):
        claims.append('no_plot' if _NO_PLOT.search(head) else 'plot')
        return dict(out, family='plot')

    blast = bool(_BLAST.search(head) or _FIRE.search(head))
    kept, late = bool(_KEPT_OUT.search(head)), bool(_DELAYED.search(head))
    got_in = bool(_GOT_IN.search(head) and _SITE.search(head)) and not kept and not late
    # Explosives or a rigged vehicle found by the state
    if _FOUND.search(head) and _FOREIGN_FINDS.search(head):
        return None
    if _FOUND.search(head) and not israel and not kept and not (blast and not _CAR.search(head) and not re.search(r"\bfoil|\bdefus|إحباط|يحبط|أحبط", head, re.I)):
        late_case = (when or datetime.now(timezone.utc)) > _CASE_SINCE and _SEIZED_CASE.search(head) and not _FRESH.search(head)
        if late_case or _COURT.search(head):
            return None
        claims.append('car' if _CAR.search(head) else 'explosives')
        return dict(out, family='found')

    if israel and not kept:                      # Israel acts: the level rules read it
        return dict(out, family='strike', claims=['strike']) if area and _STRIKE.search(head) else None
    if israel and not re.search(r"hezbollah|hizballah|حزب الله|الحزب", head, re.I):
        return None                              # Israel keeps the army out: not this subject
    if not (blast or kept or late or not_strike or (got_in and area)):
        return None
    out['blast'] = blast
    for claim, on in (('kept_out', kept), ('delayed', late), ('got_in', got_in), ('not_strike', not_strike), ('no_target', _TARGET_NO.search(head)),
                      ('car', _CAR.search(head)), ('depot', _DEPOT.search(head)), ('sabotage', _SABOTAGE.search(head)), ('probe', _PROBE.search(head))):
        if on:
            claims.append(claim)
    # "Hezbollah denies explosion in munitions warehouse" says the opposite of "weapons were stored there".
    for claim in [c for c in claims if c in ('depot', 'car', 'sabotage', 'kept_out', 'delayed') and _denied(head, _at(c, head))]:
        claims.remove(claim)
        if claim == 'depot':
            claims.append('no_depot')
    if blast and _ACCIDENT.search(head) and 'depot' not in claims and 'car' not in claims:
        claims.append('accident')
    if not blast and not kept and not late and not got_in and not area:
        return None
    return dict(out, family='site')


_MARKS = {'accident': _ACCIDENT, 'depot': _DEPOT, 'no_depot': _DEPOT, 'car': _CAR, 'sabotage': _SABOTAGE, 'not_strike': _rx(_NOT_STRIKE.pattern, _DENIED_LATER.pattern), 'strike': _STRIKE,
          'kept_out': _KEPT_OUT, 'delayed': _DELAYED, 'got_in': _GOT_IN, 'probe': _PROBE, 'no_target': _TARGET_NO, 'plot': _PLOT, 'no_plot': _NO_PLOT, 'explosives': _FOUND}


def _this_year_out(head, when):
    """The headline without this year's own date, so "Dec 28, 2026" is not an old year."""
    year = (when or datetime.now(timezone.utc)).year
    return re.sub(r'\b%d\b' % year, ' ', head)


# ── Keeping a week of reports ───────────────────────────────────────────
def report(headline, url, when, outlet, outlet_name=''):
    """The report to keep, or None. Only the text is kept: state() reads it again with today's rules."""
    if not when or not read(headline, outlet_name or outlet, when):
        return None
    return {'title': str(headline)[:220], 'url': str(url or ''), 'pub': when.isoformat(), 'outlet': str(outlet),
            'outlet_name': str(outlet_name or outlet), 'own': bool(_L5.own_date(url, when))}


def _when(item):
    try:
        dt = datetime.fromisoformat(str(item.get('pub')).replace('Z', '+00:00'))
        return dt if dt.tzinfo else dt.replace(tzinfo=timezone.utc)
    except ValueError:
        return None


def _same(text):
    return re.sub(r'\W+', ' ', str(text or '').lower()).strip()[:90]


def keep(kept, new, now=None):
    """This scan's reports plus the kept ones, one per outlet and headline, 7 days at most.
    Over MOST_KEPT, the newest stay, and so do the oldest 20 and the newest four of each side's claim:
    on Dec 30 2026 the first reports had been pushed out."""
    now = now or datetime.now(timezone.utc)
    out = {}
    for item in list(kept or []) + [n for n in new if n]:
        when = _when(item) if isinstance(item, dict) else None
        if not when or not now - timedelta(days=DAYS) <= when <= now + timedelta(hours=6):
            continue
        key = (_L5._newsroom(item.get('outlet')), _same(item.get('title')))
        if key not in out or (item.get('own') and not out[key].get('own')):
            out[key] = item
    rows = sorted(out.values(), key=lambda i: i['pub'], reverse=True)
    if len(rows) <= MOST_KEPT:
        return rows
    stay, count = {id(i) for i in rows[-20:]}, {}
    for i in rows:
        r = read(i.get('title'), i.get('outlet_name') or i.get('outlet'), _when(i))
        for claim in r['claims'] if r and _news(i) else ():
            key = (claim, r['by'].get(claim, ''), bool(i.get('own')))
            count[key] = count.get(key, 0) + 1
            if count[key] <= 4:
                stay.add(id(i))
    room = MOST_KEPT - len(stay)
    for i in rows:
        if room > 0 and id(i) not in stay:
            stay.add(id(i))
            room -= 1
    return [i for i in rows if id(i) in stay]


# ── What the page says ──────────────────────────────────────────────────
# In the order in which the page names them.
WHO = {'army': 'the Lebanese army', 'judiciary': 'the judiciary', 'government': 'the Lebanese state', 'israel': 'Israel', 'foreign': 'a foreign official', 'hizballah': 'Hizballah', 'source': 'an unnamed source', 'lawmaker': 'a Lebanese lawmaker', '': ''}
# claim: (what is said, order on the page). "%s" is not used, so a headline's words never enter the text.
SAID = {
    'event': 'There was an explosion.',
    'accident': 'A fire or a fault caused it.',
    'depot': 'Weapons or explosives were stored there.',
    'no_depot': 'No weapons were stored there.',
    'car': 'A car bomb or a rigged vehicle exploded.',
    'sabotage': 'It was a secret operation or sabotage.',
    'not_strike': 'It was not an Israeli strike.',
    'strike': 'It was an Israeli strike.',
    'no_target': 'It was not an attempt to kill someone.',
    'kept_out': 'The state was kept from the site.',
    'delayed': 'The state was let into the site late.',
    'got_in': 'State experts entered the site.',
    'probe': 'The state opened an investigation.',
    'plot': 'There is a plot to kill Lebanese officials.',
    'no_plot': 'There is no plot to kill Lebanese officials.',
    'explosives': 'The state found or seized explosives.',
}
_ORDER = ('event', 'probe', 'got_in', 'kept_out', 'delayed', 'depot', 'no_depot', 'accident', 'car', 'sabotage', 'not_strike', 'strike', 'no_target', 'plot', 'no_plot', 'explosives')
_CUES = {'depot', 'no_depot', 'car', 'sabotage', 'kept_out', 'delayed', 'not_strike'}
LABELS = ('confirmed', 'claimed', 'not confirmed')
_FINAL = _rx(r"\b(?:confirm\w*|conclud\w*|final|results? show\w*|tests? show\w*|prove[sd]?|found traces|determin\w+)\b", r"تؤكد|يؤكد|أكد\S*|نتائج|نتيجة|أثبت\S*|خلص\S*")      # not a first statement
_FACTS = ('event', 'explosives', 'probe', 'kept_out', 'delayed', 'got_in')      # two newsrooms confirm these; a cause is only claimed

# Dated facts, each with a public source. They leave the page when their last day passes.
TRUCK_UNTIL = '2027-03-31'
BACKGROUND = (
    {'date': '2026-10-05', 'until': TRUCK_UNTIL, 'for': ('site', 'found', 'plot'), 'source': 'The National', 'url': 'https://www.thenationalnews.com/news/mena/2026/10/15/hezbollah-claims-ownership-of-explosive-laden-vehicle-seized-by-lebanese-army/',
     'text': 'On Oct 5, 2026 the state stopped a truck with hundreds of kilograms of explosives on the road to Beirut. Hizballah later said that the load was its own and was meant for Israeli forces. It denied a plan to kill anyone in Lebanon.'},
)


def _news(item):
    return not _L5._telegram(item.get('outlet'), item)


def _rooms(items, news=True):
    return {_L5._newsroom(i['outlet']) for i in items if not news or _news(i)}


def _names(items, most=3):
    seen = {}
    for i in items:
        if _news(i):
            seen.setdefault(_L5._newsroom(i['outlet']), i.get('outlet_name') or i['outlet'])
    names = list(seen.values())[:most]
    return names[0] if len(names) == 1 else ', '.join(names[:-1]) + ' and ' + names[-1] if names else ''


def _rows(items, most=4):
    rows, seen = [], set()
    for i in items:
        room = _L5._newsroom(i['outlet'])
        if _news(i) and room not in seen:
            seen.add(room)
            rows.append({'title': i['title'], 'url': i['url'], 'source': i.get('outlet_name') or i['outlet'], 'published': i['pub']})
    return rows[:most]


def _join(names, most=4):
    names = [n for i, n in enumerate(names) if n and n not in names[:i]][:most]
    return names[0] if len(names) == 1 else ', '.join(names[:-1]) + ' and ' + names[-1] if names else ''


def _holds(rows):
    """One newsroom needs its own link and date. Else two newsrooms with their own words."""
    return any(i['own'] for i in rows) or (len(_rooms(rows)) >= 2 and len({_same(i['title']) for i in rows}) >= 2)


def _claims(items, family):
    """One row per claim: what is said, who says it, the label, the reports. Telegram posts do not count here."""
    by = {}
    for i in items:
        r = i['read']
        if r['question'] or not _news(i):
            continue
        for c in r['claims'] + (['event'] if r['blast'] else []):
            by.setdefault(c, {}).setdefault('rumor' if r['rumor'] and c != 'event' else r['by'].get(c, ''), []).append(i)
    out = []
    for claim, voices in by.items():
        voices = {who: rows for who, rows in voices.items() if _holds(rows)}
        if not voices:
            continue
        rows = sorted((i for v in voices.values() for i in v), key=lambda i: i['pub'], reverse=True)
        two = len(_rooms(rows)) >= 2 and len({_same(i['title']) for i in rows}) >= 2
        named = [w for w in WHO if w and w in voices]
        if claim in _FACTS and two and set(voices) != {'rumor'}:
            label, who, note = 'confirmed', _names(rows), ''
        elif named:
            # An outlet that repeats a side's words in its own voice is not one more witness for the cause.
            names = [WHO[w] if w != 'source' else 'an unnamed source in ' + _names(voices[w], 2) for w in named]
            if claim in ('depot', 'car', 'sabotage', 'strike') + _ACTS and '' in voices:
                names.append(_names(voices[''], 2))
            label, who, note = 'claimed', _join(names), ''
        elif claim in _FACTS and set(voices) != {'rumor'}:
            label, who, note = 'claimed', _names(rows), 'One outlet reports this.'
        else:
            label, who = 'not confirmed', _names(rows)
            note = 'The reports call it possible, not proved.' if set(voices) == {'rumor'} else 'The headline names no source.'
        final = [i['read']['by'][claim] for i in rows if i['read']['by'].get(claim) in _STATE_VOICE and _FINAL.search(i['title']) and not re.search(r'preliminar|initial|أولي', i['title'], re.I)]
        out.append({'claim': claim, 'final': _join([WHO[w] for w in WHO if w in final]), 'says': SAID[claim] if not (family == 'found' and claim == 'car') else 'The state found a car bomb or a rigged vehicle.',
                    'who': who[:1].upper() + who[1:], 'label': label, 'note': note, 'outlets': len(_rooms(rows)), 'reports': _rows(rows), 'last': rows[0]['pub']})
    denied = _has(out, 'not_strike')
    for c in out:
        if c['claim'] == 'strike' and denied and denied[0]['label'] == 'claimed':
            c['note'] = denied[0]['who'] + (' deny it.' if ' and ' in denied[0]['who'] else ' denies it.')
    out.sort(key=lambda c: (LABELS.index(c['label']), _ORDER.index(c['claim'])))
    return out


def _two(items):
    """Two newsrooms, one of them not on Telegram, two different texts, one with its own link and date."""
    return (len(_rooms(items, news=False)) >= 2 and any(_news(i) for i in items) and len({_same(i['title']) for i in items}) >= 2
            and any(i['own'] for i in items))


def _day(iso):
    d = datetime.fromisoformat(iso)
    return d.strftime('%b ') + str(d.day)


def _has(claims, *names):
    return [c for c in claims if c['claim'] in names]


def _voices(rows):
    return rows[0]['who'] if rows else ''


def _say(voice, text):
    """"Hizballah says that ..." or "The army and Hizballah say that ..."."""
    many = ' and ' in re.sub(r'^An unnamed source in .*$', '', voice)
    return '%s %s that %s.' % (voice, 'say' if many else 'says', text)


def _cause_line(claims):
    acc, dep = _has(claims, 'accident'), _has(claims, 'depot')
    car, sab = _has(claims, 'car'), _has(claims, 'sabotage')
    bits = []
    for rows, text in ((acc, 'that a fire or a fault caused it'), (dep, 'that weapons or explosives were stored there'),
                       (_has(claims, 'no_depot'), 'that no weapons were stored there'), (car, 'that a car bomb exploded'), (sab, 'that it was a secret operation')):
        if rows:
            v = _voices(rows)
            if rows[0]['label'] == 'not confirmed':
                bits.append('%s reported %s. This is not confirmed.' % (v, text))
            else:
                bits.append(_say(v, text[5:]))
    return ' '.join(bits)


def _targets(has_plot, now):
    """Who could be a target. Only for reports of stored weapons or a rigged vehicle."""
    truck = now.date().isoformat() <= TRUCK_UNTIL
    return [('Israeli forces. Hizballah said that the explosives in the truck of Oct 5, 2026 were for use against them.' if truck else
             'Israeli forces. Hizballah says that its weapons are for use against them.'),
            "Inside Lebanon, officials who push for disarmament would have the most to fear. This is Asifah's reading, not a report.",
            'This page also has reports of a plot against Lebanese officials. They do not prove a link to this place.' if has_plot else
            'No report that this page reads names a target.']


def _site(items, area, has_plot, now):
    claims = _claims(items, 'site')

    def has(*n):
        return _has(claims, *n)
    blast = [i for i in items if i['read']['blast']]
    where = area or 'Lebanon'
    beirut = 'Beirut' in where
    out, access = has('kept_out', 'delayed'), has('got_in')
    let_in = access and (not out or max(c['last'] for c in access) >= max(c['last'] for c in out))
    settled = [c for c in has('depot', 'car', 'sabotage', 'accident', 'strike') if c['final']]
    if settled:
        short = 'Explosion in %s: the state names a cause' % where
        answer = _say(settled[0]['final'][:1].upper() + settled[0]['final'][1:], {'depot': 'weapons or explosives were stored there', 'car': 'a car bomb exploded', 'sabotage': 'it was a secret operation',
                                         'accident': 'a fire or a fault caused it', 'strike': 'it was an Israeli strike'}[settled[0]['claim']])
        if out:
            answer += ' The larger question is why the state could not check at once.'
    elif blast:
        short = 'Explosion in %s: the cause is not confirmed' % where
        answer = 'Nobody has proved what exploded.' + (' The larger question is why the state could not check at once.' if out else '')
    else:
        short = 'The state was kept from a site in %s' % where
        answer = 'The state could not inspect a site in %s. So it cannot say what is inside.' % where
    detail = _cause_line([c for c in claims if c not in settled])
    if has('not_strike'):
        detail += ' ' + _say(_voices(has('not_strike')), 'it was not an Israeli strike')
    if out and let_in:
        detail += ' Reports said that the state was kept out at first. Later reports say that state experts entered the site.'
    elif out:
        detail += ' %s reported that the state was kept from the site.' % _voices(out)
    why, targets, store = [], [], has('depot', 'car')
    if store:
        why.append(('If it was a weapons store, it stood under people\'s homes.' if beirut else 'If it was a weapons store, the people who live near were at risk.')
                   + ' Heat, a fault or a mistake can set off a store like this.')
        targets = _targets(has_plot, now)
    if out:
        why.append('Who controls the site matters as much as the cause. Until the state can inspect it, every cause stays a claim.' if blast else
                   'Who controls the site is the point. A state that needs consent to enter does not control the place.')
    elif blast and not access:
        why.append('What the state may inspect, and how fast, shows how much control it has in this area.')
    why.append('It touches the main dispute in Lebanon. The government wants all weapons under the state. Hizballah refuses to give up its weapons.')
    if store or out:
        why.append('Beyond Lebanon: Israel could use proof of a store as a reason to strike %s again. Countries that support the Lebanese army look at whether it can enter such sites.' % ('Beirut' if beirut else 'there'))
    watch = (['What the army engineers found: traces of explosives, or only of a fire.'] if blast else []) + [
        'Whether the judge gets the samples.' if has('probe', 'delayed') else 'Whether the state can work at the site without conditions.',
        'Whether anyone official names a target, or a second store is found.',
        'Whether Israel names the place as a weapons store. That can come before a strike.']
    return dict(kind='site', short=short, answer=answer, detail=detail.strip(), claims=claims, why=why, targets=targets, watch=watch)


def _found(items, area):
    claims = _claims(items, 'found')
    where = area or 'Lebanon'
    what = 'a rigged vehicle' if _has(claims, 'car') else 'explosives'
    return dict(kind='found', short='The state found %s in %s' % (what, where), answer='The Lebanese state found %s in %s, %s reported.' % (what, where, _names(items)), claims=claims,
                why=['Someone moved or hid explosives, and the state found them. That shows a real plan or a real supply route. It also shows that the state can stop one.',
                     'The question is what they were for: Israeli forces, or a target inside Lebanon. The amount, the route and the owner answer it.',
                     'Beyond Lebanon: explosives often come through Syria. A new load shows that the route still works.'],
                watch=['Who the state names as the owner, and who claims the load.', 'Where the load was going, and whether anyone names a target.', 'More seizures on the same road or border crossing.'])


def _plot(items, area):
    claims = _claims(items, 'plot')
    denied = _has(claims, 'no_plot')
    answer = 'Reports speak of a plot to kill Lebanese officials.' if _has(claims, 'plot') else 'Reports of a plot against Lebanese officials are denied.'
    if denied and _has(claims, 'plot'):
        answer += ' %s denies it.' % _voices(denied)
    return dict(kind='plot', short='Reports of a plot against Lebanese officials', answer=answer, claims=claims,
                why=['Killings of officials started some of the worst crises in Lebanon. Even a report can stop cabinet meetings, court work and votes.',
                     'The question is who would gain, and what decision the officials were about to make.',
                     'Beyond Lebanon: a killing could stop the work on disarmament and the talks with Israel.'],
                watch=['A statement from the army or the judge with names or arrests.', 'Officials who move, cancel travel or get more guards.', 'Whether a second outlet names its source.'])


def _live(items):
    """Is this group an event for the page?"""
    def rooms_with(*c):
        return _rooms([i for i in items if set(c) & set(i['read']['claims']) and not i['read']['question']])
    if not _two(items):
        return False
    blast = [i for i in items if i['read']['blast']]
    if blast and _two(blast):
        cued = [i for i in items if _CUES & set(i['read']['claims'])]
        if len(_rooms(cued)) < 2:
            return False
        # two outlets call it a strike and nobody denies it: the level rules read it
        return not (len(rooms_with('strike')) >= 2 and not rooms_with('not_strike', 'accident', 'depot', 'car'))
    kept = [i for i in items if {'kept_out', 'delayed'} & set(i['read']['claims'])]
    return _two(kept)


def _event_rows(rows):
    """The rows of one site without older stories that only share the place, the time of the event, and
    whether older rows were cut.
    On Dec 28 2026 one story of Dec 23 joined, and the card said "Dec 23 to Dec 28"."""
    blasts = sorted((i for i in rows if i['read']['blast']), key=_when)
    if not blasts:
        return rows, min(_when(i) for i in rows), False
    oldest = blasts[0]
    while True:                         # a few reports, then a day of silence, then the event
        cut = next((n for n in range(1, len(blasts)) if _when(blasts[n]) - _when(blasts[n - 1]) >= timedelta(hours=24)), 0)
        if not cut or len(_rooms(blasts[:cut], False)) * 5 > len(_rooms(blasts[cut:], False)):
            break
        blasts = blasts[cut:]
    # The event starts where a second newsroom reports it within six hours.
    start = next((_when(i) for i in blasts if len(_rooms([b for b in blasts if timedelta(0) <= _when(b) - _when(i) <= timedelta(hours=6)], False)) >= 2), _when(blasts[0]))
    return [i for i in rows if _when(i) >= start], start, blasts[0] is not oldest


# The first reports of an event are the first to leave the store. So each scan keeps when the event at a
# site started and when it was last reported ("starts" in the store), and the next scan goes on from there.
# This one had started before the store kept starts. Al Jazeera, Dec 28 2026: three blasts in Beirut's suburbs.
KNOWN_STARTS = {'beirut': {'first': '2026-12-27T22:20:00+00:00', 'last': '2026-12-30T22:56:00+00:00'}}


def _started(zone, first, cut, starts):
    """The start of the event: the remembered one when today's reports go on from it."""
    old = (starts or {}).get(zone) or KNOWN_STARTS.get(zone)
    try:
        was, last = (datetime.fromisoformat(old[k]) for k in ('first', 'last'))
    except (TypeError, KeyError, ValueError):
        return first
    return was if not cut and was < first <= last else first


def remember(starts, card, now=None):
    """The starts to store for the next scan. Takes them out of `card`. The start of a card that is
    off for a scan is kept for 7 days."""
    since = ((now or datetime.now(timezone.utc)) - timedelta(days=DAYS)).isoformat()
    return dict({z: s for z, s in (starts or {}).items() if str(s.get('last')) >= since}, **card.pop('starts', {}))


def _day_noon(when):
    """Noon in Beirut on the day of the event. Every reader's own clock then shows that day."""
    day = (when + _L5.BEIRUT_WINTER).replace(hour=12, minute=0, second=0, microsecond=0)
    return day - _L5.BEIRUT_WINTER


def state(kept, now=None, starts=None):
    """What the page shows, or {'on': False}. `kept` is keep()'s list, `starts` what the last scan
    gave back as 'starts'."""
    now = now or datetime.now(timezone.utc)
    items = []
    for i in kept or []:
        r = read(i.get('title'), i.get('outlet_name') or i.get('outlet'), _when(i))
        if r:
            items.append(dict(i, read=r))
    items.sort(key=lambda i: i['pub'], reverse=True)
    events = []
    plot = [i for i in items if i['read']['family'] == 'plot']
    plotted = _two([i for i in plot if 'plot' in i['read']['claims']])
    # A site: its reports are joined by area. Beirut and its southern suburbs are one area here.
    zone = lambda a: 'beirut' if 'Beirut' in a else a
    site = [i for i in items if i['read']['family'] in ('site', 'strike')]
    groups = {}
    for i in site:
        if i['read']['area']:
            groups.setdefault(zone(i['read']['area']), []).append(i)
    if groups:
        main = max(groups, key=lambda z: len(_rooms(groups[z])))
        # A town that no rule knows is not Beirut. Its report joins the main event outside Beirut, if there is one.
        towns = max((z for z in groups if z != 'beirut'), key=lambda z: len(_rooms(groups[z])), default='')
        for i in site:
            if not i['read']['area']:                                       # "the blast site", no place named
                groups.setdefault(towns if main == 'beirut' and _TOWN.search(i['title']) else main, []).append(i)
    elif site:
        groups[''] = site
    for z, rows in groups.items():
        rows.sort(key=lambda i: i['pub'], reverse=True)
        if not any(i['read']['family'] == 'site' for i in rows) or not _live(rows):
            continue
        # A strike report counts here only near the event: within a day of its first report.
        site_rows, first, cut = _event_rows([i for i in rows if i['read']['family'] == 'site'])
        first = _started(z, first, cut, starts)
        rows = [i for i in rows if i in site_rows or i['read']['family'] == 'strike' and -timedelta(hours=6) <= _when(i) - first <= timedelta(hours=18)]
        if not _live(rows):
            continue
        areas = [i['read']['area'] for i in rows if i['read']['area']]
        area = max(sorted(set(areas)), key=lambda a: (areas.count(a) + (100 if 'suburbs' in a and areas.count(a) >= 2 else 0))) if areas else ''
        events.append((rows, dict(_site(rows, area, plotted, now), area=area, first_seen=first, zone=z)))
    found = {}
    for i in items:
        if i['read']['family'] == 'found':
            found.setdefault(i['read']['area'], []).append(i)
    if len(found) == 2 and '' in found:                                     # one place named, one report without a place
        other = next(a for a in found if a)
        found = {other: sorted(found[other] + found[''], key=lambda i: i['pub'], reverse=True)}
    for area, rows in found.items():
        if _two(rows):
            events.append((rows, dict(_found(rows, area), area=area)))
    if plotted:
        events.append((plot, dict(_plot(plot, ''), area='')))
    if not events:
        return {'on': False, 'level_effect': 'none', 'version': __version__}
    out = []
    begun = {}
    for rows, ev in events:
        # first_report is the day of the event in Beirut. The first reports of a blast after midnight
        # there still have the date of the day before in UTC and in America.
        first, last = ev.pop('first_seen', None) or min(_when(i) for i in rows), max(_when(i) for i in rows)
        day = _day_noon(first)
        if ev.get('zone'):
            begun[ev['zone']] = {'first': first.isoformat(), 'last': last.isoformat()}
        ev.pop('zone', None)
        ev.update(first_seen=first.isoformat(), last_seen=last.isoformat(), first_report=day.isoformat(), last_report=max(last, day).isoformat(), outlets=len(_rooms(rows)), reports=_rows(rows, 8))
        ev['background'] = [{k: b[k] for k in ('date', 'text', 'source', 'url')} for b in BACKGROUND
                            if ev['kind'] in b['for'] and now.date().isoformat() <= b['until']]
        out.append(ev)
    out.sort(key=lambda e: e['last_report'], reverse=True)
    out.sort(key=lambda e: ('site', 'plot', 'found').index(e['kind']))
    top = out[0]
    return {'on': True, 'short': top['short'], 'answer': top['answer'], 'detail': top.get('detail', ''), 'starts': begun, 'line': '%s. %s' % (top['short'].split(':')[0], top['answer']), 'watch': top['watch'][0], 'events': out,
            'first_report': top['first_report'], 'last_report': top['last_report'],
            'level_effect': 'none', 'level_note': 'This card sets no level. It tells what is known, and who says it.',
            'fades': 'The card leaves the page when no outlet has reported on this for 7 days.', 'version': __version__}

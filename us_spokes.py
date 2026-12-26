"""
us_spokes.py -- Asifah Analytics -- SHARED MODULE (byte-identical on all 5 backends)
v1.1.0 -- 26 December 2026 (Portuguese words, for Brazil's line only)

ONE READER FOR EVERY US SPOKE.

Writes spoke:us:<country> for spoke_wheel_reader (and so the GPI) from the
articles a tracker has ALREADY fetched. No fetches of its own, no extra scans.

WHY IT EXISTS (the Dec 24 2026 check of the US wheel)
  * Israel, Taiwan, Japan, Pakistan and Saudi Arabia were on the US wheel at
    the country's OWN level, because no tracker wrote a US reading.
  * A US arms sale and a US air strike looked the same: a lit line and a
    number. Pressure and support are different facts for the reader.
  * Several lit lines named no headline.

WHAT IT READS
  An item counts only when one headline, or one sentence of its text, names
  BOTH the United States and the country. The item is then sorted into threads:

    PRESSURE   strikes     US strikes or raids there
               under_fire  attacks on US forces or sites there
               penalties   sanctions, tariffs, visa bans
               friction    threats, demands or accusations between the two
    SUPPORT    arms        weapons sales, military aid
               forces      US troops, bases, exercises, defence pacts
               money       loans, trade deals, aid, sanctions relief
    TALKS      talks       mediation, negotiations, visits
    PULLBACK   pullback    troops leaving, aid ending
    MIGRATION  migration   deportations and migration enforcement (neither help nor threat by itself)

  A thread is LIVE when two or more separate outlets carry it.

THE LEVEL (Rachel's rule, Dec 21 2026, through level_gate.rule_level)
  Volume alone tops out at L2. L3 needs US strikes or attacks on US forces on
  2+ outlets, or two live PRESSURE threads. L4 needs strikes on 3+ outlets and
  a second live pressure thread. Support, talks and pullback never lift a line
  above L2 by themselves: L3 on the site's ladder means confrontation.
  A line is lit only with a real headline behind it (title and outlet).

WHAT IT HANDS THE PAGE
  lean        pressure | support | talks | pullback | migration | mixed | ''
  plain       one plain sentence for the general reader
  top_signal  <Country>: "headline" (Outlet)
  signal_url  the link behind that headline
  why         why the relationship matters (written by the tracker's config)

PUBLIC API
  update(country, items, node_class, why, ...)  -> payload (built and saved)
  build(country, items, ...)                    -> payload (pure, no I/O)
  enrich(payload, country, items, ...)          -> payload with the same
      fields added to a spoke another tracker already grades. keep_level=True
      leaves a tracker's own corroborated level alone (Cuba, Ukraine).

Every function fails quietly: a spoke problem must never stop a scan.

COPYRIGHT (c) 2025-2026 Asifah Analytics. All rights reserved.
"""

import json
import os
import re
from datetime import datetime, timezone, timedelta
from email.utils import parsedate_to_datetime
from urllib.parse import urlparse

VERSION = '1.1.0'      # Dec 26 2026: Portuguese words, for Brazil's lines only (LOCAL)
SPOKE_TTL = 30 * 3600          # scans run every ~12h; the reader's own 24h gate judges staleness
MAX_AGE_DAYS = 10
VOLUME_FOR_L2 = 5
SHOWN = 140                    # how much of a headline the page shows
CAP = 4

PRESSURE = ('strikes', 'under_fire', 'penalties', 'friction')   # plus 'forces' where hostile=True
SUPPORT = ('arms', 'forces', 'money')
ALL_THREADS = PRESSURE + SUPPORT + ('talks', 'pullback', 'migration')

# ── Who is named ────────────────────────────────────────────────────────
# "US" is case-sensitive so it never matches the pronoun.
_US_CASED = (r"(?<![A-Za-z$.])U\.?S\.?A?\.?(?![A-Za-z$])(?!\s+(?:dollars?|Open|Masters|News)\b)"
             r"|\bABD\b|\bABŞ\b|\bEUA\b|\bSUA\b|\bJAV\b|\bASV\b|\bEE\.?\s?UU\b|\bEEUU\b|\bEU amenaza\b|\bMỹ\b"
             r"|США|САЩ|АҚШ|ΗΠΑ|ԱՄՆ")
_US_WORDS = (
    r"(?<!latin )(?<!south )(?<!north )(?<!central )\bamericans?\b(?! (?:university|college|airlines|football))"
    r"|\bunited states\b|\bwashington\b(?!\s+(?:post|times|examiner|institute|state|nationals|commanders))"
    r"|\btrump\b|\bwhite house\b|\bal.?udeid\b|\bal dhafra\b|\bain al.?asad\b|\bcamp lemonnier\b|\bpentagon\b|\bexim bank\b|\bstate department\b|\brubio\b|\bhegseth\b|\bwitkoff\b"
    r"|\bcentcom\b|\bafricom\b|\bsouthcom\b|\bindopacom\b|\beucom\b|\btom barrack\b|\bmorgan ortagus\b|\bmassad boulos\b"
    r"|\bestados unidos\b|\bestadounidenses?\b|\bcasa blanca\b|\bétats-unis\b|\betats-unis\b|\bam[ée]ricaine?s?\b"
    r"|\bamerika\w*|\bamerykańsk\w*|\bamerikai\b|\begyesült államok\b|\bvašingt\w*|\bwaszyngton\w*"
    r"|трамп\w*|вашингтон\w*|американ\w*|пентагон\w*|αμερικαν\w*|ουάσι[νγ]γκτον|τραμπ|թրամփ|վաշինգտոն"
    r"|أمريك|أميرك|امريك|اميرك|واشنطن|ترامب|ترمب|البنتاغون|سنتكوم|الولايات المتحدة|آمریکا|امریکا|امریکہ|ترامپ|ٹرمپ|واشنگتن"
    r"|ארה[\"״”']?ב|אמריק|וושינגטון|טראמפ|הבית הלבן|פנטגון|hoa kỳ|अमेरिका|अमेरिकी|ट्रंप|वॉशिंगटन|वाशिंगटन"
    r"|米国|日米|在日米軍|米軍|米大統領|トランプ|アメリカ|美国|美國|特朗普|川普|华盛顿|미국|트럼프|mareykan\w*|maraykan\w*")
US_RX = re.compile('(?:%s)|(?i:%s)' % (_US_CASED, _US_WORDS))

# Country words, in the languages the trackers read. Used for the country the
# spoke is about AND, on every other line, as "somebody else is meant here".
WORDS = {
    # Middle East
    'iraq': r"\biraqi?s?\b|\bbaghdad\b|\berbil\b|\bkata'?ib hi?ezb\w*|\bkata.?ib hezbollah\b|\bkataeb hezbollah\b|\bkurdistan region\b|العراق|بغداد|أربيل|عراق|ırak|irak\b|עיראק|ирак\w*",
    'syria': r"\bsyrian?s?\b|\bdamascus\b|\bsharaa\b|\bsdf\b|سوريا|سورية|السوري|دمشق|الشرع|سوریه|suriye\w*|סוריה|сири\w*|\bsiria\b|\bsyrie\b",
    'yemen': r"\byemeni?s?\b|\bhouthis?\b|\bsana'?a\b|\bhodeidah\b|\bansar ?allah\b|اليمن|الحوثي\w*|صنعاء|الحديدة|یمن|חות'?ים|תימן|йемен\w*|хусит\w*",
    'uae': r"\buae\b|\bemirat\w+|\babu dhabi\b|\bdubai\b|الإمارات|الامارات|أبوظبي|دبي|امارات|איחוד האמירויות|оаэ|эмират\w*|\bbae\b",
    'lebanon': r"\blebanon\b|\blebanese\b|\bbeirut\b|(?<!kataib )(?<!kata'ib )(?<!kataeb )\bhe[sz]bollah\b|\bhi[zs]bullah\b|لبنان|اللبناني\w*|بيروت|حزب الله(?! العراق)|לבנון|חיזבאללה|ביירות|\bliban\w*|ливан\w*|\blíbano\b|lübnan",
    'egypt': r"\begypt\b|\begyptians?\b|\bcairo\b|\bsisi\b|\bel-sisi\b|مصر(?!ف|ع|ي? ?رفي)|القاهرة|السيسي|מצרים|mısır|егип\w*|\begipto\b|\bégypt\w*",
    'qatar': r"\bqatari?s?\b|\bdoha\b|\bal.?udeid\b|قطر(?!ات|ة)|الدوحة|العديد|קטאר|\bkatar\w*|катар\w*",
    'oman': r"\bomani?s?\b|\bmuscat\b|\bsalalah\b|\bduqm\b|عمان|عُمان|مسقط|עומאן|оман\w*|\bumman\b",
    'saudi_arabia': r"\bsaudi\w*|\briyadh\b|\bmohammed bin salman\b|\bmbs\b|السعودي\w*|الرياض|عربستان|סעודיה|ערב הסעודית|suudi|саудовск\w*|эр-рияд\w*",
    'israel': r"\bisraeli?s?\b|\bjerusalem\b|\bidf\b|\beisenkot\b|\bnetanyahu\b|إسرائيل\w*|اسرائيل\w*|الاحتلال|اسرائیل|ישראל\w*|אייזנקוט|נתניהו|צה[\"״”]ל|israil|израил\w*",
    'gaza': r"\bgazan?s?\b|\bhamas\b|\bpalestin\w+|\bwest bank\b|غزة|حماس|فلسطين\w*|עזה|חמאס",
    'iran': r"\biranians?\b|\biran\b|\btehran\b|\birgc\b|\bhormuz\b|\bislamic republic\b|إيران\w*|ايران\w*|طهران|هرمز|الحرس الثوري|ایران|تهران|سپاه|איראן|иран\w*|\birán\b",
    'libya': r"\blibyan?s?\b|\btripoli\b|\bbenghazi\b|\bhaftar\b|\bdbeibah\b|ليبيا|الليبي\w*|طرابلس|بنغازي|حفتر|الدبيبة|libye\w*|\blibia\b|ливи\w*",
    'jordan': r"\bjordanians?\b|\bamman\b|الأردن\w*|עמאן|ירדן", 'kuwait': r"\bkuwait\w*|الكويت", 'bahrain': r"\bbahrain\w*|\bmanama\b|البحرين",
    # Europe and the Caucasus
    'russia': r"\brussian?s?\b|\bkremlin\b|\bmoscow\b|\bputin\w*|росси\w*|российск\w*|москв\w*|кремл\w*|путин\w*|روسيا|الروسي\w*|موسكو|روسیه|rusya\w*|\brusia\b|\brosj\w*|\brosyjsk\w*|רוסיה|русия",
    'ukraine': r"\bukrain\w+|\bkyiv\b|\bzelensk\w+|украин\w*|україн\w*|киев\w*|أوكرانيا|ukrayna|ucrania",
    'turkey': r"\bturkey\b|\bturkish\b|\bt[üu]rkiye\w*|\bankara\b|\berdo[gğ]an\w*|\bfidan\b|تركيا|التركي\w*|أنقرة|أردوغان|ترکیه|טורקיה|турци\w*|анкар\w*|τουρκ\w*",
    'greece': r"\bgreece\b|\bgreeks?\b|\bathens\b|\bmitsotakis\b|\bsouda\b|\balexandroupoli\w*|ελλάδ\w*|ελλην\w*|αθήνα\w*|μητσοτάκη\w*|σούδα\w*|αλεξανδρούπολη\w*|yunan\w*|греци\w*",
    'cyprus': r"\bcyprus\b|\bcypriots?\b|\bnicosia\b|\bchristodoulides\b|κύπρ\w*|κυπρια\w*|λευκωσία\w*|kıbrıs|قبرص",
    'poland': r"\bpoland\b|\bpolish\b|\bpoles\b|\bwarsaw\b|\bnawrocki\w*|\btusk\w*|\bpolsk\w*|\bpolski\w*|\bwarszaw\w*|польш\w*",
    'lithuania': r"\blithuanian?s?\b|\bvilnius\b|\blietuv\w*|\bvilni\w*|\bpabrad\w*|литв\w*|\blitw\w*",
    'latvia': r"\blatvian?s?\b|(?<![a-z])riga\b|\blatvij\w*|\brīg\w*|латви\w*",
    'estonia': r"\bestonian?s?\b|\btallinn\w*|\beesti\w*|эстони\w*",
    'romania': r"\bromanian?s?\b|\bbucharest\b|\bromâni\w*|\bbucurești\b|\bkog[ăa]lniceanu\b|\bdeveselu\b|румын\w*",
    'bulgaria': r"\bbulgarian?s?\b|\bsofia\b|\bradev\b|българ\w*|софия|радев\w*|болгар\w*",
    'hungary': r"\bhungar\w+|\bbudapest\w*|\borb[áa]n\w*|\bmagyar\w*|венгр\w*",
    'finland': r"\bfinland\b|\bfinnish\b|\bhelsinki\w*|\bstubb\w*|\bsuom\w+|финлянд\w*",
    'moldova': r"\bmoldovan?s?\b|\bchi[sș]in[ăa]u\b|\bmaia sandu\b|\bsandu\b|\btransnistri\w*|\brepublica moldova\b|молдав\w*|молдов\w*|кишин\w*|приднестров\w*",
    'belarus': r"\bbelarus\w*|\bminsk\b|\blukas[h]?enk\w*|беларус\w*|белорус\w*|минск\w*|лукашенк\w*|białoru\w*",
    'uk': r"\bbritain\b|\bbritish\b|\bunited kingdom\b|(?<![a-z])u\.?k\.?(?![a-z])|\blondon\b",
    'greenland': r"\bgreenland\w*|\bnuuk\b|\bpituffik\b|\bkalaallit\w*|\bgrønland\w*|\binatsisartut\b|гренланд\w*|\bgroenlandia\b|\bgroenland\b",
    'denmark': r"\bdenmark\b|\bdanish\b|\bcopenhagen\b|\bdanmark\w*|\bdansk\w*|\bfolketing\w*",
    'armenia': r"\barmenian?s?\b|\byerevan\b|\bpashinyan\w*|\btripp\b|հայաստան\w*|երևան\w*|փաշինյան\w*|армен\w*|армян\w*|ереван\w*|пашинян\w*|ermenistan\w*",
    'azerbaijan': r"\bazerbaijan\w*|\bazeris?\b|\bbaku\b|\baliyev\w*|\bzangezur\b|azərbaycan\w*|\bbakı\w*|əliyev\w*|азербайджан\w*|баку|алиев\w*",
    'kazakhstan': r"\bkazakhs?\w*|\bastana\b|\btokayev\w*|казахстан\w*|қазақстан\w*|астан\w*|токаев\w*",
    # Asia
    'china': r"\bchina\b|\bchinese\b|\bbeijing\b|\bxi jinping\b|китай\w*|китайск\w*|الصين|الصيني\w*|بكين|چین|中国|中國|北京|çin\b|סין|중국",
    'taiwan': r"\btaiwan\w*|\btaipei\b|\bpla threat\b|台湾|台灣|臺灣|台北|대만",
    'japan': r"\bjapan\b|\bjapanese\b|\btokyo\b|\bokinawa\b|日本|東京|日米|在日|일본",
    'india': r"\bindian?s?\b(?! ocean)|\bnew delhi\b|\bdelhi\b|\bmodi\b|\bjaishankar\b|भारत\w*|मोदी|दिल्ली",
    'pakistan': r"\bpakistani?s?\b|\bislamabad\b|\basim munir\b|\bshehbaz\b|پاکستان\w*|اسلام آباد|باكستان",
    'afghanistan': r"\bafghan\w*|\bkabul\b|\btaliban\w*|\bbagram\b|افغان\w*|طالبان|کابل|أفغان\w*",
    'vietnam': r"\bviet ?nam\w*|\bhanoi\b|\btô lâm\b|\bto lam\b|việt nam|hà nội",
    'philippines': r"\bphilippines?\b|\bfilipinos?\b|\bmanila\b|\bmarcos\b|\bpilipinas\b|\bluzon\b",
    'dprk': r"\bnorth korean?\b|\bdprk\b|\bpyongyang\b|\bkim jong\b|북한|朝鮮|朝鲜",
    'south_korea': r"\bsouth korean?s?\b|\bseoul\b|한국|서울|韓国",
    # Africa
    'somalia': r"\bsomalia\b|\bsomalis?\b|\bmogadishu\b|\bal.?shabaab\b|\bpuntland\b|\bisis.somalia\b|soomaaliya\w*|muqdisho|الصومال\w*|مقديشو",
    'sudan': r"(?<!south )\bsudan\b|(?<!south )\bsudanese\b|\bkhartoum\b|\brsf\b|\bburhan\b|\bhemedti\b|\bdarfur\b|السودان\w*|الخرطوم|الدعم السريع|البرهان|دارفور|soudan\w*",
    'mali': r"\bmali\b(?! war memorial)|\bmalians?\b|\bbamako\b|\bgo[iï]ta\b|\bjnim\b|\bmalien\w*|مالي(?!ة|ا)|باماكو",
    'burkina_faso': r"\bburkina\w*|\bburkinab[eè]\w*|\bouagadougou\b|\btraor[eé]\b|بوركينا",
    'drc': r"\bdrc\b|\bcongo(?:lese)?\b|\bkinshasa\b|\bgoma\b|\bm23\b|\btshisekedi\b|\brdc\b|الكونغو",
    'car': r"\bcentral african republic\b|\bbangui\b|\btouad[ée]ra\b|\bcentrafrique\b|\bcentrafricain\w*|\bthe CAR\b|أفريقيا الوسطى",
    'rwanda': r"\brwandan?s?\b|\bkigali\b|\bkagame\b|رواندا", 'mozambique': r"\bmozambi[qc]\w+|\bmaputo\b|\bcabo delgado\b",
    'ghana': r"\bghanaian?s?\b|\bghana\b|\baccra\b|\bmahama\b", 'cote_d_ivoire': r"\bivory coast\b|\bc[ôo]te d['’]ivoire\b|\bivorian\w*|\bivoirien\w*|\babidjan\b|\bouattara\b",
    'niger': r"\bniger\b|\bnigerien\w*|\bniamey\b|النيجر", 'ethiopia': r"\bethiopian?s?\b|إثيوبيا", 'chad': r"\bchadian?s?\b|تشاد",
    # Americas
    'cuba': r"\bcuban?s?\b|\bcubanos?\b|\bcubanas?\b|\bhavana\b|\bla habana\b|\bd[íi]az-canel\b|\bguant[áa]namo\b|куб[аеуы]\b",
    'venezuela': r"\bvenez\w+|\bcaracas\b|\bmaduro\b|\bdelcy\b|\bmachado\b|\bpdvsa\b|\bcitgo\b|венесуэл\w*",
    'mexico': r"\bmexic\w+|\bméxico\b|\bmexicanos?\b|\bsheinbaum\b", 'canada': r"\bcanad\w+|\bottawa\b|\bcarney\b",
    'panama': r"\bpanam\w+|\bpanamá\b|\bmulino\b", 'colombia': r"\bcolombi\w+|\bbogot[áa]\b|\bde la espriella\b|\bcatatumbo\b", 'brazil': r"\bbrazil\w*|\bbrasil\w*|\blula\b",
    'argentina': r"\bargentin\w+|\bmilei\b|\bbuenos aires\b", 'chile': r"\bchile\b|\bchilen\w+|\bsantiago\b|\bkast\b",
    'peru': r"\bperu\b|\bperú\b|\bperuvian\w*|\bperuan\w+|\blima\b|\bchancay\b", 'bolivia': r"\bbolivi\w+|\bla paz\b|\brodrigo paz\b",
    'paraguay': r"\bparaguay\w*|\basunci[óo]n\b|\bpeña\b", 'honduras': r"\bhondur\w+|\btegucigalpa\b|\basfura\b|\bsoto cano\b",
    # v1.0.2 (Dec 26 2026): Haiti, El Salvador and the Dominican Republic
    'haiti': r"\bha[iï]ti(?:an|ans|en|ens|enne|ennes)?\b|\bhait[íi]\b|\bhaitian[oa]s?\b|\bport-au-prince\b|\bpuerto pr[íi]ncipe\b|\bfils-aim[ée]\b",
    'el_salvador': r"\bel salvador\b|\bsalvadoran?s?\b|\bsalvadore[ñn][oa]s?\b|\bsalvadorian?s?\b|\bsalvadorien\w*|\bsan salvador\b|\bbukele\b|\bcecot\b",
    'dominican_republic': r"\bdominican republic\b|\bdominicans?\b(?! (?:order|friars?|sisters?|nuns?|university))|\brep[úu]blica dominicana\b|\bdominican[oa]s?\b|\br[ée]publique dominicaine\b|\bdominicain\w*|\bsanto domingo\b(?! de los)|\babinader\b",
}
_RX = {k: re.compile(v, re.I) for k, v in WORDS.items()}

# v1.1.0 (Dec 26 2026): words that count for one country only. Brazil's reports are in
# Portuguese, and "americano" or "acordo" must not change any other country's line.
_PT = {
    'penalties': r"(?i:\btarifa[s]?\b|\bdut(?:y|ies)\b(?! free)|\bsurcharges?\b|\btarifa[çc]o\b|\bsobretaxa\w*|\btaxa(?:ção|cao|r|m)\b|\bsan[çc](?:ões|oes|ão|ao)\b|\bsanciona\w*|\bembarg\w+|\bmagnitsky\b|\bse[çc][ãa]o 301\b|\bcota[s]? (?:de|para|da) (?:carne|a[çc][úu]car)\w*"
                 r"|\b(?:suspende|pro[íi]be|restringe|limita|bloqueia|veta|barra)\w*\b[\w\s,]{0,30}\b(?:importa\w+|exporta\w+|compras?|carnes?|frigor[íi]fico\w*|soja|minerais|terras raras|vistos?)\b"
                 r"|\borganiza[çc](?:ões|oes|ão|ao) terroristas?\b|\bfac[çc](?:ões|oes) (?:como )?terroristas\b)",
    'friction': r"(?i:\bamea[çc]\w+|\bpression\w+|\bpress[ãa]o\b|\bcritica\w*|\bcr[íi]ticas?\b|\bacus(?:a|am|ou|a[çc]\w+)\b|\bretalia\w*|\breciprocidade\b|\brepudia\w*|\brejeita\w*|\brebate\w*|\bingerência\b|\bingerencia\b|\binterven[çc][ãa]o\b|\bsoberania\b|\bcontesta\w*|\bimpasse\b)",
    'money': r"(?i:\binvest(?:e|em|iu|ir|imentos?)\b|\bacordos? (?:comercia\w+|de com[ée]rcio|tarif[áa]rio\w*|minera\w+|sobre minerais)\b|\bterras raras\b|\bminerais cr[íi]ticos\b|\bfinancia\w*|\bf[áa]bricas?\b|\bexporta(?:m|ção|cao|ções|coes|r)?\b|\bcom[ée]rcio\b"
             r"|\b(?:retira|suspende|reduz|derruba|zera|elimina|isenta)\w*\b[\w\s]{0,30}\b(?:tarifa[s]?|tarifa[çc]o|sobretaxa[s]?)\b)",
    'talks': r"(?i:\breuni(?:ão|ao|ões|oes|ram|r)\b|\bre[úu]nem?(?:-se)?\b|\bencontr(?:o|a|am|ou)\b|\bnegocia\w*|\bconvers(?:a|am|ou|as)\b|\bembaixador\w*|\bvisit(?:as?|ar|ará|ou|am)\b|\btelefon\w+|\bdi[áa]logo\b|\bagr[ée]ment\b|\bc[úu]pula\b)",
    'arms': r"(?i:\b(?:compra|vend\w+|entrega|fornec\w+)\b[\w\s]{0,30}\b(?:ca[çc]as?|m[íi]sseis|armas|helic[óo]pteros|blindados)\b)",
    'forces': r"(?i:\bexerc[íi]cios? (?:militar\w*|conjunto\w*|nava\w+)\b|\b(?:tropas|militares|soldados) (?:dos EUA|norte-american\w+|american\w+)\b)",
    'migration': r"(?i:\bdeport\w+|\bimigrantes?\b|\bimigra[çc][ãa]o\b)",
}
_PT_FALL = r"\b(?:ca(?:em|i|iu|[íi]ram)|despenc\w+|recu(?:a|am|ou|aram)|diminu\w+|encolhe\w*)\b"
_PT_RISE = r"\b(?:recorde|cresc\w+|sobe\w*|dispara\w*|aument\w+|amplia\w*)\b"
_PT_RELIEF = r"\b(?:retira|suspende|reduz|derruba|zera|elimina|isenta|revoga)\w*\b[\w\s]{0,30}\b(?:tarifas?|tarifa[çc]o|sobretaxas?|san[çc](?:ões|oes))\b"
LOCAL = {
    'brazil': {
        'us': r"\bnorte-?american[oa]s?\b|(?<!sul-)(?<!sul )(?<!latino-)(?<!latino )(?<!pan-)(?<!pan)\bamerican[oa]s?\b|\bcasa branca\b|\bustr\b|\bgreer\b",
        'home': r"\bembraer\b|\bitamaraty\b|\bplanalto\b|\bcomando vermelho\b|\bred command\b|\bfirst capital command\b",
        'threads': _PT, 'relief': _PT_RELIEF, 'fall': _PT_FALL, 'rise': _PT_RISE,
    },
}
_LOCAL_US = {c: re.compile('(?:%s)|(?i:%s|%s)' % (_US_CASED, _US_WORDS, v['us'])) for c, v in LOCAL.items()}
_LOCAL_HOME = {c: re.compile(WORDS[c] + '|' + v['home'], re.I) for c, v in LOCAL.items()}
_LOCAL_THREADS = {c: {k: [re.compile(p)] for k, p in v['threads'].items()} for c, v in LOCAL.items()}
_LOCAL_RELIEF = {c: re.compile(v['relief'], re.I) for c, v in LOCAL.items()}
_LOCAL_FALL = {c: (re.compile(v['fall'], re.I), re.compile(v['rise'], re.I)) for c, v in LOCAL.items()}


def trade_falls(country, unit):
    """'Exports to the US fall' is not support (for a country with its own words)."""
    down, up = _LOCAL_FALL.get(country) or (None, None)
    return bool(down and down.search(unit) and not up.search(unit))


def home_rx(country):
    """The words that name this country on its own line."""
    return _LOCAL_HOME.get(country) or _RX.get(country)


def us_rx(country):
    return _LOCAL_US.get(country) or US_RX


# v1.0.1: a place that carries a country's name without being that country. On
# the first live run a ship hit in the Gulf of Oman put US strikes on Oman.
_ELSEWHERE = re.compile(
    r"\b(?:gulf|sea|golfo?|golfe|mar) (?:of |de |d['’])(?:oman|om[áa]n|mexico|m[ée]xico|mexique|japan|jap[óo]n)\b"
    r"|\b(?:new|nuevo) m[ée]xico\b|خليج ع[ُ]?مان|بحر ع[ُ]?مان|العاصمة (?:الأردنية )?عم[ّ]?ان|دریای عمان|خلیج عمان|מפרץ עומאן"
    r"|\b(?:lebanon|peru|cuba|mexico|panama city),? (?:(?:pa|tenn|ind|ill|mo|ore|n\.?h|n\.?y|conn|ky|ohio|fla?)\b\.?"
    r"|pennsylvania|tennessee|indiana|illinois|missouri|oregon|new hampshire|new york|connecticut|kentucky|florida)"
    r"|\blebanon county\b", re.I)


def _placed(text):
    """The text with those place names blanked, for matching only."""
    return _ELSEWHERE.sub(' there ', text)

# Greenland's story runs through Copenhagen, Lebanon's and Gaza's through Israel:
# these pairs are never treated as "somebody else is meant".
_SAME_STORY = {'greenland': ('denmark',), 'israel': ('gaza',), 'armenia': ('azerbaijan',),
               'azerbaijan': ('armenia',)}

# ── What is happening ───────────────────────────────────────────────────
_NATION = (r"(?i:israel\w*|iran\w*|russia\w*|turk\w*|saudi\w*|chin\w*|houthi\w*|pakistan\w*|ukrain\w*|"
           r"emirati|coalition|jordan\w*|egypt\w*|indian?|syrian?|iraqi?)")
_USN = r"(?:U\.?S\.?|USA|United States|Americans?|CENTCOM|AFRICOM|(?:U\.?S\.? )?Africa Command|Central Command|Pentagon|SOUTHCOM)"
_HIT = (r"(?i:air ?strikes?|drone strikes?|strikes?|raids?|bomb(?:s|ed|ing|ings)?|bombardments?|"
        r"missile attacks?|drone attacks?|air raids?)")
_BASE = r"(?i:troops?|forces|soldiers|personnel|bases?|embassy|consulate|warships?|service members?|marines|airbase|air base)"

_THREAD_SRC = {
    'strikes': [
        r"%s(?:['’]s)?:?(?:[\s\-]+(?!%s\b)[\w'’]+){0,3}?[\s\-]+%s\b(?! action| capab| group| force)" % (_USN, _NATION, _HIT),
        r"\b%s by (?:the )?%s\b" % (_HIT, _USN),
        r"(?i:غار[ةات]+ (?:ال)?[أا]م[ير]+ك\w*|ضرب[ةات]+ (?:ال)?[أا]م[ير]+ك\w*|قصف (?:ال)?[أا]م[ير]+ك\w*|حمل[هة] آمریکا|תקיפה אמריקאית|"
        r"ataques? (?:aéreos? )?(?:de EE\.?\s?UU|estadounidenses?)|bombardeos? (?:de EE\.?\s?UU|estadounidenses?)|"
        r"(?:EE\.?\s?UU\.?|EEUU|Estados Unidos)\s+bombarde\w+|frappes? américaines?|удар\w* США|американск\w+ удар\w*|ABD(?:'nin)? (?:hava )?saldırı\w*)",
    ],
    'under_fire': [
        r"(?i:attack|drone|rocket|missile|strike|target|hit|fire)\w*(?:[\s\-]+[\w'’]+){0,4}?[\s\-]+(?i:on|at|against|targeting|targets?|hits?)\s+(?:the |a )?(?:U\.?S\.?|American)[\s\-]+%s" % _BASE,
        r"(?:U\.?S\.?|American)[\s\-]+%s(?:[\s\-]+[\w'’]+){0,3}?[\s\-]+(?i:attacked|targeted|hit by|under (?:fire|attack)|struck|shelled)" % _BASE,
        r"(?i:al.?udeid|al dhafra|ain al.?asad)(?:[\s\-]+[\w'’]+){0,3}?[\s\-]+(?i:attack\w*|targeted|struck|hit)",
        r"(?i:استهداف (?:قاعدة|قوات|السفارة) ?[أا]?ل?[أا]?م[ير]+ك\w*)",
    ],
    'penalties': [r"(?i:\bsanction(?:s|ed|ing)?\b|\bblacklist\w*|\bde-?certif(?:y|ies|ied|ication)\b|\bdescertific\w+|\btariffs?\b|\btrade war\b|\bvisa (?:ban|restriction)s?\b|\btravel ban\b|"
                  r"\bterror(?:ist)? (?:list|designation)\b|\bembargo\b|\bblockade\b|\bexport controls?\b|\bassets? (?:freeze|frozen)\b|"
                  r"\bfuel blockade\b|عقوبات|رسوم جمركية|تحریم|סנקציות|מכסים|санкци\w*|пошлин\w*|\bsanciones\b|\baranceles\b|\bbloqueo\b|"
                  r"\bdroits de douane\b|\byaptırım\w*|\bsankcj\w*|\bcła\b|κυρώσεις|制裁|関税|关税|關稅|प्रतिबंध|टैरिफ|\btarifas\b)"],
    'friction': [r"(?i:\bthreat(?:en|ens|ened|ening|s)?\b|\bultimatum\b|\bdemand(?:s|ed|ing)?\b|\bpressur(?:e|es|ed|ing)\b|\bcoerc\w+|"
                 r"\bwarn(?:s|ed|ing)?\b(?! (?:citizens|americans|against travel|systems?|shots?|radars?|network))|\bslam(?:s|med)?\b|\bcondemn(?:s|ed|ing)?\b|\baccus(?:e|es|ed|ing)\b|"
                 r"\brebuk\w+|\bsummon(?:s|ed)?\b|\breject(?:s|ed)?\b|\bviolat\w+|\binvasion\b|\binvade\b|\bannex\w*|\bnot for sale\b|\b51st state\b|\bmilitary (?:action|options?)\b|\btake over\b|\btakeover\b|\b(?:possible|potential|plan\w*|prepar\w+|options?|threat\w*|consider\w*|weigh\w*|mull\w*)\b[\w\s]{0,24}\b(?:strikes?|attacks?|raids?|invasion)\b|"
                 r"يهدد|تهديد|تحذر|تحذير|يدين|تدين|ضغوط|تهدید|هشدار|איום|מאיים|угро\w+|требу\w+|осужда\w+|\bamenaza\w*|\bcondena\w*|\bpresi[óo]n\b|"
                 r"\bmenac\w+|\btehdit\w*|\bgroź\w+|απειλ\w+|धमकी)"],
    'arms': [r"(?i:\b(?:arms|weapons?|missiles?|fighter|jets?|aircraft|drones?|helicopters?|radars?|patriot|f-?(?:16|15|35)|himars|sidewinder|javelin|"
             r"air defen[cs]e|(?:missile|ballistic|early) (?:warning|defen[cs]e)|defen[cs]e)\b[\w\s\-,$'.’]{0,30}\b(?:sales?|deals?|packages?|purchases?|deliver\w*|transfers?|approv\w*|systems? deal|equipment)\b|"
             r"\b(?:approv|clear|sell|suppl|send|deliver|buy|order)\w*\b[\w\s\-,$'’.]{0,40}\b(?:missiles?|fighter jets?|weapons?|arms|helicopters?|warplanes?|air defen[cs]es?|howitzers?|tanks|(?:missile|ballistic|early) (?:warning|defen[cs]e))\b|"
             r"\bf-?35s?\b|\bs-?400s?\b|\bmilitary (?:aid|assistance|equipment|financing)\b|\bsecurity assistance\b|\bforeign military (?:sale|financing)s?\b|\barms (?:sale|package|deal)s?\b|"
             r"صفقة (?:أسلحة|سلاح|صواريخ)|مساعدات عسكرية|بيع أسلحة|סיוע (?:ה)?ביטחוני|עסקת נשק|военн\w+ помощ\w*|поставк\w+ оружия|\bventa de armas\b|"
             r"\bsilah satış\w*|εξοπλισ\w+|軍售|军售|武器売却|\bsprzedaż broni\b)"],
    'forces': [r"(?:U\.?S\.?|American|USA)[\s\-]+(?i:%s|military|army|navy|air force|carriers?|bombers?|destroyers?)" % _BASE,
               r"(?i:\bjoint (?:military |naval |maritime |air )?(?:exercises?|drills?|patrols?|sails?|training|operations?|raid)\b|\bmilitary (?:exercises?|drills|bases?|access)\b|"
               r"\b(?:defen[cs]e|security|military) (?:deal|pact|agreement|cooperation agreement|guarantee)s?\b|\bdeploy(?:s|ed|ment|ments|ing)?\b|\b(?:troops|marines|soldiers|warships?|carriers?|bombers?) (?:head|arriv|sent|mass|land|mov|gather|surg|built?d)\w*|\bbattlegroup\b|\bbright star\b|\bbalikatan\b|\bal.?udeid\b|\bal dhafra\b|\bsouda\b|\bpituffik\b|\bbagram\b|\bintelligence (?:operations?|sharing|deal|flights?|cooperation)\b|\bsurveillance (?:flights?|drones?|support)\b|\bdrones?\b[\w\s]{0,30}\bbase\b|"
               r"قوات [أا]م[ير]+ك\w*|القوات الأ?ا?م[ير]+ك\w*|قاعدة عسكرية|مناورات|\bejercicios militares\b|\btropas\b|американск\w+ (?:войск\w*|военн\w*)|\bwojsk\w* (?:usa|amery\w*)|\btatbikat\w*|\bameryka\w+ żołnierz\w*|\bJAV kari\w*|\bASV karav\w*|\bUSA sõdur\w*|αμυντικ\w+ (?:συνεργασ|συμφων)\w*|在日米軍|米軍|美军|美軍)"],
    'money': [r"(?i:\binvest(?:s|ment|ments|ing|ors?)?\b|\bloans?\b|\bgrants?\b|\bfinanc(?:e|es|ing)\b|\btrade (?:deal|agreement|pact|accord)s?\b|"
              r"\b(?:critical )?minerals? (?:deal|agreement|pact|partnership)\b|\bhumanitarian (?:aid|assistance)\b|\bhealth (?:agreement|deal|funding|aid)\b|\bswap line\b|\bcurrency swap\b|"
              r"\b(?:lift|eas|waiv|remov|suspend|relax|repeal|end)\w*\b[\w\s'’\-]{0,25}\b(?:sanctions|tariffs|restrictions)\b|\bsanctions relief\b|\b(?:energy|gas|lng|oil|nuclear) (?:deal|agreement)\b|"
              r"\bboeing\b|\bfunding (?:call|package|boost|for)\b|\bgranturi\b|\b(?:tungsten|uranium|lithium|copper|titanium|rare.earths?)\b[\w\s]{0,20}\b(?:deal|agreement|project|mine|stake|venture)\b|\btripp\b[\w\s]{0,25}\b(?:construct|fund|invest|launch|ratif|build)\w*|\b(?:launch|fund|build|start)\w*\b[\w\s]{0,15}\btripp\b|\b(?:u\.?s\.?|american) aid\b|رفع العقوبات|استثمار\w*|اتفاق تجاري|הסרת הסנקציות|снят\w+ санкци\w*|инвестици\w*|торгов\w+ (?:сделк\w*|соглашен\w*)|\bacuerdo (?:comercial|de minerales)\b|\b(?:levant|alivi|elimin)\w*\b[\w\s]{0,20}\b(?:sanciones|aranceles)\b|\bpr[ée]stamo\b|\binversi[óo]n\w*|"
              r"\baccord commercial\b|\bticaret anlaşma\w*|επενδύσ\w+|व्यापार समझौत\w*|निवेश|thỏa thuận thương mại|贸易协议|貿易協定)"],
    'talks': [r"(?i:\bmediat\w+|\bbroker(?:s|ed|ing)?\b|\benvoys?\b|\bnegotiat\w+|\btalks?\b(?! (?:of|about) (?:military|war|strik|invasion|action))|\bceasefire\b|\btruce\b|\bpeace (?:plan|deal|agreement|process|talks)\b|"
              r"\bframework agreement\b|\bsummit\b|\bmeets?\b|\bmet with\b|\bmeeting\b|\bvisit(?:s|ed|ing)?\b|\bdelegation\b|\bphone call\b|\bcall with\b|\bdialogue\b|\bdiscuss\w*|\bagree(?:s|d)? (?:to|on)\b|\bwork closely\b|\bcooperat\w+|\bprisoner (?:releases?|swap|deal)\b|договор[её]нност\w*|"
              r"\bnormali[sz]ation\b|مفاوضات|محادثات|وساطة|مبعوث|هدنة|لقاء|يلتقي|زيارة|مذاکرات|گفتگو|"
              r"שיחות|משא ומתן|פגישה|שליח|переговор\w*|перемири\w*|посланник\w*|встреч\w*|спецпосланник\w*|\bn[ée]goci\w+|\bdi[áa]logo\b|\breuni[óo]n\b|\bn[ée]gociation\w*|"
              r"\bpourparlers\b|\bmédiation\b|\bgörüşme\w*|\bmüzakere\w*|\brozmow\w*|\bspotkan\w*|συνάντηση\w*|συνομιλί\w+|会談|首脳会談|会谈|會談|वार्ता|मुलाकात|đàm phán)"],
    'migration': [r"(?i:\bdeport\w*|\bthird.country (?:nationals|deportees|agreement)\b|\basylum (?:deal|agreement)\b|\bmigrants?\b|\bmigraci[óo]n\b|\bmigrantes?\b|\bredadas?\b|\bICE\b(?= (?:raid|agent|detain|arrest)))"],
    'pullback': [r"(?:U\.?S\.?|American|Pentagon|Trump|Washington)(?:[\s\-]+(?!(?i:mediated|brokered|backed|led|envoy|urges?|calls?|talks?|expects?|demands?|wants?|welcomes?|and|says)\b)[\w'’]+){0,4}?[\s\-]+(?i:withdr[ae]w\w*|pull(?:s|ed|ing)? out|pull(?:s|ed|ing)? (?:its |all )?(?:troops|forces)|drawdown|leav(?:e|es|ing) (?:its )?base)",
                 r"(?i:withdraw\w*|pullout|pullback|drawdown|departure)(?:\s+[\w'’]+){0,2}?\s+(?:of |by )?(?:the )?(?:last |remaining |all )?(?:U\.?S\.?|American)\b",
                 r"(?i:\b(?:end|ends|ending|cut|cuts|cutting|halt|halts|freez\w+|suspend\w*|withhold\w*|phas\w+ out|wind\w* down|stop\w*|slash\w*|rules? out)\b(?:[\s\-]+[\w'’.]+){0,5}?[\s\-]+(?:aid|assistance|funding|military presence)\b)",
                 r"(?i:don['’]t need (?:it|(?:U\.?S\.?|american) (?:military )?aid)|انسحاب (?:القوات )?ا?ل?[أا]م[ير]+ك\w*|(?:תפסיק|יפסיק|הפסק\w*|לסיים|יסיים|קיצוץ)[^.]{0,20}סיוע|вывод\w* (?:американск\w+ )?войск\w*|\bretirada de tropas\b)"],
}
_THREADS = {k: [re.compile(p) for p in v] for k, v in _THREAD_SRC.items()}
_OWN_STRIKE = re.compile(r"%s\s+(\w+(?:\s\w+)?)\s+%s\b" % (_USN, _HIT))
_TRAVEL = re.compile(r"\btravel (?:advice|advisory|warning|alert)|\badvice on travel|\bsecurity alert\b|\bdo not travel\b"
                     r"|\bwarn(?:s|ed|ing)? (?:its |us |u\.s\. )?(?:americans|citizens|nationals|travell?ers)\b", re.I)
_MAYBE = re.compile(r"\b(?:possible|potential|planning|plans?|planned|prepar\w+|threat\w*|could|would|may|might|consider\w*|mull\w*|weigh\w*|"
                    r"options?|if|rules? out|no (?:immediate )?plans?|fears?|warns? of|posible|podr[íi]a|amenaza\w*)\b", re.I)
_TRADE = re.compile(r"\btrade (?:deal|agreement|pact|accord)|\btariffs? (?:cut|deal|relief|truce)|\b(?:slash|cut|scrap|end|reduc|eliminat|dodg)\w*\b[\w\s'’%\-]{0,25}\btariffs?\b|acuerdo comercial|accord commercial", re.I)
_SANCTION = re.compile(r"sanction|blacklist|blockade|embargo|عقوبات|санкци|sancion|bloqueo", re.I)
_RELIEF = re.compile(r"\b(?:lift|eas|waiv|remov|relax|repeal|scrap)\w*\b[\w\s'’\-]{0,30}\b(?:sanctions|tariffs?|embargo|restrictions|blockade)\b|"
                     r"\bsanctions relief\b|\b(?:sanctions|tariffs?|embargo) (?:lifted|removed|eased|waived)\b|رفع العقوبات|снят\w+ санкци|(?:levant|alivi|elimin|suspend)\w*\b[\w\s]{0,20}\b(?:sanciones|aranceles)|lev[ée]e? des sanctions", re.I)

# "somebody else is meant" is tested for every thread except these: talks name
# third parties by nature, and the strike and pullback patterns already carry
# the American subject inside them.
_NO_NEAREST = ('talks', 'pullback', 'migration')

THREAD_WORDS = {
    'strikes': 'US strikes there', 'under_fire': 'attacks on US forces or sites',
    'penalties': 'sanctions or tariffs', 'friction': 'threats, demands or accusations',
    'arms': 'weapons or military aid', 'forces': 'US troops, bases or defence pacts',
    'money': 'trade, investment or aid', 'talks': 'talks and visits', 'pullback': 'the US pulling back',
    'migration': 'deportations and migration',
}


# ── Reading one item ────────────────────────────────────────────────────
def _s(v):
    if isinstance(v, dict):
        v = v.get('name') or v.get('title') or ''
    return str(v or '').strip()


def _when(item):
    for k in ('published', 'published_at', 'publishedAt', 'pub_date', 'pubDate', 'date', 'timestamp', 'seendate'):
        raw = _s(item.get(k))
        if not raw:
            continue
        try:
            if re.match(r'^\d{8}T\d{6}Z?$', raw):
                return datetime.strptime(raw[:15], '%Y%m%dT%H%M%S').replace(tzinfo=timezone.utc)
            d = datetime.fromisoformat(raw.replace('Z', '+00:00'))
            return d if d.tzinfo else d.replace(tzinfo=timezone.utc)
        except ValueError:
            pass
        ago = re.match(r'^(\d+) (minute|hour|day|week)s? ago$', raw)
        if ago:
            return datetime.now(timezone.utc) - timedelta(**{ago.group(2) + 's': int(ago.group(1))})
        try:
            d = parsedate_to_datetime(raw)
            return d if d.tzinfo else d.replace(tzinfo=timezone.utc)
        except Exception:
            continue
    return None


_FEEDISH = re.compile(r'https?://|[?&]q=|^\S+\+\S+$|^site:|google news|^gnews|^gdelt|^rss$|^newsapi$|^brave|^news\.google|^unknown$', re.I)
_TAIL = re.compile(r'\s+[-–—|]\s+([^-–—|]{2,60})$')


def _split_title(item):
    """(headline without its publisher tail, outlet a reader would recognise)."""
    title = ' '.join(_s(item.get('title')).split())
    names = [_s(item.get(k)) for k in ('source', 'outlet', 'source_name', 'publisher', 'channel', 'feed')]
    names = [n for n in names if n]
    src = next((n for n in names if not _FEEDISH.search(n)), names[0] if names else '')
    url = _s(item.get('url') or item.get('link'))
    m = _TAIL.search(title)
    google = 'news.google' in url
    tail = m.group(1).strip() if m else ''
    if m and (google or not src or _FEEDISH.search(src) or tail.lower() == src.lower()):
        # A Google News title ends in its publisher; that name is the outlet.
        if not US_RX.fullmatch(tail):
            return title[:m.start()].strip(), tail
    if src and not _FEEDISH.search(src) and not (google and src.isupper()):
        return title, src
    host = (urlparse(url).netloc or '').lower()
    host = re.sub(r'^(www|m|amp|en|english)\.', '', host)
    if host and 'google' not in host:
        return title, host
    return title, ('Google News' if google else '')


def _sentences(text):
    t = re.sub(r'<[^>]+>', ' ', str(text or ''))[:900]
    return [x.strip() for x in re.split(r'(?<=[.!?؟。])\s+|\n+', t) if len(x.strip()) > 12]


def _nearest(rx_list, text, pos):
    best = 10 ** 6
    for rx in rx_list:
        for m in rx.finditer(text):
            d = 0 if m.start() <= pos <= m.end() else min(abs(m.start() - pos), abs(m.end() - pos))
            best = min(best, d)
    return best


_NOT_SPEAKER = re.compile(r"^(?:n|ian|ese|ish|i)?s?(?:[\s-]*(?:war|crisis|conflict|talks?|deal|truce|ceasefire|tensions?|back|align|link|support|led)|\s*[:,|–—])", re.I)


def _third_party_speaks(unit, here, others, us=None):
    """True when the line opens with another country as the one acting (v1.0.1).
    'Iran war: ...' and 'Iran-backed ...' set a scene; they do not speak."""
    first = min((m for m in (rx.search(unit) for rx in others) if m), key=lambda m: m.start(), default=None)
    if first is None or first.start() > 12 or _NOT_SPEAKER.match(unit[first.end():]):
        return False
    ours = [m.start() for m in ((us or US_RX).search(unit), here.search(unit) if here else None) if m]
    return bool(ours) and first.start() < min(ours)


def _threads_in(unit, country, others):
    """Threads present in one headline or sentence that names both sides."""
    found = set()
    here = home_rx(country)
    local = _LOCAL_THREADS.get(country) or {}
    relief = bool(_RELIEF.search(unit)) or bool(country in _LOCAL_RELIEF and _LOCAL_RELIEF[country].search(unit))
    if _TRAVEL.search(unit):
        return found
    for name, rxs in _THREADS.items():
        if name == 'penalties' and relief:
            continue
        for rx in rxs + local.get(name, []):
            hit = None
            for m in rx.finditer(unit):
                if name in _NO_NEAREST:
                    hit = m
                    break
                mid = (m.start() + m.end()) // 2
                dc = min(_nearest([here], unit, p) for p in (m.start(), mid, m.end())) if here else 0
                dt = min(_nearest(others, unit, p) for p in (m.start(), mid, m.end())) if others else 10 ** 6
                if dc <= dt:
                    hit = m
                    break
            if hit:
                found.add(name)
                break
    own = _OWN_STRIKE.search(unit)
    if own and here and here.search(own.group(1)):
        found.add('strikes')                # "after US Iraq strike"
    if 'strikes' in found and _MAYBE.search(unit) and not re.search(r'\bkill(?:s|ed)?\b', unit, re.I):
        found.discard('strikes')            # a strike that has not happened is a threat
        found.add('friction')
    if 'penalties' in found and _TRADE.search(unit) and not _SANCTION.search(unit):
        found.discard('penalties')          # tariffs named inside a trade deal
    if 'friction' in found and _third_party_speaks(unit, here, others, us_rx(country)):
        found.discard('friction')           # "Iran warns the US over its base in the UAE" is Iran and the US
    if 'money' in found and not relief and trade_falls(country, unit):
        found.discard('money')
    if 'pullback' in found:
        found -= {'arms', 'money', 'forces'}
    if 'strikes' in found or 'under_fire' in found:
        found.discard('forces')
    return found


def _ascii_share(t):
    letters = [c for c in t if c.isalpha()]
    return (sum(1 for c in letters if ord(c) < 128) / len(letters)) if letters else 0


_NOT_EN = re.compile(r"\b(?:el|la|los|las|del|en|por|con|para|una?|se|y|le|les|des|et|du|est|une|il|di|der|die|und|och|w|na|nie|si|cu|din|ir|ja|ve|bir)\b", re.I)


def _english(t):
    """Good enough to put an English headline first when there is one."""
    return (_ascii_share(t) > 0.9 and len(_NOT_EN.findall(t)) < 2
            and bool(re.search(r"\b(?:the|of|to|in|on|for|with|and|as|at|from|by|after|over|US|says|over|against)\b|U\.S\.|'s\b|’s\b", t)))


def _shows_both(text, here, us=None):
    seen = _placed(_cut(text, SHOWN))
    return bool((us or US_RX).search(seen) and here.search(seen))


def read(country, items, now=None):
    """Everything the articles say about the US and this country. Pure."""
    now = now or datetime.now(timezone.utc)
    here, us = home_rx(country), us_rx(country)
    skip = (country,) + tuple(_SAME_STORY.get(country, ()))
    others = [rx for k, rx in _RX.items() if k not in skip]
    out = {'read': 0, 'named_both': 0, 'on_topic': 0, 'undated': 0, 'old': 0,
           'outlets': {t: set() for t in ALL_THREADS}, 'items': []}
    if here is None:
        return out
    seen = set()
    for it in items or []:
        if not isinstance(it, dict):
            continue
        out['read'] += 1
        title, outlet = _split_title(it)
        key = re.sub(r'\W+', '', title.lower())[:80]
        if not key or key in seen:
            continue
        seen.add(key)
        body = ' '.join(_s(it.get(k)) for k in ('description', 'summary', 'content', 'text') if it.get(k))
        said = _placed(title)
        in_title = bool(us.search(said) and here.search(said))
        if in_title and len(title) > SHOWN:
            # v1.0.1: a Telegram post arrives as one long 'title'. Read it by the
            # sentence, and quote the sentence that names both sides, so the
            # words on the page are the words that count.
            lines = [x for x in _sentences(title) if us.search(_placed(x)) and here.search(_placed(x))]
            body = title + '. ' + body
            title = next((x for x in lines if _shows_both(x, here, us)), lines[0] if lines else title)
            said, in_title = _placed(title), bool(lines) and _shows_both(title, here, us)
        units = [said] if in_title else []
        units += [u for u in map(_placed, _sentences(body)[:6]) if us.search(u) and here.search(u)]
        if not units:
            continue
        when = _when(it)
        if when is None:
            out['undated'] += 1           # an undated item may be years old: never evidence
            continue
        if when < now - timedelta(days=MAX_AGE_DAYS):
            out['old'] += 1
            continue
        out['named_both'] += 1
        threads = set()
        for u in units:
            threads |= _threads_in(u, country, others)
        head = _threads_in(said, country, others) if in_title else set()
        if threads:
            out['on_topic'] += 1
        src = (outlet or 'unnamed').lower()
        for t in threads:
            out['outlets'][t].add(src)
        out['items'].append({'title': title, 'outlet': outlet, 'url': _s(it.get('url') or it.get('link')),
                             'when': when, 'threads': threads, 'head': head, 'in_title': in_title})
    return out


# ── Grading and words ───────────────────────────────────────────────────
def _push(hostile):
    return PRESSURE + (('forces',) if hostile else ())


def _grade(ev, alongside, hostile=False):
    live = [t for t in ALL_THREADS if len(ev['outlets'][t]) >= 2]
    n = ev['on_topic']
    hit = ev['outlets']['strikes'] | ev['outlets']['under_fire']
    pressing = [t for t in live if t in _push(hostile)]
    gate_live = [t for t in pressing if t not in ('strikes', 'under_fire')]
    if len(hit) >= 2:
        gate_live = ['kinetic'] + gate_live
    cap = 3 if alongside else CAP          # strikes made WITH the government are not coercion of it
    try:
        import level_gate
        level, basis = level_gate.rule_level(n, gate_live, len(hit), cap=cap, volume_for_l2=VOLUME_FOR_L2)
    except Exception:
        level, basis = (2 if n >= VOLUME_FOR_L2 else 1 if n else 0), 'volume only'
    if level == 1 and live:
        level, basis = 2, 'a live thread on 2+ outlets: %s' % ', '.join(live)
    if level == 1:
        for word, names in (('pressure', _push(hostile)), ('support', SUPPORT)):
            if len(set().union(*[ev['outlets'][t] for t in names])) >= 2:
                level, basis = 2, '%s on 2+ outlets, by different means' % word
                break
    if n == 0:
        level = 1 if ev['named_both'] >= VOLUME_FOR_L2 else 0
        basis = ('named together, no act reported' if ev['named_both']
                 else 'no item named the US and this country this cycle')
    return level, basis, live


def _lean(ev, live, alongside, hostile=False):
    pool = live or [t for t in ALL_THREADS if ev['outlets'][t]]
    if not pool:
        return ''
    size = lambda names: len(set().union(*[ev['outlets'][t] for t in names])) if names else 0
    push = [t for t in pool if t in _push(hostile) and not (alongside and t == 'strikes')]
    back = [t for t in pool if (t in SUPPORT and t not in _push(hostile)) or (alongside and t == 'strikes')]
    p, s = size(push), size(back)
    k, d = size([t for t in pool if t == 'talks']), size([t for t in pool if t == 'pullback'])
    m = size([t for t in pool if t == 'migration'])
    if p and s and min(p, s) * 2 >= max(p, s):
        return 'mixed'
    top = max((p, 'pressure'), (s, 'support'), (d, 'pullback'), (k * 0.9, 'talks'), (m * 0.8, 'migration'))
    return top[1]


def _join(parts):
    return ', plus '.join(p for p in parts if p)


def _plain(name, lean, ev, live, level, alongside, mediates, lines, hostile=False, who=''):
    """One plain sentence. It reports what the coverage says, never what it proves."""
    if level < 2:
        return ''
    who = who or name            # the party; `name` is the place
    if lean == 'talks' and (lines or {}).get('talks'):
        return lines['talks']
    strong = sorted(live or [t for t in ALL_THREADS if ev['outlets'][t]], key=lambda t: -len(ev['outlets'][t]))
    heard = strong + [t for t in ALL_THREADS if ev['outlets'][t] and t not in strong]
    push = [t for t in strong if t in _push(hostile)] or [t for t in heard if t in _push(hostile)]
    back = [t for t in strong if t in SUPPORT and t not in push] or [t for t in heard if t in SUPPORT and t not in _push(hostile)]
    lines = lines or {}
    if 'strikes' in strong:
        if alongside:
            return lines.get('strikes') or 'US strikes in %s are in the news, carried out alongside the government.' % name
        return 'US strikes in %s are in the news%s.' % (
            name, ', and so are threats or accusations between the two governments' if 'friction' in live else '')
    if 'under_fire' in strong:
        return 'Attacks on US forces or sites in %s are in the news.' % name
    if lines.get(lean):
        return lines[lean]
    if lean == 'mixed' and push and back:
        return 'The US is both backing and pressing %s: %s, but also %s.' % (
            who, THREAD_WORDS[back[0]], THREAD_WORDS[push[0]])
    if lean == 'pressure' and push:
        words = dict(THREAD_WORDS, forces='US troop movements nearby') if hostile else THREAD_WORDS
        return 'The US and %s are at odds, with %s in the news.' % (who, _join([words[t] for t in push[:2]]))
    if lean == 'support' and back:
        if back[:2] == ['money']:
            return 'The US and %s are doing business, with trade, investment or aid in the news.' % who
        return 'US support for %s is in the news: %s.' % (who, _join([THREAD_WORDS[t] for t in back[:2]]))
    if lean == 'pullback':
        return 'A US pullback of forces or aid from %s is in the news.' % who
    if lean == 'talks':
        return ('The US is mediating talks on %s.' if mediates else 'The US and %s are talking.') % (name if mediates else who)
    if lean == 'migration':
        return 'Deportations and migration are the US-%s story this cycle.' % re.sub('^the ', '', name)
    return ''


_BROKERED = re.compile(r'mediat|broker|envoy|sponsor|host(?:s|ed|ing)?\b|وساطة|برعاية', re.I)


def _headline(ev, live, lean, mediates=False):
    """The best headline that itself names both sides. None when there is none."""
    order = {'pressure': PRESSURE, 'support': SUPPORT, 'talks': ('talks',), 'pullback': ('pullback',), 'migration': ('migration',),
             'mixed': PRESSURE + SUPPORT}.get(lean, ALL_THREADS)

    def rank(it):
        th = it['head']
        fit = (0 if th & set(live) & set(order) else 1 if th & set(order) else 2 if th else 3)
        kin = 0 if th & {'strikes', 'under_fire'} else 1
        med = 0 if (mediates and lean == 'talks' and _BROKERED.search(it['title'])) else 1
        return (fit >= 2, kin, 0 if _english(it['title']) else 1, fit, med, 0 if it['outlet'] else 1, -it['when'].timestamp())
    pool = [i for i in ev['items'] if i['in_title'] and i['head']]
    return min(pool, key=rank) if pool else None


def _cut(t, n):
    t = ' '.join(str(t or '').split())
    if len(t) <= n:
        return t
    return t[:n].rsplit(' ', 1)[0].rstrip(' ,;:-') + '…'


def _evidence_rows(ev, live, n=3):
    rows = sorted([i for i in ev['items'] if i['in_title'] and i['head']],
                  key=lambda i: (0 if i['head'] & set(live) else 1, -i['when'].timestamp()))
    return [{'title': _cut(i['title'], 200), 'outlet': i['outlet'], 'url': i['url'],
             'published': i['when'].isoformat()} for i in rows[:n]]


def _track(lean, live, mediates):
    """A US mediation in use is a diplomatic track (the reader's v1.6.0 rule):
    shown in blue, not counted as pressure. Only where the US really mediates,
    and never while a pressure thread is live."""
    return 'diplomatic' if (mediates and lean == 'talks' and not any(t in PRESSURE for t in live)) else ''


def build(country, items, node_class='', why='', name=None, mediates=False, alongside=False,
          hostile=False, lines=None, plain_name='', lean=None, source='', now=None):
    """Build a full US spoke from a tracker's articles. Pure, no I/O.

    mediates   the US brokers talks here (Lebanon, Sudan...)
    alongside  US strikes here are made with the government's consent (Somalia)
    hostile    US forces nearby are pressure, not protection (Cuba)
    lines      a country's own plain sentence for a lean ('talks', 'support', ...)
    plain_name what the plain sentence calls the other side ('the Houthis in Yemen')
    lean       set when the caller already knows the character of the line"""
    name = name or _name(country)
    label = re.sub('^the ', '', name)
    ev = read(country, items, now)
    level, basis, live = _grade(ev, alongside, hostile)
    lean = lean or _lean(ev, live, alongside, hostile)
    top = _headline(ev, live, lean, mediates)
    if level >= 2 and not top:
        level, basis = 1, basis + '; held at L1 because no headline names both sides'
    if top:
        signal = '%s: "%s"%s' % (label, _cut(top['title'], SHOWN), (' (%s)' % top['outlet']) if top['outlet'] else '')
        confidence = 'corroborated' if any(top['head'] & {t} for t in live) else 'reported'
    elif ev['named_both']:
        signal, confidence = '%s: background mentions of the US only this cycle.' % label, 'reported'
    elif ev['read']:
        signal, confidence = 'No reporting this cycle named both the US and %s.' % name, 'no_evidence'
    else:
        signal, confidence = 'The %s tracker read no articles this cycle: unread, not calm.' % label, 'no_evidence'
    plain = _plain(name, lean, ev, live, level, alongside, mediates, lines, hostile, plain_name)
    if plain and lean == 'talks' and not mediates and not (lines or {}).get('talks') and top and _third_named(top['title'], country):
        plain = '%s is part of US talks in the news.' % (name[:1].upper() + name[1:])
    return {
        'ts': (now or datetime.now(timezone.utc)).isoformat(),
        'hub': 'us', 'country': country, 'level': level, 'basis': basis,
        'node_class': node_class, 'relationship': node_class,
        'lean': lean if level >= 2 else '', 'track': _track(lean, live, mediates) if level >= 2 else '',
        'plain': plain,
        'top_signal': _cut(signal, 220), 'signal_url': _safe_url(top['url']) if top and level >= 1 else '',
        'why': _cut(why, 240), 'items': ev['on_topic'],
        'live_threads': live, 'thread_outlets': {k: len(v) for k, v in ev['outlets'].items() if v},
        'evidence': _evidence_rows(ev, live),
        'trajectory': {'direction': 'holding', 'level': level, 'confidence': confidence},
        'read': {k: ev[k] for k in ('read', 'named_both', 'on_topic', 'undated', 'old')},
        'source': source or 'us_spokes', 'builder': 'us_spokes ' + VERSION,
    }


def _third_named(title, country):
    skip = (country,) + tuple(_SAME_STORY.get(country, ()))
    text = _placed(title)
    return any(rx.search(text) for k, rx in _RX.items() if k not in skip)


def _safe_url(u):
    u = _s(u)
    return u if re.match(r'^https?://[^\s"<>]+$', u) else ''


_NAMES = {'uae': 'the UAE', 'drc': 'the DRC', 'car': 'the CAR', 'uk': 'the UK', 'philippines': 'the Philippines',
          'dprk': 'North Korea', 'turkey': 'Türkiye', 'cote_d_ivoire': "Côte d'Ivoire",
          'dominican_republic': 'the Dominican Republic'}


def _name(country):
    return _NAMES.get(country) or str(country).replace('_', ' ').title()


def enrich(payload, country, items, keep_level=False, mediates=False, alongside=False, hostile=False,
           lines=None, plain_name='', lean=None, now=None):
    """Add lean, plain words and a sourced headline to a US spoke that another
    tracker already grades. The tracker's own level is held to what its
    headlines can back unless keep_level says it has its own corroboration."""
    try:
        p = dict(payload or {})
        b = build(country, items, mediates=mediates, alongside=alongside, hostile=hostile, lines=lines, plain_name=plain_name,
                  lean=lean, now=now)
        own = p.get('level')
        own = int(own) if isinstance(own, (int, float)) and not isinstance(own, bool) else 0
        level = max(own, b['level']) if keep_level else max(min(own, 2), b['level'])
        quoted = '"' in str(p.get('top_signal') or '')
        if level >= 2 and not keep_level and not quoted and not b['signal_url'] and not b['evidence']:
            level = 1                                   # nothing a reader could check
        if b['evidence'] and (not quoted or b['level'] >= own):
            if keep_level and p.get('top_signal') and not quoted:
                p['tracker_reading'] = p.get('top_signal')
            p['top_signal'], p['signal_url'] = b['top_signal'], b['signal_url']
        if level >= 2:
            p['lean'] = b['lean'] or lean or ''
            p['plain'] = b['plain'] or (lines or {}).get(p['lean'], '')
            if b['track'] and not p.get('track'):
                p['track'] = b['track']
        if level != own:
            p['tracker_level'] = own
        p['level'] = level
        p['live_threads'], p['builder'] = b['live_threads'], b['builder']
        if b['evidence']:
            p['evidence'] = b['evidence']
        tj = p.get('trajectory')
        if isinstance(tj, dict):
            tj = dict(tj, level=level)
            if b['evidence'] and tj.get('confidence') == 'no_evidence':
                tj['confidence'] = b['trajectory']['confidence']
            p['trajectory'] = tj
        return p
    except Exception as e:
        print('[US spokes] enrich %s skipped: %s' % (country, str(e)[:100]))
        return payload


# ── Redis (same variables as every tracker) ─────────────────────────────
def _cfg():
    url = os.environ.get('UPSTASH_REDIS_URL') or os.environ.get('UPSTASH_REDIS_REST_URL')
    tok = os.environ.get('UPSTASH_REDIS_TOKEN') or os.environ.get('UPSTASH_REDIS_REST_TOKEN')
    return (url, tok) if url and tok else (None, None)


def _cmd(args):
    url, tok = _cfg()
    if not url:
        return None
    try:
        import requests
        r = requests.post(url, headers={'Authorization': 'Bearer %s' % tok}, json=args, timeout=8)
        return r.json().get('result') if r.status_code == 200 else None
    except Exception:
        return None


def save(payload):
    """SET spoke:us:<country>, with the direction read against the last one."""
    key = 'spoke:us:%s' % payload.get('country')
    try:
        prev = _cmd(['GET', key])
        prev = json.loads(prev) if isinstance(prev, str) else (prev or {})
        was = prev.get('level') if isinstance(prev, dict) else None
        if isinstance(was, (int, float)):
            lvl = payload['level']
            payload['trajectory']['direction'] = 'expanding' if lvl > was else 'contracting' if lvl < was else 'holding'
    except Exception:
        pass
    ok = _cmd(['SET', key, json.dumps(payload, default=str), 'EX', SPOKE_TTL]) == 'OK'
    print('[US spokes] %s L%s %s (%s; %d of %d items on topic)%s' % (
        key, payload['level'], payload['lean'] or 'quiet', payload['basis'], payload['items'],
        payload['read']['read'], '' if ok else ' -- NOT SAVED'))
    return ok


def update(country, items, **cfg):
    """Build and save. Never raises: a spoke must not stop a scan."""
    try:
        p = build(country, items, **cfg)
        save(p)
        return p
    except Exception as e:
        print('[US spokes] %s skipped: %s' % (country, str(e)[:120]))
        return None

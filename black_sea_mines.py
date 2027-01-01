"""
black_sea_mines.py -- Asifah Analytics
v1.0.0 -- 1 January 2027   (the same file on the Europe and the Middle East backend)

SEA MINES IN THE BLACK SEA, read from the headline.

Mines have drifted in the Black Sea since March 2022. Ambrey counted 71 mine events in 2023, 36 in 2024, 26 in 2025
and 11 in the first ten months of 2026 (TWZ, 17 December 2026). Turkey, Romania and Bulgaria clear them together.
A found mine is common news here. A ship that hits one, or new mines in the lanes, is not.

read(headline) -> {'kind', 'level', 'where', 'by', 'says'}. kind and level:
  ship_hit  4   a trade ship hits a mine            navy_hit 4   a warship hits a mine
  laid      4   mines are laid at sea, or one side says so
  closed    3   a mine closes a strait, a port or a lane
  hurt      3   a sea mine kills or injures people, or hits a fishing boat
  threat    3   somebody threatens or plans to lay mines
  maybe     2   a ship may have hit a mine. In November 2025 two tankers "may have hit a mine": sea drones had hit them.
  found     2   a mine is found, cleared, or drifts
  talk      1   totals, patrols, the joint mine-clearing group, stocks, "the mine threat eases"
  None      0   a denial, a land mine, a mine of the World Wars, a drill, a mine in another sea, a coal mine

Sea mines off Yemen have their own scale (sea_mines.py on the Middle East backend): there a hit is 5 and a find is 3.
The two-outlet check is the caller's. Six languages: English, Ukrainian, Russian, Turkish, Romanian, Bulgarian.
No network, and nothing here raises an error.
"""

import re
import unicodedata
from datetime import datetime, timezone

__version__ = '1.0.0'

LEVEL = {'ship_hit': 4, 'navy_hit': 4, 'laid': 4, 'closed': 3, 'hurt': 3, 'threat': 3, 'maybe': 2, 'found': 2, 'talk': 1}


def _fold(t):
    """No accents: mayın = mayin, mină = mina, й = и, ї = і, ё = е."""
    t = unicodedata.normalize('NFKD', str(t or ''))
    t = ''.join(c for c in t if not unicodedata.combining(c))
    for a, b in (('\u2019', "'"), ('\u2018', "'"), ('\u02bc', "'"), ('\u201c', '"'), ('\u201d', '"'), ('\u0131', 'i')):
        t = t.replace(a, b)
    return t


def _rx(*parts):
    return re.compile('|'.join(_fold(p) for p in parts), re.I)


def _clean(headline):
    return ' '.join(_fold(headline).lower().split())


# ---- the mine ----
_M_EN = r"(?<!land )(?<!land-)\b(?:mines?|minefields?)\b(?! (?:workers?|shafts?|sites?|disaster|collapse|closure|owners?|tax))"
_M_UK = r"\bмін(?:а|и|у|ою|і|ам|ами|ах|)\b"
_M_RU = r"\bмин(?:а|ы|у|ой|е|ам|ами|ах)\b(?! (?:през|покрай|край|под|без|година|време|от|успешно|първ))|(?<!\d )(?<!\d\d )\bмин\b(?!\.)"
_M_BG = r"(?<=\bна )мина\b|\bмин(?:и|ата|ите)\b(?! (?:футбол|круиз|бар|кораб|хотел|ваканц))"
_M_TR = r"\bmayin\w*"
_M_RO = r"\bmin(?:a|ei|ele|elor)\b"
_MINE_P = r"(?:" + '|'.join((_M_EN, _M_UK, _M_RU, _M_BG, _M_TR, _M_RO)) + r")"
_MINING_P = (r"\b(?:(?:re-?)?mining|mines|mined|(?:to|may|might|could|will|would) mine) (?:of )?(?:the |entire |western |northern |southern |north-?western )*(?:black sea|sea of azov|azov|bosph?orus|danube|kerch|shipping|sea lanes?|waters|approaches|ports?|coast)|"
             r"\b(?:за)?мін(?:ує|ують|ува\w+|ов\w+)\b|\b(?:за)?минир\w+")
_MINE = _rx(_MINE_P, _MINING_P, r"\bmine-?(?:laying|sweep\w*|hunt\w*|clear\w*|counter\w*)\b|\bmcm\b|\bпротим[іи]нн\w*|\bпротивомин\w*|\b(?:роз|раз|де)м[іи]н\w+|\bdeminare\b|\bdragor\b")
# A mine that can only be a sea mine.
_NAVAL = _rx(r"\b(?:naval|sea|marine|maritime|drifting|floating|stray|anchored|moored|anti-?ship|underwater) (?:contact )?mines?\b",
             r"\b(?:морськ|морск|дреифу|плава|якорн|корабельн|котвен|донн)\w* (?:\S+ ){0,2}?м[іи]н\w*", r"\bм[іи]н\w* (?:\S+ ){0,2}?(?:дреифу|плава|у морі|в море)\w*",
             r"\bdeniz mayin\w*|\b(?:suruklenen|basibos|serseri|demirli) mayin\w*",
             r"\bmin(?:a|e|ei|ele|elor) (?:\S+ )?(?:marin\w*|navala|navale|plutito\w*|in deriva)")
_NOT_MINE = _rx(r"\b(?:friends?|colleagues?|favou?rites?) of mine\b|\b(?:gold|coal|copper|lithium|iron|salt|uranium|silver|bitcoin|crypto) min(?:e|es|ing)\b", r"\b(?:cu|pe|la|de|pentru|langa|dupa|ca) mine\b(?! marin| navale| plutit| in deriva)",
                r"\bшахт\w*")

# ---- the water ----
_WATER = _rx(r"\b(?:black sea|sea|naval|navy|marine|maritime|drifting|floating|ashore|underwater|straits?|waters|waterways?|shipping|ships?|vessels?|freighters?|bulkers?|tankers?|boats?|barges?|tugs?|dredgers?|offshore|wash(?:es|ed) (?:up|ashore)|coast\w*|shores?|beach\w*|swimmers?|"
             r"danube|bosph?orus|dardanelles|corridor|harbou?rs?|mcm|off (?:odes+a|constanta|sulina|varna|burgas|crimea|turkey|romania|bulgaria|ukraine|sevastopol|novorossiysk|istanbul))\b",
             r"\b(?:мор(?:е|я|ю|і|ем|ето)|морськ\w*|морск\w*|акватор\w*|узбереж\w*|побереж\w*|берег\w*|бряг\w*|краибреж\w*|пляж\w*|плаж\w*|кораб\w*|судн\w*|судо\w*|суховантаж\w*|сухогруз\w*|танкер\w*|балкер\w*|катер\w*|"
             r"черномор\w*|чорномор\w*|дуна\w*|босф\w*|босп\w*|флот\w*|вмс|вмф|дреиф\w*|плава\w*|пролив\w*|проток\w*|порт\w*|пристанищ\w*|води|водах|водите)\b",
             r"\b(?:karadeniz\w*|deniz\w*|gemi\w*|sileb\w*|silep\w*|tanker\w*|tekne\w*|bogaz\w*|kiyi\w*|sahil\w*|acik(?:lari|larinda|larda)|tuna|sas|plaj\w*|liman\w*)\b",
             r"\b(?:marea neagra|marii negre|mare|marin\w*|naval\w*|nav[aei]\w{0,3}|petrolier\w*|litoral\w*|plaj\w*|dunar\w*|deriva|port\w*|ape(?:le)?)\b")

# ---- whose water. _AT: the place itself. _NAMED: only the country's name. ----
_AT = {
    'ukraine': _rx(r"\b(?:odes+a\w*|izmail|chornomorsk|pivdennyi|mykolaiv|ochakiv|zatoka|snake island|vylkove|off (?:the )?(?:coast of )?ukraine|ukraine'?s? (?:coast|waters|ports?|shore)|ukrainian (?:coast|waters|ports?|shore))\b",
                   r"\b(?:одес\w*|одещин\w*|одесщин\w*|ізмаіл\w*|измаил\w*|чорноморськ\w*|очак\w*|затоц\w*|заток\w*|зміін\w*|змеин\w*|вилков\w*)\b"),
    'russia': _rx(r"\b(?:crimea\w*|sevastopol\w*|novorossii?y?sk|kerch\w*|sochi|tuapse|anapa|yalta|feodosi\w*|azov|(?:off|near) russia|russia(?:'s|n) (?:coast|waters|ports?))\b",
                  r"\b(?:крим\w*|крым\w*|севастопол\w*|новоросс?[іи]\w*|керч\w*|керчен\w*|сочи|туапсе|анап\w*|ялт\w*|азов\w*)\b|\bkirim\w*|\bsivastopol\w*|\bcrimeea\b"),
    'romania': _rx(r"\b(?:constan[tz](?:a|ei)|sulina|mangalia|midia|corbu|navodari|tulcea|vama veche|(?:off|near) (?:the )?(?:coast of )?romania|romania(?:'s|n)? (?:black sea )?(?:coast|waters|ports?|shore|beach))\b",
                   r"\b(?:ape(?:le)? (?:teritoriale )?(?:ale )?roman\w*|litoral\w*)\b|\bромания\b|\b(?:констанц\w*|сулина|румънск\w* (?:води|бряг|краибреж\w*)|румынск\w* (?:вод\w*|берег\w*|побереж\w*)|румунськ\w* (?:вод\w*|узбереж\w*))\b|\bromanya (?:kiyi|acik|sular)\w*|\bkostence\w*"),
    'bulgaria': _rx(r"\b(?:varna|burgas|shabla|kaliakra|sozopol|tsarevo|nes+ebar|ahtopol|(?:off|near) (?:the )?(?:coast of )?bulgaria|bulgaria(?:'s|n)? (?:black sea )?(?:coast|waters|ports?|shore|beach))\b",
                    r"\b(?:варн\w*|бургас\w*|шабл\w*|калиакр\w*|созопол\w*|царево|несебър|ахтопол|паша дере|камчия|българск\w* (?:морск\w* )?(?:води|бряг|краибреж\w*|пространств\w*)|болгарск\w* (?:вод\w*|берег\w*|побереж\w*))\b|\bapele bulgar\w*|\bbulgaristan (?:kiyi|acik|sular)\w*"),
    'turkey': _rx(r"\b(?:istanbul\w*|bosph?orus|dardanelles|turkish straits|igneada\w*|rumelifeneri\w*|kefken\w*|kilyos\w*|trabzon\w*|samsun\w*|sinop\w*|zonguldak\w*|rize\w*|(?:off|near) (?:the )?(?:coast of )?(?:turkey|turkiye)|(?:turkey's|turkiye's|turkish) (?:black sea )?(?:coast|waters|ports?|shore|beach))\b",
                  r"\bsile(?:'|\b)|\bbogaz(?:i|ici|lar\w*|'\w*)?\b|\b(?:босфор\w*|босфора|дарданел\w*|стамбул\w*|истанбул\w*|турецк\w* (?:вод\w*|берег\w*|побереж\w*)|турск\w* (?:води|бряг|краибреж\w*))\b|\bbosfor\w*"),
    'georgia': _rx(r"\b(?:batumi|poti|off georgia)\b|\bбатум\w*|\bпот[иі]\b"),
}
_NAMED = {
    'ukraine': _rx(r"\bukrain\w*|\bукраін\w*|\bукраин\w*|\bucrain\w*|\bukrayna\w*"),
    'russia': _rx(r"\brussia\w*|\bросі\w*|\bросс\w*|\bрус(?:ия|к)\w*|\brusia\b|\brusya\w*|\bчерноморск\w+ флот\w*|\bчорноморськ\w+ флот\w*"),
    'romania': _rx(r"\bromania\w*|\broman[aei]\b|\bromanesc\w*|\bрумун\w*|\bрумын\w*|\bрумън\w*|\bromanya\w*"),
    'bulgaria': _rx(r"\bbulgari\w*|\bбългар\w*|\bболгар\w*|\bбългария\w*|\bbulgaristan\w*"),
    'turkey': _rx(r"\bturkey\w*|\bturkiye\w*|\bturkish\b|\bturk\b|\bmsb\b|\btcg\b|\bтуреч\w*|\bтурец\w*|\bтурц\w*|\bтурск\w*|\bturci\w*|\bsas tim\w*"),
}
_BLACK_SEA = _rx(r"\bblack sea\b|\bкар[ао]дениз\b|\bkaradeniz\w*|\bчорн\w+ мор\w*|\bчерн\w+ мор\w*|\bчерно море\b|\bчерномор\w*|\bчорномор\w*|\bmar(?:ea|ii) neagr\w*|\bmarii negre\b|\bdanube\b|\bdunar\w*|\bдуна\w*|\btuna (?:nehr|agz|delt)\w*")
_ELSEWHERE = _rx(r"\b(?:hormuz|gulf of oman|persian gulf|arabian gulf|red sea|bab[ -]el|yemen\w*|houthis?|iran\w*|baltic|caspian|south china sea|taiwan\w*|aegean|mediterranean|north sea|english channel)\b",
                 r"\b(?:ормуз\w*|червон\w+ мор\w*|красн\w+ мор\w*|червено море|хусит\w*|іемен\w*|иемен\w*|іран\w*|иран\w*|балти\w*|каспи\w*)\b|\b(?:hurmuz|kizildeniz|husi\w*|ege)\b|\b(?:ormuz|marea rosie|marea baltica|houthi)\b")

# ---- what does not count ----
_LAND = _rx(r"\b(?:roads?|farm\w*|tractors?|villag\w*|fields?|schools?|gardens?|forests?|cars?|minibus|deminers?|sappers?|hectares?|anti-?(?:tank|personnel)|land ?-?mines?|square kilomet\w*)\b",
            r"\b(?:протип[іи]хотн\w*|противопехотн\w*|протитанков\w*|противотанков\w*|трактор\w*|пол(?:е|і|ях|ем|ям)|дороз\w*|дорог\w*|автомоб\w*|авто|ліс\w*|лес\w*|сел[іоа]\w{0,2}|гектар\w*|город(?:і|е)|сапер\w*|миномет\w*|міномет\w*)\b",
            r"\b(?:tarla\w*|koy\w*|arac\w*|kara mayin\w*|antipersonel)\b|\b(?:camp|drum|tractor|antipersonal|terestr\w*)\b|\b(?:пехотн\w*|нива|поле)\b")
_PAST = '|'.join(str(y) for y in range(2010, datetime.now(timezone.utc).year - 1))   # a year that is over: 2025 and before, read in 2027
_OLD = _rx(r"\b(?:world war|ww ?(?:2|ii|1|i)|wwii|second world|german-era|nazi|decades?|anniversary|history of|museum|documentary|years? (?:ago|after|later|on))\b|\b(?:in|from|of|since) (?:19\d\d|" + _PAST + r")\b",
           r"\b(?:друг\w+ світов\w*|втор\w+ миров\w*|втор\w+ световн\w*|велик\w+ отечествен\w*|часів (?:другоі|війни)|времен воины|рок[іи]в? тому|лет назад|преди години|годовщин\w*|річниц\w*)\b|\b(?:у|в|з|с|от|через) (?:" + _PAST + r")\b",
           r"\b(?:ikinci dunya|2\. dunya|dunya savasi|yil once)\b|\b(?:al doilea razboi|razboiul mondial|ani in urma)\b|\b(?:raised from the (?:bottom|seabed)|підняли з дна|подняли со дна|auctioned?|аукціон\w*)\b|три рок[иі]")
_DRILL = _rx(r"\b(?:drills?|exercises?|war ?games?|simulat\w*|training)\b|\b(?:навчан\w*|учени(?:я|е|ях|и|ето)|тренуван\w*)\b|\b(?:tatbikat\w*|egitim\w*)\b|\b(?:exerciti\w*|antrenament\w*)\b")
# "Kyiv says Russia lays mines, Moscow denies it": the denial goes, the statement stays.
_DENIES = _rx(r"(?:, |; | but | while | as )(?:\S+ ){0,3}?(?:den(?:y|ies|ied)|reject(?:s|ed)?|dismiss(?:es|ed)?|заперечу\w*|отрица\w*|отрича\w*|yalanla\w*|neaga|dezminte)\b.*$")
_NO = _rx(r"\bчи (?:\S+ )?(?:це |то )?(?:була|був|є) (?:\S+ )?м[іи]н\w*", r"\bno (?:\w+ ){0,2}mines?\b|\bnot (?:\w+ ){0,3}(?:a |by a |hit a )?(?:\w+ )?mines?\b|\b(?:free|clear) of (?:\w+ )?mines?\b|\b(?:den(?:y|ies|ied)|reject(?:s|ed)?|refut\w+|dismiss(?:es|ed)?|debunk\w*|false|fake|hoax|baseless)\b",
          r"\b(?:не (?:була|було|е|является|была|было|підривал\w*|подрывал\w*|наскак\w*|мінува\w*|минирова\w*|ставил\w*|є)|заперечу\w*|заперечи\w*|спростува\w*|спростову\w*|отрица\w*|опроверг\w*|отрича\w*|отрече|феик\w*|няма (?:данни|мин\w*)|нет мин|мін не (?:виявлено|знаидено)|мин не (?:обнаружено|наидено))\b",
          r"\b(?:yalanla\w*|mayin degil\w*|mayin (?:bulunmad|tespit edilmed)\w*|iddialar?\w* (?:\S+ ){0,6}?(?:yanit|aciklama|yalan)\w*)\b",
          r"\b(?:nu (?:sunt indicii|este|e|a fost|a lovit|au fost)|neaga|dezminte|fals|infirma)\b")

# ---- what happened ----
_TRADE = (r"(?:(?:cargo |container |merchant |commercial |civilian |dry cargo |oil |gas |grain |bulk )?(?:ships?|vessels?|tankers?|carriers?)|freighters?|bulkers?|barges?|tugs?|tugboats?|dredgers?|"
          r"судн\w*|суховантаж\w*|сухогруз\w*|корабл\w*|кораб\w*|танкер\w*|балкер\w*|барж\w*|буксир\w*|контеинеровоз\w*|теплоход\w*|земснаряд\w*|gemi\w*|silep\w*|sileb\w*|tanker\w*|nav[aei](?:i|le|lor)?|petrolier\w*|cargou\w*|vapor\w*|barja)")
_WAR_EN = r"(?:warships?|frigates?|corvettes?|destroyers?|minesweepers?|minehunters?|landing ships?|patrol (?:ship|boat|vessel)s?|navy (?:ship|vessel|boat)s?|submarines?)"
_WARSHIP = _rx(r"\b" + _WAR_EN + r"\b",
               r"\b(?:фрегат\w*|корвет\w*|тральщик\w*|тральник\w*|десантн\w+ (?:корабл|кораб)\w*|воєнн\w+ (?:корабл|судн)\w*|воен(?:ен|н\w+) (?:корабл|кораб|судн)\w*|віиськов\w+ (?:корабл|судн|катер)\w*|боиов\w+ корабл\w*|миночистач\w*)\b",
               r"\b(?:savas gemi\w*|firkateyn\w*|korvet\w*|mayin (?:avlama|arama) gemi\w*|cikarma gemi\w*)\b|\b(?:fregat\w*|corvet\w*|dragorul|nava militara|navei militare)\b")
_BUMP = r"(?:hit(?:s|ting)?|str(?:ike|ikes|uck|iking)|collid(?:es|ed) with|runs? into|ran into|damage[sd]?|sunk|sinks|sank|blown up|explod(?:es|ed)|detonat\w*|blast(?:ed)?|rocked|ablaze|catch(?:es)? fire)"
_GAP = r"(?: (?!as\b|near\b|amid\b|while\b|and\b|drones?\b|missiles?\b)[\w'-]+)"
_HIT = _rx(
    r"\b(?:" + _TRADE + r"|" + _WAR_EN + r")\b(?: (?!destroy|clear|neutrali|find|found|detect|sweep|remov)[\w'-]+){0,6}? " + _BUMP + r"\b(?! by (?:a |an )?(?:missile|drone|rocket))" + _GAP + r"{0,5}? mines?\b",
    r"\bmines? (?:[\w'-]+ ){0,2}?" + _BUMP + _GAP + r"{0,4}? (?:" + _TRADE + r"|" + _WAR_EN + r")\b", r"\bmine (?:explosion|blast)\b(?: [\w'-]+){0,4}? " + _TRADE + r"\b",
    r"\b(?:explosions?|blasts?|damage) (?:on|aboard|to) (?:[\w'-]+ ){0,8}?(?:caused by|from|due to) (?:an? )?(?:[\w'-]+ )?mine\b",
    r"\b(?:п[іо]д[іо]рв\w*|підрив\w*|подрыв\w*|наскочи\w*|натрапи\w*|напоро\w*|натолкнул\w*|налет[іе]\w*|вибухну\w*|взорва\w*) (?:\S+ ){0,3}?на (?:\S+ )?м[іи]н[іеуы]\b",
    r"\bна (?:\S+ )?м[іи]н[іеуы] (?:\S+ ){0,4}?(?:п[іо]д[іо]рв\w*|наскочи\w*|натрапи\w*|напоро\w*)",
    r"\b(?:удари\w*|натъкна\w*|взриви\w*|попадна\w*|блъсна\w*|удря\w*) (?:\S+ ){0,2}?(?:на |в |от )?(?:\S+ )?мин(?:а|и|ата)\b",
    r"\bmayina (?:\S+ )?(?:carp|dokun|degdi|isabet)\w*|\bmayin (?:\S+ )?patla\w* (?:\S+ ){0,3}?gemi\w*|\bgemi\w* (?:\S+ ){0,4}?mayin (?:\S+ )?patla\w*",
    r"\b(?:lovi\w*|atins\w*|izbit\w*|ciocni\w*|explodat\w*|avariat\w*|scufundat\w*) (?:\S+ ){0,4}?(?:de |o |intr-o |cu )*min(?:a|e)\b")
_SHIP = _rx(r"\b" + _TRADE + r"\b")
_SMALL = _rx(r"\b(?:fishing (?:boats?|vessels?)|fisherm[ae]n|trawlers?|boats?|yachts?|swimmers?|beachgoers?|tourists?|bathers?)\b|\b(?:рибал\w*|рыбак\w*|рибар\w*|плавц\w*|пловц\w*|купал\w*|відпочива\w*|отдыха\w*|турист\w*|катер\w*|лодк\w*)\b|\b(?:balikci\w*|yuzucu\w*|tekne\w*)\b|\b(?:pescar\w*|inotator\w*|turist\w*|barca)\b")
_HARM = _rx(r"\b(?:kill\w*|dead|dies?|died|deaths?|injur\w*|wound\w*|blown up|hits?|struck|strikes?|blast)\b|\b(?:загину\w*|вби\w*|поранен\w*|підірва\w*|погиб\w*|уби\w*|ранен\w*|подорва\w*|загина\w*|взрив\w*)\b|\b(?:oldu|olen\w*|yarala\w*|hayatini)\b|\b(?:mort\w*|ucis\w*|ranit\w*|murit\w*)\b")
_PERHAPS = _rx(r"\b(?:may|might|could|suspect\w*|possibl[ey]|believed|apparent\w*|reportedly|likely|probabl[ey]|feared)\b|\b(?:міг|могл[аои]|мог|мож(?:е|ливо)|имовірно|ймовірно|возможно|вероятно|предположительно|може би)\b|\b(?:olabilir|muhtemel\w*|supheli|supheleni\w*|iddia\w*|ihtimal\w*)\b|\b(?:ar fi|posibil\w*|probabil|se pare)\b|\?")

_BLAST = _rx(r"\b(?:blasts?|explosions?|explodes?|exploded|fire|вибух\w*|взрыв\w*|взрив\w*|patlama\w*|explozi\w*|explodat)\b")

_LAY_EN = r"(?:lay|lays|laid|laying|plant(?:s|ed|ing)?|deploy(?:s|ed|ing)?|plac(?:e|es|ed|ing)|sow(?:s|ed|n|ing)?|scatter(?:s|ed|ing)?|drop(?:s|ped|ping)?|releas(?:e|es|ed|ing)|seed(?:s|ed|ing)?)"
_LAID = _rx(
    r"\b" + _LAY_EN + r" (?:(?!experts?|teams?|ships?|divers?|hunters?)[\w'&.-]+,? ){0,5}?mines\b", r"\bmines? (?:[\w'-]+ ){0,2}?(?:laid|planted|deployed|placed|sown|scattered|dropped)\b",
    r"\bmine-?(?:laying)\b", r"(?<!counter)(?<!clear )\b(?:re-?)?(?:mining|mines|mined|(?:to|may|might|could|will|would) mine) (?:the |entire |western |northern |southern |north-?western )*(?:black sea|sea of azov|bosph?orus|danube|kerch|shipping|sea lanes?|waters|approaches|ports?)",
    r"\b(?:за)?мін(?:ує|ують|увати|ував|увал[аи]|уван\w+)\b|\b(?:за)?минир(?:ует|уют|ова(?:ть|л\w*|н\w*)|ат|а|аха|ане\w*)\b",
    r"\b(?:став(?:ит|ить|ят|лят|лять)|(?:скида|скину|встанов|постав|вистав|розкид|сбрасыв|сброси|установ|выстав|разбрас|хвърл|залага|заложи|поставя|пуска)\w*) (?:\S+ ){0,3}?м[іи]н\w*",
    r"\bmayin (?:\S+ )?(?:dos[eu]\w*|dok\w*|birak\w*|yerlestir\w*)|\bmayinla(?:di|yor|ma)\w*",
    r"\b(?:plasat|plaseaza|amplasat|lansat|lanseaza|minat|mineaza|aruncat|arunca) (?:\S+ ){0,3}?(?:min[ae]\w*|marea neagra)")
_THREAT = _rx(r"\b(?:threat(?:en)?(?:s|ed|ing)? to|vow\w* to|plan(?:s|ned|ning)? to|prepar\w* to|ready to|could|may|might|will|would|wants? to|considers?|intends? to)\b|\b(?:погрожу\w*|погрози\w*|планує|планують|готу\w*|хоче|хочуть|може|можуть|грозит\w*|угрожает|планирует|готов\w*|хочет|может|могут|заплаш\w*|планира|може да)\b|\b(?:tehdit\w*|planliyor\w*|hazirlan\w*|-?acak|-?ecek)\b|\b(?:ameninta\w*|planuieste|pregateste|ar putea)\b")
_CLOSED = _rx(
    r"\b(?:clos(?:es|ed|ure|ing)|shuts?|shut down|suspend\w*|halt\w*|stop(?:s|ped)?|block\w*)\b(?: [\w'-]+){0,5}? (?:bosph?orus|dardanelles|straits?|ports?|traffic|shipping|navigation|transit|corridor)\b",
    r"\b(?:bosph?orus|dardanelles|straits?|ports?|traffic|shipping|navigation|transit|corridor)\b(?: [\w'-]+){0,4}? (?:clos(?:es|ed|ure)|shuts?|suspend\w*|halt\w*|stop(?:s|ped)?|block\w*)\b",
    r"\b(?:закри\w*|закры\w*|призупин\w*|приостанов\w*|перекри\w*|перекры\w*|зупин\w*|останов\w*|затвор\w*|спря\w*)\b(?: \S+){0,5}? (?:порт\w*|проток\w*|пролив\w*|судноплавств\w*|судоходств\w*|рух\w*|движени\w*|босф\w*|корабоплаван\w*|трафик\w*|пристанищ\w*)",
    r"\b(?:порт\w*|проток\w*|пролив\w*|судноплавств\w*|судоходств\w*|рух|движени\w*|босф\w*|корабоплаван\w*|трафик\w*)\b(?: \S+){0,4}? (?:закри\w*|закры\w*|призупин\w*|приостанов\w*|перекри\w*|перекры\w*|затвор\w*|спря\w*)",
    r"\b(?:bogaz\w*|liman\w*|trafi\w*|gecis\w*)\b(?: \S+){0,5}? (?:kapat\w*|kapandi|askiya|durdur\w*)",
    r"\b(?:inchis\w*|suspenda\w*|oprit\w*|blocat\w*)\b(?: \S+){0,5}? (?:port\w*|stramto\w*|trafic\w*|navigati\w*|bosfor\w*)|\b(?:port\w*|stramto\w*|trafic\w*|navigati\w*|bosfor\w*)\b(?: \S+){0,4}? (?:inchis\w*|suspenda\w*|oprit\w*|blocat\w*)")
_REOPEN = _rx(r"\b(?:reopen\w*|resum\w*|back to normal)\b|\b(?:відкрил\w*|відновил\w*|открыл\w*|возобнов\w*|отвори\w*|възобнов\w*)\b|\b(?:yeniden acildi|acildi)\b|\b(?:redeschis\w*|reluat\w*)\b")
_TALK = _rx(r"\b(?:task (?:group|force)|mcm|team(?:s|ed)? up|joint|initiative|fewer|eases?|easing|declin\w*|downed drones|mission|patrol\w*|search(?:es|ing)? for|surveil\w*|strategy|stocks?|stockpil\w*|since (?:the )?(?:start|beginning|war|invasion|2022)|so far|starts? operations?|plans? to (?:clear|sweep)|effort|expand\w*|agree\w*|sign(?:s|ed)?)\b",
            r"\b(?:від початку|з початку|с начала|от началото|показали, як розміно\w*|показали, как размин\w*|вытеснил\w*|стратег\w*|запас\w*|патрул\w*|місі\w*|мисси\w*|не подплыв\w*|правила)\b",
            r"\b(?:gorev grubu|savasin basindan|bugune kadar|ortak)\b|\b(?:cauta\w*|supraveghea\w*|misiun\w*|stoc\w*|grup\w* operativ\w*|planul de minare|de la inceputul|verifica\w*)\b")
_FOUND = _rx(r"\b(?:clear(?:s|ed|ing|ance)?|remov\w*|destroy(?:s|ed|ing)?|neutrali[sz]\w*|defus\w*|dispos\w*|dismantl\w*|detonat\w*|sweep\w*|swept|recover(?:s|ed)?|finds?|found|discover\w*|spot(?:s|ted)?|detect\w*|washe[sd]|ashore|drift(?:s|ed|ing)?|float(?:s|ing)?|warn\w*|danger\w*|threat\w*|risks?|hazard\w*|explo\w*|alert|safe\w*)\b",
             r"\b(?:знешкод\w*|знищ\w*|вияв\w*|знаишл\w*|знаиден\w*|дреифу\w*|вин[іео]с\w*|викину\w*|підірвал\w*|небезпе\w*|загроз\w*|обезвред\w*|обезвреж\w*|уничтож\w*|обнаруж\w*|нашли|наиден\w*|опасн\w*|угроз\w*|предупре\w*|выброс\w*|вынес\w*|взрыв\w*|вибух\w*|попере\w*|розмін\w*|размин\w*)\b",
             r"\b(?:унищож\w*|откри\w*|намери\w*|намерен\w*|изплува\w*|изхвърл\w*|плаващ\w*|взрив\w*|опасност\w*|предупре\w*|засеч\w*)\b",
             r"\b(?:imha\w*|tespit\w*|bulun\w*|etkisiz\w*|alarm\w*|suruklen\w*|patlat\w*|vurdu|uyari\w*|tehlike\w*|goruldu|goruntulendi)\b",
             r"\b(?:neutraliz\w*|distrus\w*|distrug\w*|gasit\w*|descoper\w*|detonat\w*|depistat\w*|esuat\w*|deriva|plutito\w*|pericol\w*|avertiz\w*|alert\w*|aparut\w*|explod\w*|explozi\w*)\b")

_RUS = r"\brussia\w*|\bmoscow\b|\bkremlin\b|\bросі\w*|\bросс\w*|\bворог\w*|\bокупант\w*|\bрус(?:ия|к)\w*|\brusya\w*|\brusi[ai]\w*|\bрф\b"
_UKR = r"\bukrain\w*|\bkyiv\b|\bукраін\w*|\bукраин\w*|\bкиев\w*|\bкиів\w*|\bвсу\b|\bзсу\b|\bвмсу\b|\bukrayna\w*|\bucrain\w*"
_SIDE = _rx(r"(?P<russia>" + _RUS + r")|(?P<ukraine>" + _UKR + r")")
_SAYS_AFTER = r"(?:(?:'s)? (?:\S+ ){0,2}?(?:says?|said|claims?|claimed|accuses?|accused|reports?|reported|warns? that|warned that|announces?|blames?|заяв\w*|повідом\w*|сообщ\w*|обвин\w*|звинува\w*)\b|:)"
_SPEAKS = {side: _rx(r"(?:" + p + r")" + _SAYS_AFTER, r"(?:, |- )(?:" + p + r")(?:'s)?(?: \S+){0,2}? (?:says?|claims?|reports?)\b|\baccording to (?:" + p + r")")
           for side, p in (('russia', _RUS), ('ukraine', _UKR))}
_NAME = {'russia': 'Russia', 'ukraine': 'Ukraine', 'romania': 'Romania', 'bulgaria': 'Bulgaria', 'turkey': 'Turkey', 'georgia': 'Georgia'}


def about(headline):
    """Is this headline about mines at sea in the Black Sea? A denial, a drill and an old mine count too."""
    h = _clean(headline)
    if not (_MINE.search(h) or _NAVAL.search(h)) or _NOT_MINE.search(h) and not _NAVAL.search(h) or not (_WATER.search(h) or _NAVAL.search(h)):
        return False
    here = _BLACK_SEA.search(h) or any(rx.search(h) for rx in _AT.values())
    if _LAND.search(h) and not _NAVAL.search(h) and not _SHIP.search(h) and not _BLACK_SEA.search(h):
        return False
    return bool(here) or (not _ELSEWHERE.search(h) and any(rx.search(h) for rx in _NAMED.values()))


def place(headline):
    """The countries whose coast, port or strait the headline names."""
    h = _clean(headline)
    return [c for c, rx in _AT.items() if rx.search(h)]


def where(headline):
    """The countries whose water the headline places it in. A named place wins over a country's name."""
    h = _clean(headline)
    return place(headline) or [c for c, rx in _NAMED.items() if rx.search(h)]


def _kind(h):
    if _DRILL.search(h) or _OLD.search(h):
        return None
    stated = ' '.join(_DENIES.sub(' ', h).split())
    if stated != h and about(stated) and not _NO.search(stated):
        h = stated
    elif _NO.search(h):
        return None
    hit = _HIT.search(h)
    small = _SMALL.search(h)
    if hit and (_SHIP.search(h) or _WARSHIP.search(h)) and not _rx(r"\bfishing (?:boats?|vessels?)\b").search(h):
        if _PERHAPS.search(h):
            return 'maybe'
        return 'navy_hit' if _WARSHIP.search(hit.group(0)) or _WARSHIP.search(h[:hit.end()]) else 'ship_hit'
    if small and _HARM.search(h):
        return 'hurt' if not _PERHAPS.search(h) else 'maybe'
    if _SHIP.search(h) and _BLAST.search(h) and _PERHAPS.search(h) and not _rx(r"\bdrones?\b").search(h):
        return 'maybe'
    if _CLOSED.search(h) and not _REOPEN.search(h):
        return 'closed'
    laid = _LAID.search(h)
    if laid and not _rx(r"\b(?:clear\w*|remov\w*|destroy\w*|neutrali\w*|sweep\w*|знешкод\w*|обезвре\w*|уничтож\w*|знищ\w*|унищож\w*|размин\w*|розмін\w*|imha\w*|neutraliz\w*|distru\w*)\b").search(h) and not _TALK.search(h):
        before = h[max(0, laid.start() - 40):laid.end()]
        return 'threat' if _THREAT.search(before) else 'laid'
    if _TALK.search(h):
        return 'talk'
    if _FOUND.search(h):
        return 'found'
    return 'talk' if _NAVAL.search(h) else None


def read(headline):
    """What one headline reports, or None when it is not about sea mines in the Black Sea or does not count."""
    try:
        h = _clean(headline)
        if not about(h):
            return None
        kind = _kind(h)
        if not kind:
            return None
        says = [s for s in ('ukraine', 'russia') if _SPEAKS[s].search(h)]
        by = None
        if kind in ('laid', 'threat'):
            m = _LAID.search(h)
            sides = [(x.start(), x.lastgroup) for x in _SIDE.finditer(h)]
            after = _rx(r"^(?: \S+){0,3}? by (?:the )?(?:(?P<russia>" + _RUS + r")|(?P<ukraine>" + _UKR + r"))").search(h[m.end():])
            before = [s for at, s in sides if at < m.end()]
            by = after.lastgroup if after else before[-1] if before else None
            if by in says and len(set(s for _, s in sides)) == 1:
                says = [by]
            elif by in says:
                says = [s for s in says if s != by]
        return {'kind': kind, 'level': LEVEL[kind], 'where': where(h), 'by': by, 'says': says}
    except Exception:
        return None


def level(headline):
    r = read(headline)
    return r['level'] if r else 0


def names(headline, country):
    """Does the headline name this country at all? "Turkish cargo ship hits mine off Romania" names Turkey."""
    h = _clean(headline)
    return bool(_NAMED[country].search(h) or _AT[country].search(h))


def near(headline, country):
    """The reading, when the headline puts the mine in this country's water. A find may name no place at all."""
    r = read(headline)
    if not r:
        return None
    return r if country in r['where'] or (not r['where'] and r['level'] <= 2) else None


_TRIP = {'laid': 'laid', 'navy_hit': 'laid', 'ship_hit': 'hit', 'closed': 'hit', 'hurt': 'hit', 'maybe': 'found', 'found': 'found', 'threat': 'found'}


def country_events(article, fired, country, actor, ids, ship_words):
    """For the Romania and Bulgaria trackers. fired = [(actor, event id, level)] from their phrase lists.
    A headline about sea mines is read here and not by phrases: "mine destroyed off the Bulgarian coast" is no attack
    on a ship. ids = {'found': (id, level), 'hit': ..., 'laid': ...}. ship_words = the event ids for attacks on ships."""
    head = str(article.get('title') or '').split('\n')[0]
    if not about(head):
        return fired
    if not re.search(r'\bdron|\bdrone|missile|rachet|ракет|дрон', _clean(head)):
        fired = [f for f in fired if f[1] not in ship_words]
    r = near(head, country)
    got = ids.get(_TRIP.get(r['kind'])) if r else None
    return fired + [(actor, got[0], got[1])] if got else fired


_LINES = [
    (('ship_hit', 'navy_hit'), '%d outlets report that a ship hit a sea mine in the Black Sea.'),
    (('closed',), '%d outlets report that a sea mine closed a strait, a port or a shipping lane on the Black Sea.'),
    (('hurt',), '%d outlets report that a sea mine hurt people on the Black Sea.'),
]


def summary(readings):
    """One or two sentences for a page. readings = [(outlet, headline)]. None unless two outlets report sea mines."""
    by_kind, laid = {}, []
    for outlet, headline in readings or []:
        r = read(headline)
        if not r:
            continue
        by_kind.setdefault(r['kind'], set()).add(outlet)
        if r['kind'] == 'laid':
            laid.append(r)
    parts = []
    for kinds, text in _LINES:
        n = len(set().union(*(by_kind.get(k, set()) for k in kinds)))
        if n >= 2:
            parts.append(text % n)
    n = len(by_kind.get('laid', ()))
    if n >= 2:
        by = next((r['by'] for r in laid if r['by']), None)
        other = {'russia': 'ukraine', 'ukraine': 'russia'}.get(by)
        who = [s for r in laid for s in r['says']]
        act = '%s lays sea mines in the Black Sea' % _NAME[by] if by else 'new sea mines were laid in the Black Sea'
        if other and who and set(who) == {other}:
            parts.append('%s says that %s. This is %s\'s claim (%d outlets carry it).' % (_NAME[other], act, _NAME[other], n))
        else:
            parts.append('%d outlets report that %s.' % (n, act))
    seen = len(set().union(by_kind.get('found', set()), by_kind.get('maybe', set()), by_kind.get('threat', set())))
    if not parts and seen >= 2:
        parts.append('%d outlets report sea mines in the Black Sea. None says for certain that a ship hit one. Mines have drifted there since 2022, so a found mine alone is not a new danger.' % seen)
    return ' '.join(parts) or None

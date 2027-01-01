"""
confirmed_act.py -- Asifah Analytics -- SHARED MODULE (the same file on every backend)
v1.0.0 -- 26 December 2026

AN ATTACK INSIDE THE COUNTRY, CONFIRMED BY TWO OUTLETS, HOLDS THE LEVEL ALONE.

On Dec 26 2026 Mali fell from L4 to L2 on the same day that four outlets still
reported an army drone strike that killed ten civilians. The strike was one topic,
and level_gate.py let a level stand above L2 only with two active topics or rising
rhetoric. A side topic went quiet, and the real attack lost its level.

The standing rule is: L4 needs an act, two outlets and fresh news. It says nothing
about a second topic. This file finds that act. level_gate.py reads the answer.

WHAT COUNTS (all four, read from the headline alone)
  1. AN ACT. A strike, shelling, a bombing, an ambush, an attack that hurts people,
     a town taken by force. Not a threat, a plan, a warning or a drill. Not an
     accident, a labor strike, a cyberattack, an animal, the heat, a trial or a look
     back. Not a total or a trend ("400 killed this year"). Not ordinary crime (a
     knife, arson, a lone gunman) unless the headline names an armed group, a terror
     attack or soldiers. There the page's own rule decides (Chile has one for arson).
  2. INSIDE THE COUNTRY. "Boko Haram kills 56 Chad soldiers near Niger border" is in
     Chad. "Russian missiles hit Kyiv" is in Ukraine, not in Russia.
  3. TWO OUTLETS, ONE EVENT. Two publishers must report the same attack: the same
     number of dead, or the same place, group and weapon. Two different attacks
     with one outlet each do not confirm each other. Social posts are not outlets.
  4. THIS WEEK. The two reports are at most three days apart.

WHAT IT CAN DO, AND WHAT IT CANNOT
  * It lets the tracker's own level stand, up to L4. It never raises a level.
  * L5 and L6 still need two kinds of support.
  * The event counts once. It is not added to the topic that it lights up.
  * A cap that a tracker sets itself (Ghana's local clashes, debris in Moldova, talk
    and patterns at L3) comes before this rule, so it stays.
  * Pushing at sea (a rammed boat, a water cannon, a crossing) is not an attack here.

A tracker that already confirms acts by its own rule hands the answer to
level_gate.apply(act=...): Qatar and Saudi Arabia do, through volume_hold.py. A
standing condition is a different thing and stays a floor (the wars in Ukraine and
Sudan, Haiti's gangs, Colombia's armed groups).
Syria is left out: it has its own rule for which event is L3 and which is L4
(its six flashpoints). Poland and Belarus do not use level_gate.py.

LIMITS, on purpose
  * Headlines in English, French, Spanish, Portuguese and Arabic. An attack told only
    in another language does not hold the level by itself. The older rules still can.
  * No fetch, no Redis, no cost. It reads the articles the scan already has.

PUBLIC API
    find(articles, slug, now=None) -> {'level': 4, 'outlets': [...], 'title', 'url', 'outlet'} or None
    is_act(title) -> bool
    inside(title, slug) -> bool
Fails closed: on any error there is no act, and the older rules decide.

COPYRIGHT (c) 2025-2026 Asifah Analytics. All rights reserved.
"""

import re
import unicodedata
from datetime import datetime, timezone, timedelta
from email.utils import parsedate_to_datetime

__version__ = '1.0.1'   # Dec 26 2026: "... - reports" at the end of a headline is not an outlet
ACT_LEVEL = 4
WINDOW_DAYS = 8                 # the scan window plus a day, as in recency_gate.py
SAME_EVENT_DAYS = 3

# ── Places: slug -> (country names, people, capital and seats of power, other places) ──
# A capital also stands for a government ("Kyiv strikes a refinery"), so it counts as a
# place only after a word such as "in" or as the target. Other places always count.
_P = {
    'lebanon': ('lebanon|liban|líbano|libano|لبنان', 'lebanese|libanais\\w*|libanes\\w*', 'beirut|beyrouth|بيروت',
                'dahiyeh|dahieh|tyre|sidon|nabatieh|nabatiyeh|baalbek|bekaa|beqaa|marjayoun|bint jbeil|naqoura|khiam|tripoli, lebanon'),
    'israel': ('israel|israël|إسرائيل|اسرائيل', 'israelis?|israélien\\w*|israelíes?', 'tel aviv|jerusalem|jérusalem',
               'haifa|eilat|ashkelon|ashdod|sderot|beersheba|be.er sheva|galilee|galilée|negev|kiryat shmona|metula|dimona|ben gurion'),
    'iran': ('iran|irán|irã|ايران|إيران', 'iranians?|iranien\\w*|iraníes?', 'tehran|téhéran|teherán|طهران',
             'isfahan|natanz|fordow|bushehr|bandar abbas|tabriz|shiraz|ahvaz|kharg|mashhad|karaj|zahedan|kermanshah|arak'),
    'iraq': ('iraq|irak|iraque|العراق', 'iraqis?|irakien\\w*|iraquíes?', 'baghdad|bagdad|بغداد',
             'erbil|irbil|mosul|basra|kirkuk|anbar|sulaymaniyah|ain al.asad|sinjar|diyala|dohuk|duhok'),
    'yemen': ('yemen|yémen|iémen|اليمن', 'yemenis?|yéménit\\w*|yemeníes?', "sana.?a|صنعاء",
              "hodeid\\w*|hudayd\\w*|aden|marib|taiz|saada|hadramawt|hadramout|shabwa|mukalla|al.mahra|ras isa"),
    'syria': ('syria|syrie|siria|síria|سوريا|سورية', 'syrians?|syrien\\w*|sirios?', 'damascus|damas|damasco|دمشق',
              'aleppo|alep|homs|hama|idlib|latakia|tartus|tartous|sweida|suwayda|deir ez.?zor|raqqa|hasakah|qamishli|daraa|deraa|quneitra|palmyra|manbij'),
    'saudi_arabia': ('saudi arabia|arabie saoudite|arabia saud\\w+|arábia saudita|السعودية', 'saudis?|saoudien\\w*', 'riyadh|riyad|الرياض',
                     'jeddah|dhahran|dammam|jizan|jazan|najran|abha|khamis mushait|yanbu|abqaiq|ras tanura|khurais'),
    'egypt': ('egypt|égypte|egipto|egito|مصر', 'egyptians?|égyptien\\w*|egipcios?', 'cairo|le caire',
              'sinai|sinaï|rafah crossing|arish|suez|alexandria|aswan|ismailia'),
    'uae': ('uae|u\\.a\\.e\\.|united arab emirates|emirates|émirats|emiratos|الإمارات', 'emiratis?|émirati\\w*', 'abu dhabi|أبوظبي',
            'dubai|fujairah|sharjah|ras al.khaimah|al dhafra|jebel ali|دبي'),
    'qatar': ('qatar|catar|قطر', 'qataris?', 'doha|الدوحة', 'al.udeid|ras laffan|mesaieed'),
    'oman': ('oman|omã|omán|عمان', 'omanis?', 'muscat|mascate', 'salalah|duqm|sohar|musandam|khasab'),
    'libya': ('libya|libye|libia|líbia|ليبيا', 'libyans?|libyen\\w*|libios?', 'tripoli|طرابلس',
              'benghazi|misrata|zawiya|sirte|sabha|derna|zintan|tobruk|zuwara|ras lanuf|brega|zliten'),
    'russia': ('russia|russie|rusia|rússia|روسيا', 'russians?|russes?|rusos?|russos?', 'moscow|moscou|moscú|kremlin',
               'belgorod|kursk|bryansk|voronezh|rostov|krasnodar|novorossiysk|ryazan|saratov|engels|samara|volgograd|st\\.? petersburg|kronstadt|'
               'murmansk|dagestan|makhachkala|chechnya|grozny|tuapse|ust.luga|primorsk|tatarstan|orenburg|smolensk|tula|oryol|orel|lipetsk|sochi|taganrog'),
    'ukraine': ('ukraine|ucrania|ucrânia|أوكرانيا', 'ukrainians?|ukrainien\\w*|ucranianos?', 'kyiv|kiev|كييف',
                'kharkiv|kherson|odesa|odessa|zaporizhzh\\w+|dnipro\\w*|donetsk|donbas|luhansk|sumy|chernihiv|mykolaiv|lviv|poltava|pokrovsk|kryvyi rih|kramatorsk|'
                'sloviansk|kostiantynivka|izmail|ternopil|vinnytsia|crimea'),
    'belarus': ('belarus|bélarus|biélorussie|bielorrusia', 'belarusians?|biélorusse\\w*', 'minsk', 'brest, belarus|grodno|hrodna|gomel|homiel|mazyr'),
    'poland': ('poland|pologne|polonia|polônia|polónia|بولندا', 'polish|poles?|polonais\\w*|polacos?', 'warsaw|varsovie|varsovia',
               'rzesz[oó]w|lublin|gdansk|gdańsk|krakow|przewodow|przewodów|podlasie|bialystok|białystok|gdynia'),
    'baltics': ('estonia|latvia|lithuania|estonie|lettonie|lituanie|letonia|lituania|baltics|baltic states', 'estonians?|latvians?|lithuanians?', 'tallinn|riga|vilnius',
                'narva|kaliningrad corridor|suwalki|suwałki|daugavpils|klaipeda|tartu'),
    'moldova': ('moldova|moldavie|moldavia|moldávia', 'moldovans?|moldaves?', 'chisinau|chișinău', 'transnistria|transnistrie|tiraspol|gagauzia|cobasna|rezina'),
    'romania': ('romania|roumanie|rumania|romênia|roménia', 'romanians?|roumain\\w*|rumanos?', 'bucharest|bucarest', 'tulcea|constanta|constanța|galati|galați|deveselu'),
    'bulgaria': ('bulgaria|bulgarie|bulgária', 'bulgarians?|bulgares?', 'sofia', 'varna|burgas|plovdiv'),
    'hungary': ('hungary|hongrie|hungría|hungria', 'hungarians?|hongrois\\w*|húngaros?', 'budapest', 'szazhalombatta|százhalombatta|debrecen|paks'),
    'greece': ('greece|grèce|grecia|grécia', 'greeks?|grecs?|grecques?|griegos?', 'athens|athènes|atenas',
               'crete|souda|lesbos|rhodes|alexandroupolis|thessaloniki|evros|kastellorizo|samos|chios'),
    'turkey': ('turkey|türkiye|turkiye|turquie|turquía|turquia|تركيا', 'turkish|turks?|turcs?|turques?|turcos?', 'ankara|أنقرة',
               'istanbul|izmir|incirlik|diyarbakir|gaziantep|hatay|adana|mersin|sirnak|hakkari'),
    'cyprus': ('cyprus|chypre|chipre|قبرص', 'cypriots?|chypriotes?', 'nicosia', 'akrotiri|limassol|larnaca|paphos|dhekelia|famagusta'),
    'armenia': ('armenia|arménie|armênia', 'armenians?|arménien\\w*|armenios?', 'yerevan|erevan', 'syunik|gyumri|zangezur|jermuk|meghri|tavush'),
    'azerbaijan': ('azerbaijan|azerbaïdjan|azerbaiyán|azerbaijão', 'azerbaijanis?|azeris?', 'baku|bakou', 'nakhchivan|karabakh|ganja|sumgait|shusha'),
    'kazakhstan': ('kazakhstan|kazajistán|cazaquistão', 'kazakhs?|kazakhstanis?', 'astana', 'almaty|aktau|atyrau|baikonur|tengiz|karaganda|aktobe'),
    'finland': ('finland|finlande|finlandia', 'finnish|finns?|finlandais\\w*', 'helsinki', 'lapland|gulf of finland|turku|vaalimaa|rovaniemi|åland|aland'),
    'greenland': ('greenland|groenland|groenlandia', 'greenlanders?|greenlandic', 'nuuk', 'pituffik|thule|kangerlussuaq|ilulissat'),
    'uk': ('uk|u\\.k\\.|united kingdom|britain|royaume-uni|reino unido', 'british|britons?|britanniques?|britânicos?|británicos?', 'london|londres',
           'manchester|birmingham|belfast|northern ireland|scotland|wales|liverpool|glasgow|edinburgh|portsmouth|faslane'),
    'vietnam': ('vietnam|viet nam', 'vietnamese|vietnamien\\w*|vietnamitas?', 'hanoi|ha noi', 'ho chi minh city|da nang|haiphong|cam ranh'),
    'philippines': ('philippines|philippine|filipinas', 'filipinos?|philippins?', 'manila', 'mindanao|palawan|sulu|basilan|cotabato|maguindanao|marawi|luzon|batanes|subic|zamboanga|jolo'),
    'taiwan': ('taiwan|taiwán', 'taiwanese|taïwanais\\w*', 'taipei', 'kinmen|matsu|penghu|kaohsiung|pratas|dongsha|taichung|hualien'),
    'china': ('china|chine|الصين', 'chinese|chinois\\w*|chinos?|chineses', 'beijing|pékin|pekín|pequim', 'xinjiang|tibet|hong kong|shanghai|guangdong|fujian|yunnan|shenzhen|kashgar|urumqi'),
    'japan': ('japan|japon|japón|japão', 'japanese|japonais\\w*|japoneses', 'tokyo|tokio', 'okinawa|ishigaki|yonaguni|hokkaido|kyushu|miyako|kadena|yokosuka|sasebo'),
    'india': ('india|inde|índia|الهند', 'indians?|indien\\w*|indios', 'new delhi|delhi', 'kashmir|jammu|pahalgam|poonch|rajouri|uri|srinagar|punjab, india|manipur|assam|mumbai|chhattisgarh|ladakh|arunachal|amritsar|gujarat|rajasthan'),
    'pakistan': ('pakistan|paquistán|paquistão|باكستان', 'pakistanis?|pakistanais\\w*|paquistaníes?', 'islamabad|rawalpindi',
                 'balochistan|baluchistan|khyber\\w*|waziristan|peshawar|quetta|karachi|lahore|kashmir|bannu|gwadar|kurram|chitral|swat|dera ismail khan|turbat|bajaur|muridke|bahawalpur|sialkot'),
    'afghanistan': ('afghanistan|afganistán|afeganistão|أفغانستان', 'afghans?|afganos?|afegãos?', 'kabul|kaboul',
                    'kandahar|nangarhar|jalalabad|khost|paktika|paktia|kunar|helmand|herat|kunduz|mazar.i.sharif|spin boldak|badakhshan|nuristan'),
    'dprk': ('north korea|n\\. korea|dprk|corée du nord|corea del norte|coreia do norte', 'north koreans?|nord-coréen\\w*', 'pyongyang', 'kaesong|wonsan|yongbyon|punggye.ri|sinuiju'),
    'south_korea': ('south korea|s\\. korea|corée du sud|corea del sur|coreia do sul', 'south koreans?|sud-coréen\\w*', 'seoul|séoul|seúl', 'yeonpyeong|incheon|busan|baengnyeong|paju|gangwon|jeju'),
    'australia': ('australia|australie|austrália', 'australians?|aussies?|australien\\w*', 'canberra', 'sydney|melbourne|bondi|brisbane|perth|darwin|queensland|adelaide|tasmania'),
    'mali': ('mali', 'malians?|malien\\w*|malienses?|malíes?', 'bamako',
             'kidal|gao|timbuktu|tombouctou|taoudenn?i\\w*|menaka|ménaka|kayes|sikasso|ségou|segou|mopti|bandiagara|djenné|nioro|ansongo|tessalit|anefis|kati|sévaré|diafarabé|loulouni|ber'),
    'burkina_faso': ('burkina(?: faso)?', 'burkinab[eè]s?', 'ouagadougou',
                     "fada n.gourma|fada|djibo|kaya|dori|bobo.dioulasso|solenzo|barsalogho|diapaga|arbinda|kompienga|gorom|madéni|madeni|titao|nouna|ouahigouya|tougan|pama"),
    'niger': ('niger', 'nigerien\\w*|nigérien\\w*', 'niamey',
              'tillab[eé]ri?|tillabery|diffa|agadez|tahoua|torodi|ayorou|banibangou|tera|téra|dosso|zinder|maradi|arlit|bosso|sanam|gothèye|fambita|abala|assamaka|n.guigmi'),
    'drc': ("(?:dr|d\\.r\\.) congo|drc|rdc|rd congo|democratic republic of(?: the)? congo|république démocratique du congo|r\\.? ?d\\.? congo|eastern congo|east congo|república democr[aá]tica do congo|congo",
            'congolese|congolais\\w*|congoleños?|congoleses', 'kinshasa',
            'goma|bukavu|uvira|sange|kivu|ituri|bunia|beni|butembo|walikale|masisi|rutshuru|tshopo|kisangani|kalemie|tanganyika|fizi|baraka|lubero|minembwe|luvungi|kamanyola|djugu|irumu'),
    'rwanda': ('rwanda|ruanda', 'rwandans?|rwandais\\w*|ruandeses?', 'kigali', 'rubavu|gisenyi|rusizi|cyangugu|musanze|nyamagabe'),
    'mozambique': ('mozambique|moçambique|mocambique', 'mozambicans?|mozambicain\\w*|moçambican\\w*|mozambiqueños?', 'maputo',
                   'cabo delgado|palma|moc[ií]mboa\\w*|macomia|niassa|nipepe|nampula|pemba|mueda|nangade|ancuabe|chiúre|chiure|balama|montepuez|muidumbe|afungi|memba|meluco'),
    'car': ("central african republic|c\\.? african republic|centrafrique|république centrafricaine|rep[uú]blica centroafricana", "central africans?|centrafricain\\w*", 'bangui',
            'birao|zemio|zémio|haut-mbomou|mbomou|obo|bambari|bria|am dafok|vakaga|ndele|ndélé|bossangoa|bouar|berberati|bocaranga|ouham|markounda|kaga.bandoro|mboki'),
    'somalia': ('somalia|somalie|somália|الصومال', 'somalis?|somalien\\w*|somalíes?', 'mogadishu|mogadiscio|مقديشو',
                'kismayo|baidoa|puntland|jubaland|hiiraan|hiran|galmudug|beledweyne|bosaso|shabelle|gedo|bakool|bay region|lower juba|las anod|laascaanood|adan yabaal|middle shabelle'),
    'sudan': ('sudan|soudan|sudán|sudão|السودان', 'sudanese|soudanais\\w*|sudaneses?', 'khartoum|الخرطوم',
              'darfur|darfour|el fasher|al.fashir|el.obeid|kordofan|omdurman|nyala|kadugli|babanusa|port sudan|gezira|sennar|blue nile state|dilling|geneina|merowe|kosti|الفاشر|دارفور|كردفان'),
    'ghana': ('ghana', 'ghanaians?|ghanéen\\w*', 'accra', 'bawku|tamale|bolgatanga|kumasi|bunkpurugu|sangban|nalerigu|gbiniyiri|yendi|nkwanta|walewale|upper east'),
    'cote_d_ivoire': ("ivory coast|côte d.ivoire|cote d.ivoire|costa de marfil|costa do marfim", 'ivorians?|ivoirien\\w*', 'abidjan|yamoussoukro', 'korhogo|kafolo|ferk\\w+|bouna|kong|tougbo|bouaké|bouake|tehini|téhini'),
    'cuba': ('cuba|كوبا', 'cubans?|cubain\\w*|cubanos?', 'havana|la habana|la havane', 'guantánamo|guantanamo|santiago de cuba|matanzas|mariel|cienfuegos|holguín|holguin|camagüey'),
    'venezuela': ('venezuela|فنزويلا', 'venezuelans?|vénézuélien\\w*|venezolan\\w*|venezuelanos?', 'caracas', 'maracaibo|zulia|táchira|tachira|apure|la guaira|puerto cabello|fuerte tiuna|bolívar state|valencia, venezuela|barinas'),
    'us': ('u\\.s\\.|united states|usa|états-unis|etats-unis|estados unidos|eeuu|الولايات المتحدة', 'americans?|américain\\w*|estadounidenses?', 'washington',
           'new york|los angeles|chicago|texas|california|florida|new orleans|minneapolis|hawaii|alaska|puerto rico|miami|boston|philadelphia|san diego|las vegas|portland'),
    'mexico': ('mexico|méxico|mexique|méjico', 'mexicans?|mexicain\\w*|mexicanos?', 'mexico city|ciudad de méxico', 'sinaloa|culiac[aá]n|jalisco|michoac[aá]n|chihuahua|ciudad ju[aá]rez|tijuana|tamaulipas|reynosa|sonora|guerrero|guanajuato|zacatecas|baja california|chiapas'),
    'panama': ('panama|panamá', 'panamanians?|panaméen\\w*|panameños?', 'panama city|ciudad de panamá', 'dari[eé]n|col[oó]n|balboa|crist[oó]bal|chiriqu[ií]|bocas del toro'),
    'honduras': ('honduras', 'hondurans?|hondureños?|hondurien\\w*', 'tegucigalpa', 'san pedro sula|la ceiba|col[oó]n, honduras|choluteca|tocoa|bajo agu[aá]n|soto cano|palmerola'),
    'haiti': ('haiti|haïti|haití', 'haitians?|haïtien\\w*|haitianos?', 'port-au-prince|puerto pr[ií]ncipe', 'artibonite|kenscoff|mirebalais|cit[eé] soleil|p[eé]tion.?ville|delmas|cap-ha[iï]tien|gressier|carrefour|cabaret|pont.sond[eé]|les cayes|verrettes|croix-des-bouquets'),
    'el_salvador': ('el salvador', 'salvadorans?|salvadoreños?|salvadorien\\w*', 'san salvador', 'cecot|santa ana, el salvador|soyapango|san miguel, el salvador'),
    'bolivia': ('bolivia|bolivie|bolívia', 'bolivians?|bolivien\\w*|bolivianos?', 'la paz', 'cochabamba|santa cruz de la sierra|chapare|oruro|potos[ií]|el alto|villa tunari'),
    'argentina': ('argentina|argentine', 'argentines?|argentinians?|argentinos?', 'buenos aires', 'rosario|c[oó]rdoba, argentina|mendoza|salta|misiones|ushuaia|triple frontera'),
    'chile': ('chile|chili', 'chileans?|chilien\\w*|chilenos?', 'santiago de chile|santiago', 'araucan[ií]a|biob[ií]o|temuco|antofagasta|arica|iquique|concepci[oó]n|ercilla|punta arenas'),
    'paraguay': ('paraguay|paraguai', 'paraguayans?|paraguayen\\w*|paraguayos?', 'asunci[oó]n', 'ciudad del este|concepci[oó]n, paraguay|amambay|pedro juan caballero|san pedro, paraguay|canindey[uú]'),
    'peru': ('peru|perú|pérou', 'peruvians?|péruvien\\w*|peruanos?', 'lima', 'puno|cusco|arequipa|vraem|chancay|pataz|trujillo|loreto|ayacucho|juliaca|callao|tacna'),
    'canada': ('canada|canadá', 'canadians?|canadien\\w*|canadienses?', 'ottawa', 'toronto|vancouver|montr[eé]al|alberta|qu[eé]bec|calgary|british columbia|ontario|manitoba|yukon|nunavut'),
    'colombia': ('colombia|colombie|colômbia', 'colombians?|colombien\\w*|colombianos?', 'bogot[aá]', 'catatumbo|cauca|arauca|c[uú]cuta|nari[nñ]o|cali|medell[ií]n|antioquia|choc[oó]|guaviare|caquet[aá]|putumayo|tib[uú]|popay[aá]n|jamund[ií]|norte de santander|meta department'),
}
_P.update({   # new trackers, and countries that may get one
    'brazil': ('brazil|brasil|brésil', 'brazilians?|brasileir\\w*|brésilien\\w*', 'bras[ií]lia', 'rio de janeiro|s[aã]o paulo|amazonas|manaus|bahia|cear[aá]|fortaleza|roraima|mato grosso|recife'),
    'nigeria': ('nigeria|nigéria', 'nigerians?|nigérian\\w*', 'abuja', 'borno|maiduguri|zamfara|kaduna|plateau state|benue|sokoto|katsina|niger state|yobe|lagos|kebbi|adamawa'),
    'ecuador': ('ecuador|équateur|equador', 'ecuadorians?|ecuatorian\\w*', 'quito', 'guayaquil|esmeraldas|manab[ií]|machala'),
    'nicaragua': ('nicaragua', 'nicaraguans?|nicarag[uü]enses?', 'managua', 'bluefields|masaya|matagalpa'),
})
_P['north_korea'] = _P['dprk']
# Places with no tracker of their own. They only help to say "not here".
_OTHER = ("gaza|ghaza|west bank|cisjordanie|cisjordania|palestin\\w+|rafah|khan you?nis|jordan|amman|kuwait\\w*|bahrain\\w*|manama|"
          "chad|chadian\\w*|tchad\\w*|benin\\w*|bénin\\w*|togo\\w*|guinea\\w*|guinée|senegal\\w*|sénégal|mauritani\\w+|"
          "algeria\\w*|algérie\\w*|morocc\\w+|maroc|tunisi\\w+|south sudan\\w*|juba|cameroon\\w*|cameroun\\w*|uganda\\w*|ouganda\\w*|kampala|burundi\\w*|bujumbura|"
          "tanzani\\w+|malawi\\w*|zambi\\w+|zimbabwe\\w*|south africa\\w*|ethiopi\\w+|éthiopie|tigray|amhara|addis ababa|eritre\\w+|djibouti|kenya\\w*|nairobi|mandera|garissa|angola\\w*|gabon|"
          "germany|german|berlin|france|french|paris|spain|spanish|italy|italian|belgium|sweden|swedish|norway|norwegian|denmark|danish|netherlands|dutch|serbia\\w*|kosovo|"
          "bosnia\\w*|slovakia\\w*|czech\\w*|georgia\\w*|tbilisi|uzbek\\w*|tajik\\w*|kyrgyz\\w*|turkmen\\w*|"
          "myanmar|burm\\w+|thailand|thai|cambodia\\w*|bangladesh\\w*|dhaka|nepal\\w*|sri lanka\\w*|indonesia\\w*|jakarta|malaysia\\w*|singapore|"
          "guatemala\\w*|costa rica|dominican republic|guyana|"
          "red sea|mer rouge|strait of hormuz|black sea|persian gulf|gulf of aden|غزة|الضفة")

_L, _R = r"(?<![\w-])", r"(?![\w])"
_DIR = (r"(?:(?:the|le|la|les|l['\u2019]|el|los|las|o|a|os|as|north\w*|south\w*|east\w*|west\w*|central|far|extreme|nord|sud|est|ouest|centre|norte|sur|sul|este|leste|oeste|centro|"
        r"war-torn|occupied|rural|du|de|del|do|da|town|city|village|province|region|state|ville|région|of|mainland)[\s-]+|l['\u2019])")
_WHERE = (r"(?:in|inside|across|over|off|on|at|throughout|into|within|outside|dans|en|au|aux|à|sur|em|no|na|nos|nas|contra|contre|against|near|around|près de|cerca de|في|على)")
_HITS = (r"(?:strik(?:es?|ing)|struck|hits?|hitting|attack(?:s|ed|ing)?(?: on)?|bomb(?:s|ed|ing)?|shell(?:s|ed|ing)?|pound(?:s|ed)?|pummels?|rocks?|invade[sd]?|raid(?:s|ed)?|target(?:s|ed)?|"
         r"frappe(?:nt|s)?|attaque(?:nt|s)?|bombarde(?:nt)?|ataca(?:n|m)?|golpea(?:n)?|bombardea(?:n)?|(?:strikes?|raids?|missiles?|rockets?|drones?|attacks?) (?:on|at|against|sur|contra|contre))")
_ASSET = r"(?!(?:'s)?\s+(?:\w+\s+)?(?:bases?|embass\w+|consulates?|troops|soldiers|forces|ships?|vessels?|tankers?|boats?|jets?|convoys?|navy|military|warships?|positions?|targets?)\b)"
_NOT_PLACE = r"(?!\s+(?:war|conflict|talks|deal|crisis|sanctions|policy|ceasefire|negotiations|nuclear)\b)"
_RX = {}


def _fold(t):
    return re.sub(r"\s+", ' ', str(t or '').replace('\u2019', "'").replace('\u2018', "'")).strip()


def _rx(slug):
    if slug in _RX:
        return _RX[slug]
    names, people, seats, towns = _P[slug]
    home_all = set((names + '|' + people + '|' + seats + '|' + towns).split('|'))
    # "Niger" is not "Nigeria", "Sudan" is not "South Sudan", "Congo" may be Brazzaville.
    guard = {'sudan': r"(?<!south )(?<!s\. )(?<!soudan du )", 'dprk': '', 'south_korea': ''}.get(slug, '')
    any_home = guard + r"(?:" + '|'.join([names, seats, towns]) + r")"
    others = [_OTHER]
    for s, (n, p, c, w) in _P.items():
        if s == slug or _P[s] is _P[slug]:
            continue
        others += [x for x in '|'.join((n, p, c, w)).split('|') if x not in home_all]
    other = r"(?:" + '|'.join(others) + r"|US|us-led)"
    F = re.I
    _RX[slug] = {
        'named': re.compile(_L + r"(?:" + any_home + r"|" + people + r")" + _R, F),
        'town': re.compile(_L + r"(?:" + towns + r")" + _R, F),
        'at_home': re.compile(_L + _WHERE + r"\s+" + _DIR + r"{0,5}" + any_home + _R + _NOT_PLACE, F),
        'part': re.compile(_L + r"(?:north|south|east|west|central|northern|southern|eastern|western|(?:north|south)(?:east|west)(?:ern)?)\s+(?:" + names + r")" + _R, F),
        'people_place': re.compile(_L + r"(?:" + people + r"|" + names + r")(?:'s)?\s+(?:\w+\s+)?(?:city|town|village|capital|province|region|border town|port|airport|airbase|air base|refiner(?:y|ies)|oil depot|base|territory|"
                                   r"soil|coast|waters|power (?:grid|plant)|market|mosque|church|school|hospital)s?" + _R, F),
        'target': re.compile(_L + _HITS + r"\s+(?:\w+\s+){0,1}?" + _DIR + r"{0,4}(?:" + any_home + r")" + _R + _NOT_PLACE + _ASSET, F),
        'asset': re.compile(_L + _HITS + r"\s+(?:\w+\s+){0,1}?" + _DIR + r"{0,4}(?:" + any_home + r")" + _R + _NOT_PLACE, F),
        'victims': re.compile(_L + r"(?:(?:kill\w*|wound\w*|injur\w*|tu(?:e|ent|é|és|ées)|mata(?:n|m)?|dead|deaths? of|behead\w*|abduct\w*)\s+(?:[\w,+-]+\s+){0,4}?(?:" + people + r"|" + names + r")(?:'s)?\s+" + _WHO +
                              r"|(?:" + people + r"|" + names + r")(?:'s)?\s+" + _WHO + r"\s+(?:[\w-]+\s+){0,2}?(?:killed|dead|wounded|tu[ée]s|muertos|mortos|die))" + _R, F),
        'prefix': re.compile(r"^\W*(?:" + names + r"|" + seats + r"|" + towns + r")\s*(?::|\||[–—-]\s)", F),
        'other': re.compile(_L + other + _R),
        'at_other': re.compile(_L + r"(?i:" + _WHERE + r"\s+" + _DIR + r"{0,5})" + other + _R),
        'hits_other': re.compile(_L + r"(?i:" + _HITS + r"\s+(?:\w+\s+){0,1}?" + _DIR + r"{0,4})" + other + _R),
    }
    for k in ('other', 'at_other', 'hits_other'):   # "us" the pronoun is not the country, so US stays in capitals
        pat = _RX[slug][k].pattern.replace(other, r"(?:(?i:" + '|'.join(others) + r"|us-led)|US)")
        _RX[slug][k] = re.compile(pat)
    return _RX[slug]


_WHO = r"(?:soldiers?|troops|forces|civilians?|villagers|police(?:men)?|officers?|guards?|people|citizens|children|fighters|militants|sailors?|soldats|civils|militaires|policiers|gendarmes|soldados|civiles|civis|policías)"
# A border names the country next door: "near Niger border", "la frontière avec le Mali".
_NEAR_BORDER = re.compile(
    r"(?i)(?<!\w)(?:(?:near|close to|not far from|along|on|at|by)\s+(?:the\s+)?[\w.'-]+(?:\s+[\w.'-]+){0,2}?\s+(?:border|frontier)s?(?!\w)(?!\s+(?:post|town|village|crossing|region|area|district|province))"
    r"|(?:border|frontier)\s+with\s+(?:the\s+)?(?:(?:dr|south|north|saudi|burkina|ivory)\s+)?[\w'-]+|(?:bordering|neighbou?ring|next to)\s+(?:the\s+)?[\w'-]+"
    r"|(?:près de |à )?la\s+fronti[èe]re\s+(?:avec\s+|du\s+|de\s+la\s+|de\s+l'|entre\s+)?(?:le\s+|la\s+|l')?[\w'-]+|front(?:era|eira)\s+(?:con|com|de|do|da)\s+(?:el\s+|la\s+|o\s+|a\s+)?[\w'-]+)")


# Names that only look like the country.
_LOOKALIKE = {'niger': r"niger (?:state|delta)", 'mexico': r"new mexico", 'sudan': r"south sudan\w*|soudan du sud|sud-soudan", 'china': r"(?:south|east) china seas?|mar de china \w+|mer de chine \w+",
              'japan': r"seas? of japan", 'cyprus': r"cyprus, california", 'peru': r"peru, (?:indiana|illinois)"}


def inside(title, slug):
    """True when the headline places the event in the country `slug`."""
    if slug not in _P:
        return False
    rx = _rx(slug)
    t = _fold(title)
    if slug == 'us':                      # 'US' only in capitals: "us" is also a pronoun
        t = re.sub(r"(?<![\w.])US(?![\w.])", 'U.S.', t)
    if slug in _LOOKALIKE:
        t = re.sub(r"(?i)(?<!\w)(?:" + _LOOKALIKE[slug] + r")(?!\w)", 'elsewhere', t)
    t = _NEAR_BORDER.sub(' ', t)
    if not rx['named'].search(t):
        return False
    town = rx['town'].search(t)
    if town or rx['at_home'].search(t) or rx['part'].search(t):
        # Two places in one headline: the country must not be only the attacker.
        return True
    if rx['target'].search(t):
        return True
    if rx['at_other'].search(t):
        return False
    if rx['prefix'].search(t) or not rx['other'].search(t):
        return True
    if rx['asset'].search(t) or rx['victims'].search(t) or rx['people_place'].search(t):
        return True
    return False


# ── Is it an act? ─────────────────────────────────────────────────────────
_NUM = r"(?:\d[\d,.]*|dozens?|scores|hundreds|several|many|two|three|four|five|six|seven|eight|nine|ten|eleven|twelve|thirteen|fourteen|fifteen|twenty|thirty|forty|fifty|at least|more than|over|nearly|up to)"
_ARMED = (r"(?:militants?|bandits?|jihad\w*|djihad\w*|yihad\w*|rebels?|rebelles?|rebeldes|insurg\w*|terroris\w*|gunm[ae]n|armed (?:men|group|gang)\w*|hommes armés|groupes? armés?|homens armados|hombres armados|"
          r"army|armée|ejército|exército|troops?|soldiers?|soldats?|soldados|forces|islamic state|état islamique|estado islámico|isis|isil|jnim|m23|frn|adf|codeco|wagner|africa corps|al-?shabaab|al-?qaeda|"
          r"boko haram|iswap|rsf|fsr|houthis?|hezbollah|hizballah|hamas|taliban|ttp|pkk|sdf|eln|farc|gangs?|cartel\w*|paramilitar\w*|islamists?|extremists?|militi\w*|separatists?|commandos?|idf|guerrill\w*)")
_KILL = r"(?:kill(?:s|ed|ing)?|dead|deaths|wound(?:s|ed)|injur(?:es|ed)|slain|massacr\w+|behead(?:s|ed)|executed?|tu(?:e|ent|é|és|ée|ées)|morts?|blessés?|décapit\w+|égorg\w+|mata(?:n|do|dos|m|ram)?|muert[oa]s|heridos|mort[oa]s|feridos|decapitad\w+|asesinad\w+)"
_WEAPON = r"(?:air ?strikes?|drones?|missiles?|rockets?|artillery|mortar|shelling|bomb(?:s|ings?|ardments?)?|car bomb|suicide bomb\w*|gunfire|landmine|grenades?|ied|roquettes?|obus|frappes?|bombardements?|misiles?|mísseis|bombardeos?|cohetes|foguetes)"
_ACTS = [re.compile(p, re.I) for p in (
    r"(?<!\w)(?:air ?strikes?|drone (?:strike|attack)s?|missile (?:strike|attack|barrage)s?|rocket (?:attack|fire|barrage)s?|artillery (?:fire|strikes?)|shelling|car bomb\w*|suicide (?:bomb\w*|attack\w*)|"
    r"bombings?|bombardments?|ambush(?:es|ed)?|massacres?|gun battles?|firefights?)(?!\w)",
    r"(?<!\w)" + _KILL + r"(?!\w).{0,60}(?<!\w)(?:" + _WEAPON + r"|attack(?:s|ed)?|strikes?|raids?|clash(?:es)?|fighting|ambush|" + _ARMED + r"|attaques?|affrontements|combats|embuscade|ataques?|enfrentamientos|combates|atentado|emboscada)(?!\w)",
    r"(?<!\w)(?:" + _WEAPON + r"|attack(?:s|ed)?|strikes?|raids?|clash(?:es)?|fighting|ambush|" + _ARMED + r"|attaques?|affrontements|combats|embuscade|ataques?|enfrentamientos|combates|atentado|emboscada)(?!\w).{0,60}(?<!\w)" + _KILL + r"(?!\w)",
    r"(?<!\w)(?:fir(?:es|ed|ing)|launch(?:es|ed)|exchang(?:e|es|ed))\s+(?:\w+\s+){0,3}(?:missiles?|rockets?|drones?|artillery|shells|missile strikes|air ?strikes)(?!\w)",
    r"(?<!\w)" + _WEAPON + r"\s+(?:hits?|strikes?|struck|slams?|pounds?|attacks?|kill\w*|touche\w*|visent?|alcanza\w*|golpea\w*|atingem?)(?!\w)",
    r"(?<!\w)(?:army|military|forces|jets|warplanes|idf|israel|russia|ukraine|iran|pakistan|india|turkey|türkiye|u\.s\.|us|houthis?|saudi|rebels?|militants?|azerbaijan|armenia|ethiopia)\s+(?:\w+\s+)?(?:strikes?|struck|bombs?|bombed|shells?|shelled|pounds?|invades?|raids?)\s+(?!deal|agreement|balance|tone|oil|gold|back at|a\s)\w+",
    r"(?<!\w)" + _ARMED + r"\s+(?:\w+\s+){0,2}?(?:attack(?:s|ed)?|storm(?:s|ed)?|raid(?:s|ed)?|seiz(?:es|ed|e)|captur(?:es|ed|e)|overr[ua]ns?|takes? (?:control|over)|took (?:control|over)|attaque(?:nt)?|s'empare(?:nt)?|toman|atacan|atacam)\s+(?!on\s+(?:critics|media))\w+",
    r"(?<!\w)(?:falls? to|fell to|tombe(?:nt)? aux mains|captured by|seized by|overrun by|prise? par)\s+(?:the |du |de |des |les )?[\w-]+",
    r"(?<!\w)(?:visée?s? par une (?:\w+ )?attaque|under attack from|attaque (?:de|du|des|meurtrière|terroriste|djihadiste)|ataque (?:con drones|aéreo|armado|terrorista|jihadista)|frappes? (?:de drones?|aériennes?|israéliennes?|russes?|américaines?)|"
    r"bombardements? (?:de|sur|israélien|russe)\w*|bombardea\w*)(?!\w)",
    r"(?<!\w)(?:tankers?|ships?|vessels?|pipelines?|refiner(?:y|ies)|oil (?:depot|terminal|field)|air ?base|airport|seaport|embassy|power (?:plant|station|grid)|barracks|convoy|checkpoint)\s+(?:\w+\s+){0,2}?"
    r"(?:attacked|bombed|shelled|struck by|hit by (?:\w+ )?" + _WEAPON + r")(?!\w)",
    r"(?<!\w)(?:opens? fire|opened fire|fir(?:es|ed|e) (?:on|upon))(?!\w)",
    r"(?<!\w)(?:sabotage|terror\w*|bomb|car|suicide|roadside) (?:blast|explosion)s?(?!\w)",
    r"غارة|غارات|قصف|هجوم مسلح|هجوم بطائر|مقتل .{0,40}(?:هجوم|غارة|قصف|اشتباك)|(?:هجوم|اشتباكات) .{0,40}(?:مقتل|قتلى|قتيل)",
)]
_TALK = re.compile(r"(?i)(?<!\w)(?:threat\w*|warn\w*|vow\w*|could|would|will|may|might|if|plans?|planning|planned|ready|readies|prepar\w+|consider\w*|weigh\w*|fears? of|risk\w*|possible|potential|calls? for|urges?|"
                   r"menac\w+|avertit|pourrait|pourraient|si|amenaza\w*|advierte\w*|podría\w*|ameaça\w*|alerta\w*|poderia\w*|avoid|prevent|stop|end|halt|pause|against)(?!\w)")
_MODAL = re.compile(r"(?i)(?<!\w)(?:threat\w*|vow\w*|could|would|might|may|plans? to|ready to|menace de|pourrait|podría|poderia)(?!\w)")
_NOT_ACT = re.compile(
    r"(?i)(?<!\w)(?:drills?|exercises?|war ?games?|simulat\w+|anniversar\w+|years? (?:ago|after|since|on)|ans après|años después|commemorat\w+|remember\w*|memorial|"
    r"trial|sentenc\w+|jailed|court|verdict|convict\w+|indict\w+|extradit\w+|lawsuit|documentary|film|movie|series|novel|museum|history of|"
    r"foil\w*|thwart\w*|averted|déjou\w+|frustr\w+|hoax|fake|fals\w+ (?:claim|report)s?|fact.?check|"
    r"cyber\w*|hackers?|hacking|heart attacks?|"
    r"(?:bears?|sharks?|dogs?|crocodiles?|elephants?|leopards?|tigers?|lions?|hippos?|hyenas?|boars?|wolves|wolf|snakes?|bees|wasps|monkeys|jellyfish|bulls?|cows?|animals?|ours|requin|oso|tubar[ãa]o)(?: \w+)? (?:attack\w*|maul\w*|bites?|kill\w*)|"
    r"(?:attack(?:ed)?|kill(?:ed)?|maul(?:ed)?) by (?:an? )?(?:\w+ )?(?:bears?|sharks?|dogs?|crocodiles?|elephants?|leopards?|tigers?|lions?|hippos?|hyenas?|boars?|bees)|attaques? d'(?:ours|animaux|éléphants?)|attaques? de requin|"
    r"heat ?(?:strokes?|strikes?|waves?)|canicule|golpe de calor|cold wave|"
    r"hunger strike|general strike|strike action|(?:teachers?|doctors?|nurses?|workers?|transport|rail|pilots?|lecturers?|union)\W+(?:\w+\W+){0,2}strikes?|grève|huelga|greve|"
    r"accidents?|crash\w*|collision|floods?|flooding|landslides?|earthquakes?|(?:snow|wind|thunder|sand|hail) ?storms?|(?:winter|tropical|dust|ice) storms?|cyclone|hurricane|lightning|drown\w*|noyés?|"
    r"robber\w*|braquage|theft|football|match|league|coupe|cup|tournament|ebola|cholera|choléra|outbreak|"
    r"water cannons?|ramm?(?:s|ed|ing)?|coast ?guards? (?:ship|vessel)s? (?:block|shadow)\w*|"
    r"analysis|opinion|explainer|explained|what (?:to know|we know)|what (?:[\w'-]+ ){1,4}shows?|timeline|hrw|human rights watch|amnesty|(?:attack|bomb\w*|terror) (?:plans?|plots?)|plot|why|how|who is|podcast|interview)(?!\w)")
# A total, a trend or an old attack is not this week's event. "The deadliest attack since 2019" is one.
_MONTH = r"(?:january|february|march|april|may|june|july|august|september|october|november|december|janvier|février|mars|avril|mai|juin|juillet|août|septembre|octobre|novembre|décembre|enero|febrero|abril|junio|julio|agosto|septiembre|octubre|noviembre|diciembre)"
_TOTAL = re.compile(
    r"(?i)(?<!\w)(?:(?:since|depuis|desde) (?:\w+ ){0,2}?(?:" + _MONTH + r"|(?:19|20)\d\d|war|start|beginning|outbreak|coup|invasion|guerre|début|guerra|inicio|year|month|année|año)|"
    r"(?:in|en|em|during|for|of) 20\d\d|(?:this|last|past|previous|each|every) (?:year|month|decade|(?:\w+ ){1,2}(?:years|months))|(?:cette|l') ?année|este año|este ano|(?:a|per) (?:year|month)|so far this|(?:first|second) (?:half|quarter)|(?:half|quarter|rest|end) of (?:the )?year|year-on-year|annual\w*|"
    r"(?:doubled?|tripled?|quadrupled?|soar\w*|surge[ds]?|spike[ds]?)(?!\w)|(?:up|down|rose|rise|fell|increase[ds]?|jump\w*) (?:by )?\d+(?:\.\d+)? ?(?:%|percent)|(?:rise|increase|surge|spike|drop|decline) in|\d+ ?(?:%|percent)|"
    r"statistics|figures show|homicid\w+|tall(?:y|ies)|october 7(?:th)?|7 october|7 octobre|7 de octubre|9/11|anniversaire|aniversario)(?!\w)|(?<=\d)%")
_RECORD = re.compile(r"(?i)(?<!\w)(?:(?:deadliest|worst|bloodiest|biggest|largest|heaviest|first|most \w+) (?:[\w-]+ ){0,3}?(?:attacks?|strikes?|raids?|bombings?|ambush|assault|massacres?|air ?strikes?|clashes|barrage|incursion)|"
                     r"(?:attaque|frappe|attentat|embuscade|massacre)s? (?:\w+ ){0,3}?(?:les? |la )?plus meurtri\w+|pire (?:attaque|attentat|massacre)|(?:peor|mayor|pior|maior) (?:ataque|atentado|masacre|massacre)|ataque m[áa]s mort\w+)(?!\w)")
# Ordinary crime. It counts only with an armed group or a terror attack behind it, or with soldiers as the target.
_CRIME = re.compile(r"(?i)(?<!\w)(?:knife\w*|knives|stabb\w+|machetes?|hammer attack|axe attack|arson\w*|shootings?|shooters?|shot dead|gunman|drive-by|(?:car|truck|vehicle|van)[ -](?:ramm\w+|attack)|"
                    r"couteau|poignard\w*|incendies? criminels?|fusillade|cuchill\w+|apuñal\w+|tiroteo|tirador|faca|esfaque\w+|tiroteio|serial killer|domestic)(?!\w)")
_BEHIND = re.compile(r"(?i)(?<!\w)(?:militants?|jihad\w*|djihad\w*|yihad\w*|rebels?|rebelles?|rebeldes|insurg\w*|terror\w*|gunmen|armed (?:men|group|gang)s?|hommes armés|groupes? armés?|soldiers?|troops|soldats?|soldados|islamic state|"
                     r"état islamique|estado islámico|isis|isil|jnim|m23|frn|adf|codeco|wagner|al-?shabaab|al-?qaeda|boko haram|iswap|rsf|houthis?|hezbollah|hizballah|hamas|taliban|ttp|pkk|eln|farc|epp|shining path|sendero luminoso|gangs?|"
                     r"cartel\w*|paramilitar\w*|islamists?|extremists?|militi\w*|separatists?|(?-i:WAM|CAM)|resistencia mapuche)(?!\w)")
_RAMMING = re.compile(r"(?i)(?<!\w)(car|truck|vehicle|van)[ -]ramm\w+(?: attack)?")
_CLAUSE = re.compile(r"[;:,–—|]|\s-\s|\.\s|\b(?:as|after|while|amid|following|alors que|après|mientras|tras|enquanto|après que)\b", re.I)


def is_act(title):
    """True when the headline reports an armed act that happened."""
    t = _fold(title)
    if _CRIME.search(t) and not _BEHIND.search(t):
        return False
    if _TOTAL.search(t) and not _RECORD.search(t):
        return False
    t = _RAMMING.sub(r"\1 attack", t)
    if _NOT_ACT.search(t):
        return False
    try:
        import look_back
        if look_back.is_look_back({'title': t}):
            return False
    except Exception:
        pass
    try:
        import handover                          # bodies that come back, and funerals (Dec 31 2026)
        if handover.is_handover(title):
            return False
    except Exception:
        pass
    for rx in _ACTS:
        for m in rx.finditer(t):
            # Talk that governs the act: "threatens to strike", "warns of an attack".
            start = 0
            for c in _CLAUSE.finditer(t[:m.start()]):
                start = c.end()
            before = t[start:m.start()][-60:]
            if not _TALK.search(before) and not _MODAL.search(m.group(0)):
                return True
    return False


# ── One event, two outlets ────────────────────────────────────────────────
_WORDNUM = {}
for _i, _ws in enumerate(('zero', 'one', 'two deux dos dois', 'three trois tres três', 'four quatre cuatro quatro', 'five cinq cinco', 'six seis',
                          'seven sept siete sete', 'eight huit ocho oito', 'nine neuf nueve nove', 'ten dix diez dez', 'eleven onze once', 'twelve douze doce doze',
                          'thirteen treize trece treze', 'fourteen quatorze catorce catorze', 'fifteen quinze quince', 'sixteen seize dieciséis dezesseis')):
    for _w in _ws.split():
        _WORDNUM[_w] = _i
for _w, _i in (('twenty', 20), ('vingt', 20), ('veinte', 20), ('vinte', 20), ('thirty', 30), ('trente', 30), ('treinta', 30), ('trinta', 30), ('forty', 40), ('quarante', 40),
               ('cuarenta', 40), ('quarenta', 40), ('fifty', 50), ('cinquante', 50), ('cincuenta', 50), ('cinquenta', 50), ('sixty', 60), ('soixante', 60), ('hundred', 100), ('cent', 100)):
    _WORDNUM[_w] = _i
_KINDS = (('drone', r"drones?|درون|مسيّ?رة"), ('air', r"air ?strikes?|frappes? aériennes?|warplanes?|jets|bombardeo\w*|غار[ةا]"), ('missile', r"missiles?|misiles?|mísseis|rockets?|roquettes?|cohetes|صاروخ\w*"),
          ('bomb', r"bomb(?:ing|er|e)?s?|blast|explosion|ied|landmine|atentado"), ('ambush', r"ambush\w*|embuscade|emboscada"), ('shelling', r"shell\w*|artillery|mortar|obus|قصف"),
          ('behead', r"behead\w*|decapit\w*|décapit\w*"), ('abduct', r"abduct\w*|kidnap\w*|enlev\w*|enlèv\w*|secuestr\w*|sequestr\w*|raptad\w*"), ('taken', r"seiz\w+|captur\w+|falls? to|fell to|tombe\w* aux mains|s'empare\w*"))
_KIND_RX = [(k, re.compile(r"(?<!\w)(?:" + p + r")(?!\w)", re.I)) for k, p in _KINDS]
_PLAIN = set(("attack attacks attaque ataque strike strikes frappe kill kills killed killing dead death deaths tués tué morts mort muertos mortos wounded injured people civilians civils civiles civis soldiers soldats "
              "soldados troops forces army armée military militaires militants rebels rebelles terrorists gunmen armed hommes armés least more than over after near says said officials sources local village villages town city "
              "drone drones missile missiles rocket rockets air airstrike airstrikes north south east west northern southern eastern western central including report reports news video breaking this week world state region province "
              "border with from into against during their that have been against between during president government minister national security christians children women family islamic group extremists islamists jihadist jihadists "
              "dans avec pour plus moins près frontière région selon leurs dont enfants femmes famille groupe").split())


def _numbers(t):
    t = re.sub(r"(?<=\d),(?=\d{3})", '', t.lower())
    out = {int(n) for n in re.findall(r"(?<![\w.])\d{1,5}(?![\w%])", t)}
    out |= {_WORDNUM[w] for w in re.findall(r"[^\W\d_]+", t) if w in _WORDNUM}
    return {n for n in out if n >= 2 and not 1900 <= n <= 2100}


def _plain(w):
    return ''.join(c for c in unicodedata.normalize('NFD', w.lower()) if not unicodedata.combining(c))


_PLAINSET = {_plain(w) for w in _PLAIN}


_SMALL = {'with', 'from', 'after', 'near', 'says', 'said', 'over', 'that', 'this', 'their', 'have', 'been', 'dans', 'pour', 'avec', 'para', 'least', 'more', 'than', 'breaking', 'officials', 'official', 'witnesses'}


def _event(title, slug):
    t = _fold(title)
    rx = _rx(slug)
    towns = {_plain(m.group(0)) for m in rx['town'].finditer(t)}
    names, people, seats, _ = _P[slug]
    home = re.compile(_L + r"(?:" + names + r"|" + people + r"|" + seats + r")" + _R, re.I)
    rest = home.sub(' ', t)
    words = {_plain(w)[:7] for w in re.findall(r"(?<!\w)[A-ZÀ-Þ][\w'-]{3,}", rest) if _plain(w) not in _PLAINSET}
    stems = {w[:5] for w in (_plain(x) for x in re.findall(r"[^\W\d_]{4,}", rest)) if w not in _SMALL and w not in _WORDNUM}
    return {'n': _numbers(t), 'stems': stems, 'towns': towns, 'words': words, 'kinds': {k for k, r in _KIND_RX if r.search(t)}}


def _same(a, b):
    score = 0
    both = a['n'] & b['n']
    if a['n'] and b['n'] and not both and not any(max(x, y) <= 3 * min(x, y) for x in a['n'] for y in b['n']):
        return False                    # 2 dead and 12 dead are two events
    if both:
        score += 2 if max(both) >= 5 else 1
    if a['towns'] & b['towns']:
        score += 1
    if a['kinds'] & b['kinds']:
        score += 1
    score += min(2, len(a['words'] & b['words']))
    common = len(a['stems'] & b['stems'])
    if common >= 3 and common >= 0.6 * min(len(a['stems']), len(b['stems'])):
        score += 2                      # nearly the same headline
    # Death counts grow in the first hours, so different counts are not a "no". They ask for more proof.
    return score >= (3 if a['n'] and b['n'] and not both else 2)


_SOCIAL = re.compile(r"(?i)telegram|t\.me|reddit|bluesky|bsky|nitter|twitter|(?:^|\W)x\.com|facebook|youtube|tiktok|instagram|social")
_FEED = re.compile(r"(?i)^(?:rss|gnews|google ?news|gdelt|newsapi|brave|feed|news|web|unknown|n/a|none)(?:$|:)|news\.google\.|[+%=]")
_TAIL = re.compile(r"(?i)[\s.]*(?:\(.*\)|\.com|\.net|\.org|\.co\.\w+|afrique|africa|africain|arabic|english|en español|world|news|online|international|website|tv)$")


# "Drone strike kills 10 in Mali - reports": the last word says who told it, not who published it.
_NOT_OUTLET = re.compile(r"^(?:[a-zà-ÿ]+ ){0,2}(?i:reports?|officials?|sources?|police|army|military|ministry|minister|governor|mayor|media|witnesses|residents|locals|medics|hospital|"
                         r"un|ngos?|monitors?|survivors?|video|photos?|pictures|live|updates?|analysis|opinion|rapports?|médias|autorités|armée|témoins|fuentes|ejército|policía|fontes|polícia)(?: says?)?$")


def _publisher(a):
    """The publisher as a reader knows it ("Le Figaro"), or '' when the story names none."""
    given = _fold(a.get('outlet')) if isinstance(a.get('outlet'), str) else ''
    if given and not _FEED.search(given) and not _NOT_OUTLET.match(given):
        return given[:60]
    title = _fold(a.get('title'))
    tail = title.rsplit(' - ', 1)[1].strip() if ' - ' in title else ''
    if 0 < len(tail) <= 60 and not _NOT_OUTLET.match(tail):
        return tail
    src = a.get('source')
    src = _fold(src.get('name') if isinstance(src, dict) else src)
    if src and not _FEED.search(src) and not _NOT_OUTLET.match(src):
        return src[:60]
    m = re.match(r"https?://([^/:?#]+)", str(a.get('url') or a.get('link') or ''))
    host = m.group(1).lower() if m else ''
    return '' if 'news.google.' in host else re.sub(r"^www\.", '', host)


def _brand(name):
    b = _fold(name).lower().replace('www.', '')
    for _ in range(3):
        c = _TAIL.sub('', b).strip()
        if not c or c == b:
            break
        b = c
    return re.sub(r"[^a-z0-9\u0600-\u06ff]", '', _plain(b)) or _fold(name).lower()


def _when(a):
    for k in ('published', 'publishedAt', 'pubDate', 'published_at', 'date', 'seendate', 'pub'):
        v = a.get(k)
        if not v:
            continue
        s = str(v).strip()
        try:
            if re.match(r"^\d{8}T?\d{6}Z?$", s):
                d = datetime.strptime(re.sub(r"\D", '', s), '%Y%m%d%H%M%S')
            elif re.match(r"^\d{4}-\d\d-\d\d", s):
                d = datetime.fromisoformat(s.replace('Z', '+00:00'))
            else:
                d = parsedate_to_datetime(s)
            return d if d.tzinfo else d.replace(tzinfo=timezone.utc)
        except Exception:
            continue
    return None


def find(articles, slug, now=None):
    """The attack inside `slug` that most outlets report this week, or None."""
    try:
        if slug not in _P:
            return None
        import evidence_rules as er
        now = now or datetime.now(timezone.utc)
        rows, seen = [], set()
        for a in articles or []:
            if not isinstance(a, dict) or not a.get('title'):
                continue
            kind = ' '.join(str(a.get(k) or '') for k in ('source_type', 'feed_type', 'platform', 'kind'))
            if _SOCIAL.search(kind) or _SOCIAL.search(str(a.get('url') or a.get('link') or '')[:60]):
                continue
            outlet = _publisher(a)
            if not outlet or _SOCIAL.search(outlet) or outlet.startswith('@'):
                continue
            title = _fold(er.headline_of(a))
            key = (_brand(outlet), title.lower())
            if key in seen:
                continue
            seen.add(key)
            when = _when(a)
            if when and (now - when > timedelta(days=WINDOW_DAYS) or when - now > timedelta(days=1)):
                continue
            if is_act(title) and inside(title, slug):
                rows.append((title, key[0], outlet, when, a, _event(title, slug)))
        best = None
        for i, r in enumerate(rows):
            group = [r] + [q for j, q in enumerate(rows) if j != i and _same(r[5], q[5])
                           and not (r[3] and q[3] and abs(r[3] - q[3]) > timedelta(days=SAME_EVENT_DAYS))]
            brands = {q[1] for q in group}
            if len(brands) >= 2 and (best is None or len(brands) > best[0]):
                best = (len(brands), r, group)
        if not best:
            return None
        n, r, group = best
        names, used = [], set()
        for q in group:
            if q[1] not in used:
                used.add(q[1])
                names.append(q[2])
        # The newest report of the event gives the plain-English reason.
        lead = max(group, key=lambda q: (q[3] is not None, q[3] or now, q is r)) if all(q[3] for q in group) else r
        return {'level': ACT_LEVEL, 'outlets': names[:8], 'count': n, 'title': str(lead[4].get('title') or '')[:240],
                'url': lead[4].get('url') or lead[4].get('link') or '', 'outlet': lead[2]}
    except Exception as e:
        try:
            print('[Confirmed act] %s: skipped (%s)' % (slug, str(e)[:100]))
        except Exception:
            pass
        return None

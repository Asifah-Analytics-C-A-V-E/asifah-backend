"""
strike_signs.py -- Asifah Analytics -- SHARED MODULE: reported signs that one country prepares to strike another
v1.0.0 -- 28 December 2026
v1.0.2 -- 28 December 2026: an order for another strike is a plan. The country's own expulsion of diplomats is no sign
v1.0.1 -- 28 December 2026: after a strike, news of that strike is not a sign of the next one

WHY IT EXISTS
  In December 2026 the press reported for ten days that Washington was planning strikes on Cuba, and
  that tankers and other aircraft moved to Florida. The tracker had no line for either, so it read
  Cuba's danger as falling. This file reads four kinds of sign, from headlines that a scan has:

    planning    officials plan, prepare or weigh a strike
    aircraft    tankers, bombers or strike aircraft move toward the country
    ships       warships move to the country or stand off it
    diplomats   an embassy closes, or its staff leave

THE RULES
  * Planning reads L3 when two outlets report it, each from its own work, and an official stands
    behind the reports. It reads L2 before that. It never reads more than L3: a plan is not an act.
  * Aircraft read L3 when two outlets report the move. One outlet reads L2. Never more than L3.
  * Ships and diplomats give no level here. They count for the banner only.
  * ONE STORY COUNTS ONCE. "NYT reports" in ten papers is one report, by the New York Times. The
    same headline in two papers is one report. A rewrite that names no source of its own adds
    nothing to the count.
  * A story from another part of a headline ("warship seen as Trump weighs a strike") supports a
    report. It can't make one.
  * A sign counts for seven days. Then it is gone.

THE BANNER
  It shows when two kinds of sign are confirmed inside the same seven days. It carries the time at
  which it ends if nothing new comes, so a page can hide it on time. It changes no level. It says
  what is reported. It never says that a strike will come.
  When a strike has happened, only signs from after that strike count. A headline from after it that
  looks back at it ("ready to talk following the strikes") is not a plan for another one.

THE RIPPLE TEST
  A country gets a level from this file only when its profile says what the sign means in the
  country, in the region, on the continent and in the world. With one of the four missing, the
  signs are read and shown, and the level stays at 0.

HOW ANOTHER TRACKER USES IT
  Write a PROFILE (see CUBA below) and call read(items, PROFILE). Start with live=False: the
  signs are then read and reported, and no level comes out.

It fetches nothing by itself, apart from feeds(), and calls no AI. Text is matched in lower case
with accents off.
"""

import re
import unicodedata
from datetime import datetime, timedelta, timezone

__version__ = '1.0.2'

DAYS = 7
CONFIRM = 2
KINDS = ('planning', 'aircraft', 'ships', 'diplomats')
SCOPES = ('local', 'region', 'continent', 'world')


def fold(s):
    s = ''.join(c for c in unicodedata.normalize('NFKD', str(s or '')) if not unicodedata.combining(c)).lower()
    return ' '.join(s.replace('\u2019', "'").replace('\u2018', "'").replace('\u201c', '"').replace('\u201d', '"').split())


# ── Who acts ─────────────────────────────────────────────────────────────
_US = (r"(?:\bu\. ?s\.(?: ?a\.)?(?!\w)|\bus\b|\busa\b|\bunited states\b|\bamerican?\b|\bwashington\b|\bpentagon\b|\bwhite house\b|\btrump\b|\bhegseth\b|"
       r"\b(?:south|cent|afri|euc|indopa)com\b|\b(?:southern|central) command\b|\bjoint chiefs\b|\bee\.? ?uu\b\.?|\beeuu\b|\beu\b(?= (?:esta |prepara|planea|planifica|evalua|considera|analiza|contempla|ataca|envia|desplieg))|\bestados unidos\b|\bestadounidens\w+|"
       r"\bpentagono\b|\bcasa blanca\b|\bcomando sur\b|\beua\b|\betats-unis\b|\bmaison blanche\b|\bпентагон\w*|\bсша\b|\bтрамп\w*|\bбел\w+ дом\w*|美国|美军|美國|美軍|五角大楼|特朗普)")
ACTORS = {
    'us': {'name': 'the United States', 'rx': _US,
           'official': (r"\bpentagon\w*\b|\bwhite house\b|\bcasa blanca\b|\btrump\b|\bhegseth\b|\brubio\b|\bvance\b|\b(?:south|cent|afri)com\b|\b(?:southern|central) command\b|"
                        r"\bcomando sur\b|\bjoint chiefs\b|\b(?:u\.s\.|us|american|defen[cs]e|military|administration|senior|top) (?:\w+ )?(?:officials?|leaders|commanders|planners|chiefs?|aides|advisers)\b|"
                        r"\bofficials\b|\b(?:team trump|administration)\b|\bfuncionarios\b|\bfuentes (?:oficiales|militares|de defensa)\b|\bgobierno (?:de )?(?:trump|ee\.? ?uu)|пентагон|трамп|五角大楼|特朗普")},
    'israel': {'name': 'Israel', 'rx': r"(?:\bisrael\w*|\bidf\b|\bnetanyahu\b|\beisenkot\b|\bjerusalem\b|израил\w*|以色列)",
               'official': r"\bidf\b|\bnetanyahu\b|\beisenkot\b|\bisraeli? (?:\w+ )?(?:officials?|army|military|cabinet|minister|security cabinet)\b|\bofficials\b"},
    'russia': {'name': 'Russia', 'rx': r"(?:\brussia\w*|\bmoscow\b|\bkremlin\b|\bputin\b|\brusia\b|\bmoscu\b|росси\w*|кремл\w*|俄罗斯)",
               'official': r"\bkremlin\b|\bputin\b|\bofficials?\b|\bintelligence\b"},
    'china': {'name': 'China', 'rx': r"(?:\bchina\w*|\bchinese\b|\bbeijing\b|\bpla\b|\bxi jinping\b|китай|中国|解放军)",
              'official': r"\bpla\b|\bxi jinping\b|\bofficials?\b|\bintelligence\b"},
}

# Newsrooms that report from officials themselves. The key is the report's owner.
NEWSROOMS = {
    'nyt': r"new york times|\bnyt\b", 'wsj': r"wall street journal|\bwsj\b", 'wapo': r"washington post|\bwapo\b", 'cnn': r"\bcnn\b",
    'cbs': r"\bcbs\b", 'nbc': r"\bnbc\b", 'abc': r"\babc(?: news|7\w*)?\b", 'ap': r"associated press|\bap(?: news)?\b", 'reuters': r"\breuters\b",
    'afp': r"\bafp\b|agence france", 'axios': r"\baxios\b", 'bloomberg': r"\bbloomberg\b", 'politico': r"\bpolitico\b", 'usa today': r"\busa today\b",
    'fox': r"\bfox news\b", 'atlantic': r"\bthe atlantic\b", 'semafor': r"\bsemafor\b", 'miami herald': r"\bmiami herald\b|nuevo herald", 'bbc': r"\bbbc\b",
    'zeteo': r"\bzeteo\b", 'intercept': r"\bthe intercept\b", 'rolling stone': r"\brolling stone\b", 'efe': r"\befe\b", 'the hill': r"\bthe hill\b",
    'ft': r"\bfinancial times\b", 'guardian': r"\bthe guardian\b", 'economist': r"\bthe economist\b", 'military times': r"\bmilitary times\b|\bdefense one\b",
    'twz': r"\bthe war zone\b|\btwz\b", 'haaretz': r"\bhaaretz\b", 'times of israel': r"\btimes of israel\b", 'channel 12': r"\bchannel 12\b|\bn12\b", 'kan': r"\bkan(?: news)?\b",
    'ynet': r"\bynet\w*\b", 'walla': r"\bwalla\b", 'jpost': r"\bjerusalem post\b", 'channel 13': r"\bchannel 13\b", 'al jazeera': r"\bal jazeera\b",
}
_ROOMS = [(k, re.compile(rx)) for k, rx in NEWSROOMS.items()]

# ── 1. Planning ──────────────────────────────────────────────────────────
# A strike, a raid, an invasion. Not a deal, a labour strike, a sale or aid.
_FORCE = (r"(?:\b(?:air ?|drone |missile |military |covert |land |ground |pre-?emptive |limited |targeted |major |new |possible |potential )*strikes?\b(?! (?:deal|accord|agreement|balance|tone|a |an |at the heart|by |over pay|vote|action by))|"
          r"\b(?:military|armed|covert|kinetic|ground|land|amphibious|airborne|air|special|commando|combat) (?:\w+ )?(?:action|operations?|options?|interventions?|incursions?|campaign|assaults?|attacks?|raids?|scenarios?|missions?|force|offensive|invasion|moves?)\b|"
          r"\b(?:invasion|invade|invading|occupation|air ?strikes?|bombing|bombardment|bomb|raid|assault|attack(?:s|ing)?(?! (?:on|against) (?:press|media))|war ?plan\w*|battle|regime[- ]change (?:operation|mission)|military (?:planning|plans?)|(?:strike|attack|invasion|battle|contingency) (?:plans?|planning|options?|packages?))\b|"
          r"\b(?:use (?:of )?|by |military )force\b|\b(?:kill|capture|assassinat\w*|matar|capturar|asesinar)\b(?: \w+){0,5} (?:leaders?|presidents?|officials?|commanders?|dirigentes|lideres|castro)\b|\btarget(?:ing|s)? (?:\w+ ){0,3}(?:facilities|sites|bases|inside|in)\b|"
          r"\b(?:operacion(?:es)?|accion(?:es)?|opciones|intervencion|escenarios?|ofensiva|campana|ataques?|incursion|maniobras|planes) (?:\w+ )?(?:militar\w*|armad\w+|encubiert\w+|terrestres?|aere\w+)\b|"
          r"\b(?:ataques?|ataca\w*|atacar|bombarde\w+|invasion|invadir|asalto aereo|ocupacion)\b|\b(?:operacao|operacoes|acao|opcoes|intervencao|ataques?) militar\w*|"
          r"\b(?:operation|frappes?|option|intervention|action)s? militaires?\b|\bfrappes\b|"
          r"удар\w*|вторжен\w*|военн\w+ (?:операци|действ|акци|вмешательств)\w*|空袭|打击|军事行动|军事选项|入侵|军事打击)")
_PLAN = (r"(?:\b(?:plans?|planned|planning|planners?|prepar\w+|ready(?:ing)?|ramp\w* up|steps? up|stepped up|weigh\w*|consider\w*|options?|mull\w*|eye[sd]?|eyeing|ponder\w*|"
         r"draw(?:s|ing|n)? up|drew up|lay(?:s|ing)? (?:the )?groundwork|laid (?:the )?groundwork|groundwork|develop(?:s|ing|ed)?|review(?:s|ed|ing)?|discuss(?:es|ed|ing)?|looking at|look(?:s|ed)? at|"
         r"brief(?:s|ed|ing)?|scenarios?|contingenc\w+|evaluat\w+|assess(?:es|ing)|explor(?:es|ing)|plot(?:s|ting)|intensif\w+|accelerat\w+|expands? plans|moves? into place|positions? for|poised|"
         r"ask(?:s|ed) for|orders? plans|gam(?:es|ing) out|has plans|expands?|expanding|present(?:s|ed)?|on the table|"
         r"plane[as]\w*|planea\w*|planes|planific\w+|prepara\w*|preparativos|contempla\w*|evalua\w*|analiza\w*|estudia\w*|sopesa\w*|baraja\w*|opciones|escenarios?|sienta (?:las )?bases|alista\w*|ultima (?:los )?planes|"
         r"planeja\w*|avalia\w*|prepare\w*|envisage\w*|etudie\w*|planifie\w*)\b|"
         r"план\w*|готов\w*|рассматрива\w*|подготов\w*|обсужда\w*|вариант\w*|计划|准备|考虑|方案|选项|策划)")
# Words that mean force only beside the armed forces, or as a "possible operation".
_SOFT = re.compile(r"\b(?:operations?|intervention|action|options|plans?|missions?|campaign|incursion|operacion(?:es)?|accion(?:es)?|intervencion|opciones|planes|mision|maniobras)\b")
_ARMED = re.compile(r"\b(?:pentagon\w*|military|(?:south|cent|afri|euc|indopa)com|(?:southern|central) command|hegseth|joint chiefs|troops|army|militar\w*|comando sur|idf)\b|пентагон|军")
_MAYBE = re.compile(r"\b(?:possible|potential|major|large-scale|wide-scale|massive|posible|potencial|eventual)\b(?: \w+){0,2} (?:operations?|intervention|mission|incursion|operacion(?:es)?|intervencion|incursion)\b")
_SOFT_NOT = re.compile(r"\b(?:sanction\w*|sancion\w*|tariff\w*|oil|petroleo|travel|viajes|remittanc\w*|remesas|visa\w*|trade|embargo|economic|economic[oa]s?|aid|ayuda|diplomatic|talks|negotiat\w*|dialog\w*|humanitarian|legal|rescue|evacuat\w*|prison\w*|detention|deport\w*|migra\w*|refugee\w*|budget|staff|contract\w*|coast guard search)\b")
# Called off, denied, or doubted by the one who would act.
_OFF = re.compile(
    r"\b(?:fades?|faded|no (?:more|further|new|additional|other|second)\b[^,;:]{0,40}\b(?:planned|plans?|expected|needed)|not (?:looking for|seeking|interested in)|no (?:\w+ )?plans?|without plans?|rules? out|ruled out|ruling out|den(?:y|ies|ied)|not (?:\w+ )?(?:considering|planning|weighing|preparing|imminent to)|isn't (?:considering|planning)|"
    r"shelv\w+|cancel\w*|calls? off|called off|back(?:s|ed)? (?:away|down|off)|decid\w+ against|holds? off|postpon\w*|abandon\w*|drops? plans?|scraps?|stands? down|unlikely|"
    r"no (?:habra|preve|planea|busca\w*) (?:mas|nuevos|otros)|descarta\w*|niega\w*|desmiente\w*|no (?:planea|prepara|contempla|preve|hay planes)|sin planes|cancela\w*|suspende\w*|aplaza\w*|не планиру\w*|исключ\w*|отверг\w*|опроверг\w*|否认|排除)\b")
# Not news of a plan: votes, opinion, a look back, a poll, a game, another kind of story.
_NOT_NEWS = re.compile(
    r"\b(?:opinion|editorial|op-ed|column|podcast|explainer|explained|analysis|analisis|essay|book|film|movie|documentary|history|historical|histor(?:ia|ico)|anniversar\w*|aniversario|"
    r"years? ago|decades? ago|hace \w+ anos|declassified|desclasificad\w+|1[89]\d\d|200\d|201\d|bay of pigs|bahia de cochinos|missile crisis|crisis de los misiles|kennedy|northwoods|cold war|guerra fria|"
    r"would be (?:a |an )?\w*|seria un \w+|mistake|error estrategico|what (?:if|could|would|to know|we know)|que pasaria|simulat\w+|war ?games?|exercises?|drills?|ejercicios?|"
    r"sanctions? (?:strike|plan)|tariffs?|aranceles|cyber\w*|baseball|beisbol|mass (?:exodus|migration)|exodo|migrants?|migrantes|evacuation plan|(?:military|security) (?:aid|assistance|sales?|support|cooperation)|ayuda militar)\b")
# Politics at home. In the lead only: "Trump weighs strikes amid alarm in Congress" is still news of a plan.
_POLITICS = re.compile(r"\b(?:senat\w*|congress\w*|house (?:votes?|passes|rejects|democrats|republicans)|lawmakers?|democrats?|republicans?|legislators?|war powers|votes?|voted|voting|bill|resolution|polls?|survey|encuesta|senadores?|congreso)\b")
_ASKS = re.compile(r"^[^;:]*\?|^(?:\W*)(?:what|why|how|could|would|will|is|are|can|should|did|does|do|who|when|que|por que|como|podria|puede|cual\w*|quien|assessing|understanding|explaining|inside)\b")
# Another government speaks, warns or prepares: not the actor's plan.
_OTHERS = (r"\b(?:russian?|moscow|kremlin|chinese|china|beijing|iran(?:ian)?|tehran|mexic\w+|brazil\w*|brasil\w*|colombian?|venezuelan?|un|u\.n\.|onu|eu|european union|caricom|celac|pope|vatican|spain|canada|france|germany|turkey|"
           r"sheinbaum|lula|petro|guterres|rusia|ruso|iran|zakharova|lavrov|ryabkov)\b(?: (?!plan)[\w'-]+){0,3} (?:warn\w*|condemn\w*|reject\w*|denounc\w*|oppos\w*|urg\w+|slam\w*|criticiz\w*|criticis\w*|demand\w*|vow\w*|"
           r"advierte\w*|condena\w*|rechaza\w*|denuncia\w*|pide\w*|exige\w*|critica\w*|prepar\w*|offers?|ofrece\w*)\b")
# An official's own words, with a name on them. "Officials say" has no name, so it is not one.
_ON_RECORD = re.compile(r"\b(?:pentagon|white house|casa blanca|trump|hegseth|rubio|vance|(?:south|cent|afri)com|joint chiefs|pentagono|idf|netanyahu|katz|kremlin|putin)\b[^,;]{0,40}"
                        r"\b(?:says?|said|tells?|told|confirms?|confirmed|announces?|announced|vows?|dice|dijo|confirma|anuncia)\b")

# ── 2. Aircraft ──────────────────────────────────────────────────────────
_PLANE = re.compile(
    r"\b(?:(?:aerial )?refuel(?:l)?ing (?:tankers?|planes?|aircraft|jets)|(?:air force|aerial|military|kc-?135|kc-?46|air) (?:refuel\w* )?tankers?|tanker (?:aircraft|planes?|jets|fleet)|kc-?(?:135|46|10)\w*|"
    r"bombers?|b-?(?:1|1b|2|52|52h|21)s?\b(?! visa)|stealth (?:fighters?|jets?|bombers?|aircraft)|f-?(?:35|22|15|16|18)\w{0,2}s?|fighter (?:jets?|aircraft|squadrons?|planes?)|warplanes?|strike aircraft|attack (?:aircraft|jets|planes)|"
    r"combat (?:aircraft|jets|planes)|gunships?|ac-?130\w*|ea-?18g?|growlers?|a-?10s?|"
    r"aviones? (?:cisternas?|militares|de (?:combate|guerra|reabastecimiento)|furtivos?|caza\w*)|cisternas? aere\w+|bombarderos?|cazas?(?: (?:furtivos?|de combate|f-?\d\d\w*))|cazas|cazabombarderos?|cacas f-?\d\d|avioes de (?:combate|reabastecimento)|"
    r"avions? (?:ravitailleurs?|de chasse|de combat)|bombardiers?)\b|самолет\w*-?заправщик\w*|заправщик\w*|бомбардировщик\w*|истребител\w*|加油机|轰炸机|战斗机|战机")
_TANKERS = re.compile(r"\btankers\b|\bcisternas\b")          # the bare word: counts only beside the actor or a base, and with no oil in the headline
_OIL = re.compile(r"\b(?:oil|crude|fuel (?:tankers?|shipments?|cargo|blockade)|diesel|petrol\w*|petroler\w*|gasolin\w*|seiz\w*|blockade|bloqueo|sanction\w*|shadow fleet|lng|cargo|barrels?|ship-to-ship|vessels?|crudo|incauta\w*|"
                  r"russian tankers?|iranian tankers?|venezuelan tankers?|tanker (?:truck|trucks|owners?|rates?)|loads?|buques?|нефт\w*)\b")
_GO = (r"\b(?:arriv\w*|deploy\w*|send(?:s|ing)?|sent|head(?:s|ed|ing)?|descend\w*|surg(?:e|es|ed|ing)|spotted|seen|tracked|fl(?:y|ies|ew|ying|own|ights?)|reposition\w*|position(?:s|ed|ing)?|mov(?:e|es|ed|ing)|converg\w*|amass\w*|gather\w*|mass(?:es|ed|ing)|"
       r"dispatch\w*|flock\w*|pour\w*|stream\w*|land(?:s|ed|ing)|join\w*|station\w*|build-?up|reinforc\w*|bolster\w*|rush\w*|relocat\w*|forward[- ]deployed|circl\w*|patrol\w*|swarm\w*|"
       r"lleg\w+|envi\w+|despl\w+|traslad\w+|sobrevuel\w+|posicion\w+|concentr\w+|vuel\w+|moviliz\w+|manda\w*|refuerz\w+|aterriz\w+|cheg\w+|deplo\w+|arrive\w*|envoie\w*)\b|"
       r"перебр\w*|прибы\w*|направ\w*|отправ\w*|замеч\w*|размест\w*|抵达|部署|飞往|增派|派遣|集结|飞抵")
_PLANE_NOT = re.compile(
    r"\b(?:struck|hit|hits|bombed|bombs|strikes (?:cuba|havana|targets)|launched (?:the )?strikes?|shot down|shoots? down|crash\w*|deport\w*|commercial|airlines?|charter|museum|air ?show|retir\w+|sale|sell\w*|buys?|purchase\w*|order(?:s|ed) \d+ (?:new )?f-?\d+|"
    r"firefight\w*|wildfires?|humanitarian|relief|aid flights?|withdr\w+|leav(?:e|es|ing)|return(?:s|ed|ing)? home|going home|retira\w*|regresan|intercept\w*|bombardeo\b|1[89]\d\d|years? ago|anniversar\w*|exercise|drills?|ejercicio\w*|"
    r"(?:jets?|aircraft|warplanes?|bombers?|f-?\d\d\w{0,2}) (?:strike|attack|bomb|hit|pound|target)s?(?! (?:group|wing|squadron|fighters?|aircraft))|f-?\d\d\w{0,2} (?:air ?)?strikes|"
    r"bomber jacket|suicide bomber|car bomb\w*|bomber (?:suspect|kills)|bombers? kill|explain\w*|asi son|how \w+ work)\b|[?\u00bf]")

# ── 3. Ships, for a tracker that has no reader of its own ───────────────────
_SHIP = re.compile(r"\b(?:warships?|(?:navy|naval) (?:\w+ )?(?:ships?|vessels?|destroyers?|fleet|task force)|destroyers?|(?:aircraft )?carriers?(?: (?:strike )?group)?|amphibious (?:\w+ )?(?:ships?|group)|submarines?|"
                   r"buques? (?:de guerra|militar\w*|naval\w*)|portaaviones|destructor(?:es)?)\b|корабл\w*|эсмин\w*|авианос\w*|军舰|航母|驱逐舰")

# ── 4. Diplomats who leave ─────────────────────────────────────────────────
_POST = r"\b(?:embass(?:y|ies)|consulates?|diplomats?|diplomatic (?:staff|personnel|mission|missions|families)|non-?(?:essential|emergency) (?:\w+ )?(?:staff|personnel|employees)|embajadas?|consulados?|diplomatic[oa]s|personal (?:diplomatico|no esencial)|diplomates|ambassades?)\b|дипломат\w*|посольств\w*|大使馆|外交官|使馆"
_OUT = (r"\b(?:withdr\w+|pull(?:s|ed|ing)?(?: out)?|evacuat\w*|leav(?:e|es|ing)|left|depart(?:s|ed|ure|ing)?|clos(?:e|es|ed|ing|ure)|shut(?:s|ters?|tered|ting)?|suspend\w*|draw(?:s|n|ing)? ?down|reduc\w*|cuts? (?:embassy )?staff|recall(?:s|ed)?|relocat\w*|flee\w*|"
        r"retira\w*|evacu\w+|cierra\w*|cerro|ordena\w* (?:la )?salida|repliega\w*|salen|abandona\w*|suspende\w*|reduce\w*|rappel\w*|retire\w*|ferme\w*)\b|эваку\w*|отзыва\w*|отозва\w*|закры\w*|покида\w*|撤离|撤出|关闭|撤走")
_OUT_NOT = re.compile(
    r"\b(?:expel\w*|expuls\w*|persona non grata|kicks? out|orders? (?:\d+ |\w+ )?(?:cuban|russian|iranian|venezuelan|chinese|israeli|its|all) diplomats|visas?|reopen\w*|resum\w+|reabre\w*|reanuda\w*|returns?|attack on (?:the )?embassy|sonic|havana syndrome|"
    r"myster\w+ (?:illness\w*|ailments?)|recruit\w*|budget|worldwide|1[89]\d\d|20[01]\d|years? ago|anniversar\w*|quito|ecuador|denies|niega|not (?:closing|leaving|evacuating)|no plans?|remains? open|sigue abierta|(?:hurricane|huracan|earthquake))\b|[?\u00bf]")

_THROWS_OUT = (r"\b(?:expel\w*|expuls\w*|(?:sever\w*|cut(?:s|ting)?|break(?:s|ing)?|broke|end(?:s|ed|ing)?)(?: \w+){0,3} (?:ties|relations)|"
               r"(?:romp\w+|corta\w*|ruptura)(?: \w+){0,3} (?:relaciones|lazos|vinculos))\b|разрыва\w* (?:дип\w* )?отношен\w*|разорва\w* (?:дип\w* )?отношен\w*|высыла\w*|断交|驱逐")
_HOST_ACTS = r"(?:'s)?(?: (?:government|regime|foreign ministry|gobierno|regimen))? (?:to )?(?:orders?|ordered|tells?|told|gives?|gave|demands?|asks?|closes?|closed|shuts?|kicks?|ordena\w*|ordeno|exige\w*|pide\w*|cierra\w*|da)\b"
# "told to leave Cuba by Havana", "given 48 hours to leave". "Ordered to leave Cuba" alone can be Washington's order to its own staff.
_LEAVE = r"(?:leave|depart|go|get out|out of|salir|irse|abandonar|marcharse)\b"
_HOURS = r"\b(?:(?:\d+|[a-z-]+) (?:hours?|days?)(?: [\w'-]+){0,2} (?:to )?|(?:\d+|[a-z-]+) (?:horas|dias)(?: [\w'-]+){0,2} para )" + _LEAVE + \
         r"|\bgiven (?:a|one|two|until)\b(?: [\w'-]+){1,4} to " + _LEAVE + r"|\b(?:leave|salir de|abandonar) [\w ]{3,20} (?:within|in|en) (?:\d+|[a-z-]+) (?:hours|days|horas|dias)\b"
_TOLD = r"\b(?:told|ordered|asked|instructed|forced|must|have to|given|deben|debe|obligad\w+|tendran que)\b(?: [\w'-]+){0,6}? " + _LEAVE


# ── Small helpers ────────────────────────────────────────────────────────
_SPLIT = re.compile(r"\b(?:as|amid|while|after|despite|before|in case|if|mientras|tras|ante|en medio de|cuando|en plena|al tiempo que|alors que)\b|[;|]|: | - | \u2013 | \u2014 |, (?=(?:including|as|while|report|segun)\b)")
_WORDS = re.compile(r"[^\W_]{3,}", re.U)
_SMALL = frozenset('the and for from with que las los por para una del con report reports reported says said sources source according news'.split())


def headline(a, outlet=''):
    """The headline without the outlet's name at its end. "- NYT" at the end of a TASS headline stays: it says whose report it is."""
    t = str(a.get('title') or '')
    head, _, tail = t.rpartition(' - ')
    end, own = (re.sub(r'[^\w]', '', fold(x)) for x in (tail, outlet or a.get('outlet') or tail))
    return head if head and end and (end in own or own in end or end[:6] == own[:6]) else t


def _when(a):
    for k in ('publishedAt', 'published', 'pubDate', 'date', 'seendate', 'published_at'):
        v = a.get(k)
        if not v:
            continue
        try:
            from evidence_gate import parse_date
            d = parse_date(v)
        except ImportError:
            import banner_gate
            d = banner_gate._parse_dt(v)
        if d:
            return d
    return None


def _outlet(a):
    try:
        from evidence_gate import outlet_of
        return str(outlet_of(a) or '').strip().lower()
    except ImportError:
        import banner_gate
        return str(banner_gate.outlet_of(a) or '').strip().lower()


_SOCIAL = ('facebook', 'x', 'twitter', 'x.com', 'instagram', 'youtube', 'tiktok', 'reddit', 'telegram', 'bluesky', 'threads')


def rows(items, days=DAYS, now=None, skip=None):
    """[(item, outlet, folded headline, date)] of the news items inside the window. No social posts, no undated items."""
    now, out = now or datetime.now(timezone.utc), []
    for a in items or []:
        if not isinstance(a, dict):
            continue
        when = _when(a)
        if when is None or not (now - timedelta(days=days) <= when <= now + timedelta(hours=6)):
            continue
        o = _outlet(a)
        if not o or o in _SOCIAL or str(a.get('feed_type') or '').lower() in ('reddit', 'bluesky', 'telegram', 'social') or (skip and skip(a, o)):
            continue
        out.append((a, o, fold(headline(a, o)), when))
    return out


def _bag(t):
    return frozenset(w[:6] for w in _WORDS.findall(t) if w not in _SMALL)


def _same(a, b):
    return bool(a and b) and len(a & b) / float(len(a | b)) >= 0.8


def origin(outlet, text):
    """Whose report it is: a newsroom's key, 'on the record' for an official's own words, or ''."""
    cited = [k for k, rx in _ROOMS if rx.search(text)]
    if cited:
        return cited[0]
    own = [k for k, rx in _ROOMS if rx.search(outlet)]
    if own:
        return own[0]
    return 'on the record' if _ON_RECORD.search(text) else ''


# ── Reading one headline ───────────────────────────────────────────────────
def _there(profile):
    return r'(?:%s)' % profile['names']


_OWN_PLAN = (r"(?:'s)?(?: (?:government|army|military|leaders?|president|regime|forces|gobierno|ejercito|regimen))? (?:plans to\b|(?:\w+ )?(?:prepar(?:es|ing|ed)|braces?|bracing|vows?|warns?|says?|ready|readies|weighs?|considers?|"
             r"mobili\w+|accuses?|denounces?|strengthens?|refuerza\w*|(?:is|are|esta|estan) (?:ready|prepared|braced|preparad\w+|list[oa]s?)|se prepara|advierte\w*|denuncia\w*|dice|asegura|alista\w*|acusa\w*)\b)")


# After a strike. A look back at it, and words that then mostly speak of the strike that was, unless
# the headline says that it is about a new one.
_BACK = re.compile(r"\b(?:following|after|since|tras|despues de(?:l)?|luego de(?:l)?)\b(?: (?!and |but |y )[\w.'\"-]+){0,5}? (?:air ?)?(?:strikes?|attacks?|bombings?|raids?|ataques?|bombardeos?)\b"
                   r"(?: (?:on|against|in|en|a|al|contra) (?:the |la |el )?[\w'-]+)?")
_NEW = re.compile(r"\b(?:more|further|second|another|new|additional|next|follow-?(?:on|up)|future|again|renewed|fresh|broader|wider|expand\w*|resum\w+|ground|land|invasion|invade|"
                  r"mas|nuev[oa]s?|otr[oa]s?|segund[oa]|adicional\w*|futur[oa]s?|terrestre)\b")
_LOOSE = re.compile(r"\b(?:planned|prepared|weighed|considered|brief(?:s|ed|ing)?|discuss(?:es|ed|ing)?|review(?:s|ed|ing)?|evaluat\w+|assess(?:es|ing)|present(?:s|ed)?|develop(?:s|ing|ed)?|"
                    r"look(?:s|ed|ing)? at|explor(?:es|ing)|scenarios?|drew up|laid (?:the )?groundwork|groundwork|stepped up|intensif\w+|"
                    r"planead[oa]s?|planificad[oa]s?|preparad[oa]s?|evalua\w*|analiza\w*|estudia\w*|escenarios?)\b")

# An order for another strike is the strongest plan there is. It must be for a new strike: "Trump orders strike on
# Cuba" on the day of a strike speaks of the one that was.
_ORDER = re.compile(r"\b(?:orders?|ordered|ordering|authoriz\w+|authoris\w+|approv(?:es|ed|ing)|green-?lights?|green-?lit|gives? (?:the )?(?:green light|go-ahead|order)|signs? off on|"
                    r"ordena\w*|ordeno|autoriza\w*|autorizo|aprueba\w*|aprobo|da (?:luz verde|la orden))\b(?! by\b)(?: (?!no\b|not\b)[\w.'-]+){0,4}? "
                    r"(?:more|further|second|another|new|additional|fresh|renewed|wider|broader|mas|nuev[oa]s?|otr[oa]s?|segund[oa]|adicional\w*)(?: [\w.'-]+){0,2}? "
                    r"(?:air ?strikes?|strikes?|attacks?|bombings?|raids?|ataques?|bombardeos?)\b"
                    r"|\b(?:ordena\w*|ordeno|autoriza\w*|autorizo|aprueba\w*|aprobo)(?: [\w.'-]+){0,3}? (?:ataques?|bombardeos?) (?:adicionales?|nuevos)\b")


def planning(text, profile, struck=False):
    """'report' when the headline itself reports the actor's plan against the country, 'aside' when it only
    mentions one next to other news, '' for neither. struck: the headline is from after a strike."""
    actor, there = ACTORS[profile.get('actor', 'us')], _there(profile)
    # "After Venezuela, is Cuba next?" and "Venezuela-style strikes" are not about Venezuela.
    text = re.sub(r"\b(?:after|since|like|unlike|beyond|following|tras|despues de) (?:the )?" + there + r"(?:'s)?(?=[,:;]|$)|" + there + r"(?:[- ](?:style|like)\b|(?:'s)? (?:playbook|model|scenario)\b)", ' ', text)
    # "Is Cuba next? Trump weighs strikes": the news is behind the question.
    ask, _, news = text.rpartition('? ')
    asked = False
    if ask and len(news.split()) >= 5 and re.search(there, text):
        text, asked = news, True
    if struck:
        asked = asked or bool(re.search(there, text))
        text = _BACK.sub(' ; ', text)
        text = text if _NEW.search(text) else _LOOSE.sub(' ', text)
    parts = [p for p in _SPLIT.split(text) if p and p.strip()] or [text]
    if not (asked or re.search(there, text)) or _OFF.search(text) or _NOT_NEWS.search(text) or _ASKS.search(text) or re.search(_OTHERS, text) or _POLITICS.search(parts[0]) \
            or re.search(there + _OWN_PLAN, text):
        return ''
    order = _ORDER.search(text) if struck and re.search(actor['rx'] + '|' + actor['official'], text) else None
    if order:
        # "orders new strikes on Iran, Cuba reacts" is an order against Iran.
        at = re.match(r" (?:on|against|in|at|contra|en|a|sobre)((?: (?!as\b|while\b|after\b|amid\b|mientras\b|tras\b)[\w.'-]+){1,5})", text[order.end():])
        if not at or re.search(there, at.group(1)):
            return 'report'
    who, hard, plan = re.compile(actor['rx'] + '|' + actor['official']), re.compile(_FORCE), re.compile(_PLAN)
    armed = _ARMED.search(text)

    def force(p):
        """Words of force and words of planning, on two different words."""
        soft = _SOFT.search(p) and (armed or _MAYBE.search(p)) and not _SOFT_NOT.search(text)
        spans = [m.span() for m in hard.finditer(p)] + ([m.span() for m in _SOFT.finditer(p)] if soft else [])
        return any(m.start() >= e or m.end() <= b or (m.start() == b and m.end() < e) for m in plan.finditer(p) for b, e in spans)

    named = who.search(text) or any(rx.search(text) for _, rx in _ROOMS)      # "NYT: planning intensifies for strike on Cuba"
    if not named or not force(text):
        return ''
    if any(force(p) and (asked or re.search(there, p)) for p in parts):
        return 'report'
    for p in parts:
        if force(p) and who.search(p):
            # The country stands in another part: next to its own tension that is the report, next to a ship it is an aside.
            other = ' '.join(q for q in parts if q is not p)
            return 'report' if _TENSE.search(other) and not _GOES.search(other) else 'aside'
    return 'aside' if _GOES.search(text) else 'report'


_TENSE = re.compile(r"\b(?:tensions?|tension(?:es)?|crisis|pressure|presion|standoff|economy|economia|claims?)\b")
_GOES = re.compile(r"\b(?:warships?|buque|filmed|spotted|avistad\w+|seen|diplomats?|embass\w+|embajada|tankers?|cisterna|flights?|vuelos)\b")


def aircraft(text, profile):
    """'report' when aircraft move toward the country and the headline names it. 'aside' when the headline
    names only a base that the profile lists."""
    actor = ACTORS[profile.get('actor', 'us')]
    text = re.sub(r"\b(?:restrict|ban|halt|suspend|cancel|bar|prohib|suspend)\w* (?:\w+ ){0,2}(?:flights?|vuelos)\b", ' ', text)      # airlines, not the air force
    if _PLANE_NOT.search(text):
        return ''
    named, near = re.search(_there(profile), text), re.search(profile['bases'], text) if profile.get('bases') else None
    who = re.search(actor['rx'], text)
    plane = _PLANE.search(text) or (_TANKERS.search(text) if (who or near) else None)
    if not plane or not (named or near) or not re.search(_GO, text) or (_OIL.search(text) and not _PLANE.search(text)):
        return ''
    # Another country's aircraft
    if re.search(r"\b(?:russian?|chinese|iranian|cuban|venezuelan|mexican|colombian|rus[oa]s?|chin[oa]s|cuban[oa]s|venezolan[oa]s) (?:air force |military |stealth )?(?:" + r"fighter|bombers?|warplanes?|tankers?|jets?|f-?\d\d|su-?\d\d|tu-?\d\d|aviones|cazas|bombarderos)", text) \
            and not (profile.get('actor') in ('russia', 'china')):
        return ''
    if not who and not near:
        return ''
    return 'report' if named else 'aside'


def ships(text, profile):
    named = re.search(_there(profile), text)
    if not named or not _SHIP.search(text) or not re.search(ACTORS[profile.get('actor', 'us')]['rx'], text) or not re.search(_GO, text) or _PLANE_NOT.search(text):
        return ''
    return 'report'


def diplomats(text, profile):
    if not re.search(_there(profile), text) or _OUT_NOT.search(text):
        return ''
    # The country's own diplomats abroad are another story.
    if re.search(r"\b(?:%s) (?:embass\w+|diplomats?|ambassador|consulate)\b" % profile.get('people', 'xxx'), text) or \
            re.search(r"\b(?:embajada|diplomatic\w+|embajador) (?:cuban[oa]s?|de %s en)\b" % profile.get('id', 'xxx'), text):
        return ''
    # The country throws them out, or breaks ties: its own act, not a sign that the other side prepares a strike.
    there = _there(profile)
    if re.search(_THROWS_OUT, text) or re.search(r"(?<!\bin )(?<!\ben )(?<!\bfrom )" + there + _HOST_ACTS, text) or re.search(_HOURS, text) or \
            re.search(_TOLD, text) and re.search(r"\b(?:by|por) (?:the )?" + there + r"|" + there + r"(?:'s \w+(?: \w+)?)? (?:says?|said|announces?|dice|anuncia)\b", text):
        return ''
    return 'report' if re.search(_POST, text) and re.search(_OUT, text) else ''


_READ = {'planning': planning, 'aircraft': aircraft, 'ships': ships, 'diplomats': diplomats}


# ── Counting ─────────────────────────────────────────────────────────────
def _sign(kind, hits, profile, now, days):
    """hits: [(item, outlet, text, date, 'report'|'aside')] -> one sign, or None."""
    if not hits:
        return None
    actor = profile.get('actor', 'us')
    hits = sorted(hits, key=lambda h: h[3])
    reports, seen = [], []              # one per paper and per wording
    for h in hits:
        bag = _bag(h[2])
        if h[4] == 'report' and not any(h[1] == o or _same(bag, b) for o, b in seen):
            seen.append((h[1], bag))
            reports.append(h)
    outlets = sorted({h[1] for h in hits})
    owners, dates = {}, []
    if kind == 'planning':
        for h in reports:
            owner = origin(h[1], h[2])
            if owner:
                owners[owner] = max(owners.get(owner, h[3]), h[3])
        # An official behind the reports: named in a headline, or a newsroom that reports from officials.
        official = bool(set(owners) - {'on the record'}) or any(re.search(ACTORS[actor]['official'], h[2]) for h in reports)
        sure = len(owners) >= CONFIRM and len({h[1] for h in hits}) >= CONFIRM and official
        dates = sorted(owners.values(), reverse=True)
    else:
        newest = {}
        for h in hits:
            newest[h[1]] = max(newest.get(h[1], h[3]), h[3])
        distinct = {h[1] for h in reports}
        asides = {h[1] for h in hits if h[4] == 'aside'}
        # A headline that names only the base supports one that names the country.
        sure = len(distinct) >= CONFIRM or (len(distinct) == 1 and len(distinct | asides) >= CONFIRM)
        dates = sorted((newest[o] for o in (distinct | asides if distinct else distinct)), reverse=True)
    if not reports:
        return None
    until = (dates[CONFIRM - 1] if sure and len(dates) >= CONFIRM else reports[-1][3]) + timedelta(days=days)
    lead = sorted(reports, key=lambda h: (str(h[0].get('language') or 'en')[:2] != 'en', bool(re.search(r'[^\x00-\u024f\u2010-\u2030]', h[0].get('title') or '')), kind == 'planning' and not origin(h[1], h[2]), -h[3].timestamp()))
    return {'kind': kind, 'grade': 'corroborated' if sure else 'single_source', 'outlets': outlets[:8], 'outlet_count': len(outlets),
            'reports_by': sorted(owners) if kind == 'planning' else [], 'until': until.isoformat(), 'newest': hits[-1][3].isoformat(),
            'items': [dict(h[0], outlet=h[1]) for h in lead[:4]]}


# ── The words ────────────────────────────────────────────────────────────
def _names(n):
    return {2: 'Two', 3: 'Three', 4: 'Four', 5: 'Five'}.get(n, str(n))


def _say(sign, profile):
    who, name = ACTORS[profile.get('actor', 'us')]['name'], profile['name']
    sure = sign['grade'] == 'corroborated'
    return {
        'planning': ('Two or more outlets, each with its own sources, report that %s plans possible strikes on %s. A plan is not an order.' % (who, name)) if sure else
                    'Outlets report that %s plans possible strikes on %s. The reports go back to one source, so this is not confirmed.' % (who, name),
        'aircraft': 'Two or more outlets report that military aircraft move toward %s. They can carry out or support a strike. They can also be a show of force.' % name if sure else
                    'One outlet reports that military aircraft move toward %s. No second outlet confirms it.' % name,
        'ships': 'Two or more outlets report warships near %s.' % name if sure else 'One outlet reports warships near %s.' % name,
        'diplomats': 'Two or more outlets report that embassy staff leave %s.' % name if sure else 'One outlet reports that embassy staff leave %s.' % name,
    }[sign['kind']]


SHORT = {'planning': 'Strike planning', 'aircraft': 'Military aircraft on the move', 'ships': 'Warships nearby', 'diplomats': 'Diplomats leaving'}
ACT = {'planning': 'reported strike planning', 'aircraft': 'military aircraft on the move'}


def _link(a):
    src, own = a.get('source'), a.get('outlet') or ''
    names = [str(a.get('title') or '').rpartition(' - ')[2], src.get('name') if isinstance(src, dict) else src]
    name = next((n for n in names if n and str(n).lower() == own.lower()), own)      # "Reuters", not "reuters"
    return {'title': headline(a), 'outlet': name, 'url': a.get('url') or a.get('link') or ''}


def ripple_line(profile):
    r = profile.get('ripple') or {}
    return ' '.join(r.get(k, '') for k in SCOPES).strip()


def _pass(profile):
    r = profile.get('ripple') or {}
    return all(str(r.get(k) or '').strip() for k in SCOPES)


def _day(d):
    try:
        from zoneinfo import ZoneInfo
        d = d.astimezone(ZoneInfo('America/New_York'))
    except Exception:
        pass
    return '%s %d' % (d.strftime('%B'), d.day)


def banner(signs, profile, now=None, struck=False):
    """The 'strike preparation' banner, or None. Two kinds of sign, both confirmed in the last seven days."""
    sure = [signs[k] for k in KINDS if k in signs and signs[k]['grade'] == 'corroborated']
    if len(sure) < 2:
        return None
    ends = sorted((datetime.fromisoformat(s['until']) for s in sure), reverse=True)[1]
    if ends <= (now or datetime.now(timezone.utc)):
        return None
    who, name = ACTORS[profile.get('actor', 'us')]['name'], profile['name']
    kinds = [SHORT[s['kind']].lower() for s in sure]
    listed = kinds[0] + ' and ' + kinds[1] if len(kinds) == 2 else ', '.join(kinds[:-1]) + ' and ' + kinds[-1]
    return {
        'version': __version__, 'on': True, 'count': len(sure), 'title': 'Signs of strike preparation around %s%s' % (name, ' after the strike' if struck else ''),
        'text': '%s kinds of sign are confirmed this week%s: %s. Steps like these can come before %s strike by %s on %s. They can also be pressure alone.'
                % (_names(len(sure)), ', all from after the strike' if struck else '', listed, 'another' if struck else 'a', who, name),
        'signs': [{'kind': s['kind'], 'label': SHORT[s['kind']], 'say': _say(s, profile), 'outlets': s['outlets'], 'outlet_count': s['outlet_count'],
                   'headline': _link(s['items'][0])}
                  for s in sure],
        'note': 'Each sign is on two or more outlets. This banner changes no level. If no new report comes, it goes away on %s.' % _day(ends),
        'until': ends.isoformat(),
    }


def read(items, profile, now=None, own=None, struck_at=None, skip=None, days=DAYS):
    """Everything this file knows about one country.

    items      the scan's news items
    own        {'ships': [items]} for a sign that the tracker reads itself
    struck_at  the time of a confirmed strike: only later reports count
    skip       f(item, outlet) -> True for an outlet that does not count (state media)

    {'signs': {kind: sign}, 'level': 0-3, 'planning'|'aircraft': level row, 'banner': banner or None}"""
    now = now or datetime.now(timezone.utc)
    week = [r for r in rows(items, days, now, skip) if not struck_at or r[3] > struck_at]
    signs, out = {}, {'version': __version__, 'country': profile['id'], 'live': bool(profile.get('live')), 'signs': {}, 'level': 0, 'banner': None}
    for kind in KINDS:
        if own and kind in own:
            hits = [r + ('report',) for r in rows(own[kind], days, now, skip) if not struck_at or r[3] > struck_at]
        else:
            hits = [r + (how,) for r in week for how in [planning(r[2], profile, bool(struck_at)) if kind == 'planning' else _READ[kind](r[2], profile)] if how]
        s = _sign(kind, hits, profile, now, days)
        if s:
            signs[kind] = s
    passed = _pass(profile)
    for kind, s in signs.items():
        s['say'] = _say(s, profile)
        s['would_be'] = (3 if s['grade'] == 'corroborated' else 2) if kind in ACT and passed else 0
        s['level'] = s['would_be'] if profile.get('live') else 0
        if kind in ACT:
            s['act'] = ACT[kind]
            s['ripple'] = {k: (profile.get('ripple') or {}).get(k, '') for k in SCOPES}
            if s['would_be'] == 3:
                s['say'] += ' ' + ripple_line(profile)
    out['signs'] = signs
    out['level'] = max([s['level'] for s in signs.values()] or [0])
    out['banner'] = banner(signs, profile, now, struck=bool(struck_at))
    return out


def public(got):
    """What a page or another tracker needs of read(): no raw items, and one clear headline for each sign."""
    keep = ('kind', 'grade', 'level', 'would_be', 'outlets', 'outlet_count', 'reports_by', 'newest', 'until', 'say')
    return {'version': got['version'], 'country': got['country'], 'live': got['live'], 'level': got['level'],
            'signs': {k: dict({x: v[x] for x in keep if x in v}, headline=_link(v['items'][0])) for k, v in got['signs'].items()}}


# ── Headlines to ask for ───────────────────────────────────────────────────
def feeds(profile, get, pause=None):
    """The profile's own Google News searches, seven days back. Free. get(url) -> bytes or None. Never raises."""
    import urllib.parse
    import xml.etree.ElementTree as ET
    where = {'en': ('en-US', 'US', 'US:en'), 'es': ('es-419', 'US', 'US:es-419')}
    out = []
    for lang, q in profile.get('searches') or ():
        hl, gl, ceid = where[lang]
        try:
            body = get('https://news.google.com/rss/search?q=%s&hl=%s&gl=%s&ceid=%s' % (urllib.parse.quote(q + ' when:7d'), hl, gl, ceid))
            for item in ET.fromstring(body).findall('.//item')[:40] if body else ():
                src = item.find('source')
                outlet, title = (src.text or '').strip() if src is not None else '', (item.findtext('title') or '').strip()
                if title:
                    out.append({'title': title, 'outlet': outlet, 'source': {'name': outlet or 'Google News'}, 'url': (item.findtext('link') or '').strip(),
                                'publishedAt': item.findtext('pubDate') or '', 'language': lang, 'feed_type': 'rss'})
        except Exception as e:
            print('[Strike Signs] %s search skipped: %s' % (profile['id'], str(e)[:80]))
        if pause:
            pause()
    return out


# ── Profiles ─────────────────────────────────────────────────────────────
CUBA = {
    'id': 'cuba', 'name': 'Cuba', 'actor': 'us', 'live': True,
    'names': r"(?:\bcuba(?:n|ns|na|nas|no|nos)?\b|\bhavana\b|\bla habana\b|куб(?:а|у|ы|е|ой|ин\w*)\b|гаван\w*|古巴|哈瓦那)",
    'people': 'cuban|cuban\'s',
    'bases': r"(?:\bflorida\b|\bkey west\b|\bhomestead\b|\btampa\b|\bmacdill\b|\bguantanamo\b)",
    'ripple': {
        'local': 'In Cuba, the threat alone can empty shops and put the army on alert.',
        'region': 'In the region, Florida, Mexico and the Caribbean would receive people who leave by sea.',
        'continent': 'In the Americas, governments must choose a side, after the US raid in Venezuela in January.',
        'world': 'In the world, Russia and China must show what their support for Havana is worth.',
    },
    'searches': (
        ('en', 'Cuba (strike OR strikes OR "military options" OR "military action" OR "military operation") (Pentagon OR Trump OR officials)'),
        ('en', 'Cuba (tankers OR bombers OR "fighter jets" OR "F-35" OR "KC-135" OR warplanes) (Florida OR "Puerto Rico" OR military)'),
        ('en', 'Cuba (embassy OR diplomats) (leave OR withdraw OR evacuate OR close)'),
        ('es', 'Cuba ("aviones cisterna" OR bombarderos OR cazas OR "opciones militares" OR "ataque militar" OR "operación militar") (EEUU OR Pentágono)'),
    ),
}

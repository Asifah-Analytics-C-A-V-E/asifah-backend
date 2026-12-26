"""
hub_spokes.py -- Asifah Analytics -- SHARED MODULE (byte-identical wherever it is used)
v1.3.0 -- 26 December 2026 (Portuguese words, for Brazil's lines only; v1.2.0: Colombia's armed groups as a hub; v1.1.0: El Salvador,
          the Dominican Republic and Haiti's gangs)

THE US SPOKE READER, FOR OTHER HUBS (China, North Korea, Russia, El Salvador,
the Dominican Republic, Haiti's gangs, Colombia's armed groups).

Writes spoke:<hub>:<country> for spoke_wheel_reader (and so the GPI) from the
articles a tracker has ALREADY fetched. No fetches of its own, no extra scans.

WHY IT EXISTS (the Dec 24 2026 check of the China wheel)
  * Taiwan, Japan, India, Vietnam, Pakistan, Afghanistan and North Korea sat on
    the China wheel at the country's OWN level, so a bombing in Pakistan lit a
    line to Beijing.
  * The North Korea wheel was defined and nothing wrote to it.

SAME RULES AS us_spokes.py, which does the grading, dating and headlines:
  an item counts only when one headline, or one sentence, names BOTH sides;
  a thread is live on two outlets; volume alone tops out at L2; L3 needs a
  clash on two outlets or two live pressure threads; a line is lit only with a
  real headline behind it. Only the words differ, and they are here.

  PRESSURE   clash       shots, rammings, water cannon, incursions met by force
             penalties   sanctions, tariffs, trade and export bans
             friction    threats, protests, accusations
             forces      drills, launches, patrols (where hostile=True)
  SUPPORT    arms        weapons sales and military technology
             forces      joint drills, troops sent to help (where hostile=False)
             money       trade, loans, investment, oil, aid
  TALKS      talks       meetings and negotiations between the two
  PULLBACK   pullback    troops leaving, or trade falling

PUBLIC API
  update(hub, country, items, node_class, why, hostile=False, ...) -> payload
  build(hub, country, items, ...) -> payload (pure, no I/O)

Every function fails quietly: a spoke problem must never stop a scan.

COPYRIGHT (c) 2025-2026 Asifah Analytics. All rights reserved.
"""

import json
import re
from datetime import datetime, timezone, timedelta

import us_spokes as _us

VERSION = '1.3.0'
SHOWN = 140                    # how much of a headline the page shows

# ── Who is named ────────────────────────────────────────────────────────
HUBS = {
    # The sea, the newspapers and Taiwan's own "China" companies are not Beijing.
    'china': re.compile(
        r"(?<!south )(?<!east )(?<!indo-)\bchina\b(?! (?:sea|daily|morning post|airlines|steel|times|post)\b)(?!-south)|\bchina's\b|\bchinese\b(?! (?:new year|food|restaurant|taipei))"
        r"|\bbeijing\b|\bxi\b(?!['’]an)|\bpla\b(?! threat)|\bpeople's liberation army\b|\bwang yi\b|\bwang huning\b"
        r"|\bchin[oa]s?\b|\bchin[êe]s(?:es|as?)?\b|\bpequim\b|\bpek[ií]n\b|\bchine\b|\bchinois\w*|китай\w*|пекин\w*|الصين\w*|بكين|چین|چینی|चीन\w*|trung quốc|bắc kinh|\bchin(?:y|ami|ach|om|sk\w+)\b|\bpekin\w*"
        r"|中国(?!時報|时报|航空)|中國(?!時報|航空)|北京|習近平|习近平|中共|解放軍|解放军|중국|베이징|\bçin\b", re.I),
    'dprk': re.compile(
        r"\bnorth[ \-]korean?s?\b|\bn\.? ?korean?s?\b|\bdprk\b|\bpyongyang\b|\bkim jong[ \-]un\b|\bkim yo[ \-]jong\b|\bkcna\b"
        r"|북한|北朝鮮|朝鮮|朝鲜|평양|김정은|김여정|кндр|северн\w+ коре\w*|пхеньян\w*|كوريا الشمالية|بيونغ يانغ", re.I),
    'russia': _us._RX['russia'],
    # v1.1.0: Haiti's neighbours and its gangs.
    'el_salvador': _us._RX['el_salvador'],
    'dominican_republic': _us._RX['dominican_republic'],
    # A gang, by its name or by the word. Read only beside Haiti (see _MUST).
    'haiti_gangs': re.compile(
        r"\bviv ansanm\b|\bgran grif\b|\b400 mawozo\b|\b5 segond\b|\bch[ée]rizier\b|\bizo\b|\bgangs?\b|\bgangsters?\b|\bgang[- ]\w+"
        r"|\bbandits?\b|\bpandill\w+|\bbandas? (?:armadas?|criminal\w*|haitianas?)\b|\bbandas\b|\bbandes? arm[ée]es?\b", re.I),
    # v1.2.0: the ELN, the FARC dissidents and the Clan del Golfo, by name.
    'colombia_groups': re.compile(
        r"\bELN\b|\bnational liberation army\b|\bej[ée]rcito de liberaci[óo]n nacional\b|\bfarc\b|\bdisiden(?:cias?|tes?)\b|\bdissidents?\b(?= (?:fighters?|rebels?|front|groups?|factions?|camp))"
        r"|\bclan del golfo\b|\bgulf clan\b|\bsegunda marquetalia\b|\bmordisco\b|\bcalarc[áa]\b|\bguerr?ill(?:a|as|ero|eros|ero[s]?)\b|\bcolombian (?:rebels?|guerr?illas?|armed groups?)\b|\brebels?\b", re.I),
}
_COUNTRY = dict(_us._RX)
_COUNTRY['us'] = _us.US_RX
_COUNTRY['dprk'] = HUBS['dprk']
_COUNTRY['china'] = HUBS['china']
_COUNTRY['south_korea'] = re.compile(
    r"\bsouth[ \-]korean?s?\b|\bs\.? ?korean?s?\b|\bseoul\b|\brok\b|\blee jae[ \-]myung\b|\bpanmunjom\b|한국|서울|이재명|韓国|韩国", re.I)
_COUNTRY['pakistan'] = re.compile(_us.WORDS['pakistan'] + r"|\bgwadar\b|\bcpec\b", re.I)
_COUNTRY['taiwan'] = re.compile(_us.WORDS['taiwan'] + r"|\bkinmen\b|\bmatsu islands?\b|\bpratas\b|\blai ching[ \-]te\b|台海|赖清德|賴清德", re.I)
# v1.2.0: Colombian headlines name the region or the president, not the country.
_COUNTRY['colombia'] = re.compile(_us.WORDS['colombia'] + r"|\barauca\b|\bcauca\b|\bnari[ñn]o\b|\bnorte de santander\b|\bc[úu]cuta\b|\btib[úu]\b|\boca[ñn]a\b|\bputumayo\b|\bcaquet[áa]\b|\bguain[íi]a\b|\bbuenaventura\b|\btumaco\b|\bmedell[íi]n\b", re.I)
_COUNTRY['japan'] = re.compile(_us.WORDS['japan'] + r"|\btakaichi\b|\bsenkakus?\b|\bjsdf\b|尖閣|高市", re.I)

for _k in _us.LOCAL:                          # v1.3.0: a country whose news is in its own language
    _COUNTRY[_k] = _us.home_rx(_k)

NAMES = {'us': 'the US', 'dprk': 'North Korea', 'south_korea': 'South Korea', 'philippines': 'the Philippines', 'china': 'China',
         'russia': 'Russia', 'iran': 'Iran', 'haiti': 'Haiti', 'el_salvador': 'El Salvador',
         'dominican_republic': 'the Dominican Republic', 'haiti_gangs': "Haiti's gangs",
         'colombia_groups': "Colombia's armed groups"}

# Names that belong to the same story, so neither is "somebody else".
_ALLIES = {('dprk', 'us'): ('south_korea', 'japan'), ('dprk', 'south_korea'): ('us', 'japan'), ('dprk', 'japan'): ('us', 'south_korea'),
           ('russia', 'dprk'): ('ukraine',), ('dprk', 'russia'): ('ukraine',),
           # El Salvador's soldiers fight Haiti's gangs with Dominican help.
           ('haiti_gangs', 'el_salvador'): ('haiti',), ('haiti_gangs', 'haiti'): ('el_salvador', 'dominican_republic'),
           ('dominican_republic', 'el_salvador'): ('haiti',),
           # The ELN fights on both sides of one border, and the US helps against it.
           ('colombia_groups', 'colombia'): ('venezuela', 'us'), ('colombia_groups', 'venezuela'): ('colombia', 'us')}

# v1.1.0: a third name that must stand beside the two. El Salvador has gangs of
# its own, so a gang story counts on this line only when it names Haiti too.
_MUST = {('haiti_gangs', 'el_salvador'): 'haiti', ('dominican_republic', 'el_salvador'): 'haiti'}

# ── What is happening ───────────────────────────────────────────────────
def _c(*parts):
    return [re.compile(p, re.I) for p in parts]


_T = {
    'strikes': _c(
        r"\bwater cannons?\b|\bramm(?:s|ed|ing)\b|\bcollid\w+|\bcollision\b|\b(?:border|naval|deadly|armed|maritime) (?:clash|skirmish)\w*|\bclash(?:es|ed)? (?:with|between|near|at|on|over|along)\b"
        r"|\b(?:shot down|shoots down|opens? fire|opened fire|warning shots|artillery fire|shell(?:s|ed|ing))\b|\bexchange(?:s|d)? (?:of )?(?:gun)?fire\b"
        r"|\b(?:launch|begin|conduct|start|announc|extend|resum)\w*\b[\w\s,'’\-]{0,40}\b(?:maritime|sea|naval|law.?enforcement|military|special|enforcement)\b[\w\s,'’\-]{0,20}\b(?:operation|campaign|enforcement|blockade|quarantine)\b"
        r"|\bblockad(?:e|es|ed|ing)\b|\bencircl\w+|水砲|水炮|放水|開火|开火"),
    'penalties': _c(
        r"\bsanction(?:s|ed|ing)?\b|\bblacklist\w*|\btariffs?\b|\btrade war\b|\bembargo\b|\bexport (?:controls?|curbs?|bans?|restrictions?)\b"
        r"|\b(?:ban|bans|banned|banning|curb|curbs|halt|halts|suspend|suspends|restrict|restricts|block|blocks)\b[\w\s,'’\-]{0,30}\b(?:imports?|exports?|seafood|shipments?|goods|rare.earths?|minerals|flights|travel|tourists?|visas?|apps?|investment)\b"
        r"|\b(?:import|travel|seafood|trade) (?:ban|curb|restriction)s?\b|\banti-?dumping\b|\basset freeze\b|制裁|関税|关税|關稅|輸出規制|出口管制|санкци\w*|пошлин\w*|عقوبات|sankcj\w*"),
    'friction': _c(
        r"\bthreat(?:en|ens|ened|ening|s)?\b|\bultimatum\b|\bpressur(?:e|es|ed|ing)\b|\bcoerc\w+|\bwarn(?:s|ed|ing|ings)?\b(?! (?:citizens|systems?|shots?|network|radar))|\bslam(?:s|med)?\b"
        r"|\bcondemn\w*|\bdenounc\w+|\baccus(?:e|es|ed|ing|ation|ations)\b|\brebuk\w+|\bsummon(?:s|ed)?\b|\bprotest(?:s|ed)?\b|\blodg(?:e|es|ed) (?:a )?(?:stern|strong|solemn|formal|diplomatic)?\s*(?:protest|representations?)\b"
        r"|\breject(?:s|ed)?\b|\bviolat\w+|\bprovo(?:ke|kes|cation|cative)\w*|\bdisput(?:e|es|ed)\b|\bintrud\w+|\bintrusion\w*|\bincursion\w*|\binvasion\b|\binvade\b|\bannex\w*|\bhostile\b|\bspy(?:ing)?\b|\bespionage\b|\bcyber.?attack\w*|\bhack(?:ed|ers|ing)?\b"
        r"|\bdemand(?:s|ed)\b|\bgrey.?zone\b|\bgray.?zone\b|\bstandoff\b|\bface.?offs?\b|\brow\b|\brift\b|抗議|抗议|警告|譴責|谴责|威脅|威胁|非難|угро\w+|осужда\w+|يهدد|يدين"),
    'arms': _us._THREADS['arms'] + _c(
        r"\bj-?(?:10|35)\w*\b|\bjf-?17\b|\bpl-?15\b|\bhq-?\d+\b|\bdual.?use\b|\bdrone (?:parts|components|engines)\b|\b(?:missile|nuclear|satellite|military) (?:technology|cooperation|parts|components|partnership)\b|\b(?:military|defen[cs]e) (?:pact|treaty|alliance|agreement)\b"
        r"|\b(?:shells|munitions|ammunition|artillery)\b[\w\s]{0,25}\b(?:to|for|from)\b|\bsubmarines?\b[\w\s]{0,20}\b(?:deliver|deal|handed|commission)\w*|\bs-?400s?\b"),
    'forces': _c(
        r"\b(?:joint|military|naval|live-?fire|air|war|combined)[\w\s\-]{0,12} (?:exercises?|drills?|patrols?|wargames?|war games)\b|\bdrills?\b|\bwar games?\b|\b(?:warships?|coast ?guard|navy|carriers?|bombers?|fighter jets?|warplanes?|aircraft|jets|drones?|vessels?|ships?|balloons?|sorties|frigates?|destroyers?|submarines?)\b[\w\s,'’\-]{0,35}\b(?:near|around|off|into|enter\w*|cross\w*|approach\w*|circl\w*|sail\w*|detect\w*|patrol\w*|deploy\w*|spott\w*)\b"
        r"|\b(?:detect|track|report|scrambl|spot)\w*\b[\w\s,'’\-]{0,35}\b(?:warships?|warplanes?|aircraft|sorties|vessels?|jets|drones?|balloons?|coast ?guard|missiles?)\b|\badiz\b|\bmedian line\b|\bairspace\b"
        r"|\b(?:fir|launch|test|test-?fir|lob)(?:e|es|ed|ing|s)?\b[\w\s,'’\-]{0,40}\b(?:missiles?|projectiles?|rockets?|icbms?|satellites?)\b|\b(?:missile|rocket|icbm|satellite) (?:launch|test|firing)\w*"
        r"|\b(?:troops?|soldiers?|forces|sappers|engineers|(?:drone )?operators)\b[\w\s,'’\-]{0,30}\b(?:sent|send|deploy\w*|head\w*|arriv\w*|train\w*|fight\w*|mass\w*|build\w*|rotation|killed|near|along|to)\b|\b(?:send|deploy|sent|bring)\w*\b[\w\s,'’\-]{0,24}\b(?:troops?|soldiers?|forces|operators|workers|sappers)\b|\bdmz\b|\bmilitary demarcation line\b|\bbuild-?up\b"
        r"|演習|演习|軍艦|军舰|軍機|军机|共機|共机|戦闘機|ミサイル|海警|발사|미사일"),
    'money': _c(
        r"\binvest(?:s|ment|ments|ing|ors?)?\b|\bloans?\b|\bgrants?\b|\bfinanc(?:e|es|ing)\b|\btrade\b(?! (?:war|ban|curb|restriction|barb|threat|blow|row|dispute|fight))|\b(?:energy|gas|lng|oil|rail|port|mining|copper|lithium|minerals?|nuclear|power|railway|infrastructure) (?:deal|agreement|project|corridor|pact|contract|purchases?|imports?|exports?|shipments?|supplies)\b"
        r"|\bbuy(?:s|ing)?\b[\w\s]{0,20}\b(?:oil|crude|gas|coal|grain)\b|\b(?:oil|crude|coal|gas|fuel|grain|rice|wheat)\b[\w\s,'’\-]{0,25}\b(?:to|from|imports?|exports?|sales|shipments?|deliver\w*)\b|\bcpec\b|\bbelt and road\b|\bgwadar\b|\beconomic corridor\b|\bwakhan\b|\bhumanitarian (?:aid|assistance)\b|\brollover\b|\bdebt\b"
        r"|\b(?:lift|eas|remov|relax|resum)\w*\b[\w\s,'’\-]{0,25}\b(?:sanctions|tariffs|restrictions|bans?|curbs|imports|exports|flights)\b|\btourism\b|\bbridge\b|貿易|贸易|投資|投资|инвестици\w*|торгов\w+|استثمار\w*"),
    'talks': _c(
        r"\btalks\b|\bnegotiat\w+|\bsummit\b|\bmeets?\b|\bmet with\b|\bmeeting\b|\bvisit(?:s|ed|ing)?\b|\bdelegation\b|\b(?:phone|video) call\b|\bholds? (?:a )?call\b|\bdialogue\b|\bdiscuss\w*|\bcooperat\w+|\bstrategic partner\w*|\b(?:ties|relations)\b|\bmediat\w+|\benvoys?\b|\bhosts?\b|\btreaty\b|\bconsultations?\b|\b(?:pragmatic )?communication with\b|\bengagement\b|\bspeaks? (?:by phone|with)\b|\brecogni[sz]\w+"
        r"|會談|会谈|会談|首脳|訪問|访问|переговор\w*|встреч\w*|визит\w*|محادثات|زيارة"),
    'pullback': _c(
        r"\b(?:withdr[ae]w\w*|pull(?:s|ed|ing)? (?:out|back)|disengag\w+|troop (?:cuts?|reductions?))\b"),
}

# The US reader's own words too: they carry the Spanish, French and Arabic.
for _k in ('penalties', 'friction', 'money', 'talks'):
    _T[_k] = _T[_k] + _us._THREADS[_k]
_T['friction'] += _c(r"\bpresion\w*|\badvi(?:erte|rti[óo])\w*|\bromp(?:er|e|i[óo])\b|\brechaza\w*|\bdisputa\w*|\bcritica\b|\bavertit\b|\bcondamne\w*")
_T['money'] += _c(r"\bswap\b|\bcompr(?:a|an|ar|ó|as)\b|\bexporta\w*|\bimporta(?:r|ci\w+|n)\b|\bcr[ée]ditos?\b|\bcomercio\b|\bdeuda\b|\bobras?\b|\bpuerto\b|\blitio\b|\bcobre\b|\bprêts?\b|\bdette\b|\bbarrage\b|\bpont\b")
_T['talks'] += _c(r"\bviaj(?:a|ará|ó|e)\b|\breuni(?:rse|ó|rá|eron)\b|\bvisit(?:a|ará|ó)\b|\brelaciones\b|\bembajador\w*|\bcumbre\b|\bacuerdos?\b|\bvisite\b|\baccords?\b|\bambassadeur\b")

# v1.1.0: words only these hubs need. Nothing here changes another hub's line.
_FIGHT = _c(
    r"\battack(?:s|ed|ing|ers?)?\b|\bkill(?:s|ed|ing|ings)?\b|\bmassacre\w*|\bgun ?battles?\b|\bshoot-?outs?\b|\bgunfire\b|\bambush\w*|\boffensive\b|\bburn(?:s|ed|t|ing)?\b|\bkidnap\w*|\bclash\w*|\bfighting\b|\braid(?:s|ed)?\b|\bstorm(?:s|ed)?\b|\bseiz(?:e|es|ed)\b"
    r"|\bataca\w*|\bataques?\b|\bmat(?:a|an|aron|ó|ado|ados)\b|\bmuert[oa]s?\b|\babatid\w+|\benfrentamientos?\b|\bemboscada\w*|\bofensiva\b|\bmasacre\w*|\bsecuestr\w+|\bcombates?\b"
    r"|\battaqu\w+|\btu[ée]e?s?\b|\bmorts?\b|\baffrontements?\b|\bembuscade\w*|\bkidnapp\w*|\bincendi\w+")
_TROOPS = _c(
    r"\btroops?\b|\bsoldiers?\b|\bforces?\b|\barmy\b|\bmilitary\b|\boffensive\b|\boperation\b|\bdeploy\w*|\btropas\b|\bsoldados?\b|\bmilitares\b|\bfuerza armada\b|\bej[ée]rcito\b|\befectivos\b|\bcontingente\b|\bdespli\w+|\bofensiva\b|\boperativos?\b"
    r"|\bsoldats?\b|\btroupes?\b|\bmilitaires?\b|\barm[ée]e\b")
_HUB_T = {
    'haiti_gangs': {'strikes': _FIGHT},
    'colombia_groups': {'strikes': _FIGHT + _c(r"\bbomb(?:s|ed|ing|ings)?\b|\bbombarde\w+|\bexplosi\w+|\bdrones?\b|\batentados?\b|\bmasacre\w*|\bstrikes?\b|\bairstrikes?\b")},
    'el_salvador': {'forces': _TROOPS,
                    'pullback': _c(r"\bretir(?:a|an|ar|ó|aron|ada|arán?)\b|\bretrait\b|\bretire(?:r|nt)?\b")},
    'dominican_republic': {
        'forces': _TROOPS,
        'friction': _c(r"\bborder (?:closure|closed|wall|fence|shut)\w*|\bclos(?:e|es|ed|ing) (?:the |its )?border\b|\bcierre (?:de la )?front\w+|\bfronti[eè]re ferm[ée]e\b"),
        'migration': _c(r"\bdeport\w*|\bexpuls\w+|\bexpel\w*|\brepatri\w+|\bmigrants?\b|\bmigrantes?\b|\bmigraci[óo]n\b|\birregular(?:es)? haitian\w+|\brefoul\w+"),
    },
}
# "They will leave when the hostages come home" and a troop rotation are not a pull-out.
_NOT_LEAVING = re.compile(
    r"\b(?:will|would|won['’]t|not|no|if|when|until|unless|once|could|may|might|plans?|vows?|rotat\w+|rel(?:ief|iev\w+)|replac\w+|volunt\w+|cuando|hasta|si|podr[íi]a\w*|relev\w+|reempla\w+|rotaci[óo]n|si|quand|jusqu\w*|remplac\w+)\b", re.I)

_JOINT = re.compile(r"\bjoint\b|\btogether\b|\bcombined\b|共同|合同演習|联合军演", re.I)
_CALM = re.compile(r"\b(?:lift|eas|remov|relax|drop|end)\w*\b[\w\s,'’\-]{0,30}\b(?:sanctions|tariffs|ban|bans|curbs|restrictions|controls)\b", re.I)
_SEAS = re.compile(r"\b(?:the )?(?:sea of japan|(?:south|east) china sea|indian ocean|west philippine sea)\b", re.I)
_WEST = re.compile(r"(?:%s)|\bE\.?U\.?\b|\b(?i:european union|brussels|u\.?n\.? security council)\b" % _us._US_CASED + r"|(?i:%s)" % _us._US_WORDS)
_FALLING = re.compile(r"\b(?:fall|falls|fell|falling|drops?|dropped|slump\w*|plung\w+|slid(?:e|es|ing)?|halv(?:e|es|ed)|plummet\w*|shrink\w*|collaps\w+|dry up|dries up)\b|\bcuts? (?:back|off)\b|\bcut\b(?=[\w\s'’]{0,20}\b(?:oil|exports?|imports?|trade)\b)", re.I)
_RISING = re.compile(r"\b(?:more|record|ris(?:e|es|ing)|rose|surg\w+|jump\w*|soar\w*|grow\w*|increas\w+|expand\w*)\b", re.I)
_NOT_NEWS = re.compile(r"\b(?:cup|olympic\w*|football|soccer|badminton|cricket|table tennis|volleyball|basketball|box office|film|k-?pop|horoscope|recipe|asian games)\b", re.I)
_LONG_AGO = re.compile(r"\b(?:years?|months?|decades?) (?:after|since|on from)\b|\banniversary\b|\b(?:after|since) (?:the )?(?:19|20)\d\d\b|\b(?:19|20)\d\d (?:clash|war|incident)", re.I)
_NO_THIRD = ('talks', 'pullback')          # only when nobody else is in the headline

WORDS = {'strikes': 'clashes or coercive operations', 'penalties': 'sanctions or trade curbs', 'friction': 'threats, protests or accusations',
         'arms': 'weapons or military cooperation', 'forces': 'military activity', 'money': 'trade, investment or aid', 'talks': 'talks and visits',
         'pullback': 'troops pulling back or trade falling', 'migration': 'deportations and migration'}


def _others(hub, country):
    skip = {hub, country} | set(_us._SAME_STORY.get(country, ())) | set(_ALLIES.get((hub, country), ()))
    return [rx for k, rx in _COUNTRY.items() if k not in skip]


def _third_party_did_it(text, pos, hub_rx, here, others):
    """'US sanctions Chinese refiners over Iranian oil' is Washington's act, not
    a quarrel between China and Iran: the last name before the word is the doer."""
    before = text[max(0, pos - 45):pos]
    last = lambda rxs: max([m.end() for rx in rxs for m in rx.finditer(before)], default=-1)
    return last(others) > last((hub_rx, here))


def _first_after(text, pos, here, others):
    """'... operation east of Taiwan over Japan's talks' happens at Taiwan, so it
    is not a clash with Japan. True when no other place is named first."""
    rest = text[pos:]
    mine = here.search(rest)
    theirs = [m.start() for m in (rx.search(rest) for rx in others) if m]
    return not theirs or (mine is not None and mine.start() <= min(theirs)) or (mine is None and min(theirs) > 60)


def _threads_in(unit, hub_rx, here, others, hostile, more=None, local=None):
    found = set()
    words = _T if not more else dict(_T, **{k: _T.get(k, []) + v for k, v in more.items()})
    if local:
        words = dict(words, **{k: words.get(k, []) + v for k, v in local.items()})
    unit = _SEAS.sub('the sea', unit)
    if _us._TRAVEL.search(unit) and not re.search(r"\bban|\bflights?\b", unit, re.I) or _NOT_NEWS.search(unit):
        return found
    # Washington's or Brussels' sanctions on both are not a quarrel between the two.
    calm = bool(_CALM.search(unit)) or bool(_WEST.search(unit) and others and _COUNTRY['us'] in others)
    third = any(rx.search(unit) for rx in others)
    joint = bool(_JOINT.search(unit))
    for name, rxs in words.items():
        if name == 'penalties' and calm:
            continue
        if (name in _NO_THIRD and third) or (name == 'strikes' and not hostile):
            continue
        for rx in rxs:
            hit = False
            for m in rx.finditer(unit):
                if name in _NO_THIRD:
                    hit = True
                    break
                if _third_party_did_it(unit, m.start(), hub_rx, here, others):
                    continue
                spots = (m.start(), (m.start() + m.end()) // 2, m.end())
                ours = min(_us._nearest([here, hub_rx], unit, p) for p in spots)
                far = min(_us._nearest(others, unit, p) for p in spots) if others else 10 ** 6
                if ours <= far and (name != 'strikes' or _first_after(unit, m.end(), here, others)):
                    hit = True
                    break
            if hit:
                found.add(name)
                break
    if 'strikes' in found and (_us._MAYBE.search(unit) or _LONG_AGO.search(unit)):
        found.discard('strikes')                 # not happened, or years ago: a quarrel, not a clash
        found.add('friction')
    if hostile:
        found.discard('arms')                    # nobody arms an adversary
    if hostile and joint and 'forces' in found:
        found.discard('forces')                  # they are not drilling with an adversary
        found.add('friction')
    if 'strikes' in found:
        found.discard('forces')
    if 'money' in found and (_FALLING.search(unit) and not _RISING.search(unit) or bool(local) and any(_us.trade_falls(c, unit) for c in _us.LOCAL if _COUNTRY[c] is here)):
        found.discard('money')                   # 'oil shipments to China halve' is not support
        found.add('pullback')
    if more and 'pullback' in found and _NOT_LEAVING.search(unit):
        found.discard('pullback')
        found.add('forces')
    if 'pullback' in found:
        found -= {'forces', 'friction', 'strikes'}
    return found


def read(hub, country, items, hostile=False, now=None):
    """Everything the articles say about this hub and this country. Pure."""
    now = now or datetime.now(timezone.utc)
    hub_rx, here = HUBS.get(hub), _COUNTRY.get(country)
    out = {'read': 0, 'named_both': 0, 'on_topic': 0, 'undated': 0, 'old': 0,
           'outlets': {t: set() for t in _us.ALL_THREADS}, 'items': []}
    if hub_rx is None or here is None:
        return out
    others = _others(hub, country)
    more, local = _HUB_T.get(hub), _us._LOCAL_THREADS.get(country)
    must = _COUNTRY.get(_MUST.get((hub, country)))
    seen = set()
    for it in items or []:
        if not isinstance(it, dict):
            continue
        out['read'] += 1
        title, outlet = _us._split_title(it)
        key = re.sub(r'\W+', '', title.lower())[:80]
        if not key or key in seen:
            continue
        seen.add(key)
        body = ' '.join(_us._s(it.get(k)) for k in ('description', 'summary', 'content', 'text') if it.get(k))
        both = lambda t: bool(hub_rx.search(t) and here.search(t) and (must is None or must.search(t)))
        in_title = both(title)
        if in_title and len(title) > SHOWN:
            # A Telegram post arrives as one long 'title'. Read it by the sentence
            # and quote the one that names both sides, so the words on the page
            # are the words that count.
            lines = [x for x in _us._sentences(title) if both(x)]
            body = title + '. ' + body
            title = next((x for x in lines if both(_us._cut(x, SHOWN))), lines[0] if lines else title)
            in_title = bool(lines) and both(_us._cut(title, SHOWN))
        units = [title] if in_title else []
        units += [u for u in _us._sentences(body)[:6] if both(u)]
        if not units:
            continue
        when = _us._when(it)
        if when is None:
            out['undated'] += 1
            continue
        if when < now - timedelta(days=_us.MAX_AGE_DAYS):
            out['old'] += 1
            continue
        out['named_both'] += 1
        threads = set()
        for u in units:
            threads |= _threads_in(u, hub_rx, here, others, hostile, more, local)
        head = _threads_in(title, hub_rx, here, others, hostile, more, local) if in_title else set()
        if threads:
            out['on_topic'] += 1
        for t in threads:
            out['outlets'][t].add((outlet or 'unnamed').lower())
        out['items'].append({'title': title, 'outlet': outlet, 'url': _us._s(it.get('url') or it.get('link')),
                             'when': when, 'threads': threads, 'head': head, 'in_title': in_title})
    return out


def _name(c):
    return NAMES.get(c) or _us._name(c)


def _plain(hub, country, lean, ev, live, level, hostile, lines):
    """One plain sentence. It reports what the coverage says, never what it proves."""
    if level < 2:
        return ''
    if (lines or {}).get(lean):
        return lines[lean]
    a, b = _name(hub), _name(country)
    words = WORDS if hostile else dict(WORDS, forces='troops or joint drills')
    push = [t for t in _us.PRESSURE + ('forces',) if t != 'forces' or hostile]
    back = [t for t in _us.SUPPORT if t != 'forces' or not hostile]
    heard = sorted([t for t in _us.ALL_THREADS if ev['outlets'][t]], key=lambda t: (t not in live, -len(ev['outlets'][t])))
    p, s = [t for t in heard if t in push], [t for t in heard if t in back]
    if lean == 'pressure' and p:
        return '%s and %s are at odds, with %s in the news.' % (a, b, _us._join([words[t] for t in p[:2]]))
    if lean == 'support' and s:
        if s[0] == 'money' and len(s) == 1:
            return 'Trade, investment or aid between %s and %s is in the news.' % (a, b)
        return 'Ties between %s and %s are in the news: %s.' % (a, b, _us._join([words[t] for t in s[:2]]))
    if lean == 'mixed' and p and s:
        return '%s and %s are pulling in two directions: %s, but also %s.' % (a, b, words[s[0]], words[p[0]])
    if lean == 'talks':
        return 'Contacts between %s and %s are in the news.' % (a, b)
    if lean == 'pullback':
        return 'Ties between %s and %s are loosening, with %s in the news.' % (a, b, WORDS['pullback'])
    return ''


def build(hub, country, items, node_class='', why='', hostile=False, lines=None, track='', source='', now=None, **extra):
    """Build one spoke from a tracker's articles. Pure, no I/O.

    hostile    the hub's forces nearby are pressure, not protection
    extra      fields another reader needs, copied onto the payload"""
    ev = read(hub, country, items, hostile, now)
    level, basis, live = _us._grade(ev, False, hostile)
    lean = _us._lean(ev, live, False, hostile)
    top = _us._headline(ev, live, lean, False)
    if level >= 2 and not top:
        level, basis = 1, basis + '; held at L1 because no headline names both sides'
    label = re.sub('^the ', '', _name(country))
    label = label[:1].upper() + label[1:]
    if top:
        signal = '%s: "%s"%s' % (label, _us._cut(top['title'], SHOWN), (' (%s)' % top['outlet']) if top['outlet'] else '')
        confidence = 'corroborated' if top['head'] & set(live) else 'reported'
    elif ev['named_both']:
        signal, confidence = '%s: background mentions of %s only this cycle.' % (label, _name(hub)), 'reported'
    elif ev['read']:
        signal, confidence = 'No reporting this cycle named both %s and %s.' % (_name(hub), _name(country)), 'no_evidence'
    else:
        signal, confidence = 'The tracker read no articles this cycle: unread, not calm.', 'no_evidence'
    basis = basis.replace('the US and this country', '%s and this country' % _name(hub)).replace('Russia and this country', '%s and this country' % _name(hub))
    out = {
        'ts': (now or datetime.now(timezone.utc)).isoformat(),
        'hub': hub, 'country': country, 'spoke': country, 'level': level, 'basis': basis,
        'node_class': node_class, 'relationship': node_class,
        'lean': lean if level >= 2 else '', 'track': track,
        'plain': _plain(hub, country, lean, ev, live, level, hostile, lines),
        'top_signal': _us._cut(signal, 220), 'signal_url': _us._safe_url(top['url']) if top and level >= 1 else '',
        'why': _us._cut(why, 240), 'items': ev['on_topic'], 'live_threads': live,
        'thread_outlets': {k: len(v) for k, v in ev['outlets'].items() if v},
        'evidence': _us._evidence_rows(ev, live),
        'trajectory': {'direction': 'holding', 'level': level, 'confidence': confidence},
        'read': {k: ev[k] for k in ('read', 'named_both', 'on_topic', 'undated', 'old')},
        'source': source or 'hub_spokes', 'builder': 'hub_spokes ' + VERSION,
    }
    for k, v in extra.items():
        out.setdefault(k, v)
    return out


def save(p):
    """SET spoke:<hub>:<country>, with the direction read against the last one."""
    key = 'spoke:%s:%s' % (p.get('hub'), p.get('country'))
    try:
        prev = _us._cmd(['GET', key])
        prev = json.loads(prev) if isinstance(prev, str) else (prev or {})
        was = prev.get('level') if isinstance(prev, dict) else None
        if isinstance(was, (int, float)):
            p['trajectory']['direction'] = 'expanding' if p['level'] > was else 'contracting' if p['level'] < was else 'holding'
    except Exception:
        pass
    ok = _us._cmd(['SET', key, json.dumps(p, default=str), 'EX', _us.SPOKE_TTL]) == 'OK'
    print('[Hub spokes] %s L%s %s (%s; %d of %d items on topic)%s' % (
        key, p['level'], p['lean'] or 'quiet', p['basis'], p['items'], p['read']['read'], '' if ok else ' -- NOT SAVED'))
    return ok


def update(hub, country, items, **cfg):
    """Build and save. Never raises: a spoke must not stop a scan."""
    try:
        p = build(hub, country, items, **cfg)
        save(p)
        return p
    except Exception as e:
        print('[Hub spokes] %s:%s skipped: %s' % (hub, country, str(e)[:120]))
        return None

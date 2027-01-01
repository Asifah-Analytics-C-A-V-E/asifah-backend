"""
war_floor.py -- Asifah Analytics -- SHARED MODULE (the same file on every backend that uses it)
Hold a country's level while its war goes on.
v1.0.0 -- 26 December 2026
v1.1.0 -- 28 December 2026 (a war that rests at L3: Mali. Sudan's rule is unchanged)
v1.2.0 -- 28 December 2026 (12 more wars rest at L3, and a peace must name both sides as its makers)

The site owner's rule for Ukraine (Dec 23 2026): a country in a hot war does not fall below
L4 until there is a real, multi-reported truce and then 7 days of genuine quiet. It
then reads L3, never lower on the truce alone. On Dec 26 2026 the same rule was chosen
for Sudan.

The rule and its numbers are Ukraine's (rhetoric_tracker_ukraine.py on the Europe
backend). This file states them once, so another country at war can use them too.

HOW IT WORKS
  * TRUCE: 2 or more outlets, last 72 hours, a headline that says a truce was agreed,
    declared or signed. A headline that hedges does not count, and nor does a truce
    that one side declares alone.
  * LOUD: 2 or more outlets carry a strike, attack or combat headline about this war.
    The quiet clock starts at the later of the truce and the newest such report.
  * After 7 quiet days the floor drops from L4 to L3. Anything else that holds the
    level higher still does.
  * Loud reports dated more than 3 days after the truce mean that the truce broke. A
    new truce is needed.
  * Social posts never count. With no saved record, or on any error, L4 holds.

TWO CHANGES FROM UKRAINE, both because fewer outlets cover Sudan each day
  * Loud looks back 72 hours, not 24, and the clock starts from the report's own date.
  * No reading is not quiet: when more than 72 hours pass between two good scans, the
    quiet clock starts again.

USE
    floor, reason, info = war_floor.state('sudan', articles, _redis_get, _redis_set)
    result = level_gate.apply(result, 'sudan', floor=floor, floor_reason=reason)

A WAR THAT RESTS AT L3 (v1.1.0)
The site owner's rule (Dec 28 2026): a country with an ongoing war stays at L3. A quiet news
day does not lower it. L2 needs a long-term peace agreement, the end of the war or a ceasefire
that lasts. L4 and L5 keep their own rules.
  * REST: L3 with no news, a failed scan, an accident or an error.
  * L4 comes from the tracker, as before: this file never raises a quiet week to L4. When an
    attack that two outlets confirmed set L4, one failed scan does not lower it. L4 then stays
    for up to 48 hours, and never longer than 7 days after the report.
  * L2 needs two things. First, 2 or more outlets report that the government and an armed group
    made peace. One side alone, a local deal or a pause for a holiday or a convoy does not
    count. Then 30 days pass in which no two outlets report an attack.
  * A new attack starts the 30 days again. So do more than 72 hours with no reading, and so does
    a scan that found no news of the country. When 2 outlets report that the peace ended, it is
    gone, and a new one is needed.

    rest = war_floor.rest('mali', articles, _redis_get, _redis_set, raw=5, act=act, loud=True)
    result = level_gate.apply(result, 'mali', floor=rest[0], floor_reason=rest[1])

THE OTHER WARS THAT REST AT L3 (v1.2.0)
Burkina Faso, Niger, the DR Congo, Mozambique, Somalia, Yemen, Saudi Arabia, Israel, Lebanon,
Iran, Pakistan and Afghanistan. For them hold() runs after level_gate.py and after the pattern
rules, and it only ever raises a level:
  * A scan that reads L3 or higher stays as it is. So L4 and L5 keep their own rules, and a
    failed scan keeps the last good level for 48 hours, as before (scan_health.py).
  * A lower reading, an empty scan or "no reading" shows the resting level and says why.
  * THE PEACE must be made by the two sides of that war. "Mali and Algeria sign peace agreement
    as rebels look on" is not a peace with the rebels. A deal with a third country, a local
    deal, and a truce that one side declares alone do not count.
  * Israel is in three wars, so it needs a peace in each. Lebanon also needs Israel's troops to
    leave, because their presence alone keeps it at L3.
  * Headlines in English and French are read. A peace in another language only is missed, and
    then the level stays at L3.

    result = war_floor.hold(result, 'niger', articles, _redis_get, _redis_set, ladder=LADDER,
                            reads=ladder_rung, rule=(_LADDER_RX,))

A CONFIRMED L4 STAYS FOR 48 HOURS through a scan that lost its story (l4_memory.py says which
attacks count). It ends at once when two outlets correct the report or report a peace, and when
the country's own rule for L4 changes.

No fetch, no AI call. One small Redis record per country: <tracker>:truce_state.
"""

import re
from datetime import datetime, timezone, timedelta

__version__ = '1.3.0'   # Jan 1 2027: a confirmed L4 stays for 48 hours in every country at war (l4_memory.py)

QUIET_DAYS = 7
BROKEN_AFTER_DAYS = 3
WINDOW_HOURS = 72
RECORD_TTL = 90 * 86400

WARS = {
    'sudan': {
        'reason': 'the war between the army and the RSF goes on',
        # Words that place a headline in this war. South Sudan is another country.
        'places': (r"\bsudan\w*|soudan\w*|khartoum|omdurman|darfur|kordofan|el[ -]?fash\w+|al[ -]?fash\w+|nyala|"
                   r"el[ -]?obeid|al[ -]?ubayyid|kadugli|dilling|babanusa|gezira|sennar|zamzam|\brsf\b|rapid support|"
                   r"burhan|hemedti|السودان|الخرطوم|دارفور|كردفان|الفاشر|الأبيض|نيالا|الدعم السريع"),
        'elsewhere': r"south sudan\w*|soudan du sud|جنوب السودان",
        'side': r"\brsf\b|rapid support|hemedti|\bsaf\b|sudan(?:ese)?(?:'s)? army|\barmy\b|burhan|militia",
        'both': r"\bboth\b|warring (?:parties|sides)|\brsf\b.{0,30}\barmy\b|\barmy\b.{0,30}\brsf\b|rivals|\bsides\b|generals",
    },
}

_TRUCE = re.compile(
    r"peace (?:agreement|deal|treaty|accord)s? (?:is |was |has been |have been )?signed|"
    r"sign(?:s|ed)? (?:a |the )?peace (?:agreement|deal|treaty|accord)|"
    r"(?:ceasefire|cease-fire|truce)s? (?:is |was |has been )?"
    r"(?:declared|agreed|in effect|takes effect|took effect|comes into force|came into force|"
    r"begins|began|announced|signed|holds|holding)|"
    r"(?:declare|declares|declared|agree|agrees|agreed|announce|announces|announced|sign|signs|signed)"
    r"(?: to| on)? (?:a |an )?(?:full |complete |immediate |general |nationwide |humanitarian |permanent )*"
    r"(?:ceasefire|cease-fire|truce)|"
    r"armistice|"
    r"hostilities (?:end|ended|have ended|cease|ceased|halt|halted)|end of hostilities|"
    r"\bwar (?:is over|ends|ended|has ended)", re.I)
_HEDGE = re.compile(
    r"\bcould\b|\bmay\b|\bmight\b|\bwould\b|propos|talks on|calls? for|\bplan|\bhope|\bweigh|\burge|"
    r"reject|violat|possible|\bdraft|\bnears?\b|close to|collaps|\bbreak|\bbroke|\bno (?:ceasefire|truce)|"
    r"\bafter\b.{0,30}\bfail|\bif\b|unilateral|one-sided|\?", re.I)
_LOUD = re.compile(
    r"\b(?:air|drone)?strikes?\b|\bstruck\b|\battack(?:s|ed|ing)?\b|\bshell(?:ing|ed|s)\b|\bmissiles?\b|"
    r"\bdrones? (?:attack|strike|raid|swarm|barrage|hit|kill)|\bbomb(?:s|ing|ed|ard\w*)?\b|\bkill(?:s|ed|ing)?\b|\boffensive\b|"
    r"\bassault\b|\bair raid|\bbarrage\b|\bfighting\b|\bclash(?:es|ed)?\b|\bmassacre|\bsiege\b|\bbesieged?\b|"
    r"\bcaptur(?:e|es|ed)\b|\bfrappes?\b|\battaqu\w*|\bcombats\b|\btu[ée]s\b|غارة|غارات|قصف|هجوم|هجمات|مقتل|اشتباكات|مسير(?:ة|ات)|معارك", re.I)
_NOT_LOUD = re.compile(
    r"\bno (?:strikes|attacks|shelling|drones|fighting|clashes)\b|without (?:strikes|attacks|shelling|fighting)|"
    r"\bquiet\b|\bcalm\b|strikes? (?:a |the )?deal|\bdoctors?.{0,20}\bstrike\b|\bteachers?.{0,20}\bstrike\b|hunger strike|"
    r"heart attack|anniversar|years ago|\bin 20(?:0\d|1\d|2[0-5])\b", re.I)


def _headline(a):
    """The headline without the outlet's name, which can hold a place or a loud word
    ('Sudan War Monitor')."""
    t = ' '.join(str(a.get('title') or '').split())
    return re.sub(r"\s[-\u2013|]\s[^-\u2013|]{2,45}$", '', t)


def _about(war, title):
    """The headline is about this war, not only about the country with a like name."""
    return bool(re.search(war['places'], re.sub(war['elsewhere'], ' ', title, flags=re.I), re.I))


def _truce(war, articles, now):
    """(True, what it said) when 2 or more outlets report a truce between the two sides."""
    import banner_gate
    hits = []
    for a in articles or []:
        if not isinstance(a, dict) or banner_gate.is_social(a):
            continue
        t = _headline(a)
        if not (_TRUCE.search(t) and _about(war, t)) or _HEDGE.search(t):
            continue
        if re.search(war['side'], t, re.I) and not re.search(war['both'], t, re.I):
            continue                                    # one side alone
        hits.append(a)
    sup = banner_gate.support(hits, hours=WINDOW_HOURS, min_outlets=2, now=now)
    outlets = [o for o in sup.get('outlets') or [] if o and o != 'unknown']
    return (len(outlets) >= 2), ('"%s" (%s)' % (sup.get('lead_title', ''), ', '.join(outlets[:5])) if outlets else '')


def _newest_loud(war, articles, now):
    """The date of the newest combat report, when 2 or more outlets carry one, else None."""
    import banner_gate
    hits = []
    for a in articles or []:
        if not isinstance(a, dict) or banner_gate.is_social(a):
            continue
        t = _headline(a)
        if _LOUD.search(t) and _about(war, t) and not _NOT_LOUD.search(t):
            hits.append(a)
    sup = banner_gate.support(hits, hours=WINDOW_HOURS, min_outlets=2, now=now)
    if len([o for o in sup.get('outlets') or [] if o and o != 'unknown']) < 2:
        return None
    return max(min(banner_gate._item_time(a), now) for a in hits if banner_gate.is_fresh(a, WINDOW_HOURS, now))


def _ts(record, key):
    try:
        v = record.get(key)
        return datetime.fromisoformat(v) if v else None
    except (TypeError, ValueError, AttributeError):
        return None


def state(tracker, articles, redis_get, redis_set, now=None):
    """(floor, reason, info) for level_gate.apply(). floor is 4 while the war goes on, 3
    after a multi-reported truce and 7 quiet days, None for a country not listed here."""
    war = WARS.get(tracker)
    if not war:
        return None, '', {}
    now = now or datetime.now(timezone.utc)
    info = {'floor': 4, 'truce_since': None, 'quiet_since': None, 'quiet_days': 0,
            'quiet_days_needed': QUIET_DAYS, 'loud_now': None, 'version': __version__}
    try:
        key = '%s:truce_state' % tracker
        record = redis_get(key)
        record = record if isinstance(record, dict) else {}
        truce_on, said = _truce(war, articles, now)
        loud = _newest_loud(war, articles, now)
        info['loud_now'] = bool(loud)
        truce, last_loud, last_scan = (_ts(record, k) for k in ('truce_since', 'last_loud', 'last_scan'))
        if loud and (last_loud is None or loud > last_loud):
            last_loud = loud
        if truce and last_loud and last_loud - truce > timedelta(days=BROKEN_AFTER_DAYS):
            print('[War Floor] %s: the truce of %s broke' % (tracker, truce.date()))
            truce = None
        if truce_on and truce is None:
            truce, record['truce_said'] = now, said
        gap = _ts(record, 'gap_until')
        if last_scan and now - last_scan > timedelta(hours=WINDOW_HOURS):
            gap = now                                   # nothing was read in between: not quiet
        for k, v in (('truce_since', truce), ('last_loud', last_loud), ('gap_until', gap), ('last_scan', now)):
            if v:
                record[k] = v.isoformat()
            else:
                record.pop(k, None)
        saved = redis_set(key, record, RECORD_TTL)
        if not truce:
            return 4, war['reason'], info
        since = max(t for t in (truce, last_loud, gap) if t)
        days = max(0, int((now - since).total_seconds() // 86400))
        info.update(truce_since=truce.isoformat(), quiet_since=since.isoformat(), quiet_days=days)
        if days >= QUIET_DAYS and saved is not False:
            info['floor'] = 3
            return 3, 'a truce reported by several outlets has held for %d days' % days, info
        return 4, ('%s. A truce was reported on %s, and it can move to L3 after %d quiet days (%d so far)'
                   % (war['reason'], '%s %d' % (truce.strftime('%b'), truce.day), QUIET_DAYS, days)), info
    except Exception as e:
        print('[War Floor] %s failed closed: %s' % (tracker, str(e)[:80]))
        return 4, war['reason'], dict(info, floor=4)


# ── Wars that rest at L3 ─────────────────────────────────────────────────
REST_LEVEL = 3
REST_QUIET_DAYS = 30
KEEP_L4_HOURS = 48          # as in scan_health.py: how long a failed scan keeps the last good level
L4_NEWS_DAYS = 7            # the trackers read 7 days of news, so an older attack no longer sets L4

_JIHAD = (r"\bjnim\b|\bgsim\b|\bjihad\w*|\bdjihad\w*|\brebels?\b|\brebelles?\b|\binsurgents?\b|\binsurg[ée]s\b|\barmed groups?\b|\bgroupes? arm[ée]s?\b|"
          r"\bmilitants?\b|\bislamists?\b|\bislamistes?\b|al-?qa[eiï]da|islamic state|[ée]tat islamique|\biswap\b|boko haram")
_GOV = r"\bjunta\b|\bjunte\b|\bgovernment\b|\bgouvernement\b|\bauthorities\b|\bautorit[ée]s\b|\barmy\b|\barm[ée]e\b"
_US = r"(?-i:\bUS\b|\bU\.S\.?|\bUSA\b)|united states|washington|\btrump\b|\bamericans?\b|white house|[ée]tats-unis"
_ISRAEL = r"\bisrael\w*|\bisra[ëe]l\w*|\bidf\b|tel aviv"
_HIZB = r"h[ie]zb[ao]l+ah"
_IRAN = r"\biran\w*|\btehran\b|t[ée]h[ée]ran"
_HOUTHI = r"\bhouthis?\b|\bhuthis?\b|ansar ?allah"

# 'here'   the headline must name the country (a war inside one country)
# 'pairs'  (id, one side, the other side, the words for the page). Every pair needs its own peace
# 'also'   one more fact that L2 needs: (id, test, the words for the page)
RESTS = {
    'mali': {
        'reason': 'the war between the army and armed groups, which began in 2012, goes on',
        'here': r"\bmali(?:an|ans|en|enne|ens|ennes)?\b|\bbamako\b|\bgo[iï]ta\b",
        'pairs': [('war', (r"\bmali(?:an)?\b|\bbamako\b|\bgo[iï]ta\b|\bfama\b|" + _GOV),
                   (r"\bfla\b|azawad|t(?:o)?uareg|\bseparatists?\b|\bs[ée]paratistes?\b|" + _JIHAD), 'the armed groups')],
    },
    'burkina_faso': {
        'reason': 'the war between the army and jihadist groups goes on',
        'here': r"\bburkina\w*|\bouagadougou\b|\btraor[ée]\b",
        'pairs': [('war', r"\bburkina\w*|\bouagadougou\b|\btraor[ée]\b|" + _GOV, _JIHAD, 'the jihadist groups')],
    },
    'niger': {
        'reason': 'the war between the army and jihadist groups goes on',
        'here': r"\bniger(?:ien\w*)?\b(?! (?:state|delta))|\bniamey\b|\btiani\b",
        'pairs': [('war', r"\bniger(?:ien\w*)?\b|\bniamey\b|\btiani\b|" + _GOV, _JIHAD, 'the jihadist groups')],
    },
    'drc': {
        'reason': 'the war in the east between the army and rebel groups goes on',
        'here': r"\bcongo\w*|\bdrc\b|\brdc\b|\bkinshasa\b|\btshisekedi\b|\bfardc\b",
        'pairs': [('war', r"\bcongo\w*|\bdrc\b|\brdc\b|\bkinshasa\b|\btshisekedi\b|\bfardc\b|" + _GOV,
                   r"\bm23\b|\bfrn\b|\bafc\b|\bkabila\b|\brebels?\b|\brebelles?\b", 'the M23 and FRN rebels')],
    },
    'mozambique': {
        'reason': 'the war in Cabo Delgado between the army and Islamic State fighters goes on',
        'here': r"\bmozambi\w*|\bmaputo\b|\bmo[çc]ambi\w*|cabo delgado",
        'pairs': [('war', r"\bmozambi\w*|\bmaputo\b|\bchapo\b|" + _GOV,
                   r"al-?shabaab|\bansar\b|" + _JIHAD, 'the Islamic State fighters')],
    },
    'somalia': {
        'reason': 'the war between the government and al-Shabaab goes on',
        'here': r"\bsomali\w*|\bmogadishu\b|\bshabaab\b",
        'pairs': [('war', r"\bsomali(?:a|an|s)?\b|\bmogadishu\b|hassan sheikh|" + _GOV, r"\b(?:al[- ]?)?shabaab\b|\bshabab\b", 'al-Shabaab')],
    },
    'yemen': {
        'reason': 'the war between the Houthis and the Yemeni government goes on',
        'here': r"\byemen\w*|\by[ée]men\w*|\baden\b|\bhouthis?\b|\bsanaa\b",
        'pairs': [('war', r"\byemen\w*|\by[ée]men\w*|\baden\b|(?:presidential|leadership) council|\bplc\b|\balimi\b", _HOUTHI, 'the Houthis')],
    },
    'saudi_arabia': {
        'reason': 'the war between Saudi Arabia and the Houthis goes on',
        'pairs': [('war', r"\bsaudis?\b|\briyadh\b|\bcoalition\b|arabie saoudite", _HOUTHI, 'the Houthis')],
    },
    'israel': {
        'reason': "Israel's wars in Gaza, in Lebanon and with Iran go on",
        'pairs': [('gaza', _ISRAEL, r"\bhamas\b", 'Hamas'),
                  ('lebanon', _ISRAEL, r"\bleban\w*|\bliban\w*|\bbeirut\b|" + _HIZB, 'Lebanon'),
                  ('iran', _ISRAEL + '|' + _US, _IRAN, 'Iran')],
    },
    'lebanon': {
        'reason': 'Israeli forces are still in southern Lebanon, and their fight with Hizballah goes on',
        'war': 'the war between Israel and Hizballah',
        'pairs': [('war', _ISRAEL, r"\bleban\w*|\bliban\w*|\bbeirut\b|" + _HIZB, 'Israel')],
        'also': ('israel_out', 'israel_left_lebanon', 'Israeli forces must also leave Lebanon'),
    },
    'iran': {
        'reason': 'the war between the US and Iran goes on',
        'pairs': [('war', _US, _IRAN, 'the US')],
    },
    'pakistan': {
        'reason': 'the war between Pakistan and Afghanistan goes on',
        'pairs': [('war', r"\bpakistan\w*|\bislamabad\b", r"\bafghan\w*|\bkabul\b|\btaliban\b", 'Afghanistan')],
    },
    'afghanistan': {
        'reason': 'the war between Pakistan and Afghanistan goes on',
        'pairs': [('war', r"\bafghan\w*|\bkabul\b|\btaliban\b", r"\bpakistan\w*|\bislamabad\b", 'Pakistan')],
    },
}
for _w in RESTS.values():
    _w['line'] = _w['reason'][:1].upper() + _w['reason'][1:] + '.'
    # "the war between A and B", for the days when a peace is on record
    _w['war'] = _w.get('war') or re.sub(r', which began in \d{4},|\s*\bgo(?:es)? on$', '', _w['reason'])
# The Pakistani Taliban are not the government in Kabul.
_NOT_KABUL = re.compile(r"\bpakistani taliban\b|\btehr[ei]+k-?e-?taliban\w*(?: pakistan)?|\btaliban pakistan\b|\bttp\b", re.I)
_PEACE = (r"(?:peace (?:agreement|deal|treaty|accord|pact)s?|cease-?fires?|truces?|accords? de paix|trait[ée] de paix|cessez-le-feu|tr[êe]ves?|"
          r"end (?:of|to) (?:the )?(?:war|hostilities)|fin (?:de la guerre|des hostilit[ée]s))")
_MADE = (r"(?:sign(?:s|ed|ing)?|agree[sd]?|reach(?:es|ed)?|seal(?:s|ed)?|conclude[sd]?|strikes?|struck|takes? effect|took effect|c[ao]mes? into force|enters? into force|begins?|began|"
         r"declare[sd]?|announce[sd]?|signent?|sign[ée]e?s?|concluent|conclut|conclue?s?|s'accordent|entre(?:nt)? en vigueur|entr[ée]e? en vigueur|scell[ée]\w*|scellent|annonce(?:nt)?)")
_WAR_ENDS = re.compile(r"\bwar\b(?! (?:powers|cabinet|crimes?|games?|rooms?|films?|movies?|memorial|museum|drills?)\b)(?:(?!peace|cease|truce|talk|deal|paix|cessez|tr[êe]ve|school|season).){0,50}\b(?:is over(?! (?:for|in)\b)|ends|ended|has ended)\b|\bguerre\b(?:(?!peace|cease|truce|talk|deal|paix|cessez|tr[êe]ve|school|season).){0,50}\b(?:est finie|est termin[ée]e|prend fin|a pris fin)\b", re.I)
# "Trump says the Iran war is over", "Netanyahu: the war in Gaza has ended", "the war ends when he decides":
# one person's words or a condition, not a peace.
_ONE_VOICE = re.compile(
    r"\b(?:says?|said|claims?|claimed|tells?|told|insists?|insisted|declares?|declared|announces?|announced|believes?|thinks?|vows?|vowed|promises?|promised|asserts?|boasts?|calls?|considers?|"
    r"according|per|when|once|until|unless|whether|how|why|as soon as|only|not|never|dit|affirme|assure|d[ée]clare|annonce|selon|quand|lorsque|si|pas)\b|"
    r":|\s[-\u2013\u2014]\s|[\"\u201c\u201d\u00ab\u00bb]|(?:^|\s)'", re.I)
_PEACE_MADE = re.compile(r"\b" + _MADE + r"\b.{0,60}\b" + _PEACE + r"\b|\b" + _PEACE + r"\b.{0,80}\b" + _MADE + r"(?!\w)|"
                         r"\bwar\b(?! (?:powers|cabinet|crimes?|games?|rooms?|films?|movies?|memorial|museum|drills?)\b)(?:(?!peace|cease|truce|talk|deal|paix|cessez|tr[êe]ve|school|season).){0,50}\b(?:is over(?! (?:for|in)\b)|ends|ended|has ended)\b|\bguerre\b(?:(?!peace|cease|truce|talk|deal|paix|cessez|tr[êe]ve|school|season).){0,50}\b(?:est finie|est termin[ée]e|prend fin|a pris fin)\b", re.I)
_NOT_PEACE = re.compile(
    r"\?|\bcould\b|\bmay\b|\bmight\b|\bwould\b|\bwill\b|\bif\b|\bpropos\w*|\btalks?\b|\bnegotiat\w*|\bn[ée]goci\w*|\bpourparlers\b|\bcalls? (?:for|on)\b|\bappel\w*|\burg\w+|\bplan\w*|\bhop\w+|\bready to\b|\bpr[êe]te?s? [àa]\b|"
    r"\bpourrai\w*|\bveut\b|\bveulent\b|\bwants?\b|\bseeks?\b|\breject\w*|\brejett\w*|\brefus\w*|\bden(?:y|ies|ied)\b|\bd[ée]ment\w*|\brumou?r\w*|\bfake\b|\bclos(?:e|er) to\b|\bnear(?:s|ing)?\b|\bpossible\b|"
    r"\bto (?:sign|seal|reach|conclude|announce|declare)\b|\bunilat[ée]ral\w*|\bone-sided\b|\bviolat\w*|\bcollaps\w*|\bbreak\w*|\bbroke(?!r)\w*|\bromp\w*|\brupture\b|\bscrap\w*|\bsuspend\w*|\bwithdr[ae]w\w*|\babandon\w*|\bwithout\b|\bsans\b|\bno (?:peace|cease|truce)|\bfail\w*|\b[ée]chec\b|"
    r"\blocal\w*|\bvillage\w*|\btowns?\b|\bcommunit\w*|\bcommunaut\w*|\belders?\b|\bnotables?\b|\bconvo[iy]\w*|\bfuel\b|\bcarburant\w*|\bblocus\b|\bblockade\b|\bhumanitar\w*|\bhumanitaire\w*|\btempora\w*|\btemporaire\w*|\bday\b|\bdays\b|\bjours\b|\bhours?\b|\bheures\b|\bweek\w*|"
    r"\bramadan\b|\beid\b|\btabaski\b|\bchristmas\b|\bprisoner\w*|\bprisonnier\w*|"
    r"\banniversa\w*|\byears? (?:ago|after|since|on)\b|\bans apr[èe]s\b|\bil y a\b|\b(?:19\d\d|20[01]\d|202[0-5])\b|\balgiers\b|\bd'alger\b", re.I)
_PEACE_OVER = re.compile(
    r"\b" + _PEACE + r"\b.{0,40}\b(?:collaps\w*|breaks? down|broke(?!r)\w*|is over|is dead|ends|ended|falls? apart|fell apart|rompue?s?|vole en [ée]clats|caduc)\b|"
    r"\b(?:ends?|ended|breaks?|broke|scraps?|scrapped|quits?|withdraws? from|withdrew from|tears? up|tore up|abandons?|abandoned|rompt|rompent|rompu|met(?:tent)? fin|d[ée]nonce(?:nt)?)\b.{0,40}\b" + _PEACE + r"\b|"
    r"\b(?:fin|rupture) (?:du|de la|de l'|des) ?" + _PEACE, re.I)


def _day(d):
    return '%s %d' % (d.strftime('%b'), d.day)


_CLAUSE = re.compile(r"\s*(?:[;:|]|,?\s\b(?:as|while|amid|after|despite|following|although|though|but|when|before|until|since|pendant que|alors que|tandis que|"
                     r"apr[eè]s|malgr[eé]|avant|mais)\b)\s*", re.I)
_CUT = re.compile(r"\b(?:on|over|in|into|to|for|near|at|under|about|sur|dans|pour|au|en|[àa])\b.*$", re.I)
# "Rebels of Chad" and "Chad's rebels" are another country's rebels.
_LANDS = (r"chad|tchad|(?:south )?sudan|soudan(?: du sud)?|nigeria|mali|niger|burkina(?: faso)?|benin|b[ée]nin|togo|ghana|libya|libye|algeria|alg[ée]rie|cameroon|cameroun|"
          r"central african republic|centrafrique|rwanda|burundi|uganda|ouganda|ethiopia|kenya|somalia|yemen|mozambique|tanzania|angola|mauritania|senegal|syria|iraq|colombia|ivory coast|c[ôo]te d'ivoire")
_BOTH = re.compile(r"\bwarring (?:sides|parties|factions)\b|\bboth sides\b|\brival (?:sides|governments)\b|\bparties en conflit\b", re.I)
_ALONE = re.compile(r"^(?:declare|announce|annonce)", re.I)
_RX = {}


def _rx(p):
    if p not in _RX:
        _RX[p] = re.compile(p, re.I)
    return _RX[p]


def _clean(war, t):
    """"Mali:" at the start, "in Mali", "Mali's jihadists" and "Yemen's Houthis" say where. They
    do not name the government."""
    t = _NOT_KABUL.sub(' ', t)
    if war.get('here'):
        h, foe = '(?:%s)' % war['here'], '(?:%s)' % war['pairs'][0][2]
        t = re.sub(r"(?i)^\W*%s\s*[:|]\s*" % h, ' ', t)
        away = lambda m: m.group(0) if re.fullmatch(h, m.group('land'), re.I) else ' '
        t = re.sub(r"(?i)(?:%s)\s+(?:of|from|in|du|de|au|en)\s+(?P<land>%s)\b" % (foe, _LANDS), away, t)
        t = re.sub(r"(?i)\b(?P<land>%s)(?:'s|ian|ean|n)?\s+(?:%s)" % (_LANDS, foe), away, t)
        t = re.sub(r"(?i)\b(?:in|au|en|across|inside)\s+(?:(?:the|north\w*|south\w*|east\w*|west\w*|central|du|nord|sud|est|centre)\s+)*%s" % h, ' ', t)
        t = re.sub(r"(?i)%s(?:'s)?\s+(?=(?:tuareg\s+)?%s)" % (h, foe), ' ', t)
        t = re.sub(r"(?i)%s\s+(?=%s\b)" % (h, r"(?:tuareg|jihad\w*|islamist\w*|rebels?|armed groups?|militants?|separatists?|insurgents?)"), ' ', t)
    return t


def _names_both(war, pair, t):
    """Both sides stand in this text, in words that do not overlap."""
    if war.get('here') and _BOTH.search(t):
        return True
    one, two = [m.span() for m in _rx(pair[1]).finditer(t)], [m.span() for m in _rx(pair[2]).finditer(t)]
    return any(a[1] <= b[0] or b[1] <= a[0] for a in one for b in two)


def _made_by_both(war, pair, clause):
    """The two sides of this war are the makers of the peace in this clause. "Congo and Rwanda sign
    peace deal on M23" names the rebels, but they did not sign."""
    for m in _PEACE_MADE.finditer(clause):
        got = m.group(0)
        peace = re.search(r"\b" + _PEACE + r"\b", got, re.I)
        made = re.search(r"\b" + _MADE + r"(?!\w)", got, re.I)
        if not peace or not made:
            return _names_both(war, pair, clause)           # "war between A and B is over"
        p0, p1 = m.start() + peace.start(), m.start() + peace.end()
        v0, v1 = m.start() + made.start(), m.start() + made.end()
        between = re.match(r".{0,20}?\b(?:between|entre)\b(.*)", clause[p1:], re.I)
        if between:
            if _names_both(war, pair, re.sub(r"(?i)\b(?:on|over|in|near|sur|dans)\b.*$", '', between.group(1))):
                return True
            continue
        with_ = re.search(r"\b(?:with|avec)\b(.*)", clause[p1:], re.I)
        partner = _CUT.sub('', with_.group(1)) if with_ else ''
        if v0 < p0:
            mid = clause[v1:p0]
            if _rx(pair[1]).search(mid) or _rx(pair[2]).search(mid):
                texts = [mid]                                # "US announces Iran-Israel ceasefire"
            elif partner and not _ALONE.match(made.group(0)):
                texts = [clause[:v0] + ' | ' + partner]
            else:
                texts = [clause[:v0]]                        # "A declares ceasefire with B" is one side alone
        else:
            by = re.search(r"\b(?:by|par)\b(.*)", clause[v1:], re.I)
            texts = [clause[:p0] + ' | ' + partner, _CUT.sub('', by.group(1)) if by else '']
        if any(_names_both(war, pair, x) for x in texts):
            return True
    return False


def _flat(title):
    return ' '.join(str(title or '').replace('\u2019', "'").replace('\u2018', "'").split())


def _pairs_made(tracker, title):
    """The ids of the wars in which this headline reports a lasting peace between the two sides."""
    war, t = RESTS[tracker], _flat(title)
    if war.get('here') and not _rx(war['here']).search(t):
        return []
    if _ONE_VOICE.search(re.sub(r"(?i)^\W*(?:%s)\s*[:|]\s*" % war['here'], ' ', t) if war.get('here') else t):
        t = _WAR_ENDS.sub(' ', t)
    if not _PEACE_MADE.search(t) or _NOT_PEACE.search(t):
        return []
    t = _clean(war, t)
    ends = _WAR_ENDS.search(t)
    clauses = [c for c in _CLAUSE.split(t) if c and c.strip()]
    return [p[0] for p in war['pairs'] if any(_made_by_both(war, p, c) for c in clauses) or (ends and _names_both(war, p, t))]


def peace_made(tracker, title):
    """The headline says that the two sides of the war made a lasting peace."""
    return bool(_pairs_made(tracker, title))


def _pairs_over(tracker, title):
    war, t = RESTS[tracker], _flat(title)
    if war.get('here') and not _rx(war['here']).search(t):
        return []
    if not _PEACE_OVER.search(t) or re.search(
            r"\?|\bcould\b|\bmay\b|\bmight\b|\bwarn\w*|\bfear\w*|\brisk\w*|\bthreat\w*|\bmenac\w*|\b(?:19\d\d|20[01]\d|202[0-5])\b|\balgiers\b|\bd'alger\b", t, re.I):
        return []
    t = _clean(war, t)
    return [p[0] for p in war['pairs'] if _names_both(war, p, t)]


def peace_over(tracker, title):
    """The headline says that such a peace ended."""
    return bool(_pairs_over(tracker, title))


def israel_left_lebanon(title):
    """The headline says that Israel's troops left Lebanon, all of them."""
    t = _flat(title)
    return bool(re.search(r"\b(?:israel\w*|idf)\b.{0,60}\b(?:withdrew|withdraws|withdrawn|(?:completes?|completed|finish(?:es|ed)) (?:its |the |their |a )?(?:full )?(?:withdrawal|pullout)|pulls? out|pulled out|leaves?|left)\b"
                          r".{0,40}\b(?:leban\w*)\b", t, re.I)
                and not re.search(r"\?|\bcould\b|\bmay\b|\bmight\b|\bwould\b|\bwill\b|\bif\b|\bto withdraw\b|\bmust\b|\bshould\b|\bpart\w*|\bsome\b|\bmost\b|\bbegin\w*|\bstart\w*|\bphase\w*|"
                                  r"\bvillages?\b|\btowns?\b|\b(?:five|four|three|two|one|several) (?:points?|positions?|hills?|posts?)\b|\brefus\w*|\breject\w*|\bdemand\w*|\burg\w+|\bcalls?\b|"
                                  r"\bplan\w*|\btalks?\b|\bnot\b|\bno\b|\bnever\b|\buntil\b|\bunless\b|\bdead\b|\bkilled\b|\b(?:19\d\d|20[01]\d|202[0-5])\b", t, re.I))


def _two_outlets(articles, now):
    """(lead title, outlets, newest date) when 2 or more outlets carry these stories, else None."""
    import banner_gate
    sup = banner_gate.support(articles, hours=WINDOW_HOURS, min_outlets=2, now=now)
    outlets = [o for o in sup.get('outlets') or [] if o and o != 'unknown']
    if len(outlets) < 2:
        return None
    return sup.get('lead_title', ''), outlets, max(min(banner_gate._item_time(a), now) for a in articles if banner_gate.is_fresh(a, WINDOW_HOURS, now))


def _act_item(act, articles, now):
    """The confirmed attack as a small record: headline, outlet, link and date. No date, no record."""
    import confirmed_act
    if not isinstance(act, dict) or not act.get('title'):
        return None
    a = next((a for a in articles or [] if isinstance(a, dict) and str(a.get('title') or '')[:240] == act['title']), None)
    when = confirmed_act._when(a) if a else None
    if not when:
        return None
    return {'title': act['title'], 'url': act.get('url') or '', 'source': act.get('outlet') or '',
            'language': str(a.get('language') or 'en')[:2], 'published': min(when, now).isoformat()}


def rest(tracker, articles, redis_get, redis_set, raw=0, act=None, loud=False, now=None, rule=None):
    """(floor, reason, info) for level_gate.apply(). 3 while the war goes on, 2 after a peace
    and 30 quiet days, 4 when a scan lost an attack that set L4 in the last 48 hours.
      articles  this scan's stories about the country
      raw       the level that the tracker read from attacks, before level_gate.py
      act       the attack that two outlets confirm (l4_memory.pick or confirmed_act.find), or None
      rule      the fingerprint of the country's own rule for L4 (l4_memory.fingerprint), or None
      loud      two outlets report attacks, by the tracker's own reading. Or a function that says so:
                it runs only once a peace is on record, because the count of quiet days needs it
    Fails closed at L3."""
    war = RESTS.get(tracker)
    if not war:
        return None, '', {}
    now = now or datetime.now(timezone.utc)
    info = {'floor': REST_LEVEL, 'rests_at': REST_LEVEL, 'truce_since': None, 'quiet_since': None, 'quiet_days': 0,
            'quiet_days_needed': REST_QUIET_DAYS, 'loud_now': None if callable(loud) else bool(loud or act), 'line': war['line'], 'war': war['war'],
            'peace_with': [], 'peace_missing': [], 'version': __version__}
    try:
        import banner_gate
        key = '%s:truce_state' % tracker
        record = redis_get(key)
        record = dict(record) if isinstance(record, dict) else {}
        news = [a for a in articles or [] if isinstance(a, dict) and a.get('title') and not banner_gate.is_social(a)]
        last_loud, last_scan, gap = (_ts(record, k) for k in ('last_loud', 'last_scan', 'gap_until'))
        needs = [p[0] for p in war['pairs']] + ([war['also'][0]] if war.get('also') else [])
        kept = record.get('peace') if isinstance(record.get('peace'), dict) else {needs[0]: record.get('truce_since')}
        held = {k: t for k, t in ((k, _ts(kept, k)) for k in needs) if t}
        made, over = {k: [] for k in needs}, {k: [] for k in needs}
        for a in news:
            t = _headline(a)
            for k in _pairs_made(tracker, t):
                made[k].append(a)
            for k in _pairs_over(tracker, t):
                over[k].append(a)
            if war.get('also') and globals()[war['also'][1]](t):
                made[war['also'][0]].append(a)
        for k in needs:
            peace, end = _two_outlets(made[k], now) if made[k] else None, _two_outlets(over[k], now) if over[k] else None
            if peace and k not in held and not (end and end[2] >= peace[2]):
                held[k] = peace[2]
                record['truce_said'] = '"%s" (%s)' % (peace[0], ', '.join(peace[1][:5]))
            elif k in held and end and end[2] > held[k]:
                print('[War Floor] %s: the peace of %s ended' % (tracker, held[k].date()))
                held.pop(k)
                record.pop('truce_said', None)
        truce = max(held.values()) if len(held) == len(needs) else None
        words = {p[0]: p[3] for p in war['pairs']}
        info.update(peace_with=[words[k] for k in needs if k in held and k in words], peace_missing=[words[k] for k in needs if k not in held and k in words])
        if held and war.get('also') and war['also'][0] not in held:
            info['also_missing'] = war['also'][2]
        if callable(loud):
            loud = bool(truce and loud())
            info['loud_now'] = loud if truce else None
        if loud or act:
            last_loud = now
        if last_scan and now - last_scan > timedelta(hours=WINDOW_HOURS):
            gap = now                                   # nothing was read in between: not quiet
        if news:
            last_scan = now
        else:
            gap = now if truce else gap                 # an empty scan is not a quiet one

        # An attack that two outlets confirmed set L4. Keep it through a scan that lost it.
        item = (act if act.get('titles') else _act_item(act, articles, now)) if raw >= 4 and isinstance(act, dict) else None
        four, ended = _four(tracker, war, record, item, held, news, now, rule)
        born = _ts((four or {}).get('item'), 'published')
        if ended:
            info['memory_ended'] = ended

        for k, v in (('truce_since', truce), ('last_loud', last_loud), ('gap_until', gap), ('last_scan', last_scan)):
            if v:
                record[k] = v.isoformat()
            else:
                record.pop(k, None)
        record['peace'] = {k: t.isoformat() for k, t in held.items()}
        saved = redis_set(key, record, RECORD_TTL)
        if truce:
            since = max(t for t in (truce, last_loud, gap) if t)
            info.update(truce_since=truce.isoformat(), quiet_since=since.isoformat(),
                        quiet_days=max(0, int((now - since).total_seconds() // 86400)))
        if four and raw < 4:
            info.update(floor=4, attack=four['item'])
            return 4, 'two or more outlets reported the same attack on %s' % _day(born), info
        if truce and info['quiet_days'] >= REST_QUIET_DAYS and saved is not False:
            info['floor'] = 2
            return 2, 'a peace has held for %d days with no confirmed attack' % info['quiet_days'], info
        return REST_LEVEL, 'a peace deal in %s is reported, but it has not held for %d quiet days yet' % (war['war'], REST_QUIET_DAYS) if truce else war['reason'], info
    except Exception as e:
        print('[War Floor] %s failed closed at L%d: %s' % (tracker, REST_LEVEL, str(e)[:80]))
        return REST_LEVEL, war['reason'], dict(info, floor=REST_LEVEL)


def _four(tracker, war, record, item, held, news, now, rule):
    """(the kept attack or None, why the memory ended or ''). Changes the record. A country without
    l4_memory.py beside it keeps the clock alone."""
    if item:
        record['four'] = dict({'item': item, 'seen': now.isoformat()}, **({'rule': rule} if rule else {}))
    four, ended = record.get('four') if isinstance(record.get('four'), dict) else None, ''
    if four:
        seen, born = _ts(four, 'seen'), _ts(four.get('item'), 'published')
        peace = [held[p[0]] for p in war['pairs'] if p[0] in held]
        if not (seen and born and now - seen <= timedelta(hours=KEEP_L4_HOURS) and now - born <= timedelta(days=L4_NEWS_DAYS)):
            ended = 'old'
        elif rule and four.get('rule') != rule:
            ended = 'rule'
        elif len(peace) == len(war['pairs']) and max(peace) > born:
            ended = 'peace'
        else:
            try:
                import l4_memory
                took_back = l4_memory.corrected(four['item'], news, tracker, now)
            except Exception as e:
                took_back = ''
                print('[War Floor] %s: corrections not read (%s)' % (tracker, str(e)[:80]))
            if took_back:
                ended = 'corrected'
                record['four_void'] = {'titles': four['item'].get('titles') or [four['item'].get('title') or ''], 'at': now.isoformat(), 'by': took_back[:200]}
        if ended:
            record.pop('four', None)
            if ended != 'old':
                print('[War Floor] %s: the kept L4 ended (%s). %s' % (tracker, ended, str(four['item'].get('title') or '')[:100]))
            four = None
    void = _ts(record.get('four_void'), 'at') if isinstance(record.get('four_void'), dict) else None
    if record.get('four_void') and not (void and now - void <= timedelta(days=L4_NEWS_DAYS)):
        record.pop('four_void', None)
    return four, ended


def _list(words):
    return words[0] if len(words) == 1 else ', '.join(words[:-1]) + ' and ' + words[-1]


def _fought(tracker, articles, now):
    """Two outlets report an attack in the country, or fighting between the two sides."""
    import confirmed_act
    if confirmed_act.find(articles, tracker, now=now):
        return True
    war = RESTS[tracker]
    hits = [a for a in articles if any(_names_both(war, p, _clean(war, _flat(_headline(a)))) for p in war['pairs'])
            and _LOUD.search(_headline(a)) and not _NOT_LOUD.search(_headline(a))]
    return bool(hits and _two_outlets(hits, now))


UKRAINE_LATEST = 'rhetoric:ukraine:latest'


def follow_ukraine(redis_get):
    """Russia is the other side of Ukraine's war, so it rests where Ukraine rests: L4 while the war goes
    on, and L3 when Ukraine's own truce rule says so (rhetoric_tracker_ukraine.py, _war_floor_state).
    Ukraine's saved scan decides. With no saved scan, the war goes on."""
    try:
        saved = redis_get(UKRAINE_LATEST) or {}
    except Exception:
        saved = {}
    theirs = saved.get('war_floor') if isinstance(saved, dict) and isinstance(saved.get('war_floor'), dict) else {}
    floor = 3 if theirs.get('floor') == 3 and theirs.get('truce_since') else 4
    line = "Russia's war on Ukraine goes on." if floor == 4 else 'The truce in the war on Ukraine holds.'
    info = {'rests_at': floor, 'floor': floor, 'follows': 'ukraine', 'line': line, 'truce_since': theirs.get('truce_since'),
            'quiet_days': int(theirs.get('quiet_days') or 0), 'quiet_days_needed': QUIET_DAYS}
    return floor, ("Russia's war on Ukraine goes on" if floor == 4 else 'a truce in the war on Ukraine has held for %d quiet days' % info['quiet_days']), info


def news_act(articles, says, now=None):
    """The act that two or more outlets report as done, for level_gate.apply(act=...), or None.
    says(headline) gives the name of what happened (a city, an operation), or nothing."""
    try:
        import banner_gate
        now = now or datetime.now(timezone.utc)
        found = {}
        for a in articles or []:
            if isinstance(a, dict) and a.get('title') and not banner_gate.is_social(a):
                k = says(_headline(a))
                if k:
                    found.setdefault(k, []).append(a)
        best = max(((_two_outlets(rows, now), rows) for rows in found.values() if _two_outlets(rows, now)), key=lambda x: len(x[0][1]), default=None)
        if not best:
            return None
        (title, outlets, _), rows = best
        lead = next((a for a in rows if _headline(a) == title), rows[0])
        return {'level': 4, 'outlets': outlets[:8], 'count': len(outlets), 'title': title[:240], 'url': lead.get('url') or lead.get('link') or '', 'outlet': outlets[0]}
    except Exception as e:
        print('[War Floor] act check skipped (%s)' % str(e)[:80])
        return None


def hold(result, tracker, articles, redis_get, redis_set, ladder=None, level_keys=None, name=None, now=None, own=None, reads=None, rule=None, attack_news=None):
    """The war rule for a finished result: after level_gate.apply() and the pattern rules. It raises a
    level that is under the resting level, and says why. It never lowers one. Never raises an error.
    For the 48-hour memory of a confirmed L4 (l4_memory.py):
      own          the act that the country's own rule found, as level_gate.apply(act=...) gets it
      reads        the level that the country's own rule gives to one headline
      rule         that rule itself: its word lists, patterns, functions or files. Without it, nothing is kept
      attack_news  the stories that may confirm an attack, when not all may (Pakistan)"""
    if (tracker not in RESTS and tracker != 'russia') or not isinstance(result, dict):
        return result
    now = now or datetime.now(timezone.utc)
    try:
        import banner_gate
        import level_gate
        level, keys = level_gate._raw_level(result, tuple(level_keys or level_gate.LEVEL_KEYS))
        if level is None:
            return result
        news = [a for a in articles or [] if isinstance(a, dict) and a.get('title') and not banner_gate.is_social(a)]
        gate = result.get('level_gate') if isinstance(result.get('level_gate'), dict) else {}
        read = max(level, int(gate.get('raw_level') or 0))
        if tracker == 'russia':
            floor, reason, info = follow_ukraine(redis_get)
        else:
            kept, mark = None, None
            if rule:
                try:
                    import l4_memory
                    mark = l4_memory.fingerprint(rule)
                    if level >= 4:
                        void = (redis_get('%s:truce_state' % tracker) or {}).get('four_void')
                        kept = l4_memory.pick(news if attack_news is None else attack_news, tracker, now, own=own, reads=reads, result=result, void=void)
                except Exception as e:
                    print('[War Floor] %s: no attack kept (%s)' % (tracker, str(e)[:80]))
            floor, reason, info = rest(tracker, news, redis_get, redis_set, raw=level, act=kept, rule=mark,
                                       loud=lambda: read >= REST_LEVEL or _fought(tracker, news, now), now=now)
        info['news_level'] = read           # what this week's news reads by itself
        result['war_floor'] = info
        says = result.get('level_explainer') if isinstance(result.get('level_explainer'), dict) else {}
        scan = says.get('scan_health') if isinstance(says.get('scan_health'), dict) else {}
        if level >= floor and scan.get('state') != 'no_reading':
            return result
        floor = max(floor, level)
        for k in keys:
            if level_gate._int(result.get(k)) is not None:
                result[k] = floor
        level_gate._relabel(result, floor, ladder)
        result['level_gate'] = dict(gate, level=floor, held=False, floor=floor, floor_applied=True, floor_lifted=False,
                                    basis='Held at its floor of L%d: %s.' % (floor, reason))
        label, gloss = level_gate.PLATFORM_LADDER[floor]
        line = _rest_line(info, floor)
        weak = scan.get('scan') in ('thin', 'failed') or scan.get('state') in ('kept', 'no_reading')
        text = '%s is at L%d, a %s posture. %s%s' % (level_gate._display_name(tracker, name), floor, label.lower(), line,
                                                    ' Our newest scan found too little news, so it cannot show a change.' if weak else '')
        top, kept = {'headline': '', 'outlet': ''}, info.get('attack') if floor == 4 else None
        if kept:                          # the page names the attack that holds the level, not the week's top story
            say = 'Two or more outlets reported the same attack on %s.' % _day(_ts(kept, 'published'))
            title = _headline(kept).rstrip('.')
            top = {'headline': title, 'outlet': kept.get('source') or ''}
            text = '%s is at L4, a %s posture. %s The report: \u201c%s\u201d%s. %s' % (
                level_gate._display_name(tracker, name), label.lower(), say, title, ' (%s)' % top['outlet'] if top['outlet'] else '', line)
            result['level_act'] = {'at': 4, 'say': say, 'item': dict(kept, outlet=top['outlet'])}
        if read >= REST_LEVEL and level < REST_LEVEL and says.get('headline') and not weak and not kept:
            # News of an act is there, but the shared level rule held it. The page names that news too.
            top = {'headline': says['headline'], 'outlet': says.get('outlet') or ''}
            text = '%s is at L%d, a %s posture. %s The top report this week is \u201c%s\u201d%s. One report or one topic is not enough for a higher level.' % (
                level_gate._display_name(tracker, name), floor, label.lower(), info.get('line') or '', str(top['headline']).rstrip('.'), ' (%s)' % top['outlet'] if top['outlet'] else '')
        result['level_explainer'] = dict({k: v for k, v in says.items() if k != 'no_reading'}, tracker=tracker, level=floor, label=label, meaning=gloss, sentence=text,
                                         **top, scan_health=dict(scan, state='current', note='', reading_at=None))
        try:
            import summary_refresh
            summary_refresh.scanned(tracker, floor)
        except Exception:
            pass
        try:                              # Dec 31 2026: no "baseline" text at L3 or higher
            import baseline_text
            result = baseline_text.fix(result, tracker, name=name)
        except Exception:
            pass
        print('[War Floor] %s: L%d -> L%d. %s' % (tracker, level, floor, reason))
    except Exception as e:
        print('[War Floor] %s not held (%s)' % (tracker, str(e)[:80]))
    return result


def at_rest(raw, level):
    """True when the war itself, and not this week's news, holds the country at its level."""
    info = raw.get('war_floor') if isinstance(raw, dict) and isinstance(raw.get('war_floor'), dict) else {}
    if int(info.get('news_level') or 0) >= REST_LEVEL and not info.get('follows'):
        return False                        # there is news of an act: the page names it
    return bool(info.get('rests_at') and level and level <= int(info['rests_at']) and page_line(raw, level))


def on_reason(why, raw, level):
    """The regional summary's reason for a level that the war holds. The week's top story did not set
    this level, so it is not named as the reason."""
    if not isinstance(why, dict) or not at_rest(raw, level):
        return why
    info = raw['war_floor']
    line = page_line(raw, level)
    if level == REST_LEVEL and not info.get('truce_since') and not info.get('peace_with'):
        line = '%s No new major act is in this week\u2019s news.' % info.get('line')   # the country page gives the whole rule
    elif info.get('follows') and not info.get('truce_since'):
        line = info['line']
    word = str(why.get('label') or '')
    lead = why.get('lead') or '%s is at L%d.' % (str(raw.get('country_display') or ''), level)
    return dict(why, lead=lead, reason=line, source='', headline='', outlet='', url='', thread='', topics=[], lifted_by=[], basis='war_rest', label=word,
                text=(lead + ' ' + line).strip())


def _rest_line(info, level):
    n, need = int(info.get('quiet_days') or 0), int(info.get('quiet_days_needed') or REST_QUIET_DAYS)
    if info.get('follows') == 'ukraine':
        if level == 3:
            return 'The truce in the war on Ukraine has held for %d quiet days, so the level can rest at L3.' % n
        return ("Russia's war on Ukraine goes on, so the level stays at L4. L3 needs a truce that several outlets report, "
                'and then %d quiet days.%s' % (need, ' So far: %d.' % n if info.get('truce_since') else ''))
    if level == 2:
        return 'A peace has held for %d days with no confirmed attack.' % n
    if level >= 4:
        return 'Our last scan did not find the news behind L4 again, so L4 stays for up to %d hours.' % KEEP_L4_HOURS
    if info.get('truce_since'):
        return ('Two or more outlets reported a peace deal in %s. The level can go to L2 after %d days with no confirmed attack. So far: %d.'
                % (info.get('war') or 'the war', need, n))
    if info.get('peace_with'):
        return ('%s A peace deal with %s is reported. %s'
                % (info.get('line') or '', _list(info['peace_with']),
                   'L2 also needs peace with %s, and then %d days with no confirmed attack.' % (_list(info['peace_missing']), need) if info.get('peace_missing')
                   else '%s. Then the level can go to L2 after %d days with no confirmed attack.' % (info.get('also_missing') or '', need))).strip()
    them = 'them' if ' wars ' in (info.get('line') or '') else 'it'
    return ('%s A quiet week does not end %s, so the level rests at L3. L2 needs a lasting peace: a peace deal or a ceasefire, '
            'and then %d days with no confirmed attack.' % (info.get('line') or '', them, need)).strip()


def page_line(raw, level):
    """The sentence for a level that the floor holds, else ''."""
    gate = raw.get('level_gate') if isinstance(raw, dict) and isinstance(raw.get('level_gate'), dict) else {}
    info = raw.get('war_floor') if isinstance(raw, dict) and isinstance(raw.get('war_floor'), dict) else {}
    if not gate.get('floor_applied') or gate.get('floor') != level:
        return ''
    if info.get('rests_at'):
        return _rest_line(info, level)
    if level == 3:
        return 'A truce has held for %d days.' % int(info.get('quiet_days') or 0)
    if info.get('truce_since'):
        n = int(info.get('quiet_days') or 0)
        return 'The level stays at L4 until a truce holds for %d quiet days. So far: %d.' % (QUIET_DAYS, n)
    return 'The level stays at L4 until a truce holds for %d quiet days.' % QUIET_DAYS

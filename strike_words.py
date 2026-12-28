"""
strike_words.py -- Asifah Analytics -- the same file on the Middle East, Asia and Africa backends
v1.0.0 -- 28 December 2026

WHO STRUCK? The trackers leave out accidents: a fire, a crash, a collapse. But "Israeli jets hit
Damascus building, collapse kills six" is not an accident. When a state, an army, jets, warplanes,
artillery or drones strike, hit, target, bomb or pound something, it is an act, also when a fire or a
collapse follows, and in both word orders ("Fire at depot after Israeli strike").

  acted(text)   True when a state or an armed force struck something.
  clean(text)   the text without the "strikes" that nobody orders: lightning, a storm, a bus,
                a deal, a walkout.
English, French, Arabic and Hebrew. Change all three copies together.
"""

import re

_MANY = r"(?:jets|warplanes|bombers|gunships|helicopters|aircraft|planes|drones|uavs|forces|troops|tanks|gunboats|warships)"
_ONE = r"(?:army|military|air ?force|navy|artillery|drone|uav|idf|centcom|coalition|junta|rsf|irgc)"
_STATE = (r"(?:israel|turkey|t[uü]rkiye|us|u\.s\.?|united states|washington|russia|moscow|syria|iran|pakistan|india|afghanistan|taliban|saudi arabia|uae|jordan|"
          r"egypt|france|ethiopia|eritrea|sudan|chad|niger|nigeria|mali|burkina faso|rwanda|kenya|algeria|morocco)")
_ADJ = (r"(?:israeli|turkish|american|us|u\.s\.?|russian|syrian|iranian|pakistani|indian|afghan|taliban|saudi|emirati|jordanian|egyptian|french|ethiopian|eritrean|sudanese|chadian|nigerien|nigerian|malian|"
        r"burkinabe|rwandan|kenyan|algerian|moroccan|coalition|nato|army|military|government|regime|junta|rsf|air ?force|drone|air|aerial|jet|missile|rocket|naval|artillery|israel|iran|russia)")
_ARM = r"(?:army|military|air ?force|naval|navy|drone|jet|air|missile|rocket|artillery|tank)"
_ALSO = r"(?:(?:again|also|have|has|reportedly|repeatedly|twice|now|says? (?:it|they)|(?:\w+ )?(?:and|&) (?:jets|warplanes|artillery|drones|troops|forces)) ){0,2}"
_NOT = r"\b(?! (?:by|with|hard|back|out)\b)"
_BASE = r"(?:strike|hit|target|bomb|pound|pummel|raid|attack|shell|bombard|destroy|flatten|level)"
_PAST = r"(?:struck|striking|hit|hitting|targett?ed|targett?ing|bombed|bombing|pounded|pounding|pummell?ed|raided|attacked|attacking|shelled|shelling|bombarded|destroyed|flattened|levell?ed)"
_THIRD = r"(?:strikes|hits|targets|bombs|pounds|pummels|raids|attacks|shells|bombards|destroys|flattens|levels)"
_NOT_CIVIL = r"\b(?! (?:trucks?|vehicles?|bus|buses|cars?|convoys?|van|lorry|depot|base|camp)\b)"

_ACTED = re.compile("|".join((
    # Israeli jets hit ..., Turkish drones struck ...
    r"\b" + _MANY + " " + _ALSO + "(?:" + _BASE + "|" + _PAST + ")" + _NOT,
    # Syrian army strikes ..., a drone hits ...
    r"\b" + _ONE + " " + _ALSO + "(?:" + _THIRD + "|" + _PAST + ")" + _NOT,
    # Israel strikes ... ("floods in Turkey hit homes" does not count)
    r"(?<!in )(?<!of )(?<!near )(?<!across )(?<!hit )(?<!between )\b" + _STATE + " " + _ALSO + "(?:" + _THIRD + r"|struck|targett?ed|bombed|pounded|raided|attacked|shelled|bombarded|flattened)" + _NOT,
    r"\b" + _STATE + " (?:has|have) (?:again |repeatedly |now )?hit" + _NOT,
    # ... after an Israeli strike, US drone strikes
    r"\b" + _ADJ + " (?:" + _ARM + r" ){0,2}(?:air ?)?(?:strikes?|raids?|attacks?|bombings?|bombardments?|shelling)\b",
    r"\bair ?strikes?\b|\bdrone (?:strikes?|attacks?)\b",
    r"\b(?:launch\w*|carr(?:y|ies|ied) out|conduct\w*) (?:(?:an?|the|new|fresh|more|several|multiple|heavy|dozens of|a series of|a wave of) ){0,2}(?:" + _ARM + r" )?(?:strikes?|raids?|bombardments?)\b",
    # ... hit by Israeli jets, strike by an army drone
    r"\b(?:struck|hit|targett?ed|bombed|pounded|shelled|destroyed|flattened|strikes?|raids?|attacks?) by (?:(?:an?|the|suspected|" + _ADJ + r") ){0,3}(?:" + _MANY + "|" + _ONE + "|" + _STATE + "|" + _ADJ + r" (?:planes?|aircraft|missiles?|rockets?))" + _NOT_CIVIL,
    r"\b" + _ADJ + r" (?:missiles?|rockets?|shells) (?:strike|struck|hit|hits|strikes|slam\w*|land\w*)\b",
    # French
    r"\b(?:arm[ée]e|aviation|force a[ée]rienne|junte|fama|drones?|avions? de (?:chasse|combat)|chasseurs|h[ée]licopt[èe]res|artillerie|fsr)(?: [\w'’éè-]+){0,3}? (?:frappe(?:nt)?|a frapp[ée]|ont frapp[ée]|cible(?:nt)?|vise(?:nt)?|bombarde(?:nt)?|pilonne(?:nt)?|touche(?:nt)?|d[ée]trui(?:t|sent))\b(?! par\b)",
    r"\bfrappes? (?:a[ée]riennes?|de drones?|de l['’]arm[ée]e|de l['’]aviation|isra[ée]liennes?|turques?|am[ée]ricaines?|russes?|fran[çc]aises?|maliennes?)\b",
    # Arabic
    r"قصف|غار(?:ة|ات)|[يت]?ستهدف|استهدف(?:ت)?|استهداف|[يت]غير على|أغار",
    r"ضرب(?:ة|ات) (?:جوية|صاروخية|إسرائيلية|اسرائيلية|تركية|أمريكية|أميركية|روسية|سورية|إيرانية|بطائرة|بطائرات|للجيش|للاحتلال|للتحالف)",
    r"(?:إسرائيل|اسرائيل|الاحتلال|تركيا|روسيا|أمريكا|أميركا|واشنطن|التحالف|إيران|الجيش(?: \w+)?|(?:ال)?طيران(?: \w+){0,2}|(?:ال)?طائرات(?: \w+){0,2}|(?:ال)?مقاتلات(?: \w+)?|(?:ال)?مسيّ?رات(?: \w+)?) (?:[يت]?ضرب|ضربت)(?! (?:زلزال|عاصفة|هزة))",
    r"(?:إسرائيل|اسرائيل|تركيا|روسيا|أمريكا|أميركا|الجيش(?: \w+)?|(?:ال)?طيران(?: \w+){0,2}|(?:ال)?طائرات(?: \w+){0,2}) (?:[يت]?دمر|دمرت|[يت]دمر)",
    r"[يت]ضرب (?:الجيش|الطيران|الاحتلال)|هجوم (?:إسرائيلي|تركي|أمريكي|أميركي|روسي|جوي|بمسي)",
    # Hebrew
    r"תקיפ(?:ה|ת|ות)|תקפ(?:ה|ו)?\b|תקף\b|תוקפ\w*|הפצי[ץצ]\w*|הפצצ\w*|מפציצ\w*|הפגי[זצ]\w*|הפגז\w*",
    r"(?:צה[\"״]ל|ישראל|טורקיה|רוסיה|ארה[\"״]ב|חיל האוויר|מטוסי \w+|מטוסים|מטוסי|כטב[\"״]מים?|מל[\"״]טים?|הצבא)(?: \w+){0,2}? (?:פגע(?:ה|ו)?|השמיד(?:ה|ו)?|הרס(?:ה|ו)?)\b",
)), re.I)

_NOT_ORDERED = re.compile("|".join((
    r"\b(?:lightning|thunderbolts?|storms?|cyclones?|hurricanes?|floods?|rains?|earthquakes?|quakes?|tremors?|landslides?|disaster|tragedy|fires?|blaze|bus|minibus|trucks?|cars?|train|lorry|van|tanker|motorcycle|boat|ship|vehicles?) (?:strikes?|struck|hits?)\b",
    r"\b(?:planes|aircraft|helicopters|jets|drones|army|military|forces|troops) (?:target|targets|hit|hits|attack|attacks|bomb|bombs) (?:[\w-]+ ){0,4}?(?:wildfires?|fires?|blazes?|hot ?spots?|flames)\b",
    r"\bstr(?:ikes?|uck|iking) (?:an? |the |new )?(?:[\w-]+ ){0,3}?(?:deals?|accords?|agreements?|pacts?|balance|truce)\b|\bstr(?:ikes?|uck|iking) (?:gold|oil)\b(?! (?:fields?|depots?|sites?|facilit\w*|refiner\w*|tankers?|terminals?|wells?|plants?|stations?|infrastructure))",
    r"\b(?:targets?|hits?|raids?) (?:an? |the |new |record )*(?:deals?|records?|milestones?|markets? growth|tourism|investment|growth)\b",
    r"\b(?:hunger|general|labou?r|trade|token|wheel-?jam|shutter-?down|transport\w*|teachers?|workers?|miners?|doctors?|nurses?|traders?|drivers?|students?|unions?)['’]?s? (?:(?:go|goes|on|call|called|end|began|begin) ){0,2}(?:strikes?|striking)\b",
    r"\b(?:on|call|calls|called|join|joins) (?:an? )?strike\b(?! by)",
    r"\b(?:foudre|pluies?|orages?|cyclone|temp[êe]te|s[ée]isme|inondations?)(?: \w+)? (?:frappe(?:nt)?|a frapp[ée]|ont frapp[ée]|touche(?:nt)?)\b",
    r"(?:زلزال|عاصفة|هزة أرضية|صاعقة|سيول) \w*ضرب\w*|ضربة شمس",
)), re.I)


def clean(text):
    return _NOT_ORDERED.sub(' ', text or '')


def acted(text):
    return bool(_ACTED.search(clean(text)))

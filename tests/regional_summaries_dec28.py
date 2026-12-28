"""Real rows from the five regional summaries on Dec 28 2026 (about 8:30 AM ET), cut to what the
regional text needs: the level, the reason the tracker saved, its headline and outlet, and a few reports."""


def c(level, reason, headline='', outlet='', **more):
    return dict({'level': level, 'level_reason': dict({'level': level, 'reason': reason, 'headline': headline, 'outlet': outlet},
                                                      lifted_by=more.pop('lifted_by', []))}, **more)


TALK = 'Reports show talk, but no new threat or act this week.'
QUIET = 'No report shows pressure above normal this week.'

THEATRES = {
    'wha': {
        'cuba': c(4, 'Two or more outlets report a US strike on Cuba. In Cuba, fuel and electricity were already short, so damage is hard to repair. In the region, people who leave Cuba by sea usually reach Florida, Mexico or the Caribbean islands first. In the world, Russia and China are Cuba’s main partners, and each can choose between protest, aid and force. The United States threatened Cuba at least 5 times this week. This does not change the level.'),
        'haiti': c(4, 'The level rests at L4 until Haiti votes and 30 days pass with no mass killing and no major battle. Gangs killed three soldiers in Haiti this week. Violence drove thousands of people from their homes in Haiti this week.'),
        'argentina': c(3, 'More than one outlet reports a general strike.'),
        'brazil': c(3, 'Police stopped an armed plot against the federal government.'),
        'colombia': c(3, 'More than one outlet reports an attack on a national leader.', 'Colombia Deploys Troops After Drone Attack Targeting President'),
        'honduras': c(3, 'More than one outlet reports a mass killing.'),
        'bolivia': c(2, 'Roadblocks cut routes in Bolivia this week.'),
        'canada': c(2, 'The US threatened new tariffs on Canada this week. The United States threatened Canada twice this week. This does not change the level.'),
        'el_salvador': c(2, 'More than one outlet reports Salvadoran soldiers killed in Haiti.'),
        'mexico': c(2, 'Gangs killed four soldiers in Mexico this week.'),
        'panama': c(2, 'The main report this week: “Por la sequía, el canal de Panamá reduce el calado máximo de los buques” (ANSA Latina, in Spanish).'),
        'paraguay': c(2, 'The main report this week: “Itaipú dará 5.000 kits de víveres a Concepción” (La Nación (Paraguay), in Spanish).'),
        'us': c(1, TALK), 'chile': c(0, QUIET), 'peru': c(0, QUIET), 'venezuela': c(0, QUIET)},
    'africa': {
        'burkina_faso': c(4, 'Armed men killed at least 30 civilians in eastern Burkina Faso this week. Attackers abducted people in Ouagadougou this week.', 'At least 30 civilians killed by armed men in eastern Burkina Faso, local sources say', 'Africanews'),
        'mali': c(4, 'The army struck militant bases in the Ségou region this week. Fighting broke out in Bamako this week.', 'Malian Armed Forces and Africa Corps strike militant bases in the Ségou region', 'Maliweb'),
        'mozambique': c(4, 'Attackers killed 34 people in Niassa province this week. Armed militants attacked Cabo Delgado in the north this week.', 'Northern Mozambique Chapel Attack Leaves 34 Dead as Insurgency Pushes Into Niassa', 'Latin Times'),
        'sudan': c(4, 'The war between the army and the RSF, which began in April 2023, goes on. The RSF militia killed three people in Sudan this week. The RSF militia pushed toward Blue Nile state this week.', 'Three dead as Sudan army says RSF attacked from Ethiopia', 'Africanews'),
        'drc': c(4, 'Fighting broke out in Uvira in South Kivu this week. The CODECO militia attacked Ituri this week.', 'Dans l’est de la RDC, les rebelles mènent une nouvelle offensive d’ampleur vers Uvira, un an après leur départ de la ville', 'Le Monde.fr'),
        'nigeria': c(3, 'Armed men killed 24 to 25 people in Zamfara State in the north-west this week.', '25 killed, many missing in Zamfara bandit attack', 'Punch Newspapers'),
        'somalia': c(3, 'The main report this week: “Puntland soldier killed, three wounded in landmine explosions in Bari region” (Hiiraan Online).', 'Puntland soldier killed, three wounded in landmine explosions in Bari region', 'Hiiraan Online'),
        'cote_d_ivoire': c(2, 'A court canceled the election of Tidjane Thiam as head of the main opposition party.'),
        'ghana': c(2, 'Fighting broke out in Bunkpurugu in the north-east this week.'),
        'niger': c(2, 'President Tiani accused France and Ukraine of backing mercenaries this week.'),
        'rwanda': c(2, 'The US put sanctions on people or companies tied to Rwanda this week. The Congolese government warned or criticized Rwanda this week. This does not change the level.'),
        'south_africa': c(2, 'The trade dispute with the United States goes on, and the coalition is strained. There is no confrontation at home.'),
        'car': c(2, 'President Touadéra sent new recruits to face a rebel threat this week.')},
    'asia': {
        'china': c(4, 'China announced an operation at sea near Taiwan this week.', "U.S. opposes China's maritime operations east of Taiwan", 'Focus Taiwan Cross-Strait'),
        'taiwan': c(4, 'China announced an operation at sea near Taiwan this week. China warned or criticized Taiwan this week. This does not change the level.', "U.S. opposes China's maritime operations east of Taiwan", 'Focus Taiwan Cross-Strait'),
        'pakistan': c(4, 'Pakistan launched airstrikes in Afghanistan this week.', 'Pakistani air strikes kill several in Afghanistan as cross-border fighting escalates', 'France 24'),
        'afghanistan': c(4, 'Pakistan launched airstrikes in Afghanistan this week. The Taliban say they struck back.', 'Pakistan and the Taliban exchange airstrikes for second time this month', "FDD's Long War Journal"),
        # The reason as the Asia server gives it from its pull request of Dec 28 (level_reasons.py 1.1.1).
        'philippines': c(3, 'Chinese ships used a water cannon on a Philippine ship this week.', 'US, China trade barbs over water cannon attack on PCG', 'Manila Standard'),
        'japan': c(2, 'China and Japan traded protests, warnings or trade curbs this week. China warned or criticized Japan this week. This does not change the level.'),
        'vietnam': c(2, 'This week’s reports together set the level. No single event stands out.'),
        'dprk': c(2, 'North Korea used its state media to warn or accuse others this week.'),
        'south_korea': c(2, 'More than one outlet reports a US threat to pull troops out.'),
        'australia': c(2, 'More than one outlet reports a US move toward higher tariffs on Australian goods.'),
        'india': c(1, TALK + ' Pakistan warned or criticized India this week. This does not change the level.')},
    'europe': {
        'russia': c(4, 'The level comes from news on Russia’s ground war in Ukraine.'),
        'ukraine': c(4, 'Russia’s war on Ukraine keeps it at L4 or higher. The level comes from news on Russian attacks on Ukraine.', 'Russia preparing missile attack with about 70 missiles, Zelensky warns', 'Ukrinform'),
        'poland': c(4, 'The level comes from news on Russian pressure on Poland.', 'Poland vows response to suspected Russian drone incursion', 'news.az'),
        'finland': c(3, 'The level comes from news on drones, objects and aircraft in Finnish airspace.', 'Nato plans AWACS air surveillance over Nordics following missile incursions', 'yle news'),
        'moldova': c(3, 'The level comes from news on Russian pressure on Moldova.', 'Transnistria Votes as Russia’s Grip Weakens and Moldova’s Influence Grows', 'globalpost.com'),
        'romania': c(3, 'The level comes from news on sabotage, spying, cyber attacks and interference.', 'Nicușor Dan, despre raportul alegerilor anulate. „Există legături evidente între Călin Georgescu și Rusia”', 'newsweek românia'),
        'baltics': c(2, 'The level comes from news on drones, balloons and jets crossing in.', 'A Shahed-type attack drone now flies in NATO member Lithuania—built by a local company, not launched by Russia', 'euromaidan press'),
        'bulgaria': c(2, 'The level comes from news on attacks on ships off the Bulgarian coast.', 'Bulgarian MEPs Call for Stronger EU Response to Russian Attacks on Black Sea Shipping', 'бта'),
        'greece': c(2, 'The level comes from news on Greece and Türkiye.', 'Μικρός σεισμός μεγέθους 1.8 - Greece: Aegean Sea', 'Volcano Discovery'),
        'uk': c(2, 'The level comes from news on the territories and bases abroad.', 'Falklands forecasts £3.2m surplus as hospital staff pay concerns surface', 'mercopress'),
        **{k: c(1, TALK) for k in ('armenia', 'azerbaijan', 'belarus', 'cyprus', 'greenland', 'hungary', 'kazakhstan', 'turkey')}},
    'me': {
        'yemen': c(5, 'The level comes from news on Houthi strikes on Saudi Arabia.', "Saudi-Led Coalition Acts Against 4 More Ships Accused Of Supplying Houthis At Yemen's Ras Isa Port", 'Marine Insight'),
        'lebanon': c(4, 'The level comes from news on rocket fire and air strikes.', 'Lebanon: Hezbollah claims chemical reaction, not Israeli strike, led to factory fire in Beirut', 'news.webindia123.com'),
        'iraq': c(4, 'A foreign strike hit Iraq without Baghdad’s approval, and 2 outlets report it. The newest report is from December 26. L4 stays until seven days pass with no new report of it.', 'Iraq condemns U.S. strike that killed 3 Iranians and senior militia commander', 'NBC News'),
        'kuwait': c(4, 'Kuwait was attacked 4 times in 30 days, on November 26, December 14, December 22 and December 24, and 41 outlets report the newest attack. The newest report is from December 27. L4 stays until seven days pass with no new report of it.', 'Kuwait reserves right to respond following drone attacks launched from Iraq', 'Roya News English'),
        'qatar': c(4, 'The level comes from news on Qatar’s gas fields and gas exports.', "LNG Glut Pushed Back as Qatar's Export Disruptions Drag Into 2027", 'OilPrice.com'),
        'saudi_arabia': c(4, 'The level comes from news on attacks on Saudi Arabia. The Houthis made 4 separate statements (3 threats, one warning or condemnation) against Saudi Arabia this week. These statements do not change the level. Iran made one separate threat against Saudi Arabia this week. These statements do not change the level.', 'Mideast Stocks: Most Gulf markets fall as tanker attacks, Saudi-Houthi hostilities and Iran risks weigh', 'Zawya'),
        'iran': c(3, 'Yemen’s, Lebanon’s and Iraq’s levels lift it. Iran takes the levels of the groups it backs, up to L4. Yemen is at L5 because of news on Houthi strikes on Saudi Arabia. The level rule holds Iran at L3 until more reports back a higher level.', lifted_by=['yemen', 'lebanon', 'iraq']),
        'israel': c(3, 'The level comes from news on Israeli threats or plans to strike. Hizballah made 6 separate statements (3 threats, 3 warnings or condemnations) against Israel this week. These statements do not change the level.', "Israeli airstrikes hit Lebanon's eastern Bekaa Valley, security sources say, Aoun condemns strikes", 'IDF+strikes+operation+2026'),
        'syria': c(3, 'The level comes from news on Israel and Syria.'),
        'egypt': c(3, 'The level comes from news on Sudan’s war and the Nile.', 'Sudanese Analyst Accuses Egypt of Fueling Sudan Conflict with 5,000 Troops in Blue Nile State', 'Fana Media Corporation S.C'),
        'libya': c(1, TALK), 'oman': c(0, QUIET), 'uae': c(0, QUIET)},
}

# Rows of each summary's own signal list (cut).
SIGNALS = {
    'wha': [
        {'theatre': 'cuba', 'level': 4, 'priority': 13, 'category': 'tripwire', 'type': 'tripwire', 'short_text': 'US military action against Cuba -- confirmed by 2+ outlets',
         'meaning': 'The first US military action against Cuba since 1962; Russia and China would have to decide how to respond.',
         'sources': [{'title': 'UK should condemn US strike on Cuba as illegal, says senior Labour MP', 'source': 'BBC News'}]},
        {'theatre': 'colombia', 'level': 3, 'priority': 10, 'category': 'tripwire', 'short_text': 'Colombia: an attack on a national leader', 'meaning': '',
         'sources': []},
        {'theatre': 'panama', 'level': 3, 'priority': 9, 'category': 'canal', 'short_text': 'Panama Canal: fewer ships a day get through',
         'meaning': 'Expect higher shipping costs for US grain and LNG to Asia.', 'sources': []}],
    'africa': [], 'asia': [],
    'europe': [
        {'theatre': 'poland', 'level': 4, 'priority': 12, 'category': 'spoke', 'short_text': 'Poland: object that hit Poland', 'meaning': 'Poland is the main route for aid to Ukraine, so Russian sabotage, drones and missiles over the border aim to wear down its support.',
         'sources': [{'title': 'Object that hit Poland likely Russian jet-powered attack drone armed with warhead, say investigators', 'source': 'Notes from Poland'}]},
        {'theatre': 'finland', 'level': 3, 'priority': 10, 'category': 'tripwire', 'type': 'tripwire', 'short_text': 'Finland: Finland shooting down an object',
         'what_it_means': {'global': 'Each object tests how NATO treats its airspace: shoot down, or track and protest. Finland now shoots.'},
         'sources': [{'title': 'Stubb: Object shot down by Finland "highly likely" a Russian cruise missile', 'source': 'Yle News'}]},
        {'theatre': 'moldova', 'level': 3, 'priority': 11, 'category': 'war_spillover', 'short_text': 'Russian Drones Over Moldova: breached (12 outlets)', 'long_text': 'Moldova is constitutionally neutral with no fighter cover of its own; each incursion tests whether Chisinau and Bucharest answer.', 'sources': []},
        {'theatre': 'romania', 'level': 3, 'priority': 10, 'category': 'tripwire', 'short_text': 'Romania: Russian-linked sabotage plots being foiled',
         'sources': [{'title': 'Romania Exposes Russian Sabotage Plots Amid Black Sea Drone Attacks', 'source': 'cwibc.co.id'}]}],
    'me': [
        {'theatre': 'kuwait', 'level': 4, 'priority': 13, 'category': 'tripwire', 'type': 'tripwire', 'short_text': 'Kuwait was attacked 4 times in 30 days',
         'meaning': 'In Kuwait, homes, the airport and oil sites are within reach of drones from Iraq and missiles from Iran. In the region, the US has troops in Kuwait, and its choice is between more defenses, a strike back or a deal. Kuwait sends all of its oil through the Strait of Hormuz, and before the war it had become Europe’s largest supplier of jet fuel.',
         'sources': [{'title': 'Kuwait intercepts Iranian drone, missiles over one week after last attack', 'source': 'Khaleej Times'}]},
        {'theatre': 'saudi_arabia', 'level': 'high', 'priority': 5, 'category': 'unknown', 'type': 'tripwire', 'short_text': 'Tripwire: Houthi Salvo on Saudi Territory',
         'sources': [{'title': 'Two women killed from intercepted Houthi missile over Riyadh region, Saudi Arabia says', 'source': 'CNN'}, {'title': 'Two women killed by intercepted Houthi missile debris in Riyadh, officials say', 'source': 'BBC'}]},
        {'theatre': 'qatar', 'level': 'high', 'priority': 5, 'category': 'unknown', 'type': 'tripwire', 'short_text': 'Tripwire: Qatari LNG Carrier Attacked',
         'long_text': 'Every Qatari cargo transits Hormuz, so gas prices in Europe and Asia carry the risk first.',
         'sources': [{'title': 'Qatar Accuses Iran of Hostile Act After Third LNG Carrier Hit This Month', 'source': 'The Defense Post'}]}],
}
# Standing notes from each summary's hub wheels (cut).
def n(country, level, note):
    return {'country': country, 'level': level, 'state': 'lit', 'relationship_note': note}


NOTES = {
    'asia': [
        n('taiwan', 3, 'Beijing claims Taiwan and has never ruled out force. Taiwan makes most of the world’s advanced chips, so a blockade would hit nearly every economy and could pull in the US and Japan.'),
        n('afghanistan', 2, 'UN monitors say that al-Qaeda members live and train under Taliban protection. They are few. The risk is that branches elsewhere can use Afghanistan to train and plan.'),
        n('pakistan', 1, 'Pakistan helped broker the US-Iran agreement in June 2026, which put Islamabad back in favor in Washington.')],
    'africa': [
        n('drc', 2, 'Washington brokered the December 2025 accords between Congo and Rwanda and seeks cobalt and copper in return. M23 rebels were advancing again a year later, which puts the minerals deal at risk too.'),
        n('mozambique', 2, 'IS-Mozambique (locally "al-Shabaab") is an Islamic State province -- not Somalia\'s al-Qaeda-aligned al-Shabaab.')],
    'europe': [
        n('poland', 4, 'Poland is the main route for aid to Ukraine, so Russian sabotage, drones and missiles over the border, and pressure through Belarus aim to wear down its support.'),
        n('romania', 4, 'Romania has had more Russian drone entries than any other NATO country in 2026, and Russian drones now hit ships in its waters off the Danube mouth.')],
    'wha': [n('cuba', 2, 'Havana\'s oldest patron: oil, wheat and diplomatic cover.')],
    'me': [],
}
# Levels when the text on the page was written, where they are known.
THEN = {'wha': {'cuba': 3, 'argentina': 2, 'honduras': 2}, 'africa': {'somalia': 4}, 'europe': {'romania': 2},
        'asia': {'philippines': 2, 'india': 2}, 'me': {}}


def bluf(region):
    import copy
    return {'success': True, 'generated_at': '2026-12-28T13:26:00+00:00', 'theatre_summary': copy.deepcopy(THEATRES[region]),
            'signals': copy.deepcopy(SIGNALS[region]), 'convergence_panel': {'emanating': copy.deepcopy(NOTES[region])}, 'trackers_live': len(THEATRES[region]), 'trackers_missing': [], 'trackers_stale': [],
            'posture_label': 'CRITICAL', 'max_level': max(t['level'] for t in THEATRES[region].values())}


def levels_then(region):
    return dict({k: v['level'] for k, v in THEATRES[region].items()}, **THEN[region])

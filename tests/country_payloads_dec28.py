"""What three country trackers held on December 28, 2026 (public endpoints, shortened to the parts that country_voice.py reads).
Cuba: the scan of 14:29 UTC. Honduras: 14:34 UTC. Mali: 14:09 UTC."""

CUBA = {
    'theatre': 'Cuba', 'theatre_level': 4, 'timestamp': '2026-12-28T14:29:32+00:00', 'success': True,
    'level_act': {'at': 4, 'say': 'Two or more outlets report a US strike on Cuba. In Cuba: This scan found no report of deaths on two outlets. Two or more outlets report injured people. '
                                  'Havana says that its forces are on higher alert. The strike adds danger to a crisis of power cuts and shortages. In the region: Mexico and Brazil oppose the strike. '
                                  'No mass departure is confirmed. If one starts, Florida, Mexico and the Caribbean receive people first. In the world: Russia, China and Iran answered. '
                                  'These are words: no military move by Russia, China or Iran is confirmed.',
                  'item': {'title': "Trump says US strikes Havana shipyard to destroy Cuba's drone, missile program", 'outlet': 'wchstv.com'}},
    'so_what': {'scenario': 'US strike on Cuba, December 28: outside powers answer with words, not forces'},
    'top_signals': [
        {'category': 'us_pressure_cuba', 'level': 4, 'priority': 12, 'short_text': 'Cuba: US pressure is heavy -- the fuel blockade and regime-change goal',
         'what_it_means': {
             'global': 'It is a test of whether economic siege alone can force a political transition -- watched closely in Moscow, Beijing and Tehran.',
             'not_implied': 'Tough US statements are not military action.',
             'plain': 'Washington has blocked oil shipments to Cuba since January 2026, says regime change is its goal, and has indicted Raul Castro; talks held earlier in 2026 have stalled (Havana said on Dec 16 there is no dialogue).',
             'regional': 'Mexico stopped oil shipments under US tariff threat; other Caribbean and Latin governments are being pushed to pick a side.'}},
        {'category': 'red_line_us_direct_military_action', 'evidence': 'corroborated', 'level': 4, 'priority': 12,
         'short_text': 'Cuba: US military action against Cuba -- confirmed by 2+ outlets',
         'long_text': 'Blockade enforced by force, a strike, or troops inside Cuban waters or airspace. The first US military action against Cuba since 1962; Russia and China would have to decide how to respond.'},
        {'category': 'us_venezuela_pattern', 'level': 4, 'priority': 12, 'short_text': 'Cuba: Venezuela pattern: a US strike or a landing is confirmed',
         'meaning': 'Two or more outlets report a US strike on Cuba or a landing there.',
         'what_it_means': {
             'global': 'Russia and China would protest, but neither defended Maduro. Little direct oil-price effect: Cuba imports oil, it does not export it. The bigger signal is to Moscow and Beijing about the hemisphere.',
             'local': 'Fighting around Havana and the military; a grid already at a third of demand would fail further. Guant\u00e1namo becomes a base inside a war zone.',
             'plain': 'Two or more outlets report a US strike on Cuba or a landing there. That is an act, not a step before one. Final steps confirmed by 2+ outlets: US strikes near or on Cuba, airspace warnings or closure. '
                      'Reported by one outlet only, not yet confirmed: forces massing near Cuba. Rumoured, not reported as fact: ultimatum or exile offer to Havana.',
             'regional': 'A sea departure toward Florida and onward routes through Mexico and Central America; Caribbean shipping and tourism disrupted.'}},
        {'category': 'theatre_read', 'level': 4, 'priority': 12, 'short_text': 'Cuba: severe blackouts and shortages, heavy US pressure',
         'long_text': 'Everyday hardship: confrontation (power, fuel, food, medicine). US pressure 4, street protest 1, outside-power activity 0 (each 0-5; volume alone tops out at 2). Migration: background movement.'},
        {'category': 'humanitarian_civilian_pressure', 'level': 3, 'priority': 10, 'short_text': 'Cuba: blackouts and shortages are widespread -- power, water, food and medicine',
         'what_it_means': {
             'global': 'The US fuel blockade (since January 2026) and the loss of Venezuelan oil are the cause; Russia delivered one confirmed crude cargo (March 2026) and China rice and aid.',
             'local': 'No power means no water pumping, spoiled food, hospitals on generators and schools closing -- the daily experience of most Cubans.',
             'plain': "Cuba's grid has been covering only about a third of evening peak demand (UNE, Dec 14 2026: 1,075 MW available for 2,800 MW), with outages of a day or more in many areas.",
             'regional': 'Hardship is the main driver of emigration; Florida, Mexico and the Caribbean feel it first.'}},
    ],
}

# The same page once the tracker saves what followed the strike (Americas changes 96 and 98, on headlines of that morning).
CUBA_TIES = dict(CUBA, so_what={'scenario': 'US strike on Cuba, December 28', 'indicators': [
    {'text': 'Diplomatic ties: Two or more outlets report that Cuba broke off diplomatic ties with the US. The first reports are from December 28. Cuba also told US diplomats to leave. '
             'In Cuba, we judge that visa work and help for US citizens at the US embassy in Havana can stop when the diplomats leave. In the region, no country is confirmed yet as the one that speaks '
             'for the US in Cuba or for Cuba in the US. In the world, a break in ties is not a declaration of war. We judge that a mistake between the two sides is now harder to correct, because they lose their direct channel.'},
    {'text': 'Return flights: Two or more outlets report that Cuba stopped the flights that return Cuban migrants from the US. We judge that this gives Cuba a way to press Washington on migration, and Florida feels it first.'},
    {'text': 'Russia condemns the US strike. No Russian military move in Cuba is confirmed. We judge that Moscow objects, but does not show that it will defend Cuba. Ships, troops or weapons on the way would show that.'}]}, level_act={
    'at': 4, 'item': {'title': "Live: US launches 'precision strike' against Cuba, Trump says", 'outlet': 'AP'},
    'say': 'Two or more outlets report a US strike on Cuba. In Cuba, no two outlets have reported deaths from the US strike so far, but two or more report injured people. '
           'The strike adds danger to a crisis of power cuts and shortages. In the region, Mexico condemns the strike. No mass departure from Cuba by sea is confirmed. '
           'If one starts, Florida, Mexico and the Caribbean receive people first. In the world, Russia, China and Iran condemn the strike. '
           'These are words: no military move in Cuba by Russia, China or Iran is confirmed.',
    'effects': ['No two outlets have reported deaths from the US strike so far, but two or more report injured people.', 'Cuba broke off diplomatic ties with the US.',
                'Cuba stopped the flights that return Cuban migrants from the US.', 'Mexico, Russia, China and Iran condemn the strike.']})

HONDURAS = {
    'name': 'Honduras', 'theatre_level': 3, 'last_updated': '2026-12-28T14:34:41+00:00', 'success': True,
    'unasked_question': 'If Honduras goes back to Taiwan, does Beijing make it pay -- and if Washington keeps deporting Hondurans while remittances keep the economy afloat, how long does the alignment with Washington '
                        'hold at home, and what does the answer tell Guatemala, El Salvador and every capital still weighing Taipei against Beijing?',
    'ripples_lit': [{'name': 'Gangs, Prisons & the State of Exception', 'continent': 'Violence is a main driver of migration north.', 'globe': '--',
                     'country': 'MS-13 and Barrio 18 run extortion across the cities; prisons are flashpoints.',
                     'region': "El Salvador's crackdown pushed gangs and copycat policies across the region."}],
    'so_what': [{'bullet': 'Mass violence is confirmed. In Honduras that has led straight to new emergency powers before (2023).'}],
    'top_signals': [
        {'category': 'theatre_high', 'level': 3, 'priority': 10, 'short_text': 'Honduras: a mass killing -- confirmed by 2+ outlets',
         'long_text': 'Confirmed by 2+ outlets: a mass killing. One outlet only (not yet confirmed): a decision on Temporary Protected Status. Reporting is above its usual level on politics and protest.'},
        {'category': 'tripwire_mass_killing', 'evidence': 'corroborated', 'level': 3, 'priority': 10, 'short_text': 'Honduras: a mass killing -- reported by 2 separate outlets',
         'sources': [{'source': 'infobae', 'title': 'Masacre en Honduras: cinco personas mueren y cuatro resultan heridas durante una reuni\u00f3n familiar en Olancho'},
                     {'source': 'laprensa.hn', 'title': 'Fiesta termina en masacre en Olancho: cinco muertos y cuatro heridos'}],
         'what_it_means': {'not_implied': 'One more homicide story is not a change.',
                           'plain': 'MS-13 and Barrio 18 run extortion across the cities; a state of exception was first declared in December 2022. La Mosquitia and the Caribbean coast are landing zones for cocaine flights, and coca is now grown inside Honduras.'}},
        {'category': 'convergence', 'level': 3, 'priority': 10, 'short_text': 'Honduras: several areas are busier than usual at once',
         'long_text': 'More than one part of the Honduras picture is active in the same week: Governance & the Street, China & Taiwan. Pressures that usually move separately are moving together.'},
        {'category': 'actor_volume', 'level': 2, 'priority': 7, 'short_text': 'Honduras: more reporting than usual on China & Taiwan',
         'long_text': 'Coverage of China & Taiwan is running above its usual weekly level.',
         'what_it_means': {'global': 'A return to Taiwan would be the first reversal of its kind in years, and a test of what Beijing does about it.',
                           'plain': "Honduras dropped Taiwan for Beijing in March 2023 and joined the Belt and Road. The promised trade gains did not come: free-trade talks were shelved in 2026, imports from China dwarf exports, and shrimp farmers lost the Taiwanese market. "
                                    "Asfura's government says its review is complete and being evaluated; no switch had been announced as of December 2026."}},
        {'category': 'tripwire_tps_decision', 'evidence': 'single_source', 'level': 2, 'priority': 7,
         'short_text': 'Honduras: one outlet reports a decision on Temporary Protected Status -- not yet corroborated',
         'what_it_means': {'plain': 'Remittances were about US$12.3 billion in 2025, more than a quarter of the economy, almost all from the United States. Returns of Hondurans rose by about a third in 2026, and US Temporary Protected Status ended in September 2025 (appeal pending).',
                           'regional': 'What happens to Honduran migration is a preview for Guatemala and El Salvador, and is read in Washington first.'}},
    ],
}

MALI = {
    'country_display': 'Mali', 'theatre_level': 4, 'last_updated': '2026-12-28T14:09:03+00:00', 'success': True,
    'unasked_question': 'Everyone asks whether Bamako can hold. The sharper question is what the junta is paying to hold it -- the mines, and to whom.',
    'fronts': {'centre': {'level': 1, 'name': 'The centre (Mopti, S\u00e9gou, Douentza)', 'standing': True, 'standing_since': '2015-01',
                          'worst': {'title': 'Malian Armed Forces and Africa Corps strike militant bases in the S\u00e9gou region'}},
               'north': {'level': 1, 'name': 'The north (Kidal, Gao, Timbuktu, M\u00e9naka)', 'standing': True, 'standing_since': '2012-01',
                         'worst': {'title': 'Malian Armed Forces and Russian Africa Corps strike convoy of militants in Kidal'}},
               'south': {'level': 1, 'name': 'The south and the capital (Bamako, Kati, Kayes, Sikasso)', 'standing': False,
                         'worst': {'title': 'Mali: More than 11 tonnes of fake medicines seized in Bamako - APAnews'}}},
    'siege': {'state': 'quiet', 'reading': 'Blockade mentioned this window without new attacks or shortages.'},
    'mines': {'state': 'quiet', 'reading': 'Mining appears in reporting without a seizure, deal, exit or disruption.'},
    'coalition': {'state': 'separate', 'reading': 'JNIM and the FLA appear in reporting separately this window; no joint action reported.'},
    'russia_trajectory': {'state': 'holding', 'reading': "Russia's position reads HOLDING: no evidence class moved this window (no directional reporting). Quiet is not the same as stable -- a position lost without reporting also reads as holding."},
    'ripples_lit': [{'name': 'Russia / Africa Corps', 'continent': 'The model Russia sells in CAR, Libya and the Sahel: survival for concessions.',
                     'country': "The regime's guarantee; withdrew from Kidal; now guards convoys and installations.", 'globe': 'A Russia stretched by Ukraine has fewer men for Africa.',
                     'region': 'Mali, Burkina Faso and Niger all lean on Russia; Mali is where the bill comes due first.'},
                    {'name': 'China: lithium and gold', 'continent': 'Africa as a lithium source (Mali, Zimbabwe, Namibia, Nigeria, Ghana next door).',
                     'country': "Two lithium mines are Mali's newest export earners -- largely value added in China.", 'globe': 'Battery supply chains: more Chinese-controlled feedstock outside China.',
                     'region': "The ore exits through C\u00f4te d'Ivoire: Mali's mines depend on a neighbour the juntas distrust."}],
    'top_signals': [{'category': 'actor_signal', 'level': 2, 'priority': 6, 'short_text': 'Mali \u00b7 Russia / Africa Corps at ELEVATED',
                     'long_text': '"GSIM Claims Grad Rocket Attack On Russian Forces In Mali" (MEMRI | Middle East Media Research Institute)'},
                    {'category': 'actor_signal', 'level': 2, 'priority': 6, 'short_text': 'Mali \u00b7 China: lithium and gold at ELEVATED',
                     'long_text': '"Algeria Frees Six Chinese Nationals Held Hostage for More Than a Year in Mali" (Modern Ghana)'}],
}

# The reasons that the regional summaries held (the same day).
REASONS = {
    'honduras': {'level': 3, 'reason': 'More than one outlet reports a mass killing.', 'headline': 'Fiesta termina en masacre en Olancho: cinco muertos y cuatro heridos', 'outlet': 'laprensa.hn', 'lifted_by': []},
    'mali': {'level': 4, 'reason': 'The army struck militant bases in the S\u00e9gou region this week. Fighting broke out in Bamako this week.',
             'headline': 'Malian Armed Forces and Africa Corps strike militant bases in the S\u00e9gou region', 'outlet': 'Maliweb', 'lifted_by': []},
}

# The texts that stood on the three pages that morning.
OLD_TEXTS = {
    'cuba': {'headline': "Cuba's standoff has moved to armed incident after a reported US strike, with outside powers answering only in words.",
             'so_what': 'We assess that a reported US strike on Cuba has moved the crisis from confrontation to armed incident, with injuries reported but no confirmed deaths. Inside Cuba, the strike adds danger to blackouts and shortages that already cover only about a third of evening power demand. Across the region, Mexico and Brazil oppose the strike, and any mass departure would reach Florida, Mexico and the Caribbean first. Globally, Russia, China and Iran have responded with statements, and no military move by them is confirmed.',
             'unasked_question': "If the US strikes again or Havana's forces move, will Russia, China or Iran shift from words to forces, and which one would be positioned to matter?",
             'read': 'Asifah reads the armed-incident level as new today, and it rests on a reported US strike confirmed by two or more outlets, which is the event that sets the level. Injuries are reported, though this scan found no confirmed deaths. Havana says its forces are on higher alert, and US pressure through the fuel blockade and regime-change goal is also new. Humanitarian strain from power cuts and shortages is long-running and now sits beside the strike. Outside powers have responded with words only. Reporting is weighted by volume and severity, so the level signals rising tension rather than a measured fact on the ground. The picture would change if a second strike occurred, if US forces landed, or if Russian or Iranian forces or weapons moved toward Cuba. Talks starting without a second strike would point the other way.',
             'watch': ['A second US strike, or any US troops on Cuban soil']},
    'honduras': {'headline': 'Honduras moves to standoff hardening (L3) as a mass killing and a busy China-Taiwan review raise the stakes, though no recognition decision has been announced.',
                 'so_what': "Honduras is weighing whether to return to Taiwan, and Beijing may respond with pressure of its own, so the country's ties with China and the United States are now the central question.",
                 'unasked_question': "If Honduras returns to Taiwan and faces Beijing's reaction, can its government hold this alignment?",
                 'read': 'Asifah reads the level as standoff hardening (L3), up from pressure building (L2). The rise rests on three supports.', 'watch': []},
    'mali': {'headline': "Mali's reported level rose to armed incident (L4) this scan, while Russia's position and the mining picture held.",
             'so_what': "We assess that the junta's main question is what it must pay to keep the state standing, and the mines are part of that bill.",
             'unasked_question': "If Russia is stretched by Ukraine and Mali's lithium value mostly accrues in China, who is really paying for the junta's survival?",
             'read': 'Reporting points to armed incident (L4), up from pressure building (L2). This is a weighted reading of reports and statements, not a measured count of events on the ground.', 'watch': []},
}

# Texts that a test writer made from the four fact sheets with the present rules (not the live model). They must pass the checks.
NEW_TEXTS = {'cuba': {'headline': 'Two or more outlets report a US strike on Cuba and injured people there',
          'so_what': 'The strike adds danger for Cubans who already live with power cuts and shortages. If a mass departure starts, Florida, Mexico and the Caribbean receive people first, '
                     'but none is confirmed. Moscow, Beijing and Tehran closely watch whether economic siege alone can force a political transition in Cuba.',
          'unasked_question': 'If hardship in Cuba is the main driver of emigration, what does the strike change for Florida, Mexico and the Caribbean, which feel it first?',
          'read': 'Havana says that its forces are on higher alert after the strike. One outlet, wchstv.com, reports that President Trump says the US hit a Havana shipyard to destroy '
                  "Cuba's drone and missile program. Mexico and Brazil oppose the strike. Cuba rose from L3 to L4, a coercion posture, after two or more outlets reported the strike. "
                  "Washington has blocked oil shipments to Cuba since January 2026 and says that regime change is its goal. In mid-December, Cuba's grid covered only about a third of "
                  'evening peak demand. Many areas had outages of a day or more. No military move by Russia, China or Iran is confirmed.',
          'watch': ['Whether two outlets confirm a second US strike on Cuba.',
                    'Whether a mass departure from Cuba toward Florida, Mexico or the Caribbean starts.',
                    'Whether Russia, China or Iran makes a confirmed military move in Cuba.']},
 'cuba_ties': {'headline': 'Cuba breaks diplomatic ties with the US after a US strike on Cuba',
               'so_what': "The strike adds danger for Cubans who already live with power cuts and shortages. Asifah judges that Cuba's stop on migrant return flights gives it a way to "
                          'press Washington, and Florida feels it first. Moscow, Beijing and Tehran closely watch whether economic siege alone can force a political transition in Cuba.',
               'unasked_question': 'If Cuba no longer takes back migrants from the US by air, what does the break in ties mean for Florida, Mexico and the Caribbean?',
               'read': 'Two or more outlets report injured people from the strike. Cuba then broke off diplomatic ties with the US and stopped the flights that return Cuban migrants. '
                       'Mexico, Russia, China and Iran condemn the strike. Cuba rose from L3 to L4, a coercion posture, after the strike. Asifah judges that a mistake between the two sides '
                       'is now harder to correct, because they lose their direct channel. Washington has blocked oil shipments to Cuba since January 2026 and says that regime change is its '
                       "goal. In mid-December, Cuba's grid covered only about a third of evening peak demand. No two outlets have reported deaths from the strike so far. No military move "
                       'in Cuba by Russia, China or Iran is confirmed.',
               'watch': ['Whether US diplomats leave the embassy in Havana and visa work there stops.',
                         'Whether a mass departure from Cuba by sea starts.',
                         'Whether Russia, China or Iran makes a confirmed military move in Cuba.']},
 'honduras': {'headline': 'More than one outlet reports a mass killing of five people in Olancho, Honduras',
              'so_what': 'The mass killing took five lives and left four people injured in Olancho. Violence is a main driver of migration north from Honduras and its neighbours. What '
                         'happens to Honduran migration is a preview for Guatemala and El Salvador, and Washington reads it first.',
              'unasked_question': 'If violence such as the Olancho killing drives Hondurans north, what does that show Guatemala, El Salvador and Washington about migration from the '
                                  'region?',
              'read': 'The Honduran newspaper La Prensa and the news site Infobae both report five dead and four injured in Olancho. Infobae says that the attack took place during a family '
                      'gathering. Honduras rose from L2 to L3, a confrontation posture, after more than one outlet reported the mass killing. Two street gangs, MS-13 and Barrio 18, run '
                      'extortion across the cities. The government first declared a state of exception in December 2022. Money sent home by Hondurans abroad was more than a quarter of the '
                      'economy in 2025. Almost all of it came from the United States. The reports on the Olancho killing do not name who did it.',
              'watch': ['Whether two outlets name the group or the people behind the killing in Olancho.',
                        'Whether more than one outlet reports another mass killing in Honduras.',
                        'Whether Washington announces a decision on Temporary Protected Status for Hondurans.']},
 'mali': {'headline': "Mali's army strikes militant bases in the Ségou region, and fighting breaks out in Bamako",
          'so_what': 'The fighting brings danger to people in Bamako, while long wars go on in the north and the centre. Mali, Burkina Faso and Niger all lean on Russia, whose Africa Corps '
                     "force is the guarantee of Mali's regime. A Russia stretched by Ukraine has fewer men for Africa.",
          'unasked_question': "If Mali's junta relies on Russia to hold Bamako, what does it pay in mines, and what does that tell Burkina Faso and Niger?",
          'read': "The outlet Maliweb reports that Russia's Africa Corps took part in the army's strikes in the Ségou region. A headline also reports a strike by the two forces on a "
                  'militant convoy in Kidal, in the north. Mali rose from L2 to L4, a coercion posture, after the strikes in Ségou and the fighting in Bamako. The war in the north goes on '
                  'since 2012, and the war in the centre since 2015. Africa Corps withdrew from Kidal earlier and now guards convoys and installations. No report shows a seizure, a deal or '
                  "a disruption at Mali's mines. The reports do not say who fought in Bamako or how many people died there.",
          'watch': ['Whether the fighting in Bamako goes on or stops.',
                    'Whether militants attack the convoys or installations that Africa Corps guards in Mali.',
                    'Whether a mine in Mali reports a seizure, a deal or a disruption.']}}

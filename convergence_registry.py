"""
═══════════════════════════════════════════════════════════════════════
  ASIFAH ANALYTICS — CONVERGENCE REGISTRY
  v1.1.0 (May 23 2026)  ·  REGISTRY_VERSION 1.4.0 (Oct 29 2026): commodity webs
═══════════════════════════════════════════════════════════════════════

Single source of truth for cross-axis / cross-regional convergence narratives.

A "convergence" is a compound risk that emerges only when two or more
otherwise-independent signals fire simultaneously. The textbook example:

  - Country has active humanitarian crisis (Lebanon: 1M displaced, food insecurity)
  - Global commodity is in pressure surge (wheat: Black Sea grain corridor stress)
  - Country has structural import dependency on that commodity (Lebanon: 80% Black Sea wheat)
    → CONVERGENCE: humanitarian crisis × commodity surge × import dependency

This module is consumed by TWO layers of the analytical stack:

LAYER 2 — me_regional_bluf.py (and equivalents for other regions later):
  - Enriches existing humanitarian/stability signals with convergence context
  - Adds compound-risk language to the long_text of the trigger signal
  - Sets the {convergence_id}_active boolean flag on the signal for Layer 1 to read

LAYER 1 — global_pressure_index.py:
  - Detects convergence flags on signals flowing through regional BLUFs
  - Emits a NEW high-priority Tier-1 narrative for the convergence itself
  - Cross-regional tagging gives it +30 boost in synthesis ordering

ADDING A NEW CONVERGENCE:
  1. Append a dict to CONVERGENCE_REGISTRY below
  2. Verify the trigger_signal_category exists in the relevant regional BLUF
  3. Verify the commodity exists in commodity_tracker.COMMODITY_TYPES
  4. Deploy ME backend (both BLUF + GPI live there) — that's it

REQUIRED FIELDS per convergence entry:
  id                       — unique snake_case identifier (also used as category)
  commodity                — must match commodity_tracker COMMODITY_TYPES key
                             (use None for non-commodity-anchored convergences)
  country                  — primary country name for display + matching
  trigger_signal_category  — category string Layer 2 watches for in BLUF
  trigger_region           — which regional BLUF carries the trigger
                             (recognized: 'me', 'asia', 'europe', 'wha', 'africa')
  commodity_threshold      — min alert level: 'elevated', 'high', or 'surge'
  regions                  — list of regions for cross-regional Tier-1 boost
  priority                 — narrative priority (10-15 range)
  icon                     — emoji
  color                    — hex color
  headline_template        — supports {alert} placeholder for commodity status
  detail                   — static prose body
  facts                    — dict of structured anchors (display + audit)
  enrichment_text_template — Layer 2 long_text append (supports {alert}, {signals})

OPTIONAL FIELDS:
  trigger_signal_min_level — only fire if trigger signal is at this level or higher
  notes                    — analyst notes (not displayed)
"""

# ════════════════════════════════════════════════════════════════════
# THE REGISTRY
# ════════════════════════════════════════════════════════════════════

CONVERGENCE_REGISTRY = [
    {
        'id': 'uranium_route_dependency',
        'commodity': 'uranium',
        'country': 'kazakhstan',
        'trigger_signal_categories': ['commodity_convergence', 'russia_levers',
                                      'border_health_closure'],
        'trigger_signal_category': 'commodity_convergence',
        'trigger_region': 'europe',
        'commodity_threshold': 'elevated',
        'regions': ['europe', 'asia', 'global_market'],
        'priority': 16,
        'icon': '\u2622\ufe0f',
        'color': '#22c55e',
        'headline_template': 'Uranium route dependency -- {alert} pressure while the transit state is active',
        'watch_priority': 8,
        'watch_headline_template': 'Uranium route dependency on WATCH -- {alert} pressure, steady rather than rising',
        'detail': "STRUCTURAL READOUT: uranium pressure elevated while the state that OWNS THE ROUTE is simultaneously active. Kazakhstan produces roughly forty percent of the world's uranium and it transits Russia to reach market; Kazakh crude leaves the same way, via the Caspian Pipeline Consortium to Novorossiysk. WHAT IT MEANS: the commodity power is real and the commodity ROUTES belong to the neighbour being hedged against. WHY IT IS GATED: Kazakhstan is the world's largest uranium producer every single day of the year, so uranium pressure on its own is a standing condition and not news -- a sensor that always reads SURGE says nothing. This entry fires only when that standing exposure co-occurs with a live pressure vector on the route-holder: Russia-lever tempo, a commodity convergence the tracker has already gated open, or a movement restriction at the Russian frontier. That is the difference between a chokepoint existing and a chokepoint being tested. Watch: Kazatomprom (KAP.IL), CPC terminal status, rail transit notices, and whether Rosatom's enrichment and conversion role is mentioned alongside the transit question.",
        'facts': {
            'measurement': 'uranium pressure co-occurring with a live pressure vector on the transit state',
            'production_share': 'Kazakhstan ~40% of world uranium supply (Kazatomprom), #1 producer',
            'route': 'uranium transits Russia; Kazakh crude exits via CPC to Novorossiysk (~80% of exports)',
            'priced_instrument': 'Kazatomprom GDR, KAP.IL on the LSE International Order Book',
            'not_implied': 'This is not a forecast of supply interruption. Standing exposure plus an active route-holder is a CONDITION, not an event.',
        },
        'enrichment_text_template': '☢️ URANIUM ROUTE DEPENDENCY: pressure at {alert} on {signals} signal(s) while the transit state is active. ~40% of world supply, shipped through the neighbour being hedged against.',
        'notes': 'WIRED, with one dependency: europe_regional_bluf ANCHOR_TARGETS must map uranium -> kazakhstan (added v3.5.2) or the commodity gate reports commodity_unreadable. Multi-category trigger: the interpreter emits commodity_convergence only when its OWN gate opens, so this entry inherits that discipline and adds route-holder context on top.',
    },

    {
        'id': 'ca_containment_kazakhstan',
        'commodity': None,
        'country': 'kazakhstan',
        'cluster': 'central_asia_containment',
        'trigger_signal_category': 'border_health_closure',
        'trigger_region': 'europe',
        'trigger_signal_min_level': 3,
        'commodity_threshold': None,
        'regions': ['europe', 'asia'],
        'priority': 17,
        'icon': '\U0001f6a7',
        'color': '#f97316',
        'headline_template': 'Kazakhstan tightening its Russian frontier on health grounds',
        'detail': 'STRUCTURAL READOUT: Kazakhstan restricting movement at its Russian frontier on health grounds. The sharpest node in the cluster, because the measure cuts across its own export dependency: roughly four-fifths of Kazakh crude transits Russian territory via the Caspian Pipeline Consortium to Novorossiysk, and Kazakh uranium -- about forty percent of world supply -- transits Russia as well. WHAT IT MEANS: the multi-vector hedge is being tested from a direction Astana did not choose. A health closure at the Russian border is a lean away from one pole that cannot easily be framed as political, and it is applied to the same frontier the country\'s export revenue depends on. Watch: CPC terminal status, Kazatomprom (KAP.IL), USD/KZT, and whether the measure is described as sanitary or as transit policy.',
        'facts': {
            'measurement': 'state-level border, transit or movement restriction at the Russian frontier',
            'why_it_matters': 'A neighbour that restricts movement with Russia pays a real economic price and has every incentive not to antagonise Moscow. Acting anyway is a judgement about information, made by a party with no motive to overstate.',
            'not_evidence_of': 'outbreak severity. Precautionary closure on thin information is correct behaviour for a neighbouring state.',
        },
        'enrichment_text_template': '⚠️ CONTAINMENT AT THE RUSSIAN FRONTIER: Kazakhstan at {alert} on {signals} signal(s). Third-party state action -- corroboration from a party with costs to bear and no incentive to overstate.',
        'notes': 'WIRED. rhetoric_tracker_kazakhstan emits border_health_closure as a red line (severity 4 -> level 4), which clears trigger_signal_min_level 3 through the Europe backend\'s Layer 2 regime gate. The only node of this cluster that can currently fire.',
    },
    {
        'id': 'ca_containment_uzbekistan',
        'commodity': None,
        'country': 'uzbekistan',
        'cluster': 'central_asia_containment',
        'trigger_signal_category': 'border_health_closure',
        'trigger_region': 'europe',
        'trigger_signal_min_level': 3,
        'commodity_threshold': None,
        'regions': ['europe', 'asia'],
        'priority': 15,
        'icon': '\U0001f6a7',
        'color': '#f97316',
        'headline_template': 'Uzbekistan tightening its Russian frontier on health grounds',
        'detail': 'STRUCTURAL READOUT: Uzbekistan restricting movement at its Russian frontier. The binding exposure is labour remittances rather than trade. NO SENSOR: declared so the cluster can name what it cannot see.',
        'facts': {
            'measurement': 'state-level border, transit or movement restriction at the Russian frontier',
            'why_it_matters': 'A neighbour that restricts movement with Russia pays a real economic price and has every incentive not to antagonise Moscow. Acting anyway is a judgement about information, made by a party with no motive to overstate.',
            'not_evidence_of': 'outbreak severity. Precautionary closure on thin information is correct behaviour for a neighbouring state.',
        },
        'enrichment_text_template': '⚠️ CONTAINMENT AT THE RUSSIAN FRONTIER: Uzbekistan at {alert} on {signals} signal(s). Third-party state action -- corroboration from a party with costs to bear and no incentive to overstate.',
        'notes': 'PHASE 2 -- NO TRACKER. No rhetoric tracker exists for this country on any backend, so nothing emits this category and the node renders DARK in the cluster card by design. Declared deliberately so cluster_status names it in inactive_countries: this is the build-to-do list made visible, not a silent gap.',
    },
    {
        'id': 'ca_containment_kyrgyzstan',
        'commodity': None,
        'country': 'kyrgyzstan',
        'cluster': 'central_asia_containment',
        'trigger_signal_category': 'border_health_closure',
        'trigger_region': 'europe',
        'trigger_signal_min_level': 3,
        'commodity_threshold': None,
        'regions': ['europe', 'asia'],
        'priority': 15,
        'icon': '\U0001f6a7',
        'color': '#f97316',
        'headline_template': 'Kyrgyzstan tightening its Russian frontier on health grounds',
        'detail': 'STRUCTURAL READOUT: Kyrgyzstan restricting movement at its Russian frontier. Highest remittance exposure of the four relative to the size of its economy, so a movement restriction is a household-income event before it is a trade event. NO SENSOR.',
        'facts': {
            'measurement': 'state-level border, transit or movement restriction at the Russian frontier',
            'why_it_matters': 'A neighbour that restricts movement with Russia pays a real economic price and has every incentive not to antagonise Moscow. Acting anyway is a judgement about information, made by a party with no motive to overstate.',
            'not_evidence_of': 'outbreak severity. Precautionary closure on thin information is correct behaviour for a neighbouring state.',
        },
        'enrichment_text_template': '⚠️ CONTAINMENT AT THE RUSSIAN FRONTIER: Kyrgyzstan at {alert} on {signals} signal(s). Third-party state action -- corroboration from a party with costs to bear and no incentive to overstate.',
        'notes': 'PHASE 2 -- NO TRACKER. No rhetoric tracker exists for this country on any backend, so nothing emits this category and the node renders DARK in the cluster card by design. Declared deliberately so cluster_status names it in inactive_countries: this is the build-to-do list made visible, not a silent gap.',
    },
    {
        'id': 'ca_containment_mongolia',
        'commodity': None,
        'country': 'mongolia',
        'cluster': 'central_asia_containment',
        'trigger_signal_category': 'border_health_closure',
        'trigger_region': 'europe',
        'trigger_signal_min_level': 3,
        'commodity_threshold': None,
        'regions': ['europe', 'asia'],
        'priority': 15,
        'icon': '\U0001f6a7',
        'color': '#f97316',
        'headline_template': 'Mongolia tightening its Russian frontier on health grounds',
        'detail': 'STRUCTURAL READOUT: Mongolia restricting movement at its Russian frontier. The only node where the health risk and the economic exposure share terrain -- the plague-endemic steppe runs across the Mongolian frontier into Buryatia and Irkutsk, and Mongolia depends on Russian fuel and transit. NO SENSOR.',
        'facts': {
            'measurement': 'state-level border, transit or movement restriction at the Russian frontier',
            'why_it_matters': 'A neighbour that restricts movement with Russia pays a real economic price and has every incentive not to antagonise Moscow. Acting anyway is a judgement about information, made by a party with no motive to overstate.',
            'not_evidence_of': 'outbreak severity. Precautionary closure on thin information is correct behaviour for a neighbouring state.',
        },
        'enrichment_text_template': '⚠️ CONTAINMENT AT THE RUSSIAN FRONTIER: Mongolia at {alert} on {signals} signal(s). Third-party state action -- corroboration from a party with costs to bear and no incentive to overstate.',
        'notes': 'PHASE 2 -- NO TRACKER. No rhetoric tracker exists for this country on any backend, so nothing emits this category and the node renders DARK in the cluster card by design. Declared deliberately so cluster_status names it in inactive_countries: this is the build-to-do list made visible, not a silent gap.',
    },

    {
        'id':                      'wheat_lebanon',
        'commodity':               'wheat',
        'country':                 'lebanon',
        'cluster':                 'levant_wheat',
        'trigger_signal_category': 'humanitarian_lebanon',
        'trigger_region':          'me',
        'commodity_threshold':     'elevated',          # fires at elevated, high, or surge
        'regions':                 ['me', 'europe'],     # ME = Lebanon, Europe = Black Sea (UA/RU)
        'priority':                13,
        'icon':                    '\U0001f33e',         # 🌾
        'color':                   '#f59e0b',             # amber — economic axis primary
        'headline_template':       'Wheat-Lebanon convergence -- food security crisis compounded by global wheat {alert}',
        # Freshness tiering (Jun 2026): topline ONLY when wheat reporting is RISING.
        # A steady 7-day baseline drops to watch_priority so the structural risk
        # persists as context without dominating the GPI topline every cycle.
        'watch_priority':          6,
        'watch_headline_template': 'Wheat-Lebanon structural food-security exposure -- standing watch (global wheat {alert}, no fresh escalation this cycle)',
        'detail': (
            'Lebanon imports ~60-67% of its wheat from Ukraine and ~80-90% combined '
            'from Black Sea (Ukraine + Russia). National wheat reserves stand at ~1 month '
            'since the 2020 Beirut port explosion destroyed national grain silos -- '
            'never rebuilt. 1.05 million people (21%) face crisis-level hunger or worse from September 2026 '
            'to February 2027 (IPC, November 2026). The 2026 emergency appeal closed on August 31; the plan for 2027 asks for $1.78 billion. '
            'Watch: Black Sea grain corridor status, Russian wheat export taxes, '
            'Lebanese Mills Association statements, Lebanese Pound bread-price index. '
            'Compound risk: any Black Sea disruption during active humanitarian crisis '
            'is materially worse than during peacetime.'
        ),
        'facts': {
            'import_dep_pct':  '60-67% Ukraine, 80-90% Black Sea',
            'reserve_months':  1,
            'reserve_note':    'silos destroyed in 2020 Beirut port explosion',
            'food_insecure':   '1.05M IPC Phase 3+, Sep 2026 to Feb 2027',
            'appeal_funded':   '48% in mid-August 2026; the appeal closed on August 31',
        },
        'enrichment_text_template': (
            '\u26a0\ufe0f WHEAT-LEBANON CONVERGENCE: Global wheat at {alert} '
            '({signals} signals). Lebanon imports ~60-67% of wheat from Ukraine and '
            '~80-90% combined Black Sea (UA+RU); national wheat reserves ~1 month '
            'since 2020 Beirut port explosion destroyed grain silos. Compound risk: '
            'any Black Sea grain corridor disruption is materially worse during active '
            'humanitarian crisis, with 1.05 million people food-insecure (IPC Phase 3+, Sep 2026 to Feb 2027).'
        ),
        'notes': (
            'Founding convergence -- shipped May 3, 2026. Lebanese wheat reserves '
            'have NOT been rebuilt since 2020 explosion; this is structural fragility.'
        ),
    },

    # ───────────────────────────────────────────────────────────────
    # LEVANT WHEAT CLUSTER  (Sep 20 2026)
    # Siblings of wheat_lebanon. Kept as SEPARATE entries rather than one
    # widened entry because the whole analytic value is that the same shock
    # lands differently: Lebanon has no FX and no silos, Gaza has no state
    # and one crossing, Egypt has a subsidy that is fiscally load-bearing,
    # Syria was the breadbasket and is now an importer. Collapsing them
    # would erase exactly the distinction worth reporting.
    #
    # WFP REFRAME (Sep 2026): production is NOT the constraint. Russia and
    # Ukraine are growing the wheat; the Black Sea is mined, drone-struck
    # and uninsurable, so ~95% cannot move. The binding constraint is
    # TRANSIT, and for Gaza it is the LAST HUNDRED METRES.
    #
    # ⚠️ TRIGGER CATEGORIES BELOW ARE UNVERIFIED. Eight of the thirteen
    # convergences in this registry have never fired because their trigger
    # fingerprint was specified in a note and never built. Confirm these
    # categories exist in me_regional_bluf before expecting these to fire.
    # ───────────────────────────────────────────────────────────────
    {
        'id':                      'wheat_gaza',
        'commodity':               'wheat',
        'country':                 'gaza',
        'cluster':                 'levant_wheat',
        # v1.2.0 (Oct 5 2026) -- SCOPE WIDENED to the Palestinian territories,
        # Gaza-dominant. WFP, OCHA and IPC report Palestinian food insecurity
        # across BOTH Gaza and the West Bank, and the humanitarian convergence
        # detector files that reporting under 'pse' (ISO3, State of Palestine).
        # Matching on 'gaza' alone meant none of it ever reached this entry.
        #
        # The two territories fail by DIFFERENT mechanisms and the prose below
        # keeps them distinct: Gaza is a SUPPLY/THROUGHPUT constraint (aid-
        # delivered, crossing-bound); the West Bank is an ACCESS and
        # PURCHASING-POWER constraint (movement restrictions, labour-market
        # access, PA fiscal position -- see the palestinian_financial_access
        # cluster). Gaza remains the primary id and the dominant lane.
        'match_countries':         ['palestine', 'west_bank', 'pse'],
        'trigger_signal_category':  'humanitarian_gaza',
        'trigger_signal_categories': ['humanitarian_gaza',
                                      'humanitarian_palestine',
                                      'humanitarian_west_bank'],
        'trigger_region':          'me',
        'commodity_threshold':     'elevated',
        'regions':                 ['me', 'europe'],
        'priority':                15,
        'icon':                    '\U0001f33e',
        'color':                   '#dc2626',
        'headline_template':       'Wheat-Palestinian territories convergence -- Gaza aid-dependent and crossing-bound, West Bank access-constrained, global wheat {alert}',
        'watch_priority':          7,
        'watch_headline_template': 'Wheat-Palestinian territories structural exposure -- standing watch (global wheat {alert}, no fresh escalation this cycle)',
        'detail': (
            'Gaza has no sovereign wheat imports and no state buffer: supply is '
            'aid-delivered, which makes the binding constraint CROSSING THROUGHPUT '
            'rather than import financing or reserve depth. With Kerem Shalom the '
            'principal functioning crossing and no covered storage there, a shipment '
            'that survives the Black Sea, the insurance market and the sea leg can '
            'still be lost to rain in the last hundred metres. This is the only node '
            'in the cluster where WEATHER AT A SINGLE COORDINATE is a food-security '
            'variable. Watch: crossing open/closed status, daily truck throughput '
            'against requirement, precipitation forecast over the crossing, IPC '
            'classification, pipeline stocks held outside the perimeter. '
            'WEST BANK (second lane, different mechanism): food insecurity there is '
            'driven less by supply reaching the territory than by ACCESS and '
            'PURCHASING POWER -- movement and permit restrictions, loss of labour-'
            'market access, and Palestinian Authority fiscal position where withheld '
            'clearance revenue reaches household income through unpaid salaries (see '
            'the palestinian_financial_access cluster). A Black Sea price move '
            'therefore transmits to Gaza through DELIVERY and to the West Bank '
            'through AFFORDABILITY. Sources to watch across both: WFP market and '
            'food-security monitoring, OCHA oPt situation reporting, IPC analyses, '
            'and PCBS price series.'
        ),
        'data_completeness': (
            'PARTIAL -- structural facts established; live figures not yet sourced. '
            'This node reads on limited signals: the convergence logic is sound but '
            'the quantitative picture is incomplete. Absence here is unsourced, '
            'not zero.'
        ),
        'facts': {
            'supply_mode':      'aid-delivered; no sovereign import channel',
            'binding_constraint': 'crossing throughput, not import financing',
            'covered_storage':  'none at crossing -- precipitation is a spoilage vector',
            'crossings_open':   'principal crossing: Kerem Shalom (status not yet sourced)',
            'ipc_phase':        'not yet sourced',
            'trucks_per_day':   'not yet sourced -- actual vs requirement',
        },
        'enrichment_text_template': (
            '\u26a0\ufe0f WHEAT-GAZA CONVERGENCE: Global wheat at {alert} '
            '({signals} signals). Gaza is aid-dependent with no sovereign import '
            'channel; the constraint is crossing throughput, not financing. No covered '
            'storage at the principal crossing means precipitation is itself a '
            'spoilage vector. Compound risk: upstream corridor disruption and '
            'last-mile bottleneck are INDEPENDENT failure points -- clearing one '
            'does not clear the other.'
        ),
        'notes': (
            'Sep 20 2026 -- WFP-informed. The last-mile physical-conditions angle '
            'has no analog in any other registry entry and needs LOGISTICS_NODES '
            'plus a weather consumer to fire properly. Desk to supply facts marked '
            '[VERIFY].'
        ),
    },
    {
        'id':                      'wheat_egypt',
        'commodity':               'wheat',
        'country':                 'egypt',
        'cluster':                 'levant_wheat',
        'trigger_signal_category': 'humanitarian_egypt',  # [VERIFY exists in ME BLUF]
        'trigger_region':          'me',
        'commodity_threshold':     'high',                # higher bar: real reserves + state capacity
        'regions':                 ['me', 'africa', 'europe'],
        'priority':                12,
        'icon':                    '\U0001f33e',
        'color':                   '#f59e0b',
        'headline_template':       'Wheat-Egypt convergence -- subsidy fiscal exposure compounded by global wheat {alert}',
        'watch_priority':          5,
        'watch_headline_template': 'Wheat-Egypt structural subsidy exposure -- standing watch (global wheat {alert})',
        'detail': (
            'Egypt is among the world\'s largest wheat importers and operates a bread '
            'subsidy that is politically load-bearing rather than merely fiscal. The '
            'failure mode here is NOT hunger first -- it is the budget. A wheat shock '
            'arrives as an FX and subsidy-cost problem, and only becomes a street '
            'problem if the state chooses, or is forced, to pass the cost through. '
            'That makes Egypt the cluster node where FISCAL headroom, not reserve '
            'depth, is the variable to watch. Threshold deliberately set at HIGH '
            'rather than elevated: Egypt absorbs shocks that break Lebanon. '
            'Watch: GASC tender outcomes and prices, subsidy-reform statements, '
            'FX reserve trend, baladi bread price and ration-card changes.'
        ),
        'data_completeness': (
            'PARTIAL -- structural facts established; live figures not yet sourced. '
            'This node reads on limited signals. Absence here is unsourced, not zero.'
        ),
        'facts': {
            'import_rank':      'among the largest global wheat importers',
            'failure_mode':     'fiscal first, street second -- distinct from Lebanon/Gaza',
            'state_capacity':   'real reserves and procurement apparatus (GASC)',
            'import_share':     'not yet sourced -- Black Sea share of Egyptian imports',
            'subsidy_exposure': 'not yet sourced -- beneficiaries / budget line',
        },
        'enrichment_text_template': (
            '\u26a0\ufe0f WHEAT-EGYPT CONVERGENCE: Global wheat at {alert} '
            '({signals} signals). Egypt is a top-tier importer with a politically '
            'load-bearing bread subsidy. Failure mode is FISCAL before it is '
            'humanitarian: the shock lands on the budget and FX position first. '
            'Watch GASC tender prices, subsidy-reform language, baladi price.'
        ),
        'notes': (
            'Sep 20 2026. Activates the wheat_egypt sketch that has sat commented '
            'out at the bottom of this registry since v1.0. Higher commodity '
            'threshold on purpose -- Egypt is the cluster\'s resilient node, and '
            'firing it at the Lebanon bar would make the cluster count meaningless.'
        ),
    },
    {
        'id':                      'wheat_syria',
        'commodity':               'wheat',
        'country':                 'syria',
        'cluster':                 'levant_wheat',
        'trigger_signal_category': 'humanitarian_syria',  # [VERIFY exists in ME BLUF]
        'trigger_region':          'me',
        'commodity_threshold':     'elevated',
        'regions':                 ['me', 'europe'],
        'priority':                13,
        'icon':                    '\U0001f33e',
        'color':                   '#f59e0b',
        'headline_template':       'Wheat-Syria convergence -- former Levantine breadbasket now import-exposed, global wheat {alert}',
        'watch_priority':          6,
        'watch_headline_template': 'Wheat-Syria structural exposure -- standing watch (global wheat {alert})',
        'detail': (
            'Syria was the breadbasket of the Levant before 2011 and supplied much of '
            'the region\'s wheat. The war moved Levantine import dependence onto the '
            'Black Sea -- which is precisely the corridor now blocked. The substitution '
            'chain closed on itself: the region swapped a local supplier for a distant '
            'one, and the distant one is mined. LONG-HORIZON SIGNAL: WFP interest in '
            'rebuilding Syrian production would, over seasons rather than cycles, move '
            'this node from consumer back toward producer and structurally de-risk the '
            'whole cluster. That is a node-profile change to watch across years, not a '
            'scan-cycle signal. Watch: planted area and yield reporting, irrigation and '
            'input availability, Hasakah/Jazira harvest control, donor reconstruction '
            'commitments on agriculture.'
        ),
        'data_completeness': (
            'PARTIAL -- structural and historical facts established; current output '
            'not yet sourced. This node reads on limited signals.'
        ),
        'facts': {
            'historic_role':    'pre-2011 Levantine breadbasket and regional supplier',
            'current_role':     'import-dependent with limited FX',
            'substitution_link': 'Syrian output loss (2012-) is WHY the Levant moved onto Black Sea supply',
            'long_horizon':     'production rebuild = node-profile change over seasons, not cycles',
            'current_output':   'not yet sourced -- planted area / yield vs pre-war',
        },
        'enrichment_text_template': (
            '\u26a0\ufe0f WHEAT-SYRIA CONVERGENCE: Global wheat at {alert} '
            '({signals} signals). Syria was the pre-2011 Levantine breadbasket; its '
            'output loss is the reason regional dependence shifted onto the Black Sea '
            'corridor now blocked. The substitution chain closed on itself. Watch '
            'planted area, input availability, harvest-zone control, agricultural '
            'reconstruction commitments.'
        ),
        'notes': (
            'Sep 20 2026 -- WFP-informed. Carries the cluster\'s only multi-year '
            'structural thesis: rebuilding Syrian production de-risks Lebanon, Gaza '
            'and Jordan simultaneously. Worth surfacing as context even when the '
            'node itself is quiet.'
        ),
    },

    # ───────────────────────────────────────────────────────────────
    # ASIA CONVERGENCES (May 2026)
    # Cross-theater amplification narratives for the China-Taiwan-Japan
    # triangle, plus the China-Iran-Hormuz oil dependency vector.
    # Trigger region 'asia' or 'me' depending on origin signal.
    # ───────────────────────────────────────────────────────────────
    {
        'id':                      'pla_pressure_japan_response',
        'commodity':               None,                          # Not commodity-driven
        'country':                 'japan',
        'trigger_signal_category': 'japan_outbound_posture',
        'trigger_region':          'asia',
        'commodity_threshold':     None,                          # No commodity gate
        'regions':                 ['asia'],
        'priority':                14,
        'icon':                    '\U0001f396\ufe0f',             # 🎖️
        'color':                   '#ef4444',                       # red — security axis
        'headline_template':       'Asia security architecture activation -- China escalation + Japan posture hardening converge',
        'detail': (
            'Convergence pattern: China outbound rhetoric at L3+ (Directive or higher) '
            'AND Japan outbound posture at L3+ (PM/MoD/Diet committing to defense build-up '
            'or Article 9 reinterpretation language). When both fire simultaneously, '
            'this is the strongest available signal that East Asia security architecture '
            'is shifting from a bilateral US-Japan alliance frame to an explicit '
            'trilateral (US-Japan-Taiwan or US-Japan-Korea) posture. Watch for follow-on '
            'INDOPACOM signaling, Reciprocal Access Agreement updates, AUKUS Pillar 2 '
            'announcements, Japan-Philippines defense agreements. Compound risk: regional '
            'arms-race dynamics + reduced diplomatic off-ramp space.'
        ),
        'facts': {
            'china_threshold':    'outbound_max_level >= 3',
            'japan_threshold':    'outbound_max_level >= 3 OR article9_active',
            'historical_analog':  '2015 collective self-defense reinterpretation cycle',
            'key_indicators':     'JSDF deployment orders, INDOPACOM signaling, Diet votes',
        },
        'enrichment_text_template': (
            '\u26a0\ufe0f ASIA SECURITY ARCHITECTURE ACTIVATION: China outbound at {alert} '
            '({signals} signals) coincides with Japan posture hardening. This is the '
            'strongest convergence signal that regional alliance architecture is shifting '
            'toward explicit trilateral coordination. Watch INDOPACOM, RAA updates, AUKUS '
            'Pillar 2 expansion.'
        ),
        'notes': (
            'Asia-theatre founding convergence -- May 7 2026. Mirrors wheat-Lebanon '
            'pattern but for security rather than commodity axis.'
        ),
    },
    {
        'id':                      'taiwan_alliance_convergence',
        'commodity':               None,
        'country':                 'taiwan',
        'trigger_signal_category': 'taiwan_us_alliance',
        'trigger_region':          'asia',
        'commodity_threshold':     None,
        'regions':                 ['asia'],
        'priority':                14,
        'icon':                    '\U0001f91d',                    # 🤝
        'color':                   '#0ea5e9',                        # cyan — alliance axis
        'headline_template':       'Trilateral Taiwan defense convergence -- Japan + US + Taiwan signaling alignment',
        'detail': (
            'Convergence pattern: Japan taiwan_defense_active fingerprint TRUE + Taiwan '
            'us_alliance L3+ + (optionally) US INDOPACOM signaling at elevated levels. '
            'This converts what has historically been a strategically ambiguous '
            'US-Taiwan posture into an explicit trilateral defense commitment. '
            'Significantly raises the threshold for any PRC kinetic action against Taiwan '
            'and increases the probability of structured PLA escalation in response. '
            'Watch PLA Eastern Theater Command activity spikes, MFA condemnation cadence, '
            'TAO statements on "external interference."'
        ),
        'facts': {
            'japan_threshold':    'taiwan_defense_active = TRUE',
            'taiwan_threshold':   'us_alliance_level >= 3',
            'compound_effect':    'shift from strategic ambiguity to explicit trilateral commitment',
            'historical_analog':  '2021 Suga-Biden joint statement (Taiwan named for first time since 1969)',
        },
        'enrichment_text_template': (
            '\u26a0\ufe0f TRILATERAL TAIWAN DEFENSE CONVERGENCE: Japan committing to '
            'Taiwan defense + Taiwan signaling US alliance at {alert} ({signals} signals). '
            'Converts strategic ambiguity into explicit trilateral commitment. PLA '
            'escalation probability rises in response.'
        ),
        'notes': (
            'Captures the most consequential Asia convergence pattern -- '
            'Japan publicly defending Taiwan is a threshold change vs. all prior '
            'Japanese governments. Peter would have something to say about this.'
        ),
    },
    {
        'id':                      'hormuz_china_oil_dependency',
        'commodity':               'oil',
        'country':                 'china',
        'trigger_signal_category': 'iran_hormuz_pressure',
        'trigger_region':          'me',                            # Origin = Iran
        'commodity_threshold':     'elevated',                      # Lower bar than wheat-LBN
        'regions':                 ['me', 'asia'],                   # Cross-regional
        'priority':                15,                               # Highest -- structural China dependency
        'icon':                    '\U0001f6e2\ufe0f',                # 🛢️
        'color':                   '#f59e0b',                          # amber — economic axis
        'headline_template':       'China oil supply convergence -- Iran/Hormuz pressure compounded by China import dependency',
        'watch_priority':          6,
        'watch_headline_template': 'China-Hormuz oil structural exposure -- standing watch (global oil {alert}, no fresh Hormuz escalation this cycle)',
        'detail': (
            'About half of China\'s crude oil came through the Strait of Hormuz before the 2026 war. '
            'In October 2026 about 4.3 million barrels a day still did: 42% of all the crude that passed the strait (Kpler). '
            'When Iran posture (theatre_score) reaches operational levels (L3+) or IRGC '
            'fingerprint shows Hormuz/Persian Gulf in named_targets, China faces direct '
            'pressure on its energy security. This explains why China consistently pushes '
            'de-escalation rhetoric in MFA briefings during Iran tensions, why China invests '
            'heavily in alternative supply (CPEC pipeline, BRI infrastructure, Russia-China '
            'oil pipelines, Central Asia gas), and why China has repeatedly mediated between '
            'Iran and Saudi Arabia. Compound risk: Hormuz disruption simultaneously with '
            'global oil pressure surge would force structural change to Chinese energy '
            'sourcing -- with cascading effects on Belt and Road, yuan settlement deals, '
            'and Sino-Iranian strategic partnership timelines.'
        ),
        'facts': {
            'china_oil_dep':       'about 4.3 million barrels a day through Hormuz in October 2026, 42% of the crude that passed (Kpler)',
            'iran_threshold':      'theatre_score >= 60 OR irgc_level >= 3 OR hormuz in named_targets',
            'oil_threshold':       'elevated, high, or surge',
            'china_response':      'MFA de-escalation rhetoric, BRI/CPEC investment, RU/Central Asia substitution',
            'historical_analog':   '2019-2020 tanker-war period, 2024 Israel-Iran direct exchange',
        },
        'enrichment_text_template': (
            '\u26a0\ufe0f HORMUZ-CHINA OIL CONVERGENCE: Global oil at {alert} '
            '({signals} signals) AND Iran posture elevated. China takes about 42% of the crude that '
            'passes Hormuz (Kpler, October 2026); Iran pressure on Hormuz directly stresses Chinese energy '
            'security. Watch China MFA "stability" framing, BRI/CPEC investment '
            'announcements, RU/Central Asia substitution moves, yuan settlement deal news.'
        ),
        'notes': (
            'First cross-regional Asia convergence (ME trigger -> Asia consumer). '
            'Mirrors wheat-Lebanon pattern (ME-trigger -> Europe-consumer). '
            'This is THE structural reason China cares so much about Iran. '
            'May 7 2026 -- Rachel + Peter contribution.'
        ),
    },

    # ───────────────────────────────────────────────────────────────
    # REGIME SIGNALS (May 7 2026)
    # A third axis distinct from commodity (wheat/oil) and security (PLA/Taiwan).
    # Regime signals measure STRUCTURAL SHIFTS in the international system itself:
    # the post-1971 dollar order, the post-1945 sanctions architecture, the
    # post-Cold-War arms trade flows, the post-1973 OPEC oil order. These are
    # higher-order patterns — convergences of convergences — that emerge when
    # multiple states behave in ways consistent with a coordinated alternative
    # to the existing system.
    #
    # IMPORTANT: These are MEASUREMENT signals, not assertions. Asifah does not
    # claim "the system is fragmenting." It measures how many indicators
    # consistent with that thesis are firing, and lets the analyst decide.
    #
    # PHASE STATUS (as of May 7 2026):
    #   Phase 1 ✅ — Registry entries (this file)
    #   Phase 2 ⏳ — Tracker keyword bundles + fingerprint fields
    #   Phase 3 ⏳ — Country rhetoric cards, regional BLUF prose, GPI surfacing
    # ───────────────────────────────────────────────────────────────
    {
        'id':                      'financial_system_fragmentation',
        'commodity':               None,                            # Regime-axis, not commodity
        'country':                 'iran',                          # Iran is densest near-term signal source
        'trigger_signal_category': 'iran_dedollarization_active',   # Wired in Phase 2 (Iran tracker)
        'trigger_region':          'me',
        'commodity_threshold':     None,
        'regions':                 ['me', 'asia', 'europe'],         # Genuinely global
        'priority':                18,                                # Top of pyramid — regime-level > commodity-level
        'icon':                    '\U0001f310',                      # 🌐
        'color':                   '#a855f7',                          # purple — regime axis (distinct from amber/red/cyan)
        'headline_template':       'Financial system fragmentation -- parallel infrastructure construction across sanctioned states',
        'detail': (
            'STRUCTURAL READOUT: When sanctioned and aligned states (Iran, Russia, '
            'China, Belarus, DPRK) simultaneously build out non-dollar payment '
            'infrastructure -- gold-for-oil settlement, yuan-denominated trade, CIPS '
            'integration, BRICS Pay, mBridge CBDC, SPFS, gold reserve accumulation -- '
            'this is no longer tactical sanctions evasion. It is parallel infrastructure '
            'construction. The post-Bretton Woods dollar-denominated international '
            'financial order is being actively bypassed at sufficient scale to constitute '
            'a measurable structural shift. WHAT IT MEANS: the dollar system\'s network '
            'effects (deep capital markets, SWIFT messaging, correspondent banking) '
            'remain dominant in volume terms -- but the existence of a functioning '
            'parallel system means the U.S. financial sanctions toolkit is materially '
            'less effective against coordinated bloc actors than it was in the '
            '2012-2018 period. Watch: percent of Russia-China trade settled in non-USD; '
            'CIPS daily transaction volumes; Iran gold market activity (Tehran gold '
            'bourse SURGE -- already firing per dashboard 5/7/2026); BRICS Pay rollout '
            'milestones; central bank gold reserve buying (especially PBOC). Compound '
            'risk: each new participating country lowers the marginal cost for the next '
            'one to join (network effect).'
        ),
        'facts': {
            'system_at_risk':     'post-Bretton Woods dollar-denominated trade settlement',
            'parallel_systems':   'CIPS (China), SPFS (Russia), BRICS Pay, mBridge CBDC, gold-for-oil',
            'dollar_share':       '~88% of FX transactions (BIS) — still dominant, but trending',
            'historical_analog':  '1971 Nixon shock (regime change, not crisis)',
            'inflection_signal':  'gold-for-oil settlement at sustained commercial scale',
            'firing_today':       'Iran gold market SURGE (sanctions evasion) — L4 economic — 5/7/2026',
        },
        'enrichment_text_template': (
            '\u26a0\ufe0f FINANCIAL SYSTEM FRAGMENTATION: {signals} regime indicators '
            'firing at {alert} levels across sanctioned/aligned states. Gold-for-oil '
            'settlement, yuan-denominated trade, CIPS integration, BRICS Pay, gold '
            'reserve accumulation -- parallel financial infrastructure construction at '
            'scale. STRUCTURAL READ: post-Bretton Woods dollar-settlement order '
            'increasingly bypassable by coordinated bloc actors. U.S. sanctions toolkit '
            'effectiveness materially degraded vs 2012-2018 baseline. Watch CIPS volumes, '
            'central bank gold buying, Russia-China non-USD trade share.'
        ),
        'notes': (
            'TOP-OF-PYRAMID regime signal -- May 7 2026. The most consequential '
            'measurement Asifah produces. Inspired by 5/7 dashboard catching Iran '
            'gold market SURGE (L4 economic) -- ChatGPT correctly identified the '
            'meta-pattern but could not measure it. Asifah can. PHASE 2 NEEDS: '
            'iran_dedollarization_active fingerprint in Iran tracker '
            '(gold-for-oil keywords, Bourse, Sepah Bank, yuan settlement). '
            'PHASE 3 NEEDS: surfacing on Iran/China/Russia rhetoric pages, ME+Asia+Europe '
            'BLUFs, top of GPI. Honest framing: this measures the thesis, does not '
            'assert it. Diplomats and policymakers can decide if 7-of-12 indicators '
            'firing constitutes regime change.'
        ),
    },
    {
        'id':                      'dedollarization_drumbeat',
        'commodity':               None,
        'country':                 'china',                          # China MFA is densest rhetoric source
        'trigger_signal_category': 'china_yuan_internationalization',
        'trigger_region':          'asia',
        'commodity_threshold':     None,
        'regions':                 ['asia', 'me', 'europe'],          # Cross-bloc rhetoric
        'priority':                17,                                  # Just below fragmentation -- rhetoric < action
        'icon':                    '\U0001f4e2',                         # 📢
        'color':                   '#a855f7',                            # purple — regime axis
        'headline_template':       'Dedollarization drumbeat -- coordinated public commitment to alternative settlement',
        'detail': (
            'STRUCTURAL READOUT: Public-stage rhetoric from senior officials of major '
            'states (China MFA, Russia MFA, Iranian leadership, Brazilian/Indian '
            'finance ministry, ASEAN bodies) explicitly naming dedollarization, '
            'SWIFT alternatives, BRICS settlement, or yuan internationalization as '
            'policy goals. WHAT IT MEANS: rhetoric is downstream of action -- but it '
            'is also a forward indicator. When officials publicly commit to a regime '
            'alternative, they are (a) accepting domestic political cost of the framing, '
            '(b) signaling to other states that coordination is welcome, and (c) raising '
            'the cost of policy reversal. This is distinct from financial_system_'
            'fragmentation, which measures behavior; this measures public commitment. '
            'Both can fire independently. Watch: BRICS summit communiques, China MFA '
            'press briefings on financial sovereignty, Lavrov/Putin SPIEF speeches, '
            'Iranian leadership Friday sermons on resistance economy, Lula/Modi joint '
            'statements on multipolar trade. Compound risk: rhetoric coordination '
            'precedes operational coordination by 6-18 months historically.'
        ),
        'facts': {
            'measurement':        'public-stage commitment to non-dollar settlement',
            'distinguishing':     'measures rhetoric, not behavior (vs fragmentation)',
            'lead_indicator':     '6-18 month forward signal for operational coordination',
            'historical_analog':  '2009-2014 BRICS bank rhetoric -> 2015 NDB launch',
            'key_speakers':       'China MFA, Russia MFA, Iran leadership, Lula, Modi, Putin SPIEF',
        },
        'enrichment_text_template': (
            '\u26a0\ufe0f DEDOLLARIZATION DRUMBEAT: {signals} senior-official statements '
            'at {alert} levels naming dedollarization/SWIFT-alternatives/BRICS-settlement '
            'as policy goals. PUBLIC COMMITMENT signal -- distinct from behavioral '
            'fragmentation. Historically a 6-18 month lead indicator for operational '
            'coordination. Watch BRICS summits, MFA briefings, SPIEF speeches.'
        ),
        'notes': (
            'Rhetoric-driven companion to financial_system_fragmentation. Both can '
            'fire independently. PHASE 2 NEEDS: china_yuan_internationalization '
            'category in China tracker (CIPS, BRICS Pay, mBridge keywords); also adds '
            'similar fingerprints to Russia (Lavrov/Putin) and Iran (resistance economy) '
            'trackers. PHASE 3 NEEDS: surfacing on rhetoric pages + regional BLUFs + GPI.'
        ),
    },
    {
        'id':                      'sanctions_evasion_cluster',
        'commodity':               None,
        'country':                 'iran',                          # Iran is densest evasion source
        'trigger_signal_category': 'iran_gold_for_oil_active',      # FIRING TODAY -- L4 economic
        'trigger_region':          'me',
        'commodity_threshold':     None,
        'regions':                 ['me', 'europe', 'asia'],          # Iran/Russia/Belarus + China facilitation
        'priority':                16,
        'icon':                    '\U0001f4b0',                      # 💰
        'color':                   '#a855f7',                          # purple — regime axis
        'headline_template':       'Sanctions evasion cluster -- coordinated tactical bypass across multiple sanctioned states',
        'detail': (
            'STRUCTURAL READOUT: Tactical-level sanctions evasion behavior firing '
            'simultaneously across multiple sanctioned states (Iran, Russia, Belarus, '
            'DPRK) -- gold-for-oil settlement, shadow fleet operations, third-country '
            'reflagging, sanctioned-bank renaming, named-individual evasion entities, '
            'crypto/stablecoin trade settlement. WHAT IT MEANS: when evasion behavior '
            'clusters in time across uncoordinated regimes, it suggests either '
            '(a) shared methodology transfer (sanctioned states learning from each '
            'other), (b) shared facilitator networks (likely Chinese SOE banks, Turkish '
            'gold dealers, UAE/Hong Kong/Singapore intermediaries), or (c) coordinated '
            'response to specific Western sanctions actions. This is NOT regime change '
            'on its own -- evasion has existed since sanctions existed. The signal is '
            'INTENSITY: when 3+ sanctioned states show simultaneous high-evasion '
            'activity, the U.S. sanctions enforcement bandwidth is materially '
            'overstretched. Watch: Iran gold market activity (FIRING TODAY 5/7/2026), '
            'Russian shadow fleet incidents, OFAC SDN list additions, Treasury 311 '
            'special measures, sanctioned-bank renaming patterns.'
        ),
        'facts': {
            'firing_today':        'Iran gold market SURGE (L4 economic) -- 5/7/2026',
            'measurement':         'simultaneous evasion intensity across 3+ sanctioned states',
            'distinguishing':      'tactical bypass (vs structural fragmentation)',
            'key_facilitators':    'Chinese SOE banks, Turkish gold dealers, UAE/HK/SG intermediaries',
            'us_implication':      'OFAC enforcement bandwidth overstretch when 3+ states fire simultaneously',
        },
        'enrichment_text_template': (
            '\u26a0\ufe0f SANCTIONS EVASION CLUSTER: {signals} evasion indicators at '
            '{alert} levels across Iran/Russia/Belarus/DPRK -- gold-for-oil, shadow '
            'fleet, third-country reflagging, sanctioned-bank renaming. STRUCTURAL READ: '
            'tactical bypass intensity, not regime change -- but when 3+ states fire '
            'simultaneously, OFAC enforcement bandwidth is overstretched. Watch Iran '
            'gold market, Russian shadow fleet, Treasury 311 actions.'
        ),
        'notes': (
            'Tactical-level companion to financial_system_fragmentation -- evasion '
            'happens at all times; the signal is intensity and simultaneity. '
            'Iran gold market SURGE (5/7/2026) is the trigger that prompted this entire '
            'regime-signal architecture. PHASE 2 NEEDS: iran_gold_for_oil_active '
            'fingerprint (Tehran Bourse, Sepah Bank, gold-for-oil keywords); '
            'russia_shadow_fleet_active in Russia tracker; belarus_sanctions_relay in '
            'Belarus tracker. PHASE 3 NEEDS: surfacing.'
        ),
    },
    {
        'id':                      'arms_trade_realignment',
        'commodity':               None,
        'country':                 'russia',                        # Russia is biggest non-Western arms exporter
        'trigger_signal_category': 'russia_arms_export_active',
        'trigger_region':          'europe',
        'commodity_threshold':     None,
        'regions':                 ['europe', 'me', 'asia'],          # Russia <-> Iran/DPRK/Venezuela/China
        'priority':                16,
        'icon':                    '\U0001f6e9\ufe0f',                # 🛩️
        'color':                   '#a855f7',                          # purple — regime axis
        'headline_template':       'Arms trade realignment -- weapons flows along non-Western channels',
        'detail': (
            'STRUCTURAL READOUT: Major weapons transfers flowing along Russia-Iran-DPRK-'
            'Venezuela-China channels rather than U.S./NATO/Israeli/European supply '
            'chains. Specifically: Iranian Shahed drones to Russia, North Korean '
            'artillery shells to Russia, Russian Su-35s/S-400s to Iran, Chinese drone '
            'components to Iran/Russia, Russian air defense to Venezuela. WHAT IT MEANS: '
            'the post-Cold-War arms trade order assumed Western (especially U.S.) '
            'dominance in advanced systems and quasi-monopoly on supplier-of-choice '
            'status for non-aligned states. When sanctioned states begin acting as '
            'major weapons suppliers TO each other AND to non-aligned third parties, '
            'this represents structural change -- a parallel arms trade ecosystem with '
            'its own training pipelines, maintenance contracts, and doctrinal exchange. '
            'Compound effect: each successful transfer establishes precedent that '
            'lowers political cost of the next. Watch: SIPRI annual data, named-system '
            'transfers in Telegram OSINT (Shahed sightings, S-400 deployments), '
            'Treasury sanctions on supplier networks, third-country end-user '
            'destinations (Algeria, Vietnam, Egypt purchase decisions).'
        ),
        'facts': {
            'measurement':        'weapons flows along Russia-Iran-DPRK-Venezuela-China axes',
            'systems_in_play':    'Shahed drones, NK artillery, S-400, Su-35, Chinese drone components',
            'historical_analog':  'Cold War parallel arms trade (Soviet bloc) -- though current is more transactional',
            'doctrine_signal':    'training pipelines, maintenance contracts, doctrinal exchange',
            'key_data_sources':   'SIPRI annual, Telegram OSINT named-system sightings, Treasury sanctions',
        },
        'enrichment_text_template': (
            '\u26a0\ufe0f ARMS TRADE REALIGNMENT: {signals} weapons-transfer indicators '
            'at {alert} levels along Russia-Iran-DPRK-Venezuela-China channels. '
            'STRUCTURAL READ: parallel arms trade ecosystem with own training/maintenance/'
            'doctrine pipelines. Each transfer lowers political cost of next. Watch '
            'SIPRI data, Shahed sightings, third-country end-user decisions.'
        ),
        'notes': (
            'Military-axis companion to financial regime signals. Russia-DPRK shell '
            'transfers + Iran-Russia Shahed transfers are the headline patterns of '
            '2024-2026. PHASE 2 NEEDS: russia_arms_export_active in Russia tracker; '
            'similar fingerprint additions in Iran (Shahed exports), DPRK (when DPRK '
            'tracker exists), Venezuela (when WHA expands). PHASE 3 NEEDS: surfacing on '
            'Russia/Iran rhetoric pages, Europe + ME BLUFs, GPI.'
        ),
    },
    {
        'id':                      'energy_bloc_consolidation',
        'commodity':               None,                            # Meta-signal across oil/gas
        'country':                 'iran',                          # Iran is densest near-term trigger
        'trigger_signal_category': 'iran_opec_realignment',
        'trigger_region':          'me',
        'commodity_threshold':     None,
        'regions':                 ['me', 'europe', 'asia'],          # OPEC-Russia-China energy axis
        'priority':                16,
        'icon':                    '\u26fd',                          # ⛽
        'color':                   '#a855f7',                          # purple — regime axis
        'headline_template':       'Energy bloc consolidation -- OPEC+ fragmentation and sanctioned-state oil flows',
        'detail': (
            'STRUCTURAL READOUT: The post-1973 OPEC oil order is showing measurable '
            'stress -- UAE leaving OPEC+ effective May 1 2026 (first major departure '
            'since Qatar 2019, stated cause: GCC failure to defend UAE during Iran war), '
            'Iranian oil flowing to China outside OPEC quota framework, Russian oil '
            'flowing to India/China at G7 price-cap-violating prices via shadow fleet, '
            'Saudi-Iran rapprochement reducing Saudi-aligned-with-West reflexive '
            'positioning. WHAT IT MEANS: the Western assumption of OPEC discipline as '
            'a price-management mechanism (independent of Western policy) is eroding. '
            'When sanctioned states (Iran, Russia, Venezuela) sell oil at scale outside '
            'the OPEC framework, AND when major OPEC members (UAE, potentially Saudi) '
            'distance themselves from OPEC discipline, the result is a more '
            'fragmented energy market with reduced Western policy leverage. Compound '
            'risk: combined with financial_system_fragmentation, you get sanctioned-'
            'state oil settling in non-USD currency at non-OPEC pricing -- a parallel '
            'energy economy. Watch: OPEC+ quota compliance reports, UAE production '
            'announcements, Saudi-Iran joint statements, Russian/Iranian oil shipment '
            'data, India/China refinery sourcing decisions.'
        ),
        'facts': {
            'firing_today':       'UAE leaving OPEC+ effective 5/1/2026 (Mamdouh Salameh statement)',
            'measurement':        'OPEC+ discipline + sanctioned-state oil flows + non-USD oil settlement',
            'historical_analog':  '1970s OPEC formation in reverse -- post-OPEC fragmentation',
            'compound_signal':    'energy_bloc + financial_fragmentation = parallel energy economy',
            'key_data_sources':   'OPEC monthly reports, UAE/Saudi production data, shadow fleet OSINT',
        },
        'enrichment_text_template': (
            '\u26a0\ufe0f ENERGY BLOC CONSOLIDATION: {signals} OPEC-fragmentation/'
            'sanctioned-flow indicators at {alert} levels. UAE departure (5/1/2026), '
            'Iran-China non-OPEC oil flows, Russia-India shadow fleet pricing. '
            'STRUCTURAL READ: post-1973 OPEC discipline eroding; combined with financial '
            'fragmentation = parallel energy economy. Watch OPEC compliance, UAE/Saudi '
            'production, India/China refinery sourcing.'
        ),
        'notes': (
            'Energy-axis companion to financial regime signals. Trigger today: UAE '
            'leaving OPEC+ (4/28 strategic signal in memory). PHASE 2 NEEDS: '
            'iran_opec_realignment fingerprint in Iran tracker; uae_opec_departure '
            'fingerprint when UAE tracker exists. Saudi-Iran rapprochement signal '
            'should also feed this. PHASE 3 NEEDS: surfacing on Iran/Saudi/UAE pages, '
            'ME BLUF, GPI. Connects to memory-noted UAE OPEC departure 4/28/2026.'
        ),
    },


    # ───────────────────────────────────────────────────────────────
    # AFRICA / BELT-AND-ROAD / SANCTIONS CONVERGENCES (May 23 2026)
    # Phase 1A Africa launch + diamonds sanctions architecture.
    # These four convergences capture the structural pattern of
    # critical-minerals great-power competition: resource-leverage,
    # sanctions enforcement, and food-security cascades anchored in
    # African + Jordanian commodity producers.
    # ───────────────────────────────────────────────────────────────
    {
        'id':                      'cobalt_drc_active',
        'commodity':               'cobalt',
        'country':                 'drc',
        'trigger_signal_category': 'drc_conflict_kivu',
        'trigger_region':          'africa',                       # Theatre = Africa (when africa.html ships)
        'commodity_threshold':     'elevated',
        'regions':                 ['africa', 'asia', 'wha'],     # DRC = producer, China = consumer, US = strategic re-entry
        'priority':                15,                              # Highest -- structural EV-battery dependency
        'icon':                    '\U0001f50b',                   # 🔋
        'color':                   '#f59e0b',                       # amber — economic axis
        'headline_template':       'DRC cobalt supply convergence -- Kivu instability compounded by global cobalt {alert}',
        'watch_priority':          6,
        'watch_headline_template': 'DRC cobalt structural supply exposure -- standing watch (global cobalt {alert}, no fresh escalation this cycle)',
        'detail': (
            'DRC produces ~72% of global cobalt supply (essential for EV battery NMC '
            'cathode chemistry). CCP-linked entities control ~80% of Congolese cobalt '
            'mining (15 of 19 best deposits per public reporting); China refines ~73% '
            'of global cobalt regardless of mine origin. STRUCTURAL REPOSITIONING (2025-2026): '
            'US-DRC Strategic Partnership signed 2025; Orion Critical Mineral Consortium '
            'MOU with Glencore (Feb 2026) signals Western re-entry; Project Vault channels '
            'DRC minerals into US strategic stockpiles; June 2025 US-brokered DRC-Rwanda '
            'peace deal explicitly tied to mineral access. EASTERN CONGO CONFLICT: M23 + '
            'ADF + FDLR + Russia-linked PMC (Africa Corps) operations create real-time '
            'supply disruption risk + sanctions-evasion gold-flow architecture. Compound risk: '
            'any DRC instability (Kivu surge, Kinshasa political crisis, Lobito Corridor '
            'disruption) during global cobalt price pressure forces structural change to '
            'Chinese + Western battery supply chains. Watch: M23 territorial control, '
            'Lobito throughput, Glencore-Orion offtake terms, Kinshasa-Beijing renegotiation.'
        ),
        'facts': {
            'drc_cobalt_share':    '~72% of global mined cobalt',
            'china_refining':      '~73% of global cobalt refining',
            'china_drc_control':   '~80% of DRC cobalt mining via CCP-linked entities',
            'us_repositioning':    'US-DRC Strategic Partnership (2025) + Orion MOU (Feb 2026) + Project Vault',
            'lobito_corridor':     'DRC->Zambia->Angola rail bypasses Chinese-controlled infrastructure',
            'historical_analog':   'No clean analog -- this is the canonical critical-minerals great-power competition test case',
        },
        'enrichment_text_template': (
            '\u26a0\ufe0f COBALT-DRC CONVERGENCE: Global cobalt at {alert} '
            '({signals} signals) AND DRC instability elevated. DRC produces ~72% of global '
            'cobalt; CCP-linked entities control ~80% of mining. US-DRC Strategic Partnership '
            '(2025) + Orion MOU (Feb 2026) + Project Vault repositioning Western access. '
            'Compound risk: Kivu instability + global cobalt pressure stresses BOTH Chinese '
            'and Western EV battery supply chains. Watch M23 territorial control, Lobito '
            'throughput, Glencore-Orion offtake terms.'
        ),
        'notes': (
            'Africa Phase 1A convergence -- May 23 2026 build. Activates the placeholder '
            'cobalt_drc that has lived in this registry since v1.0. trigger_region=africa '
            'will need africa_regional_bluf.py to emit drc_conflict_kivu category once '
            'rhetoric_tracker_sudan.py and africa.html ship. Until then, can be triggered '
            'manually via /api/convergence/cobalt_drc_active or read by GPI directly.'
        ),
    },
    {
        'id':                      'diamonds_sanctions_regime',
        'commodity':               'diamonds',
        'country':                 'botswana',                      # Anchor = G7 cert node host
        'trigger_signal_category': 'g7_diamond_enforcement_stress',
        'trigger_region':          'africa',                        # Trigger region = Africa producers
        'commodity_threshold':     'elevated',
        'regions':                 ['africa', 'europe', 'asia', 'me'],  # Africa=producers, EU=Antwerp, Asia=India/HK, ME=UAE
        'priority':                15,                               # Specialized but architecturally important
        'icon':                    '\U0001f48e',                    # 💎
        'color':                   '#a855f7',                          # purple — regime axis (sanctions-enforcement)
        'headline_template':       'Diamond sanctions regime convergence -- G7 enforcement architecture under stress',
        'watch_priority':          6,
        'watch_headline_template': 'Diamond sanctions-regime structural exposure -- standing watch (G7 enforcement {alert}, no fresh stress this cycle)',
        'detail': (
            'STRUCTURAL READOUT: The G7 sanctions regime on Russian diamonds (effective '
            'Jan 1 2024 direct ban + March 1 2024 third-country ban) routes ALL '
            'compliance enforcement through two certification nodes: Antwerp (Belgium, '
            'operational since March 1 2024) and Botswana (under construction with G7 '
            'technical team since Nov 27 2024). When 2+ of the following fire '
            'simultaneously, the enforcement architecture is materially stressed: '
            '(1) Russian-origin seizures at Antwerp/EU customs spike, (2) Botswana cert '
            'node operational delays or political pressure, (3) Russian rough re-routing '
            'volume through UAE (DMCC) + India (Surat cutters) rises sharply, '
            '(4) De Beers ownership-event volatility (Anglo American $4.9B divestment + '
            'Botswana-Angola joint-acquisition talks), (5) lab-grown diamond market share '
            'displacement accelerates beyond 50% of US engagement-ring market. WHAT IT '
            'MEANS: diamonds are uniquely fungible + high-value-per-gram + opaque -- '
            'making them the canonical sanctions-evasion substrate for high-net-worth '
            'Russian flows. When the G7 architecture stresses, the broader sanctions '
            'regime credibility comes under pressure. Watch: Belgian Federal Police '
            'seizure announcements, DMCC monthly trade volumes, GJEPC Russian-rough '
            'boycott compliance, Botswana credit rating actions.'
        ),
        'facts': {
            'g7_ban_effective':    'Direct Russian ban Jan 1 2024; third-country ban Mar 1 2024',
            'cert_nodes':          'Antwerp (Belgium) operational; Botswana under construction',
            'russian_pre_ban':     'Alrosa was world #2-3 rough exporter at ~$3.8B/yr by value',
            'evasion_routes':      'UAE (DMCC) + India (Surat cutters) + Hong Kong mixed-origin polishing',
            'belgian_seizures':    'Belgian customs seized millions in suspected Russian-origin stones Feb 2024',
            'de_beers_event':      'Anglo American $4.9B divestment + Botswana-Angola joint-acquisition talks (May 2025)',
            'botswana_fiscal_exp': 'Diamonds = ~75% Botswana exports, ~30% GDP',
            'lab_grown_pressure':  '~50% of US engagement-ring market is now synthetic',
        },
        'enrichment_text_template': (
            '\u26a0\ufe0f DIAMOND SANCTIONS REGIME: {signals} G7-enforcement-stress '
            'indicators at {alert} levels across Antwerp + Botswana cert nodes, UAE/India '
            'evasion routes, De Beers ownership events. STRUCTURAL READ: G7 Russian-diamond '
            'ban enforcement architecture under stress; diamonds are canonical sanctions-'
            'evasion substrate for Russian flows. Watch Belgian seizure announcements, '
            'DMCC trade volumes, GJEPC Russian-rough boycott compliance, Botswana cert '
            'node readiness.'
        ),
        'notes': (
            'Africa Phase 1A convergence -- May 23 2026 build. Dedicated sanctions-regime '
            'hook for diamonds per Coco preference (Option B, deeper build). '
            'PHASE 2 NEEDS: g7_diamond_enforcement_stress fingerprint emitter -- likely '
            'lives in europe_regional_bluf.py (Antwerp/AWDC scanning) + africa_regional_bluf.py '
            '(Botswana cert-node tracking when shipped) + me_regional_bluf.py (UAE DMCC '
            'mediator scanning). PHASE 3 NEEDS: surfacing on rhetoric-russia.html + '
            'belgium country page (when shipped) + africa.html + GPI narrative. Companion '
            'to sanctions_evasion_cluster -- specialized rather than general; could merge '
            'later if Phase 2 build shows overlap.'
        ),
    },
    {
        'id':                      'belt_and_road_resource_leverage',
        'commodity':               None,                             # Meta-signal across cobalt/bauxite/potash/etc
        'country':                 'china',                          # Anchor = the resource-leverager
        'trigger_signal_category': 'china_resource_leverage_active',
        'trigger_region':          'asia',                           # Trigger from China-side rhetoric
        'commodity_threshold':     None,
        'regions':                 ['asia', 'africa', 'me'],         # China = leverager, Africa+ME = anchors
        'priority':                16,                               # Highest -- structural BRI architecture
        'icon':                    '\U0001f3ed',                     # 🏭
        'color':                   '#a855f7',                          # purple — regime axis
        'headline_template':       'Belt and Road resource-leverage convergence -- coordinated Chinese stakes in critical-commodity producers',
        'detail': (
            'STRUCTURAL READOUT: The Belt-and-Road Initiative includes a recurring '
            'resource-leverage architecture in which Chinese state capital acquires '
            'controlling or significant equity stakes in developing-country flagship '
            'resource companies, in exchange for infrastructure investment (rail, port, '
            'power). When 3+ of these anchor relationships fire simultaneously with '
            'visible rhetoric/policy stress, the pattern indicates either coordinated '
            'Chinese strategic positioning OR coordinated host-country renegotiation '
            'pressure. CANONICAL ANCHORS (current registry): (1) China-DRC cobalt -- '
            '~80% of Congolese mining via CCP-linked entities; (2) China-Guinea bauxite -- '
            'SMB Winning + Boké railway + Conakry port; (3) China-Jordan potash -- '
            'SDIC owns 28% of Arab Potash Company since 2017 ($500M); (4) China-Indonesia '
            'nickel -- Tsingshan + Huayou + GEM Co dominate Sulawesi HPAL parks; '
            '(5) China-Angola/Zambia/Mozambique infrastructure-for-resources packages. '
            'WHAT IT MEANS: when multiple anchor relationships simultaneously show stress '
            '(Western re-entry deals, host-country export quotas, leadership transitions, '
            'sovereign renegotiation rhetoric), the BRI resource architecture itself is '
            'under pressure -- not just any single commodity. Watch: Arab-Chinese '
            'Cooperation Forum outcomes (June 2026), DRC-Beijing renegotiation signals, '
            'Guinea SMB output disruptions, Indonesian nickel export-policy shifts, '
            'SDIC Jordan presence, Lobito Corridor throughput as Western counter-positioning.'
        ),
        'facts': {
            'anchor_pattern':       'Chinese state capital + flagship resource company stake + infrastructure investment',
            'current_anchors':      'DRC cobalt, Guinea bauxite, Jordan potash, Indonesia nickel, multiple Sub-Saharan infrastructure-for-resources',
            'sdic_jordan':          '28% of Arab Potash Co since 2017 ($500M)',
            'china_drc':            '~80% of DRC cobalt mining via CCP-linked entities',
            'china_guinea':         'SMB Winning + Boké-Conakry rail + Kamsar/Conakry ports',
            'china_indonesia':      'Tsingshan + Huayou + GEM Co Sulawesi HPAL parks',
            'western_counter':      'Lobito Corridor (US DFC + EU + G7 $2.5B 2023-2026)',
            'measurement':          '3+ anchor relationships under simultaneous renegotiation/replacement pressure',
        },
        'enrichment_text_template': (
            '\u26a0\ufe0f BELT-AND-ROAD RESOURCE LEVERAGE: {signals} indicators at '
            '{alert} levels across China-anchored resource relationships (DRC cobalt, '
            'Guinea bauxite, Jordan potash, Indonesia nickel). STRUCTURAL READ: BRI '
            'resource architecture under pressure; multiple host countries simultaneously '
            'renegotiating Chinese stakes or accepting Western counter-positioning '
            '(Lobito, Project Vault, Orion MOU). Watch Arab-Chinese Cooperation Forum '
            'outcomes, DRC-Beijing renegotiation, Indonesian nickel policy shifts.'
        ),
        'notes': (
            'Africa Phase 1A convergence -- May 23 2026 build. Meta-convergence linking '
            'multiple commodity-specific stories (cobalt_drc_active, bauxite_guinea '
            '[future], potash_jordan [future], nickel_indonesia [future]) into one '
            'structural pattern. Companion to financial_system_fragmentation -- BRI '
            'resource leverage is the COMMERCIAL/INFRASTRUCTURE axis of the same '
            'multi-axis structural-realignment story. PHASE 2 NEEDS: china_resource_leverage_active '
            'fingerprint emitter in china rhetoric tracker + per-country anchor '
            'fingerprints (drc_belt_and_road_active, guinea_belt_and_road_active, '
            'jordan_belt_and_road_active, indonesia_belt_and_road_active). PHASE 3 '
            'NEEDS: surfacing on GPI as Tier-1 narrative when 3+ anchor fingerprints '
            'fire simultaneously.'
        ),
    },
    {
        'id':                      'phosphate_food_security',
        'commodity':               'phosphate',
        'country':                 'morocco',                       # Anchor = OCP, world #1 phosphate
        'trigger_signal_category': 'phosphate_supply_stress',
        'trigger_region':          'africa',                        # Trigger from Morocco/OCP signal
        'commodity_threshold':     'elevated',
        'regions':                 ['africa', 'asia', 'me'],         # Africa=producers, Asia=India consumer, ME=Jordan+Saudi+Hormuz cascade
        'priority':                14,                               # High -- food-security cascade
        'icon':                    '\U0001fab5',                     # 🪵 placeholder for phosphate rock 🪨
        'color':                   '#f59e0b',                          # amber — economic axis
        'headline_template':       'Phosphate supply convergence -- Moroccan-OCP {alert} compounded by India import dependency + Hormuz sulfur cascade',
        'watch_priority':          6,
        'watch_headline_template': 'Phosphate food-security structural exposure -- standing watch (global phosphate {alert}, no fresh escalation this cycle)',
        'detail': (
            'Morocco/OCP controls ~70% of global proven phosphate reserves -- the most '
            'geographically concentrated fertilizer input on Earth. India is the world #1 '
            'phosphate consumer (~10-12 Mt/yr DAP/MAP) and ~90% reliant on imports -- '
            'single most concentrated fertilizer dependency on Earth. CASCADE LINK: '
            'phosphate processing into DAP/MAP fertilizers requires sulfuric acid, which '
            'flows downstream from the Hormuz Sulfur Cascade -- meaning any Hormuz '
            'disruption + China sulfur export ban directly elevates Indian + Brazilian + '
            'Egyptian DAP/MAP prices. WHAT IT MEANS: when (1) Moroccan OCP guidance '
            'tightens (export quotas, EU-Western Sahara legal challenges, OCP financial '
            'stress), (2) Indian phosphate tender stress (IPL/Coromandel/IFFCO failed '
            'tenders or extreme price-take), and (3) Hormuz sulfur cascade active -- '
            'global agricultural input prices spike, with downstream effects on Egyptian + '
            'Indian + Brazilian + Sub-Saharan-African food security. Compound risk: '
            'phosphate stress during active humanitarian crisis (Lebanon, Yemen, Sudan, '
            'eastern DRC) is materially worse. Watch: OCP quarterly results, India DAP '
            'tender outcomes (IPL/Coromandel), Hormuz sulfur cascade status (cascade_detector), '
            'Brazil DAP import volumes, Egyptian Mostakbal Misr fertilizer purchasing.'
        ),
        'facts': {
            'morocco_share':       '~70% of global proven phosphate reserves (OCP Group)',
            'india_dep':           'World #1 phosphate consumer, ~90% imported',
            'cascade_link':        'Phosphate -> DAP/MAP requires sulfuric acid (Hormuz cascade)',
            'historical_analog':   '2008 fertilizer crisis (DAP +400% YoY) catalyzed food riots in 30+ countries',
            'western_sahara':      'EU court rulings (2024) distinguish Bou Craa provenance from Morocco-proper',
            'food_security_chain': 'Morocco OCP -> India/Brazil/Egypt DAP -> grain yields -> food prices -> stability',
        },
        'enrichment_text_template': (
            '\u26a0\ufe0f PHOSPHATE-FOOD-SECURITY CONVERGENCE: Global phosphate at {alert} '
            '({signals} signals). Morocco/OCP controls ~70% of global reserves; India is '
            '~90% import-dependent at world #1 consumption levels. Hormuz sulfur cascade '
            'flows downstream into DAP/MAP prices. Compound risk: phosphate stress during '
            'active humanitarian crises (Lebanon, Yemen, Sudan) materially worsens food '
            'security. Watch OCP guidance, India DAP tenders, Hormuz sulfur cascade status.'
        ),
        'notes': (
            'Africa Phase 1A convergence -- May 23 2026 build. Fourth axis of food-security '
            'architecture alongside wheat_lebanon (existing). Phosphate is the agri-supply '
            'story that potash + sulfur + commodity tracker collectively expose but no '
            'single convergence has captured. PHASE 2 NEEDS: phosphate_supply_stress '
            'fingerprint emitter -- could live in cascade_detector.py as 4th cascade '
            'chain (hormuz_phosphate_cascade) OR as standalone fingerprint in morocco '
            'commodity exposure scanning. PHASE 3 NEEDS: surfacing on morocco country '
            'page (when shipped) + india-stability.html + GPI economic-axis narrative.'
        ),
    },

    # ───────────────────────────────────────────────────────────────
    # COMMODITY WEBS  (v1.4.0, Oct 29 2026)
    # ───────────────────────────────────────────────────────────────
    # A web reads BOTH directions around one commodity: what world events
    # move it (inbound) and what it moves (outbound). It is NOT fired by
    # Layer 2. commodity_web.py (ME backend, commodities) stamps the flag
    # and convergence_states -- including a LIVE headline and detail, which
    # the GPI (v3.15.0+) prefers over the templates below -- onto the
    # commodity's own economic signal, or an L3 carrier, in the
    # global_commodity BLUF. The templates are the fallback only.
    #
    # commodity is None on purpose: Layer 2's commodity gate must never
    # touch this entry (the web has its own gate). trigger_region is the
    # global_commodity pseudo-region, which no Layer 2 iterates.
    #
    # Freshness: the web is FRESH only when a link appeared in the last 72h
    # or its level rose; otherwise the GPI shows it as a closed standing
    # watch. Rachel, Oct 29: "it will need to default to a closed box unless
    # there is new info, so it doesn't trick the reader into thinking THIS
    # IS NEW BIG NEWS."
    {
        'id':                      'commodity_web_rice',
        'commodity':               None,
        'country':                 'global',
        'trigger_signal_category': 'commodity_web_rice',
        'trigger_signal_categories': ['commodity_rice', 'commodity_web_rice'],
        'trigger_region':          'global_commodity',
        'commodity_threshold':     None,
        'regions':                 ['global_commodity', 'asia', 'africa', 'me'],
        'axes':                    ['economic', 'humanitarian'],
        'priority':                13,
        'watch_priority':          6,
        'icon':                    '\U0001f35a',          # rice bowl
        'color':                   '#f59e0b',
        'headline_template':       'Rice web -- {alert}',
        'watch_headline_template': 'Rice web standing watch -- {alert}, nothing new this cycle',
        'detail': (
            "Rice's chokepoint is a policy, not a strait: India supplies roughly 40% of "
            'world rice trade and its export notifications set the world price. The web '
            'reads inbound pressure (India and substitute-exporter policy, harvest '
            'weather, war or disaster in an exporter confirmed by a rising price, the '
            'world price itself) against outbound response and stress in the exposed '
            'importers (Philippines, Indonesia, Nigeria, Iran, Saudi Arabia, Bangladesh, '
            'the West African broken-rice belt). Convergence = an inbound stress AND an '
            'importer lit at the same time. Not a forecast of shortage, price or unrest.'
        ),
        'facts': {
            'chokepoint':        'policy -- India ~40% of world rice trade',
            'precedents':        'Sep 2022 broken-rice ban; Jul 2023 non-basmati ban, eased in stages through 2024',
            'substitutes':       'Thailand, Vietnam, Pakistan -- gain share when India restricts',
            'unverified_nodes':  'bangladesh, senegal (Claude research, awaiting Rachel)',
        },
        'enrichment_text_template': '\U0001f35a RICE WEB at {alert} ({signals} live link(s)).',
        'notes': (
            'Stamped by commodity_web.py, not Layer 2. Adding a commodity = a profile '
            'in commodity_web.COMMODITY_WEBS + an entry like this one with id '
            'commodity_web_<commodity>. Deploy this registry byte-identical to every '
            'backend that carries it: the fingerprint changes and Layer 2 logs it.'
        ),
    },

    {
        'id':                      'commodity_web_soybeans',
        'commodity':               None,
        'country':                 'global',
        'trigger_signal_category': 'commodity_web_soybeans',
        'trigger_signal_categories': ['commodity_soybeans', 'commodity_web_soybeans'],
        'trigger_region':          'global_commodity',
        'commodity_threshold':     None,
        'regions':                 ['global_commodity', 'wha', 'asia'],
        'axes':                    ['economic', 'diplomatic'],
        'priority':                12,
        'watch_priority':          6,
        'icon':                    '\U0001fad8',          # beans
        'color':                   '#84cc16',
        'headline_template':       'Soybean web -- {alert}',
        'watch_headline_template': 'Soybean web standing watch -- {alert}, nothing new this cycle',
        'detail': (
            "Soy's chokepoint is a BUYER'S policy: China takes roughly 60% of world soybean "
            'trade, and whether it buys from the US or from Brazil and Argentina is a trade-war '
            'decision as much as a price one. The web reads inbound pressure (China buying '
            'policy, US tariffs and farm aid, Argentine export taxes, Americas harvest weather, '
            'the world price) against outbound response in the US farm belt, Brazil, Argentina, '
            'Paraguay and China itself. WHAT IT MEANS: where China buys soy is one of the '
            'clearest places the US-China contest reaches ordinary livelihoods -- US farm '
            'incomes, Argentine dollars and Chinese pork prices move with one buying decision. '
            'Not a forecast of prices, shortages or farm failures. Watch: China customs import '
            'data by origin, USDA export sales to China, Brazilian export premiums, Argentine '
            'retenciones decrees, Parana river levels at Rosario.'
        ),
        'facts': {
            'chokepoint':        "policy -- China ~60% of world soybean trade (buyer's choice)",
            'precedent':         '2018-19 tariff war shifted Chinese purchases decisively to Brazil; US farm aid followed',
            'beneficiaries':     'Brazil, Argentina, Paraguay -- gain share when China turns from US soy',
            'unverified_nodes':  'usa, paraguay, china (Claude research Nov 3 2026, awaiting Rachel)',
            'not_implied':       'Not a forecast of prices, shortages or farm failures; purchase shifts can reverse with a trade deal.',
        },
        'enrichment_text_template': '\U0001fad8 SOYBEAN WEB at {alert} ({signals} live link(s)).',
        'notes': 'Stamped by commodity_web.py v1.1.0 (Nov 3 2026), same pattern as commodity_web_rice.',
    },

    # ───────────────────────────────────────────────────────────────
    # FUTURE CONVERGENCES — uncomment / adapt as new ones get identified.
    # Examples sketched below show how broad the pattern can stretch.
    # ───────────────────────────────────────────────────────────────
    # {
    #     'id':                      'wheat_egypt',
    #     'commodity':               'wheat',
    #     'country':                 'egypt',
    #     'trigger_signal_category': 'humanitarian_egypt',     # would need to exist
    #     'trigger_region':          'me',                       # or 'africa' if Egypt routed there
    #     'commodity_threshold':     'high',                     # higher bar for Egypt (more reserves)
    #     'regions':                 ['me', 'europe'],
    #     'priority':                12,
    #     'icon':                    '\U0001f33e',
    #     'color':                   '#f59e0b',
    #     ...
    # },
    # {
    #     'id':                      'oil_iraq',
    #     'commodity':               'oil',
    #     'country':                 'iraq',
    #     'trigger_signal_category': 'iraq_pipeline_disruption',
    #     'trigger_region':          'me',
    #     'commodity_threshold':     'high',
    #     'regions':                 ['me'],
    #     ...
    # },
    # NOTE: cobalt_drc has been ACTIVATED above as cobalt_drc_active (May 23 2026).
    # See the Africa / Belt-and-Road / Sanctions Convergences block.

    # ───────────────────────────────────────────────────────────────
    # PALESTINIAN FINANCIAL ACCESS CLUSTER  (Oct 3 2026)
    # ───────────────────────────────────────────────────────────────
    # The cluster doctrine above says siblings are kept separate because the
    # same shock LANDS DIFFERENTLY. That is this lane's entire argument:
    # correspondent-banking failure is PLUMBING -- trade finance and
    # remittances freeze even if the PA is solvent -- while clearance
    # withholding is a POLITICAL ACT that hits payroll directly. Collapsing
    # them would produce one blurred reading that cannot tell a banking
    # crisis from a coercion decision.
    #
    # SCHEMA NOTE, stated rather than hidden: 'commodity' here is
    # 'financial_access', which is not a traded good. The registry's actual
    # logic is "a country depends on an externally controlled supply, and
    # that supply is under stress" -- and Palestinian dependence on
    # Israeli-controlled shekel clearing is a supply dependency in every
    # sense that matters. The field is used as intended even though the
    # word was chosen for wheat.
    #
    # The 'country' on each entry is where the failure LANDS, not where the
    # decision is taken. Clearance withholding is decided in Jerusalem and
    # lands on the PA; reconstruction conditionality is decided in the Board
    # of Peace and lands in Gaza.
    #
    # ALERT MAPPING: the lane states from rhetoric_tracker_israel
    # (quiet / narrative_only / mobilization_language / violence_linked) map
    # onto the registry's normal/elevated/high/surge ladder via
    # financial_access_alert() below, so the existing threshold machinery
    # works unchanged.
    {
        'id':                      'fin_access_correspondent_banking',
        'commodity':               'financial_access',
        'country':                 'palestinian_territories',
        'cluster':                 'palestinian_financial_access',
        'trigger_signal_category': 'financial_access_stress',
        'trigger_region':          'me',
        'commodity_threshold':     'high',   # mobilization language or above
        'regions':                 ['me'],
        'priority':                10,
        'icon':                    '\U0001f3e6',   # 🏦
        'color':                   '#f59e0b',
        'headline_template':       'Palestinian correspondent banking -- shekel clearing access under strain ({alert})',
        'watch_priority':          5,
        'watch_headline_template': 'Palestinian correspondent-banking exposure -- standing watch (no fresh escalation this cycle, {alert})',
        'detail': (
            'Palestinian banks reach the shekel clearing system only through '
            'Israeli correspondent banks, which operate under a periodically '
            'renewed indemnity waiver from the Israeli finance ministry. If the '
            'waiver lapses, shekel clearing stops: trade finance, remittances and '
            'salary transfers lose their rails even if the PA is fiscally solvent. '
            'That is a PLUMBING failure, structurally different from a political '
            'decision to withhold funds. Watch: waiver renewal dates, PMA '
            'statements, Israeli banking supervision guidance, US Treasury and '
            'OFAC posture. Compound risk: a clearing failure during a payroll '
            'crisis removes both the money and the means to move it.'
        ),
        'facts': {
            'mechanism':     'Israeli bank indemnity waiver; shekel clearing for Palestinian banks',
            'failure_mode':  'cash economy; trade finance and remittance rails freeze',
            'decided_by':    'Israeli finance ministry',
            'lands_on':      'West Bank and Gaza banking sector',
        },
        'enrichment_text_template': (
            '⚠️ PALESTINIAN CORRESPONDENT BANKING: financial-access '
            'signalling at {alert} ({signals} signals). Palestinian banks reach '
            'shekel clearing only via Israeli correspondent banks under a renewable '
            'indemnity waiver; a lapse freezes trade finance and remittances '
            'independently of PA solvency.'
        ),
        # Scoping note, step 5: the cluster carries completeness honestly.
        # None of these are sensed yet, and the entry says so rather than
        # letting a reader assume the mechanism is being measured.
        'data_completeness': {
            'verified_state_sensed': False,
            'would_settle_it': 'Israeli finance ministry waiver decisions; PMA statements',
            'note': ('Evidence-only. Reporting about this mechanism is sensed; the '
                     'state of the waiver is not.'),
        },
        'notes': 'Lane A of the Palestinian financial access scoping note (Sep 27 2026).',
    },
    {
        'id':                      'fin_access_clearance_revenue',
        'commodity':               'financial_access',
        'country':                 'palestinian_authority',
        'cluster':                 'palestinian_financial_access',
        'trigger_signal_category': 'financial_access_stress',
        'trigger_region':          'me',
        'commodity_threshold':     'high',
        'regions':                 ['me'],
        'priority':                11,
        'icon':                    '\U0001f4b8',   # 💸
        'color':                   '#f97316',
        'headline_template':       'PA clearance revenue -- transfer withheld or contested ({alert})',
        'watch_priority':          6,
        'watch_headline_template': 'PA clearance-revenue dependency -- standing watch ({alert}, no fresh escalation)',
        'detail': (
            'Under the Paris Protocol, Israel collects Palestinian customs and VAT '
            'and transfers the proceeds to the PA. Those transfers are the PA\'s '
            'largest single revenue line, which makes withholding a political '
            'instrument rather than an accident of plumbing. Withholding produces a '
            'payroll gap within weeks and service failure behind it. Watch: Israeli '
            'cabinet decisions, PA finance ministry monthly statements, World Bank '
            'AHLC reporting, donor bridge financing.'
        ),
        'facts': {
            'mechanism':    'Israel collects and transfers PA customs/VAT (Paris Protocol)',
            'failure_mode': 'withholding -> payroll gap -> service failure',
            'decided_by':   'Israeli cabinet',
            'lands_on':     'PA budget',
        },
        'enrichment_text_template': (
            '⚠️ PA CLEARANCE REVENUE: financial-access signalling at '
            '{alert} ({signals} signals). Israel collects PA customs and VAT under '
            'the Paris Protocol; withholding is a political instrument and produces '
            'a payroll gap within weeks.'
        ),
        'data_completeness': {
            'verified_state_sensed': False,
            'would_settle_it': 'PA finance ministry monthly statement; World Bank AHLC report',
            'note': 'Evidence-only. Transfer status and arrears are not sensed.',
        },
        'notes': 'Lane B of the Palestinian financial access scoping note.',
    },
    {
        'id':                      'fin_access_security_payroll',
        'commodity':               'financial_access',
        'country':                 'west_bank',
        'cluster':                 'palestinian_financial_access',
        'trigger_signal_category': 'financial_access_stress',
        'trigger_region':          'me',
        'commodity_threshold':     'high',
        'regions':                 ['me'],
        # Highest priority in the cluster. This is the lane where fiscal
        # stress converts into a policing vacuum, and the conversion is
        # invisible to headcount: a force nominally at strength whose members
        # work second jobs is a force delivering a fraction of its function.
        # Compare the LAF at $200-300/month -- intact on paper, present two
        # or three days a week in practice.
        'priority':                13,
        'icon':                    '\U0001f46e',   # 👮
        'color':                   '#dc2626',
        'headline_template':       'PA security-force payroll -- pay failure and policing-vacuum risk ({alert})',
        'watch_priority':          7,
        'watch_headline_template': 'PA security-force payroll dependency -- standing watch ({alert})',
        'detail': (
            'PA security-force salaries depend on the same revenue stream as the '
            'civil service, but fail differently. When police and security services '
            'go unpaid, the force does not shrink -- it thins: second jobs, reduced '
            'presence, selective enforcement. No roster or headcount reports that '
            'gap, which is why this lane is tracked separately from general PA '
            'payroll rather than averaged into it. Watch: PA interior ministry '
            'statements, donor security-assistance reporting, reporting on '
            'attendance and enforcement in Jenin, Tulkarm and Nablus. Compound '
            'risk: a policing vacuum co-occurring with Iran-aligned faction '
            'activation is the West Bank compound read.'
        ),
        'facts': {
            'mechanism':    'pay for PA security forces and police specifically',
            'failure_mode': 'second jobs, reduced presence, selective enforcement -> policing vacuum',
            'why_separate': 'the capability gap does not show up in headcount',
            'lands_on':     'West Bank policing',
        },
        'enrichment_text_template': (
            '⚠️ PA SECURITY-FORCE PAYROLL: financial-access signalling at '
            '{alert} ({signals} signals). Unpaid security services thin rather than '
            'shrink -- second jobs, reduced presence, selective enforcement -- a '
            'policing vacuum no headcount reports. Historically precedes a widening '
            'security gap; reported as co-occurrence, not as an outcome.'
        ),
        'data_completeness': {
            'verified_state_sensed': False,
            'would_settle_it': 'PA interior ministry; donor security-assistance reporting',
            'note': ('Evidence-only. Attendance and enforcement effects are '
                     'ANALYST-VERIFIED ONLY -- no automated source exists.'),
        },
        'notes': 'Lane C1 of the scoping note, separated from general PA payroll by decision.',
    },
    {
        'id':                      'fin_access_reconstruction',
        'commodity':               'financial_access',
        'country':                 'gaza',
        'cluster':                 'palestinian_financial_access',
        'trigger_signal_category': 'financial_access_stress',
        'trigger_region':          'me',
        'commodity_threshold':     'high',
        'regions':                 ['me'],
        'priority':                9,
        'icon':                    '\U0001f3d7',   # 🏗
        'color':                   '#f59e0b',
        'headline_template':       'Gaza reconstruction finance -- disbursement tied to conditionality ({alert})',
        'watch_priority':          5,
        'watch_headline_template': 'Gaza reconstruction-finance conditionality -- standing watch ({alert})',
        'detail': (
            'Board of Peace disbursement for Gaza reconstruction is coupled to '
            'conditionality, with the disarmament question the dominant variable. '
            'A deadlock stalls reconstruction without any single actor refusing it, '
            'which is why the read is about the coupling rather than about intent. '
            'Watch: Board of Peace statements, donor conference outcomes, '
            'Egypt and Qatar channel reporting.'
        ),
        'facts': {
            'mechanism':    'Board of Peace disbursement, conditionality, aid-payment rails',
            'failure_mode': 'conditionality deadlock -> reconstruction stall',
            'lands_on':     'Gaza reconstruction',
        },
        'enrichment_text_template': (
            '⚠️ GAZA RECONSTRUCTION FINANCE: financial-access signalling '
            'at {alert} ({signals} signals). Disbursement is coupled to '
            'conditionality with disarmament the dominant variable; deadlock stalls '
            'reconstruction without any actor refusing it.'
        ),
        # Rachel's call, Oct 3 2026: lane D launches evidence-only. Board of
        # Peace disbursement is not publicly sensed, and reporting zero
        # disbursement would assert a fact we have not got. Unknown and zero
        # are different claims.
        'data_completeness': {
            'verified_state_sensed': False,
            'would_settle_it': 'NOT SENSED -- no public Board of Peace disbursement feed exists',
            'note': ('Evidence-only BY DECISION, not by oversight. This lane reports '
                     'what is being SAID about reconstruction finance and asserts '
                     'nothing about what has been PAID.'),
        },
        'notes': 'Lane D of the scoping note. Evidence-only at launch by decision.',
    },
]


# ════════════════════════════════════════════════════════════════════
# HELPERS — used by both Layer 1 (GPI) and Layer 2 (ME BLUF)
# ════════════════════════════════════════════════════════════════════

# Threshold ordering — higher index = more severe alert
_ALERT_ORDER = ['normal', 'elevated', 'high', 'surge']


def alert_meets_threshold(actual_alert, threshold):
    """
    Return True if the actual commodity alert level is at or above the
    configured threshold for this convergence.

    Examples:
        alert_meets_threshold('surge', 'elevated')   -> True
        alert_meets_threshold('elevated', 'surge')   -> False
        alert_meets_threshold('normal', 'elevated')  -> False
    """
    try:
        return _ALERT_ORDER.index(actual_alert) >= _ALERT_ORDER.index(threshold)
    except ValueError:
        return False


# ── (Oct 3 2026) lane state -> registry alert ladder ─────────────────
# rhetoric_tracker_israel emits ORDERED STATES describing where language has
# reached; the registry speaks normal/elevated/high/surge. This is the only
# place the two vocabularies meet, deliberately -- a mapping that lived in
# three callers would drift in three directions.
#
# narrative_only maps to 'elevated', which is BELOW the firing threshold on
# every entry above: a lane being argued about is context, not a convergence.
# A convergence requires language that has actually turned operational.
_FIN_ACCESS_STATE_ALERT = {
    'quiet':                 'normal',
    'narrative_only':        'elevated',
    'mobilization_language': 'high',
    'violence_linked':       'surge',
}


def financial_access_alert(lane_state):
    """Map a financial-access lane state onto the registry alert ladder.

    An unrecognised state returns 'normal' rather than raising: a state this
    module does not know is not evidence of pressure, and guessing upward
    would manufacture a convergence out of a typo.
    """
    return _FIN_ACCESS_STATE_ALERT.get(str(lane_state or '').lower(), 'normal')


def cluster_completeness(cluster_id):
    """How much of a cluster's state is SENSED versus inferred from reporting.

    Returns None for clusters whose entries carry no data_completeness block
    (every pre-October entry), so this is purely additive and never reshapes
    an existing reading.

    WHY THIS EXISTS: in a payload, a convergence firing entirely on press
    coverage looks identical to one backed by verified state. The GPI and the
    reader are both entitled to know which one they are looking at.
    """
    members = find_cluster(cluster_id)
    if not members:
        return None
    # Only entries whose data_completeness is a STRUCTURED block count. Some
    # pre-October entries carry data_completeness as a free-text string, and
    # this helper is meant to be purely additive -- it must read those as
    # "not declared" rather than crash on them. Found by the self-test below,
    # which is why the self-test exists.
    declared = [e for e in members
                if isinstance(e.get('data_completeness'), dict)]
    if not declared:
        return None
    sensed = [e for e in declared
              if e['data_completeness'].get('verified_state_sensed')]
    n, total = len(sensed), len(declared)
    return {
        'cluster':        cluster_id,
        'nodes_declared': total,
        'nodes_sensed':   n,
        'pct_sensed':     int(round(100.0 * n / total)) if total else 0,
        'unsensed': [
            {'id': e['id'],
             'would_settle_it': e['data_completeness'].get('would_settle_it'),
             'note': e['data_completeness'].get('note')}
            for e in declared
            if not e['data_completeness'].get('verified_state_sensed')
        ],
        'note': (
            ('All %d node(s) in this cluster are EVIDENCE-ONLY: the mechanisms are '
             'sensed through reporting, not through state sources. A convergence '
             'here means the subject is being discussed and acted on in the press, '
             'not that the underlying state has been verified.' % total)
            if n == 0 else
            ('%d of %d node(s) carry verified state; the rest are evidence-only.'
             % (n, total))
        ),
    }


def find_convergence_by_country_commodity(country, commodity):
    """
    Layer 2 helper: when ME BLUF builds a country signal (e.g. lebanon humanitarian),
    look up whether any registered convergence applies to this country+commodity pair.

    Returns the registry dict if found, None otherwise.
    """
    for entry in CONVERGENCE_REGISTRY:
        if entry['country'] == country and entry['commodity'] == commodity:
            return entry
    return None


def find_convergences_for_country(country):
    """
    Layer 2 helper: list ALL convergences registered for a country.
    A country may have multiple convergence entries (e.g. wheat AND oil).

    v1.2.0 (Oct 5 2026) -- an entry may also declare `match_countries`, a list
    of additional ids it answers to. This exists because a convergence's
    ANALYTIC scope and a reporting feed's COUNTRY ID are not the same thing:
    the humanitarian convergence detector files Palestinian reporting under
    'pse' (ISO3 for the State of Palestine, which covers Gaza AND the West
    Bank), while wheat_gaza is scoped to Gaza. Strict equality meant a live
    Palestinian food-security signal could never reach its own registry entry.

    `country` remains the entry's PRIMARY id -- display, cluster naming and
    the dominant lane. match_countries only widens what can trigger it.

    Returns a list of registry dicts (possibly empty).
    """
    if not country:
        return []
    return [e for e in CONVERGENCE_REGISTRY
            if e['country'] == country
            or country in (e.get('match_countries') or [])]


def find_convergence_by_trigger(category, region):
    """
    Layer 1 helper: GPI sees a signal flowing from a regional BLUF and asks
    'is this signal a convergence trigger for any registered convergence?'

    Returns the registry dict if found, None otherwise.
    """
    for entry in CONVERGENCE_REGISTRY:
        if (entry['trigger_signal_category'] == category
            and entry['trigger_region'] == region):
            return entry
    return None


def format_headline(entry, alert_level, fresh=True):
    """Format the headline for a convergence.

    When `fresh` is False and the entry defines a `watch_headline_template`, use the
    standing-watch phrasing instead of the topline phrasing. Falls back to the topline
    template if no watch template is defined (backward compatible).
    """
    template = entry['headline_template']
    if not fresh and entry.get('watch_headline_template'):
        template = entry['watch_headline_template']
    return template.format(alert=alert_level.upper())


def convergence_priority(entry, fresh=True):
    """Topline `priority` when fresh; `watch_priority` (if defined) when stale."""
    if fresh:
        return entry['priority']
    return entry.get('watch_priority', entry['priority'])


def format_enrichment_text(entry, alert_level, signal_count):
    """Format the Layer 2 enrichment text template."""
    return entry['enrichment_text_template'].format(
        alert=alert_level.upper(),
        signals=signal_count,
    )


# ════════════════════════════════════════════════════════════════════
# CLUSTERS (Sep 20 2026)
# ════════════════════════════════════════════════════════════════════
# A cluster groups sibling convergences that share a commodity and a
# region but differ in how the shock LANDS. It gives the GPI a way to say
# "three of four Levant wheat nodes are firing" instead of naming the same
# single country every cycle -- which is what it has done since May,
# because wheat_lebanon is one of the only entries whose trigger was ever
# actually wired.
#
# Entries without a 'cluster' key simply do not participate.

# v1.2.0 (Oct 6 2026) -- CLUSTERS CARRY THE BUTTERFLY.
#
# Until now a cluster was a display string and nothing more, so cluster_status()
# could say "2 of 4 nodes firing" and could NOT say what 2 of 4 leads to. That
# second clause is the whole point of a cluster: four Levant wheat nodes do not
# produce four butterflies, they produce one compounding regional one.
#
# A cluster may now be either a plain string (legacy, still valid -- every
# consumer below normalises) or a dict with these keys:
#
#   label            display name. Required.
#   shared_mechanism the physical path the shock travels. ONE sentence.
#   why_together     what makes these nodes one story rather than N stories.
#   compounding      what N nodes means that 1 node does not. The actual
#                    analytic claim, and the one that must not overreach.
#   transmission     per-node: how the SAME shock lands differently here.
#                    Keyed by entry id. This is the richest field, because the
#                    Levant nodes fail through genuinely different mechanisms.
#   butterfly        downstream exposure, the exposure-surface shape one
#                    altitude up. Roles and observables, never tickers.
#   not_implied      explicit non-claims. The doctrine guard.
#   as_of            date-stamped, so staleness is visible rather than assumed.
#
# EVERY field except `label` is optional and absent means absent -- cluster_status
# omits what is not written rather than emitting an empty string, so a half-filled
# cluster reads as half-filled instead of as a thin finding.

CLUSTER_LABELS = {
    # v1.3.0 (Oct 6 2026) -- CENTRAL ASIA CONTAINMENT
    'central_asia_containment': {
        'label': 'Central Asian containment of Russia',
        'as_of': '2026-10-06',
        'shared_mechanism': (
            'Four states that share a land border with the Russian Federation '
            'acting on the same source event in the same week. The mechanism is '
            'not a supply corridor, it is PROXIMITY plus an open border regime: '
            'Kazakhstan alone shares roughly 7,600 km with Russia, and labour, '
            'rail and road movement across these frontiers is continuous in '
            'normal conditions. A containment decision here is a decision to '
            'interrupt that.'),
        'why_together': (
            'These states are not coordinating; they are each reacting to the '
            'same upstream event. That is exactly why reading them one country '
            'at a time understates it. One neighbour tightening a border is a '
            'national precaution. Three or four doing it in the same week is a '
            'regional judgement about information coming out of Moscow -- made '
            'by governments that pay a real economic price for being wrong, and '
            'that have every incentive NOT to antagonise Russia.'),
        'compounding': (
            'Simultaneity removes the alternatives. Central Asian trade and '
            'labour movement reroutes around a single closed frontier; it cannot '
            'reroute around all of them at once. Multiple closures convert a '
            'health precaution into a transit and remittance shock, and the '
            'remittance channel is the larger of the two for the smaller '
            'economies.'),
        'transmission': {
            'ca_containment_kazakhstan': (
                'ROUTE SELF-EXPOSURE -- the sharpest node. Roughly four-fifths '
                'of Kazakh crude exports transit Russian territory via CPC to '
                'Novorossiysk, and Kazakh uranium (~40% of world supply) '
                'transits Russia as well. A containment measure at the Russian '
                'frontier puts Kazakhstan\'s own export routes behind the door '
                'it just closed.'),
            'ca_containment_uzbekistan': (
                'LABOUR REMITTANCES -- the binding constraint is household '
                'income, not trade. NO TRACKER YET: this node cannot fire.'),
            'ca_containment_kyrgyzstan': (
                'LABOUR REMITTANCES, highest exposure of the four as a share of '
                'the economy. NO TRACKER YET: this node cannot fire.'),
            'ca_containment_mongolia': (
                'FUEL AND TRANSIT DEPENDENCE plus the plague-endemic steppe it '
                'shares with Buryatia and Irkutsk -- the only node where the '
                'health risk and the economic exposure sit in the same terrain. '
                'NO TRACKER YET: this node cannot fire.'),
        },
        'butterfly': [
            {
                'effect': 'Remittance interruption before trade interruption',
                'how': ('Labour movement stops the day a border tightens; cargo '
                        'has inventory and alternate routing. So household '
                        'income in the smaller economies moves first, and the '
                        'trade numbers move weeks later.'),
                'observables': ['Halyk Bank / regional bank equity',
                                'USD/KZT and regional FX',
                                'migrant-return reporting at rail terminals'],
            },
            {
                'effect': 'A closure that chokes the closer',
                'how': ('Kazakhstan\'s crude and uranium both leave through '
                        'Russia. Tightening the Russian frontier for health '
                        'reasons and depending on Russian transit for export '
                        'revenue are the same border.'),
                'observables': ['Kazatomprom (KAP.IL)', 'CPC terminal status',
                                'Brent with CPC route share'],
            },
        ],
        'not_implied': (
            'Border tightening is NOT evidence that the outbreak is larger than '
            'reported. Precautionary closure on thin information is the normal, '
            'correct behaviour of a neighbouring state and says more about the '
            'cost asymmetry it faces than about the epidemiology. What the '
            'cluster measures is BREADTH of state action, not disease severity.'),
    },

    'levant_wheat': {
        'label': 'Levant wheat / food security',
        'as_of': '2026-10-06',
        'shared_mechanism': (
            'Black Sea export corridor (Ukraine + Russia, ~80-90% of Levant wheat) '
            'into Eastern Mediterranean import dependence. One upstream corridor, '
            'four downstream states with no domestic buffer.'
        ),
        'why_together': (
            'These four do not share a border problem, they share a SUPPLIER. A '
            'Black Sea disruption reaches all four through the same corridor in the '
            'same shipping cycle, which is why reading them one country at a time '
            'understates the exposure.'
        ),
        'compounding': (
            'Simultaneous stress removes the regional release valves: these states '
            'historically cover shortfalls partly from each other and from the same '
            'tender market. Four nodes under pressure at once means no intra-regional '
            'substitution and competing bids into one supply.'
        ),
        # THE KEY INSIGHT: same shock, four different failure modes. Lifted from
        # the per-entry detail fields, which already carried this and had nowhere
        # to say it collectively.
        'transmission': {
            'wheat_lebanon': 'RESERVE DEPTH -- ~1 month of national reserves since the '
                             '2020 Beirut port silos were destroyed and never rebuilt.',
            'wheat_gaza':    'CROSSING THROUGHPUT -- aid-delivered supply, no sovereign '
                             'imports; the binding constraint is trucks through Kerem '
                             'Shalom, not price. West Bank is a second lane: ACCESS and '
                             'PURCHASING POWER, not delivery.',
            'wheat_egypt':   'SUBSIDY BUDGET -- the failure mode is fiscal before it is '
                             'hunger. A wheat shock arrives as an FX and subsidy-cost '
                             'problem and becomes a bread problem only downstream.',
            'wheat_syria':   'PRODUCTION COLLAPSE -- a former Levantine breadbasket now '
                             'import-exposed, with transition-era institutions doing the '
                             'procurement.',
        },
        'butterfly': [
            {'effect': 'Bread-price pass-through on different clocks',
             'how':    'Egypt absorbs into the budget first and the street later; Lebanon '
                       'has no buffer to absorb into, so retail moves with the corridor.',
             'observables': ['Lebanese Pound bread-price index',
                             'Egyptian subsidy outlay and FX reserve prints',
                             'GASC tender results and award prices']},
            {'effect': 'Humanitarian appeal competition',
             'how':    'Four simultaneous appeals draw on one donor pool; the thinnest-funded '
                       'appeal degrades fastest regardless of need ranking.',
             'observables': ['OCHA Flash Appeal funding percentages',
                             'WFP pipeline-break announcements', 'IPC classifications']},
            {'effect': 'Freight and insurance repricing on the Black Sea leg',
             'how':    'Corridor risk is priced once and charged to every importer on it, '
                       'so a shock that never reaches a given port still raises its landed cost.',
             'observables': ['Black Sea war-risk premium', 'grain corridor transit counts',
                             'Russian wheat export tax and quota announcements'],
             'exposed_roles': ['marine cargo underwriters', 'grain trading desks',
                               'state procurement agencies', 'humanitarian logistics operators']},
        ],
        'not_implied': [
            'This is NOT a forecast of famine, shortage, or price level in any of the four.',
            'Simultaneous exposure is not evidence of a coordinated cause -- these nodes '
            'share a supplier, not an actor.',
            'The corridor being stressed does not mean any specific shipment failed.',
            'Node count is a measure of BREADTH, not of severity: four nodes at low '
            'pressure is not worse than one node in crisis.',
        ],
    },
    'palestinian_financial_access': {
        'label': 'Palestinian financial access',
        'as_of': '2026-10-06',
        'shared_mechanism': (
            'Correspondent-banking and clearance-revenue dependence: the channels that '
            'move money INTO and WITHIN the Palestinian economy are held by parties '
            'outside it.'
        ),
        'why_together': (
            'Each node is a separate chokepoint on the same payment system. Losing any '
            'one re-routes pressure onto the others rather than isolating the loss.'
        ),
        # Left for Rachel: compounding / transmission / butterfly / not_implied.
        # Deliberately absent rather than guessed -- cluster_status omits what is
        # not written, so this renders as a thinner cluster, which it is.
    },
}


# ════════════════════════════════════════════════════════════════════
# DEPLOYMENT IDENTITY  (v1.2.0 -- Oct 6 2026)
# ════════════════════════════════════════════════════════════════════
# This file is about to exist on more than one backend. It has never carried a
# version marker, so two copies that disagree were indistinguishable from two
# copies that agree -- and a backend running a stale registry would have looked
# exactly like one running the current registry with nothing firing.
#
# REGISTRY_VERSION is hand-set. The fingerprint is COMPUTED from the entry ids,
# so it cannot be forgotten on an edit the way a hand-bumped version can: add,
# remove or rename an entry and it changes by itself. Layer 2 logs both, so a
# fork shows up in the Render log on the first scan after it happens rather
# than being discovered months later by someone grepping two clones.
# v1.6.0 (Dec 27 2026): four chains that no tracker can ever fire are taken out of
# the list every reader walks. Their text stays above as the record of the idea.
# The reason for each is in fingerprint_links.RETIRED.
try:
    from fingerprint_links import RETIRED as _RETIRED
except ImportError:
    _RETIRED = {}
CONVERGENCE_REGISTRY = [e for e in CONVERGENCE_REGISTRY if e['id'] not in _RETIRED]

REGISTRY_VERSION = '1.6.0'      # Dec 27 2026 -- four retired | 1.5.0 Nov 3 2026 -- commodity_web_soybeans | 1.4.0 Oct 29 2026 -- commodity_web_rice
REGISTRY_AS_OF = '2026-12-27'


def registry_fingerprint():
    """Short hash of the entry id set. Changes when the roster changes."""
    import hashlib
    ids = '|'.join(sorted(e.get('id', '?') for e in CONVERGENCE_REGISTRY))
    return hashlib.sha256(ids.encode('utf-8')).hexdigest()[:12]


def registry_identity():
    """Everything needed to tell two deployed copies apart."""
    return {
        'version': REGISTRY_VERSION,
        'as_of': REGISTRY_AS_OF,
        'entries': len(CONVERGENCE_REGISTRY),
        'fingerprint': registry_fingerprint(),
    }


def cluster_meta(cluster_id):
    """Normalise a CLUSTER_LABELS entry to a dict, whichever shape it was written in.

    A legacy string becomes {'label': <string>}. An unknown cluster becomes a
    de-slugged label and nothing else. Never raises, never invents fields.
    """
    raw = CLUSTER_LABELS.get(cluster_id)
    if isinstance(raw, dict):
        meta = dict(raw)
        meta.setdefault('label', cluster_id.replace('_', ' '))
        return meta
    if isinstance(raw, str) and raw:
        return {'label': raw}
    return {'label': cluster_id.replace('_', ' ')}


def find_cluster(cluster_id):
    """All registry entries belonging to a cluster (empty list if none)."""
    return [e for e in CONVERGENCE_REGISTRY if e.get('cluster') == cluster_id]


def all_clusters():
    """Every cluster id present in the registry."""
    return sorted({e['cluster'] for e in CONVERGENCE_REGISTRY if e.get('cluster')})


def cluster_status(cluster_id, active_ids):
    """How much of a cluster is currently firing.

    active_ids is whatever the caller considers active this cycle (the GPI
    passes the ids of convergences whose triggers fired). Returns counts,
    member lists and a ready-made headline.

    ABSENCE-HONEST: reports the members that are NOT firing as well, so a
    thin reading is visibly thin rather than silently partial.
    """
    members = find_cluster(cluster_id)
    if not members:
        return None
    active = set(active_ids or [])
    lit = [e for e in members if e['id'] in active]
    dark = [e for e in members if e['id'] not in active]
    total = len(members)
    n = len(lit)

    meta = cluster_meta(cluster_id)
    label = meta['label']
    countries = [e['country'].replace('_', ' ').title() for e in lit]

    if n == 0:
        headline = f'{label}: no nodes firing this cycle.'
    elif n == 1:
        headline = (f'{label}: {countries[0]} only -- single-node reading, '
                    f'not yet a regional pattern.')
    elif n >= total:
        headline = (f'{label}: ALL {total} nodes firing ({", ".join(countries)}) '
                    f'-- region-wide, not country-specific.')
    else:
        headline = (f'{label}: {n} of {total} nodes firing '
                    f'({", ".join(countries)}) -- broader than one country.')

    # v1.2.0 -- the ANALYTIC half. "2 of 4 firing" says breadth; these say what
    # breadth means. Every field is omitted when the cluster does not define it,
    # so a half-written cluster renders as half-written rather than as thin
    # analysis dressed up in empty strings.
    out = {
        'cluster':      cluster_id,
        'label':        label,
        'total':        total,
        'active_count': n,
        'active':       [e['id'] for e in lit],
        'inactive':     [e['id'] for e in dark],
        'countries':    countries,
        'max_priority': max([e['priority'] for e in lit], default=0),
        'headline':     headline,
        'is_regional':  n >= 2,
        # Absence-honest: name the dark nodes, do not merely count them. A reader
        # who cannot see WHICH node is unlit cannot tell a quiet node from an
        # unbuilt one.
        'inactive_countries': [e['country'].replace('_', ' ').title() for e in dark],
    }

    for key in ('shared_mechanism', 'why_together', 'as_of'):
        if meta.get(key):
            out[key] = meta[key]

    # `compounding` is the claim that N nodes means something 1 node does not.
    # It is therefore only true when N >= 2, and publishing it on a single-node
    # reading would be exactly the overclaim this cluster layer exists to prevent.
    if n >= 2 and meta.get('compounding'):
        out['compounding'] = meta['compounding']

    # Per-node transmission for the nodes ACTUALLY LIT. Same shock, different
    # failure mode per country -- which is the most useful thing a cluster can
    # say and the thing a per-entry card structurally cannot.
    trans = meta.get('transmission') or {}
    if trans:
        out['transmission'] = [
            {'id': e['id'],
             'country': e['country'].replace('_', ' ').title(),
             'how': trans[e['id']]}
            for e in lit if e['id'] in trans
        ]
        missing = [e['id'] for e in lit if e['id'] not in trans]
        if missing:
            out['transmission_unwritten'] = missing

    if meta.get('butterfly'):
        out['butterfly'] = meta['butterfly']
    if meta.get('not_implied'):
        out['not_implied'] = meta['not_implied']

    return out

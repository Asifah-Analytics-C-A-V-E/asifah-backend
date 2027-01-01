"""
spoke_wheel_reader.py
Asifah Analytics -- SHARED MODULE (deploy byte-identical to ALL backends)
v1.11.0 -- Dec 24, 2026  (v1.10.0 Dec 24 2026; v1.9.0 Dec 23 2026; v1.8.0 Dec 21 2026; v1.7.0 Dec 5 2026; v1.6.0 Nov 11 2026; v1.5.1 Nov 4 2026; v1.5.0 Oct 11 2026; v1.4.0 Oct 5 2026; v1.0.6 Jul 25 2026)

v1.11.0: NORTH KOREA GETS A REAL WHEEL. Its lines are now written by the DPRK
tracker (hub_spokes.py), so China is an economic lifeline on that rim and not
a hub-to-hub 'patron', and Syria comes off: that tie ended with the Assad
government. India and Afghanistan join Russia's rim.

v1.10.0: THE US WHEEL SAYS WHAT KIND OF TIE IS LIT. A US arms sale and a US
air strike used to draw the same line. us_spokes.py now writes, and this
reader passes on:
  lean        pressure | support | talks | pullback | migration | mixed
  plain       one plain sentence for the general reader
  signal_url  the link behind the quoted headline
The registry gains the Middle East, Africa, Europe and Asia countries that
have a tracker, and the Baltics become three lines (Lithuania, Latvia,
Estonia). Venezuela moves from adversary to transition_sponsor: Washington
has backed the interim government since January 2026.

v1.7.0: NON-STATE HUBS. A hub no longer has to be a state. Three join:
  'isis'      -- the Islamic State's provinces (Mozambique, the DRC, Somalia,
                 the Sahel, Syria/Iraq remnants, Afghanistan)
  'aq'        -- al-Qaeda's affiliates (al-Shabaab in Somalia, JNIM in the
                 Sahel, AQAP in Yemen)
  'hizballah' -- a SUB-HUB of Iran: a spoke on the Iran wheel (like the
                 Houthis and Kataib Hizballah) that runs its own rim (Lebanon,
                 the Tri-Border Area, Venezuela; West Africa when built).
Four rules come with them:
  1. A non-state hub reads ONLY an explicit hub-specific signal (a
     spoke:{hub}:{country} key or a {hub}_spoke block). A country's theatre
     level never stands in for a group's level -- Somalia's L4 is mostly
     al-Shabaab, and must never light the Islamic State's Somalia spoke.
  2. Hub-to-hub links (peer, patron, rival, sub_hub) are never rim: they do
     not count toward lit_count, breadth or contested spokes.
  3. A sub-hub is drawn on its parent's wheel as a link (summary of its own
     wheel, read in the same panel call -- no extra Redis reads) and is
     never counted twice: in contested spokes a child and its parent on the
     same country collapse into the parent.
  4. RIVALS: when two hubs that classify each other 'rival' are lit on the
     same country, the contest is flagged (IS vs al-Qaeda in Somalia and
     the Sahel). The rivalry is itself a signal.

v1.6.0: DIPLOMATIC TRACK. A spoke may declare track='diplomatic' (Oman on the
Iran wheel when the Muscat channel is what is lit). It stays state='lit' so
older pages keep rendering it, but it is a back channel being USED, not
pressure: it is counted in channel_count, NOT lit_count, and never feeds
convergence, breadth or the 'N spokes lit' headline. The graph draws it in
the GPI's Diplomatic blue.

v1.5.1: registry only -- Cuba and Peru join the China wheel, Cuba and
Venezuela join the Iran wheel (their trackers now write spoke:{hub}:{country}).
No logic change.

One reader for the whole spoke-and-wheel architecture. Give it a hub and it
returns that hub's rim; give it a country list and it returns what those
countries are feeding outward.

────────────────────────────────────────────────────────────────────────────
WHY THIS LIVES ON EVERY BACKEND (and is NOT proxied to one)
────────────────────────────────────────────────────────────────────────────
The proxy pattern (commodity_proxy_africa, etc.) exists because a DATA
PRODUCER lives on one backend. Here there is no producer to proxy to -- the
producer is shared Upstash Redis, and every backend already holds the
credentials. A proxied reader would mean Europe makes an HTTP call to ME so
that ME can read a key Europe could read directly: a network hop, a timeout
risk on every BLUF build, and a single point of failure where ME going down
darkens every region's wheel panel.

So this follows the gdelt_gateway.py precedent: ONE file, byte-identical,
deployed everywhere. Proxy-don't-clone governs DATA. This is LIBRARY CODE.

────────────────────────────────────────────────────────────────────────────
THE THREE CONVENTIONS (this module's core job)
────────────────────────────────────────────────────────────────────────────
Spoke data accumulated under three different naming schemes as the
architecture grew. The fragmentation is why cross-hub reads kept coming back
empty -- the Azerbaijan `present:false` mystery, and Somalia's Turkey read
that was dead from the day it was written. Both were connected pipes
returning nothing, with nothing anywhere saying so.

  1. spoke:{hub}:{country}              -- hub-first, explicit, richest.
                                          Turkey + China wheels.
                                          (azerbaijan, armenia, greece,
                                           cyprus, kazakhstan)
  2. crosstheater:{country}:fingerprint -- canonical, hub-AGNOSTIC.
                                          What the Russia wheel reads.
                                          (ukraine, belarus, hungary, poland,
                                           greenland, kazakhstan, armenia,
                                           azerbaijan, sudan, somalia...)
  3. rhetoric:crosstheater:fingerprints -- collective dict, one slice per
     + fingerprint:{hub}:{key}            entity. What TURKEY writes as a hub.

This module reads all three and returns ONE shape. New conventions can be
added in _resolve_spoke() without touching any caller.

────────────────────────────────────────────────────────────────────────────
DISCOVERY-FIRST (the flexibility requirement)
────────────────────────────────────────────────────────────────────────────
Spokes are DISCOVERED by Redis SCAN, not declared in a hardcoded roster:

    SCAN MATCH 'spoke:*'                    -> hub AND country parsed from key
    SCAN MATCH 'crosstheater:*:fingerprint' -> country parsed; hub affinity
                                               inferred from payload shape

A new tracker that writes `spoke:china:mali` appears in the China wheel on
the next scan with ZERO code change here -- and so does the China wheel
itself, if it did not previously exist. The optional HUB_REGISTRY below only
supplies display names and polarity for spokes already found; it never gates
discovery. Adding Wagner spokes across the Sahel requires no edit to this file.

────────────────────────────────────────────────────────────────────────────
THREE STATES (absence-honesty)
────────────────────────────────────────────────────────────────────────────
  lit           -- fresh data at/above threshold. The spoke is active.
  dark          -- fresh data below threshold. The spoke is QUIET.
  not_reporting -- no key, or data older than the freshness gate. The spoke
                   is SILENT, which is a different fact entirely.

Conflating "quiet" with "silent" reads a plumbing gap as calm. That failure
mode has cost this platform real analytical accuracy three separate times
(the 0-article L0, the false russia_plug convergence note, the dead Turkey
read). A panel that renders NOT REPORTING turns the emission gap into
something visible -- the panel doubles as the build to-do list.

PUBLIC API:
    read_wheel(hub, ...)              -> one hub's rim (INBOUND)
    read_emanating(countries, ...)    -> local countries feeding foreign hubs
    discover_hubs(...)                -> every hub with at least one spoke
    build_convergence_panel(...)      -> the full panel dict for a BLUF payload

COPYRIGHT (c) 2025-2026 Asifah Analytics. All rights reserved.
"""

import os
import re
import time
import json
import functools
import threading
import requests
from datetime import datetime, timezone

__version__ = '1.17.1'   # Jan 1 2027: Nicaragua joins the China wheel. Before: Dec 31 2026: Ethiopia joins the US, China, Russia and Turkey wheels. 1.16.0 Dec 27 2026 (b): Kuwait joins the Iran and US wheels, and one cross-border event can light every line that it touches (EVENT_LINES_KEY). 1.15.0 Dec 27 2026: South Africa joins the US, China, Russia and Israel wheels. 1.13.1 Dec 26 2026 (c): Brazil joins the China wheel. 1.13.0 Dec 26 2026 (b): Colombia joins the US, China and Israel wheels, and its armed groups are a small hub. 1.12.0 Dec 26 2026: three small hubs for Haiti (El Salvador, the Dominican Republic, Haiti's gangs); El Salvador joins the US wheel. 1.9.0 Dec 23 2026: readability -- a borrowed headline must name the hub AND the country; a spoke whose own tracker found no evidence is drawn quiet, not lit; text is cut at a word with an ellipsis. 1.8.0 Dec 21 2026 (b): panel text -- blank and design-note signals filled from each country's latest scan (top headline + outlet for the matching actor); relationship_note; plain headlines; converged = 2+ rim spokes (peers excluded); Ghana, Cote d'Ivoire, Benin, Togo mapped to Africa; display names. 1.7.3 Dec 21 2026: Bolivia and Honduras join the China, Russia and US wheels (labels only; spokes written by rhetoric_tracker_bolivia / rhetoric_tracker_honduras). China: Bolivia 'resource_client' (lithium contracts), Honduras 'recognition_watch' (switched to Beijing Mar 2023; Taiwan question reopened). Russia: Bolivia 'resource_client' (Uranium One lithium contract, diesel), Honduras 'reported_interest' (diplomatic only, no mining stake found). US: both 'hemispheric_partner'. 1.7.2 Dec 6 2026 (b): China wheel gains Panama as 'ruptured' (left the Belt and Road Feb 2025; Hutchison ports annulled Jan 2026) -- spoke written by rhetoric_tracker_panama. 1.7.1 Dec 6 2026: Israel wheel gains Argentina and Paraguay (aligned_partner -- Jerusalem embassy states, spokes written by the WHA trackers); Hizballah wheel gains Brazil (the Tri-Border's third leg, written by hizballah_latam 1.1.0). 1.7.0 Dec 5 2026: NON-STATE HUBS (isis, aq) + Hizballah as a sub-hub of Iran; rivalry flag
# v1.6.4 Nov 27 2026: UGANDA hub (small wheel); drc on the US and UAE wheels
# v1.6.3 Nov 22 2026: RWANDA hub (mini wheel); car on the UAE, China and US wheels
# v1.6.2 Nov 21 2026: lebanon on the Turkey wheel (expansion_vector)

# ============================================================
# CONFIG
# ============================================================
UPSTASH_REDIS_URL = (os.environ.get('UPSTASH_REDIS_URL')
                     or os.environ.get('UPSTASH_REDIS_REST_URL'))
UPSTASH_REDIS_TOKEN = (os.environ.get('UPSTASH_REDIS_TOKEN')
                       or os.environ.get('UPSTASH_REDIS_REST_TOKEN'))

COLLECTIVE_KEY = 'rhetoric:crosstheater:fingerprints'

DEFAULT_FRESHNESS_HOURS = 24    # older than this = not_reporting (stale)
DEFAULT_LIT_THRESHOLD   = 2     # level >= this = lit
SCAN_COUNT              = 500
SCAN_MAX_PAGES          = 20    # ceiling; keyspace is small, this is paranoia

# Optional. Supplies DISPLAY NAMES and POLARITY for spokes already discovered.
# NEVER gates discovery -- an unknown spoke still surfaces, just with a
# title-cased name and node_class 'unclassified'. Node classes follow the
# taxonomy in HANDOVER_RUSSIA_WHEEL.md.
HUB_REGISTRY = {
    'russia': {
        'title': 'RUSSIA WHEEL',
        'icon': '\U0001F1F7\U0001F1FA',
        'node_classes': {
            'belarus': 'aligned_multiplier', 'ukraine': 'adversary',
            'hungary': 'axis_reversal_watch', 'azerbaijan': 'friction',
            'armenia': 'friction', 'kazakhstan': 'friction',
            'greenland': 'inbound_target', 'poland': 'inbound_target',
            'moldova': 'inbound_target', 'syria': 'ruptured',
            'sudan': 'expeditionary_client', 'libya': 'expeditionary_client',
            'venezuela': 'expeditionary_client', 'cuba': 'expeditionary_client',
            'mali': 'expeditionary_client', 'niger': 'expeditionary_client',
            'burkina_faso': 'expeditionary_client', 'car': 'expeditionary_client',
            'iran': 'peer', 'china': 'peer', 'dprk': 'peer',
            'bolivia': 'resource_client',      # v1.7.3 -- Uranium One lithium contract (unapproved), Russian diesel
            'honduras': 'reported_interest',   # v1.7.3 -- diplomatic only; no Russian mining stake found (Dec 2026)
            'india': 'arms_client', 'afghanistan': 'recognised_government',   # v1.11.0
            'ethiopia': 'arms_client',         # Dec 31 2026 -- Su-35 jets; Eritrea is a friend too
            'south_africa': 'brics_partner',   # v1.15.0 -- naval drills off Cape Town, Jan 2026
        },
    },
    'turkey': {
        'title': 'TURKEY WHEEL',
        'icon': '\U0001F1F9\U0001F1F7',
        'node_classes': {
            'azerbaijan': 'aligned_multiplier', 'cyprus': 'adversary',
            'greece': 'adversary', 'armenia': 'normalisation_track',
            'syria': 'expeditionary_client', 'libya': 'expeditionary_client',
            'somalia': 'expeditionary_client', 'kazakhstan': 'turkic_affinity',
            'niger': 'arms_client',            # v1.6.1 -- drones, arms on credit, uranium interest
            'ethiopia': 'arms_client',         # Dec 31 2026 -- TB2 and Akinci drones; Sudan's army flies Turkish drones too
            'lebanon': 'expansion_vector',     # v1.6.2 -- the Lebanon-vector ladder (Bilal Erdogan tour Nov 12-14 2026, post-UNIFIL offer)
        },
    },
    'iran': {
        'title': 'IRAN WHEEL',
        'icon': '\U0001F1EE\U0001F1F7',
        'node_classes': {
            'israel': 'adversary',
            'yemen': 'proxy', 'lebanon': 'proxy', 'iraq': 'proxy', 'gaza': 'proxy',
            'syria': 'ruptured', 'oman': 'mediation', 'qatar': 'mediation',
            # Hemisphere (v1.5.1): footholds, not proxies -- diplomatic, oil
            # and (in Venezuela) drone ties, read by the WHA trackers.
            'venezuela': 'hemispheric_foothold', 'cuba': 'hemispheric_foothold',
            'azerbaijan': 'friction', 'saudi_arabia': 'friction',
            'kuwait': 'friction',              # v1.16.0 -- struck by Iran and by its partners in Iraq (2026)
            'bahrain': 'friction', 'pakistan': 'friction', 'armenia': 'friction',
            'russia': 'peer', 'china': 'peer',
            'niger': 'reported_interest',      # v1.6.1 -- uranium interest, RUMOUR TIER (unconfirmed)
            'hizballah': 'sub_hub',            # v1.7.0 -- a spoke that runs its own wheel
        },
        'sub_hubs': ['hizballah'],
    },
    # China runs the LARGEST wheel on the platform -- BRI corridors reach three
    # continents. Populated Jul 25 2026 when Asia went live.
    'china': {
        'title': 'CHINA WHEEL',
        'icon': '\U0001F1E8\U0001F1F3',
        'node_classes': {
            # First-island-chain / near abroad
            'taiwan': 'adversary', 'philippines': 'adversary',
            'japan': 'adversary', 'india': 'adversary',
            'vietnam': 'friction', 'south_korea': 'friction',
            'australia': 'friction',
            # BRI corridors
            'kazakhstan': 'bri_corridor', 'pakistan': 'bri_corridor',
            'myanmar': 'bri_corridor', 'laos': 'bri_corridor',
            'cambodia': 'bri_corridor', 'sri_lanka': 'bri_corridor',
            'afghanistan': 'bri_corridor',
            'peru': 'bri_corridor',            # v1.5.1 -- Chancay port (COSCO)
            # Resource / influence clients
            'iran': 'peer', 'russia': 'peer', 'dprk': 'client',
            'venezuela': 'resource_client', 'sudan': 'resource_client',
            'cuba': 'strategic_foothold',      # v1.5.1 -- reported listening posts
            'panama': 'ruptured',              # v1.7.2 -- out of the BRI, ports annulled; watch for the "heavy price"
            'bolivia': 'resource_client',      # v1.7.3 -- CBC lithium contract (unapproved), trade
            'brazil': 'resource_client',       # v1.13.1 -- soy, iron ore, oil and beef; China's largest supplier in the Americas
            'colombia': 'bri_corridor',        # v1.13.0 -- joined May 2025; the new government leans away, no exit yet
            'nicaragua': 'resource_client',    # Jan 1 2027 -- mines, loans, the Punta Huete runway; Managua left Taiwan in 2021
            'honduras': 'recognition_watch',   # v1.7.3 -- recognised Beijing Mar 2023; a switch back to Taiwan is the watch
            'drc': 'resource_client', 'zimbabwe': 'resource_client',
            'nigeria': 'resource_client',      # v1.14.0 -- Lekki port, rail loans, lithium
            'ethiopia': 'bri_corridor',        # Dec 31 2026 -- the railway to Djibouti, Wing Loong III drones
            'south_africa': 'resource_client', # v1.15.0 -- largest trade partner, zero tariff since May 2026
            'niger': 'resource_client',        # v1.6.1 -- CNPC oil + the Benin pipeline (45-day ultimatum Oct 2026)
            'car': 'resource_client',          # v1.6.3 -- Chinese-run gold sites in the west
            'solomon_islands': 'pacific_client', 'kiribati': 'pacific_client',
            # The Gulf (Dec 27 2026): written by china_gulf_lines.py on the Middle East server
            'saudi_arabia': 'energy_partner', 'uae': 'contested_partner', 'iraq': 'resource_client',
            'oman': 'junction', 'yemen': 'back_channel',        # Yemen's line is the Houthis
        },
    },
    # Israel runs a SMALLER wheel than Iran -- fewer spokes, but a real one.
    # Populated Jul 25 2026 when ME went live with two resident hubs.
    'israel': {
        'title': 'ISRAEL WHEEL',
        'icon': '\U0001F1EE\U0001F1F1',
        'node_classes': {
            'iran': 'adversary', 'lebanon': 'adversary', 'yemen': 'adversary',
            'gaza': 'adversary', 'syria': 'ruptured',
            'azerbaijan': 'aligned_multiplier',
            'uae': 'normalisation_track', 'bahrain': 'normalisation_track',
            'morocco': 'normalisation_track', 'saudi_arabia': 'normalisation_track',
            'somaliland': 'recognition_wildcard', 'somalia': 'recognition_wildcard',
            # v1.7.1 -- the Americas: Jerusalem-embassy partners; the spokes read MOVES
            # (an embassy opening, freeze or reversal, an accord, a defence deal), not mentions
            'argentina': 'aligned_partner', 'paraguay': 'aligned_partner',
            'colombia': 'aligned_partner',     # v1.13.0 -- ties restored 2026, embassy in Jerusalem
            'south_africa': 'legal_adversary', # v1.15.0 -- the genocide case at the World Court; envoys expelled Jan 2026
            'turkey': 'friction', 'egypt': 'cold_peace', 'jordan': 'cold_peace',
        },
    },
    # DPRK runs a SMALL wheel -- a handful of relationships, but real ones.
    # Its Russia link inverted from client to supplier after Kursk.
    'dprk': {
        'title': 'DPRK WHEEL',
        'icon': '\U0001F1F0\U0001F1F5',
        'node_classes': {
            'russia': 'expeditionary_supplier',   # troops to Kursk -- inverted
            'china': 'lifeline', 'south_korea': 'adversary',   # v1.11.0 -- not 'patron': that class is never rim
            'japan': 'adversary', 'us': 'adversary',
            'iran': 'proliferation_peer',
        },
    },
    # The US wheel is the platform's LAST big build and its most awkward one.
    # Every other hub projects mainly outward; the US is simultaneously a
    # security guarantor, a pressure source, and the thing other hubs organise
    # AGAINST -- so a single "client/adversary" axis fits it badly.
    #
    # PROVISIONAL taxonomy (Jul 25 2026), pending a dedicated scoping pass:
    #   guarantor_ally   -- treaty commitment runs US -> them
    #   hemispheric_*    -- Monroe-adjacent: partner, adversary, or fragile
    #   inbound_target   -- the US is applying pressure TO them (Greenland,
    #                       Panama canal, Mexico border). Same class Russia's
    #                       wheel uses for Moldova, deliberately: it names the
    #                       DIRECTION of pressure, not who is virtuous.
    #   peer_adversary   -- wheel-to-wheel; excluded from rim force-render.
    'us': {
        'title': 'US WHEEL',
        'icon': '\U0001F1FA\U0001F1F8',
        'node_classes': {
            # Hemisphere
            'cuba': 'hemispheric_adversary', 'nicaragua': 'hemispheric_adversary',
            'venezuela': 'transition_sponsor', # v1.10.0 -- backs the interim government since Jan 2026
            'colombia': 'hemispheric_partner', 'brazil': 'hemispheric_partner',
            'chile': 'hemispheric_partner', 'peru': 'hemispheric_partner',
            'argentina': 'hemispheric_partner', 'ecuador': 'hemispheric_partner',
            'paraguay': 'hemispheric_partner', # v1.10.0
            'bolivia': 'hemispheric_partner',  # v1.7.3 -- ambassadors restored, DEA back (2026)
            'honduras': 'hemispheric_partner', # v1.7.3 -- Soto Cano, migration, deportation flights
            'haiti': 'fragile_state',
            'el_salvador': 'hemispheric_partner', # v1.12.0 -- deportation deal, prison, troops in Haiti
            'mexico': 'inbound_target', 'panama': 'inbound_target',
            'canada': 'inbound_target',        # v1.10.0 -- tariffs, trade-pact review, annexation talk
            'greenland': 'inbound_target',
            # Middle East and North Africa (v1.10.0, us_spoke_countries.py on ME)
            'israel': 'close_ally', 'egypt': 'security_assistance',
            'iraq': 'contested_partner', 'syria': 're_engaging', 'yemen': 'adversary',
            'lebanon': 'mediated_talks', 'libya': 'mediated_talks',
            'qatar': 'base_host', 'kuwait': 'base_host', 'uae': 'security_partner', 'saudi_arabia': 'security_partner',
            'oman': 'mediation',
            # Europe and the Caucasus
            'uk': 'guarantor_ally', 'poland': 'guarantor_ally', 'romania': 'guarantor_ally',
            'bulgaria': 'guarantor_ally', 'finland': 'guarantor_ally',
            'lithuania': 'guarantor_ally', 'latvia': 'guarantor_ally', 'estonia': 'guarantor_ally',
            'greece': 'guarantor_ally', 'turkey': 'guarantor_ally',
            'ukraine': 'security_assistance', 'moldova': 'energy_partner',
            'belarus': 'sanctions_bargain', 'kazakhstan': 'minerals_partner',
            # Asia
            'japan': 'guarantor_ally', 'south_korea': 'guarantor_ally',
            'philippines': 'guarantor_ally', 'australia': 'guarantor_ally',
            'taiwan': 'security_assistance',
            'india': 'security_partner', 'vietnam': 'security_partner',
            'pakistan': 'mediation', 'afghanistan': 'unrecognised_government',
            # Africa
            'nigeria': 'security_partner',     # v1.14.0 -- strikes with consent, intelligence; pressure over Christians
            'ethiopia': 'pressed_partner',     # Dec 31 2026 -- loans and aid on one side, calls to end the border attacks on the other
            'south_africa': 'trade_dispute',   # v1.15.0 -- AGOA ends Jan 1 2027, visa limits, the refugee program
            'niger': 're_engaging',            # v1.6.1 -- DFC $414M Dasa uranium + equipment, after the 2024 exit
            'mali': 're_engaging', 'burkina_faso': 're_engaging',
            'car': 're_engaging',              # v1.6.3 -- Africom assessments (Feb 2026), Treasury designations on Wagner-linked firms
            'drc': 'minerals_partner',         # v1.6.4 -- Washington Accords broker + minerals-for-security partnership (4 Dec 2025)
            'somalia': 'joint_operations', 'sudan': 'mediated_talks',
            # Peers -- wheel-to-wheel, excluded from rim force-render
            'russia': 'peer', 'china': 'peer', 'iran': 'peer', 'dprk': 'peer',
        },
    },
    # The UAE is the platform's FIRST COMMERCIAL HUB, and it reads differently
    # from every wheel above it. Russia projects with troops, Turkey with
    # drones and basing, China with debt and corridors. The UAE projects with
    # PURCHASE: it is the buyer of last resort for production whose other
    # buyers have walked away -- Burkinabe gold after the coups, Sudanese gold
    # through a war economy, Malian gold under junta sanctions exposure.
    #
    # NODE CLASSES NAME A RELATIONSHIP TYPE, NEVER A MEASURED QUANTITY.
    # 'resource_client' says the UAE buys significant production here. It does
    # NOT say the UAE is dominant -- dominance is the thing the wheel MEASURES
    # (via each spoke's dominant_commercial_counterparty), and encoding today's
    # share into a static registry would freeze a 2024 number into a permanent
    # label and then report it back to us as a finding every cycle.
    #
    # Rim is deliberately short: only countries that HAVE a tracker. Listing
    # Egypt or Zimbabwe because a gold route exists would render a rim of
    # NOT REPORTING that is roadmap, not coverage gap.
    'uae': {
        'title': 'UAE WHEEL',
        'icon': '\U0001F1E6\U0001F1EA',
        'node_classes': {
            # Africa rim -- the purchasing wheel
            'sudan':        'war_economy_client',
            'burkina_faso': 'resource_client',
            'mali':         'resource_client',
            'somalia':      'port_concession',
            'libya':        'proxy_backing',
            'car':          'resource_client',   # v1.6.3 -- the declared-gold export destination
            'drc':          'resource_client',   # v1.6.4 -- eastern Congo gold, reported to reach UAE refiners via neighbours
            # Near abroad
            'yemen':        'proxy_backing',
            'saudi_arabia': 'rival_gulf',
            # Peers -- wheel-to-wheel, excluded from rim force-render
            'israel': 'peer', 'iran': 'peer', 'us': 'peer',
        },
    },
    # v1.6.3 Nov 22 2026 -- RWANDA, the platform's first MINI WHEEL.
    # Rwanda projects with a small, disciplined army that other governments
    # hire or invite: RDF troops guard Touadera alongside (and under) MINUSCA
    # in CAR, and deployed to Cabo Delgado for Mozambique. The DRC node is a
    # different relationship entirely: UN experts say Kigali backs M23
    # (Kigali denies it), so the class is 'proxy_backing' -- the CONTESTED
    # claim, attributed on every page that renders it, never asserted.
    #
    # SCAFFOLD: only CAR writes a Rwanda spoke today. DRC and Mozambique
    # render NOT REPORTING until their trackers exist -- roadmap, said aloud.
    'rwanda': {
        'title': 'RWANDA WHEEL',
        'icon': '\U0001F1F7\U0001F1FC',
        'node_classes': {
            'car':        'security_partner',
            'mozambique': 'security_partner',
            'drc':        'proxy_backing',
        },
    },
    # v1.6.4 Nov 27 2026 -- UGANDA, a small wheel (Rachel: "some are smaller
    # spokes/cogs/hubs ... and that's fine"). Kampala projects force into its
    # neighbours by invitation: the UPDF fights the ADF alongside the Congolese
    # army in Ituri and North Kivu (Operation Shujaa, since 2021) and has
    # deployed in South Sudan. Also the reported transit for eastern Congo's
    # gold. SCAFFOLD: only the DRC writes a Uganda spoke today.
    'uganda': {
        'title': 'UGANDA WHEEL',
        'icon': '\U0001F1FA\U0001F1EC',
        'node_classes': {
            'drc':         'security_partner',
            'south_sudan': 'security_partner',
        },
    },

    # ══════════════════════════════════════════════════════════════════
    # v1.7.0 Dec 5 2026 -- NON-STATE HUBS
    # kind='non_state': no capital, no home country, no theatre level of its
    # own. Every spoke must carry an EXPLICIT group-specific signal (rule 1 in
    # the module docstring). Rims list only countries with a tracker; a
    # registry country with no writer yet renders NOT REPORTING -- the build
    # list, said aloud. Classes name the relationship, never a strength.
    # ══════════════════════════════════════════════════════════════════
    # The Islamic State: a core in Syria/Iraq reduced to remnants, and
    # provinces that now do most of the fighting -- in Africa above all.
    'isis': {
        'title': 'ISLAMIC STATE NETWORK',
        'icon': '⚫',
        'kind': 'non_state',
        'home_region': 'transnational',
        'node_classes': {
            'mozambique':   'province',        # IS-Mozambique (locally "al-Shabaab") -- writer live 5 Dec 2026
            'somalia':      'province',        # IS-Somalia (Puntland)                -- writer live 5 Dec 2026
            'drc':          'province',        # ADF / IS Central Africa              -- needs a group actor
            'niger':        'province',        # IS-Sahel                              -- needs a group actor
            'mali':         'province',        # IS-Sahel                              -- needs a writer
            'burkina_faso': 'province',        # IS-Sahel                              -- needs a writer
            'syria':        'core_remnant',
            'iraq':         'core_remnant',
            'afghanistan':  'province',        # ISKP
            'nigeria':      'province',        # ISWAP                                 -- v1.14.0 (Boko Haram is a rival, not on this wheel)
            'aq':           'rival',
        },
    },
    # Al-Qaeda: fewer provinces, deeper roots. Al-Shabaab is its largest
    # affiliate by territory; JNIM its fastest-growing.
    'aq': {
        'title': 'AL-QAEDA NETWORK',
        'icon': '⚪',
        'kind': 'non_state',
        'home_region': 'transnational',
        'node_classes': {
            'somalia':      'affiliate',       # al-Shabaab                           -- writer live 5 Dec 2026
            'mali':         'affiliate',       # JNIM                                 -- needs a writer
            'burkina_faso': 'affiliate',       # JNIM                                 -- needs a writer
            'niger':        'affiliate',       # JNIM                                 -- needs a group actor
            'yemen':        'affiliate',       # AQAP
            'afghanistan':  'sanctuary',       # leadership presence reported by the UN monitoring team
            'isis':         'rival',
        },
    },
    # Hizballah: Iran's largest partner, and the one with a network of its
    # own. A SUB-HUB: it sits on the Iran wheel (iran -> 'sub_hub') and runs
    # this rim. Finance-network classes are what US Treasury designations and
    # court records describe; pages attribute them.
    'hizballah': {
        'title': 'HIZBALLAH NETWORK',
        'icon': '🟨',
        'kind': 'non_state',
        'parent': 'iran',
        'home_region': 'middle_east',
        'node_classes': {
            'lebanon':   'home_base',          # writer live 5 Dec 2026 (Lebanon tracker)
            'syria':     'ruptured',           # the land bridge, cut since Dec 2024
            'iraq':      'sister_network',     # Kataib Hizballah and the Iraqi factions
            'yemen':     'sister_network',     # the Houthis
            'venezuela': 'reported_finance',
            'paraguay':  'tri_border_finance', # Ciudad del Este
            'argentina': 'tri_border_finance', # AMIA (1994) and the Tri-Border Area
            'brazil':    'tri_border_finance', # v1.7.1 -- Foz do Iguacu (hizballah_latam 1.1.0)
            # Ghana, Cote d'Ivoire and Nigeria have no line here yet.
            'iran':      'patron',
        },
    },
    # ══════════════════════════════════════════════════════════════════
    # v1.12.0 Dec 26 2026 -- HAITI'S THREE LINES (Rachel: "Haiti needs El Sal
    # and what Bukele is doing there ... Vs gangs Vs a US spoke, vs the DR").
    # Small wheels on purpose. Spokes are written by rhetoric_tracker_haiti and
    # rhetoric_tracker_el_salvador through hub_spokes.py.
    # ══════════════════════════════════════════════════════════════════
    # El Salvador fights abroad by its own choice, mostly outside UN command. Its
    # soldiers lead the offensives against the gangs in Port-au-Prince.
    'el_salvador': {
        'title': 'EL SALVADOR WHEEL',
        'icon': '\U0001F1F8\U0001F1FB',
        'node_classes': {'haiti': 'combat_partner'},
    },
    # The Dominican Republic shares the island. It deports Haitians, guards the
    # border with soldiers, and gives El Salvador's troops a way in.
    'dominican_republic': {
        'title': 'DOMINICAN REPUBLIC WHEEL',
        'icon': '\U0001F1E9\U0001F1F4',
        'node_classes': {'haiti': 'border_pressure', 'el_salvador': 'security_partner'},
    },
    # Viv Ansanm and the gangs around it. Not a state: no capital, no level.
    'haiti_gangs': {
        'title': "HAITI'S GANGS",
        'icon': '\u26AB',
        'kind': 'non_state',
        'home_region': 'wha',
        'node_classes': {'haiti': 'home_base', 'el_salvador': 'adversary'},
    },
    # v1.13.0 Dec 26 2026 -- the ELN, the FARC dissidents and the Clan del Golfo. Not a
    # state. The ELN uses both sides of the Venezuelan border. Both spokes
    # are written by rhetoric_tracker_colombia through hub_spokes.py.
    'colombia_groups': {
        'title': "COLOMBIA'S ARMED GROUPS",
        'icon': '\u26AB',
        'kind': 'non_state',
        'home_region': 'wha',
        'node_classes': {'colombia': 'home_base', 'venezuela': 'sanctuary'},
    },
}

# v1.7.0 -- hub-to-hub classes. NEVER rim: not force-rendered as missing,
# not counted in lit_count / breadth / contested spokes.
HUB_LINK_CLASSES = ('peer', 'patron', 'rival', 'sub_hub')


def hub_kind(hub):
    """'state' (default) or 'non_state'."""
    return (HUB_REGISTRY.get(str(hub).lower(), {}) or {}).get('kind', 'state')


def hub_parent(hub):
    return (HUB_REGISTRY.get(str(hub).lower(), {}) or {}).get('parent')


def _hub_region(hub):
    """Where a HUB lives. A state hub lives in its country's region; a
    non-state hub declares one ('transnational' for IS and al-Qaeda)."""
    reg = HUB_REGISTRY.get(str(hub).lower(), {}) or {}
    return reg.get('home_region') or region_of(hub)

# Payload fields that betray hub affinity on a hub-AGNOSTIC canonical
# fingerprint. Checked when a country writes crosstheater:{c}:fingerprint
# without saying which wheel it belongs to. Extend freely -- unknown shapes
# simply do not infer, they never crash.
# Containers that hold PER-HUB sub-readings rather than being vectors
# themselves. Greenland nests its whole hub slice under `inbound`:
#   'inbound': {'us_pressure_level': 2, 'russia_arctic_level': 1, ...}
# Scanning only top-level keys made Greenland invisible to BOTH the US and
# Russia wheels despite it being a textbook inbound_target for each.
# ══════════════════════════════════════════════════════════════════════
# REGION MAP  (v1.1.0, Aug 2026)
# ══════════════════════════════════════════════════════════════════════
# Spokes carried a country but never a REGION, so a wheel could report
# "Russia lit on 3 spokes" without distinguishing:
#
#   DEPTH  Mali + Somalia + CAR      -> one region, three countries.
#          A regional campaign. Africa BLUF should own this.
#   SPAN   Mali + Cuba + Poland      -> three regions, three countries.
#          A GLOBAL campaign. Only GPI altitude can see it.
#
# Those are different findings and the platform rendered them identically.
# Regions match the five dashboards, so a breadth read maps 1:1 onto the
# BLUF that owns it.
#
# ABSENCE-HONEST: an unmapped country returns 'unmapped' and is counted in
# its own bucket -- never silently folded into a real region, and never
# dropped. An unmapped spoke is a build to-do that stays visible.
REGIONS = ('africa', 'europe', 'middle_east', 'asia_pacific', 'wha', 'unmapped')

COUNTRY_TO_REGION = {
    # ---- Africa ----
    'mali': 'africa', 'niger': 'africa', 'burkina_faso': 'africa',
    'car': 'africa', 'sudan': 'africa', 'south_sudan': 'africa',
    'somalia': 'africa', 'somaliland': 'africa', 'drc': 'africa',
    'ethiopia': 'africa', 'kenya': 'africa', 'nigeria': 'africa',
    'zimbabwe': 'africa', 'chad': 'africa', 'mozambique': 'africa',
    'madagascar': 'africa', 'rwanda': 'africa', 'uganda': 'africa', 'guinea': 'africa', 'djibouti': 'africa',
    'equatorial_guinea': 'africa', 'south_africa': 'africa',
    # v1.8.0 Dec 21 2026: the Gulf of Guinea trackers. Both sat in 'unmapped', so the
    # Africa graph dropped Ghana's lit China spoke and hub headlines read 'Unmapped'.
    'ghana': 'africa', 'cote_d_ivoire': 'africa', 'ivory_coast': 'africa',
    'benin': 'africa', 'togo': 'africa',
    # North Africa sits in AFRICA for breadth even though these trackers are
    # primary on the ME backend (backend-single-source is a HOSTING decision;
    # region here is a GEOGRAPHIC one and the two must not be conflated).
    'libya': 'africa', 'algeria': 'africa', 'morocco': 'africa',
    'tunisia': 'africa', 'egypt': 'africa', 'mauritania': 'africa',

    # ---- Europe ----
    'ukraine': 'europe', 'russia': 'europe', 'belarus': 'europe',
    'poland': 'europe', 'hungary': 'europe', 'moldova': 'europe',
    'greenland': 'europe', 'cyprus': 'europe', 'greece': 'europe',
    'baltics': 'europe', 'latvia': 'europe', 'lithuania': 'europe',
    'estonia': 'europe', 'norway': 'europe', 'denmark': 'europe',
    'finland': 'europe', 'sweden': 'europe', 'germany': 'europe',
    'france': 'europe', 'uk': 'europe', 'romania': 'europe', 'bulgaria': 'europe',
    'serbia': 'europe', 'kosovo': 'europe', 'bosnia': 'europe',
    # Turkey and the Caucasus: geographically contested, assigned to EUROPE
    # because that is the backend and BLUF that reads them.
    'turkey': 'europe', 'armenia': 'europe', 'azerbaijan': 'europe',
    'georgia': 'europe',

    # ---- Middle East ----
    'iran': 'middle_east', 'iraq': 'middle_east', 'israel': 'middle_east',
    'lebanon': 'middle_east', 'syria': 'middle_east', 'yemen': 'middle_east',
    'gaza': 'middle_east', 'jordan': 'middle_east', 'saudi_arabia': 'middle_east',
    'uae': 'middle_east', 'qatar': 'middle_east', 'kuwait': 'middle_east',
    'bahrain': 'middle_east', 'oman': 'middle_east',

    # ---- Asia & Pacific ----
    'china': 'asia_pacific', 'taiwan': 'asia_pacific', 'japan': 'asia_pacific',
    'south_korea': 'asia_pacific', 'dprk': 'asia_pacific',
    'india': 'asia_pacific', 'pakistan': 'asia_pacific',
    'afghanistan': 'asia_pacific', 'kazakhstan': 'asia_pacific',
    'uzbekistan': 'asia_pacific', 'turkmenistan': 'asia_pacific',
    'kyrgyzstan': 'asia_pacific', 'tajikistan': 'asia_pacific',
    'vietnam': 'asia_pacific', 'philippines': 'asia_pacific',
    'myanmar': 'asia_pacific', 'laos': 'asia_pacific',
    'cambodia': 'asia_pacific', 'thailand': 'asia_pacific',
    'indonesia': 'asia_pacific', 'malaysia': 'asia_pacific',
    'sri_lanka': 'asia_pacific', 'bangladesh': 'asia_pacific',
    'nepal': 'asia_pacific', 'australia': 'asia_pacific',
    'new_zealand': 'asia_pacific', 'solomon_islands': 'asia_pacific',
    'kiribati': 'asia_pacific', 'fiji': 'asia_pacific',
    'papua_new_guinea': 'asia_pacific',

    # ---- Western Hemisphere ----
    'us': 'wha', 'canada': 'wha', 'mexico': 'wha', 'cuba': 'wha',
    'venezuela': 'wha', 'colombia': 'wha', 'brazil': 'wha',
    'argentina': 'wha', 'chile': 'wha', 'peru': 'wha',
    'ecuador': 'wha', 'bolivia': 'wha', 'haiti': 'wha',
    'nicaragua': 'wha', 'panama': 'wha', 'honduras': 'wha',
    'guatemala': 'wha', 'el_salvador': 'wha', 'guyana': 'wha',
    'suriname': 'wha', 'paraguay': 'wha', 'uruguay': 'wha',
    'dominican_republic': 'wha',
}


def region_of(country):
    """Region for a spoke. Unknown -> 'unmapped' (visible, never silent)."""
    return COUNTRY_TO_REGION.get(str(country).lower().replace('-', '_'), 'unmapped')


def _node_class_mix(detail_by):
    """Lit spokes grouped by node_class across the whole rim.

    A rim lit on four adversaries reads very differently from one lit on four
    resource clients, and 'lit_count' cannot tell them apart. This is the
    vocabulary a narrative needs to say WHAT KIND of reach a hub has.
    """
    mix = {}
    for entries in (detail_by or {}).values():
        for d in entries:
            mix.setdefault(d.get('node_class') or 'unclassified', []).append(d['name'])
    return {k: sorted(v) for k, v in sorted(mix.items(), key=lambda kv: (-len(kv[1]), kv[0]))}


def _breadth(spokes):
    """Two-axis breadth for one wheel's rim.

    DEPTH = most lit spokes inside any single region  -> regional campaign
    SPAN  = how many distinct regions have >=1 lit     -> global campaign

    Both are reported WITH their denominators. Breadth is otherwise
    confounded with build history: a hub with 18 instrumented spokes will
    always out-score one with 6, and a raw tally would encode the roadmap
    as a finding rather than measuring the world.

    NOT-REPORTING spokes are excluded from denominators, never counted as
    dark. A cold tracker is a coverage gap, not evidence of quiet -- the
    same distinction gpi_delta.compute_wheel_trajectory draws.
    """
    lit_by, reporting_by, instrumented_by, detail_by = {}, {}, {}, {}
    peers_excluded = []
    for sp in spokes or []:
        # PEERS ARE NOT RIM. Iran/China/DPRK on the Russia wheel are
        # wheel-to-wheel relationships; the Iran scoping note is explicit that
        # they must never be double-counted as proxies. Without this filter a
        # Russia wheel lit on Iran + China + DPRK alone reports span=2 --
        # "multi-region reach" -- when nothing regional is happening at all.
        if sp.get('node_class') in HUB_LINK_CLASSES or sp.get('link_only'):
            if sp.get('state') == 'lit':
                peers_excluded.append(_display(sp.get('country')))
            continue
        r = sp.get('region') or 'unmapped'
        instrumented_by[r] = instrumented_by.get(r, 0) + 1
        if sp.get('state') == 'not_reporting':
            continue
        reporting_by[r] = reporting_by.get(r, 0) + 1
        if sp.get('track') == 'diplomatic':
            continue          # v1.6.0 -- a busy back channel is not reach
        if sp.get('state') == 'lit':
            # Use _display, not the caller's 'display' -- it carries the
            # acronym table (CAR / DRC / UAE / DPRK), so a breadth roll-up
            # never renders "Car" where the wheel renders "CAR".
            lit_by.setdefault(r, []).append(_display(sp.get('country')))
            # v1.3.0: carry the CHARACTER of the signal, not only the name.
            # "8 spokes lit" says reach; "adversary, BRI corridor, resource
            # client" says what KIND of reach -- which is the analytically
            # useful half and was being discarded here.
            detail_by.setdefault(r, []).append({
                'name': _display(sp.get('country')),
                'node_class': sp.get('node_class') or 'unclassified',
                'level': sp.get('level', 0),
                'top_signal': str(sp.get('top_signal') or '')[:120],
            })

    regions_lit = {r: sorted(v) for r, v in lit_by.items() if v}
    depth_region, depth = '', 0
    for r, names in regions_lit.items():
        if len(names) > depth:
            depth, depth_region = len(names), r
    span = len(regions_lit)

    unreported = sum(1 for sp in (spokes or []) if sp.get('state') == 'not_reporting')
    total = len(spokes or [])
    coverage_note = ''
    if unreported:
        coverage_note = (
            '%d of %d spokes are not reporting this cycle and are excluded from '
            'these denominators. Breadth measured over a partial rim UNDERSTATES '
            'reach -- absence here is a coverage gap, not a finding.'
            % (unreported, total))

    return {
        'depth': depth,
        'depth_region': depth_region,
        'span': span,
        'regions_lit': regions_lit,
        'lit_detail': {r: sorted(v, key=lambda d: (-int(d.get('level') or 0), d['name']))
                       for r, v in detail_by.items() if v},
        'node_class_mix': _node_class_mix(detail_by),
        'lit_by_region': {r: len(v) for r, v in regions_lit.items()},
        'reporting_by_region': reporting_by,
        'instrumented_by_region': instrumented_by,
        'regions_instrumented': len(instrumented_by),
        'reporting_total': sum(reporting_by.values()),
        'instrumented_total': total,
        'unreported_total': unreported,
        'coverage_note': coverage_note,
        'peers_lit_excluded': sorted(peers_excluded),
        'peer_note': (
            'Peer hubs lit but excluded from breadth (%s) -- these are '
            'wheel-to-wheel relationships, not rim spokes, and counting them '
            'would read hub-to-hub contact as a regional campaign.'
            % ', '.join(sorted(peers_excluded))) if peers_excluded else '',
        'unmapped_spokes': sorted(
            (sp.get('country') for sp in (spokes or [])
             if (sp.get('region') or 'unmapped') == 'unmapped'), key=str),
    }


_NESTED_HUB_CONTAINERS = ('inbound', 'outbound', 'hub_touches', 'external',
                          'spokes', 'wheels', 'axes', 'vectors')

# Every hub the platform knows. Matching is TOKEN-based (split on '_'), never
# substring: 'us' is a substring of 'russia', so `russia_arctic_level` would
# otherwise register as a US touch.
# v1.5.0 Oct 11 2026 -- 'uae' added. Sudan has written a `uae_spoke` block into
# its canonical fingerprint since Jul 2026 and NOTHING has ever read it: the
# extractor and the trajectory reader both handle hub='uae' correctly, but
# discovery could never produce that hub, so neither was called. Third instance
# of this exact failure (after Azerbaijan present:false and Somalia's dead
# Turkey read) -- connected pipes returning nothing, with nothing saying so.
#
# SIDE EFFECT, deliberate: _contested_spokes() skips countries in this tuple as
# hub-on-hub traffic. The UAE sits on the Israel wheel as 'normalisation_track',
# so it stops being counted as a contested THIRD country there. Correct -- a hub
# touching a hub is not a node being fought over -- but it is a visible change.
_KNOWN_HUBS = ('russia', 'turkey', 'iran', 'china', 'israel', 'dprk', 'us',
               'uae', 'rwanda', 'uganda',   # v1.6.3 rwanda, v1.6.4 uganda
               'isis', 'aq', 'hizballah')   # v1.7.0 non-state (token match: 'aq_spoke', never 'iraq')


def _hub_tokens(key):
    """Hub names appearing as whole tokens in a field name."""
    toks = set(str(key).lower().replace('-', '_').split('_'))
    return {h for h in _KNOWN_HUBS if h in toks}


_HUB_AFFINITY_HINTS = {
    'russia': ('russia_plug', 'russia_spoke', 'russia_axis', 'russia_iran_axis',
               'wagner', 'africa_corps'),
    'turkey': ('turkey_spoke', 'turkey_vector', 'turkey_axis', 'turksom'),
    'iran':   ('iran_spoke', 'iran_axis', 'proxy_activation_level',
               'unity_of_fronts_level'),
    'china':  ('china_spoke', 'china_axis', 'bri', 'belt_and_road'),
    'israel': ('israel_spoke', 'israel_somaliland'),
    'us':     ('us_pressure', 'us_posture', 'us_acquisition', 'americom',
               'africom', 'centcom', 'indopacom', 'southcom', 'monroe'),
    'dprk':   ('dprk_spoke', 'dprk_axis', 'kursk_corps'),
    # UAE-signifying vocabulary that does NOT contain the token 'uae' -- the
    # generic token rule already catches uae_spoke / uae_axis / uae_plug.
    'uae':    ('uae_spoke', 'uae_axis', 'uae_plug', 'dmcc', 'gulf_gold',
               'emirati', 'adnoc', 'dp_world', 'edge_rafael'),
    'rwanda': ('rwanda_spoke', 'rwanda_axis', 'kagame', 'kigali'),
    'uganda': ('uganda_spoke', 'uganda_axis', 'updf', 'museveni', 'muhoozi'),
}


# ============================================================
# REDIS PRIMITIVES  (command-array POST -- proven across all backends)
# ============================================================
def _redis_cmd(args, timeout=8):
    """Execute one Upstash REST command. Returns the raw 'result' or None."""
    if not (UPSTASH_REDIS_URL and UPSTASH_REDIS_TOKEN):
        return None
    if not UPSTASH_REDIS_URL.startswith('http'):
        return None
    try:
        resp = requests.post(
            UPSTASH_REDIS_URL,
            headers={'Authorization': 'Bearer %s' % UPSTASH_REDIS_TOKEN},
            json=args, timeout=timeout)
        if resp.status_code != 200:
            return None
        return resp.json().get('result')
    except Exception:
        return None


def _redis_alive():
    """Is Redis actually reachable?

    Load-bearing since the registry supplies an expected roster: without this
    probe, an unreachable Redis renders a full wheel of NOT REPORTING that is
    indistinguishable from a rim where nobody emits. Those are different
    problems -- one is an outage, one is a build gap -- and the panel must not
    conflate them.
    """
    return _redis_cmd(['PING'], timeout=5) is not None


# Dec 30 2026 -- ONE PANEL READS EACH KEY ONCE. Every wheel used to read all
# country fingerprints again, so one world panel of 17 wheels asked Redis more
# than 3,000 times. Inside one panel call the raw answers are now kept, and the
# roster comes in a few MGETs (one command each). Nothing is kept after the call.
_once = threading.local()
MGET_SIZE = 60


def _one_read(fn):
    @functools.wraps(fn)
    def inner(*args, **kwargs):
        if getattr(_once, 'memo', None) is not None:
            return fn(*args, **kwargs)
        _once.memo = {}
        try:
            return fn(*args, **kwargs)
        finally:
            _once.memo = None
    return inner


def _prefetch(keys):
    """Read many keys in a few commands. A failed MGET leaves them to the single GETs."""
    memo = getattr(_once, 'memo', None)
    if memo is None:
        return
    want = sorted({k for k in keys if k not in memo})
    for i in range(0, len(want), MGET_SIZE):
        part = want[i:i + MGET_SIZE]
        got = _redis_cmd(['MGET'] + part)
        if isinstance(got, list) and len(got) == len(part):
            memo.update(zip(part, got))


def _redis_get_json(key):
    """GET + json.loads, tolerant of already-decoded values."""
    memo = getattr(_once, 'memo', None)
    if memo is not None and key in memo:
        raw = memo[key]
    else:
        raw = _redis_cmd(['GET', key], timeout=6)
        if memo is not None and raw is not None:
            memo[key] = raw
    if raw is None:
        return None
    if isinstance(raw, (dict, list)):
        return raw
    try:
        return json.loads(raw)
    except Exception:
        return None


def _scan_keys(pattern, max_pages=SCAN_MAX_PAGES):
    """Cursor-paginated SCAN. Returns a list of matching key names.

    SCAN rather than KEYS: KEYS blocks the server on large keyspaces, and this
    module is called during BLUF builds. The keyspace here is small, but the
    habit is cheap and the failure mode is not.
    """
    memo = getattr(_once, 'memo', None)
    if memo is not None and ('scan', pattern) in memo:
        return list(memo[('scan', pattern)])
    keys, cursor, pages = [], '0', 0
    while pages < max_pages:
        res = _redis_cmd(['SCAN', cursor, 'MATCH', pattern, 'COUNT', str(SCAN_COUNT)])
        if not res or not isinstance(res, list) or len(res) < 2:
            break
        cursor = str(res[0])
        batch = res[1]
        if isinstance(batch, list):
            keys.extend(str(k) for k in batch)
        pages += 1
        if cursor == '0':
            if memo is not None:
                memo[('scan', pattern)] = sorted(set(keys))
            break
    return sorted(set(keys))


# ============================================================
# HELPERS
# ============================================================
def _age_hours(ts):
    """Hours since an ISO timestamp. None when unparseable (never raises)."""
    if not ts:
        return None
    try:
        s = str(ts).replace('Z', '+00:00')
        dt = datetime.fromisoformat(s)
        if dt.tzinfo is None:
            dt = dt.replace(tzinfo=timezone.utc)
        return max(0.0, (datetime.now(timezone.utc) - dt).total_seconds() / 3600.0)
    except Exception:
        return None


def _coerce_level(fp):
    """Coerce a level across every schema in the wild.

    Numeric `level` wins. Falls back to the alert_level string map that
    Turkey's collective slice uses (normal/elevated/high/critical -> 1-4),
    then to a handful of known level-ish fields. Returns 0, never raises.
    """
    if not isinstance(fp, dict):
        return 0
    for field in ('level', 'spoke_level', 'theatre_level', 'escalation_level'):
        v = fp.get(field)
        if isinstance(v, bool):
            continue
        if isinstance(v, (int, float)):
            return int(max(0, min(5, v)))
    alert = str(fp.get('alert_level') or fp.get('alert') or '').lower()
    mapped = {'normal': 1, 'elevated': 2, 'high': 3, 'critical': 4}.get(alert)
    if mapped is not None:
        return mapped
    return 0


_ACRONYMS = {'car': 'CAR', 'drc': 'DRC', 'uae': 'UAE', 'dprk': 'DPRK',
             'us': 'US', 'usa': 'USA', 'ksa': 'KSA', 'eu': 'EU', 'uk': 'UK',
             'isis': 'Islamic State', 'aq': 'al-Qaeda',   # v1.7.0 non-state hub names
             'hizballah': 'Hizballah', 'haiti_gangs': "Haiti's gangs", 'colombia_groups': "Colombia's armed groups", 'turkey': 'T\u00fcrkiye',
             # v1.8.0: was rendering 'Cote D Ivoire'
             'cote_d_ivoire': "C\u00f4te d'Ivoire", 'ivory_coast': "C\u00f4te d'Ivoire"}

# v1.8.0 -- region keys as a reader sees them. 'Wha' and 'Unmapped' were
# reaching hub headlines through a plain .title().
_REGION_NAMES = {'africa': 'Africa', 'europe': 'Europe', 'middle_east': 'Middle East',
                 'asia_pacific': 'Asia & Pacific', 'wha': 'Western Hemisphere',
                 'transnational': 'transnational', 'unmapped': 'other regions'}


def _region_display(r):
    return _REGION_NAMES.get(str(r), str(r).replace('_', ' ').title())


def _display(name):
    key = str(name).lower()
    if key in _ACRONYMS:
        return _ACRONYMS[key]
    return str(name).replace('_', ' ').replace('-', ' ').title()


def _node_class(hub, country):
    reg = HUB_REGISTRY.get(hub, {}) or {}
    return (reg.get('node_classes', {}) or {}).get(country, 'unclassified')


def _infer_hubs_from_payload(fp):
    """Which hubs does a hub-AGNOSTIC canonical fingerprint appear to serve?

    Canonical `crosstheater:{country}:fingerprint` does not name its wheel, so
    affinity is inferred from payload shape (a `russia_plug` block means this
    country is being read as a Russia spoke). Explicit `hub` / `hubs` fields
    win when present. Returns a set; empty when nothing is inferable, which is
    an honest answer rather than a guess.
    """
    hubs = set()
    if not isinstance(fp, dict):
        return hubs
    explicit = fp.get('hub')
    if isinstance(explicit, str) and explicit:
        hubs.add(explicit.lower())
    for h in (fp.get('hubs') or []):
        if isinstance(h, str):
            hubs.add(h.lower())
    touches = fp.get('hub_touches')
    if isinstance(touches, dict):
        hubs.update(str(k).lower() for k in touches)
    # Explicit hint vocabulary, checked across top-level AND nested keys.
    scan_keys = [str(k).lower() for k in fp.keys()]
    for container in _NESTED_HUB_CONTAINERS:
        sub = fp.get(container)
        if isinstance(sub, dict):
            scan_keys.extend(str(k).lower() for k in sub.keys())
    flat = ' '.join(scan_keys)
    for hub, hints in _HUB_AFFINITY_HINTS.items():
        if any(hint in flat for hint in hints):
            hubs.add(hub)

    # Generic token rule -- catches `us_pressure_level`, `russia_arctic_level`,
    # `china_dual_track` and every future `{hub}_*` field with no vocabulary
    # edit. Token-based so 'russia' never registers as a US touch.
    for k in scan_keys:
        hubs |= _hub_tokens(k)

    # A hub is not its own spoke. Check BOTH self-naming fields: trackers
    # disagree about which one they write ('country' on the Africa trackers,
    # 'theatre' on the UAE fingerprint), and a tracker whose self-name was not
    # checked would discover itself the moment its own hub joined _KNOWN_HUBS --
    # the UAE's own fingerprint carries a dp_world_ports field.
    for _self_name in (fp.get('country'), fp.get('theatre')):
        if isinstance(_self_name, str) and _self_name:
            hubs.discard(_self_name.lower())
    return hubs


# ============================================================
# RESOLUTION  (the three-convention normalizer)
# ============================================================
def _extract_hub_detail(fp, hub):
    """Pull the hub-SPECIFIC sub-object out of a hub-agnostic fingerprint.

    A canonical `crosstheater:{country}:fingerprint` often carries per-hub
    blocks with their OWN level:

        somalia -> {'level': 5, 'turkey_spoke': {'level': 2, 'note': ...},
                                'russia_spoke': {'level': 1, ...}}
        sudan   -> {'level': 4, 'russia_plug':  {'level': 0, ...}}

    Without this, an emanating read reports the COUNTRY's theatre level as its
    hub-touch level -- Somalia at L5 would read as a blazing Turkey spoke when
    its actual Turkey level is 2. Wrong number, confidently displayed, which is
    worse than no number.

    Returns a merged dict (sub-object level wins) or None when no hub-specific
    block exists.
    """
    if not isinstance(fp, dict):
        return None
    candidates = ['%s_spoke' % hub, '%s_plug' % hub, '%s_axis' % hub, '%s_touch' % hub]
    if hub == 'israel':
        candidates.append('israel_somaliland')     # Somalia's naming
    for name in candidates:
        sub = fp.get(name)
        if isinstance(sub, dict) and sub:
            merged = dict(fp)
            merged['level'] = sub.get('level', 0)
            merged['hub_block'] = name
            # v1.8.0 -- a block's `note` is a DESIGN note written once into the
            # tracker ("feeds Russia wheel (watch-tier, thin)"); its `top_signal`
            # is this cycle's read. They used to share one slot, so design notes
            # reached the page as if they were signals. Keep them apart: the
            # note becomes the link's standing description, never its signal.
            if sub.get('top_signal'):
                merged['top_signal'] = sub.get('top_signal')
            elif sub.get('note'):
                merged.pop('top_signal', None)
            if sub.get('note'):
                merged['hub_note'] = sub.get('note')
            if 'active' in sub:
                merged['hub_active'] = bool(sub.get('active'))
            return merged

    # NESTED per-hub SCALARS. Greenland publishes its hub reads as plain ints
    # inside `inbound`: {'us_pressure_level': 2, 'russia_arctic_level': 1}.
    # Without this, Greenland's US touch would report Greenland's OVERALL
    # level -- the same theatre-level-masquerading-as-hub-level error the
    # Africa build caught with Somalia.
    for container in _NESTED_HUB_CONTAINERS:
        sub = fp.get(container)
        if not isinstance(sub, dict):
            continue
        for k, v in sub.items():
            if hub not in _hub_tokens(k):
                continue
            if isinstance(v, bool):
                continue
            if isinstance(v, (int, float)):
                merged = dict(fp)
                merged['level'] = max(0, min(5, int(v)))
                merged['hub_block'] = '%s.%s' % (container, k)
                # v1.8.0: was '<field name> read from <container>' -- a
                # field name is not a signal. The live lookup fills it.
                merged.pop('top_signal', None)
                return merged
            if isinstance(v, dict) and v:
                merged = dict(fp)
                merged['level'] = _coerce_level(v)
                merged['hub_block'] = '%s.%s' % (container, k)
                if v.get('top_signal'):
                    merged['top_signal'] = v.get('top_signal')
                elif v.get('note'):
                    merged.pop('top_signal', None)
                if v.get('note'):
                    merged['hub_note'] = v.get('note')
                return merged
    return None


EVENT_LINES_KEY = 'wheel:event_lines'
_event_lines = {'at': 0.0, 'lines': {}}


def _event_line(hub, country):
    """v1.16.0 (Dec 27 2026): one event can touch several wheels. A drone attack from Iraq on a
    US base in Kuwait belongs on Iran's lines and on the US lines, but the trackers of those
    countries each write their own line on their own clock. The event's writer (iraq_launch.py)
    saves all its lines under one key, {'iran:kuwait': payload, ...}, and they are read here."""
    if time.time() - _event_lines['at'] > 60:
        got = _redis_get_json(EVENT_LINES_KEY)
        _event_lines.update(at=time.time(), lines=got if isinstance(got, dict) else {})
    line = _event_lines['lines'].get('%s:%s' % (hub, country))
    return line if isinstance(line, dict) and line.get('level') else None


def _resolve_spoke(hub, country, collective=None):
    """The country's own line, or the line of a cross-border event when that one is stronger
    or the country's own line is missing or stale. The event never changes a country's level."""
    fp, source = _resolve_own_spoke(hub, country, collective)
    line = None if hub_kind(hub) == 'non_state' else _event_line(hub, country)
    if not line or (_age_hours(line.get('ts')) or 0) > DEFAULT_FRESHNESS_HOURS:
        return fp, source
    own = 0
    if fp and (_age_hours(fp.get('ts') or fp.get('timestamp') or fp.get('scanned_at')) or 0) <= DEFAULT_FRESHNESS_HOURS and not _no_evidence(fp):
        own = _coerce_level(fp)
    return (line, 'event') if _coerce_level(line) > own else (fp, source)


def _resolve_own_spoke(hub, country, collective=None):
    """Find (hub, country) across all three conventions. First hit wins.

    Order is by descending confidence:
      1. spoke:{hub}:{country}              -- explicit, hub-first, richest
      2. crosstheater:{country}:fingerprint -- canonical, hub-agnostic
      3. collective dict slice [country]    -- shared registry
      4. collective dict slice [hub]        -- hub self-report naming country
                                              among its lit theatres
    Returns (payload, source_label) or (None, 'absent').

    To add a fourth convention later, add a branch here. No caller changes.
    """
    fp = _redis_get_json('spoke:%s:%s' % (hub, country))
    if isinstance(fp, dict) and fp:
        return fp, 'spoke_key'

    # ── v1.7.0 NON-STATE RULE ────────────────────────────────────────
    # A group's level must come from a group-specific signal. The canonical
    # fingerprint is accepted only through a {hub}_spoke / {hub}_axis block;
    # the bare fingerprint, the collective slice and hub self-reports are
    # never accepted (each would report a COUNTRY's level as the GROUP's).
    if hub_kind(hub) == 'non_state':
        fp = _redis_get_json('crosstheater:%s:fingerprint' % country)
        detail = _extract_hub_detail(fp, hub) if isinstance(fp, dict) and fp else None
        if detail is not None:
            return detail, 'canonical_hub_block'
        return None, ('no_hub_block' if isinstance(fp, dict) and fp else 'absent')

    fp = _redis_get_json('crosstheater:%s:fingerprint' % country)
    if isinstance(fp, dict) and fp:
        # Prefer the hub-specific block when the fingerprint carries one --
        # otherwise the country's theatre level masquerades as its hub level.
        detail = _extract_hub_detail(fp, hub)
        if detail is not None:
            return detail, 'canonical_hub_block'
        # ── v1.5.0 Oct 11 2026 -- THE BARE-FINGERPRINT LEAK ──────────────
        # _extract_hub_detail exists to stop a country's THEATRE level being
        # reported as its HUB-TOUCH level. It only ever worked when a hub
        # block was present: when it returned None we handed back the whole
        # fingerprint anyway and _coerce_level read the theatre level off it.
        # Mali has no UAE sensor of any kind, yet resolved as a UAE spoke at
        # its own theatre level -- 'wrong number, confidently displayed',
        # which this module's own docstring calls worse than no number.
        #
        # Accept the bare fingerprint ONLY when the payload shows affinity for
        # THIS hub. Otherwise report absent, with a reason that distinguishes
        # the two build to-dos: 'absent' means no fingerprint at all (dead or
        # unbuilt tracker); 'no_hub_block' means the tracker runs fine and
        # carries no sensor for this hub (a missing vector, not a missing
        # tracker). Those need different fixes and must not look alike.
        if hub in _infer_hubs_from_payload(fp):
            return fp, 'canonical'
        return None, 'no_hub_block'

    if collective is None:
        collective = _redis_get_json(COLLECTIVE_KEY) or {}
    if isinstance(collective, dict):
        slice_ = collective.get(country)
        if isinstance(slice_, dict) and slice_:
            return slice_, 'collective'
        # Hub self-report: Turkey's Erdogan Projection Node names the theatres
        # it is lit in. A hub declaring presence is stronger evidence than a
        # spoke inferring it.
        hub_slice = collective.get(hub)
        if isinstance(hub_slice, dict):
            lit = [str(x).lower() for x in (hub_slice.get('projection_lit_theaters') or [])]
            if country in lit:
                return ({'level': _coerce_level(hub_slice),
                         'ts': hub_slice.get('ts'),
                         'hub_declared': True,
                         'projection_band': hub_slice.get('projection_band', ''),
                         'top_signal': '%s names %s among its lit theatres'
                                       % (_display(hub), _display(country))},
                        'hub_declared')
    return None, 'absent'


def _spoke_trajectory(fp, hub):
    """Pull THIS hub's directional read out of a spoke's fingerprint.

    ── WHY THIS EXISTS (v1.4.0, Oct 5 2026) ──────────────────────────────
    The trackers have emitted a directional read since July 2026 and this
    module dropped it. The spoke record carried thirteen fields and none of
    them was trajectory, so gpi_snapshot._extract_wheels -- which looks for
    exactly this field, and whose docstring calls it "THE MEMORY THAT MAKES
    TRAJECTORY MEAN ANYTHING" -- found nothing on every spoke, every day.
    gpi_delta.compute_wheel_trajectory then defaulted the gap to 'holding'
    and reported "30/30 readings holding" for pairs that had never once been
    read. The newsletter payload said Russia was holding across the Sahel in
    the same week Mali's own tracker read CONTRACTING six scans running.

    One missing field, in the middle of a chain that was otherwise complete.

    ── THE SHAPES ────────────────────────────────────────────────────────
    Trackers grew their trajectory emission independently, so there are four,
    checked here most-explicit first:

      1. fp['trajectories'][hub]        Sudan -- hub-keyed, the clearest
      2. fp['<hub>_spoke' | '<hub>_plug']  Mali russia_spoke, Sudan russia_plug
                                        and uae_spoke: direction as a string
                                        beside its own confidence
      3. fp['trajectory']               Mali -- the full reader payload. ONLY
                                        used when its own 'hub' field matches
                                        the wheel being read (see below).
      4. fp['trajectory'] as a string   defensive; older/simpler emitters

    ── THE CROSS-HUB GUARD ───────────────────────────────────────────────
    Shape 3 is a bare trajectory with no hub in the key. Mali's is a RUSSIA
    read. Without the hub check, the Turkey wheel reading Mali would collect
    Russia's direction and file it as Turkey's -- a wheel asserting a
    direction it never measured. When the payload names no hub at all we
    accept it, because a tracker that emits a single unlabelled trajectory
    has only one hub to be talking about.

    Returns {'direction','level','confidence'} or None. NEVER 'holding' --
    absent means no sensor, and the caller must be able to tell those apart.
    """
    if not isinstance(fp, dict) or not fp:
        return None
    hub = str(hub or '').lower()

    def _pack(direction, level, confidence):
        direction = str(direction or '').strip().lower()
        if direction not in ('contracting', 'expanding', 'holding'):
            return None
        try:
            level = int(level or 0)
        except (TypeError, ValueError):
            level = 0
        return {'direction': direction,
                'level': 0 if direction == 'holding' else level,
                'confidence': str(confidence or 'no_evidence').strip().lower()}

    # 1. hub-keyed multi-hub dict
    multi = fp.get('trajectories')
    if isinstance(multi, dict):
        entry = multi.get(hub)
        if isinstance(entry, dict) and entry.get('direction'):
            got = _pack(entry.get('direction'), entry.get('level'),
                        entry.get('confidence'))
            if got:
                return got

    # 2. the per-hub block a tracker writes beside its level
    for suffix in ('_spoke', '_plug', '_axis'):
        block = fp.get(hub + suffix)
        if isinstance(block, dict) and block.get('trajectory'):
            tj = block.get('trajectory')
            if isinstance(tj, dict):
                got = _pack(tj.get('direction'), tj.get('level'),
                            tj.get('confidence') or block.get('confidence'))
            else:
                got = _pack(tj, block.get('trajectory_level'),
                            block.get('confidence'))
            if got:
                return got

    # 3 / 4. the bare trajectory, hub-guarded
    bare = fp.get('trajectory')
    if isinstance(bare, dict) and bare.get('direction'):
        own = str(bare.get('hub') or '').strip().lower()
        if not own or own == hub:
            got = _pack(bare.get('direction'), bare.get('level'),
                        bare.get('confidence'))
            if got:
                return got
    elif isinstance(bare, str) and bare.strip():
        got = _pack(bare, fp.get('trajectory_level'), fp.get('confidence'))
        if got:
            return got

    return None


def _spoke_state(fp, source, freshness_hours, lit_threshold):
    """Classify a resolved spoke as lit / dark / not_reporting.

    not_reporting covers BOTH absence and staleness, carrying a `reason` so a
    caller can tell them apart. Both mean the same thing analytically -- we do
    not currently know -- which is categorically different from 'quiet'.
    """
    if fp is None:
        # `source` was accepted and ignored here until v1.5.0. It carries the
        # only thing that tells a dead tracker apart from a live tracker with
        # no sensor for this hub.
        return {'state': 'not_reporting',
                'reason': 'no_hub_block' if source == 'no_hub_block' else 'absent',
                'level': 0, 'age_hours': None}
    age = _age_hours(fp.get('ts') or fp.get('timestamp') or fp.get('scanned_at'))
    level = _coerce_level(fp)
    if age is not None and age > freshness_hours:
        return {'state': 'not_reporting', 'reason': 'stale', 'level': level,
                'age_hours': round(age, 1)}
    state = 'lit' if level >= lit_threshold else 'dark'
    reason = ''
    if state == 'lit' and _no_evidence(fp):     # v1.9.0
        state, reason = 'dark', 'no_evidence'
    return {'state': state, 'reason': reason, 'level': level,
            'age_hours': round(age, 1) if age is not None else None}


# ============================================================
# DISCOVERY
# ============================================================
def discover_spokes():
    """SCAN the keyspace and return {hub: set(countries)}.

    THIS is the flexibility guarantee. Nothing here is hardcoded: a tracker
    that starts writing spoke:china:mali puts Mali on the China wheel on the
    next scan, and creates the China wheel if it did not exist.

    Two passes:
      * spoke:{hub}:{country} -- hub is explicit in the key
      * crosstheater:{country}:fingerprint -- hub affinity inferred from the
        payload (see _infer_hubs_from_payload)
    """
    found = {}

    for key in _scan_keys('spoke:*'):
        parts = key.split(':')
        if len(parts) != 3:
            continue
        _, hub, country = parts
        if not hub or not country:
            continue          # guards malformed keys like 'spoke:turkey:'
        found.setdefault(hub.lower(), set()).add(country.lower())

    fingerprints = _scan_keys('crosstheater:*:fingerprint')
    _prefetch(fingerprints)
    for key in fingerprints:
        parts = key.split(':')
        if len(parts) != 3:
            continue
        country = parts[1].lower()
        if not country:
            continue
        fp = _redis_get_json(key)
        for hub in _infer_hubs_from_payload(fp):
            if hub != country:            # a hub is not its own spoke
                found.setdefault(hub, set()).add(country)

    return found


@_one_read
def discover_hubs():
    """Every hub with at least one discoverable spoke, plus its spoke count."""
    spokes = discover_spokes()
    return sorted(
        ({'hub': h, 'title': (HUB_REGISTRY.get(h, {}) or {}).get('title',
                              '%s WHEEL' % _display(h).upper()),
          'icon': (HUB_REGISTRY.get(h, {}) or {}).get('icon', '\u2699\uFE0F'),
          'spoke_count': len(c)} for h, c in spokes.items()),
        key=lambda x: (-x['spoke_count'], x['hub']))


# ============================================================
# PUBLIC API
# ============================================================
# ============================================================
# v1.8.0 Dec 21 2026 -- WHAT THE PANEL SAYS ABOUT EACH LINK
# ============================================================
# Rachel, Dec 21: "We always want to back up lit spokes with real data/sourcing."
# 19 of 60 lit links on the live GPI carried no text at all: links resolved
# from the shared collective slice or a bare canonical fingerprint hold a level
# and nothing a reader can check. The country's own latest scan does hold the
# evidence -- each actor's top articles, with outlet -- so a blank (or a design
# note posing as a signal) is filled from there: the top headline from the
# actor that matches THIS hub, quoted with its outlet. If no actor matches the
# hub, the line says so plainly rather than borrowing another actor's headline.

_LATEST_KEY = 'rhetoric:%s:latest'

# Words that mark an actor as this hub's, beyond the hub's own token.
_HUB_ACTOR_WORDS = {
    'china': ('china', 'chinese', 'beijing', 'pla', 'prc', 'ccp', 'cpc'),
    'us': ('us', 'usa', 'american', 'washington', 'centcom', 'indopacom', 'pentagon'),
    'iran': ('iran', 'iranian', 'irgc', 'tehran', 'quds'),
    'israel': ('israel', 'israeli', 'idf'),
    'russia': ('russia', 'russian', 'moscow', 'kremlin', 'wagner'),
    'uae': ('uae', 'emirati', 'emirates'),
    'turkey': ('turkey', 'turkish', 'turkiye', 'ankara'),
    'rwanda': ('rwanda', 'rwandan', 'rdf', 'kigali'),
    'uganda': ('uganda', 'ugandan', 'updf'),
    'dprk': ('dprk', 'pyongyang'),
    'el_salvador': ('salvadoran', 'bukele'), 'dominican_republic': ('dominican', 'abinader'),
    'haiti_gangs': ('gang', 'gangs', 'viv_ansanm', 'ansanm'),
    'colombia_groups': ('eln', 'dissidents', 'farc', 'clan'),
}

# A design note is written for the code, not the reader. Sentences carrying
# these markers are dropped before a note is shown as the link's description.
_INTERNAL_MARKERS = re.compile(
    r"\bwheels?\b|\bdo not\b|watch-tier|\bthin\b|spoke #|\bangle\b|\binverse\b|->|"
    r"\bfeeds\b|surface only|proxy-activation|\breader\b|\bladder\b", re.I)

_latest_cache = {}


# v1.9.0 Dec 23 2026 -- READABILITY
# Rachel: "We always want to back up lit spokes with real data/sourcing." The
# live GPI showed Israel->Yemen lit by "Somalia condemns Israeli military
# presence in Syria" and Iran->Paraguay by a medical-school story: the
# fallback took the first article of an actor whose NAME matched the hub and
# never checked the headline itself. A borrowed headline must now name both
# the hub and the country. If none does, the line says so plainly.
_HUB_HEADLINE_WORDS = {
    'us': ('united states', 'american', 'americans', 'washington', 'pentagon', 'white house', 'trump',
           'centcom', 'indopacom', 'africom', 'southcom', 'estados unidos', 'eeuu'),
    'isis': ('islamic state', 'isis', 'isil', 'daesh', 'iswap', 'iscap'),
    'aq': ('al-qaeda', 'al qaeda', 'qaeda', 'jnim', 'shabaab', 'aqap', 'aqim'),
    'hizballah': ('hezbollah', 'hizballah', 'hizbollah', 'hizbullah'),
    'houthis': ('houthi', 'houthis', 'ansarallah', 'ansar allah'),
    'haiti_gangs': ('gang', 'gangs', 'viv ansanm', 'pandillas', 'bandas', 'gran grif', '400 mawozo'),
    'colombia_groups': ('eln', 'farc', 'disidencias', 'dissidents', 'clan del golfo', 'guerrilla', 'rebels'),
}
# Words for a country beyond its own name (demonyms, capitals). Countries not
# listed match on their name alone, which is the strict and honest default.
_COUNTRY_HEADLINE_WORDS = {
    'yemen': ('yemeni', 'houthi', 'houthis', 'sanaa', 'aden'),
    'lebanon': ('lebanese', 'beirut', 'hezbollah'),
    'syria': ('syrian', 'damascus'), 'iraq': ('iraqi', 'baghdad', 'erbil'),
    'iran': ('iranian', 'tehran', 'irgc'), 'israel': ('israeli', 'idf'),
    'egypt': ('egyptian', 'cairo'), 'jordan': ('jordanian', 'amman'),
    'saudi_arabia': ('saudi', 'riyadh'), 'uae': ('emirati', 'emirates', 'abu dhabi', 'dubai'),
    'qatar': ('qatari', 'doha'), 'oman': ('omani', 'muscat'), 'kuwait': ('kuwaiti',),
    'bahrain': ('bahraini', 'manama'), 'libya': ('libyan', 'tripoli', 'benghazi'),
    'algeria': ('algerian', 'algiers'), 'morocco': ('moroccan', 'rabat'), 'tunisia': ('tunisian', 'tunis'),
    'turkey': ('turkish', 'turkiye', 'ankara', 'erdogan'), 'russia': ('russian', 'moscow', 'kremlin'),
    'china': ('chinese', 'beijing'), 'ukraine': ('ukrainian', 'kyiv'), 'belarus': ('belarusian', 'minsk'),
    'sudan': ('sudanese', 'khartoum', 'rsf'), 'somalia': ('somali', 'mogadishu', 'shabaab'),
    'mali': ('malian', 'bamako'), 'niger': ('nigerien', 'niamey'), 'burkina_faso': ('burkinabe', 'ouagadougou'),
    'nigeria': ('nigerian', 'nigerians', 'abuja', 'borno', 'maiduguri', 'zamfara'),
    'south_africa': ('south african', 'south africans', 'pretoria', 'ramaphosa', 'afrikaner', 'afrikaners'),
    'colombia': ('colombian', 'colombiano', 'bogota', 'catatumbo'),
    'venezuela': ('venezuelan', 'caracas', 'venezolano'), 'cuba': ('cuban', 'havana', 'cubano', 'la habana'),
    'paraguay': ('paraguayan', 'paraguayo', 'asuncion', 'ciudad del este'),
    'argentina': ('argentine', 'argentino', 'buenos aires'), 'brazil': ('brazilian', 'brasil', 'brasilia'),
    'nicaragua': ('nicaraguan', 'nicaraguans', 'nicaraguense', 'nicaragüense', 'managua'),
    'bolivia': ('bolivian', 'boliviano', 'la paz'), 'honduras': ('honduran', 'hondureno', 'tegucigalpa'),
    'haiti': ('haitian', 'haitians', 'haïti', 'haití', 'haitiano', 'haïtien', 'port-au-prince'),
    'el_salvador': ('salvadoran', 'salvadorans', 'salvadoreño', 'salvadoreños', 'bukele'),
    'dominican_republic': ('dominican', 'dominicans', 'dominicano', 'santo domingo'),
    'mexico': ('mexican', 'mexicano'), 'panama': ('panamanian', 'panameno'),
    'north_korea': ('north korean', 'pyongyang', 'dprk'), 'taiwan': ('taiwanese', 'taipei'),
    'afghanistan': ('afghan', 'kabul', 'taliban'), 'pakistan': ('pakistani', 'islamabad'),
    'armenia': ('armenian', 'yerevan'), 'azerbaijan': ('azerbaijani', 'azeri', 'baku'),
    'georgia': ('georgian', 'tbilisi'), 'serbia': ('serbian', 'belgrade'), 'hungary': ('hungarian', 'budapest'),
    'greece': ('greek', 'athens'), 'cyprus': ('cypriot', 'nicosia'), 'poland': ('polish', 'warsaw'),
    'drc': ('congo', 'congolese', 'kinshasa', 'goma'), 'ethiopia': ('ethiopian', 'addis ababa', 'tigray', 'amhara', 'abiy'),
}
_word_rx_cache = {}


def _words_rx(words):
    key = tuple(words)
    rx = _word_rx_cache.get(key)
    if rx is None:
        alts = sorted({w.lower() for w in words if w}, key=len, reverse=True)
        rx = re.compile(r'(?<![a-z])(?:' + '|'.join(re.escape(w) for w in alts) + r')(?![a-z])', re.I)
        _word_rx_cache[key] = rx
    return rx


_US_ABBREV_RX = re.compile(r'(?<![A-Za-z])U\.?S\.?(?![A-Za-z])')   # case-sensitive: never the word "us"


def _names_hub(hub, text):
    hub = str(hub).lower()
    if hub == 'us' and _US_ABBREV_RX.search(text or ''):
        return True
    words = set(_HUB_HEADLINE_WORDS.get(hub, ())) | set(_HUB_ACTOR_WORDS.get(hub, ()))
    words.add(_display(hub).lower())
    words.discard('us')            # the pronoun; the abbreviation is matched above
    return bool(_words_rx(sorted(words)).search(text or ''))


def _names_country(country, text):
    c = str(country).lower()
    words = {c.replace('_', ' '), _display(c).lower()} | set(_COUNTRY_HEADLINE_WORDS.get(c, ()))
    if c == 'us':
        return _names_hub('us', text)
    return bool(_words_rx(sorted(words)).search(text or ''))


def _cut(text, n):
    """Shorten at a word, never mid-word, and say so with an ellipsis."""
    t = ' '.join(str(text or '').split())
    if len(t) <= n:
        return t
    cut = t[:n - 1]
    if ' ' in cut[n // 2:]:
        cut = cut.rsplit(' ', 1)[0]
    return cut.rstrip(' ,;:-\u2014') + '\u2026'


# Many trackers store top_signal already cut at a fixed length (top[:180]),
# which is where the mid-word endings on the regional pages came from. A line
# that stops at one of those lengths with no closing mark has its broken last
# word dropped and an ellipsis added, so the reader can see it was shortened.
_TRACKER_CUTS = (100, 120, 140, 150, 160, 170, 180, 200, 240)


def _mend_cut(text):
    t = str(text or '').rstrip()
    if len(t) in _TRACKER_CUTS and t[-1:].isalnum() and ' ' in t:
        t = t.rsplit(' ', 1)[0].rstrip(' ,;:-\u2014') + '\u2026'
    return t


# A tracker that found nothing for a pair says so; its level then comes from
# something else (a cross-theatre boost, a volume baseline). Rachel's rule:
# lit spokes always backed by real sourcing. Such a link is drawn QUIET, with
# the tracker's own words kept as the reason, never lit.
_NO_EVIDENCE_RX = re.compile(r'^no\b.*\b(reached the scanners|named both sides)', re.I)


def _no_evidence(fp):
    if not isinstance(fp, dict):
        return False
    tj = fp.get('trajectory') if isinstance(fp.get('trajectory'), dict) else {}
    if tj.get('confidence') == 'no_evidence':
        return True
    return bool(_NO_EVIDENCE_RX.search(str(fp.get('top_signal') or '').strip()))


def _latest_scan(country):
    """The country's own latest rhetoric scan, read once per process cycle."""
    key = str(country).lower()
    hit = _latest_cache.get(key)
    if hit is not None and (time.time() - hit[0]) < 1800:
        return hit[1]
    data = _redis_get_json(_LATEST_KEY % key) or {}
    _latest_cache[key] = (time.time(), data if isinstance(data, dict) else {})
    return _latest_cache[key][1]


def _actor_articles(actor):
    if not isinstance(actor, dict):
        return []
    arts = actor.get('top_articles') or actor.get('articles') or []
    return [a for a in arts if isinstance(a, dict) and (a.get('title') or '').strip()]


_SEARCH_OUTLET = re.compile(r'news\.google|https?://|[?&]q=|^\S+\+\S+$|^google news (rss|search)', re.I)


def _clean_outlet(outlet, title=''):
    """Dec 23 2026: an outlet is a publisher, never a search feed. Some trackers
    stored the Google News query ("Houthi+rhetoric+threat") or the feed URL as
    the source; read the " - Publisher" tail Google appends to the title
    instead, and fall back to plain 'Google News'."""
    outlet = str(outlet or '').strip()
    if outlet and not _SEARCH_OUTLET.search(outlet):
        return outlet
    t = str(title or '')
    if ' - ' in t:
        tail = t.rsplit(' - ', 1)[-1].strip()
        if 2 <= len(tail) <= 60 and not _SEARCH_OUTLET.search(tail):
            return tail
    return 'Google News' if outlet else ''


def _live_signal(hub, country):
    """The top sourced headline for THIS hub in the country's own scan, or ''."""
    data = _latest_scan(country)
    words = _HUB_ACTOR_WORDS.get(hub, (hub,))
    best = None
    for container in ('actors', 'actor_summaries'):
        actors = data.get(container)
        if not isinstance(actors, dict):
            continue
        for aid, actor in actors.items():
            name = str((actor or {}).get('name', '')) if isinstance(actor, dict) else ''
            toks = set(str(aid).lower().replace('-', '_').split('_'))
            toks |= set(name.lower().replace('-', ' ').replace('/', ' ').replace('(', ' ')
                        .replace(')', ' ').split())
            if not toks & set(words):
                continue
            # v1.9.0: only a headline that names both sides may speak for the link
            arts = [x for x in _actor_articles(actor)
                    if _names_hub(hub, '%s %s' % (x.get('title', ''), x.get('description', '')))
                    and _names_country(country, '%s %s' % (x.get('title', ''), x.get('description', '')))]
            if not arts:
                continue
            n = len(arts)
            if best is None or n > best[0]:
                best = (n, arts[0])
    if not best:
        return ''
    a = best[1]
    title = _cut(a.get('title', ''), 140)
    outlet = a.get('source') or a.get('outlet') or ''
    if isinstance(outlet, dict):
        outlet = outlet.get('name') or outlet.get('title') or ''
    outlet = _clean_outlet(outlet, a.get('title', ''))
    return _cut('%s: "%s"%s' % (_display(country), title,
                                (' (%s)' % outlet) if outlet else ''), 220)


def _reader_note(text):
    """Keep only the parts of a design note that are meant for a reader."""
    if not text:
        return ''
    keep = []
    for sent in re.split(r'(?<=[.!?])\s+', str(text).strip()):
        clauses = [c.strip() for c in sent.rstrip('.!?').split(';')]
        clauses = [c for c in clauses if c and not _INTERNAL_MARKERS.search(c)]
        if clauses:
            keep.append('; '.join(clauses) + '.')
    return _cut(' '.join(keep), 240)


def _relationship_note(fp):
    """One sentence on what this link IS, for the panel. '' when none exists.

    Priority: a tracker's `why` (written for readers), a `relationship` that is
    already a sentence (registry keys like 'resource_client' are not), a
    `dependency_note`, then a design note with its internal sentences removed.
    """
    why = fp.get('why')
    if why:
        return _cut(why, 240)
    rel = str(fp.get('relationship') or '')
    if ' ' in rel.strip():
        return _cut(rel, 240)
    if fp.get('dependency_note'):
        return _cut(fp.get('dependency_note'), 240)
    return _reader_note(fp.get('hub_note') or '')


# Plain words for registry node classes, for headlines and the panel.
_PLAIN_CLASS = {
    'resource_client': 'resource and lending ties', 'bri_corridor': 'Belt and Road corridor',
    'adversary': 'adversary', 'client': 'client state', 'friction': 'friction',
    'proxy': 'proxy', 'proxy_backing': 'backs a local force', 'security_partner': 'security partner',
    'security_assistance': 'security assistance', 'guarantor_ally': 'treaty ally',
    'hemispheric_partner': 'partner in the Americas', 'hemispheric_adversary': 'adversary in the Americas',
    'hemispheric_foothold': 'foothold in the Americas', 'strategic_foothold': 'strategic foothold',
    'recognition_watch': 'weighing China or Taiwan', 'recognition_wildcard': 'recognition question',
    'reported_interest': 'reported interest', 'inbound_target': 'target of pressure',
    'expeditionary_client': 'forces on the ground', 'arms_client': 'arms buyer',
    'friction_detente': 'rival, now in talks', 'mediation': 'mediator', 'broker': 'broker',
    'corridor_anchor': 'corridor partner', 'sanctions_target': 'under sanctions',
    'affiliate': 'affiliate', 'ruptured': 'ties broken', 'investment_partner': 'investment partner',
    'information_contest': 'information contest', 'security_courtship': 'security courtship',
    're_engaging': 're-engaging', 'minerals_partner': 'minerals partner',
    'energy_partner': 'energy partner', 'normalisation_track': 'normalisation track',
    'axis_reversal_watch': 'turning away', 'opposition_channel': 'political channel',
    'fragile_state': 'fragile state', 'aligned_multiplier': 'aligned', 'junction': 'junction',
    'pacific_client': 'Pacific client', 'resource_interest': 'resource interest',
    # v1.10.0 -- the US wheel
    'contested_partner': 'partner under strain', 'mediated_talks': 'US-brokered talks',
    'close_ally': 'close ally', 'base_host': 'hosts US forces', 'transition_sponsor': 'backs the transition',
    'joint_operations': 'joint operations', 'sanctions_bargain': 'sanctions for releases',
    'unrecognised_government': 'government not recognized',
    'cold_peace': 'cold peace', 'war_economy_client': 'war-economy client',
    'aligned_partner': 'aligned partner', 'expansion_vector': 'expansion',
    # v1.11.0 -- the North Korea wheel, and Russia's tie to the Taliban
    'expeditionary_supplier': 'sends troops and weapons', 'proliferation_peer': 'missile ties',
    'lifeline': 'economic lifeline', 'recognised_government': 'recognizes the Taliban government',
    # v1.12.0 -- Haiti's lines
    'combat_partner': 'troops fighting there', 'border_pressure': 'border and deportations', 'home_base': 'home base',
    # v1.15.0 -- South Africa's lines
    'pressed_partner': 'partner under pressure', 'trade_dispute': 'trade dispute', 'brics_partner': 'BRICS partner', 'legal_adversary': 'opponent in court',
    'peer': 'another hub', 'unclassified': '',
}


def _plain_class(c):
    c = str(c or 'unclassified')
    return _PLAIN_CLASS.get(c, c.replace('_', ' '))


def _and_list(items):
    items = [str(i) for i in items if i]
    if len(items) <= 1:
        return ''.join(items)
    return ', '.join(items[:-1]) + ' and ' + items[-1]


_LEANS = ('pressure', 'support', 'talks', 'pullback', 'migration', 'mixed')


def _character(fp, state):
    """v1.10.0 -- what kind of tie is lit, in words, and the headline's link.
    Blank when the tracker does not say; never guessed here."""
    url = str(fp.get('signal_url') or '')
    lit = state == 'lit'
    return {
        'lean': fp.get('lean') if lit and fp.get('lean') in _LEANS else '',
        'plain': _cut(str(fp.get('plain') or ''), 240) if lit else '',
        'signal_url': url if re.match(r'^https?://[^\s"<>]+$', url) else '',
    }


def _spoke_signal(hub, country, fp, state):
    """This cycle's one line for a link. Blank only when the link is not reporting."""
    sig = _mend_cut(str(fp.get('top_signal') or '').strip())
    if sig:
        return _cut(sig, 240)
    if state == 'not_reporting':
        return ''
    live = _live_signal(hub, country)
    if live:
        return live
    if state == 'lit':
        return ('%s tracker: L%d. No headline this cycle names both %s and %s.'
                % (_display(country), _coerce_level(fp),
                   _display(hub), _display(country)))
    return ''


@_one_read
def read_wheel(hub, extra_spokes=None, freshness_hours=DEFAULT_FRESHNESS_HOURS,
               lit_threshold=DEFAULT_LIT_THRESHOLD, converge_at=2):
    """INBOUND read: one hub's whole rim.

    hub           -- 'russia', 'turkey', 'iran', 'china', ...
    extra_spokes  -- optional countries to check even if discovery missed them.
                     Use for spokes known to be planned but not yet emitting:
                     they render NOT REPORTING, which is the honest state and
                     also a visible build to-do.
    converge_at   -- lit spokes required before `converged` is True.

    Never raises. On total Redis failure returns an empty wheel flagged
    unreadable rather than an empty wheel that looks quiet.
    """
    hub = str(hub).lower()
    out = {
        'hub': hub,
        'title': (HUB_REGISTRY.get(hub, {}) or {}).get('title', '%s WHEEL' % _display(hub).upper()),
        'icon': (HUB_REGISTRY.get(hub, {}) or {}).get('icon', '\u2699\uFE0F'),
        'spokes': [], 'lit_count': 0, 'dark_count': 0, 'unreported_count': 0,
        'converged': False, 'readable': True,
        'freshness_hours': freshness_hours,
        # v1.7.0 -- what kind of hub this is, and where it hangs
        'kind': hub_kind(hub),
        'parent': hub_parent(hub),
        'sub_hubs': list((HUB_REGISTRY.get(hub, {}) or {}).get('sub_hubs') or []),
        'home_region': _hub_region(hub),
    }
    try:
        if not _redis_alive():
            out['readable'] = False
            out['note'] = ('Redis unreachable this cycle -- the %s wheel cannot be read at '
                           'all. This is an OUTAGE, not a silent rim: no inference about '
                           'spoke activity should be drawn from this panel.' % _display(hub))
            return out

        # Roster = DISCOVERED  |  registry-expected  |  caller-supplied.
        #
        # Discovery is the source of truth for what EXISTS; the registry is the
        # source of truth for what SHOULD exist. A country whose canonical
        # fingerprint carries no hub-affinity marker (Poland writes one with no
        # `russia_*` field) is undiscoverable as a Russia spoke -- and would
        # silently vanish from the wheel rather than showing as a gap. Union-ing
        # the registry makes the gap visible as NOT REPORTING.
        #
        # This does NOT gate discovery: a spoke:china:mali key still creates a
        # Mali entry on the China wheel with no registry edit.
        discovered = discover_spokes().get(hub, set())
        # Peers (Iran/China/DPRK on the Russia wheel) are WHEEL-TO-WHEEL, not
        # rim spokes -- the Iran scoping note is explicit that they must not be
        # double-counted as proxies. They still appear if genuinely discovered;
        # they are simply not force-rendered as missing rim.
        _classes = (HUB_REGISTRY.get(hub, {}) or {}).get('node_classes', {}) or {}
        expected = {c for c, nc in _classes.items() if nc not in HUB_LINK_CLASSES}
        roster = sorted(discovered | expected | {str(c).lower() for c in (extra_spokes or [])})
        if not roster:
            out['readable'] = False
            out['note'] = ('No spokes discoverable for the %s wheel. Either no tracker '
                           'emits for this hub yet, or Redis is unreachable -- these are '
                           'different problems and this module cannot tell them apart '
                           'from here.' % _display(hub))
            return out

        _prefetch([k % c for c in roster for k in ('spoke:' + hub + ':%s', 'crosstheater:%s:fingerprint')])
        collective = _redis_get_json(COLLECTIVE_KEY) or {}
        for country in roster:
            fp, source = _resolve_spoke(hub, country, collective=collective)
            st = _spoke_state(fp, source, freshness_hours, lit_threshold)
            fp = fp or {}
            out['spokes'].append({
                'country': country,
                'display': _display(country),
                'region': region_of(country),   # v1.1.0 -- enables depth/span
                'hub': hub,
                'level': st['level'],
                'state': st['state'],
                'reason': st['reason'],
                'age_hours': st['age_hours'],
                'source': source,
                # REGISTRY FIRST (v1.5.0). The registry entry is HUB-SPECIFIC
                # -- Sudan is 'expeditionary_client' to Russia and
                # 'war_economy_client' to the UAE. A fingerprint's own
                # node_class is a generic self-label ('sudan_hub') that says
                # nothing about the pairing, and it was overriding both.
                'node_class': (_node_class(hub, country)
                               if _node_class(hub, country) != 'unclassified'
                               else (fp.get('node_class') or 'unclassified')),
                'relationship': fp.get('relationship', ''),
                # NOTE: 'direction' below is the RELATIONSHIP direction
                # (inbound/outbound), not the movement read. They are easy to
                # confuse and they are not the same field.
                'direction': fp.get('direction', ''),
                # v1.4.0 -- the movement read. None means this spoke carries no
                # trajectory sensor; the snapshot and delta MUST see that as
                # absent rather than as 'holding'.
                'trajectory': _spoke_trajectory(fp, hub),
                'hub_declared': bool(fp.get('hub_declared')),
                'top_signal': _spoke_signal(hub, country, fp, st['state']),
                'relationship_note': _relationship_note(fp),   # v1.8.0
                **_character(fp, st['state']),                 # v1.10.0
                # v1.6.0 -- 'diplomatic' = the lit thing is a back channel in
                # use, not pressure. Only meaningful while lit.
                'track': ('diplomatic' if st['state'] == 'lit'
                          and fp.get('track') == 'diplomatic' else ''),
            })

        out['lit_count'] = sum(1 for s in out['spokes']
                               if s['state'] == 'lit' and s.get('track') != 'diplomatic')
        _chan = [s['display'] for s in out['spokes']
                 if s['state'] == 'lit' and s.get('track') == 'diplomatic']
        out['channel_count'] = len(_chan)
        out['channel_names'] = _chan
        out['dark_count'] = sum(1 for s in out['spokes'] if s['state'] == 'dark')
        out['unreported_count'] = sum(1 for s in out['spokes'] if s['state'] == 'not_reporting')
        # v1.8.0 Dec 21 2026 -- Rachel's definition: "converged" means at least
        # two SPOKES lit on one hub. A peer hub on the rim (Iran on the China
        # wheel) is hub-to-hub contact, already left out of breadth; it no
        # longer counts toward convergence either. No hub's state changed on
        # the day this landed (every converged hub had 2+ rim spokes lit).
        out['rim_lit_count'] = sum(1 for s in out['spokes']
                                   if s['state'] == 'lit' and s.get('track') != 'diplomatic'
                                   and s.get('node_class') not in HUB_LINK_CLASSES)
        out['converged'] = out['rim_lit_count'] >= converge_at
        out['spokes'].sort(key=lambda s: (-s['level'], s['country']))

        out['breadth'] = _breadth(out['spokes'])

        # v1.8.0 Dec 21 2026 -- the headline names what is lit and what kind of
        # tie it is. The old second sentence ("A rim lit in more than one region
        # is a different read...") was identical on every wheel, region keys
        # read 'Wha' and 'Unmapped', and peer hubs were listed as spokes while
        # the peer note beneath said they were left out.
        rim = [s for s in out['spokes']
               if s['state'] == 'lit' and s.get('track') != 'diplomatic'
               and s.get('node_class') not in HUB_LINK_CLASSES]
        peers = [s['display'] for s in out['spokes']
                 if s['state'] == 'lit' and s.get('node_class') in HUB_LINK_CLASSES
                 and s.get('node_class') != 'sub_hub']
        rim.sort(key=lambda s: (-s['level'], s['display']))
        top = ', '.join('%s (L%d)' % (s['display'], s['level']) for s in rim[:4])
        _kinds = {}
        for s_ in rim:
            _kinds.setdefault(_plain_class(s_.get('node_class')), []).append(s_['display'])
        _kind_bits = ['%s: %s' % (k, _and_list(v)) for k, v in
                      sorted(_kinds.items(), key=lambda kv: -len(kv[1]))[:3] if k]
        _peer_line = (' Hub-to-hub contact with %s is shown but not counted.' % _and_list(peers)
                      if peers else '')
        if out['converged']:
            _b = out['breadth']
            if _b['span'] >= 2:
                _reg = _and_list([_region_display(r) for r in sorted(_b['regions_lit'])
                                  if r != 'unmapped'] + (['other regions'] if 'unmapped' in _b['regions_lit'] else []))
                out['headline'] = ('%s network converged: %d countries lit across %d regions (%s). '
                                   'Strongest: %s.' % (_display(hub), len(rim), _b['span'], _reg, top))
            else:
                out['headline'] = ('%s network converged: %d countries lit, all in %s. Strongest: %s.'
                                   % (_display(hub), len(rim),
                                      _region_display(_b['depth_region'] or 'unmapped'), top))
            if _kind_bits:
                out['headline'] += ' By kind of tie -- ' + '; '.join(_kind_bits) + '.'
            out['headline'] += _peer_line
        elif len(rim) == 1:
            out['headline'] = ('One %s link lit: %s (L%d). Converged means two or more lit at once.'
                               % (_display(hub), rim[0]['display'], rim[0]['level'])) + _peer_line
        else:
            out['headline'] = _peer_line.strip()
        if _chan:
            _cs = ('Back channel active on the %s wheel (%s): a diplomatic track in use, '
                   'not pressure, so it is not counted toward convergence.'
                   % (_display(hub), ', '.join(_chan)))
            out['channel_line'] = _cs
            out['headline'] = (out['headline'] + ' ' + _cs).strip()
        out['dormant_note'] = _dormant_note(out, hub)
    except Exception as e:
        out['readable'] = False
        out['note'] = 'Wheel read failed: %s' % str(e)[:120]
    return out


def _dormant_note(wheel, hub):
    """Say which kind of nothing this is. (v1.8.0: plain wording.)"""
    lit, dark, unrep = wheel['lit_count'], wheel['dark_count'], wheel['unreported_count']
    total = lit + dark + unrep + int(wheel.get('channel_count', 0) or 0)
    if wheel.get('rim_lit_count', lit) >= 2:
        return ''
    if unrep and unrep == total:
        return ('None of the %d countries on the %s network is reporting this cycle. '
                'That is a gap in coverage, not a sign of calm.' % (total, _display(hub)))
    if unrep:
        return ('%s network: %d of %d countries quiet this cycle, and %d with no tracker '
                'reporting. Quiet where %s is usually active can be worth asking why.'
                % (_display(hub), dark, total, unrep, _display(hub)))
    return ('%s network: all %d countries reporting and quiet this cycle. Quiet where %s '
            'is usually active can be worth asking why.' % (_display(hub), total, _display(hub)))


@_one_read
def read_emanating(countries, exclude_hubs=(), freshness_hours=DEFAULT_FRESHNESS_HOURS,
                   lit_threshold=DEFAULT_LIT_THRESHOLD, include_silent=False):
    """OUTBOUND read: which FOREIGN hubs are these countries feeding?

    This is the half that rides to the GPI. A region owns certain hubs
    (Europe owns Russia and Turkey); everything its countries emit toward
    OTHER hubs -- Baku's Iran touch, Kazakhstan's China touch, Syria's Turkey
    touch -- emanates outward and belongs in the global read, not the local one.

    exclude_hubs -- the hubs resident in this region, so they are not
                    double-counted as emanating.
    """
    exclude = {str(h).lower() for h in (exclude_hubs or [])}
    wanted = {str(c).lower() for c in (countries or [])}
    out = []
    try:
        collective = _redis_get_json(COLLECTIVE_KEY) or {}
        found = discover_spokes()
        _prefetch(['spoke:%s:%s' % (h, c) for h, cs in found.items() if h not in exclude for c in cs & wanted])
        for hub, spokes in found.items():
            if hub in exclude:
                continue
            for country in sorted(spokes & wanted):
                fp, source = _resolve_spoke(hub, country, collective=collective)
                st = _spoke_state(fp, source, freshness_hours, lit_threshold)
                if st['state'] == 'not_reporting' and not include_silent:
                    # EXPORT path: a gap must never ride to the GPI as signal.
                    # DISPLAY path (include_silent=True) keeps it, because a
                    # known relationship that has gone quiet is exactly what the
                    # dormant panel exists to show.
                    continue
                fp = fp or {}
                out.append({
                    'country': country, 'display': _display(country),
                    'hub': hub, 'hub_display': _display(hub),
                    'hub_icon': (HUB_REGISTRY.get(hub, {}) or {}).get('icon', '\u2699\uFE0F'),
                    'level': st['level'], 'state': st['state'],
                    'source': source,
                    'node_class': (_node_class(hub, country)
                                   if _node_class(hub, country) != 'unclassified'
                                   else (fp.get('node_class') or 'unclassified')),
                    'trajectory': _spoke_trajectory(fp, hub),   # v1.4.0
                    'top_signal': _spoke_signal(hub, country, fp, st['state']),
                    'relationship_note': _relationship_note(fp),   # v1.8.0
                    **_character(fp, st['state']),                 # v1.10.0
                })
        out.sort(key=lambda x: (-x['level'], x['hub'], x['country']))
    except Exception as e:
        print('[spoke_wheel_reader] emanating read failed: %s' % str(e)[:110])
    return out


# ══════════════════════════════════════════════════════════════════════
# CONTESTED SPOKES  (v1.2.0, Aug 2026)
# ══════════════════════════════════════════════════════════════════════
# BREADTH asks: is ONE hub reaching into MANY places?
# CONTESTATION asks: are MANY hubs pressing on ONE place?
#
# Those are orthogonal, and the platform measured only the first. The
# Abu al-Duhur case (Aug 18 2026) is the shape: Turkey carries Syria as
# 'expeditionary_client', Israel carries Syria as 'ruptured', and both wheels
# were lit on the same node in the same cycle. Neither regional BLUF could see
# it -- Turkey is read on the Europe backend, Syria and Israel on ME -- so the
# collision was invisible at every altitude below the GPI.
#
# This block does NOT adjudicate whether a contest is hostile or cooperative.
# Two hubs on one node can be partners (Russia + Iran in Syria pre-2024) or
# rivals (Turkey vs Israel now). Instead it reports how the two hubs classify
# EACH OTHER in the registries as already written -- evidence, not inference.
# The reader completes it.

def _hub_pair_relation(hub_a, hub_b):
    """How these two hubs classify each other, per HUB_REGISTRY as written.
    Returns {} when neither has an entry for the other -- an unclassified pair
    is surfaced as unclassified, never guessed at."""
    a2b = ((HUB_REGISTRY.get(hub_a, {}) or {}).get('node_classes', {}) or {}).get(hub_b)
    b2a = ((HUB_REGISTRY.get(hub_b, {}) or {}).get('node_classes', {}) or {}).get(hub_a)
    out = {}
    if a2b:
        out['%s_reads_%s' % (hub_a, hub_b)] = a2b
    if b2a:
        out['%s_reads_%s' % (hub_b, hub_a)] = b2a
    return out


def _contested_spokes(wheels):
    """Countries lit on TWO OR MORE hub wheels in the same cycle.

    Hub-on-hub traffic is excluded: 'Iran is lit on both the Russia wheel and
    the China wheel' is peer-to-peer contact between hubs, not a third country
    being contested, and counting it would turn routine axis activity into a
    contested-node finding.
    """
    by_country = {}
    for w in wheels or []:
        if not w.get('readable'):
            continue
        hub = w.get('hub')
        for sp in w.get('spokes') or []:
            if sp.get('state') != 'lit' or sp.get('track') == 'diplomatic':
                continue
            c = sp.get('country')
            if c in _KNOWN_HUBS:        # hub-on-hub, not a contested third country
                continue
            if sp.get('node_class') in HUB_LINK_CLASSES or sp.get('link_only'):
                continue
            by_country.setdefault(c, []).append({
                'hub': hub,
                'level': sp.get('level', 0),
                'node_class': sp.get('node_class', ''),
                'relationship': sp.get('relationship', ''),
                'top_signal': sp.get('top_signal', ''),
            })

    out = []
    for country, entries in by_country.items():
        # v1.7.0 -- a sub-hub and its parent on the same country are ONE
        # pressure, not two (Hizballah and Iran on Lebanon). Keep the parent.
        _hubs_here = {e['hub'] for e in entries}
        entries = [e for e in entries if hub_parent(e['hub']) not in _hubs_here]
        if len(entries) < 2:
            continue
        entries.sort(key=lambda e: (-int(e.get('level') or 0), str(e.get('hub'))))
        hubs = [e['hub'] for e in entries]
        rel = {}
        for i in range(len(hubs)):
            for j in range(i + 1, len(hubs)):
                rel.update(_hub_pair_relation(hubs[i], hubs[j]))
        # Do the contesting hubs sit in DIFFERENT regions from each other, or
        # from the contested country? That is what makes a contest invisible to
        # every regional BLUF and readable only at GPI altitude.
        hub_regions = sorted({_hub_region(h) for h in hubs})
        c_region = region_of(country)
        out.append({
            'country': country,
            'display': _display(country),
            'region': c_region,
            'hubs': entries,
            'hub_names': hubs,
            'hub_count': len(entries),
            'max_level': max(int(e.get('level') or 0) for e in entries),
            'mutual_classification': rel,
            'hub_regions': hub_regions,
            'cross_region': bool([r for r in hub_regions if r != c_region]),
            'unclassified_pair': not rel,
            # v1.7.0 -- two hubs that call each other 'rival', lit on one node
            'rival_contest': any(v == 'rival' for v in rel.values()),
            'non_state_hubs': sorted(h for h in hubs if hub_kind(h) == 'non_state'),
        })
    out.sort(key=lambda x: (-x['hub_count'], -x['max_level'], x['country']))
    return out


@_one_read
def build_convergence_panel(resident_hubs, local_countries=(), extra_spokes=None,
                            freshness_hours=DEFAULT_FRESHNESS_HOURS,
                            lit_threshold=DEFAULT_LIT_THRESHOLD, region=''):
    """The full bidirectional panel, ready to drop into a BLUF payload.

    resident_hubs   -- hubs whose wheel lives in this region.
                       Europe ['russia','turkey'] · ME ['iran'] · Asia ['china']
                       Africa [] (no resident hub -- pure emanating)
    local_countries -- this region's countries, for the emanating half.
    extra_spokes    -- {hub: [countries]} to force-render as NOT REPORTING.

    Frontends render this generically: same markup for every region and the
    GPI. Adding a region is a backend call plus one HTML paste.
    """
    extra_spokes = extra_spokes or {}
    panel = {
        'schema_version': __version__,
        'region': region,
        'resident_wheels': [],
        'emanating': [],
        'any_converged': False,
        'disclaimer': ('This is a CONVERGENCE indicator, NOT a probability of action. '
                       'Each spoke is independently sourced; the reader completes the '
                       'inference.'),
    }
    try:
        for hub in (resident_hubs or []):
            w = read_wheel(hub, extra_spokes=extra_spokes.get(hub),
                           freshness_hours=freshness_hours, lit_threshold=lit_threshold)
            panel['resident_wheels'].append(w)
            if w.get('converged'):
                panel['any_converged'] = True

        # Read WITH silent entries, then split. `emanating` is the export set
        # (rides to the GPI); `emanating_silent` is display-only, so a region
        # with every spoke quiet still renders a dormant panel instead of
        # vanishing. A card that disappears when nothing is happening cannot
        # distinguish "quiet" from "broken" for the reader either.
        _all_eman = read_emanating(
            local_countries, exclude_hubs=resident_hubs,
            freshness_hours=freshness_hours, lit_threshold=lit_threshold,
            include_silent=True)
        panel['emanating'] = [e for e in _all_eman if e['state'] != 'not_reporting']
        panel['emanating_silent'] = [e for e in _all_eman if e['state'] == 'not_reporting']

        # ── Cross-wheel breadth roll-up (v1.1.0) ──────────────────────
        # Per-hub depth/span, hoisted so a caller does not have to walk the
        # wheels. THE GATE THIS SERVES: kinetic activity rides up on its own
        # merits. Sub-kinetic INFLUENCE activity earns higher altitude only
        # through breadth -- several countries inside one region (depth), or
        # several regions at once (span). This block supplies the evidence for
        # that judgement; it deliberately does NOT make it. Naming a global
        # campaign is a GPI-altitude call and belongs there, so no reader can
        # declare one on its own.
        _breadth_by_hub = {}
        for w in panel['resident_wheels']:
            b = w.get('breadth') or {}
            if not b:
                continue
            _breadth_by_hub[w.get('hub')] = {
                'depth': b.get('depth', 0),
                'depth_region': b.get('depth_region', ''),
                'span': b.get('span', 0),
                'regions_lit': b.get('regions_lit', {}),
                'lit_detail': b.get('lit_detail', {}),
                'node_class_mix': b.get('node_class_mix', {}),
                'lit_count': w.get('lit_count', 0),
                'reporting_total': b.get('reporting_total', 0),
                'instrumented_total': b.get('instrumented_total', 0),
                'unreported_total': b.get('unreported_total', 0),
                'coverage_note': b.get('coverage_note', ''),
            }
        panel['breadth_by_hub'] = _breadth_by_hub
        panel['max_span'] = max([v['span'] for v in _breadth_by_hub.values()] or [0])
        panel['max_depth'] = max([v['depth'] for v in _breadth_by_hub.values()] or [0])
        panel['multi_region_hubs'] = sorted(
            h for h, v in _breadth_by_hub.items() if v['span'] >= 2)

        # ── Contested spokes (v1.2.0) ─────────────────────────────────
        # Orthogonal to breadth: many hubs on ONE node, rather than one hub
        # across many nodes. Only computable where more than one wheel is read
        # in the same call -- i.e. at GPI altitude, or in a region hosting two
        # resident hubs.
        _contested = _contested_spokes(panel['resident_wheels'])
        panel['contested_spokes'] = _contested
        panel['rival_contests'] = [c for c in _contested if c.get('rival_contest')]

        # ── Sub-hub links (v1.7.0) ────────────────────────────────────
        # Hizballah on the Iran wheel. Drawn as a LINK on the parent's rim,
        # summarising the child wheel read in this same call (no extra Redis
        # reads). link_only: it never counts toward the parent's lit_count,
        # breadth or convergence -- those were computed before this append,
        # and the child's spokes already speak for themselves.
        _by_hub = {w.get('hub'): w for w in panel['resident_wheels'] if w.get('readable')}
        for w in panel['resident_wheels']:
            for child in (w.get('sub_hubs') or []):
                cw = _by_hub.get(child)
                if not cw:
                    continue
                lit = [sp for sp in (cw.get('spokes') or [])
                       if sp.get('state') == 'lit' and not sp.get('link_only')
                       and sp.get('node_class') not in HUB_LINK_CLASSES]
                rep = [sp for sp in (cw.get('spokes') or []) if sp.get('state') != 'not_reporting']
                w['spokes'].append({
                    'country': child, 'display': _display(child), 'region': _hub_region(child),
                    'hub': w.get('hub'), 'node_class': 'sub_hub', 'link_only': True,
                    'state': 'lit' if lit else ('dark' if rep else 'not_reporting'),
                    'level': max([int(sp.get('level') or 0) for sp in lit] or [0]),
                    'reason': '' if rep else 'absent', 'age_hours': None, 'source': 'sub_hub',
                    'relationship': 'sub_hub', 'direction': '', 'trajectory': None,
                    'hub_declared': False, 'track': '',
                    'top_signal': ('%s network: %d of %d spokes lit%s'
                                   % (_display(child), len(lit), len(cw.get('spokes') or []),
                                      (' (%s)' % ', '.join(sp.get('display', '') for sp in lit)) if lit else '')),
                })

        # ── Back channels (v1.6.0) ────────────────────────────────────
        # Every lit diplomatic-track spoke, hoisted for the GPI's Diplomatic
        # card. Display only: nothing here moves a level.
        panel['back_channels'] = sorted([
            {'hub': w.get('hub'), 'country': sp.get('country'),
             'display': sp.get('display'), 'level': sp.get('level', 0),
             'top_signal': sp.get('top_signal', ''), 'age_hours': sp.get('age_hours')}
            for w in panel['resident_wheels'] for sp in (w.get('spokes') or [])
            if sp.get('state') == 'lit' and sp.get('track') == 'diplomatic'
        ], key=lambda c: (-int(c.get('level') or 0), str(c.get('country'))))
        panel['contested_count'] = len(_contested)
        panel['max_contest_hubs'] = max([c['hub_count'] for c in _contested] or [0])

        if not resident_hubs:
            panel['subtitle'] = ('No resident hub in this region -- every wheel read here '
                                 'is outbound. Spokes feed hubs that live elsewhere.')
            lit_n = sum(1 for e in panel['emanating'] if e['state'] == 'lit')
            if lit_n >= 2:
                panel['dormant_note'] = ''
            elif panel['emanating'] or panel['emanating_silent']:
                panel['dormant_note'] = (
                    'No multi-hub convergence this cycle. Each spoke rides outward '
                    'independently; convergence fires only when two or more light at '
                    'once. Spokes listed as not reporting are silent, not quiet -- '
                    'they are not emitting, which is a coverage gap rather than a '
                    'finding about the theatre.')
            else:
                panel['dormant_note'] = (
                    'No outbound spoke relationships discoverable this cycle. Either no '
                    'tracker in this region emits hub-affinity data yet, or the '
                    'keyspace is unreadable.')
        else:
            names = ' \u00b7 '.join(_display(h) for h in resident_hubs)
            panel['subtitle'] = '%s hubbed here \u2014 inbound rim reads' % names
    except Exception as e:
        panel['error'] = str(e)[:160]
    return panel

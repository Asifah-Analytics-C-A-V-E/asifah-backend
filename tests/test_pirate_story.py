"""Yemen's shipping line: Somali pirates are background, and a Houthi act on a ship counts as before (pirate_story.py).

Run: python3 tests/test_pirate_story.py
"""
import os
import sys

sys.dont_write_bytecode = True
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
import pirate_story as P

PIRATES = '''Vessel seized off Yemen by pirates as Houthis watch, crew taken
Vessel seized near Aden by pirates, Houthi media say
Vessel seized off Yemen by Somali pirates, Houthis deny a role
Pirates seize tanker off Yemen; Houthis condemn hijacking
Houthis deny link to pirates after ship seized off Somalia
Ship seized by pirates near Houthi-held coast
Houthi-armed pirates blamed as vessel seized in Gulf of Aden
Crew taken as Somali pirates board dhow off Houthi-controlled Hodeidah
Houthis free ship seized by pirates off Hodeidah
Pirate gang takes advantage of Red Sea crisis: vessel seized off Yemen
Suspected piracy: vessel seized off Yemen, crew taken
Yemen coast guard: ship seized by Somali hijackers off Mukalla
Somali pirates hijack oil tanker off Yemen's Shabwa coast
Houthis deny role after tanker seized by Somali pirates in Gulf of Aden
Yemen's Houthis condemn pirate hijacking of Indian-crewed cargo ship
Bulk carrier taken by pirates 90 nautical miles south of Aden, Yemeni coastguard says
Pirates armed with Houthi-supplied weapons storm Malta-flagged tanker, UN experts say
Houthi forces free 17 sailors held by Somali pirates near Hodeidah
Hijacked fuel tanker steered toward Houthi-held coast by pirates, maritime agency says
Gunmen who boarded tanker off Yemen were Somali pirates, not Houthis, US Navy says
Yemeni fishing dhow hijacked by pirates for use as mother ship, EU force warns
Somali piracy returns: container ship boarded off Aden as Houthi crisis stretches navies thin
Pirates open fire on chemical tanker in Bab al-Mandab; Houthis say they are monitoring
UKMTO: Vessel hijacked east of Aden, Somali pirates suspected, Houthi involvement ruled out
Ransom paid for ship seized by pirates off Yemen, owners confirm
Eleven Yemeni sailors held hostage after Somali pirates capture dhow off Socotra
Yemen coast guard retakes cargo vessel from Somali pirates after overnight standoff
Houthi leader blames US presence for pirate attack on Turkish freighter
Indian commandos storm hijacked bulker, capture 35 pirates in waters patrolled against Houthis
Pirate skiffs attack Greek-owned tanker off Mukalla, Yemen; crew retreats to citadel
Yemen government accuses Houthis of colluding with pirates who hijacked fuel ship
Somali pirates release Yemeni-owned tanker after three weeks
'We thought they were Houthis': Crew recounts night pirates seized their ship
Suspected pirate attack on LPG carrier in Gulf of Aden foiled by guards, no Houthi link seen
Houthis offer to mediate with Somali pirates over captured tanker crew
Hijacking of tanker off Yemen was work of Puntland-based pirate gang, investigators say
Puntland police arrest pirates who took ship off Yemen with rifles traced to Houthis'''

# Houthi acts, an open question, and an insult: as before.
HOUTHIS = '''Houthis seize cargo ship in Red Sea
Vessel seized by Houthis off Yemen, crew taken
Ship seized: Houthi forces board tanker near Hodeidah
Houthi missile hits tanker as pirates roam Gulf of Aden
Houthis sink ship while Somali pirates hijack another
Ship sunk by Houthi drone boats, pirates loot wreck
Tanker hijacked by pirates is later attacked by the Houthis
Houthis or pirates? Vessel seized off Yemen
Vessel seized off Yemen; Somali pirates or Houthis suspected
Yemen government says Houthi pirates seized vessel off Hodeidah
Houthis call US navy pirates after ship seized
Houthis vow revenge on 'pirates' after vessel seized by US
Vessel seized off Yemen, crew taken
الحوثيون يستولون على سفينة في البحر الأحمر
Houthi fighters seize ship as Somali pirates strike elsewhere
Houthis seize Israeli-linked cargo ship in Red Sea, take 25 crew hostage
Houthi missile sets British-owned tanker ablaze in Gulf of Aden
Greek-owned bulk carrier sinks after Houthi attack, four sailors missing
Two mariners killed in Houthi strike on Barbados-flagged ship, US military says
Yemen's Houthis claim drone attack on container ship bound for Eilat
Explosive-laden drone boat hits coal carrier off Hodeidah; Houthis claim responsibility
Helicopter-borne Houthi fighters board vehicle carrier in southern Red Sea
Ballistic missile fired from Houthi-controlled Yemen strikes US-owned freighter
Norwegian-flagged tanker hit by cruise missile launched by Yemen rebels
Salvage crews reach tanker crippled by Houthis as oil spill fears grow
Sinking of the Eternity C: Survivors describe Houthi assault
Houthis release crew of seized ship Galaxy Leader after 14 months
Iran-backed rebels fire on merchant vessel near Bab al-Mandab, no injuries reported
Maersk halts Red Sea transits after Houthi attempt to board container ship
UN Security Council condemns Houthi seizure of commercial ship, demands crew's release
Houthi drones target two ships in Red Sea hours after truce collapses
Dutch-flagged cargo ship left burning and adrift after attack by Houthis
Houthi gunboats intercept Saudi tanker, force it into port of Salif
Washington calls Houthi seizure of cargo ship 'piracy', demands immediate release
Israel denounces Houthi 'act of piracy' after ship captured in Red Sea
Houthis hit tanker with missile as Somali pirates hijack second vessel off Eyl
Houthis brand US Navy 'pirates' after capturing American-owned bulk carrier
Yemen government slams 'Houthi pirates' over boarding of fuel ship near Hodeidah
Worse than the pirates: Shipowners reel as Houthi missiles sink third vessel
Houthis or pirates? Mystery surrounds armed boarding of tanker off Yemen
Houthis say seized ship is answer to 'Israeli piracy' against Gaza flotilla
Ship seized near Aden; officials unsure whether Houthis or Somali pirates are to blame
Anti-piracy patrol answers distress call from freighter struck by Houthi drone
Saudi Arabia condemns 'maritime piracy' after Houthis commandeer UAE-flagged vessel
Red Sea shipping hit on two fronts: Houthis damage bulker, pirates seize dhow'''

# A Houthi weapon, boat, strike or claim in the headline: no cap, because a missed attack costs more than a
# pirate story read too high. The second half are pirate stories, and they keep their level for that reason.
KEPT = '''Missile hits ship off Hodeidah, Houthis claim responsibility; pirates also active
Vessel ablaze after Houthi strike, pirates circle
Houthi speedboats chase and board tanker, not pirates, says navy
Galaxy Leader seizure: Houthis act like pirates, says US
Houthis claim attack on tanker off Aden as pirates seize dhow
Ship sunk in attack claimed by the Houthis; pirates loot cargo
Attack on bulk carrier by Houthis leaves crew at mercy of pirates
Yemen's Houthis take responsibility for vessel seized off Hodeidah, deny piracy
Houthi-fired missile sinks ship, pirates nearby
Somali pirates hijack tanker as Houthi attacks keep navies busy
As navies chase Houthi drones, Somali pirates grab another ship
Explainer: How the Houthi campaign opened the door for the pirates who took the MV Abdullah
Tanker rerouted to avoid Houthi missiles falls to Somali pirates
Insurers raise Red Sea premiums as pirates seize second ship in a month, adding to Houthi threat
Houthi navy chief vows to hunt down pirates behind seizure of aid ship'''

for h in PIRATES.split('\n'):
    for t in (h, h.lower()):
        assert P.is_pirates(t) and P.cap(t, 5) == 2 and P.cap(t, 1) == 1, t
for h in HOUTHIS.split('\n') + KEPT.split('\n'):
    for t in (h, h.lower()):
        assert not P.is_pirates(t) and P.cap(t, 5) == 5, t

# In the tracker's own reading and in its two-outlet check.
import rhetoric_tracker_yemen as Y


def news(*heads):
    return [{'title': h, 'description': '', 'url': 'https://%s/x' % o, 'link': 'https://%s/x' % o, 'source': o, 'published': '', 'language': 'en'} for h, o in zip(heads, ('reuters.com', 'apnews.com'))]


def line(*heads):
    n = news(*heads)
    return Y.classify_articles(n)[1]['maritime_max_level'], Y._corroborate_and_split(n)['vectors']['maritime']


assert max(line(*PIRATES.split('\n')[:2])) <= 2, line(*PIRATES.split('\n')[:2])
assert line('Vessel seized by Houthis off Yemen, crew taken', 'Houthis board tanker: vessel seized in Red Sea') == (5, 5)

print('Pirates and Houthis: %d headlines read right.' % (len(PIRATES.split('\n')) + len(HOUTHIS.split('\n')) + len(KEPT.split('\n'))))

# Scoring notes: neighbor news and rhetoric aimed at a country

Version 1.0, 24 December 2026. This text is the same on every backend. Copy it word for word.
The code is `rhetoric_pattern.py` (also the same file on every backend).

## The rule

Rachel's words (Dec 24 2026): "keep in mind these are called RHETORIC trackers, and part of what we
monitor is spoken (or social posted) rhetoric, especially from bad actors like the Houthis. If we track
a pattern - more violent threats against Saudi or more frequent, or coordinated rhetoric with Iran,
etc., that could be enough for a flag in the pages, and even a level rise."

1. A neighbor's level alone never lifts a country. Yemen at L5 does not put Israel or Saudi Arabia at L5.
   Neighbor levels stay on the page as context, and in convergence indexes.
2. News aimed at the country counts. That means statements (threats, warnings, posts) aimed at it,
   and acts aimed at it.
3. First comes a flag on the page. A clear pattern of statements can lift a country to L3 at most.
4. L4 and higher still need an act carried by two outlets this week.
5. Iran's coordination rule stays as it is: IRGC coordination of Hizballah, the Houthis and Kata'ib
   Hizballah is the default. Iran's own partner logic stays as it is.

## Act or words

- An act is a thing done: missiles or drones fired, an interception, a strike, an attack on a ship.
  The tracker's own act rules score acts. An act needs two outlets for L3 or higher.
- Words are a thing said: a threat, a warning, an ultimatum, "legitimate targets". This file counts words.
- A claim of an act ("the Houthis say they struck Jeddah") is an act claim, not a statement.
- Talk about an act ("the Houthis threaten to strike Riyadh") is words, not an act.

## What counts as one statement

- The actor must be the speaker. "Saudi Arabia warns the Houthis" is not a Houthi statement.
- The text is the headline and the description, never the publisher's name.
- One threat carried by ten outlets is one statement. Copies within 48 hours that share most of
  their words are merged.
- A post on the actor's own channel (for example the Houthi military's Telegram channel) is a statement,
  even with no other outlet.
- A statement older than this week does not count this week. An anniversary piece does not count.

## The baseline

- Each actor has a record toward each country: the statements by day, about 30 days, in Redis.
- The baseline is the days before this week (8 to 30 days ago) that a scan actually read.
- A baseline needs 7 days of history. Until then the page says:
  "We do not have enough history to compare yet (N of 7 days). The threats do not change the level."
- If the history cannot be read, the page says so and nothing is lifted.
- No extra scans and no paid data. The record uses only the articles each tracker already reads.

## The three tests (this week against the baseline)

- Frequency: 3 or more statements this week, and at least twice the usual weekly rate plus one.
- Severity: 2 or more violent or specific threats, more than the actor's usual.
- Coordination: 2 or more statements that use the ally's words (an echo within 3 days) or name the axis.

## The flag

- none: no statement this week.
- watch: one or more statements, but no pattern. The page shows a line. The level does not change.
- pattern: 3 or more statements and two tests met, or a sharp rise (6 or more, and four times the usual rate).
  The page shows a line, and the level can rise to L3. Never higher from words.

## Page wording

Answer first, then the facts. Short sentences. One idea in each. Active voice. Common words.
Spell it "Hizballah".

"Houthi threats against Saudi Arabia are rising. This week, the Houthis made 5 separate threats.
Their usual rate is about 1 a week. 3 of the threats are violent or name a target. This pattern lifts
Saudi Arabia to L3. A higher level needs an attack that two outlets report."

# Roadmap

The end goal is a fully editable project in the style of pokeemerald, where anything in the
game can be changed. It stands on three parts, and phases 3 to 5 work on them side by side:

- **Game code in C**: every function of the game, in ARM9 main and in the game's overlays,
  rebuilt as readable, named C/C++. Library code (TwlSDK, NitroSystem, DWC, MSL) stays as named
  delinked objects.
- **Shiftable build**: every reference is a symbol, so code and data can grow anywhere. This
  does not need the decompilation to be finished.
- **Editable data**: the contents of the `.pac` archives live in the repository as readable
  files (images, tables, text) and the build packs them back; unchanged, the ROM is identical.

The progress figures of `ninja report` only measure the first part, and they include library
code. [Check the README metrics](code_progress.md#reading-the-counts) against the current
report and ownership map when publishing new totals.

## From a trace to an editable feature

Use the [editing guide](editing.md) to choose a behavior. Follow its callers,
recover the contiguous source unit or typed data, and build an intentional edit.
Prioritize shared dependencies and well-understood game logic in parallel.
A change is reproducible when someone can find the named input, predict what
will happen, test the boundary and an unaffected case, and restore the original
ROM. Track growth, isolated ARM execution and in-game results separately.
Keep the [regression matrix](testing.md) current as these checks become repeatable.

[Narumi's first hand choice](shift.md#change-narumis-first-hand-choice)
connects the story decks to a decision in overlay 5. Restricting the
matching slot in C changes the first activation with the same deal.
The [main rule list](code_progress.md#ai-rule-lists) now links from C.
[Changing one effect mode](shift.md#change-the-effect-mode-for-one-card)
makes Salida play Future Fusion with the same opening hand.
A [hand check](shift.md#wait-for-future-fusion-in-the-same-hand) can
make that choice conditional without changing either row. The
[material check](shift.md#require-fusion-materials-before-waiting)
counts named materials in the Main Deck. A [field condition](shift.md#skip-recipes-with-a-material-on-the-field)
can skip recipes with a material in the player's monster zones.
The [outer step and loop](code_progress.md#ai-effect-modes) link from C.
The search now links too. [Changing the candidate minimum](shift.md#require-more-candidates-for-reinforcement)
leaves the main rules intact. The linked multi-target loop can
[cap optional selections](shift.md#cap-optional-ai-selections).
The [AI candidate list](shift.md#try-pyramid-energy-first-in-battle-simulations)
can put Pyramid Energy first. The retained plan changes in a controlled
tie. Reproducing the tie with game-generated scores remains open.
The [Speed Spell check](shift.md#edit-speed-spell-requirements-and-costs)
distinguishes the minimum balance from the amount removed by the
payment command. An [AI reserve](shift.md#keep-one-speed-counter-in-reserve-for-the-ai)
can change which cards appear in a hand scan without changing their cost.
A playable Turbo Duel with the same targets remains
to be checked.
The [dynamic count and draw resolver](shift.md#refill-to-one-card-with-card-of-sanctity)
link from C. Card of Sanctity can refill to one card without changing
Fabled Ragin. Its [activation check and cost](shift.md#activate-card-of-sanctity-with-an-empty-field)
also link from C. The [deck minimum](shift.md#set-the-deck-minimum-for-card-of-sanctity)
can exceed the refill size. The spell can work on an empty field while still
banishing the rest of the hand. A separate [cost waiver](shift.md#waive-the-cost-of-card-of-sanctity)
keeps both hand and field cards. The [draw table and activation check](shift.md#change-how-many-cards-graceful-charity-draws)
link from C. The [permission check](shift.md#require-more-cards-to-activate-graceful-charity) also links.
Graceful Charity can require a larger deck without changing the draw count. The [combined edit](shift.md#match-the-description-to-the-draw-count) checks
the English text and the return to the field after a discard. The
[shared resolver and two discard requests](shift.md#keep-two-of-graceful-charitys-three-draws)
also link from C. Graceful Charity can keep an extra card without
changing the other five effects. The melonDS check follows both the
original two discards and the single discard back to the field.
A [mixed hand](shift.md#identify-both-graceful-charity-discards) distinguishes
Ptera from Stauriko after the second choice and keeps both with the edit.
The [hand-to-deck command](shift.md#return-a-card-on-top-with-helping-robo)
also links from C. Helping Robo For Combat can return the chosen
card on top while Good Goblin Housekeeping still puts it last.
The [D.D. Designator example](shift.md#teach-the-ai-to-play-dd-designator) adds a main rule and changes a declaration independently.
The [play rule](shift.md#choose-which-deck-plays-dd-designator) and
[guess](shift.md#limit-the-dd-designator-guess-to-one-opponent-deck) can each select an opponent deck in a two-player mode 0 duel.
The [resolver](shift.md#keep-the-hand-on-a-miss) also lets either duelist skip the penalty. The [activation check](shift.md#require-a-larger-hand-for-dd-designator) has a separate threshold. It also runs when the effect resolves.
[Archfiend's Oath](shift.md#choose-a-name-for-archfiends-oath) has
separate controls for the deck threshold and the name declared.
The [resolver](shift.md#change-how-archfiends-oath-resolves) and
both reveal commands link from C. The staged ARM check follows the
top card to the hand, the Graveyard or back to the same position.
[Narumi now plays the spell from an edited deck](shift.md#play-archfiends-oath-from-the-shop).
The shop check follows both a hit and a miss through payment and
transfer in melonDS. Recover the remaining branches of the name chooser.
[Dreadmaster's graveyard filter](shift.md#change-dreadmasters-graveyard-targets)
and [summon limit](shift.md#set-dreadmasters-summon-limit) now link
from C and can change independently of the AI cap. The AI can also
[skip a second copy](shift.md#skip-duplicate-picks-for-dreadmaster)
without changing the list of legal targets. The ARM check
follows each chosen instance onto the field with a
[fixed or automatic position](shift.md#fix-dreadmasters-summon-position).
Reproduce the Clock Tower Prison trigger in a duel and recover group
requirements and substitute rules.
[Swapping two rows](shift.md#try-future-fusion-first) gets the same
spell one update earlier. The [fusion recipes](shift.md#change-a-fusion-material)
now link from C. Replacing Queen's Knight with Dark Blade changes
which cards reach the graveyard. With [two legal targets](shift.md#choose-between-two-fusions),
a scoring edit changes the revealed monster and the number of cards
sent. [Shortening the wait](shift.md#summon-dragon-knight-one-standby-earlier)
moves Dragon Knight's summon to turn 3 while Joker stays on turn 5.
Clearing the pending effect prevents placement in the ARM check.
[Playing a spell on turn 2](shift.md#interrupt-future-fusion-on-turn-2)
destroys Future Fusion or returns it to hand in melonDS. The ARM
comparison follows both outcomes and a pass through turn 5.
Three field filters link from C. [Restricting Typhoon](shift.md#limit-typhoon-to-set-cards)
keeps Future Fusion on the field while allowing destruction of a set card.
Both destruction callbacks and their checks link from C. Typhoon can
[return the selected spell](shift.md#return-only-the-selected-spell-to-hand)
or [banish it](shift.md#banish-the-selected-spell) while the other card
stays set. The field transfer queue and four single-slot helpers now
link from C. With Typhoon left in hand, [changing Joker's timer](shift.md#summon-joker-one-standby-earlier)
moves its placement from turn 5 to turn 3 in melonDS. With the
[two-target deck](shift.md#watch-the-two-target-deck-in-melonds),
Salida plays through placement of either monster on turn 5 or
Dragon Knight on turn 3. Trace the remaining transfer flags.
[Reordering two spells](shift.md#change-ai-rule-priority) changes their
priority in both hand orders, and the [shop check](shift.md#confirm-the-first-spell-in-melonds)
shows the first spell on screen for a controlled deal. With the original
priority, [raising the target minimum](shift.md#change-the-target-minimum)
also changes that activation on screen. Another deal still has enough
targets. Overlay 3 now builds the [target lists](code_progress.md#duel-target-lists)
from a table in C. [Lowering the level limit](shift.md#change-the-fossil-dig-level-limit)
removes one Dinosaur and changes the first spell with the minimum held
at 15. With the original AI minimum, a [level 2 limit](shift.md#follow-the-fossil-dig-search)
keeps the first activation and changes the revealed monster from
Jurrac Ptera to Jurrac Gallim. [Swapping the scoring inputs](shift.md#change-the-target-scoring-inputs)
selects Stauriko from the same four targets that normally yield Gallim.
[An effect-specific branch](shift.md#limit-the-scoring-change-to-fossil-dig)
now changes that preference only for Fossil Dig in mode 1. The
[general score calculation](code_progress.md#ai-target-scoring-and-fallback)
also links from C. [Change its attack bonus](shift.md#change-the-attack-bonus)
to select Aeolo. With all 15 legal targets, [replacing one priority
card](shift.md#change-the-extra-priority-list) changes the immediate
choice from Ptera to Stauriko. The last priority check now links from C.
[Adding Stauriko](shift.md#grow-the-conditional-priority-list) preserves
all 34 entries and skips scoring at level 2. Next, identify the meaning
of condition 26 and recover the mode handlers. A [Dragon Ravine
example](shift.md#change-dragon-ravine-scoring) now tests a second deck
and a mode 1 exception after a discard. The shop opponent is still Narumi.
[Field order and graveyard race](shift.md#change-the-field-spell-that-sets-graveyard-race)
and [command 57](shift.md#apply-dna-surgery-to-the-graveyard) link
from C. [DNA Surgery](shift.md#change-the-type-declared-by-dna-surgery)
now runs from the opening hand through the shared callback and a recorded
duel. The [type mask and Rivalry rule](shift.md#let-laquari-count-as-a-machine)
link from C. [Field attributes](shift.md#change-field-attributes) now
drive two linked AI rules. [DNA Transplant](shift.md#change-the-attribute-declared-by-dna-transplant)
runs from the opening hand through the attribute window and replay.
[Selection job 12](shift.md#limit-dna-transplant-choices) links from C
and forwards the allowed attributes to the AI. The [ranking and card
preferences](shift.md#change-ai-attribute-preferences) link from C.
The [attribute resolver](shift.md#prefer-the-earlier-field-attribute)
also links from C. Recover the card-specific branches at 0x02390F1C
and the checks that block effects from each side.
[Piaano](shift.md#change-the-type-registered-by-piaano)
now runs from the type prompt through command 53 to field checks.
The [type resolver](shift.md#give-dna-surgery-priority-over-piaano)
links from C. The [field score readers](shift.md#treat-small-positive-field-scores-as-neutral)
and [refresh](shift.md#keep-the-higher-field-score-after-one-pass)
also link from C. The [battle prediction](shift.md#value-one-direct-attack-in-the-ai-preview)
now links from C. The [defender search](shift.md#choose-the-defender-for-an-ai-attack)
also links from C. Narumi can attack a preferred monster in a shop duel.
[Passing with Guaiba](shift.md#pass-instead-of-attacking-with-one-monster)
now preserves the summon and both defenders through the next draw.
[Attacker ordering](shift.md#break-a-tie-between-attackers) now links
from C. A tie break can change a summon while preserving total damage.
[Effect adjustments](shift.md#give-an-active-monster-attack-priority)
also link from C. The first active match can move ahead of the other
candidates after scoring. The [attack planner](shift.md#compare-all-attackers-before-choosing)
can now compare every attacker in the first pass. Two [tie checks](shift.md#prefer-a-monster-on-equal-battle-outcomes)
now link from C. The [Guaiba score cap](shift.md#cap-guaibas-extra-score)
changes the attacker after target selection. All 18 battle result
helpers and the full result comparator link from C. The comparator
can [prefer immediate damage](shift.md#prefer-immediate-battle-damage)
between attackers facing the same monster. It can also
[choose between defenders by damage](shift.md#choose-a-defender-by-damage)
without changing their eligibility. The battle status filter at
0x022E0050 links from C. Identify the 0x18E5 branch
in attacker adjustment and recover the
individual search step at 0x022F2248 to explain how the
planner ranks attacks before the target prompt. The [zero-damage case](code_progress.md#ai-battle-predictions)
explains why Thousand-Eyes Idol gives −2 and +1 on side 0 in the local
deal. The [target mask and both cache readers](shift.md#accept-direct-attacks-with-zero-predicted-damage)
now link from C. The [score difference](shift.md#break-field-score-ties-at-minus-one)
can change both Prime Material rules. Their [shared callback and
mask reader](shift.md#let-prime-material-falcon-check-its-zone) now link from C. Recover the
tie check at 0x02310D3C, the final check at 0x02315878 and the
remaining branches of the evaluator at 0x02351508.
[Call of the Haunted and Monster Reborn](shift.md#skip-one-revival-in-the-ai-preview)
trigger the second pass. The [AI selection](shift.md#prefer-grasschopper-for-call-of-the-haunted)
now runs from a pending effect through command 40. The shared
[selector and level rule](shift.md#limit-and-automatically-select-a-revival-target) can change independently.
The [placement check](shift.md#follow-the-revival-through-placement) follows
the same instance through the simulation and the effect summon. The
[field link and removal list](shift.md#keep-the-monster-when-call-leaves-the-field)
link from C. Returning the trap to the hand and returning the monster
have different consequences. [Field actions 3 and 4](shift.md#return-call-to-the-deck-in-field-action-3)
now link their return helpers from C. The [replay editor](shift.md#edit-a-recorded-field-return)
can change an existing direct return or [insert one before Servant's summon](shift.md#return-laquari-before-the-second-summon).
The Laquari example plays from the opening deal in melonDS. Call still
needs a live activation, a full replay and a check of the banishment path.
The [field-target branch](shift.md#ignore-opposing-monster-effects-for-spirit-reaper) now links from C.
The ARM test follows the marker through the graveyard transfer.
The [Servant edit](shift.md#let-reptilianne-servant-ignore-opposing-monsters)
separates the presence of another monster from the targeting reaction.
A [two-turn replay](shift.md#replay-two-normal-summons-in-melonds)
checks the presence rule in melonDS. The
[equipment replay](shift.md#keep-axe-of-despair-on-reptilianne-servant)
also covers targeting and the separate equipment check. An
[opposing Equip Spell](shift.md#allow-only-the-opponents-axe) tests the
source side and both graveyards. The [target marker](shift.md#make-servant-react-to-opposing-monster-effects)
now distinguishes opposing monster effects in a prepared position.
All three [field check entry points](code_progress.md#monster-counts-and-field-checks)
link from C. Recover the shared check at 0x021B021C
and follow an opposing monster effect through the controller.
The writer is known for 0x0EB4, but its card index is zero. Keep the
key separate from DNA Surgery until its source is established.

[Last Turn](shift.md#change-the-last-turn-lp-limit) now has a named LP limit in C.
The field controller accepts the trap at 1,500 LP in the edited link and leaves
it set in the original. Two [neighboring conditions](shift.md#change-the-fiend-comedian-deck-requirement)
and their resolvers also link from C. A [Drop Off replay](shift.md#drop-off-and-the-drawn-card)
shows the discard in melonDS. The [Fiend Comedian edit](shift.md#reverse-the-fiend-comedian-coin-outcomes)
swaps the effects of a hit and a miss. [Two five-turn replays](shift.md#replay-fiend-comedian-in-melonds)
show the change in melonDS after a hand-limit discard. The adjacent
[Last Turn resolver](shift.md#reverse-the-last-turn-discard-order)
controls which player discards first. The [target filter](shift.md#change-the-last-turn-target-filter)
can exclude the summoned defender. Ryko then wins without a battle.
Trace the remaining target masks and field state tests in the shared helper. [Changing Garnet's ATK](formats/cards.md#change-a-battle-result-with-one-atk-edit)
changes the outcome with the same signed save. Follow a choice made by
a computer opponent next.
A [deck redirect](formats/cards.md#change-narumis-opening-hand)
changes Narumi's opening hand in ARM. Her [shop duel](formats/cards.md#duel-narumi-from-the-shop)
shows the changed extra deck on turn 1 in melonDS. A [new story command](formats/rpg_ws.md#insert-a-write-before-a-wait)
grows the final scene by 16 bytes. Its variable survives the credits save
in melonDS. A [road edit](formats/race.md#widen-a-road-and-move-an-object)
now lets the ARM constructor place an object beyond the original edge.
The [opening straight](formats/race.md#drive-the-opening-straight) shows the
relocated object in melonDS. [Changing only Z](formats/race.md#move-a-patch-across-the-straight)
switches the patch to the opposite side on the original road. The ARM
contact test still triggers at the center line in both layouts.
[Moving the patch beyond the contact radius](formats/race.md#keep-the-center-line-clear)
preserves speed in ARM and puts the rider ahead at eight seconds in melonDS.
[Player controls and speed factors](formats/race.md#change-throttle-and-early-acceleration)
now link from C. The course 5 object offset and pitch share an input.
Recover the remaining speed update at 0x0217049C and test the course
5 object path in a live race.
[Toru's race](formats/rpg_ws.md#change-a-story-race)
can also start on course 2. A [seven-second time limit](formats/rpg_ws.md#change-a-story-time-limit)
ends the original race and leads through the loss dialogue to the next
day in melonDS. [The race command in C](formats/rpg_ws.md#limit-torus-race-in-c)
can select that same event by return path, course, mode and duration.
The other six direct requests retain their original settings in ARM.
[Winning by survival](formats/race.md#win-a-time-trial-by-surviving)
changes the outcome at the same deadline. The script pointer resolver,
byte fetch and absolute halfword helpers now link from C. Recover the
two remaining halfword readers and the race result exporter.
[Move the finish to row 120](formats/race.md#finish-on-the-opening-straight)
in C to reach the victory dialogue on the opening straight. Both outcomes
write story variable 8 and return to the same scene. [Record only the
win](formats/rpg_ws.md#save-a-victory-variable) with a new command before
West's line. Both paths reach the next day's save point and resume there
in melonDS. [Choose Klaus's reply](formats/rpg_ws.md#choose-a-line-by-saved-value)
by the saved value after Continue or [add a new reply in seven languages](formats/rpg_text.md#add-new-dialogue-at-home).
[Offer the player a hint](formats/rpg_ws.md#offer-a-hint-before-a-line)
and keep the original reply when they decline or cancel.
[Write the hint in seven languages](formats/rpg_ws.md#write-a-localized-hint)
and check the Spanish text and both ways to decline in melonDS.
[Keep the original and add a second line](formats/rpg_ws.md#add-a-conditional-second-line)
for the matching save. Both paths return to the map in melonDS.
[Preview all seven translations](formats/rpg_text.md#preview-a-translation-before-rebuilding)
from CSV and check the English or Spanish result in melonDS.
[Move the dialogue body and shadow](formats/rpg_text.md#move-the-dialogue-body) while keeping
the speaker name in place. [Choose either dialogue alternative](formats/rpg_text.md#choose-a-caption-branch)
without changing the player's appearance.
[Speed up story dialogue](formats/rpg_ws.md#speed-up-story-dialogue)
and compare the updates to confirmation on the same line. The caption update now links from C.
[Move the speaker and frame together](formats/rpg_text.md#move-the-speaker-frame) in both dialogue initializers.
[Recolor the bottom edge](formats/nclr.md#recolor-the-speaker-underline) independently of the dialogue box.
[Extend the right edge](formats/rpg_text.md#widen-the-speaker-frame) independently of the name position.
[Replace the speaker label](formats/rpg_text.md#hide-one-speaker-label) for a single message without changing its script arguments.
[Cite a card by ID](formats/rpg_text.md#cite-a-specific-card-in-dialogue) in a field message while retaining the scripted reward.
The field reader supports a [player alias in dialogue](formats/rpg_text.md#use-a-player-alias-in-dialogue) without editing the save.
The command reader lets you [change a dialogue color](formats/rpg_text.md#change-one-dialogue-color).
[Cap each scripted pause](formats/rpg_ws.md#shorten-pauses-inside-dialogue) or
[shorten the delay inside inserted names](formats/rpg_ws.md#speed-up-inserted-names)
while keeping the surrounding text at its scripted speed. To change
just one new translation, [set the interval in its CSV cell](formats/rpg_text.md#set-the-speed-of-one-translation).
The [West example](formats/rpg_text.md#add-a-victory-line-for-west) now
adds a line in a second group. More groups and a full lap with the
original finish remain open. [Dialogue confirmation](formats/rpg_ws.md#change-the-dialogue-confirmation-sound)
and [touch input](formats/rpg_ws.md#require-a-button-to-advance-dialogue)
now link from C. [B can speed up text without advancing pages](formats/rpg_ws.md#speed-up-text-with-b-without-advancing-pages).
The ITCM touch filter supports a [hold-to-advance example](formats/rpg_ws.md#hold-the-stylus-to-advance-dialogue).
The sampler between them remains delinked. The cue can change independently of the cursor and
character tick. The twelve [field sound commands](formats/rpg_ws.md#skip-one-sound-request-in-std03)
now link from C. The std03 example skips one request and preserves the
next cue and both waits. The [wait modes and countdown](formats/rpg_ws.md#shorten-one-wait-in-std03)
also link from C. A one-byte script edit changes the gap between the
two requests. Playback beyond the library dispatch remains open.

The [story actor save and restore path](formats/save.md#turn-the-player-on-resume)
now links from C. The player can turn on resume without moving the
other actors. A [fixed direction in bik01](formats/save.md#set-a-fixed-direction-when-resuming-bik01)
survives a second save and load in the ARM replay. Check the same
sequence after moving in the field. The [actor commands and transforms](formats/rpg_ws.md#turn-one-actor-in-bik01)
now link from C, including the Y rotation in overlay 28. Both fixed
and random placement link from C. [Moving one actor in bik01](formats/rpg_ws.md#move-one-actor-in-bik01)
or [extending the range](formats/rpg_ws.md#reach-one-actor-from-farther-away)
opens the same menu on A. The range and marker setters link from C.
[Richard's Talk reply](formats/rpg_ws.md#choose-a-reply-by-dp-balance)
can now select a new line by DP balance. The [bike shop duel table](formats/rpg_ws.md#change-the-opponent-after-richards-invitation)
selects an opponent and [win route](formats/rpg_ws.md#return-to-the-bike-shop-after-a-win)
per invitation. [Edit six prizes per board](formats/rpg_ws.md#change-a-bike-shop-prize)
and check collection on return to Richard. Recover the actor selector and
marker display and check when movement replaces a scripted turn.

## Phase 0 — Groundwork (done)

- Base ROM identified (`BYYP`) and verified against No-Intro.
- SDK fingerprints read (TwlSDK 5.4.30002, DWC 5.3, WiFi 3.3).
- Overlay load tree mapped ([rom.md](rom.md)).
- `.pac` format decoded and `tools/pac.py` written.

## Phase 1 — Round-trip build (done)

Goal: `ninja sha1` passes with every module still delinked from the original (no C yet).

1. Install Ninja and the Python requirements.
2. `tools/download_tool.py` and `tools/configure.py` (modelled on zeldaret/ph and
   gx-spirit-caller): pinned `dsd`, `objdiff-cli`, `mwccarm.zip`, `wibo`.
3. `dsd rom extract` and `dsd init`; commit `config/eur/`.
4. Fix whatever `dsd init` gets wrong until `dsd check modules` and the SHA-1 pass.
5. Generate `objdiff.json` and a progress report.

Result: `ninja` passes (dsd checks and SHA-1). Fixes are listed in [dsd_fixes.md](dsd_fixes.md).

## Phase 2 — Identify compilers and libraries (in progress)

1. Find which compiler version builds the game code, and which builds each SDK library.
   The game uses `dsi/1.x` at `-O4,s` ([toolchain.md](toolchain.md)).
   The exact release and the library compilers remain open.
2. Set up Ghidra 11.2.1 + dsd-ghidra and sync it with `config/`. Done (the workspace drives
   it without the GUI).
3. Label SDK functions: `dsd sig` signatures, the two bundled FS signatures, and manual work
   guided by NitroSDK names. The [SDK table](arm9_main.md#sdk) records
   the evidence and confidence for each name.
4. Split ARM9 main into translation units (`delinks.txt`): SDK, MSL runtime, game. The game
   code ends at 0x020310e4 ([arm9_main.md](arm9_main.md)); the library ranges are still rough.

## Phase 3 — Game code

1. SDK headers written by hand from what the binary shows (`libs/*/include/`).
2. All game code of ARM9 main (0x02000c5c-0x020310e4), in contiguous stretches, one source file
   at a time. Work includes archives, decks, scripts, cards and saves
   ([arm9_main.md](arm9_main.md)). Fifty-one [card panel functions](arm9_main.md#card-information-panel)
   link from C. Tests cover three layer pairs, four link modes, card changes,
   queued pictures, cursor changes and page turns through the overlay 8 caller.
   [Name and indicator checks](arm9_main.md#card-names-and-page-indicators)
   compare Japanese reading pixels, [description palette indices](arm9_main.md#description-palette-indices),
   line breaks, background tiles and sprite attributes. The [icon replay](arm9_main.md#card-panel-icons)
   follows 74 Duel2D paths through the PAC lookup, LZ decoder and CPU
   transfers. [Move both stat icons](arm9_main.md#move-the-atk-and-def-icons-in-a-duel)
   and check their pixels alongside the unchanged numbers in melonDS.
   [Reverse ATK and DEF](arm9_main.md#show-def-before-atk-in-card-selection)
   on the upper screen while keeping the trade list intact.
   The [statistics check](arm9_main.md#card-panel-statistics)
   follows all three calls from the card update and checks the background
   tiles and [text pixels](formats/fw_font.md#itcm-glyph-drawing) for all 4,305 cards.
   The [fragment check](arm9_main.md#description-fragments) follows
   all 992 marked descriptions from the CID through the original lookup
   with and without a loaded index. The [draw replay](arm9_main.md#card-description-pages)
   checks 68 monster headings and 117 pages across both display modes.
   Eight glyph and cache helpers, seven [font loaders and helpers](arm9_main.md#font-sheet-loaders)
   and sixteen [text page helpers](arm9_main.md#text-page-helpers) link from C.
   The [drawing code](arm9_main.md#text-drawing-passes) adds 13 text
   entry points and 14 functions for glyph callbacks, Korean expansion
   and spacing. Ten [measurement, line break and resume functions](arm9_main.md#text-measurements-and-line-breaks)
   and the [shared renderer](arm9_main.md#text-layout-and-wrapping) now
   link from C. The [three LCFont readers](formats/lcfont.md#drawing-into-tiles)
   and the Korean row shift add 7,508 bytes of linked code. The three
   LCFont blitters add another 2,566 bytes, closing the gap between
   0x02003568 and 0x02003F70. The seven [ITCM blitters](formats/fw_font.md#itcm-glyph-drawing)
   now link from C as well. The [game formatter and its helpers](arm9_main.md#formatted-output)
   extend the continuous block to 0x02007D24. All 20 references match.
   The linked checks cover [argument loads](arm9_main.md#formatter-arguments)
   through three SDK wrappers, [all ten conversion table entries](arm9_main.md#formatter-dispatch),
   truncation and the three arithmetic calls for decimal digits.
   The [five 64-bit runtime entries](arm9_main.md#64-bit-integer-arithmetic)
   stay in their original objects.
   All 39 [Slot-2 serial and KT_NET_SIO entries](arm9_main.md#slot-2-serial-link)
   have behavioral names and execute in the linked check. They remain
   in the original objects pending evidence of their origin. The
   [frame task manager](arm9_main.md#frame-task-manager) links from C
   through 0x02009A78. Its four registration callers run with the game
   heap. The [next nine Thumb functions](arm9_main.md#ad-hoc-wireless-helpers)
   belong to the ad-hoc path. With simulated replies, the
   [parent](arm9_main.md#parent-startup-and-peer-events) and
   [child](arm9_main.md#child-discovery-and-selection) reach the
   same request 14. The check covers both ports, both shutdown paths
   and [task retirement](arm9_main.md#connection-and-task-retirement).
   [Three game units](arm9_main.md#ad-hoc-game-code-in-c) link from C.
   All 110 wireless functions before 0x0200CA40 have behavioral names.
   [Registration and recovery](arm9_main.md#task-registration-and-error-recovery)
   cover both roles. Two more units implement the [send and receive
   queues](arm9_main.md#link-message-queues). Paired ARM instances deliver
   a control assignment, and the serial reader joins two fragments.
   Three more units schedule peers, queue messages and filter recipients.
   [Restrict assignments to the addressed peer](arm9_main.md#accept-only-addressed-assignments)
   and check whether live senders can ever supply target 4.
   [Change the exact-capacity check](arm9_main.md#preserve-unread-messages-at-exact-capacity)
   to preserve unread messages. Check if live traffic can fill the ring
   or reach the empty-mask case after reset. [Redirect a duel broadcast](arm9_main.md#route-one-duel-message-to-a-single-peer)
   and [filter duel replies](arm9_main.md#ignore-invalid-duel-replies)
   in overlay 7. [Skip the rematch](arm9_main.md#skip-rematches-in-link-mode-2)
   from main and check the initial invitation separately in ARM.
   [Shorten the rematch wait](arm9_main.md#shorten-the-rematch-deadline)
   from 600 updates to 300 and check simultaneous replies.
   [Shorten confirmation](arm9_main.md#shorten-the-choice-confirmation)
   from 40 updates to 24 while preserving B and single-button notices.
   [Replace one starter card](formats/cards.md#change-a-starter-card)
   and check both saved decks and the resulting collection.
   [Follow the saved deck into a duel](formats/cards.md#follow-a-starter-into-a-duel)
   with a fixed turn and shuffle seed in the shop script.
   [Borrow Narumi's deck](formats/cards.md#borrow-narumis-deck-for-one-duel)
   while preserving both player decks and Salida's setup.
   [Change the opponent for one campaign invitation](formats/rpg_ws.md#change-the-opponent-after-wests-invitation)
   without changing the map dialogue or the other duel.
   [Grant Spore for a draw](formats/rpg_ws.md#award-spore-on-a-draw-with-west)
   while keeping the result and Nico's next invitation.
   [Set starting DP](formats/save.md#change-starting-duel-points) and
   compare New Game with Continue from an earlier save in melonDS.
   [Cap download counters](formats/save.md#limit-downloaded-duel-results)
   in overlay 7 and reload two records from a simulated cartridge.
   [Change the main menu limit](formats/save.md#change-only-the-main-menu-limit)
   independently in overlay 18. Check the original limit in the other dialog.
   [Recolor](shift.md#change-the-main-menu-save-color) or
   [dim the save background](shift.md#dim-the-main-menu-save-pulse) while
   keeping the button colors and story data intact on first Continue.
   The [profile Wi-Fi notice](shift.md#move-the-profile-wi-fi-notice)
   has a separate vertical offset. The ARM check covers all seven languages.
   The English preview uses a prepared boot. Reproduce status 3 naturally.
   [Follow a filtered download](formats/save.md#how-a-list-selection-becomes-a-request)
   to the save request in overlay 7 and [separate coded records](formats/save.md#keep-coded-downloads-separate)
   in both dialogs. [Hide marked opponents](formats/save.md#hide-marked-opponents)
   while preserving the four-player partner and profile selection.
   [Replace one card for the duel](formats/save.md#change-one-card-for-the-duel-only)
   and check both opening hands and the saved decks in ARM. Compare
   the first AI action at minimums 18 and 19 on the same edited hand.
   [Give the download a priority card](formats/save.md#give-one-downloaded-opponent-an-extra-priority-card)
   and check which monster reaches the hand after the search.
   [Reset one download's counters](formats/save.md#reset-one-downloads-counters)
   on a table refresh. [Change a row label](formats/save.md#show-a-temporary-download-alias)
   through the drawing queue. [Reapply it on redraw](formats/save.md#reapply-an-alias-on-redraw).
   [Move one opponent to the top](formats/save.md#list-one-opponent-first)
   while preserving each request. [Protect a saved opponent](formats/save.md#protect-a-saved-opponent)
   or replay a supplied response through save reload. The provider
   event and dialog choices still need an independent in-game check.
   Up reaches index 31 with 32 supplied records. Check what occupies the
   memory after the map and whether a live list ever fills all 32 rows.
   [Reject conflicting peer imports](formats/save.md#reject-conflicting-peer-imports)
   or [protect a code owner](formats/save.md#protect-the-owner-of-a-peer-code)
   in overlay 6. [Clear unused main cards](formats/save.md#clear-unused-cards-on-peer-import)
   in saved decks. [Set the minimum space for a new identity](formats/save.md#require-more-space-for-a-new-peer)
   and check the separate profile commit with and without a connection
   context. [Keep a spare block when adding type 3 records](formats/save.md#leave-space-after-saving-peer-records).
   [Save a peer rename on close](formats/save.md#save-peer-name-changes-on-close).
   [Keep the received options in the mode 2 list](arm9_main.md#keep-received-peer-options).
   [Clear outgoing options in both modes](arm9_main.md#clear-outgoing-profile-options).
   Identify the effect of each option and verify wireless delivery.
   Identify the trailer and test long messages.
   The local profile sends zero. The receiver accepts a
   supplied nonzero code. Check live traffic. [Follow the result request](formats/save.md#skip-capped-results-in-the-main-menu)
   into overlay 18 and skip a capped write. Reproduce the full duel and
   return without supplying the final state.
   [Keep the previous trophy value](arm9_main.md#keep-the-trophy-value-on-a-decline)
   on a decline and check both display engines. Next, recover the
   inner queue reader and check the rematch prompt, trophy digits and
   departure notice in a live session.
   Verify the wait after a failed scan and
   retirement with two live peers.
   Check whether long words can exceed a page in play.
   The [overlay 8 replay](arm9_main.md#overlay-8-page-turns) verifies
   the text and prompt palettes through two wraps. Next, check the
   other scene callers and screen composition in play.
   `CardInfo_DrawPanel`, the card update and the translucent quad
   renderer remain delinked.
3. [Code ownership](code_progress.md) covers the main game and library
   ranges and [43 transition callers](code_progress.md#transition-callers) across 23 overlays.
   The map includes [55 title functions in overlay 31](code_progress.md#overlay-31-title-menu).
   The [transition writer and consumer](code_progress.md#overlay-16-transition)
   and [frame helpers](code_progress.md#main-frame-helpers)
   in main link from C through the [palette gradients](formats/ntbg.md#edit-colors),
   [sprite buffers](code_progress.md#sprite-buffers), [touch input](code_progress.md#touch-input)
   and [startup through lid handling](code_progress.md#interrupt-setup-and-duel-records),
   including all six BG3 palette steps. The [frame queues](shift.md#frame-queue-processing)
   and [main loop](shift.md#main-loop) lead into the
   [heap helpers](code_progress.md#heap-routing-and-cleanup), linked
   through 0x020165AC. [Heap setup and overlay loading](code_progress.md#overlay-loading)
   link from there through 0x02016848, including both request tables
   and file table buffer. [Localized file loading](code_progress.md#localized-file-loading)
   and substring search now meet the transition pair at 0x02016CF4.
   The [sorted array search](code_progress.md#sorted-array-search)
   closes the gap between display reset and duplicate removal. The
   [story duel setup](code_progress.md#story-duel-setup) now joins the
   [little-endian readers](code_progress.md#little-endian-readers) to
   the post-duel handlers.
   The [post-duel modes and deck pairs](code_progress.md#post-duel-modes-and-deck-pairs)
   now link from C, as do the [duel model overlays](code_progress.md#duel-model-overlays)
   and [sound wrappers](code_progress.md#sound-initialization-and-timer).
   The [profile weights and status reader](code_progress.md#duel-profile-weights-and-status-reads),
   [portrait orientation](code_progress.md#portrait-orientation),
   [tile loaders and NPC IDs](code_progress.md#portrait-tiles-and-npc-ids)
   and [duelist records](code_progress.md#duelist-records) now join
   the deck list, deck and [player slot units](code_progress.md#player-slots).
   The [partner and opponent setters](code_progress.md#partner-and-opponent-slots)
   and [duelist transfers](code_progress.md#duelist-transfers) connect
   these units to the duel setup routines. The continuous run from
   0x02014FF0 to 0x0201D9B4 includes [story modes 8 and 9](code_progress.md#story-modes-8-and-9),
   [link duel setup](code_progress.md#link-duel-setup),
   [duel round progression](code_progress.md#duel-round-progression),
   [starter decks and display names](code_progress.md#starter-decks-and-display-names),
   [duelist colors](code_progress.md#duelist-colors),
   [participant and status lookups](code_progress.md#deck-participants-and-opponent-status),
   [link duel messages](code_progress.md#link-duel-messages),
   [mode 5 target cards](code_progress.md#mode-5-target-cards),
   [deck limits](code_progress.md#deck-limits),
   [save variables](code_progress.md#save-variables),
   [display targets](code_progress.md#display-targets),
   [NTBG block lookup](code_progress.md#ntbg-block-lookup),
   [palette and screen transfers](code_progress.md#palette-and-screen-transfers),
   [NTBG graphics loading](code_progress.md#ntbg-graphics-loading),
   [NTTX texture loading](code_progress.md#nttx-texture-loading),
   [NTBG tile expansion](code_progress.md#ntbg-tile-expansion),
   [tile copies and cell rendering](code_progress.md#tile-copies-and-cell-animation)
   and [cell resources](code_progress.md#cell-resources-and-palette-uploads).
   It covers 244 functions and 1,485 text relocations. The
   [overlay 38 check](shift.md#item-graphics-in-overlay-38) follows item
   selection through both transfers and release. Eight [save and Wi-Fi
   notice functions](code_progress.md#save-and-wi-fi-notices) link from
   C at 0x0201DC34–0x0201E08C. The preceding 640-byte drawing function
   still uses its original object. Check the tile pointer reload in
   both branches before joining it to this unit. Fourteen [script background
   functions](code_progress.md#script-backgrounds) link from C. Match
   the control writes in `ScriptBg_Configure` at 0x0201E678 before
   merging the two units. The [type 4 replay](shift.md#script-backgrounds-on-both-engines)
   now checks all eight control writes and loads two backgrounds through
   the PAC index and queue. Check a running scene with pending loads next.
   All 21 [script sprite functions](code_progress.md#script-sprites)
   now link from C. The [sprite replay](shift.md#script-sprites-on-both-engines)
   checks item26 on both engines and reaches 44 release commands in
   overlay 8. All 44 release single OBJs. Check for other encodings
   and trace cell borrowers through deletion in a running scene.
   The [0xA81 replay](formats/rpg_ws.md#commands-0xa81-and-0xa82)
   covers mode 1, kinds 3–5 and modes 5–9. It still intercepts the loaders.
   Exercise the whole path through deck loading and display in a duel.
   `ninja code-progress` reports
   the remaining unclassified code separately. Map the other overlays
   and ITCM before computing a game-wide percentage.
4. Decompile the game overlays, including duel logic in overlays 3 and 5.
   Overlays 2 and 16 now link entirely from C. Overlay 1 has three complete units.
   The [startup sequence](code_progress.md#overlay-2-startup-logos) in
   overlay 2 includes setup for both displays, the logo loader and all
   stage transitions. The first ten [display functions](code_progress.md#overlay-0-display-effects)
   and the two [Flash file callbacks](code_progress.md#overlay-0-flash-file-callbacks)
   in overlay 0 link from C. Finish the update loop at 0x02141BE4.
5. Name and document as we go; every claim in `docs/` cites how it was checked.

## Phase 4 — Shiftable build (in progress)

1. Done for main and overlay 1. [The shift test](shift.md) grows four sections, checks
   the linked references and packages a ROM. A separate mod link accepts new data sections
   in compiled units. Both paths reached the country selector in melonDS.
2. Static tests cover independent growth of overlays 3 and 5. Exercise the
   transitions in a duel and test growth inside the other overlays.
3. [Overlays 47 and 49](shift.md#separate-overlays-47-and-49) now grow
   independently and together in three static tests. The 37 ambiguous
   loads have individual owners. Test both load paths in melonDS.
4. [The overlay 2 transition](shift.md#follow-the-transition-from-overlay-2-to-16)
   has eleven test layouts. An isolated ARM test checks all four title
   exits. Buttons and touch select Wi-Fi or [New Game](shift.md#new-game).
   Wi-Fi leads to 6 and 0, then back to 28 and 31. New Game runs profile
   setup, the 42-country selector and all eight [home region lists](shift.md#home-region)
   in 13. It continues through [gender selection and name entry](shift.md#gender-selection-and-name-entry)
   and [appearance confirmation](shift.md#appearance-and-confirmation).
   All eight stages run through the request for overlay 18 on ten routes.
   The button route reaches [main menu initialization](shift.md#main-menu-initialization)
   in overlay 18 with its edited profile. Replays cover [dialogs and two direct exits](shift.md#main-menu-input-and-exits)
   with buttons and touch. Keyboard, drawing and save writes are stubbed.
   Overlay 18 now builds the [text and frame layout](shift.md#move-the-main-menu-save-text)
   from C. A separate melonDS check follows the English unlock notices,
   the shifted save text and the profile write on first Continue.
   The [menu destinations](shift.md#main-menu-destinations) run both
   dispatchers with controlled stage results, covering 14 routes in 31
   and the return from 35. Four combined layouts
   [match the first save in melonDS](shift.md#runtime-checks-and-limits).
   The [six submenus](shift.md#main-menu-submenus) expose 25 actions
   after setup. A synthetic profile exercises all 34 through 33 requests
   and a [tutorial selector](shift.md#tutorial-selection). All 25 lessons
   reach the [duel dispatcher](shift.md#tutorial-duel-dispatch) in overlay 3,
   dispatch 29 temporary setup graphics files to 33 targets and load their field.
   The [duel start replay](shift.md#tutorial-duel-start) checks two more
   backgrounds in seven languages and 69 isolated update and draw pairs
   through the BG3 reset. The test then drains the initial queue and
   releases the remaining buffers on exit.
   Stage 2 resumes all 18 scripts after the [first dialogue](shift.md#tutorial-frames-and-first-dialogue)
   and checks both buttons against the linked text layout. In all seven
   languages the replay also jumps to record 38 of the first script,
   advances message 20 with Right and dismisses its second page with A.
   A separate run uses touch input for both actions and checks the border
   tile map, button highlights and cancellation on release outside.
   For 15 scripts, a simulated A press
   activates a choice through the linked input handler. The test checks
   the fade on every frame and compares the restored BG3 palette, map and tiles.
   The test also compares both button graphics at the SDK transfer calls
   and checks every tile written by the draw and erase routines.
   The [sprite replay](shift.md#tutorial-dialogue-sprites) checks cursor
   animation and the card state icon in message 469 in all seven languages.
   The [OAM replay](shift.md#tutorial-oam-transfers) runs both managers
   through allocation, submission, transfer and reset. The linked
   [timer draw](shift.md#duel-timer-sprites) leaves the main cursor and
   icon slots unchanged with up to 14 controlled sub-engine objects.
   The [BG0 control replay](shift.md#tutorial-bg0-controls) checks nine
   map entries after the dialogue with two controlled selection values.
   The [next draw](shift.md#duel-rotations-and-side-markers) sets two
   main OAM matrices and updates the BG0 markers in controlled cases.
   The [six phase buttons](shift.md#duel-phase-buttons) now load their
   cells and animations from the linked PAC. Replays check hit boundaries,
   animated submissions and the main OAM upload with controlled selections.
   [Phase selection and playback](shift.md#phase-selection-and-playback)
   now cover the duel's availability mask, tutorial restrictions and
   two-byte action records for both players on a controlled field.
   [Phase command dispatch](shift.md#phase-command-dispatch) follows
   both players from phase 2 to 3 or 5 through the queue and replays
   the other side's response. [Phase notifications](shift.md#phase-display-notifications)
   now cover the banner, player switch and return to idle. The
   [duel file tables](shift.md#duel-file-tables) supply both indirect
   banner loads with overlay 47 dispatch simulated. The HUD replay
   covers the first player display and a subsequent switch.
   [Response scans](shift.md#phase-response-scans) reach the battle
   query or the [next player's draw request](shift.md#draw-phase-after-a-turn-change)
   on an empty field. The latter covers the opposing banner, its two
   timers and the different live and playback responses. The live
   [draw prompt](shift.md#draw-icon-and-deck-selection) checks the
   localized icon, English fallback, cursor and both field masks.
   The [deck tap and draw test](shift.md#deck-taps-and-card-transfer)
   checks both players, the last card, an existing hand and the empty
   deck result. The [field effect replay](shift.md#resolving-the-field-effect)
   follows opposing slots 0 and 4 through command 0x35 and the new
   slot 11 record. Both paths reach the next Main Phase 1 request after
   the Standby and Main banners. The [phase cursor test](shift.md#phase-cursors-and-main-phase-2)
   selects End after a draw and follows Battle through Main Phase 2
   with live input and playback. The [command replay](shift.md#battle-and-end-commands)
   checks the Battle field writes and both players' lists at End.
   The [turn banner](shift.md#turn-change-banner) runs in seven languages
   through the 64-update wait before Draw. The first [field check prompt](shift.md#field-check-prompt)
   follows notification 54 through localized text and both buttons.
   The [inspection test](shift.md#leaving-field-inspection) records Yes,
   exits the empty field with B and declines on return. The [next two
   prompts](shift.md#response-order-after-the-banner) go to the active
   player and then the opponent. Playback of all ten actions reaches
   the Battle query or the queued turn change. The [draw prompts](shift.md#draw-and-effect-prompts)
   cover both players through Standby, including the extra pair during
   The World. The [effect animation](shift.md#field-effect-animation)
   checks both field slots, the centered card and 77 busy polls.
   [Notifications 51 and 52](shift.md#effect-chain-selection) track the
   source through both responses. A separate two-level test covers the
   number tiles when the display changes from mode 4 to mode 5.
   The [field position lists](shift.md#field-position-lists) cover
   notifications 42–47, ring wrap, selection and both mode 7 animations
   through resource release. The [movement replay](shift.md#field-movement-and-command-waits)
   follows notification 26 on both sides through the next indexed
   removal. It isolates 52 display records and views 11 and 12. With
   drawing enabled, both OAM uploads agree with the predicted objects
   and poll 26 clears on the same ninth update as without drawing.
   The [thumbnail replay](shift.md#field-card-pictures) checks the
   four card backs, cache replacement, palette uploads and face-up
   OAM attributes against the linked transfers. The [hand preview
   replay](shift.md#hand-card-previews) follows the frame, type 3 picture
   request and both palette fades through their separate queues. It
   checks replacement, rejection and release order. On rejection the
   game still updates the cached CID. Eleven [hand and field functions](code_progress.md#overlay-3-hand-records)
   link from C. The [arrow threshold](shift.md#show-arrows-with-six-cards)
   can change independently of the visible card count. You can [move both arrows](shift.md#move-the-hand-arrows)
   with their touch targets and pressed images and [adjust how often
   they repeat](shift.md#slow-down-hand-scrolling). The
   [hand replay](shift.md#hand-edits-and-input) checks
   field transfers, token exclusion, reveal masks, positions, touch
   boundaries and BG0 markers on both sides. With ten cards per player
   it follows touch and D-pad input through cursor wrap, scrolling and
   the selection masks from both viewpoints. The [selection tests](shift.md#hand-selection-and-playback)
   compare automatic and manual prompts, release on allowed and blocked
   cards, and replay the recorded action for both players. The eight
   direct type 7 calls use four field predicates. [Fengsheng Mirror](shift.md#choosing-a-spirit-monster)
   opens type 8 and accepts a Spirit from either hand depending on
   Mystical Refpanel. Commands 40, 62 and 83 run through hand and
   graveyard updates. Four [hand requests](../src/ov003/duel_hand_request.c)
   link from C. The [Mirror edit](shift.md#keep-an-open-hand-revealed-after-fengsheng-mirror)
   delays closing an open hand until the next update in a staged ARM test.
   Finding that temporary opening in a normal duel remains open.
   The [continuous reveal rules](shift.md#change-which-card-reveals-both-hands),
   visibility commands, update and shuffle request now link from C.
   The shuffle handler still uses the original object.
   The tests check eight hand costs and follow
   [Machina Cannon](shift.md#paying-for-machina-cannon) through
   one to three payments, position selection with the D-pad and A,
   automatic placement and manual selection in all five monster zones.
   The field draw runs after the type 37 notice. The test checks the
   pointer, ring and five animated markers through press, cancellation,
   release and fade, including both OAM transfers and resets. Both input
   methods produce identical records for both players in seven languages.
   Simulated input and playback agree on hand contents, graveyard
   digits, field movement, icon reloads and 800 ATK per payment.
   Each payment waits for field movement. The summon waits for view 1
   through the handoff from effect 6 to effect 19. The test checks the
   43 draws of Effect017 and the final background restoration. The
   [draw replay](shift.md#field-and-effect-in-one-frame) runs the linked
   timer, effect, idle dialogue, BG0 and field calls on all 51 ticks of
   command 44. It checks transient BG0 writes, timer queries, thumbnails,
   markers, stat tiles, rotation indices and both OAM transfers in 62
   summons per build. The [input and clock checks](shift.md#summon-controls-and-countdown)
   follow touch release, cancellation, SELECT and eight running countdowns.
   The [expiry check](shift.md#overall-duel-clock-expiry) follows
   the opening queue and first timeout request in four modes.
   The [opening draw](shift.md#opening-draw-and-clock-request) checks
   the ten cards, command 9 and notification 65 in mode 1. The
   [timeout test](shift.md#duel-timeout-notices) draws message 396,
   checks the wait and resumes the turn. Both mode 2 setups reach
   399 and the next turn. Command 9 also draws 397 from a supplied
   action and 398 from a supplied command in seven languages. Two
   [isolated instances](shift.md#linked-duel-notices) exchange both
   notices. An early reply allows the first turn step only after
   the local window closes. Duplicate replies and changes in the
   reported player count have separate controls. A [frame replay](shift.md#duel-exit-after-a-player-count-change)
   checks stage 2 through the transition to stage 3 with missing,
   simultaneous and late replies. The [stage 3 check](shift.md#duel-cleanup-and-return-to-setup)
   follows cleanup through the [replay prompt](formats/game_text.md#replay-save-prompt)
   or a switch to the next pair of overlays with eight card buffers and
   both GAME tables. The [replay check](shift.md#duel-cleanup-and-return-to-setup)
   drives the buttons, touch and timeout, reads back the type 5 list
   and follows the low-space prompt into physical overlays 1 and 43.
   All three return paths load FW sheets and set the profile language.
   The [space management menu](shift.md#replay-space-management)
   checks six categories and the requested space in link modes 1–3.
   It follows button and touch input to the replay list request or
   back to setup. The [overlay 46 list](shift.md#replay-list-in-overlay-46)
   loads zero, six and seven records and checks scrolling and exit.
   The [deletion check](shift.md#replay-deletion-and-return-to-the-duel)
   follows the pending save through overlays 43 and 3. It verifies
   both rollback and replacement on a fresh load. The [timer check](shift.md#replay-timer-expiry)
   follows expiry in the manager and list, including the last tick
   that can cancel a deletion. [Starting playback](shift.md#starting-a-replay-from-the-list)
   follows three copies through mode 13 and the overlay 3 load.
   The [deck check](shift.md#recording-and-reading-replay-decks)
   records two or four decks, reloads the cartridge and replays
   two phase changes. The [first turn check](shift.md#first-replay-actions-and-the-end-of-the-log)
   follows a recorded surrender to the result, tests the padding at
   the end of the log and identifies the turn code for 397 and 398.
   The [five-turn check](shift.md#five-turns-and-the-duel-clock)
   follows expiry, two discards, Extra Turns and sudden death.
   [List choices](shift.md#recorded-list-choices) cover single and
   multiple rows, an empty list answer and a CID. The [Last Turn check](shift.md#last-turn-and-the-replay-result)
   follows a packed request through ten discards, selection, placement
   and the End Phase result on both controllers. A [second-turn battle](shift.md#last-turn-with-a-defender)
   sets the trap from the hand, tests the 1000 LP threshold, activates
   it after the draw and covers wins for both sides and a draw.
   The [melonDS check](shift.md#playing-five-turns-in-melonds)
   plays the five-turn recording to the result and returns to the list.
   [Last Turn playback](shift.md#last-turn-playback-and-lp-in-melonds)
   covers the attacker's win at the original and modified limits,
   the defender's win and draw at the original limit, and the difference
   between the engine and displayed LP.
   Record a duel using the emulator controls and check the timed return.
   Verify the timeout, other effects and both cards in play.
   Check whether a full queue is reachable in play. The producer of
   notification 46 is still unknown.
   Verify attacks, playable responses and a full turn in game.

## Phase 5 — Editable data (in progress)

1. Done for binary members. [The PAC writer](formats/pac.md) rebuilds each archive
   from the extracted files. `ninja pac-sha1` verifies the resulting ROM.
   The [linked index check](formats/pac.md#verify-the-linked-index-cache)
   verifies all member offsets and sizes, including nested archive paths.
   [`RomFile_Lookup`](../src/main/pac_init.c) and all four [cache objects](formats/pac.md#cache-storage-and-replacement)
   link from C. Match the loader `Pac_GetIndex` and block allocator
   `Pac_TakeBlock` next. Preserve the [cache snapshots](formats/pac.md#cache-checks)
   across the archive sweep and full-pool replacement.
2. [Card properties](formats/cards.md#edit-card-properties-in-csv),
   [pack slots and passwords](formats/cards.md#edit-pack-slots-and-card-passwords),
   [genres and links](formats/cards.md#edit-genres-and-links) can be edited in CSV.
3. [Card names and descriptions](formats/cards.md#edit-card-names-and-descriptions)
   can be edited in JSON Lines for all eight language suffixes.
4. [All 305 decks](formats/cards.md#edit-decks) can be edited in JSON Lines.
   The [253 filename references](formats/cards.md#deck-filename-index)
   rebuild from CSV. ARM9 checks cover the referenced decks and 49 pairs.
   The [opening hand check](formats/cards.md#change-narumis-opening-hand) covers
   two story encounters. The shop test reaches turn 1 against Narumi and
   [Salida Noula](formats/cards.md#change-salida-noulas-deck-in-the-shop).
   [Select the route after a win](formats/rpg_ws.md#return-to-the-shop-after-a-win)
   and check Salida's reply and next menu in melonDS. Overlay 42 now
   links the [level and hint rules](formats/rpg_ws.md#change-the-memory-game-level-and-hints)
   from C. [Change a prize](formats/rpg_ws.md#change-a-memory-game-prize)
   and check both opponents' rewards in ARM. The [collection check](formats/rpg_ws.md#save-a-prize-after-a-match)
   follows a pair through surrender and a field save in melonDS.
   [Change the multiplier in C](formats/rpg_ws.md#change-the-memory-reward-multiplier)
   alongside the prize CSV and verify both edits in the saved collection.
   [Advance to another board](formats/rpg_ws.md#clear-a-memory-board-after-two-pairs)
   after three pairs or shorten the round to two.
   [Move the Surrender Card](formats/rpg_ws.md#place-the-surrender-card-and-save-the-next-board)
   and check the second board in a field save after clear 100.
   [Resume it after another win](formats/rpg_ws.md#resume-the-saved-board-after-another-duel)
   and [show three hints](formats/rpg_ws.md#give-a-new-board-a-three-card-hint).
   [Disable blinking](formats/rpg_ws.md#keep-memory-hints-visible-between-ticks) without changing the countdown.
   ARM checks each draw and melonDS samples the visible tiles.
   [Reverse the tile entrance](formats/rpg_ws.md#reverse-the-memory-tile-entrance)
   while keeping the pair positions and saved prize unchanged.
   [Save the second payout](formats/rpg_ws.md#save-the-second-payout)
   and compare the entire collection after clears 100 and 101.
   [Replace an extra try with a single-card hint](formats/rpg_ws.md#give-a-new-board-a-single-card-hint)
   while preserving pending layouts. [Change the Present 2x Card payout](formats/rpg_ws.md#change-the-present-2x-card-payout)
   and verify the saved count with and without the tile. [Build the ×3 badge](formats/rpg_ws.md#match-the-badge-and-captions-to-a-triple-reward)
   with the English and Spanish captions. Check other languages and factors separately.
5. [All six Forbidden and Limited Lists](formats/cards.md#edit-a-list)
   can be edited in JSON.
6. [LZ10 and LZ11 members](formats/pac.md#edit-compressed-members) can be
   edited as uncompressed binaries.
7. [NCLR palette colors](formats/nclr.md) can be edited in CSV for all
   1,661 palettes.
8. Indexed PNG sheets cover all 1,660 [NCGR tile sets](formats/ncgr.md)
   and the two images in the [NCBR activation icon](formats/ncgr.md#edit-the-activation-icon).
9. [Palette CSVs](formats/ntbg.md) cover 4,453 NTBG members, 49 NTTX
   textures and seven standalone NTPL palettes.
10. [NTBG background maps](formats/ntbg.md#edit-background-maps) can be
    edited in CSV for 3,897 members.
11. [Background tile sheets](formats/ntbg.md#edit-background-tiles) expose
    the 684,210 tiles of those maps as indexed PNGs.
12. [Object sheets](formats/ntbg.md#edit-object-tiles) expose all 30,851
    tiles of 555 NTBG object members.
13. The [mapless bitmap](formats/ntbg.md#edit-the-mapless-background)
    completes PNG support for all 4,453 NTBG members. In-game display
    still needs verification.
14. [Indexed texture PNGs](formats/ntbg.md#edit-indexed-textures) cover
    the 26 NTTX files in formats 1, 3 and 4.
15. [4×4 texture indices and block tables](formats/ntbg.md#edit-4x4-textures)
    cover the remaining 23 NTTX files in format 5.
16. [Small card pictures](formats/cards.md#edit-small-card-pictures)
    are editable as 4,306 indexed PNGs and one palette CSV. The build
    generates a new offset table when compressed sizes change.
17. [64×64 card pictures](formats/cards.md#edit-64x64-card-pictures)
    are editable as 4,306 indexed PNGs with individual palette CSVs.
    Changing a tile's palette bank updates its map entry and DFPL byte.
18. [NSCR screen maps](formats/nscr.md) expose 209,920 cells in 271
    CSVs and check their companion NCGR and NCLR files.
19. [NARC archives](formats/narc.md) rebuild from 560 individual model
    and animation files across 211 compressed containers.
20. [NCER sprite cells](formats/ncer.md) expose 47,089 objects in
    1,390 CSVs and validate their bounds against NCGR or NCBR graphics.
21. [NANR animations](formats/nanr.md) expose 22,421 frames in 6,712
    sequences and rebuild shared transform data from individual frame edits.
22. [NMCR and NMAR](formats/multicell.md) support editing 1,028 sprite
    placements and 532 frames across 158 pairs of files.
23. [Text duel questions](formats/ydq.md) rebuild 54 tutorial scenarios
    and one puzzle from UTF-8 files with card ID checks.
24. [Binary puzzles](formats/ydq.md#edit-a-binary-puzzle) rebuild all
    16 YQ records from JSON with editable field slots, card lists and actions.
25. [Tutorial dialogue](formats/tutorial.md) rebuilds 730 messages in
    each of seven languages from UTF-8 JSON Lines files.
26. [Lesson commands](formats/tutorial.md#edit-lesson-commands) rebuild
    18 scripts from CSV with checks for dialogue, card and label references.
    All 79 members of `tutorial.pac` now have editable sources.
27. [RPG messages](formats/rpg_text.md) rebuild 581 pairs of indexes
    and text files from 90,671 editable entries in seven languages.
    The writer checks [230 system names](formats/rpg_text.md#dialogue-names)
    found at 5,945 script calls. Two debug entries have longer originals.
28. [Game messages and duel dialogue](formats/game_text.md) rebuild
    69,034 slots across 16 tables, including three special card names.
29. [Pack names and descriptions](formats/cards.md#edit-pack-names-and-descriptions)
    rebuild all 21 pack text files and document the 15 names shared with the deck list.
30. [Talk messages](formats/talk.md) rebuild 35,084 messages in seven languages
    along with their indexes, categories and duplicate groups.
31. [Japanese RPG script message lists](formats/rpg_mes.md) rebuild
    all 97 compressed lists, including 325 records across four scripts.
32. [RPG script containers](formats/rpg_ws.md) rebuild all 97 scripts
    with editable immediate operands, branch targets and binary data.
    [Wait calls](formats/rpg_ws.md#insert-a-write-before-a-wait) accept one new
    variable assignment each. The editor lists 3,513 sites.
    [Background tables](formats/rpg_ws.md#edit-background-names) expose
    197 literal names in 95 scripts. Both file modes resolve all 100
    distinct resource sets in the linked dispatcher.
33. [RPG resource paths](formats/rpg_ws.md#edit-resource-paths) expose
    31,378 path occurrences for editing at their original data offsets.
34. [RPG reference checks](formats/rpg_ws.md#check-paths-in-the-rebuilt-rom)
    compare script paths and candidate resources in two ROMs.
    The [linked replay](formats/rpg_ws.md#replay-file-requests) checks
    1,489 distinct names and follows ten ambiguous command 0x31C references
    to the actor animation request. [Command 0x550](formats/rpg_ws.md#sprite-requests-for-command-0x550)
    loads 179 complete sprite sets with controlled inputs. Two arguments in
    `debug_map_o` select different archives. [Command 0x400](formats/rpg_ws.md#backgrounds-for-command-0x400)
    loads all four `std04` background rows. A combined script and map edit
    reached the palette and tile requests and the sub BG3 map in Unicorn.
    [Command 0x380](formats/rpg_ws.md#multicells-for-command-0x380)
    loads 14 multicell sets from 22 script arguments. The replay checks
    node placement, sequence choice, duration and unload.
    The [title loader](formats/nclr.md#title-copyright-palette) takes
    a separate path through `RPG2D_TI`. Both copyright callers pass the
    edited colors to [bank I](formats/nclr.md#title-palette-memory).
    [Title bike](formats/multicell.md#title-bike)
    replays cover both copies, their first draw and separate work buffers.
    The [localized label replay](formats/multicell.md#localized-title-labels)
    checks 27 sets and stops at the missing Korean Wi-Fi request.
    Spanish New Game edits reach the palette transfer and both animation
    states. The [wing and wireless icon](formats/multicell.md#selection-wing-and-wireless-icon)
    complete the nine loads. The [menu draw replay](formats/multicell.md#title-menu-draw-order)
    follows all three call sequences through the copyright draw and
    checks 27 passes per complete menu. The [OAM replay](formats/multicell.md#title-oam-uploads)
    checks sub OBJ tiles and both engines' sprite attributes after
    upload, including edited cells. The [DMA replay](formats/nclr.md#title-dma)
    checks the channel 1 commands and waits for tiles, palettes, OAM and
    object buffer resets. [Title captures](formats/multicell.md#title-pixels-in-melonds)
    in melonDS match five static sprite groups in six languages before
    and after the copyright edits. The [bike replay](formats/multicell.md#moving-bikes-in-melonds)
    checks the full 2,436-tick cycle in Unicorn and samples simultaneous
    poses in melonDS before and after the group edit. The
    [shadow test](formats/multicell.md#bike-shadows-and-background-scroll)
    checks both map panels, tile flips and the blend over the moving
    background. The [New Game test](formats/multicell.md#new-game-confirmation)
    follows the label and exposed wing through confirmation and the fade
    to black in six languages. With a synthetic profile, the
    [warning test](shift.md#existing-profile-warning) checks the frame,
    messages, cancellation and intercepted reset sequence in seven
    languages. [New Game EX](shift.md#new-game-ex) covers GAME 7511,
    touch boundaries, the animated cursor and the [story reset](formats/save.md#new-game-ex-story-reset)
    before the request for overlay 18. The [story path replay](formats/rpg_mes.md#requests-from-the-story-path)
    checks all 97 pairs through [980 startup registrations](formats/rpg_ws.md#startup-registrations),
    [message lookup](formats/rpg_mes.md#loading-both-members) and heap cleanup.
    [Dispatch cases 3, 5 and 8](formats/rpg_ws.md#dispatching-registered-entries)
    reach the first command in 388 controlled runs. Swapping the targets
    of slots 0 and 2 in two scripts changes the commands issued by cases
    5 and 3. The [label editor](formats/rpg_ws.md#edit-script-labels)
    covers 96 scripts. [Command 3](formats/rpg_ws.md#following-command-3)
    copies each label, then 95 scripts enter [map loading](formats/rpg_ws.md#map-loading-for-command-0x80).
    The linked replay loads 322 models and six animations. It releases
    87 slots and stops at the first missing file in eight scripts.
    The [map replacement tests](formats/rpg_ws.md#releasing-and-replacing-map-slots)
    compare command 0x81 with the 25-slot reset, check 39 direct calls
    on empty slots and follow ten replacements across five scripts.
    In [25 scripts with simultaneous maps](formats/rpg_ws.md#loading-several-map-slots),
    73 individual releases preserve the other slots. Swapping both
    door models and their auxiliary layers in `crs01` changes the
    files loaded in slots 1 and 2. Two save flags control a
    [release in dae05](formats/rpg_ws.md#a-conditional-release-in-dae05).
    The [variable index](formats/rpg_ws.md#find-save-variable-reads-and-writes)
    distinguishes direct reads and writes from [milestones](formats/rpg_ws.md#story-milestones).
    The VM check covers all 87 milestone calls in 31 scripts. Overlay 31
    now links the variable commands and milestone table from C. You can
    [skip event 266](formats/rpg_ws.md#unlock-nico-without-dating-wests-event)
    while preserving the flag that unlocks Nico. The
    `dae05` replay covers all four flag pairs through the region read
    and the background load. In
    [crs01](formats/rpg_ws.md#gate-models-in-crs01), 14 of 16 gate loads
    complete. Editing two KR suffixes to KO loads the remaining models.
    In [dae05](formats/rpg_ws.md#background-selection-in-dae05), variable
    0 equal to 19 adds a position and angle update before the same
    assignment and background decision. Swapping bg00 and bg73 changes
    the sub BG3 transfers. [Command 0x480](formats/rpg_ws.md#minimap-and-dialogue-in-dae05)
    loads the minimap and marker. After the 180-tick wait, 0x882 reads
    both system strings in all seven languages. The replay checks the
    4-bit pixels after each glyph on the full page in seven languages,
    A and B input, the return at 0x9A42 and the 90-tick wait before
    the second background and the minimap. A combined font and text
    edit changes the last glyph and its shadow. The [page break replay](formats/rpg_ws.md#page-breaks-in-dae05)
    checks partial and full clears through confirmation. A 255-byte
    edit fills two pages in six languages and four in Korean. The
    [writer](formats/rpg_text.md#confirmation-of-system-message-451)
    checks the extra byte read on confirmation for both profiles.
    The [alternative text replay](formats/rpg_ws.md#profile-alternatives-in-dae05)
    checks `@M`, `@F`, `@O`, font reloads and the pixels of a 255-byte edit.
    With a supplied player name and system string, the
    [caption model](formats/rpg_text.md#profile-alternatives-in-captions)
    parses both branches of all 470 messages with profile alternatives.
    The [name replay](formats/rpg_ws.md#player-names-in-dae05) checks
    pixels and both cursors across page breaks. Another
    [26 script returns](formats/rpg_ws.md#timed-pauses-and-team-names)
    cover timed pauses and team names. The [reward replay](formats/rpg_ws.md#card-and-dp-rewards)
    follows 28 card displays, grants and captions through the slide out
    and bank release, plus seven DP captions. The [graphics check](formats/rpg_ws.md#reward-graphics-in-command-0x556)
    covers both slots and all eight frame textures. The [sprite check](formats/rpg_ws.md#reward-sprite-movement-and-release)
    compares 2,884 sub OAM transfers per link. Shorter waits move the grant
    ahead of the centered frame. Edited pixels, colors and Spanish names
    reach the expected buffers. The [DP test](formats/rpg_ws.md#dp-prices-and-deductions)
    follows the repeat bonus through 0x601 and checks nine payment
    sites. The [price replay](formats/rpg_ws.md#prices-in-dialogue) follows
    all nine from the caption to payment or refusal in seven languages.
    [One price per script](formats/rpg_ws.md#change-a-price-in-one-place)
    now updates the comparison, debit and localized offer together.
    [Cancellation and payment](formats/rpg_ws.md#verify-the-fortune-payment-in-melonds)
    in English `bik01` leave the expected balances at 50 and 75 DP prices.
    With 50 DP, the [edited refusal](formats/rpg_ws.md#edit-the-insufficient-dp-reply)
    appears at the higher price and reopening the menu confirms the balance.
    [Starting on Back](formats/rpg_ws.md#start-fortune-menus-on-back)
    changes the initial highlight for four fortune offers. The English
    `bik01` test in melonDS checks direct cancellation, payment and
    reopening after a refusal with Back still selected. The common
    opener still uses the original object.
    All 378 choices per link check rendered labels, key presses and
    touch input. [Edited English and Korean labels](formats/rpg_text.md#purchase-menu-labels)
    also reach the purchase menu. The [cursor replay](formats/rpg_ws.md#purchase-menu-cursor)
    checks 21 menus per link, including the seven objects in each
    visible frame. Edits to position, animation timing and palette
    reach main OAM and palette memory. The
    [save test](formats/save.md#duel-points-across-saves-and-retries)
    covers alternating copies, retries and interruptions before the
    directory write. Four purchases return without saving. A separate
    [save prompt](formats/rpg_ws.md#purchases-and-the-save-prompt) in
    five scripts now runs from the localized labels through key and
    touch input to the writer or either exit. [Loading and restoring actors](formats/save.md#story-actors-and-variable-1)
    recovers 20 positions and angles. The [field exit](formats/rpg_ws.md#purchase-menu-exit)
    checks both portrait slides and sub OAM during the choice with
    four map layers loaded. The cursor and slot 1 portrait controller
    survive until the heap change. Verify the edited portrait, balance,
    button, cursor and save prompt in play.
    The [route to 0x27E0](formats/rpg_ws.md#how-pit01-sets-0x27e0)
    covers [41 dialogues](formats/rpg_ws.md#playing-the-seven-scenes)
    in seven languages and an edited wait and message in `pit01`.
    The [six map changes](formats/rpg_ws.md#six-map-changes-and-four-background-edits)
    run separately from slot 3 through map setup and the first command
    of the next scene. The [dispatcher check](formats/rpg_ws.md#script-command-dispatch)
    covers all 177 command destinations. The [ending check](formats/rpg_ws.md#credits-and-the-return-to-the-title)
    runs the field teardown, credits and automatic save through the
    title request. In [melonDS](formats/save.md#ending-and-continue-in-melonds)
    a prepared `std04` save follows all six changes in sequence with
    the original and edited maps, reaches the credits and returns
    to `dae05` through Continue. Reach `std04` from the preceding duel,
    follow actor updates through the next scene with the same live
    objects and find which writes to 0x2711 reach the roll during play.
    The [story pack draw](formats/rpg_ws.md#exclude-a-card-from-story-packs) now links from C.
    The [pack rules](formats/rpg_ws.md#unlock-pack-6-earlier-in-story-pickups) use profile flags, counters and
    duel records. The separate [shop rules](formats/save.md#unlock-pack-6-earlier-in-the-shop)
    now cover the pack mask, menu notices and saved unlock. The [shop cart](formats/save.md#change-the-price-of-rise-of-destiny)
    now covers payment for one booster, delivery of five cards in
    melonDS and an ARM reload of the saved profile. The [booster draw](formats/save.md#choose-the-fifth-card-rarity-in-rise-of-destiny)
    selects four commons and a fifth card by tier. A [mixed order](formats/save.md#change-the-price-of-dragons-roar)
    verifies one or two boosters with a structure deck through reload.
    [Keep box order](formats/save.md#keep-booster-slots-in-box-order)
    for two boosters. The [extra list in Starter Deck](formats/save.md#add-an-extra-card-to-starter-deck)
    now reaches the saved collection with duplicates. [Independent tiers for two boxes](formats/save.md#set-different-rarities-for-two-boxes)
    cover packs 6 and 32 with Dragon's Roar. The [collection discount](formats/save.md#discount-a-booster-as-the-collection-grows)
    covers a second boot in melonDS. Both boxes refill and the deck
    stays sold out. [Separate thresholds](formats/save.md#set-separate-discounts-for-two-boosters)
    let the two boxes earn discounts independently. [Purchase writeback](formats/save.md#save-booster-counters-by-pack-id)
    now links from C. The [next purchase](formats/save.md#check-the-fifth-card-on-the-next-purchase)
    can finish the RISE collection with 52 cards acquired. The
    [Card List threshold](formats/save.md#change-when-a-booster-gets-a-card-list)
    now links from C. [Moving Harpie Girl](formats/save.md#move-a-card-out-of-an-unlocked-list)
    changes both the visible list and its percentage in melonDS. The
    [shop recalculates the discount](formats/save.md#reprice-a-booster-after-a-pack-edit)
    before charging the player. Shop display limits remain open. The
    [shared card check](formats/save.md#change-one-rarity-for-a-card-in-two-boxes)
    covers a single overlapping card in packs 6 and 33. Packs 1 and 32
    [share eight cards](formats/save.md#edit-one-of-eight-shared-cards). Changing the second rarity
    of Blue-Eyes leaves the first draw intact and changes the second
    box's completion after a profile reload.
    The [bar pickup](formats/rpg_ws.md#double-a-handcuffs-dragon-pickup)
    keeps one or two copies through a second boot and field save in
    melonDS. The linked ARM loader checks both saves. The
    [DP ranges](formats/rpg_ws.md#change-the-dp-range-of-a-sparkling-item)
    are editable in 30 scripts. The bar test covers both flag states in
    ARM and a second boot after a 60 DP pickup in melonDS. The
    [range selector](formats/rpg_ws.md#choose-when-the-bar-pays-the-higher-dp-range)
    can use the story milestone directly. The [story requirement](formats/rpg_ws.md#change-the-story-requirement-for-higher-dp)
    is editable on all seven routes in `black01`. The first route has a
    melonDS dialogue check. Follow a normal transition to a pickup.
    The [trade menu check](formats/rpg_ws.md#opening-the-trade-menu)
    follows [all 19 direct writes](formats/rpg_ws.md#routes-to-the-black01-roll)
    into the roll using the saved story record. It covers all four flag combinations in
    `car02` and an [edited question](formats/rpg_text.md#helios-trade-question)
    through the overlay 8 load. The [entry rule in C](formats/rpg_ws.md#offer-trade-without-winning-the-roll)
    can retain the milestone requirement while ignoring the roll in Helio's menu.
    The [card exchange check](formats/rpg_ws.md#card-exchange-and-scene-cleanup)
    builds sorted lists from a controlled collection, reserves one
    copy and checks cancellation and a rejected second offer. It tests
    the [edited selection header](formats/game_text.md#card-exchange-prompt)
    and renders the prompt in seven languages with button and touch
    cases. The return through overlays
    31 and 28 checks [three RPG2D layers](formats/nscr.md#message-layers-on-field-return),
    loads and unloads overlay 47 and runs `car02` through the reward and
    [both captions](formats/rpg_text.md#card-names-in-system-message-505).
    The [field save replay](formats/save.md#card-exchange-and-directory-publication)
    walks to actor 5, cancels and then saves. Loads after the first two
    writes recover the old collection until the directory selects the
    new one. [Field restarts](formats/save.md#restarting-car02-after-a-trade)
    restore 20 actors and seven model transforms with no duplicate grant.
    [Continue in melonDS](formats/save.md#continue-in-melonds) loads a
    controlled English save and reaches the save prompt without walking.
    A [trade in melonDS](formats/save.md#trading-with-helio-in-melonds)
    starts beside Helio and checks payment and reward across two
    boots and two field saves. The [trade generator](formats/rpg_ws.md#exclude-an-extra-trade-reward)
    and all 74 exclusions link from C. The extra filter works with
    a larger routine. Recover the caller that retries and charges
    the player. Follow the unlock from a new game,
    earn the cards in play and reach the trade without supplying flags.
    The French `tow04` message 61 has only been checked in a separate text
    box. Find its caller.
    Verify which entries run in play before interpreting missing paths
    as visible failures.
35. [Nitro 3D containers](formats/nsb.md) rebuild 2,075 models and
    animations from resource names, binary records and optional texture blocks.
36. [Model palettes](formats/nsb.md#edit-model-colors) expose 858,272
    color words across 720 TEX0 blocks as editable CSV files.
37. [Indexed model textures](formats/nsb.md#edit-indexed-textures)
    rebuild 510 PNGs. Material bindings identify 501 preview palettes and
    names suggest the other nine.
38. [4×4 model textures](formats/nsb.md#edit-4x4-model-textures) support
    edits to 2,015 images and 828,036 block descriptors, with color previews.
39. [Direct-color model textures](formats/nsb.md#edit-direct-color-textures)
    expose the seven remaining TEX0 images as RGBA PNGs, preserving RGB
    values under transparent pixels.
40. [Model materials](formats/nsb.md#edit-materials) support lighting
    color and polygon alpha edits in 3,240 records across 1,009 models.
41. [Texture transforms](formats/nsb.md#edit-texture-transforms) expose
    scale, rotation and translation in 350 materials across 122 models.
42. [Shape display lists](formats/nsb.md#edit-vertex-colors-and-texture-coordinates)
    support vertex color and texture coordinate edits in 728 models.
43. [Vertex positions](formats/nsb.md#edit-vertex-positions) are editable
    in all 1,009 models, covering 513,823 commands in six encodings.
44. [Normal vectors](formats/nsb.md#edit-normals) support independent
    component edits in 157,719 commands across 762 models.
45. [OBJ previews](formats/nsb.md#preview-a-mesh) expose edited positions,
    normals and face topology in local coordinates for all 1,009 models.
46. [Textured previews](formats/nsb.md#preview-materials-and-textures)
    map the 5,160 shapes to their materials and export UVs, an MTL file
    and the referenced textures as RGBA PNGs.
47. [Static UV transforms](formats/nsb.md#static-uv-transforms) optionally
    apply the stored material matrices to 354 shapes during OBJ export.
48. [Scene node translations](formats/nsb.md#edit-node-translations) expose
    the local X, Y and Z positions of 5,848 nodes in 622 models.
49. [Node rotations](formats/nsb.md#edit-node-rotations) support editing
    2,212 full and compact matrices in 191 models.
50. [Node scales](formats/nsb.md#edit-node-scales) expose 317 scale
    triples in 58 models and support explicit or calculated inverses.
51. [Static scene previews](formats/nsb.md#preview-the-static-scene)
    assemble all 5,160 shapes using node and display list matrices.
52. [Static visibility](formats/nsb.md#edit-static-visibility) exposes
    3,784 flags in all 1,009 models and optionally filters OBJ previews.
53. [Visibility animations](formats/nsb.md#edit-visibility-animations)
    support editing and previewing all 902 frames across five VIS0 files.
54. [Texture patterns](formats/nsb.md#edit-texture-patterns) expose the
    timing, texture and palette of all 148 keys in nine PAT0 animations.
55. [Texture pattern previews](formats/nsb.md#preview-a-texture-pattern-frame)
    cover 131 frames across the eight animations with known model bindings.
56. [Material animations](formats/nsb.md#edit-material-animations) expose
    7,660 stored color and alpha values across 32 tracks in 11 MAT0 files.
57. [Material frame previews](formats/nsb.md#preview-a-material-frame)
    resolve colors and alpha for all 3,338 frames, including interpolated fades.
58. [Animated texture transforms](formats/nsb.md#edit-animated-texture-transforms)
    expose 348 constants and 41,509 samples in all 49 SRT0 files.
59. [Texture transform previews](formats/nsb.md#preview-a-texture-transform-frame)
    cover 12,650 frames in the 46 SRT0 files with compatible models.
60. [Joint translations](formats/nsb.md#edit-joint-translations) expose
    48,536 constants and 297,554 stored samples in 986 JNT0 files.
61. [Joint scales](formats/nsb.md#edit-joint-scales) expose 17,467 scale
    and inverse pairs in all 58 JNT0 files that store them.
62. [Joint rotation keys](formats/nsb.md#edit-joint-rotation-keys) expose
    728,419 references in 847 JNT0 files. Of these files, 819 offer a
    choice of rotations.
63. The [PAC inventory](formats/pac.md#inventory-editor-coverage) lists
    the build options for each of the 15,491 members. It tracks 11,973
    nested entries separately, including 560 files inside NARCs.
    `ninja check-progress` checks the published code and archive counts together.
64. [LCFont sheets](formats/lcfont.md) expose 39,124 glyph slots in all
    14 members. Alongside Latin and wide lookups, the
    [Korean reader](formats/lcfont.md#korean-lookup) verifies 2,350 Hangul
    codes, 110 symbols and 607 CP932 codes at both heights. The
    [tile check](formats/lcfont.md#drawing-into-tiles) compares three
    drawing modes on ten sheets and runs 64 full pages. A
    [Latin font edit](formats/lcfont.md#preview-a-letter-in-dialogue)
    changes four pixels in Klaus's caption in ARM and melonDS.
    Trace the remaining 330 slots per Korean sheet and the `_s`
    selection, then check edits to those sheets in game.
65. [Joint rotation matrices](formats/nsb.md#edit-joint-rotation-matrices)
    expose 156,119 pivots and 359,011 two-row records in 847 animations.
    Verify interpolation and normalization before previewing joint motion.
66. [Race road tables](formats/race.md) expose 9,691 records across
    42 files. The ARM loader checks cover the six courses and their
    successor links.
67. [Race gimmick tables](formats/race.md#edit-gimmick-tables) expose
    all seven files, including the three empty tables and the nested
    polygons in course 1. The [placement check](formats/race.md#check-a-position)
    tests all 81 lookup points, including random candidates. The opening
    straight has a driving test. [Change the patch factor](formats/race.md#change-the-patch-speed-factor)
    for driver 0 in C. [Change object damage](formats/race.md#change-race-object-damage)
    or [isolate type 0](formats/race.md#compare-the-life-gauge-in-melonds) and measure the life bar.
    [Obstacle protection](formats/race.md#change-protection-after-an-obstacle-hit)
    has its own duration. The ARM check repeats a contact one update before
    expiry and again at zero. Both driver hit paths retain the original duration.
    [Starting life](formats/race.md#change-starting-life-on-course-1) is editable
    on the first solo course. The [equipment check](formats/race.md#change-life-by-equipment)
    covers all 221 combinations of frame and side part IDs, including
    empty slots. [Toru's equipment choice](formats/race.md#keep-the-players-equipment-in-torus-race)
    changes the visible life gauge in melonDS. Both loadouts preserve the
    player's parts [after a timed loss and reload](formats/race.md#save-and-reload-the-runners-equipment).
    The [loaner parts](formats/race.md#give-torus-loaner-side-armor) now
    link from C. A [win on the opening straight](formats/race.md#win-and-return-the-loaner)
    restores the original profile with either loaner. A win at the
    original finish with these loadouts remains open.
    [Rider cue selection](formats/race.md#swap-two-rider-cues), start
    and stop now link from C. The event, common and spatial tables add
    45 editable slots, including the [impact sounds](formats/race.md#swap-two-impact-sounds).
    [Crash cleanup](formats/race.md#stop-the-crash-effect) can stop the active
    effect independently on each path without changing timeouts.
    The event loop and the caller that selects the end-of-race masks
    still use original objects. The [speed-dependent pitch scale](formats/race.md#change-pitch-with-speed)
    links from C. A [mod-only C multiplier](formats/race.md#lower-the-player-pitch-on-course-5)
    changes the player's course 5 pitch range. Recover the complete
    effects routine to replace the call redirect in the mod link.
    The [course 5 pattern](formats/race.md#choose-the-course-5-object-pattern)
    changes timing and object weights from the story handler. The
    [pickup values](formats/race.md#change-course-5-pickup-values) link
    from C. The [result exporter](formats/race.md#change-the-race-pickup-multiplier)
    also links from C. It applies the controller bonus before the direct
    story return pays the sum through variable 21.
    The [card draw](formats/race.md#change-race-pickup-cards) and all
    five lists link from C. A [list and pattern override](formats/race.md#change-the-odds-for-one-race-prize-list)
    changes the odds without editing the shared cutoffs. The [first prize check](formats/race.md#check-the-first-race-card-in-melonds)
    verifies its name and picture in a prepared story return. Follow
    multiple prizes through a field save and reload.
    The separate [mode 5 award](formats/race.md#change-the-results-screen-award)
    and formatter link from C. Trace the normal entry and exit of this
    screen and replay the original story route from `lan03`.
    The [steering check](formats/race.md#slow-the-steering-of-one-frame)
    follows six equipment combinations into the first road. Raising
    [frame capacity](formats/race.md#raise-the-load-capacity-of-a-frame)
    changes acceleration and steering. The [frame brake step](formats/race.md#change-braking-for-one-frame)
    changes braking independently of coasting, launch and top speed.
    The [drag divisor](formats/race.md#change-coasting-drag) sets
    the speed lost when coasting and also affects braking.
    The [engine and controller tables](formats/race.md#change-launch-acceleration)
    now set speed limits and acceleration from C. The [controller mask](formats/race.md#choose-which-controllers-multiply-race-pickups)
    selects the pickup bonus independently of the speed steps.
    [Manual boost](formats/race.md#change-manual-boost)
    uses slot 5 and a duration table. [Turbo Jet](formats/race.md#change-turbo-jet-duration)
    extends road and pad boosts. The [slot 6 table](formats/race.md#change-quick-chip-i)
    links from C. The Quick Chip test covers the phase 3 counter
    and the load penalty on two frames. [Slow roads](formats/race.md#slow-the-opening-road)
    and type 4 patches share a penalty and [contact costs](formats/race.md#change-contact-costs).
    [Type 4, 5 and 6 handlers](formats/race.md#disable-only-the-type-4-slowdown)
    link from C. The patch can now leave speed unchanged while the
    road still slows the rider. [Types 7 and 8](formats/race.md#change-type-8-damage-and-duration)
    also link from C. With [type 3](formats/race.md#change-the-two-type-3-impact-zones),
    all eleven object contact handlers now link from C. The collision
    helpers and dispatcher remain in the original object code.
    The [Rapid Chip countdown](formats/race.md#change-the-rapid-chip-start-window)
    and its four deadlines link from C. The [start boost timer](formats/race.md#shorten-the-start-boost)
    returns to ordinary acceleration on the update that clears
    the speed lines. The decrement and speed calculation still
    reside in original objects.
    [Road effects](formats/race.md#boost-the-opening-road)
    now link from C. Trace the route choices on courses 3 and 4.
    Three [course steering factors](formats/race.md#change-steering-by-course)
    now link from C. Trace the slowdown after Over Boost and other steering penalties.
    Verify type 1 in game and trace the remaining object handlers.
68. The [RPG font editor](formats/rpg_font.md) maps all 3,563 codes
    in overlay 31 to a PNG sheet. The ARM loader accepts a changed glyph.
    Trace the drawing routine and verify the result on screen.
69. The ARM9 [uncompressed graphics check](formats/ntbg.md#uncompressed-members)
    covers nine background maps and 16 palette transfers. Trace the actual
    file requests before assuming a scene uses an uncompressed copy.
70. The [name filter editor](formats/pac.md#edit-the-name-filter) rebuilds
    two text tables and both 16-bit indexes from 2,001 JSON entries.
    The ARM validator responds to edits in both tables. Trace its character
    normalization and verify keyboard behavior in game.
71. [Card name order](formats/cards.md#edit-card-name-order) is editable
    in eight CSV files that rebuild 16 lookups. A separate [cost CSV](formats/cards.md#edit-password-costs)
    controls password costs. Test the sorted list and password screen
    in game.
72. [Card name search keys](formats/cards.md#edit-card-name-search-keys)
    rebuild all 18 tables. Overlay 3 reads both edited keys for Spanish.
    Verify the search screen and trace any users of the unsuffixed pair.
73. [Internal IDs and flags](formats/cards.md#edit-internal-ids-and-flags)
    are editable for all 6,049 CIDs. The ARM readers distinguish field
    spells and monsters. The Gravekeeper filter responds to a monster
    flag edit. Test the resulting behavior in a duel and trace the
    consumers of the field spell flag.
74. [FW fonts](formats/fw_font.md) expose all 22,517 glyph slots and
    1,024 Latin advances in `font.pac`. The linked ARM9 readers agree
    on every pointer and advance. The [cache replay](formats/fw_font.md#file-backed-glyphs)
    covers replacement, invalidation and Korean expansion. The [loader check](arm9_main.md#font-sheet-loaders)
    verifies all four pairs in heap and caller storage. The [copy check](formats/fw_font.md#glyph-copy-and-palette-indices)
    covers 72 copies per link including the last glyph of each sheet.
    Trace the allocation boundary for those reads. Check edited glyphs
    and [Korean spacing](formats/lcfont.md#korean-shifts-and-advances) in game.
75. [RPG minimaps](formats/rader_map.md) rebuild from 60 CSV rows.
    Overlay 31 reads the table and projects a marker for every key and
    the fallback. Check an edited origin on screen in the corresponding area.
76. [EvalPlayer](formats/evalplayer.md) exposes all 160 rows of profile
    adjustments. The overlay 3 reader links from C. Trace the source of
    the selector and verify how the five fields appear in game.
77. [Opponent tables](formats/opponents.md) rebuild character offsets
    and enemy status together from 301 CSV rows. Row 22 changes the
    [number beside the trophy](formats/opponents.md#change-the-number-beside-narumis-trophy)
    in melonDS. Trace the five middle bytes and final halfword to their consumers.
78. [Battle effects](formats/battle_effect.md) rebuild all 5,648 CID slots.
    The linked reader and resource paths agree for all 19 graphics groups.
    Test an edited effect in a duel and check the timing of the animation.
79. [Deck diagnosis](formats/deck_diagnosis.md) rebuilds 4,305 rows from CSV.
    Both readers stop searching after CID 9401. Trace the counter labels
    and final recommendations in game.
80. The [battle monster index](formats/monbattle_index.md) rebuilds from
    2,560 CSV slots. The three graphics archives independently reproduce
    the sequence, including all duplicates. Find a reader of the index
    or establish when it can be omitted.
81. The [YIVA editor](formats/narc.md#edit-visibility-keys) rebuilds
    the 31 visibility tracks in m6639. The inventory checks the headers
    of all 560 NARC members.
82. The [YITA editor](formats/narc.md#edit-texture-animation-keys) rebuilds
    36 texture animations from CSV. Linked playback verifies the durations
    and sampled values over a full loop.
83. The [YIMA pattern editor](formats/narc.md#edit-texture-patterns) rebuilds
    25 texture patterns from CSV. Linked playback checks texture and palette
    selection on every frame.
84. The [YIMA material editor](formats/narc.md#edit-material-colors-and-alpha)
    rebuilds 90 animations from CSV. Linked playback checks all 13 channels
    through the color and polygon registers. Verify the visible effect in game.
85. The [YICA editor](formats/narc.md#edit-model-transforms) rebuilds 197
    model animations. The linked sampler and matrix builder agree with
    the [isolated node check](formats/narc.md#model-animation-playback).
86. The [YIMD editor](formats/narc.md#edit-model-hierarchies) exposes
    links and [static transforms](formats/narc.md#edit-static-model-transforms)
    for 6,112 nodes in 211 models. The linked dispatcher selects static
    or animated transforms and can skip updates before drawing. The test
    checks the matrices and [display list submission](formats/narc.md#model-draw-lists)
    through the FIFO requests. Editing [initial visibility](formats/narc.md#edit-initial-node-visibility)
    changes the submitted lists. The [static material editor](formats/narc.md#edit-model-materials)
    covers 580 records. The test checks five registers and material acceptance
    with addresses assigned by the linked allocator.
87. The [YIMD upload check](formats/narc.md#model-texture-uploads) follows
    407 textures, 361 auxiliary tables and 397 palettes through 1,221 SDK
    load calls. The [model palette editor](formats/narc.md#edit-model-palettes)
    exposes 1,237,914 colors. Edits reach the graphics API on both sides
    of the 0x4000-byte transfer boundary. Verify visible changes in game.
    Geometry and texture data still use the template.

Phases 3 to 5 overlap: a shiftable build and editable data are useful long before all the code
is in C.

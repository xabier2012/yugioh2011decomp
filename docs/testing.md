# BYYP regression checks

Run these commands from the repository root in the [project environment](../INSTALL.md).
Install `tools/requirements.txt` there, including Unicorn 2.1.4. The Python tests include
a file alias test that needs permission to create hard links in the temporary directory.

## Quick check

```sh
ninja sha1
python tools/run_regressions.py
```

This runs the Python tests, Thumb switch checks, story command dispatch and Last Turn
on the matching build. Use the [editing guide](editing.md) to find the test for the
actual change. For example, the [Last Turn limit check](shift.md#change-the-last-turn-lp-limit)
uses a set trap and verifies whether the controller offers activation. The quick
check supplies an effect request directly and therefore bypasses this decision.

## Select checks for a change

Trace the edited input to its consumers. Include the affected links, the
behavior that should change, and a nearby control that must stay the same.
Use the inventory to see the exact command behind each job.

```sh
python tools/run_regressions.py --suite full --list --only duel_ai.eur --only shop
python tools/run_regressions.py --suite cpu --only last_turn_battle.eur
```

The first command lists two jobs without running them. The second runs
one reference battle check. Repeat `--only` for additional jobs.
`--first` changes the order but leaves the rest of the queue intact.
Omitting all `--only` options runs the entire selected suite.

A batch can span several links. For a narrower comparison, call the
listed script directly, for example
`python tools/check_duel_ai.py build/eur build/eur/mod`. Apply the
[edit-specific flags](shift.md#change-the-fossil-dig-level-limit) when
testing a modified build. The ordinary shop job uses the original turn
selection. Use the fixed-deal shop test to compare the first spell.
For the [event 266 edit](formats/rpg_ws.md#unlock-nico-without-dating-wests-event),
use `--without-west-stamp` with `check_story_milestones.py` on the mod
build and `check_campaign_return.py` on the base and mod builds.
For the [kch01-only edit](formats/rpg_ws.md#skip-wests-date-only-in-kch01),
use `--without-kch01-stamp` on the milestone check instead. It checks
both script sites, repeats, the counter threshold and the saved history.
Keep `--without-west-stamp` on the campaign check in both cases. It
tests the return to `kch01` and Nico's invitation.
For the [West draw reward](formats/rpg_ws.md#award-spore-on-a-draw-with-west),
run `check_campaign_return.py` on the base and PAC builds. It checks all
three results for both invitations. Add `--melonds` and the executable
path to watch both returns from a staged draw.
For the [West to Nico edit](formats/rpg_ws.md#change-the-opponent-after-wests-invitation),
run `check_campaign_duels.py` with the base and PAC directories. Add
`--melonds` and the executable path to compare the event 10 panels.
For a [starter card edit](formats/cards.md#change-a-starter-card),
pass the main slot and CID to `check_starter_profile.py` with the base
and PAC build directories. Use `--starter 2` for the second deck.
For [several slots](formats/cards.md#change-extra-and-side-together),
use one `--replace SECTION INDEX CID` per slot in a single run.
The ARM check verifies main and extra placement, runs the linked card
grants and compares both decks,
copy counts and flags. Add `--melonds` and the executable path to
compare New Game and Continue. Run the filename index check separately
if the index changes.
For the [seed 48 shop comparison](formats/cards.md#follow-a-starter-into-a-duel),
run `check_starter_duel.py` with melonDS and both build directories.
It checks the two edited archives together and follows both profiles
through the same shop encounter.
For [Narumi's loan](formats/cards.md#borrow-narumis-deck-for-one-duel),
use `check_shop_mirror.py` with the original and mod links and the PAC
build. It expects the seed and turn edit alone in the archives.
For a [Western name prefix](formats/pac.md#add-a-western-name-prefix),
run `check_name_filter.py` with the original build directory and the
edited ROM file. The focused ARM check reads the filter members from
both ROMs. Add `--melonds` and the executable path to submit the same
name twice on separate cartridges and correct it after rejection.
For [starting DP](formats/save.md#change-starting-duel-points), pass
`--initial-dp` to `check_story_save.py` on the edited link, then check
the starter decks and the New Game and Continue paths. The boot test
alone stops before the profile is saved.
For [corrupt profiles](formats/save.md#set-dp-after-a-corrupt-profile-notice),
run `check_profile_recovery.py` with the link and `--recovery-dp`.
Add `--melonds` and the executable path to check the deletion notice,
menu and replacement save. The script creates disposable cartridges.
For a [story price edit](formats/rpg_ws.md#change-a-price-in-one-place),
use `--script bik01` or the affected script in `check_story_prices.py`
and `check_story_save_menu.py` with `--rom` pointing to the rebuilt PAC ROM.
The save test covers a separate save prompt in `bar01` and purchases
followed by a save prompt in the other four scripts. For Lagoon Noula,
`check_melonds_offer.py` checks the English quote, menu balance and first highlight.
Add [`--transaction`](formats/rpg_ws.md#verify-the-fortune-payment-in-melonds)
to cancel, return to the same offer and check the visible debit. Use
`--price 75` with the edited ROM and the default 50 with the original.
For the [insufficient DP reply](formats/rpg_ws.md#edit-the-insufficient-dp-reply),
use `--script bik01 --balance 50` in the ARM price test and
`--transaction --balance 50` in melonDS. The ARM balance test starts at
the comparison after menu input. Omit `--balance` for the full script
offer test across languages.
For the [fortune cursor edit](formats/rpg_ws.md#start-fortune-menus-on-back),
use `--back-first` on all three checks with `build/eur/mod`. Run the price
check across all five scripts to cover the four readers and the unaffected
bar hints. Use `--script bik01` for the separate save and reload control.
Combine `--back-first --transaction` in melonDS to press A directly on
Back before reopening and buying. The same check with the edited
75 DP ROM and `--price 75 --balance 50` requires a third visit after
the refusal. The ARM `--balance` check skips the menu, so omit
`--back-first` there.

For [overlay 42](formats/rpg_ws.md#change-the-memory-game-level-and-hints),
run `check_memory_game.py` on the affected link. Use `check_melonds_shop.py`
with `--after-win memory` to check the stars after a win against Salida.
For the [tile entrance](formats/rpg_ws.md#reverse-the-memory-tile-entrance),
pass `--deal-order forward` or `--deal-order reverse` to both checks
and add `--collect` in melonDS. ARM checks coordinates on each update.
The emulator compares the two corners and verifies the saved prize.
For [hint drawing](formats/rpg_ws.md#keep-memory-hints-visible-between-ticks),
add `--hint-display blink` or `--hint-display steady` to the one-win
melonDS check. Use `--steady-hint` in ARM when blinking is disabled.
For the [prize edit](formats/rpg_ws.md#change-a-memory-game-prize), add
`--prizes` to that command and to `check_shop_return.py`. The latter
checks both opponents and their inventory changes. When the change
affects delivery, resuming a board or saving the prize, replace
`--prizes` in the melonDS command with [`--collect`](formats/rpg_ws.md#save-a-prize-after-a-match).
It plays a pair, saves in the shop and checks the resulting cartridge.
For [the next board](formats/rpg_ws.md#clear-a-memory-board-after-two-pairs),
use `--clear-pairs 3` in both scripts instead of `--collect` or `--prizes`.
Use `--clear-pairs 2` only on the shortened board. Both ARM paths also
check the 100th clear, saturation and resuming the second sheet.
For the [top-left surrender edit](formats/rpg_ws.md#place-the-surrender-card-and-save-the-next-board),
add `--fixed-surrender` to the ARM command and `--save-next` to the
melonDS command. Use the one-star level for this save test.
Only add [`--resume-next pairs`](formats/rpg_ws.md#resume-the-saved-board-after-another-duel)
when checking a second boot and win. This requires three pairs.
For [the second payout](formats/rpg_ws.md#save-the-second-payout),
add `--save-resumed` to that command. It continues through the next
field save and checks the collection against the previous deal.
For [one hint](formats/rpg_ws.md#give-a-new-board-a-single-card-hint),
run the ARM check with `--clear-pairs 3 --hint-ticks 180 --hint-count 1`.
Use `--hint-display blink --hint-count 1` to isolate the display on a
prepared board in melonDS. With the top-left edit, use `--save-next`
and `--resume-next hint --hint-count 1` after clearing three pairs.
Add `--save-resumed` to verify the second payout.
For the [three-card hint](formats/rpg_ws.md#give-a-new-board-a-three-card-hint)
use `--resume-next hint` instead and add `--hint-ticks 90` to the
ARM check with `--fixed-surrender`.
For [quantity edits](formats/rpg_ws.md#change-the-memory-reward-multiplier),
pass the expected `--multiplier` to both checks on `build/eur/mod`.
Add `--rom` only for the combined prize CSV example. Both checks
compare its packed memory overlay with the code link.
For the [Present 2x Card](formats/rpg_ws.md#change-the-present-2x-card-payout),
add `--double-factor 2` to `--prizes` in ARM or `--collect` in melonDS.
Replace 2 with the expected factor after an edit. In melonDS, substitute
`--skip-double` for `--double-factor 2` to leave the same tile hidden.
For the [triple badge and captions](formats/rpg_ws.md#match-the-badge-and-captions-to-a-triple-reward),
pass `--triple-rom` with the PAC ROM and use `--double-factor 3` or
`--skip-double`. For the [×4 badge](formats/rpg_ws.md#quadruple-the-memory-reward),
pass `--quadruple-rom` with `--double-factor 4` or `--skip-double`.
Both examples leave the prize pool intact.
For [badge placement](formats/rpg_ws.md#move-the-memory-reward-badge),
`check_memory_game.py LINK --badge-x 64` tests just the two indicators
and their shared drawing code. Add `--badge-x 64` to the melonDS
collection run with `--double-factor 2`. The original X is 56.
For [prize pictures](formats/rpg_ws.md#move-the-memory-prize-artwork),
use `--art-offset 4` in both checks. The ARM run covers three pictures,
the DP tile and backs. The melonDS run checks CID 5389 and its neighbor.

For tool changes, run the relevant unit tests and affected workflows.
For changes to shared code, follow callers across modules and check
the layouts that move the relevant sections. Expand coverage when a
failure exposes another dependency. Report which checks ran. Reserve
the complete matrix for project-wide changes and final verification.

## Full matrix

Start from an unmodified build with [PAC members extracted](formats/pac.md#build-a-rom-from-the-extracted-members).
Preserve any local edits before running a baseline. Never extract over edited files.
Finish all Ninja targets before starting the runner. Keep inputs stable until it exits.

```sh
ninja check report check-progress mod shift shift-duel shift-aliases shift-transitions pac-sha1
python tools/run_regressions.py --suite full --list
python tools/run_regressions.py --suite full --emulator C:/tools/melonDS.exe --logs ../test-logs
```

Substitute the path to standalone Windows melonDS 1.1. Its drivers use private copies
and isolated saves. Use `--suite cpu` without an emulator to run just the Python and
ARM checks. Use `--suite melonds` with `--emulator` for the emulator checks alone.

| Group | Coverage |
| --- | --- |
| Python and ARM | 378 jobs including pytest, Thumb switches and the checks across the reference link, mod and 17 [shift layouts](../tools/link_layout.py). Selected transitions and replay startup paths run on subsets. Scenes, credits and maps use all seven script languages. |
| melonDS | 17 serial jobs covering a shop duel, the opening race straight, boots, title selection, replay deletion, decks, turns, Last Turn, Drop Off, Fiend Comedian, trade, map edits, credits and Continue. |

For [link queues](arm9_main.md#link-message-queues), run
`python tools/check_link_queue.py build/eur` and add only affected links.
Use `--direct-only` on the [addressed assignment edit](arm9_main.md#accept-only-addressed-assignments)
to compare recipients before and after a reset. For the [duel data edit](arm9_main.md#route-one-duel-message-to-a-single-peer),
use `--tag4-peer2` on the edited link only. The test drives one parent
and two clients through the sender, queues and overlay 7 receiver.
For [rematch eligibility](arm9_main.md#skip-rematches-in-link-mode-2), run
`python tools/check_link_queue.py build/eur --prompts-only`. Use
`--no-mode2-rematch` on the edited link only. This skips packet delivery.
For the [rematch timer](arm9_main.md#shorten-the-rematch-deadline), run
`python tools/check_rematch_timer.py build/eur/mod`. Add
`--rematch-ticks 300` only for the shorter deadline. For the
[shorter confirmation](arm9_main.md#shorten-the-choice-confirmation),
use `--choice-blink 16` instead. The same check exercises the slide,
a last-moment decline, notices and download counters with simulated I/O.
To [reload the results](formats/save.md#limit-downloaded-duel-results), run
`python tools/check_download_results.py build/eur/mod` on a clean link.
Use `--limit 99` for overlay 7 or `--menu-limit 99` for the
[main menu edit](formats/save.md#change-only-the-main-menu-limit).
The test reloads both records after normal and interrupted writes to an
in-memory cartridge. Add `--menu-only` to focus on overlay 18.
To [follow a selection into the main menu](formats/save.md#skip-capped-results-in-the-main-menu),
run `python tools/check_menu_results.py build/eur/mod`. Use `--skip-capped`
only for the edited link. Keep the counter limit at 255 for this test.
For the [duel-only card change](formats/save.md#change-one-card-for-the-duel-only),
run `python tools/check_download_deck.py build/eur/mod`. Use `--swap-card`
only for the edited link. Compare the printed hands for each seed. The
opponent draws 4096 instead of 8396 and the player's hand stays the same.
For seed 82 the check follows the first AI order through field placement.
With the edited deck, compare `--minimum 18` and `--minimum 19` after
building each matching Fossil Dig rule. Expect Fossil Dig and Jurrac
Protops respectively. The options only select the expected results.
To [change the chosen monster](formats/save.md#give-one-downloaded-opponent-an-extra-priority-card),
use the original minimum and compare `--swap-card` against
`--swap-card --download-priority` on the corresponding builds. The test
checks all 18 targets, the recorded row, the hand and the shuffled deck.
Run `python tools/check_deck_index.py build/eur/mod`
to check the other transfer paths when changing the selection function.
For [opponent visibility](formats/save.md#hide-marked-opponents), run
`python tools/check_download_visibility.py build/eur/mod`. Add
`--hide-marked` only for the edited link. This checks both opponent
lists, the partner lookup, profile selection and a result reload.
For [replacement protection](formats/save.md#protect-a-saved-opponent),
run `python tools/check_download_confirmation.py build/eur/mod`. Add
`--first-code 10` for the order edit and `--protect-code 10` for the
confirmation edit. The check supplies the response and reloads the save.

For [opponent order](formats/save.md#list-one-opponent-first), run
`python tools/check_download_order.py build/eur/mod`. Add
`--first-code 10` for the priority edit. This follows the file table
through tab navigation and confirmation to the provider entry.

For the [page redraw](formats/save.md#reapply-an-alias-on-redraw),
run `python tools/check_download_page.py build/eur/mod`. Add `--alias`
only when the alias is applied on draw. The refresh-only edit still
shows the original label when the table is rebuilt.

For the [list alias](formats/save.md#show-a-temporary-download-alias),
run `python tools/check_download_refresh.py build/eur/mod --alias`.
The test expects Rival 10 in the rendered tiles and Example in the saved record.
With both code 10 edits enabled, add `--reset-code 10`.

For [coded refreshes](formats/save.md#reset-one-downloads-counters),
run `python tools/check_download_refresh.py build/eur/mod`. Add
`--reset-code 10` for the edit. The test also checks an invalid
signature, queue limits and the uncoded mode 1 writer.

For [outgoing peer options](arm9_main.md#clear-outgoing-profile-options),
run `python tools/check_peer_profile.py build/eur`. For a
[selective edit](arm9_main.md#clear-selected-outgoing-profile-options),
use `build/eur/mod` and repeat `--clear-option` for each saved index
to clear (0, 7, 8 or 9). Use `--clear-options` for all four.
Add `--keep-options` if the mapped receiver keeps the incoming values.
The test checks the local copy,
the mode 1 advertisement buffer and a captured mode 2 message passed
through the list builder. Mode 0 must leave both outputs untouched.

For [two-choice dialogs](arm9_main.md#shorten-two-choice-confirmations),
run `python tools/check_peer_events.py build/eur/mod --choice-flash 16`.
The original expects 32. Check the first and last included pixels,
all four outside edges, held and released samples, key priority,
both choices, B cancellation and the final close tick. Modes 3 and 4
still take 32 updates before sliding out. Run
`python tools/check_download_confirmation.py build/eur/mod` for the
download prompt and profile controls.

For the [reward confirmation flash](arm9_main.md#shorten-the-reward-confirmation-flash),
run `python tools/check_peer_events.py build/eur/mod --reward-flash 16`.
The original expects 32. The edited path starts the countdown at 24
including the slide. Check the shared mode 3 path and mode 5 as controls.
Run `python tools/check_download_confirmation.py build/eur/mod` for the
download prompts that use the same dialog.

For the [peer reward wait](arm9_main.md#shorten-the-peer-reward-wait),
run `python tools/check_peer_events.py build/eur/mod --close-tick 48`.
The original expects 64 and must reject the earlier request. The test
runs the dialog, checks both view routes and page requests,
then verifies a single profile write and reload in the reward path.

For the [initial peer reward quantity](arm9_main.md#use-the-first-card-quantity-in-a-peer-offer),
run `python tools/check_peer_events.py build/eur/mod --first-quantity`.
The original expectation must reject the edited list with two and one
owned copies. Check the second ID, ten repeated IDs, the terminator
and the profile reload after closing.

For the [single peer card target](arm9_main.md#limit-a-single-peer-card-offer-to-two-copies),
run `python tools/check_peer_events.py build/eur/mod --single-target 2`.
Omit the flag for the original target of three. The check covers zero
through three owned copies, list filtering, sparse slots and the real
collection update through the session 17 reward screen.

For the [peer list event sound](arm9_main.md#change-the-peer-list-event-sound),
run `python tools/check_peer_events.py build/eur` on the original and
`python tools/check_peer_events.py build/eur/mod --event-9-cue 73` on
the edit. Omitting the flag on the edit must fail on event 9. The
test supplies events and captures requests before sound playback.

For the [peer list timeout](arm9_main.md#shorten-the-peer-list-timeout),
run `python tools/check_peer_records.py build/eur/mod --list-timeout 60`
for the shorter interval or use 120 on the original. This mode isolates
list updates, recycling and order from cartridge tests.

For [mode 2 peer options](arm9_main.md#keep-received-peer-options),
run `python tools/check_peer_records.py build/eur --options-only`.
Add `--keep-options` on the edited link. This checks the sender
arguments, a sparse session, the received list and a fresh load.
The test supplies messages in memory and skips the UI notification.

For [peer name changes](formats/save.md#save-peer-name-changes-on-close),
run `python tools/check_peer_records.py build/eur --profiles-only`.
Add `--save-renames` for the edited link. The test supplies a received
message in memory, runs the Thumb caller in main and the ARM update
in overlay 6, then closes the table and reloads the simulated cartridge.
It also passes invalid indices and sizes directly to the update.

For [type 3 peer records](formats/save.md#leave-space-after-saving-peer-records),
run `python tools/check_peer_records.py build/eur` on the original
link. Supply other affected link directories in the same command.
Use `--margin 1` for the one-block edit. The ARM check supplies a
connection context or a null pointer, a console type and simulated
cartridge transfers. It checks slot compaction, writes, close and
a fresh load without repairs. It does not exercise live radio.

For [peer capacity](formats/save.md#require-more-space-for-a-new-peer),
run `tools/check_peer_import.py` with `--space-only` on the original
link. Add `--min-blocks 4` on the edited link. This runs the profile
commit, direct capacity cases and the six-block loop. It supplies
the SDK console type and peer messages and reloads the simulated
cartridge on a fresh CPU.

For [peer imports](formats/save.md#reject-conflicting-peer-imports), run
`python tools/check_peer_import.py build/eur/mod`. Use `--same-code`
for a mismatch on identity lookup and `--protect-owner` for a
[collision on code lookup](formats/save.md#protect-the-owner-of-a-peer-code).
Either prevents the third write in the four-slot case. Use both flags
if both guards are enabled. Add `--clear-unused` for the
[unused main cards](formats/save.md#clear-unused-cards-on-peer-import)
edit, alone or with either or both guards. Use `--separate-coded` for the main result
edit. That edit changes where the win goes after all three imports.
For [download matching](formats/save.md#keep-coded-downloads-separate),
use `--keys-only` to skip repeated counter updates. Add `--separate-coded`
only for the edited link. Include both dialogs for this shared writer.
Run `python tools/check_overlay18.py build/eur/mod` for menu input,
notifications, tutorial prompts and the save indicator. For the
[save pulse](shift.md#dim-the-main-menu-save-pulse) and button colors
alone, add `--palettes-only`. Use `tools/check_melonds_menu_save.py`
to sample the background and verify the profile write. Both tools
accept `--dim-save` for the lower peak and `--save-rgb 10 6 0` for the
[amber background](shift.md#change-the-main-menu-save-color).
For the [save text position](shift.md#move-the-main-menu-save-text),
pass `--save-text-x 10` to both tools. Omit `--palettes-only` so the ARM
replay reaches the text renderer.

For the [profile Wi-Fi notice](shift.md#move-the-profile-wi-fi-notice),
run `python tools/check_save_notices.py build/eur/mod --wifi-rows 5`
with the five-row edit. The original value is 3. Check both Wi-Fi
screens in ARM. Use `--preview-wifi-rows` in the melonDS menu check
only with a prepared startup condition.

For [menu replies](arm9_main.md#ignore-invalid-duel-replies), use
`python tools/check_link_queue.py build/eur --duel-menu` to skip
unrelated queue tests. Add `--strict-reply` only on the edited link.
The same test checks player slots and both BG1 maps. Add `--keep-on-decline`
for the [trophy edit](arm9_main.md#keep-the-trophy-value-on-a-decline).
In a full run,
`--first link_queue.eur` only changes the order of the five batches
covering 19 links. The baseline accepts broadcast assignments and
expects unread messages to be hidden at exact capacity.
Check the [alternate rule](arm9_main.md#preserve-unread-messages-at-exact-capacity)
separately with `--guard` and restore the original rule before the full suite.

Use `--first duel_ai.eur` to prioritize the first batch of
[Narumi decisions](shift.md#change-narumis-first-hand-choice).
Across all 19 links, six deals check both hand orders, both cases
with just one of the two spells, and a local player waiting for input.
Test the [rule priority edit](shift.md#change-ai-rule-priority), the
[target minimum](shift.md#change-the-target-minimum),
[Fossil Dig level limit](shift.md#change-the-fossil-dig-level-limit), the four-slot limit
and [fixed shop deal](shift.md#confirm-the-first-spell-in-melonds)
separately. [Grow the hand check](shift.md#grow-the-hand-check) to test
internal movement with and without a parameter edit.
For [the search after activation](shift.md#follow-the-fossil-dig-search),
use `--resolve-fossil 6` on the original link and on the links that move
the overlay 3 data and overlay 5 code. This check also follows the
transfer, rank and recorded row. For [the scoring edit](shift.md#change-the-target-scoring-inputs),
compare the same four targets with and without `--defense-first` at
level 2, then keep the flag for the level 6 control. For [the scoped edit](shift.md#limit-the-scoring-change-to-fossil-dig),
use `--fossil-only` instead at both levels. The test checks the moved
calls and varies both IDs and the mode independently.
For the [attack bonus](shift.md#change-the-attack-bonus), use `--bonus-200`
with `--resolve-fossil 2` and `--resolve-fossil 6`. Check the reveal
with `--fossil-target aeolo` in the fixed level 2 shop duel.
For the [extra priority list](shift.md#change-the-extra-priority-list),
use `--resolve-fossil 6` on both links and add `--priority-stauriko`
only for the edit. The test compares all 15 rows, the priority checks,
the chosen instance and the deck after shuffling. Use the fixed shop
duel with `--fossil-target ptera` and then `--fossil-target stauriko`.
For [conditional priority](shift.md#grow-the-conditional-priority-list),
start from `ninja sha1`. Build the modified link with `ninja mod` and
use `--grown-conditional` with `--resolve-fossil 2` and then
`--resolve-fossil 6`. Run these before fixing the turn and shuffle.
The test compares the entire overlay with the reference, including
the list size, padding and 63 pointers. In the fixed level 2 duel,
compare `--fossil-target gallim` with `--fossil-target stauriko`.
Restore the original priority lists, order, target parameter, level limit, slot
check, turn and seed before running the full suite.

For [Dragon Ravine](shift.md#change-dragon-ravine-scoring), run
`python tools/check_dragon_ravine.py build/eur/mod` before editing the
story setup. Use `--general` for the scoring change. This test redirects
the deck in memory and observes two decisions, the discard, the transfer
and the shuffled deck. Its two-candidate controls use a separate local
controller. For melonDS, supply the rebuilt PAC ROM via `--rom` and
`--ravine-target darkspear` or `--ravine-target dux` with turn 1 and
seed 43. The title must appear with 33 cards left.

For the [graveyard race edit](shift.md#change-the-field-spell-that-sets-graveyard-race),
use `--ravine-world` in the ARM test and `--ravine-target graveyard`
in melonDS. The ARM test checks both players, ties, flags and masked
slots in a separate controller. The emulator checks the effect message,
the deck and the graveyard count. Keep the scoring code unchanged.

For the [type priority edit](shift.md#give-dna-surgery-priority-over-piaano),
run both `python tools/check_piaano.py build/eur/mod --dna-first` and
`python tools/check_field_race.py build/eur/mod --dna-first`. The first
checks registration, order zero, excluded and disabled sources, D. Tribe,
Alien Brain and Zombie World. The second checks a synthetic effect,
the type mask and six external references to the resolver.

For [Piaano and command 53](shift.md#change-the-type-registered-by-piaano),
run `python tools/check_piaano.py build/eur/mod`. Use `--piaano-zombie` for
the example edit. Include `shift-ov003` and `shift-ov005` when testing
table and AI references. For shared queue changes also run
`python tools/check_last_turn.py build/eur`. These checks use ARM with
prepared inputs. The Last Turn replay does not exercise Piaano.

For changes limited to phase-button gestures or the slot 11 effect
list head, run `python tools/check_phase_gestures.py build/eur/mod`.
This runs the phase button loader, gesture and input playback cases
from `check_transition.py`, including opposing effects of kinds 5
and 6. Use the transition test for nested draw effects, HUD updates,
phase changes, lesson frames or overlay loading.

For [field targeting](shift.md#ignore-opposing-monster-effects-for-spirit-reaper),
run `python tools/check_field_target.py build/eur/mod`. The test
checks four temporary effect sources, 70 positions, two overflow paths,
both players and the direct
callers in overlays 3 and 5. Add `--ignore-opposing-monsters` for the
example edit. Pass shifted links as additional paths when testing
changes to the field effect code or its AI callers.

Run `python tools/check_reaper.py build/eur/mod` to check the six
[effect readers](code_progress.md#effect-lookups), three monster counters,
18 field scans and 22 prepared resolutions across both players. It checks
the final slot, both graveyard counts and the transferred card. Use the
same option and link directories as for the targeting test. For the
[opposing monster marker](shift.md#make-servant-react-to-opposing-monster-effects)
pass `--rival-marker` to both tests. Slot 14 isolates targeting from
the presence check. Keep both equipment replays unchanged. For the
[Servant edit](shift.md#let-reptilianne-servant-ignore-opposing-monsters)
use `--friendly-only` on the edited mod link. This also decodes 7,099
Thumb BL calls and 138 BLX calls across the resized unit.

To [play the two summons](shift.md#replay-two-normal-summons-in-melonds)
from the opening deal, run `python tools/check_servant.py build/eur/mod`.
On Windows, `python tools/check_melonds_replays.py path/to/melonDS.exe build/eur/mod --servant`
also checks the saved replay in melonDS 1.1. Both commands accept
`--friendly-only` for the edited rule. The emulator command includes
the ARM recording and playback checks.

To [reverse ATK and DEF on the background panel](arm9_main.md#show-def-before-atk-in-card-selection),
run `python tools/check_card_info.py build/eur/mod --stat-order def-first`.
Use `atk-first` on the original. Add `--melonds path/to/melonDS.exe`
to compare the two monsters and the spell in the selection screen
without completing the trade.

To [exclude Adhesion Trap Hole from trades](formats/rpg_ws.md#exclude-an-extra-trade-reward), run
`python tools/check_reward_exit.py build/eur/mod --trade-draw skip-adhesion`.
Use `original` for the unedited draw. Add `--melonds path/to/melonDS.exe`
to check payment and reload separately from the fixed ARM seed.

For the [two stat icons](arm9_main.md#move-the-atk-and-def-icons-in-a-duel),
use `python tools/check_card_info.py build/eur/mod --stat-icon-y 136`
for just the sprite and heading checks. Add `--stat-icon-y 136` to
the melonDS `--servant` command above to inspect both icons and
the two numbers on the same frame. Use 138 for the original positions.

For the [Axe of Despair exception](shift.md#keep-axe-of-despair-on-reptilianne-servant),
run `python tools/check_servant_equip.py build/eur/mod`. It tests two
equipment choices from the same hand for each target side. Add
`--allow-axe` for the same-side edit or `--allow-rival-axe` for the
[opposing edit](shift.md#allow-only-the-opponents-axe). Each mode
checks that the other side still loses both cards.
For melonDS replace `--servant` with `--servant-equip` or `--rival-equip`
respectively. Add the corresponding edit flag only for the modified ROM.

For [AI graveyard selection](shift.md#prefer-grasschopper-for-call-of-the-haunted),
run `python tools/check_revival_selection.py build/eur/mod`.
Supply the affected link directories as positional arguments.
The ten positions cover both sources, both orders, each candidate
alone and an empty graveyard. The test checks 317 pointers and seven
direct calls even if the selector moves. Use `--level-five` and
`--auto-call` for the [rule and selector edits](shift.md#limit-and-automatically-select-a-revival-target). A separate seven-target case
checks the inline limit, registry bits and command numbering.
Use `--bonus 50` or `--bonus 51` only with the corresponding score edit.
Add `--resolve` to [check placement](shift.md#follow-the-revival-through-placement)
after the prediction. This also runs the selection checks, so one
invocation per affected build covers both.
For [Call's link and removal rule](shift.md#keep-the-monster-when-call-leaves-the-field),
use `python tools/check_revival_link.py build/eur/mod` and add
`--keep-monster` only after editing the table. Use `build/eur/shift-ov003`
to check the original table at its displaced address. The same run
checks both return directions for field actions 3 and 4, both hands,
both deck orders and the remaining link count. Add `--deck-call` for
the [hand action edit](shift.md#return-call-to-the-deck-in-field-action-3).
It can run together with `--keep-monster`. A transfer to
destination 11 with the graveyard helper's flags gives different results.

For the [two-turn return](shift.md#return-laquari-before-the-second-summon),
use `python tools/check_servant.py build/eur/mod --return-entry ../hand.bin`
or supply the deck variant. Use the same option with `--servant` in
`check_melonds_replays.py` for the screen and save checks. Both require
the original field rule. The test rejects an empty target or a change
to a later choice before opening melonDS.

For the [recorded return](shift.md#edit-a-recorded-field-return), use
`python tools/check_revival_link.py build/eur/mod --replay`. This runs
the writer and four playback cases in place of the direct checks.
Use `--play-return ../hand.bin` for one exported example instead.
Pass the C edit options only when those edits are active in the build.

For the [AI revival preview](shift.md#skip-one-revival-in-the-ai-preview),
run `python tools/check_field_preview.py build/eur/mod`. Add
`--skip-call` for the example edit. The test checks five calls and
five positions with the second-pass request flag clear. It compares
both player records after the simulation. Monster Reborn leaves
0x148012EA in the unused slot at +0x560, after the one active
graveyard entry. The test checks that word separately.

For the [damage preference](shift.md#prefer-immediate-battle-damage),
run `python tools/check_attack_target.py build/eur/mod --fixed-deal --attack-order damage`.
Use `--attack-order compare` with the preference disabled. Both versions
check the three callers, direct attacks with and without a card in hand,
and the optional comparison of the attacker's own costs.

For [Guaiba's extra score](shift.md#cap-guaibas-extra-score), use
`python tools/check_attack_target.py build/eur/mod --fixed-deal --attack-order cap699`.
Use `--attack-order compare` for full comparison without the cap.
The test observes the raw forecast separately from the planner input.
Run `python tools/check_battle_preview.py build/eur` for the packed
result fields and repeat on any affected links. Use the original
story deal for this check.

For [result ties](shift.md#prefer-a-monster-on-equal-battle-outcomes),
run `python tools/check_attack_target.py build/eur/mod --fixed-deal --attack-order protops`.
The test checks all three comparison call sites, the first plan's inputs,
the visible attacks and synthetic controls with different outcome ranks.
Use `--attack-order first` on the unmodified shifted link.

For [full attacker comparison](shift.md#compare-all-attackers-before-choosing),
run `python tools/check_attack_target.py build/eur/shift-ov005 --attack-order first`
and `python tools/check_attack_target.py build/eur/mod --fixed-deal --attack-order compare`.
Check the evaluated zones as well as the actual attacks. Moving Guaiba
to the front produces the same visible result with a different plan.

For [active monster priority](shift.md#give-an-active-monster-attack-priority),
run the turn four test with `--attack-order first` on the unmodified
link and `--fixed-deal --attack-order guaiba` on the priority edit
with the fixed story deal. The test also calls the adjustment in
isolation on copies of the field. The Breakthrough! nodes are synthetic.
Cases cover first match, wrong kind and value, a disabled monster,
an absent candidate, empty and singleton lists and both buffer guards.

For the [attacker tie break](shift.md#break-a-tie-between-attackers),
run `python tools/check_attack_target.py build/eur/shift-ov005 --attack-order first`
on the moved overlay. Use `build/eur/mod --fixed-deal --attack-order last`
for the edited story deal and comparison. Both runs follow the opening
through turn four. Check the first plan, selected zone, declarations,
targets, damage, surviving instances and extra summon. Omit the order
option for the shorter turn two check.

To [decline an attack](shift.md#pass-instead-of-attacking-with-one-monster),
run `python tools/check_attack_target.py build/eur/mod --pass-guaiba`
with the attacker edit. Run again with `--salida` in place of
`--pass-guaiba` for the other shop opponent. Add `--fixed-deal` to both
commands if the story code sets the seed and first turn. The test
checks 66 calls to the attacker selector and both planner calls.
The Narumi case also tests one and two candidates, a different
attacker and the mode and option boundaries.

For the [participant cap](shift.md#change-one-opponents-hidden-monster-estimates),
run `python tools/check_hidden_field.py build/eur --profiles original`
or use `build/eur/mod --profiles narumi` with participant 31 and cap 1.
Both runs play the same opening against Narumi and Salida Noula in
ARM. They check the estimated and revealed stats, the attack decision,
survivors, LP and the next draw for a pass. Separate RAM copies test
the LP boundaries, active Traps, perspective, duel setup, participant
ID and deck row. The two profiles require the original substitute and
zero bonuses. Use `--fixed-deal` only with the story reads replaced.

For the [independent hidden stats](shift.md#tune-hidden-atk-and-def-separately),
use `python tools/check_hidden_field.py build/eur/mod --defense-bonus 1100`.
The duel asserts the original substitute and ATK, the new DEF and
the real stats after revealing the defender in a temporary RAM copy.
The turn-three draw occurs at update 353 with this edit and 413 with
`--blue-eyes`. Keep the edits separate. For other bonus values, pass
`--records-only` and the expected `--attack-bonus` and `--defense-bonus`.
This tests both perspectives, the signed mode, percentage limits,
rounding and the separate battle threshold. It also checks the
doubling branch with a synthetic ID in zone 5.

For the [hidden card estimate](shift.md#change-how-the-ai-estimates-a-hidden-card),
run `python tools/check_hidden_field.py build/eur`. Use `--records-only`
for the two perspectives, revealed cards, level boundaries, Magical Hats
and cache invalidation on a moved link. The full scenario checks the
actual and assumed CIDs, cached ATK and DEF, attack, removal or survival
and both LP totals. Add `--blue-eyes` for the edited substitute and
`--fixed-deal` when the story code supplies side 0 and seed 44967.
The guide includes a manual melonDS comparison with the same opening.

For the [defender tie break](shift.md#break-a-tie-between-defenders), run
`python tools/check_attack_target.py build/eur --defender-tie patrician`.
Repeat with `build/eur/shift-ov003` and `build/eur/shift-ov005` when
moving the field or AI code. Use `--defender-tie vampire` on the edited
link. The test checks both target orders and compares each monster
with Helpoemer. It verifies the AI's visibility check, the two forecasts,
the answer, damage, removal and survivor. With the optional comparison
off, neither tied result displaces the other. The staged field exists
only in ARM memory. Omit the option for the ordinary shop duel.

For [target damage](shift.md#choose-a-defender-by-damage), run
`python tools/check_attack_target.py build/eur/mod --fixed-deal --target-damage`.
Remove `--target-damage` for the control. Check that the same two
forecasts reach the comparator and the exclusion mask stays zero.
For the [minimum advantage](shift.md#set-a-minimum-damage-advantage),
replace `--target-damage` with `--target-min-gain 1100` or
`--target-min-gain 1101` to match the build. Append
`--melonds C:/tools/melonDS.exe` to check the fixed turn on screen.
The two builds leave 6600 and 7700 LP respectively.

For [AI attack targets](shift.md#choose-the-defender-for-an-ai-attack),
run `python tools/check_attack_target.py build/eur`. Pass
`build/eur/shift-ov005` for the moved overlay. Use `build/eur/mod` and
`--prefer-skull` for the preference edit. Add `--fixed-deal` only with
the two story setup edits. The test checks the four external calls,
the search arguments, target, damage, LP and graveyard instance.
Use `--save PATH` to create a fresh shop save for the manual duel.

For the [battle status filter](shift.md#adjust-the-battle-status-filter),
pass `--status-tolerance 1` on the edited link. The test checks the
normal attack first. On copies it varies the attacker's predicted
status, compares both orders in ordinary and forced mode and checks
both sides' cache entries. It runs the linked evaluator on these cards
and supplies return values separately to test the cap and second call.

For [AI battle predictions](shift.md#value-one-direct-attack-in-the-ai-preview),
run `python tools/check_battle_preview.py build/eur/mod`. Add
`--prefer-idol` for the one-point edit and `--accept-zero` for the
[direct attack option](shift.md#accept-direct-attacks-with-zero-predicted-damage).
Use both flags when both edits are active. The check covers twelve
calls to the preview, 26 calls to the target helpers, zone and status
fields, direct attacks and a defender. It counts preview calls on
a cache hit, a forced recalculation and a cleared ready
flag. It reads predicted damage, target masks and both score pairs,
then runs rules 455 to 457 on the three solo side 0 positions.

For [field score differences](shift.md#break-field-score-ties-at-minus-one),
run `python tools/check_field_delta.py build/eur/mod`. Add
`--break-minus-one` for the tie edit. This checks six callers,
secondary reads and the responses of rows 68 and 69 for seven
score combinations per side. The test prepares the scores and
runs the linked callbacks, including the follow-up checks.
For the [Falcon edit](shift.md#let-prime-material-falcon-check-its-zone), add
`--falcon-zone`. Use both flags if both edits are active. The test
checks all 16 candidate addresses, an identical copy outside the
stack, single bits, an adjacent zone, a same-side candidate and
both signs of the primary difference.

For [AI field scores](shift.md#treat-small-positive-field-scores-as-neutral),
run both field tests below. Add `--neutral-1800` to both commands for
reader edit or `--best-score` for the [refresh edit](shift.md#keep-the-higher-field-score-after-one-pass).
Each test checks 251 calls to the two readers, six to the difference
function, 11 to the candidate mask reader and 15 to the refresh.
It counts evaluator entries on an empty field, checks forced and
nested refreshes, then supplies a second-pass request with Thousand-Eyes
Idol in play. The rule tests start a fresh local deal for each position
and let the ARM code calculate both scores. Replacing a card after the first
evaluation can leave stale values. A replay uses recorded choices
and cannot verify these AI decisions.

For [field attributes](shift.md#change-field-attributes), run
`python tools/check_field_attribute.py build/eur/mod`. Use
`--dark-only` or `--blue-wind` for the corresponding source edit.
Use `--earliest` for the [field priority edit](shift.md#prefer-the-earlier-field-attribute).
The ARM test checks 172 reader references, five external references
to the resolver, both sides of the field and phase rules 456 and 457.
It supplies the field and DNA Transplant declaration. Pass additional link directories
to check the same cases after shifting overlay 3 or 5.

For [field type masks and Rivalry](shift.md#let-laquari-count-as-a-machine),
run `python tools/check_field_race.py build/eur/mod`. Add
`--laquari-machine` for the extra type and `--machine-zombie` when
also editing DNA Surgery. The test decodes 203 references from the two
linked overlays, checks membership and order, calls the phase rule and
replays a duel. The rule test supplies the field after a local deal.

For the [AI declaration](shift.md#change-ai-attribute-preferences),
run `python tools/check_ai_attributes.py build/eur/mod`. The test stages
a trap and monsters after a deal, traces the ARM reply and checks both
field masks. It also restarts job 12 with only DARK, FIRE, EARTH and
DIVINE allowed. Add `--prefer-water` for the tie change and
`--laquari-wind` for the extra row. A replay uses a recorded answer
and cannot verify the AI's decision.

For [DNA Transplant](shift.md#change-the-attribute-declared-by-dna-transplant),
run `python tools/check_dna_surgery.py build/eur/mod --transplant` and
`python tools/check_melonds_replays.py path/to/melonDS.exe build/eur/mod --dna-transplant`.
Add `--water-wind` to both commands for the edited callback. The first
checks three declarations, the two other callback users and playback
in ARM. The second checks the WATER recording in melonDS through the
return to Records. Use the ARM check for the field value.

For the separate [menu edit](shift.md#limit-dna-transplant-choices),
use `--exclude-water build/eur` on both commands. Keep the unedited
link at `build/eur`. The ARM test checks all seven cursor positions,
the AI request and the field choices for Gozen Match and Battle of the
Elements. It records LIGHT and DIVINE on the edited build. The WATER
recording comes from the original build and plays on the edited one.
The emulator check follows that last replay through the result screen.

For [DNA Surgery on the field](shift.md#change-the-type-declared-by-dna-surgery),
use `python tools/check_dna_surgery.py build/eur/mod` and
`python tools/check_melonds_replays.py path/to/melonDS.exe build/eur/mod --dna-surgery`.
Add `--machine-zombie` to both commands for the edited callback.
The ARM test checks declarations 1, 7 and 22, replays all three, and
checks the other key 0x0EB4 separately. The emulator plays declaration 7.

For [DNA Surgery in the graveyard](shift.md#apply-dna-surgery-to-the-graveyard), run
`python tools/check_field_value.py build/eur/mod`. Add `--dna-graveyard`
only with the edited key. The test checks command packing, carry, wrap,
queue limits, both sides, a monster that skips the write, field order
and the two AI scores. It supplies the selection through query memory.

Use `--first last-turn` to check the [discard order](shift.md#reverse-the-last-turn-discard-order)
in melonDS on the reference, shift-ov003 and shift-handoff links.
On the reference ROM, `last-turn-win` and `last-turn-draw` play
[rows 3 and 6](shift.md#last-turn-playback-and-lp-in-melonds). They
check the outcome and the different block counts. Run the
[Garnet edit](formats/cards.md#change-a-battle-result-with-one-atk-edit)
separately with the PAC ROM.
On all 19 links, `last_turn` tests both turn owners with five cards each.
`last_turn_battle` checks six discards followed by four across both wins
and a draw. Use `--reverse-discards` separately with the edited build.

Use `--first traps.eur` to prioritize [Drop Off and Fiend Comedian](shift.md#change-the-fiend-comedian-deck-requirement).
All 19 links check the discard and replay, four activation decisions and
both coin faces with both answers. Each link also records and replays
two five-turn duels without staging either graveyard.
Use `--first fiend-comedian` to watch [both calls](shift.md#replay-fiend-comedian-in-melonds)
in melonDS on the reference build. The job requires both original outcomes,
the return to Records and a successful save reload.
Test the stricter activation check with
`--reserve 1` and the [reversed outcomes](shift.md#reverse-the-fiend-comedian-coin-outcomes)
with `--reverse-coin` on their respective edited links.
Use `--first drop-off` for the [saved replay](shift.md#drop-off-and-the-drawn-card)
on the reference, shift-ov003 and shift-handoff links in melonDS.
If playback has not started after three seconds, the driver can press A
once more while the same replay details remain visible and the row
matches. It logs the retry. Once the detail pane disappears or turn one
appears, the driver waits for playback without sending duel inputs.

To test the [C time limit](formats/rpg_ws.md#limit-torus-race-in-c), run
`python tools/check_story_race_limit.py build/eur build/eur/mod`.
Add `--melonds C:/tools/melonDS.exe` to check the clock and outcome.
The comparison requires identical NitroFS files. Use `--limit-rom`
with the separate script edit below.

For the [survival rule](formats/race.md#win-a-time-trial-by-surviving),
add `--expiry timeout` or `--expiry survival` to test just the
seven-second race. Both options compare the original and modified
requests. The emulator checks the clock and the dialogue specific
to each outcome.

Use `--only story_race.eur` for the [story course selector](formats/rpg_ws.md#change-a-story-race)
and [clock](formats/rpg_ws.md#change-a-story-time-limit) on the first four
links. The five batches cover all 19 links. The
`race` job [drives the opening straight](formats/race.md#drive-the-opening-straight)
on the original build. Test the separate course and object edits with
`--course-rom` and `--road-rom` respectively. Use `--limit-rom` separately
with the seven-second edit to check the full clock range in ARM and
the timeout and return to the story in melonDS.

The same ARM jobs check the [finish rules](code_progress.md#race-finish)
for all seven modes and both values of story variable 8 in the time trial.
Test the [row 120 edit](formats/race.md#finish-on-the-opening-straight)
separately with `--short-finish` in ARM and `--finish-link` in melonDS.
The ARM jobs also run the [victory write](formats/rpg_ws.md#save-a-victory-variable)
with three results for variable 8. Use `--victory-rom` and `--loss-rom`
separately with the shortened race for the PAC comparisons, field saves
and Continue in melonDS. For [Klaus's conditional reply](formats/rpg_ws.md#choose-a-line-by-saved-value),
use `tools/check_story_home.py` in ARM and `tools/check_melonds_race.py`
in melonDS with `--reply-rom` and the 180-second limit. Both saves
resume on the same edited ROM. Restore the C condition, time limit,
`before_message.csv` and `message_if.csv` after testing.

For [the optional hint](formats/rpg_ws.md#offer-a-hint-before-a-line),
pass `--choice-rom build/eur/pac/yugioh2011_eur.nds` to
`tools/check_story_home.py` and `tools/check_melonds_race.py`.
Both expect only the menu edit in the home script. Yes selects line
120. No and B both keep 52. The emulator checks all three exits.

For a [new hint in seven languages](formats/rpg_ws.md#write-a-localized-hint),
add `--table ../hint/text/hom01_extra.csv` to both commands. The ARM
check renders the new reply and checks the other two message IDs.
Pass `--language SP` to the emulator check to compare the Spanish
line 149 with the ARM rendering and verify both exits to line 52.

For [two consecutive lines](formats/rpg_ws.md#add-a-conditional-second-line),
use `--followup-rom build/eur/pac/yugioh2011_eur.nds` with
`tools/check_story_home.py` and `tools/check_melonds_race.py`.
The ARM test checks both exits and the English text. The emulator
uses two prepared saves and checks the return to the map in each.

For [a translated second line](formats/rpg_ws.md#append-a-translated-line-after-a-win),
add `--table ../followup/text/hom01_extra.csv` to both checks.
ARM compares the packed script, indexes and text with the supplied
edits, renders both paths in seven languages and checks all 0x4AC
story bytes after closing the conversation. The variable checks also
cover 0x5A3B and 0x5A3D. Portrait and wait commands are acknowledged
by the test. In melonDS use `--language SP` to check the original
Spanish reply, the new page on the matching save and both exits.
The original page may linger after confirmation. A matching message
ID alone cannot establish that the correct translation appeared.

For [a Latin font change](formats/lcfont.md#preview-a-letter-in-dialogue),
run `tools/check_story_font.py` on the affected link. Use `--sheet` to
preview a custom PNG and add `--rom` and `--emulator` to compare the
original and edited captions at home without driving a race.

For [new home dialogue](formats/rpg_text.md#add-new-dialogue-at-home),
run the same two scripts with `build/eur` and `--new-rom`. The emulator
uses two prepared saves and skips the race. Use this shorter test when
only the new line and its condition change. Select Spanish with
`--language SP` on the melonDS command. English is the default.
For other translations or extra rows, [preview the table](formats/rpg_text.md#preview-a-translation-before-rebuilding)
with the ARM check. It renders all seven languages and checks the
original Spanish reply on the other branch.

For [one translation's speed](formats/rpg_text.md#set-the-speed-of-one-translation),
pass the edited `--table` and `--new-rom` together to `check_story_home.py`.
Compare the ARM update counts against the plain CSV. Use `--paced-rom`
in `check_melonds_race.py` for the English example. It checks the
completed replies and the map after each tap.

For [Richard's Duel option](formats/rpg_ws.md#change-the-opponent-after-richards-invitation),
run `python tools/check_bik01_duels.py build/eur/mod build/eur/pac/yugioh2011_eur.nds`
on the isolated event 780 edit. It checks the original and edited
openings of all three bike shop invitations. In melonDS compare
Richard's invitation and the next opponent panel with the same save.

To check [the bike shop win route](formats/rpg_ws.md#return-to-the-bike-shop-after-a-win),
run `python tools/check_bik01_return.py build/eur build/eur/pac/yugioh2011_eur.nds`
with only event 780 set to `shop`. Compare the memory board with the
direct return in melonDS using the same five-card opening win.
Choose a hand in the turn contest and decline the replay.

For [Richard's prize](formats/rpg_ws.md#change-a-bike-shop-prize),
keep the original routes, change only event 780's fourth candidate
to 4007 and append `--prizes` to the same ARM command. Use the
separate test saves from the example in melonDS. Check the revealed
card, surrender and return to Richard.

For [Richard's reply by DP balance](formats/rpg_ws.md#choose-a-reply-by-dp-balance),
run `tools/check_story_bik01.py` with `--table` before packing and
`--new-rom` on the isolated edit. For `mode=append` add `--append` to
both commands. Compare the seven preview images. In melonDS select
Talk with 99 and 100 DP on the same edited ROM. Keep the interaction
range fixed. In append mode, check the original line both times and
advance to the tip only at 100 DP. Check the return to the map.

For [West's new victory line](formats/rpg_text.md#add-a-victory-line-for-west),
use `tools/check_story_west.py` with `--table` for the seven translations
or `--new-rom` for the packed example. Use `--west-rom` with the row 120
link in `tools/check_melonds_race.py` to compare two wins through the
next day. The ARM check also covers timeout and result zero.

Use `--first race_edge.eur` for the first of five [race placement](formats/race.md#widen-a-road-and-move-an-object)
batches. All 19 links check the original and widened roads, plus the failure
path when the row 10 edit lacks the wider road. Test the separate PAC build with `--rom`.
For [the single-coordinate edit](formats/race.md#move-a-patch-across-the-straight),
run `check_race_edge.py --mirror` on the affected link and use `--patch-rom`
in the melonDS driver. For [the center-line speed comparison](formats/race.md#keep-the-center-line-clear),
use `--clear-center` and `--clear-rom` instead. The standard batches omit both examples.
For [object damage](formats/race.md#change-race-object-damage), run
`python tools/check_race_impact.py build/eur/mod`. Add `--common 9 --type2 7`
for the combined edit or `--type0 9` for the isolated obstacle. The ARM
test supplies type 1 and 2 points in memory. For the [life gauge comparison](formats/race.md#compare-the-life-gauge-in-melonds),
use `--impact-rom` in the melonDS driver and add `--impact-damage 9`
only for the edited run.
For [equipment life](formats/race.md#change-life-by-equipment), run
`python tools/check_story_race.py build/eur/mod --beta-life 100 --armor-life 20`
for both edits. Drop the option for each unchanged row. The course
override must remain at zero. Toru uses frame 4 without armor, so
the edited screen check takes `--start-life 100` with `--impact-rom`.
For [rider cues](formats/race.md#swap-two-rider-cues), run
`python tools/check_race_steering.py build/eur/mod --driver-cues stock`
or replace `stock` with `swap` after switching the first two IDs.
The check intercepts the sound library for start and stop, then
removes those hooks before tracing pitch commands.
For [impact sounds](formats/race.md#swap-two-impact-sounds), use `swap-impact`
after exchanging event slots 4 and 5. The same check exercises both
sides of the speed threshold, fatal damage and rival contact. It feeds
clear, crash and timeout results into the phase 4 dispatcher.
For [crash cleanup](formats/race.md#stop-the-crash-effect), use
`--driver-cues fade-crash`, `fade-alt` or `fade-both` for the
normal path, the alternate path or both. The check covers all four
low-bit combinations on a crash, both timeout paths, a win, result
62 and calls changing one mask or the fade. Restore both options to
1 and run `stock`.
For [one list and pattern](formats/race.md#change-the-odds-for-one-race-prize-list),
set `RACE_PRIZE_OVERRIDE_LIST` to 3 with stock cards, run `ninja mod`
and use `python tools/check_race_rewards.py build/eur/mod --cutoffs 3 0 40 60`.
Seed 17 must give 3527 and 3543 on the direct return and in the
results screen draw. The script replay then checks five grants.
Add `--pair` to replay the two seed 17 grants instead. With
`--pair --melonds path/to/melonDS.exe`, the [field save check](formats/race.md#save-and-reload-two-race-cards)
requires both captions and pictures, the 10 DP receipt and a save in
`tow04`. ARM reloads that save and checks both cards and the balance.
Add `--restart` to continue from this cartridge in a new melonDS process
and save again. Require generation 4, both prizes, 110 DP and all six
reward variables cleared.
Use `--cutoffs` and `--edited` separately. Restore −1 before the
global example below.

For [race pickup cards](formats/race.md#change-race-pickup-cards),
run `python tools/check_race_rewards.py build/eur`. After the two edits
and `ninja mod`, run `python tools/check_race_rewards.py build/eur/mod --edited`.
The boundary cases supply random rolls. The direct return uses the
game's random generator. The script replay checks the whole collection
after each grant, including repeated cards, and skips picture and text
handlers. On Windows, add `--melonds path/to/melonDS.exe` to each
command to [check the first prize](formats/race.md#check-the-first-race-card-in-melonds)
and the 10 DP receipt in a temporary English save. The check stops
before payment. The ARM replay now continues through the payment.

For the [combined payment and card check](formats/race.md#save-a-pickup-payment-with-two-cards),
use `--pair --pickup-dp 10` on the original link and `--pair --pickup-dp 25`
on the edited link with `tools/check_race_rewards.py`. Each runs a zero-DP
control and one paid case with the same two prizes. The test checks the
collection before and after the balance write. Add `--restart --melonds
path/to/melonDS.exe` to check the paid case across two saves. This path
uses the original card odds and skips the unrelated cutoff sweep.

For the [simulator shortcuts](formats/race.md#swap-the-simulator-shortcuts),
use `python tools/check_race_menu.py build/eur/mod --swapped`.
The original link expects X for equipment and L for records. ARM
checks the changed keys and the shared edge of the two unchanged
touch targets. The return checks skip resource teardown and equipment
application, then verify that a second exit cannot reuse the same marker.

For the [simulator menu](formats/race.md#shorten-the-simulator-countdown),
run `python tools/check_race_menu.py build/eur` and
`python tools/check_race_menu.py build/eur/mod --frames 15`.
The check follows the status 3 callback into overlay 32, counts sound
updates before cleanup and checks seven exit cases including conflicting
requests. It stops before the next destination runs.

To check the [course 5 screen bypass](formats/race.md#skip-the-results-screen-on-a-course-5-story-win),
use `--pair --pickup-dp 10` on the original link and add `--direct` on
the edited link. Both exercise the race close and queued results callback.
The screen cases stop at graphics setup. The direct cases check the
field request and the two grants before any optional melonDS run.

For [course 5 pickup values](formats/race.md#change-course-5-pickup-values),
edit the first value to 25, run `ninja mod` and use
`python tools/check_race_pattern.py build/eur --edited build/eur/mod --values 25 50 100`.
This checks all five object indices, the equipment flag, result export,
the direct story return and the DP balance on success and failure.
The script replay bypasses item presentation and scene handlers.

For the [mode 5 results screen](formats/race.md#change-the-results-screen-award),
change the first award to 125, build `ninja mod` and run
`python tools/check_race_pattern.py build/eur --edited build/eur/mod --screen-awards 125 150 200`.
The linked test calls the row and total formatters, repeats the total
on the same screen and checks a near-full balance. It supplies the
screen state. It also checks mode 1 and both screen flags on a loss.

For the [KPC-200 pickup bonus](formats/race.md#choose-which-controllers-multiply-race-pickups),
set bits 1 and 7 in `PICKUP_BONUS_CONTROLLERS`, build `ninja mod`
and run both commands with the same controller list.

```sh
python tools/check_race_pattern.py build/eur --edited build/eur/mod --bonus-controllers 1 7
python tools/check_race_steering.py build/eur/mod --bonus-controllers 1 7
```

In melonDS let the loaner set the flag. Keep the pickup values and
the multiplier unchanged.

To [change the race pickup multiplier](formats/race.md#change-the-race-pickup-multiplier),
restore the stock pickup values, set `RACE_PICKUP_MULTIPLIER` to 2,
run `ninja mod` and use
`python tools/check_race_pattern.py build/eur --edited build/eur/mod --multiplier 2`.
The controller 7 total falls from 480 to 320. Controllers 1 and 2
keep 160. The same test checks object groups, finish flags and
lap times exported by the shared routine.

For the [course 5 object pattern](formats/race.md#choose-the-course-5-object-pattern),
run `python tools/check_race_pattern.py build/eur` on the original.
After changing the macro to 2 and running `ninja mod`, add
`--edited build/eur/mod --pattern 2`. This checks seven story requests,
seven controls and four isolated pickups. The separate melonDS check
uses a temporary script to inspect the timing table during a race.

For the [course 5 player](formats/race.md#lower-the-player-pitch-on-course-5),
use `python tools/check_race_steering.py build/eur/mod --course5-pitch`
after enabling the matching configure option. Use `--controls stock` on
the same link to check relative motion. Run `pytest tools/test_course5_pitch.py`
for the object and relocation guards.
For [speed-dependent pitch](formats/race.md#change-pitch-with-speed),
run `python tools/check_race_steering.py build/eur/mod --pitch-scale 5000`
or use `2696` for the lower setting. This runs the acceleration control
and checks the sound commands without audio playback.
For [the loaner side part](formats/race.md#give-torus-loaner-side-armor),
use `--loaner-side 0` for stock or `--loaner-side 4` for Side Armor I in
both `check_story_race.py` and `check_melonds_race.py`. The first checks
the radar pointer, table offsets, race settings and restored profile.
The second compares the opening gauge to the expected width for one build.
Keep the original scripts and equipment tables in overlay 28.
With the [row 120 finish and loaner](formats/race.md#win-and-return-the-loaner)
together, add `--short-finish` to the selected `--loaner-side` command
in both tools. The melonDS check now continues through victory, Save
and Continue. Each invocation checks one side part on one link.

For [the player's own equipment](formats/race.md#keep-the-players-equipment-in-torus-race),
pass `--equipment-rom build/eur/pac/yugioh2011_eur.nds` to the story
race and melonDS checks. Use stock parts, course, life and finish rules.
To [save after a timeout](formats/race.md#save-and-reload-the-runners-equipment),
use `--loaner-save-rom` in melonDS for the seven-second timer alone.
With the equipment edit and timer together, use `--equipment-save-rom`
in both checks. Each melonDS invocation drives one race, saves and
restarts. The ARM check compares both loadouts with the same time limit.

For the [opening road](formats/race.md#boost-the-opening-road), compare
`--surface stock` and `--surface opening` in `check_race_steering.py`.
These check all course records before running the loader, including the
terminators and the ordering of the driver routes. Use `--surface-link`
in `check_melonds_race.py` to compare travel at two seconds.
For [a slow road](formats/race.md#slow-the-opening-road) use
`--surface slow` and `--slow-road-link`. The latter requires a clear lead
for the original at both two and eight seconds.
Use `--surface gentle` for the combined road and protection edit.
The ARM test removes objects, checks the speed threshold without drag
and enters the contact loops with prepared registers. It also checks
the five other slots using individual contact bits.

For [Turbo Jet](formats/race.md#change-turbo-jet-duration), use
`tools/check_race_steering.py --jet stock` or `--jet disabled` with
the matching link. The ARM check supplies contacts and tests both
speed limits. Use `--jet-roms` with the same pad and profile script
in both builds to compare the opening straight in melonDS.

For [manual boost](formats/race.md#change-manual-boost), run
`tools/check_race_steering.py` with `--boost stock` or `--boost strong`.
The melonDS comparison takes two ROMs with the same profile equipment
script. The ARM check uses a supplied profile and intercepts the loaner flag.

For the [Rapid Chip start window](formats/race.md#change-the-rapid-chip-start-window), run
`python tools/check_race_steering.py build/eur/mod --chip rapid`
with chip 13 on the loaner. Use `early` with the early start enabled
and `stock` after restoring both files. The ARM replay supplies
the countdown, keys, settings and save flags. It checks all 16
rank selections, the first and last accepted updates, cancellation,
the course 5 bypass and the first speed increment.

For the [player input cost](formats/race.md#change-the-start-boost-cost-during-player-input),
use `python tools/check_race_steering.py build/eur/mod --chip early --start-cost 100`
with chip 13, early start and a 360-tick timer. The cost option also
accepts `--chip short` for the four-tick setup. The ARM check covers
a partial final step, the line bit, normal acceleration on expiry,
input suppression, AI control and a second rider. Compare against
the same link at cost 1 with the faster expiry first in melonDS.

To [shorten the start boost](formats/race.md#shorten-the-start-boost), keep chip 13 and early
starts enabled in both builds. Use `--chip early` for 360 ticks and
`--chip short` for 4. Run `python tools/check_melonds_race.py C:/tools/melonDS.exe build/eur/mod --start-boost-link ../long-start`
with the short link first. The clock must show speed lines only
on the long run at one and two seconds. Both bikes must move.

For [Quick Chip I](formats/race.md#change-quick-chip-i), run
`python tools/check_race_steering.py build/eur/mod --chip stock`.
Use `loaner` for chip 10 on Toru's bike and `strong` after also
increasing its acceleration bonus. The test supplies equipment IDs,
intercepts the loaner flag and enters the phase counter block with
prepared registers. It checks all 16 row selections, the first
increment on two frames and the switch from 599 to 600. Road flags
are supplied in memory without dispatching contacts.

For [player controls and speed factors](formats/race.md#change-throttle-and-early-acceleration),
run `python tools/check_race_steering.py build/eur/mod --controls stock`.
Use `auto`, `fast` or `both` for the edits. The test supplies equipment,
input and counters, intercepts the loaner flag and runs the linked
readers and speed update. It enters the movement, course 5 and object
blocks with prepared registers. Use `--pitch-scale 5000` on the stock
link to check both endpoints of the course 5 pitch range.

For [Beta Frame I braking](formats/race.md#change-braking-for-one-frame),
use `--controls stock` on the base and `--controls brake` after
doubling the brake step. The ARM check also covers release events,
the zero floor, frame 10, three side parts, launch and the speed limit.
In melonDS compare the brake contribution after subtracting drag.

For [coasting drag](formats/race.md#change-coasting-drag), run
`python tools/check_race_steering.py build/eur/mod --controls drag`
with the frame 4 divisor set to 350. The check covers the low-speed
rounding threshold and varies the divisor in ARM memory. Release A
without pressing B to measure drag alone in melonDS.

For [launch acceleration](formats/race.md#change-launch-acceleration),
use `--quick-start` with `tools/check_race_steering.py build/eur/mod`
and `--acceleration-link build/eur/mod` with the melonDS race driver on
`build/eur`. Use the original engine, load and steering values.

For [load capacity](formats/race.md#raise-the-load-capacity-of-a-frame),
use `--raised-capacity` with `tools/check_race_steering.py build/eur/mod`.
Run the melonDS race driver on `build/eur` with `--capacity-link build/eur/mod`
to compare acceleration at two seconds. Keep the steering fields unchanged.

For [course steering](formats/race.md#change-steering-by-course), run
`python tools/check_race_steering.py build/eur --course-steering stock`.
Use `build/eur/mod --course-steering slow` for the course 1 edit.
The test checks all three pointers, selects each row on the first
road and tests a second frame. Use the same melonDS comparison
as for the frame edit below.

For [frame steering](formats/race.md#slow-the-steering-of-one-frame), run
`python tools/check_race_steering.py build/eur/mod --slow` on the edited
link. Use `--steering-link build/eur/mod` in the melonDS race driver
with `build/eur` as its stock link. Both tests expect the original track.

For [starting life](formats/race.md#change-starting-life-on-course-1), run
`python tools/check_story_race.py build/eur/mod` and the same melonDS
comparison. Add `--start-life 100` to both for the edit. Keep stock
damage and protection. Run the impact check without overrides for
the other riders and the effect window.
For [obstacle protection](formats/race.md#change-protection-after-an-obstacle-hit),
keep the five-point damage. Pass `--object-cooldown 150` or
`--object-cooldown 15` to both checks. Only the screen check needs the
relocated object and `--impact-rom`.

For [type 3](formats/race.md#change-the-two-type-3-impact-zones),
`tools/check_race_impact.py` constructs a slot 4 object in memory and
checks the radial limits and animation threshold. Use `--type3 edited`
for the 22/20/45 example. The melonDS check also needs `--type3-rom`
with the single replacement on row 10. Only the ARM replay identifies
which zone hit the rider.

For [type 8](formats/race.md#change-type-8-damage-and-duration),
use `tools/check_race_impact.py` with `--type8 15 --type8-duration 90`
on the edited link. Omit both flags on the original. The ARM check
keeps one two-segment shape and changes its type to test the dispatcher,
including misses, protection, the display transform and a repeat hit.
The display check runs just the timer block in `Race_UpdateDriverEffects`.

For [type 4 alone](formats/race.md#disable-only-the-type-4-slowdown),
add `--no-type4-slowdown` to the edited link's `--clear-center` or
`--mirror` check in `tools/check_race_edge.py`. Keep the shared factor
at 3686. The test dispatches a real patch on a copy of the road with
and without bit 1. It also checks protection and supplies the first
corner for types 5 and 6. Use `--speed-link` for the screen comparison.

For [the shared speed factor](formats/race.md#change-the-patch-speed-factor),
add `--patch-factor 4096` to the edited link's `--clear-center` check.
Use `--speed-link build/eur/mod` with the base link in melonDS. The
driver compares the two runs with identical NitroFS contents.

For [dialogue margins](formats/rpg_text.md#move-the-dialogue-body), use
`tools/check_story_tags.py --origin 8 136` on the original link and
`--origin 6 138` on the edited one. The extra checks cover all three
rows, a double-width glyph at column 39, a timed pause, Latin byte
substitutions and the speaker position. Use the same short packed line
on both builds to compare the prompt area separately in melonDS.

For [caption alternatives](formats/rpg_text.md#choose-a-caption-branch), use
`tools/check_story_tags.py` on the affected links. The default checks
both profile values. Use `--branch M` or `--branch F` for a fixed choice.
With `--packed`, supply the ROM containing the edited Klaus line
and use its matching `build/eur/mod` link. Add `--melonds` with the
emulator path to check the displayed text and return to the map.

For [inserted names](formats/rpg_ws.md#speed-up-inserted-names), run
`tools/check_story_sound.py` with `--insert-cap 0` on the original
and `--insert-cap 1` on the edited link. Check that the name takes
six fewer updates and both surrounding letters retain their spacing.

For the [Starter Deck extra list](formats/save.md#add-an-extra-card-to-starter-deck),
run `python tools/check_shop_list.py build/eur --rom build/eur/pac/yugioh2011_eur.nds`
with the two edited decks. Expect 40, 44 and 40 delivered copies.
Run `python tools/check_melonds_purchase.py C:/tools/melonDS.exe build/eur --starter --rom build/eur/pac/yugioh2011_eur.nds`
to check payment, stock, copies, booster coverage and a reload. Omit
`--rom` for the original decks with the same linked code.

For a [mixed cart](formats/save.md#change-the-price-of-dragons-roar),
run `python tools/check_shop_list.py build/eur` and
`python tools/check_melonds_purchase.py C:/tools/melonDS.exe build/eur --deck-price 2000`.
Use `build/eur/mod --deck-price 1000` for both commands after the price edit.

For [one booster from each of two boxes](formats/save.md#set-different-rarities-for-two-boxes),
run `python tools/check_shop_draw.py build/eur/mod --tier 2 --tier32 3`
and `python tools/check_melonds_purchase.py C:/tools/melonDS.exe build/eur/mod --split --tier 2 --tier32 3`.
The first checks both draws with a shared seed. The second verifies
stock, payment and each box's coverage through a profile reload.

For [a card shared by two boxes](formats/save.md#change-one-rarity-for-a-card-in-two-boxes),
run `python tools/check_shop_overlap.py build/eur` and
`python tools/check_shop_overlap.py build/eur/mod --rom build/eur/pac/yugioh2011_eur.nds --promoted`.
Add `--melonds C:/tools/melonDS.exe` only with the temporary seed and
tier controls in the guide, using the mod link for both runs.
For [Blue-Eyes and seven other shared cards](formats/save.md#edit-one-of-eight-shared-cards),
add `--multiple` to both commands and use the pack 1 and 32 controls.
Check for two copies of Malevolent Nuzzler in both runs and one extra
Blue-Eyes in the edited save. Pack 32 should fall from 14% to 12%.

For [booster counters](formats/save.md#save-booster-counters-by-pack-id),
run `python tools/check_shop_list.py build/eur/mod --by-pack` and
`python tools/check_melonds_purchase.py C:/tools/melonDS.exe build/eur/mod --counters pack`.
On the original link omit `--by-pack` and use `--counters row`.
The ARM test toggles pack 5 and rebuilds the shop after saving.
The emulator uses a prepared counter byte and an empty collection.

For [the next purchase](formats/save.md#check-the-fifth-card-on-the-next-purchase),
run `python tools/check_shop_repeat.py build/eur` or
`python tools/check_shop_repeat.py build/eur/mod --by-pack` after
enabling the counter edit. Both test pack 5 locked and available in
ARM. Use `--melonds C:/tools/melonDS.exe` only with the temporary
seed and tier controls in the guide. It buys one booster per boot.

For the [Card List threshold](formats/save.md#change-when-a-booster-gets-a-card-list),
run `python tools/check_menu_unlocks.py build/eur`. For the edit use
`build/eur/mod --card-list 79`. The ARM check includes the first and
last regular boosters, multiple lists, repeat visits and a forced
notice. In `tools/check_melonds_menu_save.py`, use `--card-list 80` for
the original rule and `--card-list 79` for the edit. The saved row
stays at 79% in both tests.

For the [visible list and pack contents](formats/save.md#move-a-card-out-of-an-unlocked-list),
run `python tools/check_card_list.py build/eur`. After lowering the minimum,
use `build/eur/mod --minimum 79` and repeat with
`--moved-rom build/eur/pac/yugioh2011_eur.nds` for the CSV edit. Add
`--melonds C:/tools/melonDS.exe` to check the selector, percentage and
first displayed card against the same collection.

For a [pack edit with an existing collection](formats/save.md#reprice-a-booster-after-a-pack-edit),
run `python tools/check_shop_reprice.py build/eur/mod build/eur/pac/yugioh2011_eur.nds`
with the same 9% discount in both builds. Add `--melonds C:/tools/melonDS.exe`
to compare the visible percentages, prices and purchases from identical
starting saves, then verify both updated profiles through the ARM loader.

For [independent booster prices](formats/save.md#set-separate-discounts-for-two-boosters),
add `--price32 100 --min-percent32 10` to the shop list check with
`--price 100 --min-percent 12`. Run the purchase check with
`--split --reopen-price 150 --reopen-price32 100`. The two price
options describe the expected unit prices on the second visit.

For the [collection discount](formats/save.md#discount-a-booster-as-the-collection-grows),
run `python tools/check_shop_list.py build/eur/mod --price 100 --min-percent 9`
and `python tools/check_melonds_purchase.py C:/tools/melonDS.exe build/eur/mod --split --reopen-price 100`.
The first crosses the threshold in both directions. The second keeps
the initial price at 150 DP and checks 100 DP on the next boot. On the
original link use `--split --reopen-price 150`.

For [two boosters and a deck](formats/save.md#keep-booster-slots-in-box-order),
append `--boosters 2` to the melonDS deck purchase command above.
Run `python tools/check_shop_draw.py build/eur/mod --booster-only` for
the slot order edit. The ARM check also covers the booster cursor and
five card columns across one to three visible rows.

For the [booster draw](formats/save.md#choose-the-fifth-card-rarity-in-rise-of-destiny),
run `python tools/check_shop_draw.py build/eur`. For tier 2, run
`python tools/check_shop_draw.py build/eur/mod --tier 2` and
`python tools/check_melonds_purchase.py C:/tools/melonDS.exe build/eur/mod --tier 2`.
The first check fixes the seed. The second checks the saved rarity mix.

For [shop selection and prices](formats/save.md#change-the-price-of-rise-of-destiny),
run `python tools/check_shop_list.py build/eur`. For the 100 DP edit,
run `python tools/check_shop_list.py build/eur/mod --price 100`.
To verify payment and delivery, run
`python tools/check_melonds_purchase.py C:/tools/melonDS.exe build/eur`
or use `build/eur/mod --price 100`. The test buys one booster in
melonDS and checks the five copies and balance again on ARM reload.
For the [price label position](formats/save.md#move-the-shop-price-label),
use `python tools/check_shop_list.py build/eur/mod --single-price 150 --price-offset -4`
and `python tools/check_melonds_purchase.py C:/tools/melonDS.exe build/eur/mod --price-offset -4`.
Use offset 0 on the original link. Only the unit price crop moves.

For [large cart totals](formats/save.md#move-large-cart-totals), run
`python tools/check_shop_list.py build/eur/mod --total-offset -4`
and `python tools/check_melonds_purchase.py C:/tools/melonDS.exe build/eur/mod --deck-price 2000 --boosters 2 --total-offset -4`.
The ARM check covers the first shifted amount and the mixed order.
The emulator checks the original three-digit totals and the shifted
four-digit total before checkout.

For a [four- or five-digit price](formats/save.md#check-a-five-digit-booster-price),
use `python tools/check_shop_list.py build/eur/mod --single-price 10000`
and `python tools/check_melonds_purchase.py C:/tools/melonDS.exe build/eur/mod --price 10000`.
Use 9999 in both commands for the four-digit edit. The focused ARM
check skips deck delivery, rotation variants and random draws.

For [shop pack eligibility](formats/save.md#unlock-pack-6-earlier-in-the-shop), run
`python tools/check_shop_packs.py build/eur`. Pass `build/eur/mod --pack6 49`
for the earlier unlock. For the actual notices and profile write, run
`python tools/check_melonds_menu_save.py C:/tools/melonDS.exe build/eur --pack6 50`
or use `build/eur/mod --pack6 49`. To check the independent story rule
on the shop mod, use `python tools/check_story_pack.py build/eur/mod --pack6 50`.

For the [bar DP pickup](formats/rpg_ws.md#change-the-dp-range-of-a-sparkling-item),
run `python tools/check_story_pickup.py build/eur`. After editing the
first range, run `python tools/check_story_pickup.py build/eur/mod --rom build/eur/pac/yugioh2011_eur.nds --clear 60 80`.
Use the two fixed receipts in the guide for the separate melonDS check.
For the [range selector](formats/rpg_ws.md#choose-when-the-bar-pays-the-higher-dp-range),
use `--milestone` on the edited ROM with the original ranges and roll.
For the [story requirement](formats/rpg_ws.md#change-the-story-requirement-for-higher-dp),
use `--activation` on the base build and `--activation-27e0` on the edited
ROM. Each checks seven calls and two bypasses before testing the bar.
With `--melonds`, use the temporary dialogue changes in the guide to
observe the first route. A range-only edit needs neither option.

For [field card grants](formats/rpg_ws.md#double-a-handcuffs-dragon-pickup),
run `python tools/check_story_grant.py build/eur`. Add affected links
to the same command. Use `build/eur/mod --double` for the bonus.
The separate `--melonds C:/tools/melonDS.exe` route requires the two
temporary random controls in the guide. It reads a real field save
with the linked ARM loader. Add `--restart` to check persistence or
repeat collection. This boots the same save again, tries the old spot
and checks a second field save. Omit it for a count-only check.

For [pack availability](formats/rpg_ws.md#unlock-pack-6-earlier-in-story-pickups), run
`python tools/check_story_pack.py build/eur --pack6 50`. Use
`build/eur/mod --pack6 49` after lowering the threshold. This path
runs the linked mask builder with a controlled profile and the original
card tables. It also checks the collection bit that the draw ignores.

For [story pack exclusions](formats/rpg_ws.md#exclude-a-card-from-story-packs), run
`python tools/check_story_pack.py build/eur` and add affected links
as needed. Use `build/eur/mod --skip-adhesion` for the extra CID.
The test supplies the pack mask and card tables and skips text I/O.
It checks both pack slots, the empty mask, the last pack, the next
random number, both ends of the exclusion table and the separate trade.

For [Helio's trade condition](formats/rpg_ws.md#offer-trade-without-winning-the-roll),
run `python tools/check_exchange_entry.py build/eur/mod --skip-roll`.
With `--melonds C:/tools/melonDS.exe` this stops at the first card before
offering it. Without `--skip-roll` the emulator expects the original rule
and checks a completed trade.

Use the Helio trade in `tools/check_exchange_entry.py --melonds`
for the return to dialogue after the card award. For changes to exchange menu hooks
or overlay 8 layout, run `python tools/check_exchange_entry.py build/eur build/eur/mod`
and `python tools/check_exchange_return.py build/eur build/eur/mod`
on the affected links. The ARM harness removes menu hooks by address range
before loading the field, which reuses menu addresses.

For the [cyan underline](formats/nclr.md#recolor-the-speaker-underline),
pass `--cyan-rom build/eur/pac/yugioh2011_eur.nds` to
`tools/check_story_speaker.py build/eur/mod`. The two ROMs must
differ only by the specified palette edit. Add `--melonds C:/tools/melonDS.exe`
to check the stripe, its endpoints and the unchanged portrait, label and body.

For [frame placement](formats/rpg_text.md#move-the-speaker-frame),
use `tools/check_story_speaker.py --inset N` with the matching build.
For [extra width](formats/rpg_text.md#widen-the-speaker-frame), add
`--padding 2` after setting `CAPTION_SPEAKER_PADDING` to 2. Try inset
0 and 2 separately. The test includes a staged 0x883 choice and
checks the 19, 20 and 21 column boundaries.
The ARM checks use the five original frame pieces and compare all
three rows and their neighbors. Direct string cases supply buffers
and intercept profile font loads. The English screen check uses
the original portrait and body, both frame corners, label pixels and return to the map.

For a [speaker override](formats/rpg_text.md#hide-one-speaker-label),
run `tools/check_story_speaker.py` on the affected links. Add
`--hidden` for the unknown label. This checks five script calls per
language, including another map and an empty label. Use `--melonds`
to compare the English name pixels, body and return to the map.
If the override is active during a card insertion test, also pass
`--hidden` to `tools/check_story_card.py`.

For a [localized card reference](formats/rpg_text.md#cite-a-specific-card-in-dialogue), run
`tools/check_story_card.py` with the original switch and add
`--solidarity` for CID 0x2098. The Spanish and English ARM checks
cover the selector, the temporary card tables and a system string.
Use `--packed` with `--melonds` for the English home scene.

For a [dialogue alias](formats/rpg_text.md#use-a-player-alias-in-dialogue), run
`tools/check_story_alias.py` on the original link and add `--alias`
for the edit. The driver checks name formatting, font changes,
page boundaries and a second name ID in ARM. Use `--packed` and
`--melonds` to compare the visible line with the replay and confirm
the return to the map.

For a [dialogue color change](formats/rpg_text.md#change-one-dialogue-color),
run `tools/check_story_color.py` on the original link and with
`--color 15` on the edit. The driver checks the same three glyphs,
including their shadow, in a temporary home save with `--packed`
and `--melonds`. Rebuild both ROMs with `ninja mod pac` after a C edit.

For [explicit dialogue pauses](formats/rpg_ws.md#shorten-pauses-inside-dialogue),
run `tools/check_story_wait.py` on the original link and with `--cap 30`
on the edit. The ARM samples check each wait counter, the cursor,
page pixels and return to the script. Supply the matching `--packed`
ROM and `--melonds` executable to time the two visible glyphs at home.

For [story dialogue speed](formats/rpg_ws.md#speed-up-story-dialogue),
run `tools/check_story_sound.py` with `--interval 3` on the original
and `--interval 1` on the faster link. The ARM check counts updates
to the end of Klaus's line. Use `--confirm-caption tap` in the melonDS
driver for the final pixels and return to the map.

For [interaction range](formats/rpg_ws.md#reach-one-actor-from-farther-away),
set only `BIK01_EXTEND_ACTOR_3` to 1, run `ninja mod` and use
`python tools/check_story_actor.py build/eur/mod --extend-actor-3`.
The selector test covers both sides of the distance limit, equality,
a competing actor, marker offsets and the menu request. Keep the
entrance save unchanged between the three melonDS comparisons.

For [actor placement](formats/rpg_ws.md#move-one-actor-in-bik01),
set `BIK01_MOVE_ACTOR_3` to 1, run `ninja mod` and use
`python tools/check_story_actor.py build/eur/mod --move-actor-3`.
The check covers 16 fixed and 15 random placements, plus the VM calls
in bik01 and crs04. The player, marker and entrance are visible with
the disposable save described in the example.

For [scripted actor direction](formats/rpg_ws.md#turn-one-actor-in-bik01),
run `python tools/check_story_actor.py build/eur`. After enabling
`BIK01_TURN_ACTOR_3` and running `ninja mod`, use
`python tools/check_story_actor.py build/eur/mod --turn-actor-3`.
The same check covers missing models, position
queries, angle conversion and capture for the next save. When
changing the link layout, pass the affected build directories together.

For a [fixed player direction in bik01](formats/save.md#set-a-fixed-direction-when-resuming-bik01),
run `python tools/check_story_facing.py build/eur` and
`python tools/check_story_facing.py build/eur/mod --bik01-facing 1`
after setting the macro to 1 and running `ninja mod`. The replay starts
at 0xC00F and saves to both cartridge slots. Modes 2 and 3,
a second map and a longer path must all retain the original direction.

For the [player turn on resume](formats/save.md#turn-the-player-on-resume),
run `python tools/check_story_save_menu.py build/eur/mod --script bik01 --player-turn 1`.
Omit `--player-turn 1` for the base. This checks the save, load and
second call with variable 1 clear. Use `check_story_dispatch.py` for
direct calls to the copy helpers and `check_exchange_return.py` for a
restart after trading in `car02`.

For the [std03 timing edit](formats/rpg_ws.md#shorten-one-wait-in-std03),
run `python tools/check_story_cues.py build/eur --short-wait build/eur/pac`.
This compares the edited files to the original and runs the linked VM
through the request for pit01. For wait handler changes, also run
`python tools/check_story_control.py build/eur` with affected links.
For the [std03 sound edit](formats/rpg_ws.md#skip-one-sound-request-in-std03),
run `tools/check_story_cues.py` on the base build and add `--skip-348`
on the mod build. Use `--inventory` only to check the direct calls in
all scripts of the first ROM. The ARM check stops at the sound library.
For a [dialogue confirmation edit](formats/rpg_ws.md#change-the-dialogue-confirmation-sound),
run `tools/check_story_sound.py` on the affected links. Use
`--menu-cue` for the 0x4A example. Run `tools/check_melonds_race.py`
with `--confirm-caption` to check the return from Klaus's line without
driving a race. This checks pixels only.

For [B without page confirmation](formats/rpg_ws.md#speed-up-text-with-b-without-advancing-pages),
use `--interval 3` on both links in `tools/check_story_sound.py` and add
`--b-skip-only` on the edit. In `tools/check_melonds_race.py` compare
`--confirm-caption b` on the original with `--confirm-caption b-then-a`
on the edit. Both checks start at home.

For the [button-only edit](formats/rpg_ws.md#require-a-button-to-advance-dialogue),
compare `--confirm-caption tap` on the original with
`--confirm-caption buttons-only` on the edit. The latter requires the
line to survive the tap before pressing A. The ARM sound check accepts
`--buttons-only` and also checks the touch filter and button overrides.
For [hold confirmation](formats/rpg_ws.md#hold-the-stylus-to-advance-dialogue),
use `--hold` in the ARM check and `--confirm-caption hold` in melonDS.
The latter checks a brief tap and a sustained touch in one conversation.

Use `--first story_writes` to prioritize the [new script command](formats/rpg_ws.md#insert-a-write-before-a-wait).
This job checks the write and credits save in seven languages on the reference,
`shift-ov031` and `shift-handoff` links. Use the example's `--write-rom` command
to compare the edited and original saves in melonDS.

Five batches check the [deck redirect](formats/cards.md#change-narumis-opening-hand)
and [opponent status](formats/opponents.md#change-the-number-beside-narumis-trophy)
in memory across all 19 links. Use `--first deck_redirect.eur` for the
first batch or `--first shop` to play the original shop duel first.
The [shop example](formats/cards.md#duel-narumi-from-the-shop) uses Rossi's
deck with `--rom`. The separate trophy value edit uses `--status-rom`.
These two checks need independent PAC builds.

For [Salida Noula](formats/cards.md#change-salida-noulas-deck-in-the-shop),
pass `--salida` to the deck redirect and shop scripts. The ARM check reads row 23,
using row 22 as the control. Without `--rom` it redirects row 23 in memory.
The melonDS check uses the base game alone unless given the edited ROM.
Use `python tools/check_salida.py build/eur` for the first AI activation
with seed 201. It also accepts `--rom` for the edited image. The regular
`shop` job remains on Narumi. For [effect modes](shift.md#change-the-effect-mode-for-one-card),
use `--mode 39` with the ARM check before fixing the turn in the story
code. For the [hand condition](shift.md#wait-for-future-fusion-in-the-same-hand),
pass `--wait-for-fusion` with both rows unchanged. This also checks
the relocated effect calls and pointers. For the [material check](shift.md#require-fusion-materials-before-waiting),
use `--require-materials` instead. Add `--missing-material` only after
substituting 5582 in Joker's recipe. For [the field check](shift.md#skip-recipes-with-a-material-on-the-field),
restore the original recipe and use `--avoid-field-materials` alone.
It runs the deal twice and moves one Queen's Knight from the Main Deck
to a monster zone in the second run. Only the empty field is replayed
in melonDS.

For [candidate counts](shift.md#require-more-candidates-for-reinforcement)
use `--minimum-rows 13` or `--minimum-rows 14` with the matching build.
The test observes the first list in the real deal, checks three search
calls and exercises the selection limits and retries with supplied
lists and chooser replies. Add `--strict-retry` when short retries are
disabled. Check list playback separately with
`python tools/check_replay_turns.py build/eur build/eur/shift-ov003`
when the shared limit changes.

For the [turn 1 Oath check](shift.md#play-archfiends-oath-from-the-shop),
use `tools/check_oath_duel.py` with the matching mod link and PAC ROM.
Choose only the edited outcome. The 34-card boundary distinguishes
placing the spell from paying 500 LP. On Windows, use `--oath-rom`
with `--first-spell oath-hit` or `oath-miss` in `tools/check_melonds_shop.py`
to check the visible destination. The staged test below covers smaller
decks and alternate artwork separately.

For [Card of Sanctity](shift.md#refill-to-one-card-with-card-of-sanctity),
run `tools/check_draw_counts.py` with `--sanctity-hand 1` on the
edited link. It checks all 189 fixed rows, 20 dynamic IDs and the
refill limits on both sides, including redirected draws. The ARM
test uses a synthetic field card to check activation. It runs the
actual cost callback, drains the field and hand transfers, and
follows the banished and drawn instances. For a [field requirement
edit](shift.md#activate-card-of-sanctity-with-an-empty-field) use
`--sanctity-field required` or `--sanctity-field optional` to run
only this card on both sides. With the optional field build, add
`--sanctity-empty` to the shop check to activate the first copy
without setting a card first.

For the [cost waiver](shift.md#waive-the-cost-of-card-of-sanctity),
use `--sanctity-free` alone with both checks. ARM tests both players,
a protected field card, an empty hand, the deck minimum and draws
above and below the refill target. Synthetic instances distinguish
the 1,000 LP quote for Hope for Escape from a copied effect's zero
quote. These are cost queries. No LP is spent. The trace also
separates Synchro Return's minimum from Vision Wind's cost at zero
Speed Counters. Passing those checks alone does not prove activation.
The player-first melonDS check verifies the first menu and the
resulting hand, deck, Graveyard and banished count.

To check the [deck minimum](shift.md#set-the-deck-minimum-for-card-of-sanctity)
with a one-card refill and a one-card minimum, use
`python tools/check_draw_counts.py build/eur/mod --sanctity-field required --sanctity-hand 1 --sanctity-min 1`.
The ARM check follows the last card into the hand on both sides.
For the Windows menu check, keep the refill at two, set the player
first and test minima 34 and 35 with `check_melonds_shop.py` and
`--sanctity-min 34` or `--sanctity-min 35`. The check stops at the
second copy's action menu with 34 cards left.

For [Graceful Charity](shift.md#change-how-many-cards-graceful-charity-draws), run
`python tools/check_draw_counts.py build/eur build/eur/shift-ov003`.
The ARM check compares every row with BYYP, exercises both players and
the target flip, and tests the deck limit below, at and above the draw
count. It checks Protector of the Sanctuary on either field and calls
the predicate directly with a negative count. After the opening deal it
enters each spell's resolver with five cards, drains the draw commands
and checks the exact instances transferred. Only Charity requests a
discard. Pot of Greed still draws two. On the modified link use
`build/eur/mod --charity-draw 2` instead. Use the same option in the
shop check with the player going first to verify the prompt in melonDS.
For the [combined text and rule change](shift.md#match-the-description-to-the-draw-count),
add `--charity-rom build/eur/pac/yugioh2011_eur.nds` to that shop
command. It compares the packed ROM with the corresponding mod build
before launching melonDS. The original description, a stale index or
any unrelated ROM edit fails the comparison. This mode also checks
the title, description, hand, deck and Graveyard through the discard.

For the [activation minimum](shift.md#require-more-cards-to-activate-graceful-charity),
use `--charity-min 35` or `--charity-min 34` on both checks. The ARM
test checks both thresholds, including the normal draw count, on
both sides with and without redirection. It also checks zero-card
permission with synthetic Power Baton and Penalty Game! effect
records. The shop test compares the card title, six-card hand,
34 remaining cards, action label and icons before any resolution.

To [change only the discard](shift.md#keep-two-of-graceful-charitys-three-draws), use
`--charity-keep 2` with `tools/check_draw_counts.py` and add it to
`--charity-draw 3` in the shop check. Use a mod link with the player
going first. Run the shop check first with `--charity-draw 3` alone
on the original rule. After the first tap it checks the remaining
request, hidden arrows and first discard. After both taps it checks
for six in hand, 31 in the deck and three in the Graveyard. With
`--charity-keep 2` one tap leaves seven, 31 and two respectively.

For a [mixed hand](shift.md#identify-both-graceful-charity-discards)
use `--charity-mixed robo-ptera` and `--charity-mixed robo-stauriko`
with the original discard count. Use `--charity-mixed robo` for the
one-discard edit. Each option runs alone in the shop check with the
player first and seed 42. The first two runs finish with identical
counts but different monsters. The edited rule keeps both.

The ARM test enters stage 0x7F directly with a synthetic
hand for 192 requests across six effects. It varies the hand size gain,
marks, side and Mystical Refpanel. It also checks both selection modes
with zero, one and a count that truncates to two. At stage 0x7E it tests
injected zero and nonzero instance values with the opening hand and
follows the exact third card to the bottom of the deck. That last branch belongs
to Helping Robo For Combat and Good Goblin Housekeeping.

For [AI hand type declarations](shift.md#guess-hidden-hand-types-without-reading-cards),
run `python tools/check_hand_guess.py build/eur build/eur/shift-ov005`.
Use `build/eur/mod --blind` for blind sampling or `build/eur/mod --fixed 1`
for the Spell override. The ARM check enters both
dispatchers for each side, observes the helper's card reads and draw
bounds, and checks the answers and final seed. Only the hidden empty
hand test calls the helper directly. It still draws with bound zero.

For [Pyramid Energy](shift.md#prefer-the-second-pyramid-energy-option),
use `python tools/check_hand_guess.py build/eur/mod --pyramid-second`.
The test holds the slot CID constant while changing the halfword at
+6. It also checks the side XOR, saved option priority, single choices,
extra mask bits and the stored result. Both the overlay 3 caller and
the overlay 5 wrapper must point to the linked preliminary rule.

For [Pyramid Energy duration](shift.md#extend-pyramid-energy-through-the-next-turn),
run `python tools/check_pyramid_energy.py build/eur/mod --extra-turns 1`
after extending the bonus by one turn. Use `--extra-turns 15 --boosts 2`
for the longest double bonus. The test calls the expiration routine for
both players and both stat choices. A separate ARM run checks the ATK
bonus at each Draw Phase and follows the field list through removal.
It also tests shared field and instance heads, forced removal and a
replacement that must keep its successor until that successor expires.

For the [four-turn replay](shift.md#watch-pyramid-energy-expire-in-a-replay),
pass `--extra-turns 0` or `--extra-turns 1` to `tools/check_pyramid_replay.py`.
Omitting the flag keeps the two-turn recording. The extended check
reads the countdown in command 53 and both stats on the next two draws.
With `--export`, each extended entry is 919 bytes and uses eight save
blocks including its checksum. Compare the same choice across links
byte for byte. Use `--pyramid-duration 0` or `--pyramid-duration 1` with
`tools/check_melonds_replays.py` for the single ATK boost. Both replays
must deal 2100 damage before the first expiration check.

For [independent durations](shift.md#time-the-atk-and-def-bonuses-independently),
use `--def-extra-turns 1` for one extra turn of DEF with the original ATK
duration. Omitting the option makes DEF follow `--extra-turns`. When the
durations differ, the ARM test queues two separate resolutions on one
monster instead of the permanent DEF control. It checks every node and
the field head after each turn. The reverse case uses
`--extra-turns 15 --def-extra-turns 0 --boosts 2` to remove the tail before the head.

For [Alien Infiltrator](shift.md#extend-alien-infiltrators-movement), run
`python tools/check_zone_move.py build/eur`. After extending its range,
run `python tools/check_zone_move.py build/eur/mod --distance 2`.
The ARM test covers five origins, occupied destinations, both sides
and the other two keys sharing the callbacks. It prepares the query
state, retries an unanswered prompt and dispatches commands 40, 53
and 60. With both adjacent zones occupied, check activation and the
two-slot move. The marker must follow the card and expire at turn end.
The AI test calls the linked dispatcher with nine field layouts per side,
including blocked steps, both opposing rows and a clear starting column.
It also checks the direct calls to the activation and column helpers.
For the [local movement menu](shift.md#jump-over-gilasaurus-in-narumis-duel),
use the fixed story deal in that guide. Run
`python tools/check_alien_duel.py build/eur/mod` at range 1, adding
`--distance 2` at range 2. Add `--emulator /path/to/melonDS.exe` to
test the taps on an isolated save. Compare zones 1 through 4
in one frame after the move. This duel tests the local controller
through the next Main Phase prompt on the same turn.
For resolver changes also run `python tools/check_moved_effects.py build/eur`
to check stale instances and occupied destinations.

For the [field move filter](shift.md#keep-pyramid-energy-on-a-field-move), run
`python tools/check_moved_effects.py build/eur`. For the edited mod
use `python tools/check_moved_effects.py build/eur/mod --keep-pyramid`.
Keep the original boost counts and durations. Check both players,
the two bonuses, zones 4, 5 and 10, occupied and empty slots, the
invalid zone 11 and expiry. The test also passes prepared choices
to the Alien Infiltrator callback and verifies its linked address.

For [independent bonus counts](shift.md#double-just-one-pyramid-energy-option),
pass `--boosts 2 --def-boosts 1` to both `tools/check_pyramid_energy.py`
and `tools/check_pyramid_replay.py` on the ATK-only edit. Omitting
`--def-boosts 1` must fail when the replay finds 500 DEF instead of
1000. The effect test checks removal by source, kind and value,
pool-wide removal and clearing a value without unlinking its node.

For the [Pyramid Energy bonus](shift.md#double-the-pyramid-energy-bonus),
run `python tools/check_pyramid_energy.py build/eur build/eur/shift-ov003`.
Use `--boosts 2` on the edited link and add `--pyramid-second` for the
combined AI edit. The ARM fixture covers both players and two defender
states. It checks the generated mask, the AI reply, the one-based
choice, commands 8 and 53, and both current and base stats. Evigishki
Tetrogre and Eradicator Epidemic Virus share the option callback.
Half or Nothing controls the shared stat effect. The same test checks
the dispatcher call, the last queue entry and a rejected request at
capacity. With one free node, the original uses index 255 and the
double bonus skips the target. With two free nodes the double bonus
links 254 to 255. A queued instance effect can take 254 first. These
are staged limits in ARM, independent of how often a duel reaches them.

For a [direct attack from a shuffled deck](shift.md#replay-a-direct-attack-with-pyramid-energy),
run `python tools/check_pyramid_replay.py build/eur` and use
`build/eur/mod --boosts 2` for the edit. The ARM harness supplies
controller input, intercepts the genre file read and skips rendering.
On request (54, 4, 127, 0) it checks labels 408 and 409 and answers
through the option window handler. Playback must consume the recorded
answer without asking for input. Check command 8 for index 0 or 1,
command 53 for value 1 or 2, damage, LP and the spell in the graveyard.
Use `--pyramid-energy 1` or `--pyramid-energy 2` with
`tools/check_melonds_replays.py` for the ATK replay. The number selects
the expected boost count. It does not change the ROM.

For the [DEF replay](shift.md#check-garnets-def-in-a-replay), use `--pyramid-defense 1`
on the original or `--pyramid-defense 2` after doubling DEF. The recorder
selects option 1 (label 409) and checks the current stats in ARM.
In melonDS the checker uses a 50 ms polling interval to catch the card panel
before the attack. It requires the expected 500 or 1000 DEF, then
1900 damage and 6100 LP. A missing panel fails the check even if the
damage and LP match.

For the [effect option edit](shift.md#choose-a-fallback-effect-option),
run `python tools/check_hand_guess.py build/eur/mod --fallback 1` with
the chosen index. The test checks both callers, all 16 low masks,
bit 12, the Union handler, a full candidate stack and the response
counter. It compares the request word on success, decline and a null
request. The direct and wrapped Pyramid Energy calls deliberately
exercise different rules.

Append `--ominous-marks` for the [individual mark edit](shift.md#use-individual-reveal-marks-for-ominous-fortunetelling).
The ARM check covers both reveal keys, duplicate cards, owner and
high instance bits, invalid indices without a continuous reveal,
single choices and a mask that excludes the marked type. It compares
the result and random seed with Ordeal of a Traveler for both players.

For the [Ordeal override](shift.md#choose-a-hidden-type-for-ordeal-alone), run
`python tools/check_hand_guess.py build/eur/mod --ordeal 1`.
The test checks the direct call and Ominous callback, both sides,
the selected slot, hidden reads, random bounds and final seed.
Use `--fixed` or `--blind` alongside `--ordeal` if you also change
the general prediction. Continuous reveals still take precedence.

For [continuous hand visibility](shift.md#change-which-card-reveals-both-hands),
use `python tools/check_card_preview.py build/eur build/eur/shift-ov003 --hand-visibility bell`.
Use `build/eur/mod --hand-visibility jurassic` for the replacement.
The staged ARM check compares both players, the disabled card,
instance marks, commands 83 and 79, and both hands after each shuffle.
For the fixed Narumi deal, add `--jurassic-hand hidden` or
`--jurassic-hand revealed` to `--first-spell jurassic` in
`check_melonds_shop.py`. This waits for Jurrac Iguanon after the spell.

For [hand selection requests](shift.md#keep-an-open-hand-revealed-after-fengsheng-mirror),
run `python tools/check_card_preview.py build/eur build/eur/shift-ov003 --hand-requests stock`.
Use `build/eur/mod --hand-requests keep-revealed` for the edit. This
runs only the four request wrappers, the no-answer cases and Fengsheng
Mirror from both sides. Check the packed instance, the discard of one
of two identical Spirits and the flags before and after the next update. The harness stages
the hands and acknowledges display requests. It does not render them.

For [Helping Robo For Combat](shift.md#return-a-card-on-top-with-helping-robo),
run `tools/check_draw_counts.py` with `--robo-top` only on the edited
link. This checks both players and uses Good Goblin Housekeeping as
a control. For the [temporary spell trigger](shift.md#watch-helping-robo-return-a-card-in-melonds),
use `tools/check_melonds_shop.py` with `--robo-return bottom` or
`--robo-return top`. Keep the trigger out of the ARM checks.

To check the [D.D. Designator hand threshold](shift.md#require-a-larger-hand-for-dd-designator),
run `tools/check_designator_activation.py` on the affected links. Use
`--minimum N` for an edit. These calls stage hand counts and source
instances for both sides. The shop replay adds `--blocked` in ARM
and `--first-spell designator-blocked` in melonDS for the six-card
example. Both checks require a summon as positive evidence.

For [D.D. Designator](shift.md#teach-the-ai-to-play-dd-designator), run
`tools/check_designator.py` against the mod link and its PAC ROM.
The default expects Narumi to lose a card. Use `--keep-miss` when
the [penalty is off](shift.md#keep-the-hand-on-a-miss), `--hit` for
0x152B or `--copies` for 0x19C9. The last case checks which of two
instances was banished in ARM. The shop driver takes
`--designator-rom` and `--first-spell` with `designator-miss`,
`designator-keep` or `designator-hit`. It allows a different wrong
guess but requires the corresponding hand counts.
To [restrict the play rule](shift.md#choose-which-deck-plays-dd-designator),
pass `--play-row 22` or `--play-row 23` to `check_designator.py` with
the corresponding build. With 23 the spell is legal and the AI passes
twice. Use `designator-blocked` for the resulting summon in melonDS.
The separate `--blocked` ARM case tests a six-card minimum instead.
For the [deck row filter](shift.md#limit-the-dd-designator-guess-to-one-opponent-deck),
use `--hit` for row 22 and `--other-row` for row 23 in the Narumi replay.
Both builds move the target search. Check its callers and the declaration
scope with `tools/check_oath.py build/eur/mod --fixed --designator-row 22`
or replace 22 with 23 for the second build.

For [Archfiend's Oath](shift.md#choose-a-name-for-archfiends-oath),
run `python tools/check_oath.py build/eur/mod` with the original settings.
The test supplies a field card, two remaining cards and a seed after
Narumi's opening. It calls the main rule separately and starts the
effect at the name request. The controller, AI, recorded choice,
field value and top card transfer run from the linked images.
Use `--threshold 25 --prefer-dino` for the AI edits.
For the [resolution edits](shift.md#change-how-archfiends-oath-resolves),
pass `--keep-miss` and `--alternate-art` for the enabled options.
The test supplies raw alternate IDs after the deal, checks the
reveal commands and follows the original instance. A kept card ends
the check at the reveal, before the next AI decision consumes more
random values. Empty decks and Dimension Fortress Weapon on either
side must prevent the reveal even with a matching declaration.
If the [duel generator](../src/ov003/duel_random.c) changes, also run
`python tools/check_duel_opening.py build/eur build/eur/shift-ov003`
and `python tools/check_traps.py build/eur build/eur/shift-ov003`
to check the shuffle and both coin faces.

For [hand arrow placement](shift.md#move-the-hand-arrows), run
`python tools/check_card_preview.py --marker-column 3 build/eur build/eur/shift-ov003`.
Use `--marker-column 2 build/eur/mod` for the outward edit. This runs
hand transfers and cursor input with both viewers, skipping the unrelated
summon, payment and animation tests. Check the first press, held input
and release as well as the seven-to-eight card threshold.

For [arrow visibility](shift.md#show-arrows-with-six-cards), use
`--marker-column 3 --marker-min 6` on the edited link or replace 6
with 8 on the control. The ARM check covers both viewers, inactive
rows, repeated draws, a change of zone and mode 10's extra slot. The
shop check uses the player-first setup and compares the six-card menu
with the eight-card discard prompt.

For [held arrows](shift.md#slow-down-hand-scrolling), add
`--hand-repeat 30` to the marker check on the edited link. Use 2 for
the control. The ARM check counts field updates. The Windows shop check
with the same flags distinguishes fast and slow movement by sampling
the cursor while holding the stylus. It needs a player-first build.

For [Dreadmaster's duplicate picks](shift.md#skip-duplicate-picks-for-dreadmaster),
run `python tools/check_salida.py build/eur/mod --copies stock` or
`--copies distinct` to match the build. Check the original list, ranks,
exclusions and field transfers with two different serials for the same
card. The retry control supplies chooser replies and checks the exclusion
on the second row for Dreadmaster and an unrelated source. The last-row
test packs all four fields at index 299 and checks that writing rank
at index 300 leaves the following halfword intact.

For [Dreadmaster's summon position](shift.md#fix-dreadmasters-summon-position),
run `python tools/check_salida.py build/eur/mod --summon-position 1`
after fixing the position to 1. The test checks both handler pointers,
the transfer events and the resulting field. For changes to the
[shared summon code](../src/ov003/duel_summon_request.c), run
`python tools/check_summon_request.py build/eur build/eur/shift-ov003`.
This [isolated check](../tools/check_summon_request.py) intercepts the
outgoing transport. It covers controller 2, receipt without an echo
and restoration of a saved request. It does not connect two consoles.

For [Dreadmaster's summon limit](shift.md#set-dreadmasters-summon-limit),
run `python tools/check_salida.py build/eur/mod --max-summons 1`
with the limit set to 1. Use the edited value from 1 through 5.
The default is 2. The ARM check supplies the prompt answer, counts
free zones again and follows the queued AI selection through each
placement. It tests the initial field transfer separately.

For [Dreadmaster's graveyard filter](shift.md#change-dreadmasters-graveyard-targets),
run `python tools/check_salida.py build/eur/mod --elemental-heroes`
on the edited build. Omit the flag for the original rule. The
[graveyard check](../tools/check_dreadmaster.py) follows both
players' lists and each summon request after the fixed opening.
It supplies the graveyards and steps the handler directly. Add
`--flexible-cap 1` for the combined edit.

For [optional selections](shift.md#cap-optional-ai-selections),
run `python tools/check_salida.py build/eur/mod --flexible-cap 1`
or use 2 for the two-row cap. Supply the original story reads. The
test calls the Dreadmaster evaluation directly after the shop deal.
It supplies graveyard cards and checks the actual AI choices. Add
`--strict-retry` for the combined edit. For changes to the selector
unit, check the single-target path too with
`python tools/check_duel_ai.py build/eur/mod`.

For [the two swapped rules](shift.md#try-future-fusion-first),
use `--fusion-first` instead. It checks both callbacks and the earlier
activation. In melonDS use `--salida --first-spell reinforcement` or
`--salida --first-spell fusion` on the corresponding seed 201 link.
To [test a fusion recipe](shift.md#change-a-fusion-material), use
`--fusion-first` before the edit and add `--dark-blade` afterward.
The ARM check follows the three transfers. In melonDS append
`--fusion-top queen` or `--fusion-top king` respectively.
For [two eligible fusion monsters](shift.md#choose-between-two-fusions)
use `--fusion-rom` with the PAC image in both scripts. Add
`--prefer-dragon` only for the scoring bonus. The ARM check also
removes one required material in memory and checks the fallback.
For [delayed summons](shift.md#summon-dragon-knight-one-standby-earlier),
add `--summon-turn 5` to both commands. Use `--summon-turn 3` with
`--prefer-dragon` after the timer edit. ARM also checks the turn 5
fallback and cancellation by command 54. In melonDS, keep the player's
deck unchanged and [watch the monster enter play](shift.md#watch-the-two-target-deck-in-melonds).
Omit the turn to stop after the materials reach the graveyard.
For an ARM check of Salida's subsequent decisions, add `--ai-placement`
to the two-target summon command. This runs just the chosen deal.
Omit it for the separate material, cancellation and Rossi controls.

To [interrupt Future Fusion on turn 2](shift.md#interrupt-future-fusion-on-turn-2),
use `--reply-rom` instead of `--fusion-rom` with the original Salida
deck and a single player deck edit. Keep the story reads unchanged
for ARM. Fix the turn and seed only for melonDS, which checks the
drawn spell, its activation and the resulting field and pile counts.
To [pass and wait for Joker](shift.md#summon-joker-one-standby-earlier),
use the De-Spell replacement and add `--summon-turn 5` to both
`--reply-rom` commands, or `--summon-turn 3` after the Joker timer edit.
ARM checks both passing and destroying the spell. The emulator passes
and follows Salida's AI through placement. Omit the option to play the
drawn spell in melonDS.

For [Typhoon's target filter](shift.md#limit-typhoon-to-set-cards), run
`python tools/check_field_targets.py build/eur/mod` on the original.
Add `--set-only` to that command and both De-Spell response checks
after restricting Typhoon. The ARM duel has no legal target. In melonDS
the AI sets a second card, so Typhoon can still activate.

For [returning a selected target](shift.md#return-only-the-selected-spell-to-hand),
start with the original filters. Run
`python tools/check_destruction.py build/eur/mod --return-target`
and add `--return-target` to both De-Spell response checks.
For [banishing the target](shift.md#banish-the-selected-spell) use
`--banish-target` on all three commands. Run each Typhoon edit separately.

For the [post-duel route](formats/rpg_ws.md#return-to-the-shop-after-a-win),
run `python tools/check_shop_return.py build/eur` and use `--after-win memory`
with the shop driver. The `shop` and `reply` variants require the corresponding
PAC image. Run the emulator comparisons one at a time.

The full matrix covers these recurring checks. It does not run every specialized script
under `tools/` or exercise edits in the separate PAC ROM. Also run the affected format,
link and behavior checks, including negative cases. A green run cannot prove that
every game system tolerates growth.

## Check Duel Puzzle search

Follow the [two-language example](formats/cards.md#find-a-card-in-duel-puzzle).
Omit `--melonds` to run only the ROM and ARM checks. The edited check
requires exactly four changed 16-bit words in the ROM. Both cases mark
Blue-Eyes, Mystical Elf, Zombie Warrior, Zanki and Zoa as acquired.

In overlay 3, mode 0x51 counts second letters at 0x021751CC and builds
the list at 0x021749B4. In Spanish, Dr loses Blue-Eyes and Za gains
it alongside Zanki. Du still returns Duende Místico (Mystical Elf).
Zr is empty. Zo returns only Zoa because Zombie Warrior is a Fusion. The English test
also checks the first-letter counts at 0x02175634 and the B and Z lists
in mode 0x4D. That mode filters by card type after the first letter.
The ARM harness supplies file reads and allocations, keeps the property
tables resident and skips clock reads and file releases.

With `--melonds`, the test uses an isolated Windows melonDS 1.1
session. English is the default. Add `--language SP` to select Spanish
in both the firmware and the temporary save. The ARM checks still
cover both languages. The screen test checks the Za result labels,
the selected title and the card artwork in the hand. In Spanish it
also checks the localized selection prompt because Zanki has the same
name in both languages. It stops before saving the puzzle.

## Check missing cards in a booster

For the [booster edit](formats/cards.md#show-missing-cards-first-in-a-booster),
run `python tools/check_booster_order.py build/eur build/eur/mod`.
The ARM check opens pack 6 through `CardList_InitView` with the list
flag set in a temporary profile. It uses the allocation and formatting
hooks described below. It checks all 53 CIDs and copy counts against
the original rows grouped by frame and acquisition, including a separate
run with the last copy of Harpie Girl removed. It compares ABC and All
Cards on both links and checks the profile after sorting.

Add `--melonds C:/tools/melonDS.exe` to check the edited English list,
the first two selected titles and the first four rows after switching
to ABC. The acquisition flag with zero copies is an ARM-only control.

For the [view of missing cards](formats/cards.md#show-only-missing-cards-in-a-booster),
use the same command with `--missing-only`. The ARM check compares
the 11 visible rows against the original frame and ABC sequences with
acquired cards removed. It checks the source and filtered counts, all
five list buffers, both copy paths, zero copies of a previously acquired
card and a complete booster. A Normal Monster filter narrows the sample
to one missing card or two acquired cards on the complete profile.
The optional melonDS run uses the 42-card profile.

## Check related cards in Deck Construction

For the [Incubator link](formats/cards.md#link-incubator-to-blue-eyes-white-dragon),
run `python tools/check_card_links.py build/eur --blue-eyes build/eur/pac/yugioh2011_eur.nds`.
Use the stock code and the single CSV edit. The check compares the entire
ROM and tests both directions, the alternate artwork, discovery and the
other links of the card that supplied the slot. Add `--melonds path/to/melonDS.exe` to
check the first two linked titles from Incubator in Deck Construction.

For the [owned links edit](formats/cards.md#prioritize-owned-links-in-deck-construction),
run `python tools/check_card_links.py build/eur --owned-first build/eur/mod`.
This compares the real link table, duplicate removal and the final rows.
It supplies the file and heap and skips formatting. Add `--melonds path/to/melonDS.exe`
to select Incubator in the English deck editor and check the linked cards.
Omit `--owned-first build/eur/mod` to play the control.

## Check the All Cards order

For the [owned cards view](formats/cards.md#hide-spent-cards-in-all-cards), run
`python tools/check_card_order.py build/eur --owned-only build/eur/mod`.
The ARM check opens All Cards with all seven filters disabled. It
compares source, filtered and visible counts and checks both frame
and ABC order. The original keeps Blue-Eyes at zero copies. The edit
drops it, restores it at two copies and keeps all four history rows
after spending every copy. On an empty profile, switching from RISE
OF DESTINY to All Cards and back gives 53, 0 and 53 rows. A separate
five-card sample checks the mode restrictions and the distinction
between row counts and copy totals. Add `--melonds C:/tools/melonDS.exe`
to check the three remaining cards, blank fourth row, ABC order and
second title in the edited English view.

For the [English row swap](formats/cards.md#change-the-order-in-all-cards),
run `python tools/check_card_order.py build/eur build/eur/pac/yugioh2011_eur.nds`.
It compares the members of `bin2.pac`, checks both inverse tables and
runs the linked overlay 8 list builder at `02154570` with four acquired
cards. The harness supplies cached ranks and intercepts allocation,
release and row formatting. `CardList_SortVisibleRows` at `021541F0` uses
`CardList_BuildSortMask` at `02155E90` to
set the comparison mask. In `02155F08`, mask `0x8002` compares frames
before name ranks and mask `1` uses name ranks directly. The separate
CID comparator at `02155EE8` gives the same order with both ROMs.

Add `--melonds C:/tools/melonDS.exe` to open the edited ROM in Windows
melonDS 1.1. The check reads all four rows in both settings and checks
the top screen for each of the two exchanged cards in ABC order.

For the [Spanish swap](formats/cards.md#swap-spanish-rows-across-frames),
add `--language SP` to the PAC check. Only `card_sort_s.bin` and
`card_sort2_s.bin` may change in `bin2.pac`. ABC must exchange CIDs
8315 and 5839. Frame order must remain 4007, 8315, 5839, 6443.
The emulator uses a temporary Spanish profile and firmware language.
The initial ABC and spell filter examples below use English only.

For the [CID tie-break](formats/cards.md#break-frame-ties-by-cid),
run `python tools/check_card_order.py build/eur --frame-cid build/eur/mod`.
The original and edited links exercise ten modes in five slots with
both acquisition settings. Only ungrouped frame mode in the collection
changes from `0x8002` to `2`. This omits the final name comparison,
letting the row comparator fall through to CID. The English Spells
change order. The Spanish Effect Monster (8315) stays ahead of the
Spell (5839), which would fail under a global CID sort. Both ABC lists,
the packed deck sort, the adjacent filter mask and pack 32 are controls.
Add `--melonds C:/tools/melonDS.exe` to check the edited English
collection before and after selecting ABC.

For the [initial ABC setting](formats/cards.md#open-all-cards-in-abc-order),
run `python tools/check_card_order.py build/eur --initial-abc build/eur/mod`.
This path calls `CardList_InitView` on both links, with the original
ranks. It fills five sort slots and their filters with nondefault
values before entering. Only the Card List slot may change. It checks
the initial four cards, pack 32, acquisition grouping, filter reset
and the unchanged profile. The same allocation and row formatting
hooks apply. With `--melonds C:/tools/melonDS.exe`, the mod must show
the expected ABC rows and first card before any sort input.

For the [spell filter](formats/cards.md#open-all-cards-with-spells-only),
run `python tools/check_card_order.py build/eur --spells build/eur/mod`.
This compares the four original rows with the three visible spells.
It also probes a trap outside the collection to rule out the combined
spell and trap filter. With formatting and redraw intercepted, command
5 at `0215D074` clears the filters with index -1 and sets the frame with
index 1. Check that the source count stays at four, the profile stays
intact and all 50 rows of pack 32 match the original. Add
`--melonds C:/tools/melonDS.exe` to check the empty fourth row before
and after switching to ABC and the detail panel for the second card.

For the [Speed Spell edit](formats/cards.md#separate-speed-spells-from-other-spells), add
`--separate-speed-spells` to the spell test. The ARM check adds CID 3574
to the profile. Four cards pass the original Spell filter and three pass
the edit. The dedicated Speed Spell choice still selects just CID 3574.
Check Speed World separately, then combine the Spell filter with icon
choice 4. Two cards remain. RISE OF DESTINY keeps 12 Spells and 24 Spells
or Traps. Pack 57 has 50 Speed Spells, so the edited Spell filter returns
zero rows there. The dedicated and combined choices each restore 50.
Only the English All Cards path runs in melonDS.

With the [title shortcut](formats/cards.md#tap-the-title-to-clear-filters)
enabled, add `--tap-clear` to the spell test. The ARM check probes the
center, corners and points outside the title, plus Sort and Back. It
passes the detected action to the release handler with sound and redraw
skipped. Check that the touch table returns to its original state on
pack 32 even with a filter active. In melonDS the test taps the title,
checks that Blue-Eyes returns above the spells, switches to ABC and
checks the second card.

## Check a password purchase

For the [1,234 DP example](formats/cards.md#buy-a-card-at-the-edited-price),
run `python tools/check_password_purchase.py build/eur build/eur/pac/yugioh2011_eur.nds`.
Use the original link and a data-only variant. The test compares all
`bin2.pac` members and runs the linked main and overlay 11 code with
both sets of tables. It substitutes file I/O, audio, touch setup and
drawing, advances the waiting animation and injects A or B.

With 1,233 DP the original purchase leaves 233 DP. The edited one
refuses without changing the balance or copy count. Both prices are
also tested at the exact balance, one DP short, with B and at nine
copies. Password `15025844` still costs 150 DP with Card List 1 unlocked.
With only Card List 32, the dragon remains available and that control is
inaccessible.

Use `--melonds C:/tools/melonDS.exe` on Windows melonDS 1.1. Each
invocation plays one English scenario on the edited ROM with its own
temporary cartridge. Choose the CSV price before building the PAC ROM.

| Case | ID 245 price | Initial DP | Expected result |
| --- | ---: | ---: | --- |
| `--case buy` (default) | 1,234 | 1,234 | One copy and zero DP |
| `--case short` | 1,234 | 1,233 | Insufficient DP, no change |
| `--case zero` | 0 | 1,234 | No offer, no change |

Continue writes profile 0. Only a purchase should publish profile 1.
After exiting the keypad, the test runs the linked `Save_Load` on the
cartridge written by melonDS and checks the active profile, DP and all
collection bytes.

For the [palette edit](formats/cards.md#recolor-the-password-selection-frame),
add `--magenta` to `--default-choice yes --cursor-y 0` on the edited link.
With either palette, `--cursor-y` runs the ARM routine for two 32-tick
cycles in banks 3 and 5, active and closing. The check compares all 512
bytes of sub-screen OBJ palette memory and guards the dialog. Only
entries 1 and 2 of the selected bank may change. In melonDS the outer
edge stays cyan. The three pieces must share one non-white shade of
the inner stripe at both edges (rows 284 and 305 before any offset).
The check accepts any matching phase. Only ARM tests the entire cycle.

For the [selection frame](formats/cards.md#move-the-password-selection-frame),
use `--default-choice yes --cursor-y 0` on the original link and
`--default-choice yes --cursor-y 3` on the edit. The ARM check supplies
memory for the sub-screen buffer and runs the linked sprite allocator,
touch queries and attribute copies. It checks both button orders, the
mirrored right edge, OK, blinking, contact and inactive phases. In the
64-pixel test layout the pressed art includes x = 85 or 213 and
y = 108 through 132. A release at either right edge leaves the offer
open. Keep drawing and activation bounds separate.

Add `--toggle --melonds C:/tools/melonDS.exe` to check both selections
before cancelling. The English offer must show the top and bottom
edges of all three cyan pieces on the selected button only. Their
rows in the stacked screens are 283 and 306 originally, 286 and 309
with the edit. Check the same price and saved collection in both runs.

For the [initial selection](formats/cards.md#start-password-offers-on-no),
run `python tools/check_password_purchase.py build/eur --default-choice yes`
or use `build/eur/mod --default-choice no` for the edit. The ARM check
enters through the keypad, skips the waiting animation and intercepts
message setup, drawing, file access and sound. It checks both arrows, A,
a second A during the blink, B, the acquisition notice and two refusals.
With a staged height of 64 and button offset 52, both touch targets use
y = 110 through 133. Yes occupies x = 43 through 84 and No x = 171
through 212. The test checks two opposite corners and points just
outside each edge. A touch purchase requires release. On cancellation it compares all collection
bytes and checks that no save was requested.

Add `--melonds C:/tools/melonDS.exe` to press A on the English offer.
Add `--toggle` to press Right first. Each run uses its own save, leaves
the keypad and reloads the profile to check the balance and collection.

For the [minimum balance](formats/cards.md#reserve-dp-after-a-password-purchase),
run `python tools/check_password_purchase.py build/eur --reserve 0` for
the original or use `build/eur/mod --reserve 1` for the one-DP example.
The ARM check runs the linked message setup, `GameText_Get` and
`OS_SPrintf` with all eight GAME tables from the ROM. It compares
the bytes passed to the drawing function against rows 450 and 449
just below and at the threshold for 150, 1,000 and 65,535 DP. File
access, drawing and touch setup are intercepted. The purchase check
also intercepts sound and message setup. It tests both card
prices, cancellation, refusal priority,
tile map clearing and sub-screen registers. With `--melonds C:/tools/melonDS.exe`,
the modified game refuses the exact balance. Add `--surplus` to test
the successful purchase with one extra DP. Both runs check the English
screens and reload the resulting save to verify the balance and collection.

For the [password copy limit](formats/cards.md#lower-the-password-copy-limit),
run `python tools/check_password_purchase.py build/eur --limit 9` on
the original and `python tools/check_password_purchase.py build/eur/mod --limit 3`
after changing the limit and running `ninja mod`. ARM checks all 15
touch rectangles and their edges, action mapping, incomplete and full
entry, and both cards below and at the limit. Message 13 takes priority
over insufficient funds or a locked card. The nine-copy boundary is
tested in ARM.

Append `--melonds C:/tools/melonDS.exe` to use the same three-copy
profile in both runs. The test cancels the offer with B for limits
above three and dismisses a refusal with A otherwise. With the optional
PAC ROM argument, the English refusal check expects the replacement
wording in the example. Without it, the original message still says nine.

The ARM test also counts reads of `card_pwcost.bin`. An accessible card
priced at zero reads the table once, while a locked card skips it.
Both routes display message 11. Insufficient DP uses message 10.

For the [access rule](formats/cards.md#require-prior-acquisition-for-passwords),
pass the link directory and `--access` without a PAC ROM. The ARM check
tries lists 1, 2, 31 and 32 separately and no lists. It checks Blue-Eyes
and Mystical Elf before and after acquisition, including a one-DP
shortfall. The list flags start at profile offset `0x23A8`. Bit zero
represents list 1. List 32 uses bit seven of byte `0x23AB`.

With `--melonds`, each run starts with list 32 unlocked and 1,000 DP.
Use `original` on the base link to check first acquisition. Use
`restricted` on the edited link to check refusal with no save change
after Continue, then `known` to allow a replacement purchase. The
collection check distinguishes a new card from a replacement.

## Check the DNA Surgery vote

Run `python tools/check_ai_races.py build/eur`. For the
[high tie-break](shift.md#break-a-dna-surgery-tie), run
`python tools/check_ai_races.py build/eur/mod --high-tie`.

After the local draw in Narumi's seed 44967 deal, the ARM harness
stages DNA Surgery and an opposing Laquari. It replaces four Dinosaur
votes and two nonvoting cards in the main deck with three copies each
of Buster Blader and Lord of D. The six remaining Dinosaur votes come
from the Extra Deck. The test restores AI control on side 1, starts
the effect request and checks job 0x3EB, its reply, the logged type,
command 57, the announcement and Laquari's field type.

Separate calls test both sides, eligibility, empty and positive ties,
majorities, Solidarity and the independent graveyard vote. The test
supplies the activation and uses the opening harness with intercepted
services. A recorded duel reuses its saved reply.

Add `--flute` for the [Dragon list edit](shift.md#change-a-dragon-vote).
In the staged deal this removes three Dragon votes, giving Dinosaur a
six-to-three majority. The check covers all 24 entries, the changed
cards' printed types, both resolution modes and the separate graveyard
lookup. It also checks a multi-type vote and the same-type tribute rule.

For the [live shop duel](shift.md#watch-narumi-declare-a-type), pass
`--deck-rom` and a single fixed-deal link. This mode checks the packed
ARM9 and overlay 5 against the link and compares the NitroFS files with
the expected deck edit. It supplies the player's inputs in ARM and
checks the trap before and after the draw on turn three. The AI controls the
opponent. The check reads the resulting type from both the trap and
Skull Servant. Use `--save` with a new path for a separate melonDS run.

## Hand simulation flags

Follow the [fixed deal](shift.md#change-the-hand-simulation-flags).
The checker observes the hand calls to `DuelAI_StepSummonSimulation`
without replacing any results. Slots 0, 2, 3, 4 and 5 all reach the
first step in both runs. The flag byte at 0x0230E664 changes from
0 to 2. The selector and comparison rules retain their defaults.

| Observation | Original | Flags 2 |
| --- | --- | --- |
| Proposals by hand index | 0, 2, 4, 5 | 0, 4, 5 |
| Guaiba proposal | Update 216 | Update 194 |
| Effect comparisons in the checked interval | Three | None |
| Summon | Guaiba at 253 | Dino at 227 |
| Player after combat in melonDS | Gilasaurus destroyed, 7700 LP | Gilasaurus destroyed, 7700 LP |

The edited ARM case stops at the summon. Continuing the isolated
update loop through update 374 produced no attack and left the
player at 8000 LP. In melonDS Dino attacked Gilasaurus and the
player started turn three with 7700 LP. The reason for this
difference is open. Use melonDS to check combat on this path.

In the [tied hand](#alternate-summon-ties), Apocatequil
still wins with flags 2 for its slot and 6 for Phantom Skyblaster.

The [simulation code](../src/ov005/duel_ai_summon_simulation.c)
uses local storage for a synchronous call and reuses the active
search for a hand step. The field step needs a visible CID on entry.
Tuned Magician selects 2 instead of 1 on that first call. Resuming
a field simulation skips the lookup.

## Hand action level and tributes

Run the [level comparison](shift.md#lower-the-level-check-for-hand-action-2).
The ARM check uses two deals in memory. In the first, the ordinary
search summons Apocatequil in both builds. At update 189 the duel
engine returns mask 0x50 for each level 4 monster. Reuse that state
for direct calls to the [preview](#single-card-summon-preview).

| Request | Minimum 5 | Minimum 4 |
| --- | --- | --- |
| Action 2 | No estimate | 1800 and 1100 ATK, resumes at step 3 |
| Action 1 | 1800 and 1100 ATK, resumes at step 2 | Same |
| Action 0 | No estimate | Same |
| Default mask 7 | As for action 1 | As for action 2 |

The second deal uses 20 copies each of Curse of Dragon and Silver
Fang. The field is empty. Call `DuelAI_PrepareHandSummonAction`
directly with all three bits enabled unless specified.

* Silver Fang (level 3) passes action 1 and fails action 2.
* Curse of Dragon (level 5) needs one tribute. Action 1 fails.
  Action 2 with option 0 fails to find a tribute and clears the
  count. Option 2 fails with the estimate still at one.
* Option 1 matches the estimate, so the AI clears the count and
  passes action 2. Mask 3 blocks it. The engine offers no summon
  for Curse of Dragon even when the direct AI check passes.

The direct calls use the game's own estimates and comparisons.
These tests establish an internal decision change. A visible
difference during ordinary play remains unverified.

## Single-card summon preview

Run the [mask comparison](shift.md#restrict-a-single-card-summon-preview)
with the deck supplied in memory. Both runs play the ordinary
[tied hand](#alternate-summon-ties) up to battle. That path never
calls the isolated preview. For the alternate slot, selector 0
passes mask 0 to the evaluator. For the ordinary slot, selector −1
passes 6. The Gemini flag is independent of that choice.

The checker restores the state at update 189 for each direct ARM
call to `DuelAI_PreviewHandSummon`. The preview passes selector 1,
a priority initialized to −1 and a zero evaluation mask when it
reaches the evaluator. The test observes calls without replacing
their results.

| Request | Mask with 7 | Mask with 5 | ATK estimates for slots 0 and 1 |
| --- | ---: | ---: | --- |
| −1 or 3 | 7 | 5 | 1800 and 1100 with 7, both unset with 5 |
| 0 | 1 | 1 | Both unset |
| 1 | 2 | 2 | 1800 and 1100 |
| 2 | 4 | 4 | Both unset |

An unset estimate is −1. With action 1 enabled, two retries carry
priority 0x40001 before the final return of 0. Without it the
simulation returns 0 immediately. Checking only the return value
would miss the change. The test also checks the instance, cleared
Gemini flag, guard after the 0x24-byte candidate and restoration
of all 0x56C bytes of the suspended search.

## Alternate summon ties

Use [the two tie checks](shift.md#break-a-tie-between-alternate-summons)
with the other hand options at their defaults. The game deals
Apocatequil at index 0 and Phantom Skyblaster at 1. Both get priority
0x40001 from the original evaluator at update 190. Before pruning,
0xF enables both ordinary and both alternate options.

| Check | First maximum | Last maximum |
| --- | --- | --- |
| Mask after pruning | 0x7 | 0xD |
| Final argument of the simulation for slots 0 and 1 | 0, -1 | -1, 0 |
| Hand command | (1, 11, 0, 4) | (1, 11, 1, 4) |
| Monster in the center | Apocatequil, instance 69 | Phantom Skyblaster, instance 31 |
| Adjacent slot at battle start | Empty | Token, instance 83 |
| Battle starts | Update 297 | Update 336 |

The ARM test observes the evaluator without overriding its scores.
It then restores the state before the search and checks that the
one-pass caller returns 1 and the same mask. Prepared hands exercise
an empty list, both orders of unequal scores, a zero score and two
tied maxima after a lower score. The last case changes 0x1D to 0x35
while retaining all three ordinary options.

## Hand copy selection

Run [the original and edited hand searches](shift.md#choose-the-last-copy-in-hand).
With the fixed seed, four Garnets occupy zero-based slots 0, 2, 3 and
4 with instance numbers 69, 71, 73 and 63. Guaiba occupies slot 5.
The builder sets two bits per slot. The even bit admits the card
and the odd bit enables an alternate simulation.

| Check | First copy | Last copy |
| --- | --- | --- |
| Options at update 190 | 0xC03 | 0xF00 |
| Hand command | (1, 11, 0, 4) | (1, 11, 4, 4) |
| Instance summoned at 242 | 69 | 63 |
| Remaining Garnet queried at 263 | 71 | 73 |

After combat starts, the test supplies a separate hand with duplicates
at 0 and 16 and distinct cards at 59 and 60. It intercepts the action
checks to isolate selection across word boundaries. Slot 59 remains
eligible and 60 stays outside the scan. A filter and explicit requests
for slots 0 and 16 exercise the original duplicate rule. The reset
clears five words and leaves a sixth sentinel unchanged.

## Double Summon activation

Use [the mixed deck](shift.md#preview-a-second-normal-summon) to separate
duplicate cards from different monsters. The builder at 0x022DCB6C
checks the first occurrence of each CID. The opening mask is 0xC03
for Garnet and Guaiba at hand indices 0 and 5. At update 263 the
remaining copies of Garnet and Guaiba occupy indices 0 and 3.

| Observation | Original | Preview enabled |
| --- | --- | --- |
| Initial summon | Garnet, instance 69 at 242 | Same |
| Hand mask at 263 | 0 | 0xC3 |
| Spell | No activation before battle | Hand command 3, announcement at 270, events 34 and 51 at 278 and 282 |
| Next ordinary search | No second summon | 0xC3 without the filter at 307 |
| Battle starts | 308 with Garnet | 399 with Garnet and Guaiba, instance 41 |

The second event 56 at 335 has mode zero. Both runs end with no
remaining Normal Summon and zero available actions for instance 71.
Only after those checks does the test intercept the immediate search
to verify that Chain Summoning still receives a null filter.

## Extra summon rules

Follow [the threshold example](shift.md#raise-the-extra-summon-threshold).
The in-memory Double Summon duel below reaches the callback at updates
210, 255 and 268 with value 128. Check the summon at 232 and battle at
300 in both links. Only the original threshold starts automatic searches
at 255 and 268. The edited check stops after the first duel.

After battle starts, the test calls both rules directly on the disposable
machine. It intercepts slot effects, the remaining Normal Summon count
and the automatic search. A positive search result tests delegation
without claiming that either spell resolved. Check -1, one below the
minimum, the minimum and 511 with adjacent bits set. An active effect
in slot 11 for either card blocks Double Summon. Chain Summoning checks
its own effect once and returns early on the other player's turn.
Both skip the search while a Normal Summon remains.

## Immediate summon search

Use [the two immediate search commands](shift.md#skip-field-simulations-in-immediate-searches).
The first in-memory deck contains 20 copies each of Double Summon
(`0x1C33`) and Bronto (`0x1CAB`). The rule at 0x02328CF0 calls
`DuelAI_RunAutoSummonSearch` at updates 255 and 268. Check that the
initializer receives 0xFFFF, the hand keeps mode zero and only the
immediate field step changes mode. Both calls return zero. Compare
the entire 0x56C-byte search and the context at 0x022C4110 on return.

The second deck uses the [Bronto setup](#gemini-summon-search).
At update 571 the check asks for an immediate plan before the next
turn update. A signed index of 2 publishes the winning simulation
with score 2300. The hand-only result has index -1. The check uses
linked ARM code with simulated input and file reads. Neither case
requires a new screen comparison.

## Gemini summon search

Follow the [Bronto example](shift.md#skip-a-second-gemini-summon).
Use `--summon bronto` for the unmodified search and `--summon skip-bronto`
for the CID exclusion. Use `--summon hand-only` for the
[turn update switch](shift.md#limit-the-turn-search-to-the-hand).
Supply `--deck-rom` to verify the packed NitroFS against
the in-memory deck change. All four cases propose Bronto from hand slot 3
at update 198 and summon instance 73 on turn two. Only the original
continues the same zone 2 simulation across updates 572 through 574.
The proposal at 574 has bit 0x40 in plan byte 3. Check damage and LP
after the attack on Skull Servant. The test drives the player's inputs
through the next draw. Event 56 for instance 73 arrives at 601 in
the original, before combat. With either search edit, Main Phase 2 starts
at 740 and the same summon occurs at 751 without a field proposal.
Checking only the damage would miss this later summon.

For the [action edit](shift.md#block-an-ai-gemini-summon), use
`--summon block-bronto` with both search edits disabled. The AI
starts simulations at 572, 596 and 743. None proposes a second summon.
Main Phase 2 starts at 742. No event 56 occurs through the next draw.
The same monster occupies zone 2 and its flags lack bit 12, which
is set in the other three runs. Bit 6 alone cannot distinguish them.

Separate ARM calls use both sides and controller modes 0, 1, 2 and 4.
Only mode 1 rejects an otherwise legal Bronto action with this edit.
The underlying zone check still accepts it. Crusader remains eligible
with a summon available. Setting the spent summon flag blocks the action
while leaving the zone eligible. These controller checks use prepared
state, without a network session or replay.

Separate ARM controls intercept the filter and simulation entry on
both sides of the field. They check zone 4 with Bronto, Crusader of
Endymion and Guaiba. With mode zero, action mask 0x02 and a filter that
returns 0x10, Crusader still qualifies in all four cases. A filter
returning 0x0F rejects it. A resumed simulation skips that filter.
The controls supply a pending simulation result. The four-turn duel
runs the real simulation.

The turn update passes 0xFFFF to the initializer at update 190.
Only `hand-only` passes mode 1 to the Gemini search at 190 and 572.
The hand step at 191 retains mode zero. Only `skip-bronto` rejects
Bronto when calling the Gemini search directly in mode zero.
Separate checks exercise the two request fields, side mismatch,
phase 5 and the final handoff with a negative or zero plan index.
Only a valid index restores the 252-byte simulation.

## AI summon comparison

For the [hand search edit](shift.md#exclude-one-hand-summon), run
`tools/check_attack_target.py` with `--fixed-deal --summon exclude-guaiba`
on the edited link. The field search starts at update 190, followed by
the hand search at 191. In the original, the hand proposes the sources
0x2173, 0x2174, 0x20CD and 0x1FA2 from slots 0, 2, 4 and 5 at updates
198, 202, 216 and 221. Only the proposal at 216 disappears. The two
remaining comparisons use 0x15C and the last sees Dino's value of 2800.
The hand search passes the plan and best result at offsets 0x48 and
0x64 from the candidate. Check the summon and battle events below.

Run the [summon example](shift.md#change-an-ai-summon-on-a-tied-field-score)
with `--summon guaiba` for the original or `--summon dino` for the
shared edit. Use `--summon local-dino` for the [summon-only
edit](shift.md#ignore-a-value-gain-in-the-summon-search). The ARM check reads both
snapshots at `DuelAI_CompareEffectDetails` and the result and mask
at `DuelAI_TrySaveSummonPlan` + 0x1D4. It leaves the simulation
inputs and registers untouched.

| Update | Candidate score | Original and local flags | Shared edit flags |
| --- | ---: | ---: | ---: |
| 202 | -1400 | 0 | 0 |
| 216 | 1700 | 6 | 2 |
| 221 | 1500 | 0 | 0 |

The original and shared edit use mask 0x15C on all three updates.
The local edit uses 0x158. At 216 the shared result of 2 fails
the original mask and the unchanged result of 6 fails the local
mask. Both keep Dino. The incumbent on update 221 confirms which
snapshot survived. Check the summon at 253 and the attacker in zone 2
(Guaiba instance 63 or Dino instance 69). The target, damage and
destruction events must agree at 338, 377 and 400. The separate
[candidate order test](#ai-candidate-order) exercises the same comparator
with supplied scores and a different mask.

The original and local modes also call the linked selector on
separate snapshots. Only the value changes, from 2800 to 4500.
Both players see the same result of 4 from the comparator. With
scores of -3, 0 and 1700 the local rule keeps 2800. Scores -2 and
-1 bypass the restriction. A prepared Frozen Soul effect also
sets side flag 5 and keeps the full mask of 0x1FE for every score.
With the effect absent, a score of 1701 against 1700 gives 0x84,
which only the original restricted mask accepts. A score of 1699
loses under either mask. At equal scores, lowering the opposing LP
by 100 produces 0x4C and both masks accept the plan.
Check both the saved value and a marker in the 28-byte plan.
These controls bypass the zone search and do not play the Trap.

## AI candidate order

Use `tools/check_ai_candidate_cids.py` with the [Pyramid Energy
edit](shift.md#try-pyramid-energy-first-in-battle-simulations).
Check the 16 halfwords and their neighbors. Zero cannot be added,
but the membership check finds zero in a list with unused slots.
The indexed reader returns zero for out-of-range indices.

For both players and both hand orders, run the hand scan at 0x02383A78.
In the attack routine at 0x02307A88, execute the next-ID block at
+0x17A up to +0x2A, then supply the simulated score at result offset
0x14 and run the replacement block from +0x126 to +0x16E. The test
tags the two copies to identify the retained result and plan. The
scores are 5 against 5, 5 against 6 and 6 against 5. The card masks,
comparison and copying run from linked code. The intervening combat
simulation and the subsequent action are outside this check.

## Speed Spell counters

Use [the AI reserve edit](shift.md#keep-one-speed-counter-in-reserve-for-the-ai)
with `--ai-reserve 1`. The same test also checks the unchanged engine
thresholds and payments. The hand query at 0x022DAB80 returns availability
or a copy count. The scan at 0x02383A78 builds a list read through
0x0230ACC8. Both paths use prepared hands for each side. Clearing
bit 2 of the mode flags excludes all three Speed Spells from the list.

The gain check asks whether a spell fails now and passes after gaining
one counter. Gap Storm needs a difference of at least seven in either
direction. Accelerator Draw needs twelve counters and an opponent with
at most five. Compare a supplied opposing balance with a negative input
that triggers a read from the opponent's field.

Use [the two-card edit](shift.md#edit-speed-spell-requirements-and-costs)
with `tools/check_speed_spells.py`. The two options set expectations for
the compiled table. Each accepts 0 through 12.

* After the opening deal, supply a counter node in slot 11 and a
  Kuriboh in the Graveyard for Vision Wind or a face-up banished
  Stardust Dragon for Synchro Return. Try Dark Magician as an invalid
  target. Run `Duel_CheckEffectActivation` for both players at each
  balance from 0 to 12. Event 0x25 waives both counter checks and
  still requires a target.
* Enter the normal payment block at 0x021D44C8 with the source in
  r4. Stop at 0x021D44EC, before the next chain step. For a positive
  cost check command 0x3B, the negative delta, the balance after one
  update and the unchanged opposing balance. Effect kind 1 skips this
  block's charge. Payment is tested separately from activation.
* In a separate machine, load overlay 5 and check its threshold at
  0x0234719C. Angel Baton and Speed Energy are unchanged controls.
* The opening harness intercepts display notifications. The counter
  reader, activation callback, command handler and AI check execute
  from the linked binaries. The artificial board does not reproduce
  a complete Turbo Duel or the subsequent card resolution.

## Reproduce a failure

```sh
python tools/run_regressions.py --suite cpu --only story_dispatch.shift-ov031
python tools/run_regressions.py --suite full --emulator C:/tools/melonDS.exe --first last-turn
python tools/run_regressions.py --suite melonds --emulator C:/tools/melonDS.exe --only trade
```

Use the names from `--list`. Repeat `--only` to select several jobs. `--first` moves
one job to the front of its queue while keeping the rest. The default is six CPU
workers (`--jobs`) and one serial emulator worker. The default timeout is 1,800 seconds
per job (`--timeout`). Each invocation creates a new log directory under `--logs` or
the system temporary directory. Inspect `results.tsv` and the individual logs there.
A timeout, unexpected pytest skip, failed command or missing required result fails
the run. No previous successes are reused. After a fix, repeat the affected checks
on rebuilt inputs and run the complete matrix for the final game build.

The trade check uses timed inputs to walk to a save point. It runs last in
the default emulator queue to reduce overlap with CPU jobs. If it times out,
keep the failure log and use the isolated command above to check all three
links again. Compare the last completed link and the screen that timed out.
The log gives elapsed seconds per screen on each boot. While waiting for
the first radar, the driver can press A once more if both parts of the
selected Story menu remain visible after 2.2 seconds. It still requires
the radar and both saved copies. A timeout reports the last rectangle
checksum and the resumed marker if detected.

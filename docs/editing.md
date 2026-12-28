# What can I change?

Start with a [clean build](../INSTALL.md) and a separate test save. Find the
behavior here, then follow the linked instructions for its source or editor.
The [roadmap](roadmap.md) tracks wider coverage and remaining work.

| Change | Entry point and evidence | What still needs proof |
| --- | --- | --- |
| Adjust a duel activation condition | Change `LAST_TURN_LP_LIMIT` in [duel_last_turn.c](../src/ov003/duel_last_turn.c). The [1,500 LP example](shift.md#change-the-last-turn-lp-limit) tests both turn owners and follows the trap from the hand into battle. | Reproduce the duel from live inputs in the emulator. The replay uses a prepared save. Injecting an effect request can bypass eligibility. |
| Change a monster's ATK and the battle result | [Lower Garnet from 1900 to 1800](formats/cards.md#change-a-battle-result-with-one-atk-edit) in `card_prop.csv`. The same saved duel changes from a loss to a draw in melonDS. | The engine test covers 1790 and 1810 too. Choices come from a prepared recording. |
| Change which monster Last Turn can keep | Edit the mask in [duel_last_turn_target.c](../src/ov003/duel_last_turn_target.c). [Replay Ryko with and without a defender](shift.md#change-the-last-turn-target-filter). |
| Change who discards first in Last Turn | Reverse the two-player loop in [duel_traps.c](../src/ov003/duel_traps.c). [Check both hands](shift.md#reverse-the-last-turn-discard-order) in ARM and melonDS. | The replay shows which hand starts shrinking first. ARM checks individual card identities. The reversed order has only been played with the attacker's win. |
| Require a spare card for Fiend Comedian | Change the deck comparison in [duel_last_turn.c](../src/ov003/duel_last_turn.c). The [four cases](shift.md#change-the-fiend-comedian-deck-requirement) compare trap activation before and after the edit. | The linked ARM controller checks the trap with staged pile sizes. |
| Reverse the coin outcomes for Fiend Comedian | Change the match test in [duel_traps.c](../src/ov003/duel_traps.c). [Try both faces and both answers](shift.md#reverse-the-fiend-comedian-coin-outcomes) and compare the cards moved. | The turn-two ARM check stages the piles. The [five-turn replay](shift.md#replay-fiend-comedian-in-melonds) uses a hand-limit discard and checks both rules in melonDS. The player choices are scripted. |
| Find the card discarded by Drop Off | Follow the [draw and discard](shift.md#drop-off-and-the-drawn-card) from the activation check to `Duel_ResolveDropOff`. | ARM checks the exact instance. A saved replay in melonDS shows the opponent's hand shrink from six to five. |
| Change which card a computer opponent plays | [Find a card by name and change its priority](shift.md#change-ai-rule-priority) in the shared list or [set the minimum number of targets](shift.md#change-the-target-minimum) without moving the card. [Watch Narumi play Jurassic World first](shift.md#confirm-the-first-spell-in-melonds) with a fixed turn and shuffle. Or [restrict eligible hand slots](shift.md#change-narumis-first-hand-choice). | Both edits require unique rows. Only `DuelAI_HasEnoughEffectTargets` supports `--minimum`. The 188 shared prefix entries, other lists and most evaluation functions remain in the original objects. |
| Change which cards Fossil Dig can find | Set `FOSSIL_DIG_MAX_LEVEL` in [duel_target_rules.c](../src/ov003/duel_target_rules.c). [Check the ordered deck targets and Narumi's first spell](shift.md#change-the-fossil-dig-level-limit) or [change her search from Ptera to Gallim](shift.md#follow-the-fossil-dig-search). | The filter applies to both sides. The AI minimum is a separate setting. Other rows can share a CID or interpret their masks differently. |
| Change the AI's immediate target choice | [Replace Ptera with Stauriko](shift.md#change-the-extra-priority-list) using `ai_priority.py --replace-target 0x202E 0x20CE`. Narumi still has 15 legal targets. | This sorted list is shared. Earlier checks can still give a card priority. |
| Add a priority card without removing another | [Grow the conditional list](shift.md#grow-the-conditional-priority-list) and update its length. At level 2 Narumi takes Stauriko before scoring. At level 6 she still takes Ptera. | Keep the CIDs sorted. The list is shared and the predicate has card-specific exceptions. Only this two-byte addition and its padding have been checked. |
| Change how the AI resolves Dragon Ravine | [Use the general score in mode 1](shift.md#change-dragon-ravine-scoring) for the original effect CID 0x2359. The AI takes Dux instead of Darkspear from the same 11 cards. | The edit bypasses all mode 1 exceptions for this effect. Gold Sarcophagus keeps its original scores. |
| Change the AI attack bonus | [Award the 200,000 bonus only at 200 ATK](shift.md#change-the-attack-bonus) in `DuelAI_ScoreTargetStats`. Narumi chooses Aeolo over Gallim with the same four candidates. | Shared scoring rule. The immediate level 6 choice bypasses it. |
| Change which legal target the AI prefers | [Swap the scoring inputs](shift.md#change-the-target-scoring-inputs) in [duel_ai_target_score.c](../src/ov005/duel_ai_target_score.c). Narumi takes Stauriko instead of Gallim from the same four cards. | [Limit the edit to Fossil Dig in mode 1](shift.md#limit-the-scoring-change-to-fossil-dig) using the original CID. The 24-byte growth has been tested on this deal. |
| Change an opponent's deck | [Edit decks](formats/cards.md#edit-decks) or [redirect a filename](formats/cards.md#deck-filename-index). [Change Narumi's opening hand](formats/cards.md#change-narumis-opening-hand) in one CSV row and check the draws in the linked engine. [Check the extra deck on turn 1](formats/cards.md#duel-narumi-from-the-shop) in melonDS. | The ARM deal uses a fixed seed. The shop save skips earlier story progression. Test AI decisions separately. |
| Change an opponent's displayed value | [Edit row 22 in the opponents CSV](formats/opponents.md#change-the-number-beside-narumis-trophy). The number beside Narumi's trophy changes from 1330 to 1333. | Verify other consumers and the effects of the adjacent weights. |
| Change a profile adjustment | [Edit EvalPlayer](formats/evalplayer.md#edit-and-preview) in CSV. The [linked reader](../src/ov003/evalplayer.c) applies the changes in an ARM test. | Identify which selectors fire in play, the meaning of each field and when the values reach a save. |
| Add a command to a scene | [Insert a variable write before a wait](formats/rpg_ws.md#insert-a-write-before-a-wait). A new command in `pit01` survives the credits save and Continue in melonDS. | One numeric write per direct wait. Other sites and new command types need in-game tests. |
| Edit a story event or price | [Edit script operands](formats/rpg_ws.md#edit-script-operands-and-data), trace [DP payments](formats/rpg_ws.md#dp-prices-and-deductions) and [check saves](formats/save.md#duel-points-across-saves-and-retries). [Map edits](formats/save.md#ending-and-continue-in-melonds) have run through Continue in melonDS. | Existing instruction widths and data size are fixed. [Dispatch checks](formats/rpg_ws.md#script-command-dispatch) intercept handler bodies. |
| Choose a story race | [Change Toru's race](formats/rpg_ws.md#change-a-story-race) in one CSV cell. [Drive two different courses](formats/race.md#drive-the-opening-straight) from the same prepared save in melonDS. | Other race events have static coverage. |
| Move the finish line | [Finish on the opening straight](formats/race.md#finish-on-the-opening-straight) by changing the mode 0 condition in C. Check Toru’s and West’s victory lines in melonDS. | This affects course 1 time trials. The index is local to each road table. An unmodified full lap remains open. |
| Record a win in the save | [Insert a write before West’s victory line](formats/rpg_ws.md#save-a-victory-variable) with `before_message.csv`. Save at home and check Continue in melonDS. | 5,791 eligible calls. Only this one has in-game coverage. The linked ARM reader checks the value. |
| Choose dialogue by saved value | [Make Klaus react to the saved win](formats/rpg_ws.md#choose-a-line-by-saved-value) with `message_if.csv`. Resume both saves on the same ROM. | 5,733 calls have an alternative for the same speaker. Only Klaus’s English reply has been checked in melonDS. |
| Add a new line for Klaus | [Write all seven translations](formats/rpg_text.md#add-new-dialogue-at-home) in `hom01_extra.csv` and select ID 149 from `message_if.csv`. | Plain dialogue in hom01. ARM reads all seven languages. Two prepared saves check the English result in melonDS. |
| Change a race time limit | [Set Toru's limit to seven seconds](formats/rpg_ws.md#change-a-story-time-limit) in `race_limits.csv`. Check the timeout, loss dialogue and return to the story in melonDS. | Five eligible calls. Only Toru’s event has been played. Special modes need separate checks. |
| Change a race | [Widen a road and move an object](formats/race.md#widen-a-road-and-move-an-object). Use [coordinate lookup](formats/race.md#check-a-position) before placing objects and [check both successor slots](formats/race.md#check-the-links). | The moved patch appears on the opposite side in melonDS. Check collisions and the rest of the track. |
| Edit the card interface | Start with the [card panel](arm9_main.md#card-information-panel), [text](formats/cards.md#edit-card-names-and-descriptions) or [pictures](formats/cards.md#edit-small-card-pictures). | Check the affected layout, language and page boundaries in game. Some panel code still links from the original object. |
| Preserve unread messages in a full queue | [Change the exact-capacity check](arm9_main.md#preserve-unread-messages-at-exact-capacity) in C and compare a control assignment between two linked ARM instances. | Synthetic congestion, simulated SDK and DMA. The first save matches in melonDS. Live traffic remains open. |
| Change wireless behavior or sound | Start with [ad-hoc control code](arm9_main.md#ad-hoc-game-code-in-c) and [sound initialization](code_progress.md#sound-initialization-and-timer). | Simulated replies leave live radio behavior open. The timer and initialization code do not describe the full audio system. |

## Try a reversible edit

1. Run `ninja sha1`. For an archive edit, follow the [PAC setup](formats/pac.md#build-a-rom-from-the-extracted-members)
   and the editor's configuration steps. Run `ninja pac-sha1` before editing.
2. Choose a control and an expected change. For example, the
   [EvalPlayer example](formats/evalplayer.md#edit-and-preview) changes the first
   two profile values from 24 and 18 to 23 and 19 while keeping the other three fixed.
3. For [code in a complete unit](shift.md#build-a-local-change), use `ninja mod`.
   For PAC data alone or combined with code, use `ninja pac`. The output is
   `build/eur/mod/yugioh2011_eur.nds` or `build/eur/pac/yugioh2011_eur.nds`
   respectively. The mod target reads the original archives.
4. Check the original and modified builds using the same inputs. Record what you
   observed in an isolated ARM test and what you reproduced in play. For a size
   change, also [test relocation](shift.md#repeat-the-relocation-test).
5. Undo only your own edits and restore the original build options. Repeat the
   baseline check, including `ninja pac-sha1` for PAC edits. Run the
   [regression checks](testing.md) for the affected paths.

When adding a capability, link the actual source or editor, a reproducible check
and the remaining limitation. A passing round trip alone proves preservation.

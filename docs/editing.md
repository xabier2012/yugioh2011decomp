# What can I change?

Start with a [clean build](../INSTALL.md) and a separate test save. Find the
behavior here, then follow the linked instructions for its source or editor.
The [roadmap](roadmap.md) tracks wider coverage and remaining work.

| Change | Entry point and evidence | What still needs proof |
| --- | --- | --- |
| Adjust a duel activation condition | [Last Turn](shift.md#last-turn-and-the-replay-result) checks the active side and adjusted LP in overlay 3. [The ARM test](../tools/check_last_turn.py) covers both sides and the 1,000 LP boundary. | The original callback still runs. Link its unit from C and test an edited threshold through normal activation. Injecting an effect request can bypass the condition. |
| Change an opponent's deck | [Edit decks](formats/cards.md#edit-decks) or [redirect a filename](formats/cards.md#deck-filename-index). The [lookup](../src/main/deck_list.c) links from C. | Check the opponent's actual draws in a duel after redirecting a deck. Deck selection alone says little about AI decisions. |
| Change a profile adjustment | [Edit EvalPlayer](formats/evalplayer.md#edit-and-preview) in CSV. The [linked reader](../src/ov003/evalplayer.c) applies the changes in an ARM test. | Identify which selectors fire in play, the meaning of each field and when the values reach a save. |
| Edit a story event or price | [Edit script operands](formats/rpg_ws.md#edit-script-operands-and-data), trace [DP payments](formats/rpg_ws.md#dp-prices-and-deductions) and [check saves](formats/save.md#duel-points-across-saves-and-retries). [Map edits](formats/save.md#ending-and-continue-in-melonds) have run through Continue in melonDS. | Instruction widths and data size are fixed. Inserting a command requires adjusting references. [Dispatch checks](formats/rpg_ws.md#script-command-dispatch) intercept handler bodies. |
| Change a race | [Edit road records](formats/race.md#edit-a-road) and [check both successor slots](formats/race.md#check-the-links). | Drive the modified course. A well-formed table can still disconnect the road. |
| Edit the card interface | Start with the [card panel](arm9_main.md#card-information-panel), [text](formats/cards.md#edit-card-names-and-descriptions) or [pictures](formats/cards.md#edit-small-card-pictures). | Check the affected layout, language and page boundaries in game. Some panel code still links from the original object. |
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

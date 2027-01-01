# ARM9 code progress by ownership

Run the following from the repository root after configuring BYYP.

```sh
ninja code-progress
python tools/code_progress.py --modules
python tools/code_progress.py --transitions
```

The Ninja target refreshes the objdiff report. The second command reads
that report and lists main, ITCM, DTCM and all 50 overlays, including
modules with no reported code. The [tool](../tools/code_progress.py)
joins each entry to its symbol **by module and name**. Different
overlays can occupy the same address. An object's function offsets
alone cannot identify the original module or its owner.

## Reading the counts

Before publishing a change to the totals, run `ninja check-progress`.
It refreshes the report and [PAC inventory](formats/pac.md#inventory-editor-coverage)
and checks three code rows and two archive rows in the
[Progress table](../README.md#progress). It counts each top-level member
once and excludes nested records. For the code rows alone, use
`python tools/code_progress.py --check-readme` after `ninja code-progress`.
The checker prints the expected figures
for any missing, duplicated or outdated row and exits with an error.
It leaves the Markdown untouched. Keep the matching and linked totals
separate even when a new function matches exactly.

* **Entries** and **Bytes** reproduce objdiff's totals, including inferred
  sizes. **Unknown sizes** counts symbols still marked `unknown` in dsd.
* **Matched** counts individual functions at 100% in objdiff, including
  functions in unfinished units. **Linked** counts functions and bytes
  in units marked `complete`. Verify the resulting link with `ninja sha1 check`.
* **Metadata** isolates `BuildInfo` at 0x02000B88. The main symbol list
  marks it as data. Objdiff counts one 212-byte entry in the code totals.
* **Unclassified** keeps unresolved ownership visible. Its three matches
  are in overlay 1. Compiling a function alone does not establish who
  wrote the surrounding code.

The summary checks per-unit and overall function and byte counts
against the report. Missing, duplicate or ambiguous functions and
entries crossing a classification boundary stop the calculation.
The classified game percentage measures **only the mapped subset**.
It can decrease as new game regions enter the denominator. The remaining
overlays account for most of the unclassified bytes. There is no
whole-game percentage yet.

## Current map

Addresses below use an exclusive end. The main ranges follow the
[call graph and region map](arm9_main.md#game-code-and-libraries).
These are working boundaries, subject to revision as units are identified.

| Module | Range | Group | Evidence |
| --- | --- | --- | --- |
| Main | 0x02000C5C–0x02007D24, 0x020096B8–0x02009A78, 0x0200CA40–0x020310E4 | Game | Game entry point, [frame task manager](arm9_main.md#frame-task-manager), file paths, callers and matched units. Includes [both link queues](arm9_main.md#link-message-queues), the [ad-hoc game interface](arm9_main.md#ad-hoc-game-code-in-c) and [mode 2 profiles](arm9_main.md#keep-received-peer-options). Excludes the ARM cartridge block and the ad-hoc wireless range. |
| Main | 0x02007D24–0x020080B0, 0x020080B0–0x020096B8 | Unclassified | [Slot-2 serial driver and KT_NET_SIO](arm9_main.md#slot-2-serial-link). All 39 entries execute in the linked test. The diagnostic prefix identifies the protocol but leaves the origin of these 6,548 bytes open. |
| Main | 0x02009A78–0x0200CA40 | Unclassified | [Ad-hoc wireless helpers](arm9_main.md#ad-hoc-wireless-helpers) and the modules with `kt_net_adhoc` source paths. The first nine functions have 138 direct calls from the rest of the block. The test exercises all 110 entries with simulated radio input. The [last send routine and following getter](arm9_main.md#parent-startup-and-peer-events) use separate contexts. |
| Main | 0x020310E4–0x0209B288 | Library | Change of instruction mode and calling pattern, SDK and runtime functions. Internal library boundaries remain open. |
| ITCM | 0x01FF8000–0x01FF98C4 | Game | Seven [glyph drawing routines](formats/fw_font.md#itcm-glyph-drawing) link from a [single C unit](../src/itcm/font_blit.c) of 6,340 bytes. All nine direct calls come from the game's [text callbacks](../src/main/font_draw.c) between 0x02005CC4 and 0x02006050. The eight-bit callbacks also read the palette bank at `gTextState + 0x18`. The next entry switches to ARM and has a caller in the library range at 0x0203A798. Its ownership remains open. |
| ITCM | 0x01FF9C8C–0x01FFA044 | Game | The [button and touch filters](formats/rpg_ws.md#hold-the-stylus-to-advance-dialogue) link from C, 280 and 472 bytes. The 200-byte sampler at 0x01FF9DA4 remains delinked. The field loop calls it at 0x0215F5AC. It reads the enable flag in `gStoryTouch` and passes both filters their records in overlay 31. |
| ITCM | 0x01FF9B54–0x01FF9C64 | Library | The [DMA register writer](formats/nclr.md#title-dma) serves both GX and MI. The next function splits [geometry FIFO requests](formats/narc.md) at 472 bytes. The two Thumb functions occupy 272 bytes. The ARM routine at 0x01FF9C64 reads overlay 31 data and stays outside this range. |
| Overlay 0 | 0x02141700–0x02142034 | Game | [Display effects](#overlay-0-display-effects) used by startup and tied to the game's brightness state in main. |
| Overlay 0 | 0x02145F58–0x0214600C | Game | [Flash file callbacks](#overlay-0-flash-file-callbacks) that connect the player to the game's heap and file loader. |
| Overlay 1 | 0x02144F08–0x02146088 | Game | Seven [shop pack functions](../src/ov001/shop_packs.c), 4,480 bytes linked from C. The 22 opponent lists and 21 structure deck requirements occupy 448 data bytes. [Change when a pack first appears](formats/save.md#unlock-pack-6-earlier-in-the-shop). |
| Overlay 2 | 0x02151B00–0x02152358 | Game | All six functions belong to the [startup logo sequence](#overlay-2-startup-logos). |
| Overlay 3 | 0x02142AC4–0x02143194, 0x02144D40–0x021457F4, 0x02145EFC–0x0214656C, 0x02195228–0x02195254 | Game | [Duel dispatcher](shift.md#tutorial-duel-dispatch), its four stage targets and three exit helpers. The last stage calls 0x02145EFC and 0x02146240 to handle duel state and 0x02195228 to release the tutorial buffer in mode 9. |
| Overlay 3 | 0x021457F4–0x0214586C | Game | [Player ordering](#link-duel-setup) reads the low bit of the selected slot in the duel setup. |
| Overlay 3 | 0x02141818–0x02142238 | Game | Stage 1 calls this routine at 0x02145114 after loading five persistent duel graphics. The [tutorial test](shift.md#tutorial-duel-dispatch) follows 29 temporary files through `Display_LoadGraphics` and `File_Free`. |
| Overlay 3 | 0x02169CEC–0x02169F5C, 0x0217E814–0x0217F3BC | Game | The calls at 0x0214182C and 0x02141B44 load the cursor and hand icon, then the two duel stage backgrounds. The second helper calls the phase selector at 0x02169F3C. It chooses between `duel_stage_phase1_P` and `duel_stage_phase2_P`. The [six phase buttons](shift.md#duel-phase-buttons) use the same selector, a shared asset table, touch rectangles and the main OAM manager. |
| Overlay 3 | 0x0223C4E8–0x0223C52C, 0x0223C824–0x0223C838, 0x0223C9D0–0x0223CA50 | Game | [Graveyard sides, archetype test and four target callbacks](#graveyard-targets), 212 code bytes and four alignment bytes. |
| Overlay 3 | 0x02243A9C–0x02243AA8, 0x02243B9C–0x0224401C, 0x0224C4F4–0x0224CD6C | Game | [Response scans](shift.md#phase-response-scans) use the duel query, dispatch table and 60 rows of card IDs and callbacks. The 17 entries cover 3,332 bytes. The wrapper and six table callbacks have sizes inferred from the next symbol. |
| Overlay 3 | 0x022460C0–0x02246128 | Game | [Target reactions](#target-reactions). One 104-byte Thumb predicate. |
| Overlay 3 | 0x022481C0–0x02248248 | Game | The [turn scan](shift.md#turn-change-banner) checks the pending flag and player before calling up to 181 entries. |
| Overlay 3 | 0x02253A04–0x02253EC8, 0x0224C28C–0x0224C46C | Game | [Draw phase and query handling](shift.md#draw-phase-after-a-turn-change). The stage 1 Thumb entry has an inferred size of 1,218 bytes in the report. The four query routines cover another 480 bytes. |
| Overlay 3 | 0x0216A27C–0x0216A644, 0x0216D1B4–0x0216D23C, 0x0216D24C–0x0216D3E8 | Game | The field reset clears both sets of eleven positions and disables input. The [Draw prompt](shift.md#draw-icon-and-deck-selection) loads the icon, builds the masks and packs the selected position at field +0x8B8. |
| Overlay 3 | 0x0219CE2C–0x0219CEE0, 0x0219D970–0x0219DA2C, 0x0224B7CC–0x0224B970, 0x0224BC40–0x0224C28C | Game | Position counts, side selection and query dispatch. The [Draw replay](shift.md#draw-icon-and-deck-selection) checks 28 results per prompt. The helper at 0x0224B8B0 is classified by inspection of the other query cases at 0x0224C10E. |
| Overlay 3 | 0x0224BA14–0x0224BA34, 0x0224BC14–0x0224BC40, 0x02258FA8–0x02258FD0, 0x0225C1F0–0x0225C25C, 0x022656DC–0x02265768 | Game | Eight direct type 7 calls use four [field selection callbacks](shift.md#hand-selection-and-playback). The masked path tests the side and slot, then saves the result. |
| Overlay 3 | 0x0219DA5C–0x0219DAA4, 0x021B22F8–0x021B2338, 0x021C7600–0x021C7626, 0x021D2D40–0x021D2D78, 0x02214860–0x02214904, 0x0225BF24–0x0225BF30 | Game | [Fengsheng Mirror](shift.md#choosing-a-spirit-monster) checks the redirect and the target hand. The two counters visit positions or pass CIDs. The effect uses the choice for commands 40 and 62. The branch for stage 100 calls the thunk at 0x0225BF24. |
| Overlay 3 | 0x0224B9F0–0x0224BA14, 0x0225965C–0x02259878, 0x022599F8–0x02259A50, 0x0225A238–0x0225A8B4 | Game | The type 8 setter, selection dispatcher, job setup and the predicates and updates for jobs 6 and 7. The four [hand requests](../src/ov003/duel_hand_request.c) for jobs 5–7 link from C (80 bytes before padding). See the [recovered Thumb calls](dsd_fixes.md#overlay-3-hand-selection). |
| Overlay 3 | 0x021AC620–0x021AC798, 0x021B1EE8–0x021B1F7C | Game | [Field order](../src/ov003/duel_field_order.c) and [graveyard race](../src/ov003/duel_graveyard_race.c) use both players’ slots. The active card check at 0x021ABFA8 also links from C. |
| Overlay 3 | 0x021E5060–0x021E5084, 0x021F01C0–0x021F01E0, 0x021FB810–0x021FB850 | Game | [Slot marker, guard and zone move activation](shift.md#extend-alien-infiltrators-movement). Three functions in 132 bytes with six relocations. |
| Overlay 3 | 0x021C75DC–0x021C7600, 0x022236B0–0x02223758, 0x022386F0–0x0223872A, 0x0223872C–0x022387BC | Game | [Field zone command, move resolver, filter and selector](shift.md#extend-alien-infiltrators-movement). Four functions in 406 bytes with 16 relocations. |
| Overlay 3 | 0x02231E08–0x02231F50 | Game | [Four fusion lookups](#fusion-materials), 328 bytes and 11 relocations. |
| Overlay 3 | 0x0219AD0C–0x0219AD50, 0x0225B6A0–0x0225B6FC, 0x0225C81C–0x0225C8F0 | Game | [Attribute requests and field choices](#attribute-requests-and-field-choices), three linked functions in 372 bytes. |
| Overlay 3 | 0x021F4E24–0x021F4E58, 0x021F7624–0x021F7642 | Game | [Both hands](../src/ov003/duel_both_hands.c) and the [D.D. Designator condition](../src/ov003/duel_designator_check.c) link from C. Two functions, 82 bytes before alignment. |
| Overlay 3 | 0x02219E78–0x02219FC8 | Game | [D.D. Designator](../src/ov003/duel_designator.c) reveals the other hand, resolves zero, one or multiple matches and hides the hand again. The [miss penalty](shift.md#keep-the-hand-on-a-miss) can be disabled. |
| Overlay 3 | 0x0223686C–0x02236958 | Game | [Card name selection](../src/ov003/duel_effect_name.c) for six effects. One linked function, 236 bytes. |
| Overlay 3 | 0x021A1D70–0x021A1E24 | Game | [Field Effect Monster and Gemini checks](../src/ov003/duel_field_effect_monster.c), three functions and 180 bytes linked from C. |
| Overlay 3 | 0x0219F03C–0x0219F190, 0x0219F2BC–0x0219F508, 0x0219F9E0–0x0219FBF4 | Game | [Effect removal and expiration](shift.md#extend-pyramid-energy-through-the-next-turn). Twelve functions and 928 bytes linked from C in the first two ranges, including the [field move filter](shift.md#keep-pyramid-energy-on-a-field-move) and [list and pool filters](../src/ov003/duel_effect_filters.c). The 532-byte expiration routine remains in the original object. |
| Overlay 3 | 0x022116C8–0x022118A0, 0x02237494–0x02237554 | Game | [Monster stat effects and labeled options](shift.md#double-the-pyramid-energy-bonus), two functions and 664 bytes linked from C. |
| Overlay 3 | 0x022378E4–0x022379B8, 0x02259A9C–0x02259ABE | Game | [Declare an attribute](../src/ov003/duel_effect_attribute.c) and [start selection job 12](../src/ov003/duel_attribute_request.c). Two linked functions in 246 bytes. |
| Overlay 3 | 0x021AD334–0x021AD410, 0x021B0828–0x021B088C | Game | [Monster counts and field checks](#monster-counts-and-field-checks). Six functions in 316 code bytes. |
| Overlay 3 | 0x021A0BC8–0x021A0D20 | Game | [Field links](#field-links). Three functions in 344 code bytes read the effects attached to the two players' field cards. |
| Overlay 3 | 0x021A1238–0x021A12D4, 0x021A1430–0x021A14E8 | Game | [Effect lookups](#effect-lookups). Six functions in 340 code bytes. |
| Overlay 3 | 0x021D2B38–0x021D2C1C | Game | Three [activation checks](../src/ov003/duel_activation_cost.c) link from C in 228 bytes. [Speed Spell requirements](shift.md#edit-speed-spell-requirements-and-costs) and [costs](shift.md#waive-the-cost-of-card-of-sanctity) use different checks. The [call inventory](dsd_fixes.md#activation-cost-exemptions) covers 88, 28 and 112 Thumb calls. |
| Overlay 3 | 0x021D2AD8–0x021D2B1C, 0x02234634–0x0223473C, 0x022347B0–0x02234880 | Game | [Field targeting](#field-targeting). Three functions in 540 code bytes. |
| Overlay 3 | 0x02235604–0x02235700 | Game | [Single-target selection](#single-target-selection). The 252-byte callback links from C. |
| Overlay 3 | 0x021C750C–0x021C7536, 0x0223473C–0x022347B0, 0x02234880–0x022348C0 | Game | [Instance targets](#instance-targets). Three functions in 222 code bytes. |
| Overlay 3 | 0x022345F4–0x02234634, 0x02236618–0x022366A8, 0x0225BE1C–0x0225BE2C | Game | [Store choices](../src/ov003/duel_effect_choice.c), [select a type](../src/ov003/duel_effect_race.c) and [request the prompt](../src/ov003/duel_race_request.c). Three units with ten relocations. |
| Overlay 3 | 0x021AF0A8–0x021AF1E8 | Game | [Gemini summon checks](shift.md#block-an-ai-gemini-summon). Two functions, 320 bytes. The field check is independent of the remaining Normal Summon count. |
| Overlay 3 | 0x021B88F0–0x021B8D78 | Game | [Resolve monster types](../src/ov003/duel_race_resolver.c) in one linked function of 1,160 bytes. |
| Overlay 3 | 0x022078FC–0x02207A06, 0x022087B4–0x02208848 | Game | [Filter choices or scan both fields](../src/ov003/duel_choice_queue.c) and [resolve the effect value](../src/ov003/duel_choice_effect.c). |
| Overlay 3 | 0x021B8E48–0x021B92A4 | Game | [Resolve field attributes](../src/ov003/duel_attribute_resolver.c) in one linked function of 1,116 bytes. |
| Overlay 3 | 0x021B92A4–0x021B93A4 | Game | [Field attribute readers](../src/ov003/duel_field_attribute.c), mask and membership test. Four functions in 256 bytes. |
| Overlay 3 | 0x021B8D78–0x021B8E48 | Game | [Field type readers](../src/ov003/duel_field_race.c), the mask and membership test. Four functions in 208 bytes. |
| Overlay 3 | 0x021BE254–0x021BE2D8, 0x021C7CAC–0x021C7D10 | Game | The [handler](../src/ov003/duel_field_value.c) and [two producers](../src/ov003/duel_field_value_queue.c) of command 57 set or add to the effect value of a field slot. |
| Overlay 3 | 0x021B104C–0x021B109C, 0x021B2010–0x021B2094, 0x021B93CC–0x021B940C, 0x021BC4B8–0x021BC918, 0x021BE63C–0x021BE83C, 0x021C1C38–0x021C1CF0 | Game | Commands 62, 40 and 83 move a card, identify a choice or change hand visibility. Helpers append to the graveyard, compact a hand and set or clear player flags. |
| Overlay 3 | 0x021C6B00–0x021C6D8E, 0x021C6D90–0x021C6DD6, 0x021C6DD8–0x021C6E96, 0x021C6E98–0x021C6EBA, 0x022625A4–0x022628B8 | Game | Card movement command builder, its eight wrappers and three cost callbacks. [Machina Cannon](shift.md#paying-for-machina-cannon) uses 0x021C6E74. The last callback is shared by thirteen CIDs. |
| Overlay 3 | 0x0225D430–0x0225D498, 0x02260E48–0x02260EB0, 0x02260F08–0x02261034, 0x022611F4–0x0226126C, 0x022612B4–0x02261324, 0x022651B8–0x02265470, 0x022693C4–0x02269614 | Game | Hand cost check, six predicates, predicate lookup and effect context save and restore. The [controlled cases](shift.md#choosing-a-spirit-monster) cover eight source CIDs. |
| Overlay 3 | 0x0216B614–0x0216BAD8, 0x0216D3E8–0x0216D57C, 0x0216D5CC–0x0216E41C | Game | The [field update](shift.md#deck-taps-and-card-transfer) filters touches, identifies the selected zone and checks whether a player can use it. |
| Overlay 3 | 0x021795A8–0x021795C4, 0x0217A0F4–0x0217A2DC | Game | Five control functions, 516 bytes. The field update and the calls at 0x02153AAC and 0x0215529C reset seven slots. The [hand selection tests](shift.md#hand-selection-and-playback) exercise both resets, the slot setter and the two feedback paths called at 0x0217BA10 and 0x0216DCD8. |
| Overlay 3 | 0x02179BB0–0x02179BDC, 0x0217A2DC–0x0217A414, 0x0217A6F8–0x0217B51C | Game | The query check and two input paths pass a packed zone and a request to 0x0224C28C. The deck tap goes through 0x0217A3CC. The other call at 0x0217B11C reads a request from the control list. |
| Overlay 3 | 0x021A7D98–0x021A8004 | Game | [Main and Extra Deck counts](#main-and-extra-deck-counts) link nine functions and 620 bytes from C. |
| Overlay 3 | 0x021A7C94–0x021A7D18, 0x021B1FA4–0x021B2010, 0x021D0950–0x021D12F4 | Game | Deck removal, hand insertion and the draw routine that queues command 0x56. The hand routine also checks for tokens and Extra Deck monsters. |
| Overlay 3 | 0x022538FC–0x02253A04, 0x021ABFA8–0x021AC004 | Game | [Draw checks](shift.md#responses-after-a-draw) inspect opposing slots 5–9 and 0–4. The report groups the helper at 0x02253994 into the inferred 264-byte entry at 0x022538FC. |
| Overlay 3 | 0x021A23E0–0x021A241C, 0x021A32B4–0x021A3320, 0x021A36EC–0x021A3800 | Game | Look up a card instance, check the slot and resolve the card ID, including effects that replace the ID. |
| Overlay 3 | 0x021D2FC4–0x021D3424, 0x021FDFCC–0x021FE01C | Game | Unpack effect requests, create active or pending entries and check the slot value for CID 0x1DA5. The latter entry has an inferred size of 80 bytes. |
| Overlay 3 | 0x021B940C–0x021B945C, 0x021D2A40–0x021D2AAC | Game | Update a field flag and queue command 0x29 when the bit changes. |
| Overlay 3 | 0x021BB0DC–0x021BB128, 0x021BC224–0x021BC254, 0x021C12F0–0x021C1388 | Game | [Commands 20, 29 and 3](shift.md#battle-and-end-commands) open and close the Battle query and mark both players' lists at End. |
| Overlay 3 | 0x021D3E78–0x021D6CA4, 0x021D6D34–0x021D6D98 | Game | The [field effect replay](shift.md#resolving-the-field-effect) enters the dispatcher, pending list transfer, response and resolution routines. The [Last Turn check](shift.md#last-turn-and-the-replay-result) also enters the response and resolution routines with an active request. |
| Overlay 3 | 0x021CF538–0x021CF582, 0x021CF5BC–0x021CF612 | Game | [Field returns](shift.md#return-call-to-the-deck-in-field-action-3). The dispatcher calls the hand and deck helpers at 0x0219DE3A and 0x0219DEE4. Both construct a 36-byte effect source. The mask helper called at 0x02264F9E copies the caller's source through the transfer queue. Three functions cover 160 bytes before alignment. |
| Overlay 3 | 0x021CDD4C–0x021CDDA8, 0x021CF374–0x021CF40C, 0x02204674–0x02204724, 0x02204898–0x022048B0 | Game | Two [destruction callbacks and their target checks](shift.md#return-only-the-selected-spell-to-hand) link from C. The [transfer queue and four single-slot helpers](shift.md#banish-the-selected-spell) link another 244 bytes. The deck helper distinguishes Extra Deck monsters. |
| Overlay 3 | 0x021D6E40–0x021D732C, 0x021DB3BC–0x021DB3EC | Game | Three [field target filters](shift.md#limit-typhoon-to-set-cards) link from C. They supply masks to the shared slot checker at 0x021D6E40, which still uses the original object. |
| Overlay 3 | 0x021A25A0–0x021A25E8, 0x021BA9AC–0x021BA9C4, 0x021BAC00–0x021BAC32, 0x021F591C–0x021F59D4 | Game | [Drop Off and Fiend Comedian](shift.md#change-the-fiend-comedian-deck-requirement) check the drawn instance, field restrictions and pile sizes. Both conditions link from C. |
| Overlay 3 | 0x021C7098–0x021C7104, 0x021D2094–0x021D2146, 0x021D2148–0x021D2168, 0x02259B88–0x02259BC8 | Game | [Transfer and coin selection helpers](dsd_fixes.md#drop-off-and-fiend-comedian) still use original objects. |
| Overlay 3 | 0x02214DC0–0x02214DE6, 0x02214DE8–0x02214EE4 | Game | [Drop Off](shift.md#drop-off-and-the-drawn-card) discards the drawn card. [Fiend Comedian](shift.md#reverse-the-fiend-comedian-coin-outcomes) resolves a coin toss. Both link from C. |
| Overlay 3 | 0x021CF75C–0x021CF768, 0x021DE730–0x021DE740, 0x021F59D4–0x021F5A1C, 0x02214EE4–0x0221500C, 0x0224BA34–0x0224BA58 | Game | The [three callbacks and two callees](dsd_fixes.md#overlay-3-last-turn-callbacks) for Last Turn include the [LP test](shift.md#change-the-last-turn-lp-limit), [target filter](shift.md#change-the-last-turn-target-filter) and [resolver](shift.md#reverse-the-last-turn-discard-order) linked from C. Two helpers still use original objects. |
| Overlay 3 | 0x0224A118–0x0224A874, 0x0224AD94–0x0224AE50, 0x0224AEB8–0x0224AF10, 0x0224B094–0x0224B184 | Game | Find a CID in four effect tables, call the condition and resolution callbacks, and pack the selected effect request. |
| Overlay 3 | 0x021CDE04–0x021CDE44, 0x021E8C40–0x021E8CC8, 0x021F0134–0x021F01C0, 0x021F5D84–0x021F5E38 | Game | [Card of Sanctity](shift.md#activate-card-of-sanctity-with-an-empty-field), five functions linked from C in 520 bytes. The field transfer wrapper and the two hand counters have other callers. |
| Overlay 3 | 0x021BAE30–0x021BAEDC, 0x021F069C–0x021F06B8, 0x02206304–0x022065F8 | Game | The [permission and activation checks](shift.md#require-more-cards-to-activate-graceful-charity) and the [count lookup and resolver](shift.md#refill-to-one-card-with-card-of-sanctity) link from C, 956 bytes total (172, 28, 692 and 64). The 756-byte table counts as data. |
| Overlay 3 | 0x021C6988–0x021C6A0C | Game | [Hand to deck and zone transfers](shift.md#return-a-card-on-top-with-helping-robo), two linked functions in 130 bytes plus two bytes of alignment. |
| Overlay 3 | 0x021D12F4–0x021D1300, 0x0220CA44–0x0220CBB4, 0x022598A0–0x022598CC, 0x02259994–0x022599C8 | Game | Draw for an effect, [resolve a draw and request a discard](shift.md#keep-two-of-graceful-charitys-three-draws). The last three functions link from C (464 of 476 bytes). |
| Overlay 3 | 0x021C7628–0x021C7654, 0x021D2624–0x021D2660, 0x0221939C–0x0221943C | Game | [Archfiend's Oath](#archfiends-oath) and the two Deck reveal commands, three functions in 264 bytes. |
| Overlay 3 | 0x021CF310–0x021CF31C, 0x022218B8–0x022219BC, 0x02269314–0x02269320 | Game | [Dreadmaster](shift.md#set-dreadmasters-summon-limit) and the two wrappers for field transfers and summon requests link from C. |
| Overlay 3 | 0x0225D6E0–0x0225D73C | Game | [Available summon actions](../src/ov003/duel_summon_actions.c), 92 bytes. A spent Normal Summon requires a card-specific exception. |
| Overlay 3 | 0x02269048–0x022690F0 | Game | Three [summon routines](../src/ov003/duel_summon_request.c) poll an effect, resume a saved request, and initialize local and received requests. |
| Overlay 3 | 0x02256CA0–0x02256F24, 0x0226925C–0x02269314 | Game | Two field scans, the Last Turn state machine and the summon request that extracts the selected instance and CID. |
| Overlay 3 | 0x0216D0B8–0x0216D1B4, 0x0214656C–0x021466E8 | Game | Four functions, 632 bytes. [Notifications 51 and 52](shift.md#effect-chain-selection) save field positions and consume matching chain levels. Display state 6 reads the current duel mode and can request mode 5, reloading the sub OBJ numbers when changing from mode 4. |
| Overlay 3 | 0x02164514–0x0216456C, 0x0216A760–0x0216A7E8, 0x0216B344–0x0216B39C, 0x0216CE30–0x0216D0B8 | Game | Five functions, 960 bytes. The [field list replay](shift.md#field-position-lists) exercises both list types, the timer query, field record lookup and effect request. |
| Overlay 3 | 0x0214EFF0–0x0214F0C4, 0x0214F138–0x0214F450, 0x02152040–0x02152168, 0x02152460–0x021524A8 | Game | Eight functions, 1,372 bytes. Place and update display records, check movement, and walk the hand and paired records on both sides. The [field replay](shift.md#field-movement-and-command-waits) tests each record in isolation. |
| Overlay 3 | 0x0216A7E8–0x0216B344, 0x0216B39C–0x0216B614 | Game | Twelve functions, 3,540 bytes. Handle notifications 26–29, select field slots, compute the cursor pulse, scan for motion and convert between slot and screen coordinates. |
| Overlay 3 | 0x0214B488–0x0214B490, 0x0218CDE0–0x0218CF44, 0x02191BA4–0x02191D54, 0x021945D8–0x02194650 | Game | Five functions, 916 bytes. The [view replay](shift.md#field-movement-and-command-waits) follows the poll 26 return helper and modes 11 and 12. Separate controls check 15 ID substitutions and bit 26 in the first five slots on each side. |
| Overlay 3 | 0x0214EF30–0x0214EFF0, 0x0214F0C4–0x0214F138, 0x0214F450–0x0214FB9C, 0x0214FD00–0x0214FE88, 0x0214FF10–0x021506F8 | Game | Ten functions, 4,592 bytes. Look up and age 50 card cache entries, set up two rotations and draw individual field records. The two wrappers at 0x0214F450 and 0x0214F468 both jump to 0x0214F478. |
| Overlay 3 | 0x0214EBE8–0x0214EDD0 | Game | Two functions, 488 bytes. Set up four card backs and three palette slots, then load [small card pictures](shift.md#field-card-pictures) on demand. |
| Overlay 3 | 0x0214284C–0x021428B0, 0x0214FB9C–0x0214FD00, 0x021514F4–0x02151730, 0x0215F594–0x0215F844 | Game | Nine functions, 1,716 bytes. Choose the visible side, request a [hand preview](shift.md#hand-card-previews), move the seven-record window and blend two OBJ palettes. Includes the empty hook called from 0x0216A150 immediately before hand setup. |
| Overlay 3 | 0x02151730–0x02151EAC, 0x02151ED0–0x02152040, 0x021854D4–0x021854FC | Game | Eight functions, 2,324 bytes. Edit the [hand](#overlay-3-hand-records), position its cards, test touches, find the nearest slot, reveal and initialize records and scale a HUD tick. |
| Overlay 3 | 0x0217111C–0x0217139C, 0x021945D0–0x021945D8 | Game | Five functions, 648 bytes. Draw, test and restore the [hand arrows](shift.md#hand-edits-and-input). The eight-byte function returns one to the left and right checks at 0x0216C7BC and 0x0216C7F8. |
| Overlay 3 | 0x02143268–0x021434FC | Game | The 660-byte [turn clock](shift.md#draw-and-effect-prompts) checks the active player and input state before advancing the response countdown. |
| Overlay 3 | 0x0214FE88–0x0214FF10, 0x021506F8–0x021514F4 | Game | Eighteen functions, 3,716 bytes. Three helpers reset cached indicator fields. The dispatcher at 0x0214FFD8 selects a renderer by field slot. Its callees query card state, choose icons and draw digits. The [face-up test](shift.md#field-card-pictures) exercises slot 4 with zero stats and with distinct ATK and DEF values. Other slots need separate coverage. |
| Overlay 3 | 0x02151EAC–0x02151ED0, 0x02152168–0x021521A4, 0x021524A8–0x0215279C | Game | Four functions, 852 bytes. Adjust a count in duel mode 10, draw the seven hand records and position paired records and stack depth sprites. |
| Overlay 3 | 0x0216E41C–0x0216E574, 0x0216EA6C–0x02170F24 | Game | Twelve functions, 9,744 bytes. The field draw calls from 0x02146118 and 0x02146138 reach the timer draw and the field passes. The [sprite checks](shift.md#tutorial-oam-transfers) compare both engines after each movement update. |
| Overlay 3 | 0x0219CAE4–0x0219CBB8, 0x0219CCBC–0x0219CE2C | Game | Three Thumb readers, 580 bytes. For slots 0–10, read the low 14 ID bits or the halfword at +6 or +8 of a 20-byte card record. All three fall back to the original slot when the subindex exceeds the field. |
| Overlay 3 | 0x0215F918–0x0215FBAC | Game | Five functions, 660 bytes. The [summon replay](shift.md#paying-for-machina-cannon) runs both main OAM callbacks, renderer setup, multicell drawing and the duel effect initializer. It verifies the localized start and result palettes and the matrix and sprite uploads. |
| Overlay 3 | 0x0215F900–0x0215F918, 0x02163274–0x021637AC, 0x0216456C–0x02164578, 0x02168254–0x02168644, 0x021688DC–0x021695A0, 0x0218D324–0x0218E2C0 | Game | Nine functions, 9,644 bytes. The [mode 7 replay](shift.md#field-position-lists) connects the view and draw dispatchers to the duel animation loader, submission, callback and release. A separate caller at 0x021668A8 selects another sequence through 0x02168604, which installs the same callback. |
| Overlay 3 | 0x0218E2C4–0x0218E63C, 0x0218E648–0x0218E6D4, 0x0218E7CC–0x0218EC38, 0x021916C0–0x02191850 | Game | Five functions, 2,560 bytes. Prepare the display selection, resolve field coordinates and run mode 7 for both effect variants. |
| Overlay 3 | 0x0219C5F8–0x0219C64C | Game | Four Thumb functions, 84 bytes. Read the side, zone and blocked flag and update the flag in a [target mark](../include/ov003/duel_target_list.h). The [rank accessors](../src/ov003/duel_target_rank.c) at 0x0219C88C–0x0219C8C8 below share the same halfword. |
| Overlay 3 | 0x0215C0C4–0x0215CC14, 0x0219AF00–0x0219AF50, 0x0219C430–0x0219C528, 0x0219C88C–0x0219C8C8, 0x0219C908–0x0219C93C, 0x0219E964–0x0219EA28 | Game | Ten functions, 3,532 bytes. [List confirmation and playback](shift.md#recorded-list-choices) build candidates, apply [selection limits](../src/ov003/duel_target_limit.c), map rows to ranks and dispatch dialogue and list answers. The [timed duel](shift.md#five-turns-and-the-duel-clock) also checks the dialogue poll across turns. |
| Overlay 3 | 0x0219C528–0x0219C534, 0x0219CA28–0x0219CAE4, 0x0219CBB8–0x0219CCBC, 0x021A220C–0x021A23E0, 0x021A25E8–0x021A2616 | Game | Five functions, 974 bytes. Resolve the saved record and locate a card by its encoded position, including the missing-card path. |
| Overlay 3 | 0x021BF5E4–0x021BF884, 0x021C2580–0x021C2628, 0x021C2760–0x021C28B4, 0x0224BBB0–0x0224BBCC, 0x0225B160–0x0225B298 | Game | Six functions, 1,520 bytes. Commands 0x45, 0x49, 0x4A and 0x4B emit the insert and remove notifications. A separate state machine checks the duel query and emits 43. |
| Overlay 3 | 0x021BFF88–0x021C01D0, 0x021C14C0–0x021C1520, 0x021C15B8–0x021C1794, 0x021CF834–0x021CF898 | Game | Queue the effect display and process commands 0x29, 0x2D and 0x10–0x12. The handler at 0x021BFF88 sends notifications 71 and 34. |
| Overlay 3 | 0x0219F020–0x0219F03C, 0x0219F190–0x0219F2BC, 0x021BE044–0x021BE0B4, 0x021C479C–0x021C4814, 0x021D2584–0x021D2598 | Game | [Queue command 53](../src/ov003/duel_slot_effect.c) with or without a protection check and process it for slot 11. The [handler](shift.md#double-the-pyramid-energy-bonus), free-node scan and [two registration paths](../src/ov003/duel_effect_register.c) link from C in 440 bytes. |
| Overlay 3 | 0x0224C46C–0x0224C4F4, 0x0224CD6C–0x0224D440, 0x02256C9C–0x02256CA0 | Game | [Phase availability](shift.md#phase-selection-and-playback) reads the duel state and tests the [slot 11 effect list](formats/cards.md#internal-ids). The phase 3 branch calls 0x02256C9C before enabling slot 5. |
| Overlay 3 | 0x0216D23C–0x0216D24C, 0x0217A078–0x0217A0F4, 0x0217A664–0x0217A6F8, 0x02195254–0x02195598 | Game | Releasing a phase button calls the selector at 0x0217A664. It checks the lesson stage in mode 9 and resets the controls and field timers on acceptance. |
| Overlay 3 | 0x0214C040–0x0214C1C8, 0x0219E59C–0x0219E964 | Game | The [duel action writer and reader](shift.md#phase-selection-and-playback) share a cursor and count. Replaying action 7 for the recorded player submits the same phase request. |
| Overlay 3 | 0x0214C71C–0x0214C91C | Game | The [mode 5 handler](#mode-5-target-cards) counts matching card names and checks card race and attribute. |
| Overlay 3 | 0x02194F38–0x02195228 | Game | The [lesson loader](formats/tutorial.md#evidence-from-overlay-3), the alternative puzzle loader using `puzzle/null.ydq` and the update routine share state at 0x022985F4. The calls at 0x02145460, 0x02145524 and 0x021460A4 identify their respective stages. |
| Overlay 3 | 0x0214C1C8–0x0214C1D4, 0x021958EC–0x021959D4, 0x0219D320–0x0219D520, 0x021C3C3C–0x021C4154 | Game | The [duel frame](shift.md#tutorial-frames-and-first-dialogue) calls the lesson state handler through 0x0214C1D0. The duel update dispatches queued field commands and calls turn handlers through the tables at 0x0226D2B0 and 0x0226D2BC. |
| Overlay 3 | 0x0219D06C–0x0219D230, 0x0219DAA4–0x0219DB04, 0x0224B970–0x0224B9C8 | Game | Before accepting [phase input](shift.md#phase-command-dispatch), the duel checks both players for end conditions. The query handler enables local input or reads the recorded action for the selected side. |
| Overlay 3 | 0x022564EC–0x02256CA0, 0x0226B93C–0x0226B950, 0x02253834–0x02253864, 0x0224E12C–0x0224E200, 0x021C115C–0x021C1228 | Game | [Turn start](dsd_fixes.md#overlay-3-turn-start) clears a work area for controller 1, checks slot 11 and reads replay actions. The adjacent function checks CID 0x14FF and the player's hand count. The later [turn handlers](shift.md#phase-command-dispatch) issue commands 13 and 15. Six wrappers share the phase setter. The entries at 0x022564EC, 0x0224E12C and 0x021C115C have inferred sizes. The [main phase controller](dsd_fixes.md#overlay-3-main-phase-controller) at 0x0225694C spans 0x350 bytes. |
| Overlay 3 | 0x02195BC0–0x02196510 | Game | [Lesson interpreter](formats/tutorial.md#opening-commands), eight-byte cursor, command handlers, dialogue reader and readiness checks. The message path selects a language and reads from `tutorial.pac`. |
| Overlay 3 | 0x02195B6C–0x02195BC0, 0x0219AAC4–0x0219AAF0, 0x02239EF0–0x0223A1C4 | Game | The [field check prompt](shift.md#field-check-prompt) connects the lesson answer gate, notification 54 and the empty-field response handler. These three functions cover 852 bytes. |
| Overlay 3 | 0x0223A1C4–0x0223A2A8 | Game | The call at 0x021D6D82 selects [which player responds](shift.md#response-order-after-the-banner) and waits for each answer. This function covers 228 bytes. |
| Overlay 3 | 0x0216C000–0x0216CE30, 0x021792F0–0x0217930C, 0x0217A55C–0x0217A5D8 | Game | The [field inspection replay](shift.md#leaving-field-inspection) follows B from the field input handler through the selection check and the action 6 call. These three functions cover 3,784 bytes. |
| Overlay 3 | 0x02142444–0x02142578 | Game | Two ARM functions, 308 bytes. [Duel track selection](#duel-track-selection) reads both players' LP, the previous track and the guard changed by command 9. |
| Overlay 3 | 0x0214C944–0x0214CC44, 0x0219EA68–0x0219EFCC, 0x0219F004–0x0219F020, 0x021C3C1C–0x021C3C3C | Game | Thirteen functions, 2,208 code bytes. [Linked duel notices](shift.md#linked-duel-notices) use the overlay session slots, the message class table at 0x0226D340 and the pending command at 0x02298E94. The class 3 selector at 0x0214CB6C reads the duel side and can call 0x021A87AC before looking up the slot. The tested notices use classes 1 and 2. |
| Overlay 3 | 0x0219B020–0x0219B34C, 0x0219CEE0–0x0219CF38, 0x0219EFCC–0x0219F004 | Game | Ten Thumb functions, 950 code bytes. [Duel setup and clock expiry](shift.md#overall-duel-clock-expiry) enqueue opening commands, set the turn and gate the first timeout request. Six bytes of Thumb alignment are excluded. |
| Overlay 3 | 0x0219C964–0x0219C99C, 0x0219D230–0x0219D320, 0x021A1F9C–0x021A1FAC, 0x021A7B7C–0x021A7BC4, 0x021A804C–0x021A82B0, 0x021C0E08–0x021C102C, 0x021C18B4–0x021C192C | Game | Nine Thumb functions, 1,660 code bytes excluding four bytes of alignment. The [opening replay](shift.md#opening-draw-and-clock-request) covers random draws, deck setup, swaps, shuffling, the result stage and commands 5 and 9. The four-byte return at 0x0219D31C is identified statically by its caller at 0x0219D470 when setup +8 equals 3. |
| Overlay 3 | 0x0219AF50–0x0219B020, 0x0219B39C–0x0219B3F0, 0x0219B47C–0x0219B4D0, 0x0219B550–0x0219C430, 0x021C3BC8–0x021C3C1C | Game | [Field setup](formats/ydq.md#verification-and-limits) clears duel buffers, initializes both sides, sets the phase, reads YDQ records and appends four halfwords per queued command. |
| Overlay 3 | 0x021584C8–0x02159398, 0x0215FBAC–0x0215FBC0 | Game | The window position and touch handlers translate pixel coordinates to button hits. The input checks read duel state, including the flag at 0x022956C4 + 0xCE8. The [lesson dialogue handler](shift.md#tutorial-frames-and-first-dialogue) queries 0x02158904 with the window at 0x022952E4. Three window types override the status word. |
| Overlay 3 | 0x02152F2C–0x0215309C, 0x02153260–0x02153390, 0x02153420–0x021536A8 | Game | Duel button setup, hit testing, dimensions, center and position. The [tutorial replay](shift.md#tutorial-frames-and-first-dialogue) checks drawing and erasing OK on BG3 and the right arrow on BG2. The cursor path uses the button center at 0x021532FC. Repositioning is classified by inspection. |
| Overlay 3 | 0x02153AE8–0x02153E70, 0x0215D098–0x0215DA58 | Game | The [dialogue sprite replay](shift.md#tutorial-dialogue-sprites) follows the type 0x23 window through the cursor graphic load, the page and touch checks and [transfer to emulated OAM](shift.md#tutorial-oam-transfers). Other window types have separate paths. |
| Overlay 3 | 0x02153E70–0x021552B0, 0x02155CE0–0x02156074 | Game | Window construction and border layout. The first dialogue uses type 0x23 and loads the OK and right-arrow graphics. Other window types have separate branches. |
| Overlay 3 | 0x02156B90–0x02157994 | Game | Duel window text layout. The type 0x23 path copies the message, sets the button row from the rendered height and saves a [continuation pointer](shift.md#tutorial-frames-and-first-dialogue) for another page. |
| Overlay 3 | 0x02157994–0x02157B38 | Game | The duel window redraws text from the first unread byte at +0x88. For tutorial message 20 the new page reaches the terminator and clears that pointer. |
| Overlay 3 | 0x02159398–0x02159E2C, 0x0215309C–0x02153260, 0x0215DA58–0x0215EB64 | Game | Window input, choice activation and drawing. The [tutorial test](shift.md#tutorial-frames-and-first-dialogue) follows A through the first slot of type 0x23 and checks the blend coefficients during opening and closing. |
| Overlay 3 | 0x02159E2C–0x02159F1C | Game | [Profile adjustments](#overlay-3-profile-adjustments) from the EvalPlayer member of `bin.pac`. |
| Overlay 3 | 0x02159F1C–0x0215C0C4, 0x02153390–0x02153420, 0x02153A6C–0x02153AE8, 0x021467F0–0x021468C4 | Game | The duel window dispatcher updates active slots, requests a close and restores BG3. The [tutorial replay](shift.md#tutorial-frames-and-first-dialogue) exercises type 0x23 and the [response replay](shift.md#field-check-prompt) checks dismissal of type 3. |
| Overlay 3 | 0x02189DA8–0x0218A8C0 | Game | [Character offsets](formats/opponents.md) for both sides of the duel. The two calls to the participant mapper at 0x0218A578 and 0x0218A7F0 index the same member. |
| Overlay 3 | 0x0218B95C–0x0218BD34, 0x0218BF24–0x0218C038, 0x0218C38C–0x0218C448 | Game | [Battle effects](formats/battle_effect.md) resolve the field CID, read one byte and select a graphics group. The loader finds a free slot and formats six asset paths using the stored code. |
| Overlay 3 | 0x0218C384–0x0218C38C, 0x0218C448–0x0218C580 | Game | The [battle monster selector](formats/monbattle_index.md#graphics-selection) calls a constant-zero helper, probes side-specific and standalone paths, and formats the fallback name. |
| Overlay 3 | 0x021B2538–0x021B2684, 0x021D25E4–0x021D2624, 0x021D2738–0x021D2768, 0x02247ECC–0x02247F40 | Game | Six functions and 560 bytes link from C. [Hand visibility](../src/ov003/duel_hand_visibility.c) covers individual cards and continuous effects. The [update](../src/ov003/duel_hand_visibility_update.c) queues [visibility changes](../src/ov003/duel_hand_visibility_queue.c) and [hand shuffles](../src/ov003/duel_hand_shuffle.c). |
| Overlay 3 | 0x021B2424–0x021B2538, 0x021B945C–0x021B9514, 0x0224BBCC–0x0224BC10, 0x02256F24–0x02256F7C | Game | [Hand searches](#hand-searches-and-ai-candidates), hand card check and three phase and action checks. |
| Overlay 3 | 0x02269614–0x022696DC, 0x0226A444–0x0226A4F4, 0x0226AA04–0x0226ABA4 | Game | Submit an action, check phase and flags, handle computer decisions and placement. |
| Overlay 5 | 0x0230F2FC–0x0230F320 | Game | [Catapult Turtle checks](#ai-fusion-checks), three linked wrappers. |
| Overlay 5 | 0x023681DC–0x023683B0 | Game | [Effect target search](shift.md#require-more-candidates-for-reinforcement) in one linked Thumb function of 468 bytes. |
| Overlay 5 | 0x02374AE8–0x02374BD2 | Game | [Open column search and Alien Infiltrator's move proposal](shift.md#extend-alien-infiltrators-movement). Three functions in 234 bytes with six relocations. |
| Overlay 5 | 0x023683E8–0x02368614 | Game | [Effect check step and loop](#ai-effect-modes) in two linked Thumb functions of 556 bytes. |
| Overlay 5 | 0x02310888–0x02310918 | Game | [Target counts](#ai-target-counts) and [effect modes](#ai-effect-modes) in four linked Thumb functions. |
| Overlay 5 | 0x0230C068–0x0230C224 | Game | [Summon simulations](shift.md#change-the-hand-simulation-flags). Four functions, 444 bytes. Run a private simulation or advance a hand or field plan by one step. |
| Overlay 5 | 0x0230C764–0x0230C8D4 | Game | [Gemini summon search](shift.md#skip-a-second-gemini-summon). One function, 368 bytes. A pending simulation resumes in the same monster zone. |
| Overlay 5 | 0x0230C8D4–0x0230CAB0 | Game | [Hand summon actions](shift.md#lower-the-level-check-for-hand-action-2). Two functions, 476 bytes. Check levels and tributes, compare simulated variants and restore previous results on failure. |
| Overlay 5 | 0x0230E448–0x0230EA28 | Game | [Hand summon search](shift.md#exclude-one-hand-summon). Three functions, 1,504 bytes. The stepped search and [single-card preview](shift.md#restrict-a-single-card-summon-preview) share the same simulation. |
| Overlay 5 | 0x0230EA28–0x0230EB00 | Game | [Immediate summon search](shift.md#skip-field-simulations-in-immediate-searches). Two functions, 216 bytes. The automatic wrapper passes 0xFFFF. The search restores 0x56C bytes of work and a separate context word. |
| Overlay 5 | 0x0230EB00–0x0230EC04 | Game | [Summon search by turn update](shift.md#limit-the-turn-search-to-the-hand). One function, 260 bytes. The field step runs before the hand step. |
| Overlay 5 | 0x02307A2C–0x02307A60, 0x0230898C–0x02308E18, 0x02349FCC–0x0234A0A0, 0x0235A6A8–0x0235A704 | Game | Four [AI call targets](dsd_fixes.md#hand-summon-search-growth) in the original objects. |
| Overlay 5 | 0x02308478–0x023087D0 | Game | [Summon plan selection](shift.md#ignore-a-value-gain-in-the-summon-search). One function, 856 bytes. |
| Overlay 5 | 0x0230AC70–0x0230AD10 | Game | Four [candidate list functions](shift.md#try-pyramid-energy-first-in-battle-simulations) link in 160 bytes. They clear, add, read and test IDs in a 16-entry array at offset 0x262C0 in [the AI workspace](../include/ov005/duel_ai_field_score.h). |
| Overlay 5 | 0x02316978–0x023169B4, 0x0234719C–0x02347230 | Game | [Gain comparison](../src/ov005/duel_ai_speed_gain.c) and [AI Speed Spell requirements](shift.md#keep-one-speed-counter-in-reserve-for-the-ai), two functions linked in 208 bytes. The [six calls](dsd_fixes.md#ai-speed-counter-checks) include two projections of a counter gain. |
| Overlay 5 | 0x023139D0–0x02313C98 | Game | [Fusion checks](#ai-fusion-checks) with three linked callbacks and helpers. The inner evaluator still uses the original object. |
| Overlay 5 | 0x0235AAE4–0x0235AB04, 0x023909A4–0x02390A70 | Game | [AI attribute votes](#ai-attribute-votes), two linked functions in 236 bytes. |
| Overlay 5 | 0x023512D4–0x02351450, 0x02352638–0x023526C4 | Game | [AI attack targets](#ai-battle-predictions). The target mask and both cache readers link from C, 520 bytes. |
| Overlay 5 | 0x022DCB00–0x022DCED0 | Game | [Hand summon options](shift.md#choose-the-last-copy-in-hand). Five functions, 972 code bytes and four alignment bytes. Mode adjustment, reset, duplicate selection, [alternate option pruning](shift.md#break-a-tie-between-alternate-summons) and the one-pass caller. |
| Overlay 5 | 0x022CC6B4–0x022CC790 | Game | Three [battle cache helpers](../src/ov005/duel_ai_battle_cache.c) link 218 bytes and two alignment bytes from C. [Adjust the status filter](shift.md#adjust-the-battle-status-filter). |
| Overlay 5 | 0x022C5900–0x022C5ABC | Game | [Hidden field estimates and CID readers](../src/ov005/duel_ai_field_cid.c), five functions and 440 bytes linked from C, plus four bytes of alignment. |
| Overlay 5 | 0x022C5ABC–0x022C5BB8 | Game | [Field simulation writes and cache invalidation](../src/ov005/duel_ai_field_changes.c), four functions and 252 bytes linked from C. |
| Overlay 5 | 0x022C5BB8–0x022C5C00 | Game | [Field card visibility](../src/ov005/duel_ai_field_visibility.c), one function and 72 bytes linked from C. |
| Overlay 5 | 0x022DC804–0x022DCA00, 0x022E0050–0x022E0080, 0x022F0524–0x022F05C0, 0x022F1BB8–0x022F2248, 0x022F28D0–0x022F2948, 0x022F3430–0x022F3B94, 0x02307A60–0x02307A88 | Game | [AI battle predictions](#ai-battle-predictions). Eighteen result helpers, status filter, battle preview, two tie checks, the result comparator, two attack search functions, attacker ordering and adjustment, the plan step and update, and attacker selection link from C, 4,424 bytes plus 20 alignment bytes. |
| Overlay 5 | 0x02351484–0x02351508 | Game | [AI revival preview](#ai-revival-preview). Two functions in 132 bytes including alignment. |
| Overlay 5 | 0x023830F4–0x023832B4 | Game | [Field score refresh](../src/ov005/duel_ai_field_refresh.c). One function in 448 bytes. |
| Overlay 5 | 0x02328CF0–0x02328D58, 0x0232A310–0x0232A32C | Game | [Double Summon and Chain Summoning](shift.md#raise-the-extra-summon-threshold). Two functions, 132 bytes. The rules share a signed threshold and an immediate search. |
| Overlay 5 | 0x02355F60–0x02355F74 | Game | [Summon action selection](shift.md#preview-a-second-normal-summon), 20 bytes. A filter selects the base action mask for a simulation. |
| Overlay 5 | 0x02357E88–0x02358008 | Game | [Hidden battle stats and percentage adjustment](../src/ov005/duel_ai_hidden_stats.c), six functions and 384 bytes linked from C. |
| Overlay 5 | 0x0232AF40–0x0232AFD0, 0x02358008–0x02358040 | Game | [Prime Material rule and candidate masks](#ai-field-scores). Two functions in 200 bytes. |
| Overlay 5 | 0x0235125C–0x02351294 | Game | [Field score difference](../src/ov005/duel_ai_field_delta.c). One function in 56 bytes. |
| Overlay 5 | 0x02350CC8–0x02350E56 | Game | [AI effect comparison](testing.md#ai-summon-comparison). One function, 398 bytes plus two alignment bytes. |
| Overlay 5 | 0x023511FC–0x0235125C | Game | [AI field scores](#ai-field-scores). Two signed readers in 96 bytes. |
| Overlay 5 | 0x0232D878–0x0232D8FA | Game | [Gozen Match and Battle of the Elements](../src/ov005/duel_ai_gozen.c) count distinct attributes on one side. |
| Overlay 5 | 0x02321F84–0x02321FA8 | Game | [Archfiend's Oath](../src/ov005/duel_ai_oath.c), 36 bytes. Main rule 765 checks the physical side's remaining deck size. |
| Overlay 5 | 0x02320B38–0x02320BBA | Game | [Rivalry of Warlords](../src/ov005/duel_ai_rivalry.c) combines field type masks. |
| Overlay 5 | 0x022DADC8–0x022DAE08, 0x023464C0–0x02346638, 0x023466C8–0x02346B8C | Game | Hand size check, candidate preparation and evaluation, [two linked helpers](#hand-searches-and-ai-candidates) and their rule loop. |
| Overlay 5 | 0x0235AB04–0x0235AF78 | Game | [Field and graveyard type votes](shift.md#change-a-dragon-vote), two functions and 1,140 bytes linked from C. The Dragon list at 0x02397630 adds 48 bytes of data. |
| Overlay 5 | 0x0235AF78–0x0235AFC0 | Game | One Thumb function in a binary object. |
| Overlay 5 | 0x02390604–0x023907B0 | Game | [AI monster type selection](shift.md#break-a-dna-surgery-tie), two functions and 428 bytes linked from C. |
| Overlay 5 | 0x023901C0–0x02390530 | Game | [Preliminary effect options](shift.md#prefer-the-second-pyramid-energy-option), one function and 880 bytes linked from C. |
| Overlay 5 | 0x02390178–0x023901C0, 0x02390530–0x02390604 | Game | [Effect option selection and storage](shift.md#choose-a-fallback-effect-option), three functions and 284 bytes linked from C. |
| Overlay 5 | 0x02388380–0x02388398 | Game | [Ominous Fortunetelling declaration](shift.md#use-individual-reveal-marks-for-ominous-fortunetelling), one function and 24 bytes linked from C. |
| Overlay 5 | 0x023914B8–0x02391590 | Game | [Hand type declarations](shift.md#guess-hidden-hand-types-without-reading-cards), one function and 216 bytes linked from C. |
| Overlay 5 | 0x022DA6EC–0x022DA7EC, 0x022DBF2C–0x022DBF40, 0x02347DD4–0x02347E18, 0x023481BC–0x023481D4, 0x0235A9D8–0x0235AA3C, 0x023629E8–0x02362A5C | Game | [Priority target selection](#priority-target-selection), 13 functions with 578 code bytes and six alignment bytes. |
| Overlay 5 | 0x0235C2DC–0x0235C390, 0x0235DDD4–0x0235DFB0, 0x023628E0–0x023629E8 | Game | [AI target scoring and fallback](#ai-target-scoring-and-fallback), 11 functions with 908 code bytes and 12 alignment bytes. |
| Overlay 5 | 0x02367A0C–0x02367C00 | Game | [Single-target AI selection](#single-target-ai-selection), its pending search and the [multi-target loop](#multiple-targets), three functions and 500 bytes. |
| Overlay 5 | 0x02335830–0x02335A84, 0x02346CA0–0x02346FA8, 0x023804D0–0x0238059C | Game | [Rule lookup and callback dispatch](#ai-rule-lists), scanning and candidate stack operations. |
| Overlay 6 | 0x0215D738–0x0215D7B8, 0x0215E0C0–0x0215E13C, 0x0215EE28–0x0215F46C, 0x0215F85C–0x0215FA7C | Game | Twelve ARM functions link from C, 2,400 bytes. [Confirmation](arm9_main.md#limit-a-single-peer-card-offer-to-two-copies) filters card offers. [Peer list events](arm9_main.md#change-the-peer-list-event-sound) handle taps and request sounds. [Peer list updates](arm9_main.md#shorten-the-peer-list-timeout) manage 32 nodes, preserve active order and recycle expired entries using the two reset functions in main. |
| Overlay 6 | 0x0215CFE0–0x0215D07C | Game | [Local peer setup](../src/ov006/peer_setup.c) links 156 ARM bytes. The callback referenced by 0x021D0D90 prepares slot 0 or 1, copies its deck and advances to the next step. See [peer profiles](formats/save.md#protect-the-owner-of-a-peer-code). |
| Overlay 6 | 0x02158F6C–0x0215935C | Game | [Paired deck messages](formats/save.md#clear-unused-cards-on-peer-import) link 1,008 ARM bytes from [peer_deck.c](../src/ov006/peer_deck.c). The reader and writer handle both named decks and the trailer. |
| Overlay 6 | 0x02155BB8–0x02155FC4 | Game | [Peer profile updates](formats/save.md#save-peer-name-changes-on-close), [import](formats/save.md#reject-conflicting-peer-imports) and [profile commit](formats/save.md#require-more-space-for-a-new-peer) link 692 ARM bytes from [peer_import.c](../src/ov006/peer_import.c). [Type 3 saves](formats/save.md#leave-space-after-saving-peer-records) and table management add 344 bytes from [peer_records.c](../src/ov006/peer_records.c). Both calls at 0x0215DE60 and 0x021640D4 pass separate duelist and deck pointers. |
| Overlay 6 | 0x02156FB4–0x02157138 | Game | [Outgoing profile options](arm9_main.md#clear-outgoing-profile-options) link 388 ARM bytes from [peer_profile.c](../src/ov006/peer_profile.c). The two send paths share the same 48-byte payload. |
| Overlay 6 | 0x02156B88–0x02156E90, 0x02159C70–0x02159C9C, 0x02159CC4–0x02159CE4, 0x02164D18–0x02164FD4 | Game | [Duelist export](#duelist-transfers), record and deck tables and slot indices. |
| Overlay 6 | 0x0216C220–0x0216C358, 0x0216DDC8–0x0216DE90 | Game | [Download cursors](../src/ov006/download_cursor.c) and the [file list update](../src/ov006/download_files.c) link six functions covering 512 ARM bytes. The [order check](formats/save.md#list-one-opponent-first) follows the selected record to the provider. |
| Overlay 6 | 0x0216EB60–0x0216EDD8 | Game | [Download dialogs](../src/ov006/download_dialog.c) link five functions covering 632 ARM bytes. The [confirmation check](formats/save.md#protect-a-saved-opponent) follows a supplied response through save reload. |
| Overlay 6 | 0x0216FF5C–0x0216FFD8 | Game | [Download row status](formats/save.md#reset-one-downloads-counters) links 124 ARM bytes from [download_list.c](../src/ov006/download_list.c). It queues a refresh for a visible pending row. |
| Overlay 6 | 0x02171E1C–0x02171F84 | Game | [Download queue](../src/ov006/download_queue.c) links 360 ARM bytes for two command producers and the row clear. The [drawing check](formats/save.md#show-a-temporary-download-alias) also runs the original consumer. |
| Overlay 6 | 0x021726E8–0x021727DC | Game | [Download pages](../src/ov006/download_page.c) link 244 ARM bytes. The [last page check](formats/save.md#reapply-an-alias-on-redraw) compares scrolling and page expansion. |
| Overlay 6 | 0x02192024–0x021923E8 | Game | One ARM function links from C, 964 bytes. [Dialog input](arm9_main.md#shorten-two-choice-confirmations), choice, flash and slide timing. |
| Overlay 6 | 0x0218FC70–0x0218FC90, 0x02191F94–0x02192024, 0x021923E8–0x021924D0, 0x02192694–0x021926B4 | Game | Six ARM functions link from C, 440 bytes. [Reward confirmation](arm9_main.md#shorten-the-reward-confirmation-flash), dialog display and dismissal, buttons and scroll. |
| Overlay 6 | 0x0218DFDC–0x0218E01C, 0x0218E29C–0x0218E2F8, 0x0218E460–0x0218E4F0, 0x0218F604–0x0218F690 | Game | Four ARM functions link from C, 440 bytes. The [peer reward scene](arm9_main.md#shorten-the-peer-reward-wait) handles page input, selects the view update and controls closing. |
| Overlay 6 | 0x021574E4–0x02157FA8, 0x0215A350–0x0215ADFC, 0x021883C4–0x0218861C | Game | [Paired and profile deck checks](shift.md#deck-checks-in-overlay-6) call the list validator from three ARM functions. |
| Overlay 7 | 0x0214E8A0–0x0214EA38, 0x0214EAB8–0x0214EF50, 0x021538D4–0x02153C38, 0x0215402C–0x0215418C, 0x021545C4–0x021546A8, 0x02154D44–0x02155288 | Game | [Duel menu update, messages, player ordering and trophy values](#link-duel-messages). Fifteen functions link from C, including the [choice dialog](arm9_main.md#shorten-the-choice-confirmation). The menu update remains in an original object. |
| Overlay 7 | 0x02156B88–0x02157000, 0x02158B90–0x02159684, 0x0215CB28–0x0215CB74 | Game | [Download selection](formats/save.md#how-a-list-selection-becomes-a-request). The 76-byte index helper links from C. The [opponent and partner lists](formats/save.md#hide-marked-opponents) and the confirmation caller remain in original objects. |
| Overlay 7 | 0x0215AD24–0x0215AF8C | Game | Page scrolling and [duelist import](#duelist-transfers) with an optional named deck. Both functions link from C. |
| Overlay 8 | 0x02151944–0x02151A60, 0x021541F0–0x02154690, 0x02154E44–0x02155118, 0x02155C9C–0x02155F08, 0x0215693C–0x02156CB4, 0x0215DD60–0x0215DDAC | Game | [Related cards](formats/cards.md#prioritize-owned-links-in-deck-construction), [row builders](formats/cards.md#hide-spent-cards-in-all-cards), [per-card criteria](formats/cards.md#separate-speed-spells-from-other-spells), [row filtering and copying](formats/cards.md#show-only-missing-cards-in-a-booster), [visible row sorting](formats/cards.md#show-missing-cards-first-in-a-booster), [Card List settings, sort mask and CID comparisons](formats/cards.md#break-frame-ties-by-cid) and [touch controls](formats/cards.md#tap-the-title-to-clear-filters) link from C. The full row and booster comparators remain in original objects. |
| Overlay 8 | 0x021615D0–0x021615FC | Game | [Trade reward generator](formats/rpg_ws.md#exclude-an-extra-trade-reward). The 44-byte function and 296 bytes of excluded CIDs link from C. |
| Overlay 10 | 0x0214DA10–0x0214DB10 | Game | [Purchase writeback](../src/ov010/shop_purchase.c) links 256 bytes from C. [Save counters by pack ID](formats/save.md#save-booster-counters-by-pack-id) when hidden packs move the visible rows. |
| Overlay 10 | 0x0214DD6C–0x0214DE78 | Game | [ShopList_DrawDP](../src/ov010/shop_dp.c) links 268 bytes from C. Move the [price label](formats/save.md#move-the-shop-price-label) or [large cart totals](formats/save.md#move-large-cart-totals) independently of the balance. |
| Overlay 10 | 0x0214E488–0x0214E634 | Game | Five [shop functions](../src/ov010/shop_list.c) link 428 bytes from C. [Change a booster price](formats/save.md#change-the-price-of-rise-of-destiny) and check the cart. |
| Overlay 10 | 0x021557F8–0x02155DD8 | Game | Five [booster draw functions](../src/ov010/shop_draw.c) link 1,504 bytes from C. [Choose the fifth card rarity](formats/save.md#choose-the-fifth-card-rarity-in-rise-of-destiny). |
| Overlay 10 | 0x02157B5C–0x02157C4C | Game | Three [draw cursor functions](../src/ov010/shop_draw_cursor.c) link 240 bytes from C. The [ARM check](../tools/check_shop_draw.py) covers 54 positions and checks untouched cursor fields. |
| Overlay 10 | 0x02157DC0–0x02157E04 | Game | The [structure deck loader](../src/ov010/shop_structure_deck.c) links 68 bytes of code and a 16-byte path format from C. [Change the deck price](formats/save.md#change-the-price-of-dragons-roar). |
| Overlay 11 | 0x02141708–0x02141850 | Game | [Opening and closing the purchase dialog](../src/ov011/password_dialog.c) link 328 bytes. [Reserve DP](formats/cards.md#reserve-dp-after-a-password-purchase) before offering the card. The following update routine still runs from the original object. |
| Overlay 11 | 0x02141D10–0x021425F0 | Game | [Password messages, buttons, cursor and palette](../src/ov011/password_message.c) link 2,272 bytes. The [palette animation](formats/cards.md#recolor-the-password-selection-frame) uses four bytes of indices at 0x02145564. [Move the selection frame](formats/cards.md#move-the-password-selection-frame) independently of the touch targets. Three graphics paths at 0x02145620 add 84 bytes of data. The refusal prints the [required balance](formats/cards.md#reserve-dp-after-a-password-purchase). |
| Overlay 11 | 0x02143D74–0x02144530 | Game | [Keypad and purchase decision](../src/ov011/password_keypad.c) link seven functions (1,980 bytes). [Change the copy limit](formats/cards.md#lower-the-password-copy-limit) before opening the offer. |
| Overlay 11 | 0x02144530–0x02144608 | Game | [Password access and price lookup](../src/ov011/password_access.c) link 216 bytes from C. [Require prior acquisition](formats/cards.md#require-prior-acquisition-for-passwords) even with a Card List unlocked. |
| Overlay 11 | 0x02144608–0x021446F8 | Game | [Touch and release tests](../src/ov011/password_touch.c) link 240 bytes. The 15 rectangles at 0x021457B0 add 180 bytes of data. |
| Overlay 13 | 0x0214EA58–0x0214EB28, 0x02151688–0x02151798 | Game | Gender selection and four preview routines read [duelist colors](#duelist-colors) for the profile and overlay 1. |
| Overlay 16 | 0x02151B00–0x02151B20 | Game | The [transition entry point](../src/ov016/transition.c) passes game-specific overlay IDs and an overlay 31 callback to main. |
| Overlay 18 | 0x0214CD94–0x0214E1F4, 0x0214EE78–0x0214F03C, 0x021514DC–0x021515EC, 0x0215173C–0x02151EA0 | Game | [Main menu](shift.md#main-menu-initialization) work list, dispatcher, stages, fade controls and graphics setup. Four [notice queue functions](../src/ov018/menu_notices.c) at 0x0214EE78–0x0214F03C link 452 ARM bytes, including the save callbacks. |
| Overlay 18 | 0x021550A4–0x02155774 | Game | Four [submenu functions](shift.md#main-menu-submenus) build the list, load row graphics, filter actions by profile and prepare option text. The linked handler at 0x02154D40 calls the builder when the selected page has a child table. |
| Overlay 18 | 0x02153E44–0x02154F04, 0x02155DB8–0x02155E38, 0x02156730–0x021572CC | Game | [Menu input and exits](shift.md#main-menu-input-and-exits), option checks, cursor position, dialog setup and update. Four functions at 0x02156880–0x021572CC including [text and frame layout](shift.md#move-the-main-menu-save-text) and the 52-byte [main menu dialog](formats/save.md#change-only-the-main-menu-limit) state link from C. The helper at 0x0215482C checks a local table or calls `Save_ReadDownload` for actions 0x2003 and 0x2004. |
| Overlay 18 | 0x021575BC–0x02157838 | Game | Two [palette functions](../src/ov018/menu_palette.c) and four bytes of button indices link from C. The dialog update animates two OBJ colors. Its VBlank callback drives the [save background](shift.md#dim-the-main-menu-save-pulse) separately. |
| Overlay 18 | 0x0215B4CC–0x0215B818 | Game | Five [menu checks](../src/ov018/menu_unlocks.c) link 844 ARM bytes. They register packs, set profile bits from story variables, [unlock Card Lists](formats/save.md#change-when-a-booster-gets-a-card-list) and check duel flags and results. The last two test singles 113–172 and 213–232 and pairs 0–29. |
| Overlay 18 | 0x02158EB8–0x02159F48 | Game | Eight [tutorial selector functions](shift.md#tutorial-selection) initialize and close the list, draw the visible rows, handle input, choose labels and test the profile unlock bit. |
| Overlay 21 | 0x02158C5C–0x0215962C, 0x0215BD74–0x0215C670 | Game | Two callers of the [portrait tile loaders](#portrait-tiles-and-npc-ids), two [LP bar palette loaders](#duelist-colors) and the function that calls the first portrait loader at 0x0215C1F0 before [mirroring](#portrait-orientation). |
| Overlay 25 | 0x0214CFEC–0x0214D1B4, 0x0214DF18–0x0214E1D0 | Game | [Download list and profile selection](formats/save.md#hide-marked-opponents). Both functions exclude marked records when converting between visible rows and save IDs. |
| Overlay 28 | 0x0214C8BC–0x0214CA5C | Game | Five functions, 416 bytes. Bind the shared heap, count allocations and releases and select the [packed or direct file path](formats/rpg_mes.md#loading-both-members). |
| Overlay 28 | 0x0214F9C0–0x0214FA80, 0x0214FCAC–0x0214FEC0, 0x021500F8–0x021501DC | Game | Seven functions, 952 bytes. The [map replay](formats/rpg_ws.md#map-loading-for-command-0x80) constructs four pools, registers the callback and requests an object with a model and optional animation. |
| Overlay 28 | 0x021502E4–0x021504E0, 0x021504F4–0x021505A0, 0x0215086C–0x02150988, 0x021517F0–0x0215185C | Game | Twelve functions, 1,072 bytes. Load model and animation files, locate the first MDL0 entry, attach both records to the object, count references and release the last user. |
| Overlay 28 | 0x0215161C–0x02151664 | Game | Two functions, 72 bytes [linked from C](../src/ov028/story_model.c). The [rotation adapters](formats/rpg_ws.md#map-layer-commands) look up the sine and cosine of a map angle and pass the matrix at object +0x30 to the SDK. |
| Overlay 28 | 0x02152698–0x02152750, 0x02152A1C–0x02154140 | Game | Four functions, 6,108 bytes. The [card draw and prize lists](formats/race.md#change-race-pickup-cards) link from C. The [part ID reader](../src/ov028/duel_runner.c) links from C. The original equipment calculation reads [frames and side parts](formats/race.md#change-life-by-equipment) and [engines and controllers](formats/race.md#change-launch-acceleration) from C tables. The frame flag reader returns byte +0x4C for the model selection callers. |
| Overlay 28 | 0x02159840–0x02159C40 | Game | The 16 [slot 6 records](../src/ov028/chips.c) link from C. The equipment calculation selects [Quick Chip factors](formats/race.md#change-quick-chip-i) at 0x021536FC. |
| Overlay 29 | 0x02161D80–0x021629A8, 0x02165ED0–0x021660A4, 0x021772DC–0x02177708 | Game | Three functions, 4,648 bytes. The [impact replay](formats/race.md#change-protection-after-an-obstacle-hit) runs the driver initializer, the object dispatcher and the timer block in the driver update. The update loops over drivers from the race context and controls the model display byte at +0x5B. The [driver initializer](../src/ov029/race_driver.c) links from C. The other two still use original objects. |
| Overlay 29 | 0x021660A4–0x0216618C, 0x02166F44–0x021670CC, 0x0216A2B4–0x0216A43C | Game | Three functions, 1,016 bytes. Opponent initialization and [both gauge windows](../src/ov029/race_gauge.c) link from C. The original lineup loader writes four driver records before the equipment update in [course 1 setup](formats/race.md#change-starting-life-on-course-1). |
| Overlay 29 | 0x02168B78–0x02168D34 | Game | Five [sound routines](../src/ov029/race_cues.c) link 444 bytes of code and a separate 16-byte table from C. [Swap two rider cues](formats/race.md#swap-two-rider-cues) and trace their use in the pitch branch. |
| Overlay 29 | 0x0217682C–0x0217690C | Game | Two handlers, 224 bytes. Type 9 loads the [Turbo Jet timer](formats/race.md#change-turbo-jet-duration) and type 10 returns immediately. |
| Overlay 29 | 0x0217AB9C–0x0217ABF0 | Game | Three [steering tables](../src/ov029/steering_factors.c) link 84 bytes from C. [Change steering by course](formats/race.md#change-steering-by-course) without changing the frame. |
| Overlay 29 | 0x0217327C–0x02173308, 0x0217AC30–0x0217AC80 | Game | [Player and opponent input](../src/ov029/race_input.c) and [speed factors](../src/ov029/speed_factors.c) link from C. Three functions in 140 bytes and 80 bytes of data. |
| Overlay 29 | 0x0217772C–0x0217775C, 0x021778F0–0x02177908 | Game | The [entry costs](../src/ov029/contact_entry.c) and [repeat costs and intervals](../src/ov029/contact_repeat.c) link from C. The [contact test](formats/race.md#change-contact-costs) runs the original loops at 0x02171620 and 0x021628D8 with prepared registers. |
| Overlay 29 | 0x02170F2C–0x02171D48 | Game | The [race update](#race-input-and-relative-motion) selects the input reader, consumes the last start boost tick and calls the speed update. The 3,612 bytes remain in the original object. |
| Overlay 29 | 0x0217049C–0x02170AC8 | Game | The speed and [steering update](formats/race.md#slow-the-steering-of-one-frame) reads driver input, consumes [boost charges](formats/race.md#change-manual-boost), applies surface effects and clamps steering. The 1,580 ARM bytes remain in the original object. |
| Overlay 29 | 0x02176610–0x0217682C | Game | Two [hazard handlers](../src/ov029/race_hazards.c), 540 ARM bytes, link from C. Calls at 0x0217762C and 0x02177640. [Type 8](formats/race.md#change-type-8-damage-and-duration) snapshots the rider transform for the display update at 0x02162678. |
| Overlay 29 | 0x02176484–0x02176610 | Game | Three [contact handlers](../src/ov029/race_patches.c), 396 ARM bytes, link from C. The dispatcher calls them at 0x021775F0, 0x02177604 and 0x02177618. The [type 4 check](formats/race.md#disable-only-the-type-4-slowdown) preserves a penalty already set by a slow road. |
| Overlay 29 | 0x0216A684–0x0216AA0C, 0x02175E78–0x02176484 | Game | [Impact handling](../src/ov029/race_impact.c) and [contacts 0 through 3](../src/ov029/race_contact.c) link eleven functions covering 2,452 ARM bytes. The [type 3 handler](formats/race.md#change-the-two-type-3-impact-zones) checks two radii. See [object damage](formats/race.md#change-race-object-damage) and the [contact multiplier](formats/race.md#change-the-patch-speed-factor). |
| Overlay 29 | 0x0215CC44–0x0215D188, 0x0215D414–0x0215D4E8, 0x02173E20–0x02174068, 0x02174194–0x02174B48, 0x021751C8–0x02175644 | Game | Six functions for [road loading, successor matching, row lookup and object construction](formats/race.md). The loader reads [road effects](formats/race.md#road-effects-and-driver-routes) from a 2,880-byte table in C. |
| Overlay 29 | 0x0216919C–0x02169290 | Game | The [start boost check](formats/race.md#change-the-rapid-chip-start-window) links 244 ARM bytes and a 16-byte deadline table. The countdown caller tests the player's held keys before the speed update. |
| Overlay 29 | 0x02163118–0x02163568, 0x0216618C–0x02166584, 0x02166834–0x021668D4, 0x02166AC0–0x02166C4C, 0x02167E14–0x021681FC, 0x02169290–0x02169FB8, 0x0216A43C–0x0216A5B4 | Game | Nine functions for rider setup, laps, [time limits](formats/rpg_ws.md#change-a-story-time-limit), frame updates and the [finish check](#race-finish). |
| Overlay 31 | 0x0215D0A8–0x0215D46C | Game | Ten [field touch functions](formats/rpg_ws.md#require-a-button-to-advance-dialogue), 964 bytes linked from C. The field initializes calibration and bounds and reads current, start and previous samples. |
| Overlay 31 | 0x0215E708–0x0215F760 | Game | [Display setup](#overlay-31-title-menu), [menu destination](shift.md#main-menu-destinations) with 14 routes and three direct stage handlers, followed by the [linked script offset resolver](../src/ov031/story_vm.c) at 0x0215F744. |
| Overlay 31 | 0x0215F760–0x0215F804, 0x021629E8–0x02162B4C | Game | Nine functions, 520 bytes. The [story interpreter](formats/rpg_ws.md#startup-registrations) reads script data, fetches operands, accesses 16-bit values, initializes or enters the VM and dispatches opcodes. The byte fetch and both absolute halfword helpers link from C. The last function is an empty return called during cleanup. |
| Overlay 31 | 0x0215CD5C–0x0215CD7C, 0x021642B4–0x021642DC, 0x02164D84–0x02164ED0, 0x0216C214–0x0216C24C | Game | Twelve functions, 460 bytes linked from C. [Command 0x502](../src/ov031/story_wait_command.c) selects the [wait mode](../src/ov031/story_wait_mode.c). [Commands 0xA00–0xA07](../src/ov031/story_commands.c) handle random choices, waits, profile bits and map options. [Field mode 5](../src/ov031/story_wait.c) counts down before the [script resumes](formats/rpg_ws.md#shorten-one-wait-in-std03). |
| Overlay 31 | 0x021714A4–0x0217150C, 0x02173320–0x021733A4, 0x021733F8–0x02173428 | Game | Six functions, 284 bytes. The [scene reset](formats/rpg_ws.md#releasing-and-replacing-map-slots) removes nodes by group and clears seven lists before releasing map slots. |
| Overlay 31 | 0x021681B4–0x02168434, 0x02172EF0–0x02173048, 0x02173194–0x02173238, 0x02173260–0x02173320, 0x021733A4–0x021733F8, 0x02173440–0x02173488 | Game | Twelve functions, 1,496 bytes. The [command 0x80 replay](formats/rpg_ws.md#map-loading-for-command-0x80) uses the start of the scene initializer, its callback and the three auxiliary layer lists through release. |
| Overlay 31 | 0x02162C08–0x02165678 | Game | The [dispatch test](formats/rpg_ws.md#script-command-dispatch) resolves 177 handler addresses in 10,260 bytes. Four local helpers account for the other 604 bytes. They format camera diagnostics, request a map and [save and restore actors](formats/save.md#story-actors-and-variable-1). This block includes the individual handler ranges below. |
| Overlay 31 | 0x0215CD7C–0x0215CED8, 0x02169824–0x02169864, 0x0216C308–0x0216C328 | Game | Three functions, 444 bytes. The field update calls the fade step at 0x0216BD70 and the map update at 0x0216BF94. The latter tests field state +0x48 before calling the loader. Command 0x10A writes the three [view parameters](formats/rpg_ws.md#six-map-changes-and-four-background-edits). |
| Overlay 31 | 0x0216CB38–0x0216D7EC | Game | The 22 functions in these 3,252 bytes include the position and angle routines below. They index 0x3F4-byte field actors, attach models, shadows and animations, update objects and release them. The [entry test](formats/rpg_ws.md#six-map-changes-and-four-background-edits) follows 0x302 through 0x0216CE30, 0x0216CD64 and 0x0216D0F4. Command 0x304 reaches 0x0216D538. |
| Overlay 31 | 0x02162B4C–0x02162DAC, 0x0217173C–0x02171AD0 | Game | Twelve functions, 1,524 delinked bytes. The interpreter calls the command dispatcher, clears commands and resumes the script. Its adapters register slots, return state through data + 0x104, [copy a label and pass model arguments](formats/rpg_ws.md#following-command-3). The second range prepares and releases model slots. |
| Overlay 31 | 0x02162DAC–0x02162E10, 0x0217152C–0x0217157C, 0x02172E48–0x02172EF0 | Game | Eight functions, 348 bytes. [Map commands 0x82–0x85](formats/rpg_ws.md#map-layer-commands) select objects, update rotations, positions and layer fields, and store two words of scene state. |
| Overlay 31 | 0x021638A4–0x02163A3C, 0x0216D3A0–0x0216D4F8 | Game | Thirteen functions, 752 bytes linked from C. [Commands 0x308–0x30D and 0x340](../src/ov031/story_actor_commands.c) place actors at fixed or random positions, read coordinates, set facing and return degrees. Command 0x308 also runs before the [background decision](formats/rpg_ws.md#background-selection-in-dae05). [Move one actor in bik01](formats/rpg_ws.md#move-one-actor-in-bik01). The [actor helpers](../src/ov031/story_actor.c) update positions, destinations and up to two model transforms. [Turn one actor in bik01](formats/rpg_ws.md#turn-one-actor-in-bik01). |
| Overlay 31 | 0x02163E54–0x02163EB0, 0x0216EEEC–0x0216EF40 | Game | Six functions, 176 bytes linked from C. [Commands 0x326–0x328](../src/ov031/story_marker_commands.c) set the [interaction range and marker offsets](../src/ov031/story_marker.c). [Reach one actor from farther away](formats/rpg_ws.md#reach-one-actor-from-farther-away). |
| Overlay 31 | 0x02164B38–0x02164C88 | Game | [Four commands](../src/ov031/story_commands.c), 336 bytes of code and a 128-byte table linked from C. Command 0x888 toggles BG1 on the sub screen. [Commands 0x900 and 0x901](formats/rpg_ws.md#find-save-variable-reads-and-writes) write and read save variables. [Command 0x902](formats/rpg_ws.md#story-milestones) records milestones. |
| Overlay 31 | 0x02164ED0–0x02164FB0, 0x0216AFBC–0x0216B044 | Game | Three functions, 360 bytes linked from C. The [save and load helpers](../src/ov031/story_commands.c) copy all 20 positions and angles. The [model update](../src/ov031/story_restore.c) applies them [once per request](formats/save.md#turn-the-player-on-resume). |
| Overlay 31 | 0x02164FB0–0x02165160 | Game | Three [commands](../src/ov031/story_commands.c), 432 code bytes and a 32-byte course table linked from C. Command 0xA80 sets field mode 13 and two flags. The next two prepare [duels and races](formats/rpg_ws.md#commands-0xa81-and-0xa82). |
| Overlay 31 | 0x02165160–0x02165494 | Game | Eleven [activity requests](../src/ov031/story_commands.c), 820 bytes linked from C. Five save actor positions. The [trade request](formats/rpg_ws.md#opening-the-trade-menu) selects mode 8 and the [credits](formats/rpg_ws.md#credits-and-the-return-to-the-title) use mode 11. |
| Overlay 31 | 0x02165494–0x02165678 | Game | [Story pack draw](formats/rpg_ws.md#exclude-a-card-from-story-packs), 484 bytes linked from C. The 74 excluded card IDs occupy another 296 bytes in overlay 31. The trade menu reads its own copy in overlay 8. |
| Overlay 31 | 0x021642DC–0x021642F8, 0x02165678–0x02166A7C | Game | The dispatcher handles [registration and stop commands](formats/rpg_ws.md#startup-registrations) and selects [0xA81 and 0xA82](formats/rpg_ws.md#commands-0xa81-and-0xa82) and [0x550](formats/rpg_ws.md#sprite-requests-for-command-0x550). The following converter and two wrappers handle RPG directories and extensions. The [dispatch test](formats/rpg_ws.md#script-command-dispatch) checks all destinations. Some handler bodies remain unexplored. |
| Overlay 31 | 0x02166A7C–0x02166AC4, 0x0216AC20–0x0216AEE4, 0x0216B044–0x0216B424 | Game | The [story dispatcher](formats/rpg_mes.md#requests-from-the-story-path) reads the saved script path, derives the message name and loads the pair. These seven functions include script and message cleanup and the stem reader. They account for 1,772 delinked bytes. |
| Overlay 31 | 0x02168898–0x021688B4, 0x021688DC–0x021688F8, 0x02168920–0x0216893C, 0x0216BB10–0x0216BD60, 0x0216C328–0x0216C3B0, 0x02174294–0x021742B0 | Game | Seven functions, 840 bytes. The [story entry replay](formats/rpg_ws.md#dispatching-registered-entries) checks the initial table copy, four address updates and both 30-entry slot selectors. |
| Overlay 31 | 0x0216AB88–0x0216AC08, 0x0216CB38–0x0216CB68, 0x0216D694–0x0216D6C4, 0x021704E4–0x02170568, 0x0217150C–0x0217152C | Game | Five functions, 388 bytes. Case 3 resets field state, visits 38 actor slots and clears two arrays before selecting script slot 2. |
| Overlay 31 | 0x02168F24–0x02168F34, 0x021690B4–0x021690E4, 0x02172B70–0x02172B80 | Game | Four functions, 80 bytes. Case 5 initializes the field bounds and zeroes state before selecting the script entry. |
| Overlay 31 | 0x02164198–0x021641AC, 0x02167E08–0x02167E8C, 0x02167F14–0x02168060, 0x021680E0–0x021681B4, 0x02173488–0x02173534 | Game | [Command 0x400](formats/rpg_ws.md#backgrounds-for-command-0x400) resolves a script argument and loads a background through RPG file wrappers. The caller submits all three decoded resources to sub BG3 and releases their buffers. |
| Overlay 31 | 0x02167008–0x021672A4, 0x02169E64–0x0216A0E4, 0x02173664–0x021737C4 | Game | The [2D loader](formats/rpg_ws.md#sprite-requests-for-command-0x550) is shared by the [minimap](formats/rader_map.md) marker and the two script sprite slots. The minimap releases previous buffers before loading the marker and reading the projection table. |
| Overlay 31 | 0x021641AC–0x021641D4, 0x0216A0E4–0x0216A0F4 | Game | Two functions, 56 bytes. Command 0x480 loads or hides the [minimap](formats/rader_map.md#loading-the-minimap-in-dae05). |
| Overlay 31 | 0x0216437C–0x021643B8, 0x021648EC–0x02164900, 0x02173980–0x02173FA0 | Game | Ten functions, 1,648 bytes. The [reward scripts](formats/rpg_ws.md#reward-graphics-in-command-0x556) use 0x556 to select, decode and copy a frame and picture, 0x557 to grant the card and 0x889 to set the caption value. The [0x557 and 0x558 wrappers](../src/ov031/story_card_commands.c) and [grant and count helpers](../src/ov031/story_cards.c) link 232 bytes of code and two 68-byte file tables. [Double a pickup](formats/rpg_ws.md#double-a-handcuffs-dragon-pickup) and check the count through 0x558. |
| Overlay 31 | 0x02164748–0x021648EC, 0x02174280–0x02174294, 0x0217451C–0x02174738, 0x021749F8–0x02174A44, 0x02174B48–0x02174C90, 0x02175338–0x02175340, 0x02175C60–0x0217623C | Game | Fourteen functions, 2,892 bytes. The [column writer and direct string initializer](formats/rpg_text.md#move-the-speaker-frame) contribute 540 linked bytes. The [localized lookup](formats/rpg_text.md#cite-a-specific-card-in-dialogue) at 0x02175C60 links from C (456 bytes). The [message initializer](../src/ov031/story_caption_open.c) at 0x02175FF8 now links from C (580 bytes). Commands 0x882 and 0x883 call the [localized dialogue reader](formats/rpg_text.md#dialogue-names), clear sub BG memory, prepare the name and message, enable the display and pause the VM. |
| Overlay 31 | 0x02164A58–0x02164AEC, 0x02167D0C–0x02167DA4, 0x02169864–0x02169AFC, 0x0217498C–0x02174998, 0x0217623C–0x021763D4, 0x02176820–0x02176D2C, 0x02176E50–0x021771BC, 0x021772EC–0x021774BC | Game | The [offers](formats/rpg_ws.md#prices-in-dialogue) and [save prompt](formats/rpg_ws.md#purchases-and-the-save-prompt) connect command 0x886 to the localized menu, map strip copies, row highlighting, input and script result. The ranges cover 23 functions and 4,016 bytes, including adjacent menu helpers identified by their callers and shared fields. The close helper at 0x0217498C and the [initial selection](formats/rpg_ws.md#start-fortune-menus-on-back) at 0x02176900 link from C. The adjacent command 0x887 at 0x02164AEC–0x02164B38 also links from [C](../src/ov031/story_choice.c) and adds five star values. |
| Overlay 31 | 0x02174414–0x0217451C, 0x02174738–0x0217498C, 0x02174998–0x021749F8, 0x02174A44–0x02174B48, 0x02174C90–0x02175338, 0x02175340–0x02175C60 | Game | Sixteen functions, 5,256 bytes. The [four-digit reader and player name formatter](formats/rpg_text.md#use-a-player-alias-in-dialogue) link from C at 0x02175B74–0x02175C60. The [command reader](formats/rpg_text.md#change-one-dialogue-color) at 0x02174C90 links from C with its 16-byte decimal table. The [caption update](formats/rpg_ws.md#shorten-pauses-inside-dialogue) at 0x0217579C links from C (796 bytes). The [position helper](formats/rpg_text.md#move-the-dialogue-body) and the two- and three-digit readers link from C. The [tag reader](formats/rpg_text.md#choose-a-caption-branch) selects the visible alternative and font. The [dae05 caption](formats/rpg_ws.md#minimap-and-dialogue-in-dae05) uses the map input state, color controls, Korean character conversion, line breaks, glyph placement and confirmation. The timed character sound helper at 0x02175328 is visible in the call graph. The dae05 replay uses zero delay. The [insertion reader](formats/rpg_ws.md#speed-up-inserted-names) and [line break and skip handlers](formats/rpg_ws.md#speed-up-story-dialogue) link from C. |
| Overlay 31 | 0x02164C88–0x02164D84, 0x021777F0–0x02177A2C | Game | Twelve [script commands](formats/rpg_ws.md#skip-one-sound-request-in-std03) and twelve [field audio routines](../src/ov031/story_sound.c) link from C, 824 bytes in total. The latter include the 100-byte [cue routine](formats/rpg_ws.md#change-the-dialogue-confirmation-sound) shared with dialogue and menus. |
| Overlay 31 | 0x0216AB44–0x0216AB88, 0x0216C1C0–0x0216C214, 0x021771BC–0x021772EC, 0x0217D1B8–0x0217D8C4 | Game | The [field exit](formats/rpg_ws.md#purchase-menu-exit) connects the DP plate, menu button and optional star graphics to the scene cleanup and the menu requests for modes 9–12. The remaining 24 functions cover 2,260 bytes. The field initializer calls the empty helper at 0x0216AB84. The DP drawing helpers share 0x021CB7C4 and the field loop calls 0x0217D3A8. |
| Overlay 31 | 0x02167960–0x02167A5C, 0x02167C50–0x02167C8C, 0x02167CA8–0x02167CB8 | Game | Three ARM functions, 328 bytes. The [purchase cursor](formats/rpg_ws.md#purchase-menu-cursor) calls the cell renderer with the main OAM manager and then advances the animation by one tick. The [bar01 portrait](formats/rpg_ws.md#purchase-menu-exit) uses the sub manager. The renderer clamps the X origin between −128 and 384 and adjusts priority, palette and tile indices before submission. |
| Overlay 31 | 0x02164178–0x02164198, 0x02166FD4–0x02167008, 0x021672A4–0x02167644, 0x02167C8C–0x02167CA8, 0x02167CB8–0x02167CC8, 0x0216BD60–0x0216C1C0, 0x0216C24C–0x0216C308 | Game | [Command 0x380](formats/rpg_ws.md#multicells-for-command-0x380) loads six RPG2D members and uses a ten-entry work table. The field update draws and advances the group while its name is present. |
| Overlay 31 | 0x02167644–0x02167960, 0x0217919C–0x02179428 | Game | The [copyright replay](formats/nclr.md#title-copyright-palette) exercises the title multicell loader, the standalone selector and two cleanup routines. Both the selector and the menu initialize slot 4. These four delinked functions account for 1,448 bytes. |
| Overlay 31 | 0x02166B24–0x02166F64, 0x02167CC8–0x02167D0C, 0x02179428–0x02179440 | Game | The [title OAM replay](formats/multicell.md#title-oam-uploads) exercises manager setup, renderer callbacks and the two uploads. The nine entries include the empty hook at 0x02166B8C and the affine callback at 0x02166BB4, identified through references. Together they add 1,180 delinked bytes. |
| Overlay 31 | 0x02166F64–0x02166FD4 | Game | The [title bike](formats/multicell.md#title-bike) draw routine binds the tile and palette proxies for slots 5 and 6 through 0x02166F64. The menu uses 0x02166FB0 to select their animation sequences. The two delinked functions add 112 bytes. |
| Overlay 31 | 0x02167E8C–0x02167F14, 0x02168060–0x021680E0, 0x02168434–0x021684FC, 0x02178F88–0x02178FF8 | Game | Two resource wrappers, the [title background loader](formats/nscr.md#title-background-in-memory), its caller and the [scroll update](formats/multicell.md#bike-shadows-and-background-scroll) cover 576 bytes in five functions. |
| Overlay 31 | 0x02178E18–0x02178F88, 0x02178FF8–0x0217919C | Game | The [initialization message](shift.md#existing-profile-warning) installs a VBlank callback that calls the palette interpolator. The [EX cursor](shift.md#new-game-ex) uses a separate 32-tick pulse. These three functions cover 788 bytes. |
| Overlay 31 | 0x021684FC–0x021687D0, 0x0217D8C4–0x0217E664 | Game | The [credits replay](formats/rpg_ws.md#credits-and-the-return-to-the-title) uses the graphics loader, three stages, save panel, empty update at 0x0217D8C4 and [VBlank color cycle](formats/save.md#automatic-save-after-the-credits). Nine functions cover 4,212 bytes. The transition scan already counted the 192-byte dispatcher at 0x0217E474, leaving 4,020 newly classified bytes. |
| Overlay 31 | 0x0217957C–0x0217D1B8 | Game | [Title menu](#overlay-31-title-menu), intro, profile checks and outgoing transitions. |
| Overlay 31 | 0x0217FC9C–0x02180AD8 | Game | Five [story pack checks](../src/ov031/story_packs.c), 3,644 bytes linked from C. The 22 lists of single and paired opponents occupy another 364 bytes. [Change a profile threshold](formats/rpg_ws.md#unlock-pack-6-earlier-in-story-pickups) to add a pack to the pickup draw. |
| Overlay 32 | 0x0215FE90–0x0216015C | Game | [RaceMenu_HandleInput](../src/ov032/race_menu_input.c) reads the [simulator shortcuts](formats/race.md#swap-the-simulator-shortcuts), confirmation and row controls. |
| Overlay 32 | 0x02160A70–0x02160AAC | Game | [Three requests](../src/ov032/race_menu_requests.c) select racing, equipment and records. Touch and key handlers share the last two. |
| Overlay 32 | 0x02161338–0x02161484 | Game | [RaceMenu_Update](../src/ov032/race_menu.c) runs the simulator stages, [starts the countdown](formats/race.md#shorten-the-simulator-countdown) and queues the selected overlay. |
| Overlay 34 | 0x0215E980–0x0215E9CC | Game | The [results screen award](formats/race.md#change-the-results-screen-award) and its decimal formatter link from C with the table at 0x02163198. The mode 5 total at 0x0215F844 adds this award to the other terms. |
| Overlay 35 | 0x0215DD60–0x0215E4B4, 0x0215E6F0–0x0215E770, 0x02164184–0x0216421C, 0x021650C8–0x0216518C | Game | [Menu destination](shift.md#main-menu-destinations) that returns to overlay 18 and its four local stage calls. |
| Overlay 42 | 0x0215D7CC–0x0215D808, 0x0215D9FC–0x0215DFD4, 0x0215E81C–0x0215FE20, 0x021607E4–0x02160A88, 0x02161904–0x02161D84 | Game | Twenty-one ARM functions link from C, 2,996 bytes. `MemoryGame_DrawCell` draws [prize pictures](formats/rpg_ws.md#move-the-memory-prize-artwork) and frames using a 16-byte matrix in BSS. The [reward badge](formats/rpg_ws.md#move-the-memory-reward-badge) and page indicator share an animated cell helper. [Tile movement](formats/rpg_ws.md#reverse-the-memory-tile-entrance) handles delayed starts, signed interpolation and the first sound cue. Each tile copies its face animation and initializes sequence zero. [Tile drawing](formats/rpg_ws.md#keep-memory-hints-visible-between-ticks) selects an animation by board state, draws prize art for kinds 14–16 and counts down hints. [Board setup](formats/rpg_ws.md#clear-a-memory-board-after-two-pairs) at 0x0215DE30 calls the dealer, resets attempts and starts tile movement. The dealer, phase update, match marker and `MemoryGame_FlipTile` still use original objects. The last dispatches [both Spy tiles](formats/rpg_ws.md#give-a-new-board-a-single-card-hint) to the linked reveal function. The [payout](formats/rpg_ws.md#change-the-memory-reward-multiplier) awards cards and DP. The [memory game](formats/rpg_ws.md#change-the-memory-game-level-and-hints) caches the level, counts hidden and unmarked tiles and reveals random eligible tiles. |
| Overlay 44 | 0x0214EE3C–0x0214FB0C | Game | [Deck diagnosis](formats/deck_diagnosis.md#linked-readers) opens the score table, searches by CID and updates two groups of weighted counters. |
| Overlay 45 | 0x0214EE14–0x0214FAA0 | Game | [Deck diagnosis](formats/deck_diagnosis.md#linked-readers) uses the same records and maintains a second copy of the first group's counters during accumulation. |
| Overlay 46 | 0x0214CF84–0x0214D25C, 0x0214DD68–0x0214FABC | Game | The [replay list](shift.md#replay-list-in-overlay-46) uses five dispatch and stage functions and 29 functions for the records, display, input and timer. The 8,236 bytes include the 184-byte transition caller at 0x0214D02C. The touch branches are identified from their linked calls and work offsets. All 34 functions remain delinked. |

Outside the ranges and direct callers below, functions default to unclassified. DTCM and overlays
9, 12, 22, 24, 26, 27, 48 and 49 have no reported functions.
See the [overlay table](rom.md#arm9-overlays) for the distinction between
empty overlays and data-only overlay 49.

## Transition callers

`--transitions` lists each caller's module, address, byte count, symbol
and call sites. The tool scans word-aligned ARM BLX instructions in all
50 extracted overlays for calls to the game-specific transition entry.
It requires the same sites in the relocation tables and a unique ARM
function of known size at each site. A function with several calls counts
once. The 95 sites cover 43 functions in 23 overlays and 20,284 bytes,
including two callers in overlay 2 and the entry point of overlay 16.
Each function counts once in the ownership totals. This evidence
does not classify adjacent functions or indirect calls.

## Overlay loading

[Heap setup](../src/main/overlay_heap.c) links from C at 0x020165AC.
All 304 code bytes, the 48-byte table, eight bytes of BSS and 17 text
relocations match. The reference at +0x12C uses the beginning of
`.bss` in the compiled object, where `gOverlayContext` starts.
Its first word receives the heap handle. The transition request at
0x02016CF4 stores the previous first index in the next word.

The table at 0x0209B670 contains six pairs of identical numbers. The
loop reads the first word of the first five pairs in order (31, 29,
32, 34, 30) and compares it with both request indices. The first match
wins. It clears the callbacks and unloads overlay 41 even when its active
flag is clear. The new heap starts after the selected overlay's image
and BSS. Request 31 also queries 47 but keeps the boundary from 31.

For ordinary requests the reserved layout starts after overlay 49 and
the duel layout starts at the arena low address. Repeating an ordinary
layout leaves the existing heap intact. The size calculation rounds the
arena high address down and the start up to multiples of four. The extra
deduction at stack offset 4 stays zero on both paths. The original start
address goes to the heap constructor. The reserved path requests overlay
41 when inactive and sets the active flag before installing its callbacks.

[The loader](../src/main/overlay_loader.c) covers 0x020166DC–0x02016848.
All five functions, 364 bytes of code, 44 bytes of file settings, the 400-byte
request table and the 8 KiB file table buffer match. The 37 ELF relocations agree by
offset, type, symbol and addend.

The loader at 0x0201671C indexes 50 eight-byte records at 0x020A9CF8.
The first word gives the ROM overlay ID. Request indices 0, 1, 2, 3,
4, 5, 7, 21 and 22 map to 2, 0, 3, 4, 5, 7, 1, 22 and 21 respectively.
The others map to themselves. A second index of -1 skips the second load.
For example, the request at 0x02015E0A passes 7 and 42, selecting
overlays 1 and 42. The callback at 0x02015E3C points into overlay 42.

The [second word](dsd_fixes.md#6-struct-fields-with-their-own-symbol-folded-back-into-the-struct-verified) selects the file
system DMA channel. All 50 entries select channel 2. A value of 1 in
that field selects −1 instead. The request pair 2 and 4 selects overlays
3 and 5 and passes zero to `Overlay_ConfigureHeap`. Other requests pass
one. The loader tries both entries even after a failure. Only complete
success sets the loaded flag and replaces the recorded IDs.

The extra pair uses separate state at +8 and +12. Loading one extra
overlay leaves the previous second ID intact. The next extra unload
still consumes that ID. [Linked tests](shift.md#main-loop) exercise
both pairs with file operations intercepted.

## Duel model overlays

The [seven Thumb functions](../src/main/overlay_models.c) at
0x020174FC–0x020176AC link from C. All 432 bytes match after linking.
The 32 ELF relocations agree by offset, type, symbol and addend,
including three [overlay IDs](dsd_fixes.md#14-overlay-ids-in-file-system-queries).

`Overlay_UnloadDuelSecond` queries overlay 5 and unloads the ID in
request entry 4 whenever the second slot is occupied. The same sequence
is inlined in `Overlay_LoadModels`. The latter loads overlay 49, sets
`gOverlayState` +0x4C to 1 and can create a secondary heap in the
remaining space. The getter returns the whole state. The two setters
can switch between 1 and 2 only when it is nonzero. The frame queues
and script model code test it for zero. The distinction between
the two active values is still open.

`Overlay_RestoreDuelSecond` skips an occupied slot, a nonzero link
mode and duel modes 10–12. `Overlay_UnloadModels` instead checks the
slot and the reservation flag at +0x34 before restoring overlay 5.
It clears the model state even if the secondary heap remains active.
See the [linked heap checks](shift.md#main-loop).

## Sound initialization and timer

The [six Thumb wrappers](../src/main/sound.c) at 0x020176AC–0x02017768
link from C. The 188 code bytes and 16 initialized bytes match the
original image. The 16 relocations agree after resolving the four
references to the first data section to its sole object, `gSoundTimer`.
The path literal occupies a separate section immediately after the timer.
Check the linked order as well as objdiff. A named array for the path
put it before the timer in the compiled object.

`Sound_Init` passes `/sound/`, the 350,000-byte work buffer and two
parameters (10 and 24) to the ARM library. Its third VBlank callback
is installed only on success. The call at 0x020356EC runs either way.
`Sound_Update` services the library and decrements positive frame counts.
`Sound_PollTimer` returns 0 for −1, 1 while positive and 2 otherwise.
Expiration passes the saved cue to 0x02033B5C and clears only the cue,
so a second poll passes −1. [Linked checks](shift.md#main-loop)
exercise the wrappers with the library intercepted.

## Localized file loading

The [file helpers](../src/main/file.c) link eleven functions from 0x02016848
to 0x02016CF4. The 1,192 code bytes, four-byte `.LZ` marker and 90 ELF
relocations match. The language strings themselves remain in the original
data object. The [settings](dsd_fixes.md#6-struct-fields-with-their-own-symbol-folded-back-into-the-struct-verified)
precede the overlay request table, while the LZ marker immediately follows it.

`RomFile_Exists` and `File_GetStoredSize` use the literal path.
`File_OpenLocalized` copies paths containing `#`, replaces the first marker
using the profile language and retries with `e` on failure. `File_LoadInto`
returns zero if opening fails. The [font loader](arm9_main.md#font-sheet-loaders)
at 0x02003218 passes the remaining capacity in r2. Overlay 3 at
0x02145378 passes the stored file size. The reader ignores that third
argument. Size the destination for the full expanded data. The
allocating loader assumes a valid path.
Both loaders use the upper 24 bits of the LZ header for the expanded size.
If the compressed file fits, they reread it from offset zero. Otherwise
they feed the decoder chunks starting just after the four-byte header.

`Str_Find` at 0x02016C98 calls `Str_Length` on the substring and then
on the input. The first-byte test includes the last possible start,
so an empty substring matches at the input length. Eleven linked cases
cover empty strings, overlapping candidates, the two path markers,
case sensitivity, high bytes and a zero before the end of the buffer.

The [heap test](../tools/check_heaps.py) exercises the linked loaders and
decoders with synthetic files. It controls lookup, reads, available space
and cache operations. It checks all eight language indices, a missing path,
both size queries, whole input and seven-byte chunks. Both destination
modes produce the same 432 bytes and leave no outstanding allocations.

## Little-endian readers

The [two Thumb readers](../src/main/bytes.c) link from C at 0x02016D40
and 0x02016D58. Both ELF objects have 38 bytes of matching instructions
and no code relocations. Four-byte alignment inserts two zero bytes
after the first return, matching the original 40-byte range.

The [linked check](../tools/check_byte_readers.py) runs as part of
[`check_transition.py`](../tools/check_transition.py). It reads zero,
all ones and two mixed patterns at all four alignments with each width.
It then enters the [overlay 31 dispatcher](formats/rpg_ws.md#commands-0xa81-and-0xa82)
with synthetic records. Four separate edits to `shift-handoff` RAM failed
the test. Changing the high byte's source in either reader broke the
mixed patterns. Using +0x10 for the field at +0x12 changed the word at
`gDuelSetup` +0x488. Comparing the kind against 4 instead of 6 changed
the fourth participant from the story value to the script value.

## Story duel setup

[Story_PrepareDuel](../src/main/story_duel.c) at 0x02016D68–0x020172E8
connects the little-endian readers to the post-duel handlers. Its 1,408
bytes and 87 text relocations bring the complete unit to 14 functions,
1,940 bytes and 131 text relocations. The continuous stretch linked from C
at 0x02014FF0–0x0201D9B4 covers 244 functions in 42 complete code units
with 1,485 text relocations.

Overlay 31 passes a record and a name for [command 0xA81](formats/rpg_ws.md#commands-0xa81-and-0xa82).
The routine copies the name, reads four slots and selects the source of
each deck. The [replay](../tools/check_byte_readers.py) enters through
the dispatcher with an unaligned record and checks which reads use the
story save. Controlled calls verify the arguments to the loaders.
The [player slot replay](#player-slots) tests the saved decks separately.
Loading decks through the dispatcher and displaying both names in a duel
remain untested.

## Story modes 8 and 9

The [mode setters](../src/main/duel_setup.c) add 628 bytes and 54 text
relocations. The [caller](../src/main/story_duel.c) and both
setters share the same [deck and team fields](dsd_fixes.md#20-story-duel-labels).

| Entry | Caller in main | Calls | Pointers | Effect |
| --- | --- | ---: | ---: | --- |
| 0x02018F90 | 0x02017132 | 12 | 13 | Set up slot 1 before resetting the shared options for mode 8 |
| 0x020190E0 | 0x02016DB2 | 0 | 1 | Tail call through the Thumb pointer to `DuelSetup_Reset` before reading the script fields |
| 0x020190E8 | 0x02017150 | 18 | 10 | Reset first, then set up two or four slots for mode 9 |

The [command replay](../tools/check_byte_readers.py) enters overlay 31 at
0xA81. Its caller clears setup +0x7AA, selecting row 280. Calling the
mode 8 setter directly with a nonzero halfword selects row 278 instead.
This changes the opponent name lookup from game text 1420 to card 4766.

Below 10, flag 0x275C selects row 281 before 0x275D can select row 280.
The setter saves the participant as a halfword at 0x020B9124 and writes
the argument plus one to setup +0xAC. At 10 it keeps the supplied parameter
and opponent deck, fills 28 selectors with 0xAF and requests game text
2502 for the deck. A 56-byte label fits. A 57-byte label keeps 54 bytes
followed by two dots and a terminator.

Mode 9 selects participant 300 from row 278. Only arguments 15 and 26
add participants 202 and 1388 from rows 64 and 279. The replay checks
both adjacent values for each case, the four calls for text 2502 and
the languages and contents of both deck and team labels. It intercepts
player, opponent, card name and game text calls. Seeing these names in
a running duel remains open.

## Link duel setup

The five [Thumb routines](../src/main/duel_setup.c) at 0x02019204–0x02019358
add 338 code bytes and 25 text relocations.

| Entry | Overlay and ARM call sites | Result after reset |
| --- | --- | --- |
| 0x02019204 | 7 at 0x02156F0C and 21 at 0x02157AB0 | Mode and selector zero, both initial slot options set to 1, nonzero argument sets +0x454 |
| 0x02019230 | 6 at 0x02161820, 0x02161948, 0x02161C20 and 0x02194818, 23 at 0x0214EA04 | Two slots, option 0 for the player and 2 for the other slot |
| 0x0201929C | 6 at 0x0216189C, 0x02164218 and 0x02194B3C, 23 at 0x0214E9E0 | Four slots, option 0 for the player and 2 for the other three, +0xBC set |

Both link initializers store the slot at setup +0x464 and set +0xB4.
For two slots, duel modes 1 and 4 set +0xB8 to 144000. Other duel modes
use 54000 for link mode 3 and keep the reset value of −1 otherwise.
Four slots always keep −1. Overlay 3 reads the same slot through
`gGameState` +0xF64 at 0x021457F4. Odd slots swap rows 0 and 1 and
rows 2 and 3. Unsigned inputs above 3 pass through unchanged.

The [linked replay](../tools/check_link_duel.py) compares the full
0x7E8-byte setup against a seeded buffer after each initializer and
executes the ARM row mapping. It also checks the [early return](shift.md#link-duel-return)
at the start of the next callback.

## Link duel messages

The [six Thumb functions](../src/main/link_duel.c) at 0x0201AF1C–0x0201AF98
link 124 bytes with eight relocations. Overlay 7 calls the first
predicate at twelve sites. Its signed comparison accepts player slots
at most 1, including −1. At 0x02150770 the result selects step 12 or 13.

| Entry | Evidence |
| --- | --- |
| 0x0201AF30 | Overlay 7 at 0x0215395C and overlay 23 at 0x0214EC70 receive through the peer ID in `OverlaySession_GetSlot(player)`. Overlay 23 stores the returned length for each player. |
| 0x0201AF48 | Overlay 7 at 0x02153A30 requests type 4 with a 32-byte buffer. The tail target at 0x02010110 supplies peer 4 to `Link_Receive`. |
| 0x0201AF50 | Six calls from overlay 7 send through peer 4. The eight-byte bodies at 0x0215016C and 0x0214EE74 both use tag 4 but carry commands 6 and 4 respectively. |
| 0x0201AF64 | Main at 0x02019346 and overlay 23 at 0x0214EC24 require two players when setup +0xBC is zero and four otherwise. The pair and four-player initializers and story setup agree on this field. |
| 0x0201AF90 | Tail call to [the exit predicate](shift.md#link-duel-return) used from overlays 3, 6 and 7. |

In raw modes 1 and 2, 0x020128A0 counts nonzero entries in the four
words at 0x020B69B0 +4 through +16. The send path at 0x0201217C treats
destination 4 specially. The receive loop at 0x020125EC rejects
the local sender, accepts any other sender for peer 4 and checks
the type before copying the bytes after the six-byte header.
Mode 3 uses separate routines without a peer argument.

The [Unicorn test](../tools/check_link_duel.py) tries all 16 occupancy
masks, including a noncanonical four-player flag of 2. It also checks
mode 3 with and without a remote player. With the session slots set to
2, 0, 3, 1, the test observes arguments through the two stack words at
0x0201217C and 0x020127A0. Modes 1 and 2 truncate the outgoing type
to 16 bits. Mode 3 forwards the full word to 0x02011B70. The test
substitutes the local peer ID and transport results. Delivery over
a wireless connection remains unverified.

The [data sender](../src/main/link_data_send.c) and [queue scan](../src/main/link_data_receive.c)
now link from C. The scan starts at queue 0 and stops at the first
nonzero result through queue 3. The inner reader still uses the original
object. It removes messages for other destinations and messages from
the local sender. A mismatch on the requested sender or tag leaves
the message available. The reader copies the entire payload without
clamping to the supplied capacity. Keep the output buffer large enough.

The [three-instance test](arm9_main.md#route-one-duel-message-to-a-single-peer)
passes the packed data to both children. Each then runs 0x021538D4 in
its own two-player fixture. The helpers at 0x02154648 and 0x0215463C
check the link mode and player count. With one player the message
remains queued. With two players and `gGameState + 0xBBC` zero,
the call at 0x02153A30 requests tag 4. For command 4, the halfword
at payload offset 2 becomes the word at 0x0215F5D8 + 0x60. The word
at +0x70 and the byte at work offset 0x9E5 become 1. When
`gLinkRematchState` at 0x02122918 is at least 2, the game first
compares the value at payload offset 4 with the opponent's trophy
number. See [how to limit updates](arm9_main.md#keep-the-trophy-value-on-a-decline).

The [menu timing helpers](../src/ov007/duel_timing.c) link 408 bytes
with 12 relocations. The pre-dispatch helper sets exit mode 5 on each
update. Phase 8 uses the same counter for the [question deadline](arm9_main.md#shorten-the-rematch-deadline)
and the brightness pulse while waiting for the other player. The pulse
runs over 64 ticks and selects BG1 or BG2 on both displays.

[Player ordering and BG1 selection](../src/ov007/duel_players.c)
link 228 bytes with seven relocations. Positions 0–3 map to
`position ^ (playerSlot & 1)`. The display engine follows position
parity, independently of the slot. The [trophy renderer](../src/ov007/duel_trophy.c)
links 352 bytes with 16 relocations. The direct ARM checks cover both
pairs and both settings of the layout word at 0x0215FAF4. When set,
it moves even positions down two rows. The game accesses it through
the preceding symbol at 0x0215FAF0. The surrounding object is still opaque.

The [menu receiver and two senders](../src/ov007/duel_messages.c)
link 868 bytes with 19 relocations. The update at 0x0214EAB8 remains
in an original object. With the local prompt closed, the branch at
0x0214ED84 checks +0x70 and uses +0x60 to [resume or request the
departure notice](arm9_main.md#ignore-invalid-duel-replies). The check
covers the local answer, the remote decision and the next dialog call.
It also tests commands 1 and 2 (choice and confirmation) and 3 (ready).
With a synthetic four-player roster, the parser consumes command 4
without setting the reply flag. Three ready records from one sender
set the ready flag. This tests a counter, not three distinct senders.

## Duel round progression

[`DuelSetup_Update`](../src/main/duel_setup.c) at 0x02019358–0x020198A8
adds 1,360 bytes and 73 text relocations. The complete unit has 18
functions, 2,726 code bytes, six internal alignment bytes and 189 text
relocations. The original Thumb pointer 0x02019359 occurs in 16 literal
slots across overlays 3, 6, 7, 8, 18, 21, 23, 31, 40, 43 and 46. The
literal at 0x02019640 reinstalls the callback after a mode 10 or 11 reset.

In stage 3, a zero series result clears `gLinkRematchState`. With a
nonzero result, state 1 and byte 2 at 0x020B988C + 0x11, the callback
advances the state to 2. Stage 10 requests the menu and sets stage 2.
See [how to skip this rematch](arm9_main.md#skip-rematches-in-link-mode-2).

The callback uses setup +0xA8 for its stage, +0x8C for the round index
and +0xA4 for the series result. With a zero result it increments the
index before reading the next row. The [linked replay](../tools/check_link_duel.py)
executes the mapping at 0x02019CA4 and checks the arguments at the
opponent loader. The first entry in each sequence is at index 1.

| Selector | Table and condition | Rows in order | Participant IDs |
| --- | --- | --- | --- |
| 5 | 0x020A9F0C | 51, 52, 46 | 123, 124, 107 |
| 4 | 0x020A9F3C by default | 71, 69 | 10206, 10205 |
| 4 | 0x020A9F48 when flag 0x29D0 is clear and 0x29D4 is set | 76, 77 | 209, 210 |

Both tables still come from the original data object. The first symbol
also spans 32 bytes after the four row entries. The replay checks the
handoff to the story at the end of each sequence. It also checks the
reverse lookup at 0x0201A428 for mode 7 with setup +0x7AA set.
See [duel stages](shift.md#duel-stages) for the action log and timeouts.

## Post-duel modes and deck pairs

The [story handlers](../src/main/story_duel.c) at 0x020172E8–0x020174FC
match 532 bytes and 44 ELF relocations. Each copies an optional name to
`gStorySave` +4, sets `alternateOverlay18` and stores a mode from 1 to 13.
The [linked test](../tools/check_byte_readers.py) calls every entry with
and without the name. Mode 5 clears `gDuelSetup` +0xA8. It stores 5 at
+0xCC if flag 0x2733 or 0x2734 is set. Otherwise it checks 0x2735 and,
if clear, 0x2736. Both of these paths store 8.

The [deck pair unit](../src/main/duel_records.c) at 0x02017768–0x020177F8
matches 144 bytes, seven relocations and the 196-byte table at 0x0209B760.
Both ordered wrappers place the first deck in the low half. All 49
original pairs return their index and all reversed pairs return −1.
`DuelRecords_FindPairByDeck` instead compares the low half of the input
against either deck. All 98 indices resolve to their own pair with
0xFFFF in the high half. Each also survives a conversion to participant
ID and back. See [0xA81](formats/rpg_ws.md#commands-0xa81-and-0xa82)
for how the script uses these lookups.

## Duel profile weights and status reads

The [two Thumb functions](../src/main/duel_profile.c) at 0x020177F8–0x020178A0
match all 168 bytes and 12 text relocations. The grouping is provisional.
`DuelProfile_GetWeights` uses three bases for the same profile. The loads
reference `gSaveProfile` +0x80, +0x280 and +0, in that order.

The [profile initializer](../src/main/save.c) sets five weights at +0x22
to 20. [EvalPlayer](formats/evalplayer.md) can adjust them together.
The calculation reads an unsigned word at +0xC4 and an unsigned halfword
at +0x2A6. With integer division, the result for each weight is

```text
factor = 150 + min(350, word / 50) + min(250, halfword / 2)
output = (max(5, weight) * factor / 200) & 255
```

The [transition test](../tools/check_transition.py) checks 72 combinations
around the division thresholds and caps. It checks both output guards
and verifies that the profile bytes stay intact. Nine separate changes
in emulated RAM failed the checks, including a sixth output byte.

| Call sites | Destination |
| --- | --- |
| Main 0x02017F5C | Five bytes at record offset +0x2A, before the next field at +0x2F |
| Main 0x0201866C, 0x020187F6, 0x02018910 | Slot indexed by a stride of five at 0x020B8BBC |
| Overlay 15 at 0x0214FFC8 and 0x021506D4 | Stack buffers at +0xD and +8 |
| Overlay 18 at 0x0215234C | Stack buffer at +0x10 |

Both 0x021506D4 and 0x0215234C precede loops that widen the five bytes
to halfwords. The labels of the individual values are still open.

`RomFile_ReadRange` at 0x02017860 calls the [ROM file API](../src/main/rom_file.c)
directly. The [opponent check](formats/opponents.md) follows the two
callers through the seek, cache flush, cartridge request and close.

## Portrait orientation

[`Portrait_KeepOrientation`](../src/main/portrait.c) at 0x020178A0
matches all 856 bytes, including the Thumb jump table at 0x020178F2.
Its only text relocation calls `_s32_div_f` at offset +0x16.

With bit 31 set, the routine clears that bit and tests the remainder
modulo 1,000. Seventeen remainders return zero. Otherwise the low
five bits select the face and the next five select the style. For
styles 1 through 15, face 7 always returns zero. The other zero result
is face 10 with bit 20 set or face 11 with it clear. The neighboring
loader at 0x02017BF8 uses the same bit to select the F or M paths.
It formats the style number before the face number in the filename.

The [overlay 21 replay](../tools/check_portrait.py) starts at 0x0215C1FC
with a controlled return value from 0x0201A404. A zero result from
the orientation test reverses the 64 bytes of each of 64 rows.

| Input from 0x0201A404 | Decision in overlay 21 |
| --- | --- |
| 0 or 1 | Call at 0x0215C27C with the word at `gSaveProfile` +0x54 |
| Above 1 with bit 31 clear | Read the word at 0x020B8FD8 +0x34. Call at 0x0215C2E0 only if its bit 31 is clear |
| Bit 31 set | Bypass the function and mirror only numbers 68, 106 and 125 after clearing the flag |

The replay checks 2,000 NPC inputs and 4,096 packed appearances
directly. Ten overlay cases check the argument, call count, complete
pixel buffer and both guards. Ten independent RAM changes failed
these checks, including a redirected jump table entry and a shortened
loop at each call site. The replay stops at 0x0215C330 before upload.
The visible orientation during a duel remains open.

## Portrait tiles and NPC IDs

The five functions in [portrait.c](../src/main/portrait.c) match 1,594
code bytes, two bytes of alignment and 68 bytes of tables. The objects
agree on 45 text relocations and 17 data pointers. The side tables
at 0x020A9EC4 and 0x020A9ECC hold `_l` and `_r`. The expression tables
at 0x020A9EE8 and 0x020A9EF4 hold `n`, `s` and `a`. Three duplicate
tables have no known references in this unit. A fourth at 0x020A9F00
and the path strings still come from delinked objects.

The [replay](../tools/check_portrait.py) runs the linked overlay 21
instructions that call both loaders. It supplies the appearance, expression,
destination buffers and file results. The linked formatter, [OBJD reader](formats/ntbg.md#objd-tiles)
and byte copy run on the emulated CPU.

| Calls into face and hair loaders | Face bytes | Hair bytes |
| --- | ---: | ---: |
| 0x02158D1C and 0x02158D30 | 2,560 | 1,280 |
| 0x0215912C and 0x02159140 in the tag loop | 1,280 | 640 |

NPC faces use the number after clearing bit 31 and return zero bytes
for hair. For edited faces, bit 27 selects the mark directory and
adds 16 to the style unless the face number is 9. Hair ignores this
flag. Bit 16 of the expression selects the right side. A zero stored
size causes a retry without the side suffix.

**Path length.** Both directory strings are concatenated literally.
In a controlled tag case the first probe was
`/Duel2D/F//Duel2D/mark_editface_tag/face_F1702n_r.LZ5bg`.
Its 56 bytes including NUL reach the alignment word after the 52-byte
area at SP+0x24. The exact original array declaration is unknown.
Avoid this combination in new calls. No BYYP PAC member matched the
numbered `face_M`, `face_F`, `hair_M`, `hair_F` or `npc_` patterns.
The test uses synthetic files. Whether gameplay reaches these paths
and what appears on screen remain open.

**NPC numbers.** At 0x02017E88 the result is the signed remainder
modulo 1,000. At 0x02017E98 the inputs 278, 279, 280 and 281 give
300, 1388, 22 and 220 respectively before the general rule applies.
For example, 1279 gives 279. The format strings at 0x0214B518 and
0x0214B538 in overlay 1 use this second result for BustupR and BustupL.
Overlay 3 uses the same number at 0x02290844 and 0x02290864.
`BustupR.pac` has NCGR, NCER, NANR and NCLR for 300, 022 and 220.
Only 220 also has all four in `BustupL.pac`. Neither contains `bu1388`.

The replay checks 16 inputs per ID function and six appearance cases
with and without side-specific files. It checks paths, sizes, buffer
guards and releases. Twelve isolated changes in `shift` RAM failed
the checks, including incorrect sizes, substituted IDs and suffixes.

## Duelist records

The [three builders](../src/main/duelist.c) at 0x02017EDC–0x020180D0
join the portrait and deck list units. All 500 linked bytes match BYYP.
The 26 text relocations agree by offset, type, symbol and addend.
The shift checks also cover nine literals for the save profile and its
[subregions](dsd_fixes.md#17-duelist-profile-fields).

The [record](../include/duelist.h) occupies 100 bytes. The two longer
forms append a 220-byte [named deck](../include/deck.h) at +0x64.

| Offset | Player | Opponent |
| --- | --- | --- |
| +0x00 | Twelve bytes from the identity helper using profile +0x84 | Participant ID at +8 |
| +0x0C | Incremented save generation | Zero |
| +0x10, +0x11 | Three language bits and a terminated name from profile +0x0C and +0x0D | Zero |
| +0x26 | Name language of the first saved deck | Zero |
| +0x28 | Low half of the profile word at +0xC4 | [Status](formats/opponents.md#lookup-paths) halfword at +2 |
| +0x2A | Five [scaled weights](#duel-profile-weights-and-status-reads) | Five status bytes at +5 |
| +0x2F | Four bytes from profile +0xDD | Zero |
| +0x34 | Appearance word from profile +0x54 | Participant ID with bit 31 set |
| +0x38, +0x3A | Two halfwords from profile +0x58 and +0x5A | Zero |
| +0x3C | 28 bytes from profile +0x5C | Adjusted status selector repeated 28 times |
| +0x58 | Bytes from profile +0x2E, +0x35, +0x36 and +0x37 | Zero |
| +0x62 | Byte from profile +0x3318 | Zero |

Both builders set +0x5C to one. The meaning of the individual selectors
and trailing flags remains open. The player wrapper copies the first
deck from profile +0xEC. The opponent builder uses the original ID for
the [filename](formats/cards.md#deck-filename-index), then the mapped
row for the name. For example, ID 22 uses file index 22 and status and
name row 280. Names over 20 bytes keep the first 18 bytes and end in
two periods. The language comes from bits 8–10 of profile +0x2438.
The status halfword at +0x0A becomes the deck's marker CID.

Run the [record replay](../tools/check_duelist.py) with the deck checks.

```sh
python tools/check_deck_index.py build/eur
python tools/check_deck_index.py build/eur/shift
```

In all 19 links the replay enters six ARM calls in overlay 6 with
synthetic profiles and also runs the player wrapper after each call.
It checks the generation counter wrapping to zero, the entire record,
the surrounding bytes and the unchanged profile. The two overlay 7
calls each run with four controlled IDs and names of 0, 19, 20 and 21
bytes. The file hooks supply BYYP status rows and decks. Name lookup
returns test strings. The ordinary 49 pairs take a different branch,
so this does not establish that the alternate path occurs in play.

Thirteen isolated changes in `shift` memory failed the checks. Copying
29 selectors instead of 28 produced the same final record because the
first option overwrote the extra byte. The replay also checks the
arguments to `memcpy` to catch this case.

## Player slots

The [two Thumb setters](../src/main/duel_slot.c) at 0x020185DC–0x0201884C
link from C. All 624 bytes match after linking. The 16 calls and
[43 literals](dsd_fixes.md#18-player-slot-fields) match by site, type,
symbol and addend. Both setters distribute fields from the profile across
[parallel arrays of four slots](../include/variables.h). In particular,
the selectors use a stride of 28 bytes and the weights use five.

| Setter | Source of cards and marker | Identity and active save mode | Displayed deck name |
| --- | --- | --- | --- |
| `DuelSetup_SetPlayer` | Second saved deck for modes 3 and 4, or mode 9 with setup +0x88 equal to 17. First deck otherwise. | Writes 12 identity bytes and selects the corresponding save mode after copying the deck. | IDs 0 and 1 use the selected deck name. IDs from 2 use deck list row ID + 1. |
| `DuelSetup_SetPlayerWithDeck` | Supplied deck, if present | Both unchanged | Copied by `DuelSetup_SetDeck` with a 20-byte limit. A null pointer leaves the previous deck and name intact. |

Changing the player row from 0 to 1 does not switch saved decks. The
mode test above still applies. For a [one-duel loan](formats/cards.md#borrow-narumis-deck-for-one-duel),
`STORY_MIRROR_NARUMI` copies the loaded opponent's deck after the normal
two-slot loop in [Story_PrepareDuel](../src/main/story_duel.c). The
original shop record starts with three halfwords (35, 0, 22). The
switch checks the first value, both resolved rows, mode 0, two players
and player slot 0. Changing just 35 to 36 keeps the starter in ARM.
The sequence (35, 0, 22) occurs once across the data sections of the
97 original scripts, in `duel01` at data offset `0x29FC`. The meaning
of the first halfword outside this comparison is open. The switch grows
`Story_PrepareDuel` from `0x580` to `0x5F4` bytes on the mod link.

The [deck replay](../tools/check_duelist.py) runs with the commands
[above](#duelist-records). It enters the three story calls at 0x02016FF2,
0x020170E8 and 0x02017220 with synthetic inputs. Six cases cover both
saved decks, values 16–18 for mode 9 and all four slots. Only the text
lookup is stubbed on the name path. A 56-byte label fits. At 57 bytes
the game keeps 54 bytes, appends two periods and writes a terminator.
The four ARM calls in overlays 6, 8 and 18 supply explicit decks. A
second run of the overlay 18 call passes null.

All eleven cases passed on each of the 19 links. The replay compares
the full 0x7E8-byte setup region, unchanged sources, selector copy and
call order. It rejected 18 single-bit changes in `shift` memory, including
changes to each of the two mode tests and both weight pointers. These
inputs test the setters independently of the caller's choice of slot.

## Partner and opponent slots

[duel_slot.c](../src/main/duel_slot.c) places the partner and opponent
setters between the player setters and the [duelist transfers](#duelist-transfers).
All seven functions match. The 2,080 linked bytes and 161 text relocations
agree with the original, including symbol and addend for 54 calls and 107 pointers.

| Start | Function | Bytes | Calls | Pointers |
| --- | --- | ---: | ---: | ---: |
| 0x0201884C | `DuelSetup_SetPartner` | 364 | 9 | 17 |
| 0x020189B8 | `DuelSetup_SetOpponentFromRow` | 544 | 14 | 19 |
| 0x02018BD8 | `DuelSetup_SetOpponent` | 32 | 2 | 0 |

Overlay 21 calls the partner setter at 0x021579B4 after comparing the
slot with `2 + (player & 1)`. The setter repeats this mapping. Bit 15 of
the low halfword at profile +0x2440 selects the source.

* **Set.** The low 15 bits select a [download](../include/save_download.h).
  The payload is a [duelist and named deck](../include/duelist.h) at
  offsets 0 and 0x64. Bit 31 of the appearance selects an NPC name by
  the low 16 bits. Otherwise the saved name and language pass through.
  Five option bytes go to the input slot. The target gets the deck,
  appearance, selectors and value, but takes weights from the current
  profile. The caller passes zero as the unused third argument of
  `Save_ReadDownload` and does not check the return value.
* **Clear.** The setter temporarily writes 1 at setup +0x7AC and 0 at
  +0xBC. It maps the selected index to a participant, marks bit 31 and
  maps the unmarked ID back to a row. Selection 300 resolves to ID 227
  and row 93. Both setup words are restored, then both paths set +0xBC
  and the target's [slot option](dsd_fixes.md#19-partner-slot-options) to 1.

The opponent setter reads [status](formats/opponents.md) by participant
below row 286 and by explicit row from 286 onward. A selector of 255
copies 28 profile bytes. Other values fill all 28 positions. Rows 280
and 281 leave the cards intact. The label still uses row + 1 for rows
from 2 onward. For fixed decks, the alternate overlay 18 flag selects
a portrait by story flags 0x2733–0x2736. The original leaves the NPC
ID undefined if none is set. Otherwise, with the alternate flag clear,
it copies the profile appearance and two halfwords, then clears the
first halfword in the common path.

The [deck replay](../tools/check_duelist.py) exercises eight download
cases, three mapped selections and nine explicit rows or story flag
combinations per link. Slots 2 and 3 enter at the overlay 21 call.
Direct probes of 0 and 1 distinguish the option destination. The replay
compares all 0x7E8 setup bytes, the profile, intermediate writes and
file requests. It uses real YDC data with controlled download, status,
text and flag responses. All 20 cases passed on 19 links and rejected
20 isolated bit changes in copies of `shift` memory. Save read failures
and the resulting names in a live duel remain untested.

## Duelist transfers

The last two functions in [duel_slot.c](../src/main/duel_slot.c) move
a [duelist and named deck](../include/duelist.h) between overlays and
the four setup slots. The getter reads the name language at setup +0xF8
with `ldrsb`. The output retains the low byte, including 0xFE.

| Start | Function | Bytes | Calls | Pointers |
| --- | --- | ---: | ---: | ---: |
| 0x02018BF8 | `DuelSetup_SetDuelist` | 252 | 6 | 14 |
| 0x02018CF4 | `DuelSetup_GetDuelist` | 264 | 7 | 14 |

[DuelistList_ScrollToPage and DuelistList_ApplySelection](../src/ov007/duelist_selection.c)
link 616 bytes in overlay 7. The first keeps the page inside a six-page
window. The second uses the [visible index](formats/save.md#how-a-list-selection-becomes-a-request).
Mode 1 selects a 0x140-byte download at context +0x11C plus the index
times 0x140. A zero count forces index zero. Other modes select an
opponent or a pair from the participant and deck index tables.
The [card edit](formats/save.md#change-one-card-for-the-duel-only)
runs only when importing a download with its own deck.

Both download branches
import the 12-byte identity, appearance, halfwords at +0x38 and +0x3A,
value and five weights. With bit 31 of the appearance set, the low
halfword selects the NPC name and the profile supplies the language.
Otherwise the name and language come from the record.

* At 0x0215ADF4 the caller passes the deck at record +0x64. This also
  imports 28 selectors, four options and byte +0x62.
* At 0x0215ADCC it passes NULL. The setter leaves those fields and the
  deck intact. After it returns, the caller copies 57 bytes starting at
  record +0x65 to setup +0x222, beyond the 21-byte source name field.
  It writes the language at setup +0x1E5. Both destinations belong to
  slot 1 even when the controlled input selects another slot.

At 0x02164D98 overlay 6 requests both outputs. The getter clears the
0x64-byte duelist, advances the generation counter, sets +0x5C to 1
and takes the deck language from the exported deck. Bytes +0x27,
+0x2F–0x33, +0x5D–0x61 and +0x63 stay zero. The name must fit in
21 bytes including the terminator. The 0xDC-byte deck retains its
destination padding at +0x19–0x1B. Overlay 6 then stores the duelist
at 0x02255978 and deck at 0x02255B08, each indexed by slot. Its copy
skips duelist byte +0x27 and includes the deck padding.

The [deck replay](../tools/check_duelist.py) runs the ARM caller fragments
with controlled records and NPC text. It checks all four slots, both name
sources and both deck branches on 19 links. It compares setup before and
after the separate label write, both outputs and the four rows of each
overlay table. It also checks the selector copy arguments because a
29th byte would be overwritten by the first option. All 14 single-bit
changes tested in separate copies of `shift` memory were detected.
The replay does not establish which slot values occur in a live session
or how the resulting names appear on screen.

## Starter decks and display names

At 0x0202E136, `Save_InitProfile` calls [Save_InitStarterDecks](../src/main/starter_decks.c).
The two calls to `Deck_Load` at 0x020198FC and 0x0201997E use literal
paths. The two 24-byte arrays occupy 0x020AABD8–0x020AAC08. Both names
come from game text 41. Language 6 falls back to 1. The byte at +0x18
in each [NamedDeck](../include/deck.h) is 0 for the first deck and 1
for the second. Its meaning beyond the [saved flag](dsd_fixes.md#21-starter-deck-profile-fields)
remains open.

| YDC path | Profile offset of deck data | Main | Side | Extra |
| --- | --- | ---: | ---: | ---: |
| `deck/RPG001_0_Syoki.ydc` | +0x108 | 40 | 15 | 4 |
| `deck/RPG002_0_Rd.ydc` | +0x1E4 | 40 | 15 | 4 |

The initializer pairs identical card IDs across all three sections.
For each ID it requests the larger of the two copy counts. The original
decks share 43 copies, so their 118 entries produce 75 calls to
`Card_AddCopies`. An in-memory test places a unique card first in the
second deck and varies multiplicities across sections. This catches a
skipped first entry that the original decks hide.
The [New Game check](formats/cards.md#change-a-starter-card) follows the
grants into the saved collection. A third copy of Gem-Knight Garnet in
the first deck increases the total to 76 while preserving Frostosaurus
in the second deck.

The three [name lookups](../src/main/duelist_name.c) at 0x02019ABC–0x02019B8C
resolve display text separately from the deck filenames. The wrapper
clears bit 31 before mapping the deck index to a participant. Indices
1 and 277 map to row 0, and 286–300 map to row 93. The participant
routine reads 16-bit IDs from 0x020AA7D4.

| Participant rows | Source |
| --- | --- |
| 2–112 | Game text. Flag 0x2798 substitutes row 70 for row 108. |
| 113–252, 278–279 | Card names |
| 0–1, 253–277 | Game text for IDs below 1,000, otherwise card names |
| 280 and above | Game text |

Team pairs 0–29 use consecutive text IDs from 0x129B. Pairs 30–48 use
the table at 0x020A9F54. Both ID tables still link from delinked data.
The two new units match 740 code bytes, 48 data bytes and 38 text relocations.

Run the [deck checks](#duelist-records) with Unicorn. The [starter replay](../tools/check_starter_decks.py)
enters profile initialization with the separate story reset disabled.
It checks both complete deck records for all eight language bit patterns,
including the reserved value 7. It supplies file bytes and a sample name,
stubs card database loading and records the grant requests. The name
checks cover 301 indices with both settings of bit 31 and the story
flag, all 49 teams and five controlled table edits. Rows 70 and 71
share ID 1402, so changing only row 70 distinguishes the substitution.
All 19 links passed. The replay caught 15 separate single-bit changes
in a copy of base RAM, including skipping the first card of the second
deck, selecting row 71 and changing the team table boundary.
The test observes text bank calls. Displayed strings and the final
collection after saving in game remain unverified.

## Duelist colors

The three [color functions](../src/main/duelist_color.c) at
0x02019B8C–0x02019CA4 add 280 bytes and five text relocations.
The [four tables](../src/main/duelist_tables.c) at 0x0209B6A0–0x0209B760
link separately. The [deck list](../src/main/deck_list.c) reads the outer
two. Each inner table holds two rows of 13 colors.

Overlay 13 calls the two readers at 0x0214EAE0 and 0x0214EAFC when
setting [profile colors](formats/save.md#new-game-profile-fields). Index zero returns
0x4210. Other indices select column `index - 1` in the gender row
without a bounds check. The preview wrappers at 0x02151688 and
0x021516E4 take the first and third part indices from separate bytes.
A nonzero word at +12 overrides the first. The exact role of the third
part remains open.

Overlay 21 builds the [LP bar palette](formats/ntbg.md#lp-bar-palette)
at 0x02159330 and 0x02159440. Inputs 0 and 1 select the profile color
at +0x58. Input 2 selects the duelist color at 0x020B8FD8 + 0x38.
The NPC flag skips the gradient. For each five-bit channel `c`, main
writes six shades `c * i / 5` for i from 0 to 5. With integer division
and `d = (31 - c) / 2`, the last two shades are `c + d / 2` and `c + d`.
Bit 15 contributes to none of the channels.

Run `python tools/check_transition.py build/eur` with Unicorn installed.
The [color replay](../tools/check_duelist_colors.py) checks 168 previews
at the calls into overlay 1, including both genders, indices 0–13 and
distinct probe colors for otherwise identical entries. It also checks
100 gradients and 40 one- and two-player calls with the decoded LP bar.
It intercepts file and heap operations and compares the entire destination
and its guards. The resulting pixels still need checking in a duel.

## Deck participants and opponent status

The [participant switches](../src/main/deck_participants.c) and
[status readers](../src/main/opponent_status.c) link six functions
from C at 0x02019CA4–0x0201AF1C. They cover 4,726 code bytes, two
alignment bytes and 24 text relocations. The second unit also owns
the 24-byte path at 0x020AAC08. The report's code total grew by 20
bytes when the [five final literals](dsd_fixes.md#23-participant-switches)
were included in the first function.

Edit the [shared list](../src/main/deck_participants.inc) in deck order.
`PARTICIPANT` defines both directions. `DECK_ALIAS` defines just the
forward case. Keep the explicit zero entry and the separate alias
cases to reproduce both switch tables. The last 15 rows all select
participant 227, whose canonical row is 93. The status reader can
still fetch these rows by explicit index.

Overlay 21 calls `DeckList_ResolvePortrait` at ten sites. At 0x02158C80
the caller clears bit 31 before looking up the base NPC ID. The wrapper
leaves unmarked values alone. For marked values it maps the index,
takes the participant ID modulo 1,000 and restores the mark.

Run the [opponent replay](../tools/check_opponents.py) with Unicorn.
It checks both portrait paths for 301 rows, out-of-range values and
the [status records](formats/opponents.md#lookup-paths). The optional
scan checks the reverse switch for all 65,536 unsigned halfwords.

```sh
python tools/check_opponents.py build/eur build/eur/shift-ov003 --scan-ids
```

## Mode 5 target cards

The [312-byte switch](../src/main/duel_target.c) at 0x0201AF98–0x0201B0D0
has no relocations. Indices 0 through 9 use a relative jump table.
Another 13 indices between 35 and 69 select individual literals.
All other inputs return zero. The [card constants](../include/card.h)
come from the English name table via the internal ID and name offset
in `bin2.pac`. For example, index 0 selects Master of Oz (0x17EF)
and index 9 selects Blue-Eyes White Dragon (0xFA7).

The callback at 0x021457EC points to the 512-byte ARM routine at
0x0214C71C in overlay 3. It compares the input side with bit 0 at
0x02299114 +4. For a matching side and mode 5, 0x0214C7CC passes
game state +0xB88 to the switch. If `Card_IsSameName` accepts the
input card and target, the routine increments 0x022943F8 +0xF8.

The [linked test](../tools/check_link_duel.py) checks all byte indices,
−1 and both signed 32-bit extremes. It runs the overlay handler up to
the race and attribute checks, including a match with artwork 0xF09,
a different card, an unmapped index, another mode and the opposite
side. Twelve single-bit changes in private copies of `shift-ov003`
failed the link and target tests. The counter's later use remains open.

## Deck limits

The [selector](../src/main/deck_limit_selection.c) at 0x0201B0D0 packs
the saved-list bit from `gSaveProfile + 0x23F4` and the index from
`gLimitSelection + 0x19` into one byte. Bits 1–7 hold the index.
The [validator](../src/main/deck_limits.c) at 0x0201B0F0 accepts that
byte directly. The two complete Thumb units match 32 and 440 bytes
with three and twelve text relocations respectively.

The [deck](../include/deck.h) needs 40–60 main cards and at most 15
each in extra and side. For a positive limit, each main or extra card
counts earlier copies in its own section. A side card counts all main
and extra cards as well as earlier side cards. `Card_IsSameName` includes
alternate artwork and cards that share a name. The validator rejects
tokens even when [list flag bit 1](formats/cards.md#forbidden-and-limited-lists)
allows one forbidden card. All three sections share that single allowance.

The [replay](../tools/check_deck_limits.py) runs 51 direct cases and
checks that the input deck stays intact. These include the size boundaries,
limits from zero to three, mixed sections and a cached saved list.
The [overlay 6 callers](shift.md#deck-checks-in-overlay-6) also exercise
selection and error handling. These checks cover list restrictions.
They do not establish which card types the editor allows in each section.

## Save variables

The [three routines](../src/main/save_variables.c) occupy 0x0201B2A8–0x0201B400.
The 344-byte section contains 342 bytes of functions and two alignment
bytes. The call at 0x0202E3EC in `Save_InitProfile` reaches a single
`bx lr`. The name `Save_InitVariables` reflects its position in that
sequence. It leaves both save buffers untouched in BYYP.

The setter at 0x0201B2AC and getter at 0x0201B36C each have one absolute
relocation to each [save buffer](../include/save.h), all with zero addends.

| IDs | Location | Accepted writes |
| --- | --- | --- |
| 0–79 | Story +0x24, signed halfwords | −32767 through 32767 |
| 10000–11279 | Story +0xC4, least significant bit first | 0 or 1 |
| 20000–20249 | Profile +0x288C, least significant bit first | 0 or 1 |

The getter sign-extends a stored 0x8000 to −32768. The setter rejects that
value before narrowing. Other IDs read as zero and ignore writes.
Profile initialization sets story flag 10200 when it creates the story
section. Appearance initialization sets 10878. The [story duel indices](../src/main/story_duel.c)
at +0x36 and +0x54 share storage with variables 9 and 24.
The [memory replay](shift.md#save-variable-access) checks both access widths
and contents, including the six unused bits in the last profile flag byte.

## Display targets

The [five Thumb functions](../src/main/display_target.c) at
0x0201B400–0x0201B514 cover 276 bytes. The 19 relocations resolve to
`MIi_CpuClear16`, sixteen [background address helpers](arm9_main.md)
and two references to the same eight bytes of BSS at 0x02111154.

`Display_InitLoadTarget` clears the entire [0x28-byte target](../include/display_target.h)
and sets the map width and height to 32 tiles. At 0x0201B9B0 the choice
of screen block compares those two fields at +0x1C against 32 and
checks the X and Y coordinates against the same threshold.
The [logo loader](#overlay-2-startup-logos) initializes both targets
before assigning a file and selecting BG0 on the corresponding engine.

| Layer | Screen base | Character base |
| --- | --- | --- |
| 0–3 | Main BG0–3 map | Main BG0–3 tiles |
| 4 | Null | Main OBJ at 0x06400000 |
| 5–8 | Sub BG0–3 map | Sub BG0–3 tiles |
| 9 | Null | Sub OBJ at 0x06600000 |
| Other | Null | Null |

Only layers 4 and 9 store an OBJ mapping shift. Other layers ignore
writes and read as zero. The calls at 0x0201D0E0, 0x0201D1CE and
0x0201D424 add five to the returned shift before shifting an offset
right. The [display replay](shift.md#display-target-addresses) checks
the independent slots and the logo stage's value of two for both.

## NTBG block lookup

The [six Thumb functions](../src/main/ntbg.c) at 0x0201B514–0x0201B5E0
occupy 204 bytes. The two bytes of alignment after `Ntbg_FindBlock`
leave 202 bytes of code in the report. All five Thumb call relocations
target the lookup with addend −4. The [file header](../include/ntbg.h)
is also used by the palette gradient builder.

| Address | Function | Result |
| --- | --- | --- |
| 0x0201B514 | `Ntbg_FindBlock` | First matching block or null |
| 0x0201B56C | `Ntbg_GetPaletteSize` | Twice the PALT color count, zero if absent |
| 0x0201B588 | `Ntbg_GetMap` | BGDT +0x1C |
| 0x0201B598 | `Ntbg_GetBackgroundTiles` | After the map, aligned to four bytes |
| 0x0201B5B4 | `Ntbg_GetObjectTiles` | After the table at OBJD +0x20, aligned to four bytes |
| 0x0201B5D0 | `Ntbg_GetPalette` | PALT +0x0C |

Overlay 3 passes the palette and its byte count to
`Display_QueueOwnedObjExtPalette` just before 0x021697D0. Overlay 8
copies 0x480 bytes from the map with `MIi_CpuCopy16`. Main reads the
background tiles at 0x0201CC3E and looks up the map block at 0x0201CC48.
The [portrait loaders](#portrait-tiles-and-npc-ids) call the object
accessor at 0x02017D20 and 0x02017E42. See the [block tests](formats/ntbg.md#block-lookup)
for the return values on real and synthetic inputs.

## Palette and screen transfers

The [four Thumb functions](../src/main/display_ntbg.c) cover
0x0201B5E0–0x0201BA04. The object matches 1,058 code bytes and 34
relocations. Two alignment bytes follow the
last function. The calls at 0x0201C076 and
0x0201CBE2 pass a [load target](../include/display_target.h) and a
PALT block to `Display_LoadPalette`. It records the byte count in
`gLastPaletteSize` at 0x0211115C before flushing the source. The
cell loader at 0x0201D8CC owns this word. Overlay 10 reads
it alongside the tile size through the literals at 0x0214ED70–74.

The calls at 0x0201B90A and 0x0201B984 pass a whole map or a row
to `Display_CopyScreen`. A destination with any of bits 20–31 set
is a direct address for `MIi_CpuCopy16`. Otherwise the function
flushes the source and dispatches a byte offset to one of eight
[GX screen loaders](arm9_main.md). OBJ layers have no screen map.

At 0x0201B7A0, `Display_CopyBackgroundMap` prepares [BGDT entries](formats/ntbg.md#background-map-transfers)
before either call. The six relocations in this function cover allocation,
cache flush, unsigned division, both transfers and release. A separate
loop counter in each branch reproduced the register allocation with
mwcc. At 0x0201B9B0, `Display_GetScreenBlockOffset` returns the byte
offset of the 32×32 block containing the supplied coordinates. Both
functions have four call sites in the BGDT handler at
0x0201BA04. See the [transfer tests](shift.md#palette-and-screen-copies)
for destination bounds, extended banks and shifted links.

## NTBG graphics loading

The [next five Thumb functions](../src/main/display_graphics.c) cover
0x0201BA04–0x0201C1BC, including the [texture loader](#nttx-texture-loading).
The object matches 1,974 code bytes, two bytes of alignment after the
clear routine and 50 text relocations. The handlers access
`gLastTileSize` at 0x02111160 directly. Both size words are defined
in the [cell unit](#cell-resources-and-palette-uploads).

* `Display_LoadBackground` splits a [crop](formats/ntbg.md#background-map-transfers)
  at 32-tile seams before dispatching tile data. The source is writable
  on the alternate path. Declaring it const also let mwcc reuse a mode
  read where the game reloads it after updating the target.
* `Display_Clear4bppRect` at 0x0201BE9C clears packed pixels in a buffer
  32 tiles wide. Overlay 8 calls it at 0x0215EAF4 and 0x0215ED10 with
  X = 232 and width 24. It steps by two pixels. With synthetic X = 6
  and width 3 it clears four pixels, while X = 7 and width 5 clears four.
* `Display_LoadObject` at 0x0201BF58 records the [object table](formats/ntbg.md#objd-tiles)
  before deciding whether to transfer its tiles.
* `Display_LoadGraphics` at 0x0201C03C skips unrecognized blocks and
  calls `DC_StoreAll` after the default walk. Bit 16 at target +0x1C
  delegates to [Display_LoadExpandedGraphics](#ntbg-tile-expansion).

## NTBG tile expansion

The [alternate loader and its two tile writers](../src/main/display_expand.c)
cover 0x0201C1BC–0x0201CCD8. All 2,844 code bytes, 800 data bytes
and 20 text relocations match. Twelve relocations are calls. The other
eight point to the following tables in writable data.

| Address | Table | Use |
| --- | --- | --- |
| 0x020AAC30 | `sPaletteBits[16]` | Duplicate a palette number in both high nibbles |
| 0x020AAC50 | `sOpaqueIndex[256]` | Map the first color of each palette to transparent zero |
| 0x020AAD50 | `sExpandedPairs[256]` | Split each packed byte into two pixel indices |

The last table contains [values that resemble pointers](dsd_fixes.md#15-sound-work-buffer).
The calls at 0x0201CC80 and 0x0201CC9A select the writer with or
without a screen map. Both unroll sixteen word stores for each
[expanded tile](formats/ntbg.md#alternate-background-loading).

## Tile copies and cell animation

The fourth function in [display_expand.c](../src/main/display_expand.c),
`Display_CopyTileRect` at 0x0201CCD8, adds 956 bytes, six relocations
and a 16-byte [shift table](dsd_fixes.md#tile-copy-table). All 18 call
sites are in overlay 3. At 0x02150AA8 and 0x02150AF8 the caller copies
4-bit tiles 15 and 17 to x = 4 and 12 in a four-column OBJ buffer.
At 0x0218949C it selects 8-bit pixels and starts at y = 15.

The source row is always four or eight bytes. The two source dimensions
and destination height do not limit the copy. A single scratch allocation
serves all rows. At the right edge, the function skips stores into the
next tile but can still read a partial final word there. In 4-bit mode,
a nonzero source index enables color replacement. Of the pixels preceding
x in the first halfword, only the one immediately before x survives when
x modulo eight is 1 or 3. At other offsets all preceding nibbles in that
halfword clear. The trailing pixels retain their original values.

[display_cell.c](../src/main/display_cell.c) starts with 18 functions
at 0x0201D094–0x0201D7EC. They contribute 1,858 code bytes, 22 alignment bytes and
51 relocations. The empty entry point precedes the animation controls.
The allocator at 0x0201D974 in the same unit initializes
one 0x58-byte player per sequence through the [G2D library](arm9_main.md#sdk).
The active flag, frame clock and sequence pointer are at +0x0C, +0x10 and
+0x1C. A valid frame selection resets the clock and updates the cell at +0x30.

`Display_DrawCell` stages up to 128 objects at 0x02111168. It prepends
them in reverse to preserve source order in the [sprite list](#sprite-buffers).
Each six-byte copy leaves the affine halfword intact. Tile offsets use
32 bytes shifted by the engine's OBJ setting. Palette offsets below 512
use 32-byte banks and larger offsets use 512-byte banks. Callers need
a nonempty cell and enough free sprites for the returned head to be valid.
The two related paths also use this buffer and reverse insertion order.

* `Display_DrawCellAnimation` at 0x0201D1B4 has 48 incoming references.
  It gets the current [frame value](formats/nanr.md#frame-values) and
  resets the player's transform at +0x3C. With a caller matrix it writes
  an identity matrix to the [affine slot](#sprite-buffers). For a rotation
  frame it replaces that matrix with the caller matrix times the frame
  rotation scaled by the reciprocal X and Y factors. It rounds the original
  signed object Y plus the 20.12 position before clipping. Only values
  from −63 through 191 pass. Frame translation affects the submitted
  coordinates after clipping. The return value requires a surviving object.
* `Display_DrawCellClipped` at 0x0201D410 has 51 incoming references.
  G2D starts at the origin. A negative X offset clips strictly to the
  left of minus the object's width. A nonnegative offset clips at 256,
  or 768 for an X coordinate encoded in the upper half of the 9-bit range.
  The accepted positions wrap at 512 horizontally and 256 vertically.
  With a nonempty cell, the return value points to object zero in the
  staging buffer if clipped, or to its allocated sprite otherwise.

Seven wrappers at 0x0201D6B8–0x0201D7EC call `File_Load(path, 4, 0)`.
The [unpackers](arm9_main.md#sdk) write a pointer into the allocation,
which the caller retains on success. A missing file leaves the output
untouched. A missing block clears the output and frees the allocation.
The [character loaders](formats/ncgr.md#layout) for tiled and bitmap
graphics share the same reader. See the [linked execution checks](shift.md#tile-copies-and-cells).

## Cell resources and palette uploads

The full [cell unit](../src/main/display_cell.c) spans
0x0201D094–0x0201D9B4. Its 22 functions match 2,312 code bytes,
24 alignment bytes, 85 text relocations and 1,036 bytes of BSS.
The [overlay 38 replay](shift.md#item-graphics-in-overlay-38) checks
one caller against the linked game and library code.

| Address | Function | Calls to this entry | Behavior |
| --- | --- | ---: | --- |
| 0x0201D7EC | `Display_UploadCellPalette` | 1 | Flush the requested range, transfer to texture memory or one OBJ engine and record the location in the palette proxy. |
| 0x0201D8AC | `Display_FreeCellResources` | 93 | Free the player array and each non-null file handle. The caller owns the slots that hold those handles. |
| 0x0201D8CC | `Display_LoadCellResources` | 109 | Initialize both proxies, load the paired banks and process tile and palette paths independently. |

The ten arguments at the call at 0x0214F318 include three output
pointers, two byte offsets, a VRAM selector, four [paths](../include/display_cell.h)
passed together, an extended flag, a signed palette byte count and a
pair of file handles. With both bank paths present the loader retains
the NCER and NANR allocations for the cell players. It assumes the
requested files can be unpacked. The [NCGR](formats/ncgr.md#layout)
and [NCLR](formats/nclr.md#ttlp) files are freed immediately after use.

The cell code addresses three words through the literals at 0x0201D8A8
and 0x0201D970. The first two hold the full palette and tile sizes at
0x0211115C and 0x02111160. The third, `gWaitForCellPalette` at
0x02111164, controls a VBlank wait before texture or extended OBJ
palette transfers. Overlay 38 sets it through the literal at 0x0214F378.
Ordinary OBJ palette transfers skip the wait. The [compiler notes](toolchain.md#cell-transfer-state)
explain how the three words and the OAM buffer share this unit.

## Save and Wi-Fi notices

The eight functions in [save_notice.c](../src/main/save_notice.c)
at 0x0201DC34–0x0201E08C match 1,112 bytes and 76 text relocations.
The shared drawer at 0x0201D9B4 still has a [tile pointer reload
difference](toolchain.md#save-notice-display-helpers). Its 640 bytes
separate this unit from the [cell unit](#cell-resources-and-palette-uploads).

| Entry | Caller or condition | Behavior |
| --- | --- | --- |
| 0x0201DC34 | Both drawing paths | Select the screen with bit 15 of POWCNT1. |
| 0x0201DC4C, 0x0201DC78 | Main and sub BG1 | Preserve priority and mosaic (mask 0x43) while setting size, color mode, screen base, character base and palette slot. |
| 0x0201DCA4, 0x0201DCC4 | Read and write failures | Show GAME message 801 or 804, request cue 0x08F00004, clean up the link and run tasks indefinitely. |
| 0x0201DCE4 | Signature error or corrupt profile | Show 806, wait 3,000 ms and write the signature. A nonzero result enters the fatal write path. Otherwise invalidate the backup, show 805 and accept a new A press or tap. |
| 0x0201DD54 | `Game_Init` with status 3 | Draw 1614 in an eight-line area, accept a new A press or tap, then wait for all buttons and contact to clear. |
| 0x0201DDE4 | `Save_InitLanguage` with status 3 | Draw 1614 in a [three-row area](shift.md#move-the-profile-wi-fi-notice), poll A directly and run tasks while waiting. |

The first two input loops use the [button masks](dsd_fixes.md#6-struct-fields-with-their-own-symbol-folded-back-into-the-struct-verified)
written by `Buttons_Update` at 0x02014EFC. It suppresses down when up
is pressed, right when left is pressed and all keys with the lid closed.
The direct poll at 0x0201DDE4 also resolves opposite directions, but
tests A before testing the lid. Both Wi-Fi paths have a
[controlled replay](shift.md#save-notice-input-and-display).

`Task_RunFrame` at 0x02009954 activates pending tasks, visits twelve
groups at a stride of 0x64 and drains the [retirement list](arm9_main.md#frame-task-manager).
`Link_Cleanup` at 0x020104D0 checks the same selector as `Link_GetMode`
and calls 0x0200FB40 and 0x0201481C for mode 2. The ARM sound call at
0x02033B5C is also used by [the sound timer](#sound-initialization-and-timer).
The exact sound API remains open.

## Script backgrounds

The type 4 entries in [script.c](../src/main/script.c) own backgrounds
on both 2D engines. The table at 0x020AB380 supplies eight slots by
default. Each occupies 0xE4 bytes, starting with the 0x68-byte
[common object](../include/script.h). The local pool at 0x02111568
holds a pointer and a count. Creation checks the command pointer for
the first free slot and returns null when all slots are in use.

| Range | Code bytes | Text relocations | Implementation |
| --- | ---: | ---: | --- |
| 0x0201E08C–0x0201E678 | 1,512 | 43 | [Pool, commands and drawing](../src/main/script_bg.c), six functions with four additional alignment bytes and eight bytes of BSS |
| 0x0201E678–0x0201EA48 | 976 | 9 | Original configuration function |
| 0x0201EA48–0x0201ECF4 | 684 | 18 | [Release, file requests and display](../src/main/script_bg_load.c), six functions |
| 0x0201ECF4–0x0201EF98 | 676 | 15 | [Brightness setup and palette interpolation](../src/main/script_bg_load.c), two functions |

`ScriptBg_Run` delegates common commands to `ScriptObject_Run`. Of the
14 additional commands, 0x80 and 0x81 index a table of 0x24-byte
descriptors. The second applies separate character and palette offsets
to a copy. Command 0x82 still reads the original descriptor for each
new offset. The sentinel 0x80000000 leaves that field unchanged.

`ScriptBg_Configure` preserves the common object and layer across the
clear. It selects two screen blocks per layer and starts characters at
block one. With flag 2 the upper bits of the byte offset select extra
16 KiB blocks and the target retains the remainder. The first BG control
write keeps bits 0, 1 and 6. The next replaces the priority with zero.
For main BG0 and BG1 the halfword at 0x0213E272 must equal 0x20 to use
slots 0 and 1. Other values select slots 2 and 3. Sub BG0 and BG1 always
use the upper slots. Bit 13 and the palette slot in the load target
come from separate tests. See [the compiler comparison](toolchain.md#script-background-control-writes).

Command 0x4E selects a direct image name, an indexed name or a word
from `sScriptState + 0x10B4`. This last table also supplies type 3
textures. A queued type 1 load uses the embedded target at +0x90.
Command 0x71 waits for the completion callback to clear bit 4 at
+0xE2. Release via 0x83 cancels a pending callback, hides the plane
and frees the track and saved palette. It leaves the command pointer
intact. Deletion frees the slot by clearing this pointer.

The [linked replay](shift.md#script-backgrounds-on-both-engines) checks
these differences with the real dispatcher and request ring. Only the
register configuration at 0x0201E678 still uses the original object.
Backgrounds and sprites share the [RGB555 calculation](../include/script_palette.h).
Each component moves toward white for positive brightness or black for
negative brightness. The loop rounds down the peak before interpolating
the current frame. A negative duration frees the cached colors. A zero
duration applies frame one of a two-frame pulse once.

## Script sprites

Type 5 in [the object list](../src/main/script.c) selects a
[ScriptSprite](../include/script_sprite.h). The table at 0x020AB380
defaults to 128 entries of 0x138 bytes. The pointer and signed count at
0x02111570 occupy eight bytes of BSS. A null command pointer marks a
free slot. Creation clears the whole slot before installing its script.

One [translation unit](../src/main/script_sprite.c) now links all 21
functions and 157 text relocations from C. Its 4,876 bytes of text
include eight bytes of alignment. Objdiff counts 4,868 code bytes.
The former pool and loader units share setup and cleanup code.

| Range | Code bytes | Relocations | Implementation |
| --- | ---: | ---: | --- |
| 0x0201EF98–0x0201F90C | 2,420 | 85 | [Pool, interpreter, draw dispatch and single OBJ setup and release](../src/main/script_sprite.c) |
| 0x0201F90C–0x0201FA18 | 268 | 4 | Single OBJ drawing |
| 0x0201FA18–0x0201FF4C | 1,324 | 43 | Load queue, animated cells and palette upload |
| 0x0201FF4C–0x020202A4 | 856 | 25 | Brightness setup and palette interpolation |

The [type 5 command list](../include/script.h) covers 22 opcodes.
The interpreter reads a descriptor index from the low operand of
0x90–0x94. Words are numbered from zero. Word 1 points to an array of 0x24-byte entries.

| Command | Effect |
| --- | --- |
| 0x90, 0x91 | Configure a single OBJ. The second form adds tile and palette offsets to a temporary descriptor. |
| 0x92, 0x93 | Load the cell and animation banks. Flag 2 skips tile and palette loads. The second form accepts the same offset adjustments as 0x91. |
| 0x94 | A nonnegative signed low halfword in word 2 selects another type 5 object as the bank owner. A negative value loads new resources. |
| 0x95 | Adjust offsets relative to the original descriptor. The value 0x80000000 leaves the corresponding offset unchanged. |
| 0x96 | Cancel a pending callback and release the current resources. The interpreter advances one word. |
| 0x9E, 0x9F | Set frame, pause and loop flags or change the cell mask. A negative index selects all players. |
| 0x6F | Wait for loading to finish and fill a palette range. Word 1 is a byte offset and word 2 counts 16-bit colors. |

The cell state holds 24 pause values at +0xA4, 24 flag halfwords at +0xD4
and a mask at +0x104. Tick and draw both honor the count and mask.
A paused player still draws. When playback stops, bit 0 of its flags
restarts frame zero. A clear bit holds the final frame.

Bit 2 at +0x136 selects the layout at +0x90. A single OBJ has a
frame number and a load target at +0x94. Animated cells use two
bank pointers, a player array and two optional file allocations.
The path through 0x0201FBD0 can borrow banks from another type 5 object
while allocating its own players. Release frees the players and any
owned files on the cell path. Both paths release the movement slot
and saved palette. Command 0x96 can release resources while keeping
the script alive. Deletion also clears the command pointer.

The [graphics table](dsd_fixes.md#script-sprite-path-formats) at
0x020AAF50 holds twelve width/height pairs, six formats and the
`/card24/` prefix. Drawing centers the OBJ using the selected pair.
The frame stride depends on the number of 8×8 tiles and the color depth.
Tile indices use 128-byte units. The palette index uses 32-byte units
for 16 colors and 512-byte units for 256 colors.

The [two-screen replay](shift.md#script-sprites-on-both-engines)
checks item graphics and the release commands in overlay 8. For single
OBJs, the brightness code reads NTBG colors from either a card picture
or a named file. It keeps the original colors for later frames.
Animated cells use the NCLR path instead.

## NTTX texture loading

`Display_LoadTexture` at 0x0201C0B4 contributes 264 bytes and eleven
calls to cache and GX routines. The two main callers use the same
argument order for a type 0 request.

| Caller | Call site | File | Texture offset | Palette offset |
| --- | --- | --- | --- | --- |
| `Display_RunNextTransfer` | 0x020154F8 | +0x04 | +0x0C | +0x10 |
| `ScriptLoad_RunNext` | 0x02025C7C | +0x38 | +0x24 | +0x28 |

Each offset is relative to the start of its queue entry. A negative
destination skips just that transfer. The loader walks the declared
blocks, flushes each enabled payload and returns zero. The caller
releases the file and clears the handle. The [queue replay](formats/ntbg.md#texture-transfers)
checks the contents of both texture planes for format 5.

## Duel track selection

Overlay 3 stores the selected track at 0x022943F8 + 0x128. The
[timeout replay](shift.md#duel-timeout-notices) probes 0x02142444
using both local sides. The selector subtracts local LP from opposing
LP, reading the two records at 0x0229AC94 with stride 0xB3C. In mode 1
with guard 0x0000FFFF the result depends on the previous track.

| Previous track | Select 17 at or below | Select 18 at or above |
| --- | --- | --- |
| 17 | −1,000 | +3,000 |
| 18 | −3,000 | +1,000 |
| Other | −3,000 | +3,000 |

Between the thresholds the result is the configured track at
`gGameState + 0xBCC`. The helper at 0x02142540 returns 1 for track
17, −1 for 18 and zero otherwise. A different guard, including
0x0001FFFF, selects 18. Mode 2 also selects 18. Modes 8–12 return
the configured track before reading LP.

## Overlay 3 phase display

The [phase replay](shift.md#phase-display-notifications) and
[file table setup](shift.md#duel-file-tables) identify 35 game functions
covering 25,980 bytes. They remain delinked.

| Range | Evidence |
| --- | --- |
| 0x0219C99C–0x0219CA28, 0x02148AA0–0x0214B488, 0x02195598–0x021958EC | The Thumb notification handler calls the ARM dispatcher, which checks the tutorial index before acting on the notification. |
| 0x0214B490–0x0214C040, 0x02185518–0x021855FC, 0x02185690–0x02185D18 | Case 5 checks the active banner and player display. The player change handler also tests the four-slot flag. The update decreases both counters. |
| 0x02184A88–0x02184B2C, 0x02184BDC–0x02184C70 | The setter stores the current and previous phases and copies the new name to sub OBJ memory. |
| 0x02168644–0x021688DC, 0x021607F8–0x02160FCC | State 4 dispatches the phase banner initializer and animation. Only battle phase requests sound 95 on the two paths tested. |
| 0x02160FCC–0x02161764 | State 5 loads two localized maps and two windows. The [turn update](shift.md#turn-change-banner) blends their colors, moves both backgrounds and restores the display. |
| 0x02146718–0x02146784, 0x02194658–0x021947EC | The initializer builds two tables using four file and heap wrappers. Both banner requests call the wrapper at 0x0214673C through the live table. |
| 0x0218CF50–0x0218D324, 0x02183404–0x02183A08, 0x0214EDD0–0x0214EF30, 0x02169F60–0x0216A27C | Four graphics routines register pairs of callbacks during duel setup. Each pair references the same two live tables and writes a distinct pair of flags. |
| 0x0215FBC0–0x0215FBE4, 0x021637AC–0x02163808, 0x0216E690–0x0216E718 | The banner exit clears its state and restores the chain animation graphics after the background. |

## Overlay 0 display effects

The [first ten functions](../src/ov000/effects.c) link from C and cover
1,252 code bytes and 92 bytes of BSS. All 15 relocations match by site,
type, destination and addend. The state contains two 44-byte engine
records and [one shared fade word](dsd_fixes.md#12-overlay-0-display-state).
Startup calls the reset at 0x02151BC0 and starts a fade at 0x02152250.

The next function, `Display_ApplyEffects` at 0x02141BE4, remains delinked.
It calls the fade update, walks both records and writes the game's
brightness fields at 0x020B9130 and 0x020B9132 before calling the SDK
master brightness routine. It passes each dirty window to the writer
at 0x0214173C. The range ends before the separate code at 0x02142034.

The [CPU test](../tools/check_transition.py) checks the reset boundary,
both window slots on each engine, truncation of signed coordinates,
preservation of alpha blending and both directions of a 16-frame fade.
The first update runs inside `Display_StartFade`. Each update uses the
remaining amount before subtracting the rounded step. These tests inspect
memory and registers without rendering frames.

## Overlay 0 Flash file callbacks

The [two callbacks](../src/ov000/flash_file.c) at the end of the text
section link from C. Both functions match across 180 bytes and all 11
relocations. The two string literals start at 0x0214636C and 0x02146370.
The linker aligns each input to four bytes and the section end to 32.
The resulting 20 bytes match the ROM, including 12 trailing alignment
bytes. Objdiff compares the unpadded data separately.

The texture path at 0x02144D78 replaces hyphens with underscores and
appends `.ntf`. It calls 0x02144D48, which can delegate to
`Flash_LoadFile`. If the name exists, the callback loads it unchanged.
Otherwise it inserts `LZ` after the first dot, unless the dot is the
first character. Both calls pass alignment −4 and group 0. Keep paths
short enough for the 64-byte buffer after expansion, including the
terminator. Missing files need an extension because the original code
uses the byte after the separator without checking for a missing dot.

The [CPU test](../tools/check_transition.py) substitutes the existence
check, loader and heap release. It runs the linked string functions on
five synthetic paths, including a leading dot, multiple dots and a
63-byte result. This checks callback behavior without playing a movie.
Assertions in the intervening code name `ds_flash.cpp` and
`ds_flash_texture.cpp`. Its ownership remains open.

## Overlay 2 startup logos

The pointer at 0x02015FC8 in main selects [Startup_RunStages](../src/ov002/startup.c)
at 0x021522F4. It clears the word at 0x020B7CA4, whose meaning remains
open, and indexes a writable table at 0x02152364. A nonzero return advances
the stage. The dispatcher itself returns zero.

| Index | Address | Evidence |
| ---: | --- | --- |
| 0 | 0x02151B00 | Initializes both displays and allocates buffers for selectors 1 and 2. |
| 1 | 0x02151E84 | Calls the logo loader and enables backgrounds. |
| 2 | 0x02151F54 | Updates the logo sequence. One branch loads cards and the save, then tests `Save_HasProfile` to choose between two transition requests. |
| 3 | 0x021522D0 | Releases both display buffers and the transition heap groups, then returns one. |
| 4 | Null | Requests overlay 16 with no second overlay. The callback shares its original address with stage 0. |

Stages 1 and 2 call `Startup_LoadLogoPair` at 0x02151D10. It copies
the 96-byte path table at 0x02152400, then selects a row by region.
Regions 1 and 2 use row 1 and region 3 uses row 2. Both rows start with
Nintendo and Konami and have two unused pairs. Region 0 and the default
case use row 0, which adds a CESA notice at the start and a dual-screen
pair at the end. When present, the second path loads first on layer 0.
The first path always loads on layer 5. Each target is released before
loading the next file.

All six functions link from C and account for 2,136 bytes of code. All 122
relocations agree by position, type, destination and addend after section
alignment and resolving the BSS base to `gStartupLogos`. The loader
contributes 12 code relocations and the path table adds 24 data pointers.
Stage 0 contributes 29 relocations in 528 bytes.

`Startup_InitDisplays` starts with pair 1 only when 0x02011B84 returns
true and the region is zero. It maps banks A–I to LCDC, clears 0xA4000
bytes and disables the mapping. Each OAM clear repeats the word 192,
placing sprites below the visible area. Both palettes start at zero.
Overlay 0's `Display_ResetEffects` at 0x02141700 clears 0x5C bytes at
0x02146380 and disables windows on both engines. The startup code hides
the planes, darkens BG0 and resets both master brightness registers.
It then assigns banks A and B to the main background and objects,
C and D to their sub-screen counterparts, and allocates both sprite
buffers. The GX calls remain in the [SDK objects](arm9_main.md).

Objdiff reports the 20-byte stage table as part of the larger data
section. Its matched-data count excludes this section because the
object comparison also covers alignment gaps. The linked
288-byte data section, including the original stage table at offset 4,
matches byte for byte. The 16-byte state occupies a 32-byte aligned BSS
range. See [compiler and linker layout](toolchain.md#data-verified-with-dsi12p1-and-the-flags-above).

The logo state at 0x02152480 holds the skip flag followed by a 12-byte
sequence. Stage 0 clears only the sequence. Its three words hold the
phase (low byte), frame and pair index (low byte). Stage 2 fades both
screens from −16 to 0 over frames 0–30, then back to −16 over 90–120.
Region zero uses four pairs and delays the first fade-out by 300 frames.
Other regions use two pairs. A skip on pair 3 can enter phase 10, which
waits for the fade to finish.

When 0x02011B84 returns true after a pair change, stage 2 takes an
early exit. It loads the card files and save, releases the card files
and checks for a profile. With a profile it writes 0x3004 at 0x020B8F3C
and a halfword of one at 0x020B8F36, then requests indices 7 and 18.
Without a profile it requests 28 and 31, reversing overlay 16's order.
The condition at 0x02011B84 tests Slot-2 metadata. It calls 0x02091F14
and then 0x02091EAC with ID 0x18. Both require 0x02091F6C to succeed.
The first also requires bit 0 of 0x02FFFC35 to be clear. The ID check at
0x02091ECC rejects module words 0 and 0xFFFF at 0x02FFFC30, then compares
bits 8–12 with 0x18. If bit 15 is clear, the three bytes at 0x02FFFC32
are alternatives. The [stage 0 test](shift.md#follow-the-transition-from-overlay-2-to-16)
exercises this logic with synthetic inputs. Which physical accessory
triggers the branch in play remains open.

The [callback setter](../src/main/overlay_callbacks.c) resets four words
starting at `gDuelSetup + 0x64`. The first is the stage index that overlay 2
reads through `gGameState + 0xB64`. Both address 0x020B87F0 in BYYP.
Keep the two symbols 0xB00 bytes apart when changing the BSS layout.
The other three words have no established meaning yet.

## Main frame helpers

The [setter at 0x020150AC](../src/main/overlay_callbacks.c) masks VBlank,
writes `gGameState + 0x10` and enables VBlank even if it was initially off.
With `drainQueues` at +0x1C clear, [`Game_ProcessFrameQueues`](shift.md#frame-queue-processing)
at 0x020161A8 polls VCOUNT at 0x04000006. On lines 191 through 199
it calls this slot if present.
A nonzero return sets `gFrameState.transferIndex` to 51 and ends the loop.
A zero return allows queued work to run. The call at 0x020162B4 passes
the addresses of the transfer index and texture count at offsets 0 and 4.
Overlay 21 installs 0x02151BAC at 0x0215224C
for texture and palette transfers and clears the slot at 0x02152654.

The [display reset](../src/main/display_reset.c) returns eleven VRAM bank
assignments to LCDC, leaving ARM7's mask intact. The SDK wrappers remain
delinked. The [array helpers](../src/main/array.c) follow at 0x02015134.
Their 312 bytes link from C, including the [binary search](#sorted-array-search),
adjacent duplicate removal and the population count.

The [texture load wrappers](../src/main/texture_load.c) at 0x0201526C
and 0x020152B0 sample VCOUNT once. On lines 192 through 204 inclusive
they go straight to the corresponding GX routine. Otherwise they call
`Sound_Update` and 0x02052F50, add the pending frames at +0x28 to the save
profile's frame count and clear +0x14 and +0x28. They also store the
previous pending count minus one at +0x2C and increment +0x38.

The [transfer queue](../src/main/display_transfer.c) occupies 51 records
of 0x24 bytes at `gGameState + 0x14E0`. The three extended palette producers
use slots 3–50 and call `OS_Terminate` if full. The consumer at 0x020154B4
skips empty slots and unknown kinds. It handles one request per successful
call. Cancellation releases the same resources but never sets the completion flag.

| Kind | Transfer | Release | Cursor after success |
| --- | --- | --- | --- |
| 0 | File passed to [Display_LoadTexture](#nttx-texture-loading) | `File_Free(source)` | Next slot |
| 1 | Texture palette | None | Next slot |
| 2 | Texture | `File_Free(allocation)` if a completion flag is present | Next slot, increment texture count |
| 3, 4 | Extended OBJ, BG palette respectively | `Heap_Free(allocation)` if present | Same slot, now empty |

The two [gradient writers](../src/main/display_gradient.c) at 0x02015674
and 0x0201575C replace colors 224–255. For each five-bit channel `c`,
positions 0–26 use `floor(c * i / 26)`. The five highlights add
`floor(floor((31 - c) / 2) * j / 4)` for `j` from 1 through 5.
The first writer takes a palette pointer. The second skips the NTBG header
and 12-byte PALT header, resets the sub OBJ extended palette bank before
writing and assigns bank I afterwards. See the [duel file selection](formats/ntbg.md#edit-colors).

Across these six units, all 109 relocations agree on offset, type, target
and addend.

## Sorted array search

[`Array_FindFirst`](../src/main/array.c) at 0x02015134 takes a key,
a sorted array, a 16-bit count and stride, and a comparator. The caller
must supply at least one record because the first probe precedes the
bounds check. The comparator receives the key first.

On equality the routine walks back to the first equal record. It returns
that index and writes it to `gGameState.lastSearchMidpoint` at +0x24.
On a miss it returns the count and saves the last midpoint. For the
three-byte rows `aaa aaa aaa ccc eee eee ggg`, searching for `eee`
probes indices 3, 5, 4 and 3, then returns and stores 4. Searching for
`bbb` probes 3, 1 and 2, returns 7 and stores 2.

The backward scan uses a separate index and decrements it when updating
the entry pointer. This reproduces the repeated address calculation at
0x0201516C. The 128-byte function has one relocation to `gGameState`
at +0x7C. The following duplicate remover calls `MI_CpuCopy8` at unit
offset +0xB4.

## Sprite buffers

The nine [sprite functions](../src/main/display_sprites.c) run from
0x02015854 to 0x02015A28. Their 464 code bytes and four alignment bytes
reproduce the original text section. All 23 relocations agree, including
two references to the start of the eight-byte BSS (`sDisplayBuffers`
at 0x020B6A28). The SDK transfer and cache routines remain delinked.

Each screen has a 0xA4C-byte buffer. The first 0x400 bytes mirror OAM.
The next 128 records have a 12-byte stride. A count at +0xA00 and
32 signed list heads at +0xA02 track the queue. Allocation prepends
the new record to its bucket. A full queue returns a null pointer.
The flush walks buckets 0 through 31 and emits the most recent record
first within each bucket. Clearing resets the heads to −1 and repeats
the 32-bit word 192 throughout the OAM mirror to hide unused sprites.

Only the first six bytes of a record reach each eight-byte OAM entry.
The calls at 0x0201D248 and 0x0201D2AE pass a 32-byte slot to
`Display_SetAffineMatrix` at 0x0201D3F4, which shifts each element right by four
and writes them at offsets 6, 14, 22 and 30. These coefficients survive
the six-byte copies. The [CPU test](shift.md#follow-the-transition-from-overlay-2-to-16)
checks both displays.

## Touch input

The eleven functions in [touch.c](../src/main/touch.c) cover
0x02015A28–0x02015C64. The two objects agree on 572 text bytes, 60
BSS bytes and 19 relocations after resolving the compiler's BSS section
references to `gTouch` at offset zero. Overlay 29 reads this state
directly. At 0x021688FC it tests contact at +0x24 and uses X and Y at
+0 and +4 to check rectangles. The SDK routines remain delinked.

`Touch_Update` retries failed samples before shifting the press history
once. Bit 15 of the shared halfword at 0x02FFFFA8 suppresses contact.
An invalid axis on a contact sample leaves the raw contact flag set
but skips position and edge handling. The movement filter compares
each new coordinate with the **previous** accepted value on that axis.
When stationary it rejects a difference of exactly one pixel.

An edge at the same X **or** Y as the last release sets a pending flag
the first time. A second sample can accept the edge even at the same
position. This explains why contact at +0x24 can differ from held at
+0x28. Press and release positions have separate getters. A double tap
requires a new press and at least two set bits in the last 30 updates,
regardless of the distance between presses. See the [CPU checks](shift.md#follow-the-transition-from-overlay-2-to-16).

## Heap routing and cleanup

[heap.c](../src/main/heap.c) spans 0x02016444–0x020165AC. Its ten
Thumb sections occupy 360 bytes after four-byte alignment. The three
empty functions account for six bytes of instructions and six bytes
of padding. Their purpose remains open. The first two calls are in
overlays 30 and 6 at 0x02160D64 and 0x0216DD44. The third entry has
68 call sites. The empty bodies establish no parameter types.

All 28 ELF relocations agree on site, type, symbol and explicit addend.
The 15 Thumb calls use different placeholder instructions in the two
objects with the same addend of -4. The remaining bytes match after
alignment. The linker resolves both versions to the same calls.

The [linked heap test](../tools/check_heaps.py) runs as part of the
[transition checks](shift.md#main-loop). It creates two 16 KiB expanded
heaps and exercises both initial IRQ masks. The game uses the secondary
heap when the enable flag, selector and handle are all nonzero. Group 5
temporarily selects that heap and passes group 0 to the allocator.
The selector resets to zero even if allocation fails. The count at
`gOverlayState + 0x28` increases on every attempt.

The free path checks the address against the enabled secondary heap,
independently of the current selector. The test follows the used-block
lists after freeing a single group and after a transition. The latter
releases primary groups 0 through 2 and leaves primary group 3 and
secondary allocations intact. Two separate mutations in the combined
transition layout failed the replay. Changing the special group from
5 to 4 assigned the wrong group to a block. Stopping cleanup before
group 2 left an extra block. The SDK allocator and visitor remain
linked from the original objects.

## Interrupt setup and duel records

The thirteen functions in [game_startup.c](../src/main/game_startup.c) span
0x02015C64–0x02016444. Concatenating the compiler's thirteen text sections
in order gives 2,016 bytes. The two objects agree on the non-relocated
bytes and all 163 relocation sites, types, targets and addends. The 120
bytes of palette data at 0x020A9C30 also match in order. Five references
to `gFrameState` resolve to the start of the unit's 20-byte BSS section.
One points four bytes into that section, at the texture count.

The call at 0x02000C62 enters [the main loop](shift.md#main-loop).
Both frame paths reference `gDuelSetup + 0x780`. The two 176-byte
functions add 23 and 15 relocations respectively. With the project
flags, mwcc emitted separate calls for the shared counter update
when written as a static inline function. The macro preserves the
original instruction sequence in the queue processor and the loop.

The call at 0x02000C5E enters `Game_Init` at 0x02015E44. It clears
0x1C98 bytes starting at `gGameState`, ending just before 0x020B9924.
The byte at header offset 0x0F selects region 0, 1, 2 or 3 for J, E, P
or K respectively. Any other byte leaves the cleared value in place.
`Save_InitLanguage` translates the console language for this region
into bits 8–10 of the profile word at +0x2438.

After clearing all 0xA4000 bytes of LCDC VRAM, startup calls 0x0201DD54
if the earlier call to 0x02010124 returned 3. A signature error skips
the profile corruption check. Either error calls 0x0201DCE4. If control
returns, startup sets the word at `gDuelSetup + 0x7AC` to 1. Only region
zero calls 0x02011B84 here. Both paths request indices 0 and 1 with
[the same overlay 2 callback](#overlay-2-startup-logos).

The startup code installs the VBlank handler, enables FIFO receive and
VBlank separately, enables VBlank generation in DISPSTAT, then enables
IME and CPU interrupts. Both IME writes have a preceding halfword read.
The [overlay 6 test](shift.md#follow-the-transition-from-overlay-2-to-16)
executes both routines. Startup also registers a heap allocation callback with alignment
−4 and group 3, and a release callback that ignores a null pointer.

`Game_HandleVBlank` sets bit 0 of `frameFlags`, increments the pending
frame count and calls populated slots in descending order. With animation
enabled, a hidden BG3 becomes visible when the counter reaches 60.
The visible path runs on the same interrupt. It advances the counter
and uses its previous value modulo 44 to select a palette step from
frame 19 onward. The handler sets bit 0 at 0x027E3FF8 last.

`Game_UpdateLid` reads bit 15 of the same shared halfword as
[touch input](#touch-input). The closed path clears the open-frame
counter at `gFrameState + 0x0C`. It can request sleep immediately or
after ten qualifying samples. The [lid test](shift.md#lid-handling)
covers both paths and the two stored brightness values used on reopening.

The two record queries read byte zero of four-byte profile records.
The single lookup uses the word at `gDuelSetup + 0xEC`. A nonzero word
at +0xBC selects an ordered pair instead. The low halves at +0xEC and
+0xF4 become the low and high halves of the search key. The 49 words
at 0x0209B760 supply the pair indices. A missing pair yields zero.

| Profile offset | Slots | Slots requiring a nonzero first byte |
| --- | ---: | --- |
| 0x02EC | 113 | All except 0, 1, 72 and 111 |
| 0x075C | 49 | 30–48, starting at 0x07D4 |

At 0x02015D6C, `Game_RequestPostDuelTransition` reads the halfword
at 0x020B910C + 0x2C. Selectors 0 and 5 write story slot 4. In setup
modes 1 and 4, an unsigned comparison of words at setup offsets 0x90
and 0x94 yields 1 for a strict lead and 2 otherwise. Other modes use
the result at 0x790 directly. The [reward check](formats/save.md)
runs independently of that result. Selector 1 instead writes 1 or 2
to slot 8 according to bit 1 at +0x34. Other selectors skip both writes.

Only a slot 4 result of 1 with a nonzero request at +0x44 and a word
other than 0xFFFF at +0x48 takes (7, 42). Otherwise the function
clears +0x44 and requests (31, 28). Both paths clear the halfword at
+0x2E. The meaning of each score, the other three bytes of each
record and the identity of the value at +0x48 remain open.

## Overlay 3 hand records

[duel_hand.c](../src/ov003/duel_hand.c) links five ARM functions at
0x021516A4–0x02151920. The original and compiled objects agree on all
636 bytes after masking the 13 relocations. Each relocation agrees on
offset, target, type and addend.

The [hand structure](../include/ov003/duel_hand.h) starts with seven
40-byte display records. Its size, 0x144, is the stride at 0x0216A89C.
`DuelHand_IsVisible` tests the window, including inactive slots.
`DuelHand_ScrollTo` refreshes only if the requested index is outside
that window. `DuelHand_GetCard` then subtracts the updated first index.

`DuelHand_Append` copies the individual fields with signed byte and
halfword loads for the animation state and coordinates. Only the last
16 bytes move as a block. A whole-record assignment changes the loads.
`DuelHand_Remove` keeps the low bits below the deleted position and
shifts the remaining bits within each word. Building this function for
speed preserves the branch around the update to later words. The
[hand replay](shift.md#hand-edits-and-input) checks both sides of the
word boundary and the callers that move a card between zones.

[duel_hand_markers.c](../src/ov003/duel_hand_markers.c) links four
ARM functions at 0x0217111C–0x0217139C and a [coordinate
table](dsd_fixes.md#overlay-3-hand-marker-positions) at 0x02291C90.
The 640 code bytes, eight relocations and 32 data bytes match.
`DuelField_TouchHandMarker` converts the player number to a screen
row. `DuelField_SetHandMarkers` takes the row directly. The
[partial field layout](../include/ov003/duel_field.h) locates the
two marker flags at +0x970 and the repeat timer at +0x978.
`DuelField_UpdateHandMarkers` decrements a positive timer and restores
the arrows when contact ends. Both paths call `DuelField_DrawHandMarker`
at 0x0217111C. It skips disabled rows and checks the outer tile before
writing the pressed or idle image. Keeping the two-row loop in an
inline helper with separate tile increments reproduces all 49 words.
The [inset](shift.md#move-the-hand-arrows) controls both the redraw
and the hit boxes.

[DuelField_Draw](../src/ov003/duel_field_draw.c) at 0x0216E444 runs the
rotation setup and sprite passes, then updates each row only if its
marker flag changes. The cursor stores the side in bit 0 and the zone
in bits 1–5. The bit fields and speed optimization reproduce the 304
bytes and 11 relocations. The [slot count](../src/ov003/duel_hand_slots.c)
at 0x02151EAC adds one to the card count in mode 10. Its 36 bytes
include a reference to `gGameState`. The [arrow threshold](shift.md#show-arrows-with-six-cards)
is shared with append and removal, which read the raw card count.

## Main and Extra Deck counts

[Nine Thumb functions](../src/ov003/duel_deck_search.c) read the
[duel player record](../include/variables.h). Select the player with
the low bit of the side. Each entry holds a 14-bit CID in a four-byte
word. The unused space in these arrays does not set deck limits.

| Zone | Count | First card | Searches |
| --- | --- | --- | --- |
| Main Deck | +0x10 | +0x304 | Monster bit, race, attribute, spell icon, name and predicate |
| Extra Deck | +0x18 | +0x4E4 | Name, frame and predicate |

The name counters use `Card_IsInSameNameRing`. The two predicate
counters call the supplied function with each CID. The
[Salida check](../tools/check_salida.py) compares the totals against
individual card lookups on both sides. A [conditional AI rule](shift.md#require-fusion-materials-before-waiting)
uses the remaining Main Deck counts to check for fusion materials.

## Hand searches and AI candidates

[duel_hand_search.c](../src/ov003/duel_hand_search.c) links four Thumb
functions in 276 bytes. The engine selects a player with the low bit of
the side and reads the low 14 bits of each four-byte hand entry. The
remaining bits stay opaque. `Duel_FindHandName` returns the first slot
in the requested name ring or −1. Monster counts use internal ID bit 15.
A minimum of zero includes level zero. The upper-bound helper excludes
it even when the maximum is positive.

[duel_ai_candidate.c](../src/ov005/duel_ai_candidate.c) links the first
two C functions in overlay 5. Their 138 bytes occupy 140 bytes with
alignment. `DuelAI_TryHandCard` looks up a positive CID, checks the hand
size and the card, then submits the matching index in zone 11.
`DuelAI_TryCandidate` returns −1 if preparation fails, 0 for a nonpositive
evaluation or 1 for a positive one. The [candidate and rule types](../include/ov005/duel_ai_rules.h)
now cover the fields used for [callback dispatch](#ai-rule-lists).
Preparation, evaluation and the caller at 0x023468E4 still link from
the original objects.

The [main phase controller](dsd_fixes.md#overlay-3-main-phase-controller)
can call 0x0226A444 before the local query. The [Narumi test](shift.md#change-narumis-first-hand-choice)
observes the evaluator calling 0x02269614, then 0x0224C28C with
`(1, 11, 4, 3)`. For Fossil Dig, query 7 and 0x0226AA04 follow the
choice and precede the zone 7 placement. The local control waits at
query 2. Run the same check across both overlay shifts to test the
cross-overlay calls and the AI rule pointers.

## AI rule lists

[duel_ai_rules.c](../src/ov005/duel_ai_rules.c) links three Thumb
functions in 596 bytes with 37 relocations. `DuelAI_CountRules` compares
the list pointer with 15 tables. `DuelAI_GetRule` translates a zero-based
index to an eight-byte row. Four lists join multiple physical ranges.
The caller must check the count first. A count of zero can disable the
whole list even when the underlying rows are present.

| List address in BYYP | Physical row counts in traversal order | Total |
| --- | --- | --- |
| 0x023918E8 | 6 of its own, 5 at 0x023918C0, 188 at 0x0239286C | 199 |
| 0x02391AA0 | 4 at 0x023918A0, 21 of its own | 25 |
| 0x02391C20 | 487 at 0x023936A4, 28 of its own | 515 in phase 3, otherwise 0 |
| 0x023945DC | 188 at 0x0239286C, 1,240 of its own | 1,428 |

Only the [1,240 main rows](../src/ov005/duel_ai_main_rules.c) link
from C. They contain 1,183 distinct card IDs and 460 different Thumb
callbacks. Each row packs the CID in bits 0–13, four unresolved bits
in 14–17 and a callback argument in 18–31. The second word is the
callback. The original and compiled objects match in all 9,920 bytes
and all 1,240 relocation records. [Reorder two spells](shift.md#change-ai-rule-priority)
without changing their eligibility or the shared prefix.

`DuelAI_RunRule` saves one 36-byte candidate, clears bytes at +7,
+0x12–0x13 and +0x14–0x1F, invokes the callback and restores the
candidate. The stack holds up to 16. The call at 0x0233588A passes
the candidate, the other candidate and the unsigned parameter. For
adjacent candidates that pass 0x02352D34, the counter at 0x0229A9FC
+0x40 increases for the duration of the call. Its broader use is open.

In the first main phase, [DuelAI_ScanWithSavedState](dsd_fixes.md#overlay-5-ai-scan)
calls `DuelAI_ScanRules` in mode 2. At 0x02346EAE the scanner fetches
the next rule. At 0x02346EE6 it tries the row through 0x02346CA0 and
0x023468E4. The calls at 0x02346B48 and 0x023468D6 enter the two linked
candidate helpers. Logical index 222 selects physical row 34, and 1396
selects row 1208. The two indices address rules independently of hand order.

## AI attribute votes

For job 0x3EC the dispatcher at 0x0226AD8C calls 0x02390F1C.
That chooser can take card-specific branches before the call at
0x0239135E to [DuelAI_RankAttributes](../src/ov005/duel_ai_attribute_rank.c).
This fallback scans [instance records](../include/ov003/duel_card_registry.h)
1 through 511. Even indices belong to side 0 and odd indices to side 1.
The [lookup](../src/ov005/duel_ai_attribute_lookup.c) uses
`DuelAI_FindCardPair` with Speed Spell resolution enabled. Each set bit
in a matching row gets one vote per instance, regardless of zone.

The lowest eligible index wins ties. When `allowNone` is set, index
zero competes even if bit zero is clear in the mask. A win at zero
returns zero. The routine checks the count against the mask population
but never removes the winner on later iterations. A request for two
choices can therefore return one bit here. The [ARM test](shift.md#change-ai-attribute-preferences)
covers the fallback separately from the caller.

## Attribute requests and field choices

[Selection job 12](../src/ov003/duel_attribute_selection.c) unpacks
the count from the low byte and the allowed attributes from the high
byte. [The request](../src/ov003/duel_attribute_query.c) sets query
type 7 at +0x312C and the side at +0x3130 in `gDuelState`. The local
window receives event 54 with the count and mask in separate halfwords.
Controller 1 queues AI request 0x3EC with the card ID, mask and count.
Controller 4 skips the window and takes the reply from the replay.

The job stores the reply mask and the index of its lowest set bit
starting at bit 1. A controlled reply of 0xC0 gives WIND (6) and
preserves both bits. The loop assumes a valid reply. Never supply
an empty mask. See [the menu edit](shift.md#limit-dna-transplant-choices)
for a test with an older recording.

The [field choice](../src/ov003/duel_field_attribute_choice.c) uses
the same request with message 356 for Gozen Match and Battle of the
Elements. It inspects all five monster zones on the supplied side.
Slots with zero position or flag 21 set do not contribute. A monster
must have exactly one attribute among bits 1–7. The result is the
union of those single attributes. Zero or one bit finishes without a
window. Several bits require a choice. The result at 0x0229DE78 is
a mask, while DNA Transplant uses the attribute index.

## DNA Transplant

DNA Transplant (0x171F), Geomancer of the Ice Barrier (0x1FAC) and
Tualatin (0x197D) share the [attribute callback](../src/ov003/duel_effect_attribute.c).
Only DNA Transplant queues a field write in the controlled WATER test.
The instance number uses bit 14 as its low bit and bits 23–30 as
the remaining eight bits. Step 0 rejects a stale instance or flag 26.
Otherwise it starts job 12 with argument 0xFF01. The window offers
seven attributes. The reply contains a bit mask. For WATER the window
returns 8 and the callback reads 3 from `gDuelSelectionResult` at +8.
Coin selection uses the same halfword for the number of matches.

Step 1 queues command 57 unless the internal card ID has bit 15 set.
It also records the choice and queues command 8 with subtype 4 in
the same update. The [edit](shift.md#change-the-attribute-declared-by-dna-transplant)
changes the value at this point, after recording the window reply.

## Monster counts and field checks

The [counters](../src/ov003/duel_monster_count.c) scan slots 0–4
on one side. They skip zero CIDs and slots with flag bit 21 set.
They compare +8, +6 or both as exact halfwords. The meaning of +6
remains open. For [Servant](shift.md#let-reptilianne-servant-ignore-opposing-monsters),
0x022455E6 tests for more than one position-1 monster on its own
side. Otherwise 0x022455F2 checks for any on the opposite side.

Three [field checks](../src/ov003/duel_field_effect_check.c) call
0x021B021C with the final argument cleared. The first two take an
existing source. Both 0x02245758 (presence) and 0x0224626A (targeting)
call `Duel_CheckFieldEffectWithOption` before requesting a transfer.
`Duel_CheckFieldEffect` clears the fifth argument too.

`Duel_CheckFieldEffectFromCard` at 0x021B0848 constructs its own
36-byte source. It sets only the CID, side and slot. The opposing
flag changes the source side while the target side stays fixed.
It passes the caller's mode and two zero options to the shared check.
The [ARM test](../tools/check_field_target.py) observes every byte at
entry to that check for both sides. The check itself remains delinked.

## Effect lookups

The [list readers](../src/ov003/duel_effect_lookup.c) follow 10-byte
nodes by index until zero. They return the first node with a matching
key and kind below 6, optionally requiring an exact kind or value.
The [slot readers](../src/ov003/duel_slot_lookup.c) use the low bit
of the player number and read the list head at slot offset +10.
Slot 11 holds a shared list. Only its list head is identified here.

`Duel_GetSlotEffectIndex` returns the matching index or zero.
`Duel_HasSlotEffectValue` returns a boolean. The
[Spirit Reaper check](shift.md#ignore-opposing-monster-effects-for-spirit-reaper)
uses the value to distinguish two instances of the same source.

## Field links

[Duel_HasFieldLink](../src/ov003/duel_field_link.c) links at 0x021A0BC8
in overlay 3. All 124 bytes match, including references to
`gDuelState + 0x3E` and the effect nodes. Seven calls use this reader.
It walks the target's list for a packed source (side in the low byte,
zone in the high byte). Kinds 10–15 count as links. Kinds 6 and 7 need
the low flag bit set.

The next two functions in the same unit answer different questions.

- `Duel_CountFieldLinks(sourceSide, sourceZone)` at 0x021A0C44 counts
  occupied slots that pass the reader on either side, zones 0 through
  10 inclusive. Two nodes on one card still count as one card.
- `Duel_GetFieldLinkKind(side, zone, sourceSide, sourceZone)` at
  0x021A0C94 starts with the target. It returns the first matching
  kind from 6 through 15 regardless of flags. An empty field slot or
  no match gives zero. For example, kind 7 with flags 0 gives 7 here
  and contributes nothing to the count.

The three functions match all 344 bytes. Overlay 3 has 41 calls to the
kind lookup and one to the counter. Overlay 5 has 16 more to the lookup.

Call of the Haunted in zone 5 on side 0 queues command 53 with key
0x0500 and effect 0x17 on the revived monster. This gives kind 7 and
flags 1. The [removal table](../src/ov003/duel_linked_removal.c)
contains 40 signed halfwords at 0x0226E940. Its only direct reference
is at 0x021CB634. With `shift-ov003` the table moves to 0x0226E980.
The [removal example](shift.md#keep-the-monster-when-call-leaves-the-field)
changes one direction of the link without changing the reader.

## Target reactions

The loop at 0x021A16E0 calls [Duel_IsTargetReaction](../src/ov003/duel_target_reaction.c)
for the scan at 0x022461CC. It receives a list node and a pointer
to the card ID. Kind 2 requires key 0x1598. Kinds 6 and 7 require
bit 4 of the halfword at +2. For Servant, these two kinds also require
the high byte of the source to exceed 4. Kinds 10 and 11 pass directly.
The remaining kinds fail.

[Equipping Servant](shift.md#keep-axe-of-despair-on-reptilianne-servant)
creates a kind-10 node with source 0x0700 for player 0, zone 7.
Even when the writer omits the original marker the scan finds that node.
The interpretation of kind 11 remains open.

## Field targeting

[Duel_AppendFieldChoice](../src/ov003/duel_field_choice.c) sets byte
+0x11 and stores the first five choices using the same bit layout as
[instance targets](#instance-targets). The sixth saves the shared index.
Further choices use command 40 with ordinal 0xFFFF, starting with the sixth.

[Duel_AppendFieldTarget](../src/ov003/duel_field_target.c) aligns the
choice count with the target count for the first five slots. It handles
overflow itself so every target emits one command 40 with a one-based
ordinal. With a nonzero position in slots 0–4 it checks the target CID
for an additional [reaction](shift.md#ignore-opposing-monster-effects-for-spirit-reaper).

[Duel_IsMonsterEffectSource](../src/ov003/duel_effect_source.c) returns
true for source slots 0–4 and false for 5–10. Outside the field it
checks bit 15 of the current card's internal ID. If clear, a nonzero
instance allows the same check on its registered card.

## Single-target selection

[Duel_SelectEffectTarget](../src/ov003/duel_effect_target.c) uses
the source side XOR byte +6 to build the list and address the prompt.
It returns immediately for an empty list. With one candidate, Tuner
Capture, Regretful Rebirth, Spawn Alligator and Infernity Reflector
skip both prompt 94 and the mode 6 request. The [example](shift.md#limit-and-automatically-select-a-revival-target)
adds one card to this group and changes its eligibility rule separately.

The final step treats zones 0–10 as field slots. Higher zones use the
selected row's owner and serial to identify the [instance](#instance-targets).
The source-specific argument calculation at 0x02234E78 still uses its
original object.

## Instance targets

The callback at 0x02235604 submits AI job 0x3F1 in mode 6 for
[these two effects](shift.md#prefer-grasschopper-for-call-of-the-haunted). The answer ranks the chosen
entry first. [Duel_AppendInstanceTarget](../src/ov003/duel_instance_target.c)
stores up to five targets inline. [Duel_AppendTargetChoice](../src/ov003/duel_target_choice.c)
packs side, zone and instance in bits 0, 1–4 and 5–13. Bits 14–15
copy registry bits 17–18, whose meaning is still unknown.

The sixth target saves the shared index at +0x58 in the last slot.
Later targets leave that slot intact. Each target increments both
counts and produces [command 40](../src/ov003/duel_target_command.c)
with the side in bit 15, the zone, the instance and a one-based
ordinal. The [preview](#ai-revival-preview) reads the stored choice.

## AI revival preview

[Two functions](../src/ov005/duel_ai_field_preview.c) cover 130
code bytes plus two bytes of alignment. `DuelAI_HasSingleTarget`
requires a non-null candidate and exactly one target at +0x10.
The [refresh](#ai-field-scores) uses it to decide whether to run
the evaluator again. In the second pass the evaluator reads the
first target's instance and location. At 0x0235168C it compares
the recorded zone with the instance's current zone. A mismatch
skips the placement.

`DuelAI_PreviewFieldTarget` receives the effective side, target CID,
instance, source CID and whether a simulation has already started.
It opens simulation 20007 if needed, selects a mode from the source
and calls 0x023080E0. It returns the simulation state. The [example
edit](shift.md#skip-one-revival-in-the-ai-preview) leaves the scoring
pass in place and skips one source before opening the simulation.

The [placement test](shift.md#follow-the-revival-through-placement)
observes the temporary monster at 0x02307C38. In this position the
mode is 0 for Call of the Haunted and −1 for Monster Reborn. Both
players' records return to their previous contents except for Monster
Reborn's copy in the first inactive graveyard slot.

Resolution uses the callback at +4 in each effect row. The original
addresses are 0x02207528 for Call and 0x0220D530 for Reborn. Both reach
0x02204730 and request a summon through 0x0226925C. Call requests
position 0 and Reborn requests a choice (2). The active request at
0x02298A28 contains the original instance at +0x0C and source CID
at +0x12. The [poller](../src/ov003/duel_summon_request.c) waits
for the summon to finish.

## AI battle predictions

[The attacker list](../src/ov005/duel_ai_attack_order.c) at 0x022F3430
has callers at 0x022F3882 and 0x02335D14. Each of five zones needs at
least one possible attack. Option zero checks rejected monster pairs
before testing targets. The direct attack check is separate. The score
from 0x022F2948 supplies the upper 16 bits of an unsigned key. The
lower half comes from a working value that the scorer can change.
The initial value is at +0x10 in each 0x34-byte entry of the two
five-zone rows at 0x0229DEAC + 0x5138. Selection sort takes the first
minimum in each remaining range. Swaps can reorder later ties. The
planner can still adjust the list at 0x022F35C0.

The call to `DuelAI_AdjustAttackers` at 0x022F38C0 runs during plan initialization
with candidates and a zero mask at +0x2C. The 0x18E5 branch can copy
a 0x34-byte entry and exclude the source from further choices. Its
meaning remains open. The Tailor of the Fickle check (0x1328) uses a
link count. A swap replaces that count with the previous zone number
before the next comparison. The [priority pass](shift.md#give-an-active-monster-attack-priority)
moves the first Breakthrough! match (0x1BDD, value 1) to the front.
The return value sets bit 0 at plan +0x67. It is true for a single
candidate or a nonempty list when the check for The Dark Door succeeds
(0x1469). Another case depends on the opponent's occupied slots,
the halfword at +6 and the result of 0x022DA664.

[The plan update](../src/ov005/duel_ai_attack_plan.c) preserves the
cursor at offset 0x60 while the step returns a negative value. It
clears the cursor when the step finishes. The count at 0x61 and up to
five zones at 0x62 precede the search at 0x68. The step at 0x022F3840
and the update at 0x022F3B78 now share one C unit.

The first pass compares the candidate with the current 48-byte result
at 0x022C34B0. A nonzero mask at +0x2C ends the pass on acceptance.
Otherwise bit 0 of +0x67 controls [early selection](shift.md#compare-all-attackers-before-choosing).
When set, the planner keeps comparing even after accepting a candidate.
Bit 1 records that acceptance. Bit 2 saves the low bit of the battle
context byte at +6. If the first pass finds no usable result, a positive
option and the check at 0x02356C94 can enable a forced search in list
order. A final pass uses reverse indexing. The scoring routine at
0x022F2948 still uses an original object. The [attack comparator](../src/ov005/duel_ai_attack_compare.c)
at 0x022F1C44 now links from C. Its 1,540 bytes include two literal pools.
The [link check](dsd_fixes.md#overlay-5-battle-target-marker) covers the
hand count and field marker references.

### Hidden monster estimates

At 0x0238481A, the field evaluation loop in overlay 5 selects mode
0 for up to 300 LP, 1 for 301–999, 2 for 1000–2499 and 3 from 2500
upwards. It checks each side's LP separately. An active Robbin' Goblin
(0x130C) or Robbin' Zombie (0x1720) on the opposite field forces
mode 0. The [participant cap](shift.md#change-one-opponents-hidden-monster-estimates)
limits the mode at the reader. It leaves the packed state intact,
including the other side's settings.

The [hidden stat calculation](shift.md#tune-hidden-atk-and-def-separately)
uses the first signed halfword at 0x0229DEAC to select the perspective.
Bits 0–2 of its 0x1A0-byte record at 0x022C3DD8 hold a signed mode.
The extra Normal Summon check reads different bits (12–21) of the
same word.

| Mode | Level ≤ 4 | 5–6 | ≥ 7 |
| ---: | ---: | ---: | ---: |
| 0 | 2000 | 2600 | 3000 |
| 1 | 1800 | 2400 | 2800 |
| 2 | 1600 | 2200 | 2600 |
| 3 | 1300 | 2000 | 2400 |

Overlay 3 copies 0x338 bytes from `gDuelSetup` + 0x460 to
0x02299114. The word at setup offset 0x478 + 4 × side becomes
the signed adjustment at 0x0229912C + 4 × side. Both shop opponents
start at zero. The reads through 0x022699A8 and 0x02269E1C also
compare that word with 10000 outside this calculation.

Negative modes start at zero. The signed percentage at 0x0229912C
for this perspective saturates at ±100. Positive values subtract
a fraction of the starting estimate. Negative values add a fraction
of 1000. Each change rounds toward zero to a multiple of 100.
The threshold caller at 0x022F1496 uses the same arithmetic with
deltas +1000 and −800. It bypasses the hidden stat bonuses.

The DEF reader doubles its adjusted estimate for an active 0x0E30
on the queried side before adding the bonus. That CID has no name
in the European table. Only a synthetic field tested this branch.
The caller at 0x022CC508 writes base ATK/DEF at offsets 0x18/0x1C
and reapplies the prior modifiers at 0x10/0x14.

The [three AI readers](shift.md#change-how-the-ai-estimates-a-hidden-card)
share the mask at 0x022C5980. Visible cards, zero CIDs and zones
outside 0–10 pass through. With a positive monster level and a
nonzero effect value, Fusilier Dragon and Beast King Barbaros count
as level 4 and Behemoth as level 6. Magical Hats keeps a monster's
CID. For a Spell or Trap, it looks for another occupied monster zone
with a type 5 Magical Hats effect and falls back to the low substitute.
Changing a simulated CID or effect value sends command 12 and marks
the battle record for refresh if the monster zone remains occupied.

### Defender comparisons

The [last defender comparison](shift.md#break-a-tie-between-defenders)
calls 0x021A1E18 for each candidate and reads the AI's view of its
CID through 0x022C5AA4. The visibility test at 0x022C5BB8 returns
false when field flag bit 8 is set or both side halfwords at
0x0229DEAC match the queried side. The preferred CID is stored at
0x022F2244 in the original comparator.

Two [tie checks](../src/ov005/duel_ai_attack_ties.c) now link from C.
After comparing the three-bit outcomes, the comparator checks priority
at 0x022F1BB8. The original rule requires field flag bit 23 and one of
0x19F8, 0x1F49 or 0x23FE from 0x022C5AA4. Only one attacker needs to
qualify to settle the tie. When both qualify or neither does, comparison
continues. A later branch calls 0x022F1C08 for targets with a nonzero
[slot halfword](dsd_fixes.md#overlay-5-battle-target-marker) and nonzero
predicted damage on the defending side. The meaning of the marker is open.

[DuelAI_GetFilteredBattleStatus](../src/ov005/duel_ai_battle_status.c)
returns zero immediately for a zero status. For a nonzero status,
it looks up the AI record for that side and zone at 0x022CC958.
By default a positive result from [DuelAI_GetBattleStatusFilter](../src/ov005/duel_ai_battle_cache.c)
at 0x022CC6EC suppresses the status without modifying the prediction.
The record halfword at +0x26 holds the side in bit 0, zone plus one
in bits 1–3, a refresh request in bit 4 and the filter in bits 5–7.
An unassigned zone or empty field slot returns zero before refresh.

Filter 7 requests a fresh calculation. The game clears the field before
calling 0x022DFBA8. Above six it caches six. Otherwise it calls the
evaluator again and stores the second result in three bits. The
[ARM check](../tools/check_attack_target.py) counts calls on both
sides and checks that a second read reuses the value. The meaning of
individual positive values remains open.

The target search, attack plan and 0x02371994 call the comparator at
0x022F2828, 0x022F3968 and 0x02371A94. Only the plan call is used to
measure the [Protops example](shift.md#prefer-a-monster-on-equal-battle-outcomes).
In that deal, the comparison at 0x022F2074 uses an unsigned sum of
`damage`, `value` and `extra` for the opponent. Only `damage` predicts the
LP loss in this example. The [damage preference](shift.md#prefer-immediate-battle-damage)
compares those hits before the sum, after the affected zone counts tie.

For two direct attacks that reach 0x022F1F06, the smaller hit wins
when the opponent has a card in hand and no occupied field slots.
The [ARM controls](../tools/check_attack_target.py) compare 1699,
1700 and 1701 against 1700 on copies of the same turn. Clearing the
hand or keeping Skull Servant on the field makes the higher hit win
in those copies. Equal damage keeps the current attack.

At 0x022F2168 a nonzero option can break a tie in the attacker's
own total by preferring the lower damage plus value, excluding the
extra term. The final target check gives Patrician of Darkness
(0x139C) a further point when 0x021A1E18 accepts the target.
The meaning of the upper 14 bits tested for other cards remains open.

[The attacker selector](../src/ov005/duel_ai_attacker.c) calls
0x02307994 and converts the low three bits at 0x022C349C from a
one-based zone to a zero-based result. Zero becomes −1. The controller
at 0x0226A938 can then [pass](shift.md#pass-instead-of-attacking-with-one-monster)
without reaching the defender prompt. The example grows this selector
from 40 to 136 bytes and exercises the
[repaired calls](dsd_fixes.md#overlay-5-attacker-selection).

[The attack search](../src/ov005/duel_ai_attack_search.c) has two
entry points. The planner calls `DuelAI_AdvanceAttackSearch` at
0x022F3942, 0x022F3A94 and 0x022F3B16. It retries negative results
from the original step at 0x022F2248. The target prompt at 0x02307B4A
calls `DuelAI_ChooseAttackTarget`, which starts with a cleared 52-byte
search, repeats until the three-bit cursor clears and copies out the
48-byte result. [Choose a defender](shift.md#choose-the-defender-for-an-ai-attack)
by excluding the other five choices for that attacker. Each row has
one bit per opposing monster zone followed by the direct attack bit.
The edit grows this unit from 120 to 284 bytes in the mod link.

[DuelAI_PreviewBattle](../src/ov005/duel_ai_battle_preview.c) prepares
a simulation using the attacker, target and a [48-byte result](../include/ov005/duel_ai_battle.h).
The [result helpers](../src/ov005/duel_ai_battle_result.c) read and set
the low three zone bits and four status bits. In each side's word at
+4, bits 3–7 hold a count. Addition clamps an unsigned sum above 31
to 31. Bits 8–24 hold the value used in comparisons. Bits 25–26 count
the two 16-bit entries at +0x10. The insertion helper ignores zero,
duplicates and a full list. Bits 27–28 store a rank for the attacking
side. A smaller positive rank cannot replace a larger one. Zero clears
the rank. Bits 29, 30 and 31 have separate accessors. See the
[rank and score checks](shift.md#cap-guaibas-extra-score).
The opposing zone is
at least 5 for a direct attack. Each side's predicted damage is at
+0x10 + side × 0x14 in the result. The inner simulation still uses original code.

[DuelAI_GetBattleTargetMask](../src/ov005/duel_ai_battle_mask.c)
returns a bit per target. With caching enabled and flag 12 set,
it reads bit `6 * attacker + target` from two masks in the attacker's
[score record](../include/ov005/duel_ai_field_score.h). Rejected pairs
at +0x0C accumulate in the caller's optional output. Accepted pairs
at +0x10 set the target bit in the return value. Otherwise the helper
runs the prediction. The [two readers](../src/ov005/duel_ai_attack_targets.c)
check for any accepted target of one attacker, optionally including
direct attacks, or for a specific target of any selected opposing attacker.
[Allowing a zero-damage direct attack](shift.md#accept-direct-attacks-with-zero-predicted-damage)
changes the fresh decision before the evaluator stores it.

For [Idol on side 0](shift.md#value-one-direct-attack-in-the-ai-preview),
the helper simulates zone 2 against target 5. Zero damage on both
sides leaves bit 5 clear in the target mask. Bit 17 (2 × 6 + 5)
appears at +0x0C in the field score record. With one predicted point
against side 1, bit 5 is set and bit 17 moves to +0x10.

At 0x02351DD2 the evaluator raises zero values to one before collecting
maxima. At 0x0235227A a zero target mask at SP +0x88 skips the update
of SP +0x14C. For the unedited position on side 0, the maxima at
+0x154 and +0x144 both reach 1, but +0x14C stays at 0. This leaves
the primary score at −2. The secondary comparison against the other
side's zero at +0x12C gives +1. With the edit, +0x14C also reaches 1
and the primary comparison gives +1. These offsets are relative to
the stack inside `DuelAI_EvaluateFieldScores`.

## AI field scores

The [two readers](../src/ov005/duel_ai_field_score.c) test flag 14.
When it is clear they call [DuelAI_RefreshFieldScores](../src/ov005/duel_ai_field_refresh.c)
with `force` set to false. Flag 12 marks the scores ready for both
players. A forced call bypasses flag 12. Flag 13 prevents a nested
refresh in either mode.

The [field work area](../include/ov005/duel_ai_field_score.h) starts
its first pair of signed scores at 0x0229DEAC + 0x25F24. The stride
is 0x1A0 bytes. The evaluator at 0x02351508 writes the initial pair
at +4 and +6. With active candidates the refresh combines 16 masks
and scans the stack from the top. A qualifying candidate or a
request at 0x022C412C + 0x64 triggers another evaluation, this time
with candidates enabled and outputs at +0 and +2. Otherwise the
refresh copies the initial pair there.

[DuelAI_GetFieldScoreDelta](../src/ov005/duel_ai_field_delta.c)
saves the initial primary score before calling the primary reader,
which can refresh both pairs. It subtracts this saved value from
the current score. On a tie at −2 it reads the secondary score
and then subtracts the initial secondary value. The [tie option](shift.md#break-field-score-ties-at-minus-one)
also covers −1.

Rows 68 and 69 of `data_ov005_02392e4c` use
[DuelAI_CheckPrimeMaterial](../src/ov005/duel_ai_prime_material.c).
It reads the difference for the candidate's side XOR its side flag.
A positive difference returns 0 immediately. A negative one leads
to a further check at 0x02315878. At zero, two candidates on the
same side return 0. For opposing candidates the rule first calls
0x02310D3C. If that fails, Dragon can still reach the final check
when its physical zone is in the other candidate's mask. The
[Falcon option](shift.md#let-prime-material-falcon-check-its-zone) extends this path to Falcon.

[DuelAI_GetCandidateFieldMask](../src/ov005/duel_ai_candidate_mask.c)
compares the supplied address with 16 candidate addresses starting
at 0x0229A7FC, spaced 36 bytes apart. A match at index `i` selects
the word at 0x0229DEAC + 0x262E8 + 4 × `i`. A copy of the same
candidate outside the array returns zero.

[Change the copy step](shift.md#keep-the-higher-field-score-after-one-pass)
to alter the cached primary score, or [adjust the reader](shift.md#treat-small-positive-field-scores-as-neutral)
to change only the returned value. The evaluator itself still comes
from the original overlay. The meaning of the two scores remains open.
## Field attributes and Gozen Match

The [readers](../src/ov003/duel_field_attribute.c) pass NULL for the
current attribute, pointer value 1 for the base attribute or a writable
word for the field source's order. The [resolver](../src/ov003/duel_attribute_resolver.c)
checks both players' zones 5 through 10 and keeps the greatest active
order. It then follows the monster's effect list. For example, a
Symphonic Warrior Drumss entry with an equal or greater order can
replace the attribute while preserving the field order. The
[priority edit](shift.md#prefer-the-earlier-field-attribute) changes
only the first comparison.

With order zero, nonzero position and flag
bits 1, 6, 21 and 26 clear, the mask can add attributes by card ID.
Doriado and Electrum each give 0x7A. Light and Darkness Dragon and
Sphere of Chaos both give 0x06 despite different base attributes.

Phase rules 456 and 457 share [DuelAI_CheckGozenMatch](../src/ov005/duel_ai_gozen.c).
A second candidate fails immediately. For a positive score from
`DuelAI_GetFieldScore`, the callback accepts exactly one distinct attribute across
the five occupied or empty monster zones on the candidate's effective
side (`side ^ sideXor`). Otherwise it requires more than one distinct
attribute on the opposite side. Empty slots contribute nothing.
[Editing an extra attribute](shift.md#change-field-attributes) can
therefore reverse both tests without changing a card's printed data.

## Field types and Rivalry of Warlords

The [field readers](../src/ov003/duel_field_race.c) call
`Duel_ResolveFieldRace` at 0x021B88F0. Mode -3 returns the base type
before the field and list scans. Mode -1 returns the effective type.
Mode -2 packs the type in the low byte and marks a nonzero winning
order in the high byte. A nonnegative mode excludes field sources
with that order. The [type resolver](../src/ov003/duel_race_resolver.c)
and attribute resolver share the [effect list and monster information
layouts](../include/ov003/duel_field_resolver.h).

With that high byte clear, the mask can also include Machine. The slot
must have a nonzero halfword at +8 and none of flag bits 6, 1, 21 or 26.
The six original cases 0x0E66–0x0E6B have zero card index in BYYP.
The [Laquari example](shift.md#let-laquari-count-as-a-machine) adds a
playable case. In a separate controlled check, a list entry for
Symphonic Warrior Piaano at the same order as DNA Surgery [wins the tie](shift.md#give-dna-surgery-priority-over-piaano).

[The choice test](../tools/check_piaano.py) starts at selection step 2
with a field target. The second choice carries the type. The callback
queues an effect for each valid target. Kinds below 6 use the card ID
and normally check protection. From 6 up, the source must pass a field
check and its packed field coordinates replace the card ID. The low
nibble selects the path. Command 53 retains the full low byte of the
effect in the high byte of its slot argument. The real queue registers
Piaano as kind 3. The separate mask test uses a synthetic kind 1 node.

[Rivalry of Warlords](../src/ov005/duel_ai_rivalry.c) is phase rule 455
(zero-based) at 0x023944DC. With a second candidate it returns zero.
Otherwise the side is the XOR of candidate bytes +2 and +6. A positive
score from `DuelAI_GetFieldScore` selects that side and requires exactly one bit
across the five monster slots. Other values select the opponent and
require more than one bit. The test places a monster and runs the
field evaluation before calling `DuelAI_RunRule`. A full AI turn can
also depend on other callbacks.

## AI target counts

[Two predicates](../src/ov005/duel_ai_targets.c) at 0x02310888 and
0x023108B4 link from C. The 80-byte span includes two bytes of alignment
after each function. All 76 function bytes and three Thumb relocations
match. Both use the candidate side XOR byte +6, and both require at
least one choice even when the 14-bit parameter is zero.

`DuelAI_HasEnoughEffectTargets` gets one argument from 0x0236A438
and counts targets via 0x02368724. For Fossil Dig with seed 44967,
0x02243FE0 receives side 1, CID 0x20A0 and argument 0. The count is
15 after the draw. [Changing the minimum](shift.md#change-the-target-minimum)
changes the decision without moving a rule. The same predicate serves
Gottoms' Emergency Call at row 241 with parameter 2. A separate ARM
probe supplies synthetic candidates after the local control. With no
targets for that second card, even a zero parameter fails.

`DuelAI_HasEnoughEffectOptions` calls 0x023687F4 instead. This counter
tries successive argument indices and counts qualifying results.
The overlay 5 counters and argument lookup still use original objects.
The editor leaves the second predicate alone.

## AI effect modes

[Two Thumb functions](../src/ov005/duel_ai_effect_mode.c) occupy
0x023108D8–0x02310918. The first forwards the candidate side XOR
byte +6, the mode, CID and an optional argument to 0x023685B0.
Without an explicit argument it calls `DuelAI_GetEffectArgument`.
The second, at 0x02310904, tail-calls the first with the mode set
to at least 6. The linked object matches both calls and the Thumb
pointer at 0x02310914.

[DuelAI_RunEffectCheck](../src/ov005/duel_ai_effect.c) clears a
0x36C-byte work area and repeats `DuelAI_StepEffectCheck` at 0x023683E8
while the result is negative. The caller can request either or both
snapshots at +0x1C (36 bytes) and +0x270 (252 bytes). Their fields
remain opaque. The rule path requests neither.
With a fresh work area, modes 0–5, 39, 73 and 75 take the immediate
zero path at 0x0236842A. The clamp prevents the first six from
reaching it through the rule callback. The [Salida example](shift.md#change-the-effect-mode-for-one-card)
uses 39 to reject one specific row. A [conditional version](shift.md#wait-for-future-fusion-in-the-same-hand)
checks the hand first. It can also [check the field](shift.md#skip-recipes-with-a-material-on-the-field).

The linked step serves the loop and the call at 0x0226B54C in overlay 3.
It saves the active 252-byte block and compares the top context with the
current ID and side. An empty stack needs one push. A different top
needs two. A matching top enters the [target search](../src/ov005/duel_ai_effect_targets.c)
directly. A negative status keeps
the current phase. Zero with a retry request schedules a second pass.
A final result clears the phase, unwinds any pushes and restores the
saved block before the loop copies the caller's outputs.

After the real deal, [the ARM test](../tools/check_salida.py) supplies
search results and intercepts the context helpers. It checks the three
stack cases, the request flag change, a pending search, a retry, and
distinct values in the last two outputs with guard bytes on both sides.
The search shares a [work area](../include/ov005/duel_ai_target.h)
with the step and the single-target chooser. On entry it builds the
list and reads a selection limit from overlay 3. A pending selection
resumes with the same list. In the original code the list kind sets
an upper bound and the mode determines which results count as success.

| Mode | Required result |
| --- | --- |
| 6, 74 | One successful selection from a nonempty list. |
| 7–38 | Exactly `mode - 6`. A retry can reduce that requirement to the selection limit when it is positive. |
| 40–71 | At least one successful selection. |
| 72 | Zero selections are acceptable. |
| 76 and up | A positive result from the separate routine at 0x02367C00. |

Kinds 7–37 cap the count at `kind - 6` and 40–70 at `kind - 39`.
Kinds 38, 71 and 72 cap it at 128. Kind 38 can therefore offer more
than the 32 required by mode 38. Kinds up to 5 return zero. Other
kinds cap the count at one. The [candidate minimum](shift.md#require-more-candidates-for-reinforcement)
uses the row count before that cap. The [multi-target loop](#multiple-targets) links from C. The individual scores still need work.

### Archfiend's Oath

The [main rule](../src/ov005/duel_ai_main_rules.c) for 0x169D
returns true below 20 cards. The declaration happens separately.
In overlay 3 the selector at 0x0223686C calls
`Duel_RequestTargetSelection` at 0x022368EC with mode 77.
Job 0x3F1 runs the AI search. At 0x02367C44 the original chooser
calls [Duel_RandomBelow](../src/ov003/duel_random.c) with the
remaining count, then reads the low 14 bits of that deck entry.
The store at 0x02368194 sets `gDuelState.queryAnswer`.

The [optional preference](shift.md#choose-a-name-for-archfiends-oath)
can replace that answer before the selector records it at offset 0x14
and queues command 57. The [resolver](../src/ov003/duel_oath.c)
checks whether the Deck can send cards to the Graveyard and whether
it has a top card. [Command 89](../src/ov003/duel_deck_reveal.c)
starts the reveal in zone 13. [Command 40](../src/ov003/duel_deck_instance.c)
carries the instance and index 0xFFFE. The instance combines bit 14
of the Deck entry with bits 23–30 shifted left one place.

At 0x02219402 the resolver compares the top card and the declaration
with `Card_IsInSameNameRing`. The [ARM cases](../tools/check_oath.py)
follow a match into the hand and a miss into the Graveyard. The
[alternate artwork and miss options](shift.md#change-how-archfiends-oath-resolves)
change these decisions independently. The AI chooser remains in its original object.
The [name selector](../src/ov003/duel_effect_name.c) now links from C.
Its six effect rows use mode 76 for Prohibition, 78 for Dark Designator
and 77 for Great Phantom Thief, Archfiend's Oath, D.D. Designator and
Mind Crush. The [D.D. Designator example](shift.md#teach-the-ai-to-play-dd-designator) changes
only that card's successful mode 77 answer.

## Fusion materials

[Overlay 3](../src/ov003/duel_fusion.c) stores five long recipes
at 0x02270B58 and 161 short recipes at 0x02270B94. The two tables
occupy 1,348 bytes. Each starts its own sorted sequence of fusion CIDs.
`CardTable_Find` searches the short rows first. A positive final
halfword adds one to the base count of two or four. The material
reader expects a valid zero-based index. An unknown fusion returns
zero from both readers.

`Duel_ListFusionsForMaterial` skips key zero and lists a fusion once
even when the key repeats. It writes into a caller-provided array
without a capacity argument. `Duel_IsVariableMaterialFusion` checks
the active CID at 0x0229ABFC + 0x68 against 6734, 7403 and 8413.
The table count alone does not establish how many cards these
effects can use. The precise meanings of the low material codes
are still open.

[Change a material](shift.md#change-a-fusion-material) to follow
Arcana Knight Joker from the AI's projected choice to the actual
graveyard. The trial state is cleared after the evaluator returns.
During resolution, the CID, instance and count are at offsets
0x68, 0x6C and 0x70. The three codes at 0x0229AC80 are consumed
as the AI selects cards. The [ARM check](../tools/check_salida.py)
also compares all forward and reverse lookups with a linear scan.

## AI fusion checks

[Three Thumb functions](../src/ov005/duel_ai_fusion.c) at
0x02313BFC–0x02313C98 link 156 bytes with seven relocations.
`DuelAI_EvaluateFusion` saves the word at 0x0229ABFC + 0x74,
sets it from a CID lookup at 0x022325B4, calls the original evaluator
at 0x023139D0, then restores the word. The evaluator contains a
Future Fusion branch at 0x02313A6A. The common path at 0x02313AF2
calls [effect mode 6](#ai-effect-modes) with the address of the flags.

| Callback | Main rows | Flags |
| --- | ---: | --- |
| `DuelAI_CheckFusion` | 15 | Zero, even with a nonzero rule parameter |
| `DuelAI_CheckIndexedFusion` | 3 | Bit 28 plus a zero-based index |

The indexed callback starts its cursor at 1. Success resets it to
zero. Failure advances it, resetting if the next index exceeds 16
or the count at player offset 0x18. The [ARM check](../tools/check_salida.py)
tests both callbacks with intercepted lookup and evaluator calls
after the real decision. It covers both sides, the two bounds and
restoration of the saved word. The [priority edit](shift.md#try-future-fusion-first)
runs the ordinary callback with the actual evaluator.

The [inner evaluator](dsd_fixes.md#calls-inside-the-fusion-evaluator)
at 0x023139D0 still uses the original object. Its full extent is 556
bytes, two more than the earlier estimate. The Fusion Gate branch
calls the first of [three Thumb wrappers](../src/ov005/duel_ai_turtle.c)
at 0x0230F2FC. They pass the caller's state and two flags to the
Catapult Turtle damage estimate at 0x0230F1D4. They link 36 bytes
with three Thumb pointers. The ARM probe intercepts the estimate
to check the flag combinations. The [two-target deal](shift.md#choose-between-two-fusions)
uses the separate Future Fusion path and runs the real scoring code.

[Following the AI through placement](dsd_fixes.md#ai-decisions-after-future-fusion)
identifies two more game functions between 0x023430F8 and 0x023431AC.
They reset the rule scan state and dispatch a scan. These 180 bytes
remain in the original object.

## Duel target lists

The [overlay 3 dispatcher](../src/ov003/duel_target_list.c) and
[rule table](../src/ov003/duel_target_rules.c) link from C. At
0x02243F38, `Duel_DispatchTargetList` passes the rule, side and
argument to the callback. When the output pointer is null and
the side uses control mode 1, two helpers run around the callback.
The dispatcher rechecks those conditions after the call.

- `Duel_BuildTargetList` at 0x02243FA8 clears the signed count at
  `gDuelTargetList` +6, even if lookup fails.
- `Duel_CountListTargets` at 0x02243FE0 appends to the list and returns
  the difference. It restores the previous count. The appended words
  remain in memory. In the deck search the count saturates at 299.
- With a non-null output at +8 the Fossil Dig callback returns its
  filter through that pointer and adds no targets.

The lookup at 0x02243B9C uses a sorted table of 1,389 twelve-byte
records with 1,260 distinct keys and 350 callbacks. Keep repeated CIDs
in order and the special keys 0xFFFE and 0xFFFF last. The [shift check](../tools/check_shift.py)
verifies ordering and each Thumb relocation, including the
[interior reference](dsd_fixes.md#overlay-3-target-rules) checked by the linker.
The second halfword and final word depend on the callback. Many of
these values are still opaque.

For [Fossil Dig](shift.md#change-the-fossil-dig-level-limit), the callback
at 0x0223CAD8 passes the row mask to the deck scan at 0x0223BC3C.
Bit 1 tests internal ID bit 15. Bits 27–31 select race 9, Dinosaur.
Bits 18–21 give the level and bit 23 selects the inclusive upper bound.
These tests run in the original code at 0x0223BA24. This edit keeps
the size and order of the table fixed. Adding rows would also require
updating lookup bounds and checking references across the new layout.

## Dreadmaster resolution

The [handler](../src/ov003/duel_dreadmaster.c) and two wrappers
account for 284 bytes in three units with 18 relocations. Step 0x80
[queues a field mask](../src/ov003/duel_field_mask.c) for transfer
to the graveyard. Step 0x7F checks space and eligible targets.
Step 0x7E uses the answer to the prompt and the current free zones
to choose the selection mode. Steps 0x7D and 0x7C reuse the choice
slots as a cursor and count. Each selected rank gives one
[summon request](../src/ov003/duel_target_summon.c) with the card
instance and effect owner. The [position edit](shift.md#fix-dreadmasters-summon-position)
calls 0x0226925C directly for a fixed choice. That routine still runs
from the original object. Both paths use the same
[summon state](../src/ov003/duel_summon_request.c). The three linked
functions span 168 bytes and have ten relocations. The ordinary duel
update calls 0x02267A6C for kind 4. A separate poll at 0x02269048
can restore a saved 0x58-byte request after the active one ends. See the [link repairs](dsd_fixes.md#overlay-3-dreadmaster-resolution).

## Graveyard targets

The four [graveyard callbacks](../src/ov003/duel_graveyard_targets.c)
serve 200 target rules. The first pair passes flag 8 and the second
passes 0x10000, which checks whether banishing is allowed. In each
pair the second callback passes the signed rule parameter as an
archetype index. The [predicate](../src/ov003/duel_target_archetype.c)
calls `Card_IsInArchetype` in main with the candidate's low 14 bits.

The [side dispatcher](../src/ov003/duel_graveyard_sides.c) at 0x0223C4E8
uses the low two bits of its last argument separately from the rule
mask. Bit 0 starts on the opposing side. Bit 1 appends results from
the other side after the first scan. The individual scan at 0x0223C1C4
still runs from the original object. See the [link repairs](dsd_fixes.md#overlay-3-graveyard-targets)
and [Dreadmaster edit](shift.md#change-dreadmasters-graveyard-targets).

## Single-target AI selection

The [first two Thumb functions](../src/ov005/duel_ai_selection.c) at
0x02367A0C–0x02367AD8 link from C. The 204 bytes include five
call relocations and two address loads. The load at 0x02367AD4
uses `gDuelState` +0x3100. The store at offset 0x34 sets
`queryAnswer` to one.

`DuelAI_SelectOneTarget` returns −1 for an empty list. Otherwise it
calls `DuelAI_ChooseTarget` with the search state at +0x10. On the first
step the helper at 0x02363AAC can return a row directly. A result below
−1 starts the fallback at 0x023628E0. The fallback can resume on the
next update. The caller reports −2 while waiting, then records the
chosen row at `gDuelTargetList` +4 and marks its rank as one.

In [Narumi's fixed deal](shift.md#follow-the-fossil-dig-search), the
first path chooses Ptera. With a level 2 limit the fallback takes two
steps and selects Gallim. The [fallback dispatcher](#ai-target-scoring-and-fallback) now links
from C. The initial evaluation at 0x02363AAC remains in the original object.

## Multiple targets

`DuelAI_SelectMultipleTargets` at 0x02367AD8 adds 296 bytes, ten calls
and three address loads to the single-target unit. The effect search
calls it at 0x023682FC, 0x02368330 and 0x0236835A. The first call
requires an exact count. The other two permit fewer selections.

The stage at +4 holds the next rank, starting at one. A pending
chooser leaves it unchanged. Each pick updates the selected index,
row rank and answer. Before another pick, the first pass recalculates
exclusions. Both passes set bit 15 on ranked rows. Bits 6–14 hold the
rank. Returning −2 asks for another update. When the chooser runs out
of rows, the selector returns the number already picked and resets
the stage. The [calling mode](#ai-effect-modes) decides whether that
count suffices.

The selector clips the limit to the list size. For Infernal Flame
Emperor (6368) in a flexible mode it uses the opposing field count
at 0x021AE4AC instead. Flexible modes allow at least one attempt.
The [optional cap](shift.md#cap-optional-ai-selections) only lowers
that limit. The earlier search can still reject an empty list.

## AI target scoring and fallback

[Four row readers](../src/ov005/duel_ai_target_rows.c) at
0x0235C2DC–0x0235C344 use the [packed row](../include/ov003/duel_target_list.h).
Bits 0–13 hold the card ID, bit 14 selects the owner and bits 23–30
hold the serial number. The AI doubles that number and adds the owner
to distinguish copies. The other bits remain opaque here. One reader
also calls 0x022C5A8C for field zones 0–10 before returning the card ID.

[Target stats](../src/ov005/duel_ai_target_stats.c) at 0x0235C344–0x0235C390
resolve the row's zone and card ID before reading the estimates.
The two single-stat wrappers pass a null pointer for the unused output.
[The callback](../src/ov005/duel_ai_target_score.c) at 0x0235DF74
reads the side from the signed low byte of the first halfword in
`DuelAITargetWork` and passes both values to `DuelAI_ScoreTargetStats`.
The [evaluator](../src/ov005/duel_ai_target_score.c) now links from C
at 0x0235DDD4. It accounts for 416 bytes and seven relocations. Modes
0 and 1 call 0x0235CEB0 and 0x0235D86C respectively. Each can change
both estimates. A nonnegative return is final. Other modes return zero.
The two mode handlers still link from the original object.
[Dragon Ravine](shift.md#change-dragon-ravine-scoring) shows how the
mode 1 handler can override the general score once a card reaches the
graveyard. The caller can bypass the handler for a selected effect.

[Changing the field spell](shift.md#change-the-field-spell-that-sets-graveyard-race)
can change the decision before that discard. The BL at 0x021B1792
uses the graveyard race reader while counting cards. At 0x0223C79A
zone 14 takes the same path and other zones use `Card_GetRace`.
The key 0x0EB4 has a record at 0x0227EED4 and shares a callback with
DNA Surgery (0x1357, record at 0x0227FBDC). The index of 0x0EB4 is
zero. Its normal activation path remains unknown.

[Duel_SelectEffectRace](shift.md#change-the-type-declared-by-dna-surgery)
at 0x02236618 requests selection 6. The query at
0x0225CD44 returns the answer through 0x0229DE78. The callback appends
it to the request and, for these two records, calls `Duel_QueueFieldValue`
at 0x02236654. Tribe-Infecting Virus (0x161C) shares the callback but
skips that command. All three queue command 8 with the choice.

The request has a count at +0x12. The first five choices fit at +0x14
through +0x1C. At the sixth choice the routine copies the low halfword
of 0x0229AA54 to +0x1E. Each choice after the fifth queues command 40.
For DNA Surgery the controller calls 0x021D32A0 with the trap in slot 7.
The window handler at 0x0215C0C4 converts cursor 6 to Machine (7).
After resolution, 0x021B8D78 reads the effective type of the summoned
monster and 0x021B8D90 returns its mask in the three tested cases.

The dispatcher at 0x021C3E80 calls `Duel_ApplyFieldValue`. Bit 15 of
the command selects the player. The next halfword holds the zone in
its low byte. Any nonzero high byte selects addition. The last two
halfwords form a 32-bit value, low half first. The handler writes it
before refreshing the field and posting event 38. See the [DNA Surgery
edit](shift.md#apply-dna-surgery-to-the-graveyard) for a downstream AI decision.

Each player has eleven 20-byte field slots starting at +0x34.
Order is a 16-bit value at +4. The search skips inactive effects and
flag bit 26. The disabled zone mask applies to slots 0–4 in the order
search and to every slot in the active card check. Thus a masked spell
can still win the order comparison. When reading the value at +0x0C
for 0x0EB4, the second pass skips masked slots.

For a negative return, start with ATK or, if negative, DEF. Add five
for Gigaplant or one for Queen Angel of Roses. Mode 0 checks the
opposing LP plus a nonnegative offset at +0x1A against positive ATK.
A second comparison uses +0x16 and requires genre bit 16, except that
Darklord Edeh Arae checks for zone 14 instead. Either success returns
the running score plus 400,000. Otherwise the first matching row below
applies. Offsets refer to signed halfwords in [DuelAITargetWork](../include/ov005/duel_ai_target.h).

| Condition | Result |
| --- | --- |
| Positive ATK above +0x1E and +0x1E above +0x18 | Add 300,000 |
| Positive ATK above +0x18 | [Add 200,000](shift.md#change-the-attack-bonus) |
| Positive ATK equal to +0x18 | Add 150,000 |
| +0x0E at least +0x18 | Add 120,000 |
| Nonnegative DEF and 0x0235A9EC accepts the card | Replace with DEF + 110,000 |
| Nonnegative DEF at least +0x18 | Replace with DEF + 100,000 |

Clamp the result to at least one, including when no row matches.
The exact sources of the comparison fields and the meaning of the
genre bit remain open.

[The fallback](../src/ov005/duel_ai_fallback.c) at 0x023628E0–0x023629E8
clears 0x300 bytes on entry. Among available rows, finding a card
with internal ID bit 15 set selects stage 2. Otherwise the search uses
stage 1. With no available row, list kinds 40 through 71 return −1
early when `queryAnswer` is nonzero. Pending results below −1 keep the
stage. `DuelAI_RunTargetFallback` repeats the step with a local state
until the search finishes.

In the [level 2 experiment](shift.md#change-the-target-scoring-inputs),
list kind 6 uses fallback mode 1. Update 125 enters stage 2 and
leaves step 100 for update 126. The second Aeolo has bit 15 set in
the row flags at 0x02299908, separate from the internal ID bit.
The availability check also excludes rows with a positive rank.
The three scored rows return 200200, 200500 and 201200 on the
original link with this level edit. The comparison at 0x0235C5AC
keeps the largest adjusted value, with the first row winning ties.
The swap changes two bytes in overlay 5 for this build. Calls at
0x02364F5E and 0x02364F7E and the other callback reference at
0x02362564 also use this function. Their behavior remains untested.

## Priority target selection

[The search](../src/ov005/duel_ai_priority_target.c) scans the list in
order. It skips ranked or excluded rows. One entry point also skips
cards with internal ID bit 15 set. Both return −1 if no row qualifies.

[The priority predicate](../src/ov005/duel_ai_priority_card.c) accepts
a copy limit below three or a positive result from one of three other
checks. All three now link from C.
[The copy limit
helper](../src/ov005/duel_ai_copy_limit.c) returns three for tokens
and otherwise reads the active limit. The search repeats the limit test
after the predicate fails, as in the original code.

[Conditional priority](../src/ov005/duel_ai_conditional_priority.c)
requires a match in a [sorted list of 34 cards](../src/ov005/duel_ai_conditional_cids.c).
The [lookup](../src/ov005/duel_ai_conditional_list.c) resolves Speed Spells
when requested. For example, 0x0DF6 matches Gold Sarcophagus (0x1811)
only with resolution enabled. The switch then uses the original CID.

| Cards in the original list | Additional requirement |
| --- | --- |
| Dark Necrofear | Zero parameter and condition 26 clear |
| Vampire Lord, Exodia Necross, Sacred Phoenix of Nephthys and both Yubel entries | Zero parameter |
| Snatch Steal and Mark of the Rose | Condition 26 clear |
| Remaining entries | None |

Gusto Skwirl and Necro Fleur also have zero-parameter cases but miss
the original list. The meaning of condition 26 remains open. On a
separate controller the ARM check supplies both cached values and
tries parameters 0, 1 and −1. The automatic duel uses the game's own
state. [Adding a card](shift.md#grow-the-conditional-priority-list)
can bypass both the later checks and the fallback scorer.

[The defense check](../src/ov005/duel_ai_defense.c) accepts the union
of the [32 primary CIDs](../src/ov005/duel_ai_primary_defense_cids.c)
and 26 secondary CIDs at 0x023976FA. The second array remains in its
original object. Both qualify for the 110000 + DEF tier. The separate
[14 extra CIDs](../src/ov005/duel_ai_extra_priority_cids.c) only affect
priority here. [Replacing one](shift.md#change-the-extra-priority-list)
changes the level 6 choice before the AI scores any rows.

[Both lookup helpers](../src/ov005/duel_ai_lists.c) take byte lengths.
One searches sorted 16-bit CIDs. The other returns a pointer to a
four-byte CID and value pair or null. Both can [resolve a Speed
Spell](../src/ov005/duel_ai_speed_spell.c) to its source CID, keeping
the original when no mapping exists. Both defense lists and the extra
priority list use direct CIDs.

With four level 2 or lower Dinosaurs in Narumi's search, the entry
point that skips monsters finds no priority row. On a separate local
controller the [test](../tools/check_duel_ai.py) puts Substitoad in row
0 and Future Fusion in row 2. The unrestricted search returns 0 and
the other returns 2. Ranking the first row makes both searches skip it.
Ranking both leaves no priority row. These synthetic rows test the
selector in isolation. They do not change the cards in the AI duel.

## Overlay 3 profile adjustments

[Duel_ApplyPlayerEvaluation](../src/ov003/evalplayer.c) links from C
at 0x02159E2C. Both text sections span 240 bytes. All non-relocated
bytes match, as do the sites, types, targets and addends of all four
relocations. The calls target `File_Load` and `Heap_Free`. The two literal
references point to the path at 0x022910DC and `gSaveProfile`.

With the project's size optimization, division and remainder by 40
produce runtime calls. The local speed pragma gives the two signed
multiply-high sequences using 0x66666667. The boundary with the caller
at 0x02159F1C is provisional. The [format guide](formats/evalplayer.md)
describes the overlapping selector ranges and profile checks.

## Overlay 16 transition

The entire text section is one ARM function, `Overlay16_RequestOverlay31`.
Its call relocation at +0x10 targets `Overlay_RequestTransition`
(Thumb, 0x02016CF4). The absolute word at +0x1C points to
`Overlay31_RunThreeStages` (ARM, 0x0217D094). Both relocation types,
offsets and targets agree in the original and compiled objects.

The [request and consumer](../src/main/overlay.c) link from C with
76 matching bytes and seven matching ELF relocations. Main stores
indices 31 and 28 at 0x020B9970 and +4, sets the pending flag at
+0x20, saves the previous first index at 0x020B9928 and stores the callback
at +0x24. [Overlay_ApplyTransition](../src/main/overlay.c) at 0x02016D14
checks the flag, frees heap groups 0 through 2, clears the VBlank callback,
calls the loader at 0x02016748 and installs a non-null callback before
clearing the request. The callback dispatches stages
0, 1 and 2 and advances on a return value of one. After stage 2 the
word at 0x021CAB5C selects one of four transitions.

The [heap test](../tools/check_heaps.py) queues 31 and 28, then 2 and 4
before applying either. The saved index becomes 31 even though the
loader never ran for that pair. The word immediately before the saved
index still holds the heap handle. Only overlays 3 and 5 load and
only the duel callback is installed. Applying again makes no loader
calls. A subsequent request with a null callback preserves the installed
callback even when the first load fails. Three independent changes in
base RAM shortened the substring loop, redirected the saved index or
redirected the callback store. Each failed its corresponding check.

## Race defaults

[Race defaults](../src/ov029/race_defaults.c) links 20 bytes of
overlay 29 data at 0x02179388. Its first word points to `r_radar`
at 0x021798A0. The value 5000 at +4 scales the [pitch of each rider's
sound](formats/race.md#change-pitch-with-speed) with speed. With
story flag 0x2737 set, 0x0216A43C copies seven part IDs and three
colors from +8 through +0x11 into the profile. The last two bytes are
opaque. See [the side part edit](formats/race.md#give-torus-loaner-side-armor).

Seven literal pool entries point to the same base. Some loads use
offsets beyond this unit, so moving it independently would change
which tables those readers see.

| Literal address | Offsets used from the base |
| --- | --- |
| 0x02162984 | 0x04, 0x14 |
| 0x02163558 | 0x154 |
| 0x02163AF4 | 0x00 |
| 0x02168B20 | 0x158, 0x15C |
| 0x02169198 | 0x154, 0x168, 0x170 |
| 0x02169A8C | 0x15C, 0x164 |
| 0x0216A5AC | 0x08–0x11 |

The [ARM test](../tools/check_story_race.py) checks all seven pointers,
the radar name, the following table at +0x14 and eight IDs at +0x154.
With `shift-ov028` the base moves to 0x02179448 and the ID table moves
to 0x0217959C.

### Rider cue selection

[Race_StartDriverCues](../src/ov029/race_cues.c) starts one cue per
driver in context order. Three references at 0x02168BD4, 0x02162990
and 0x02168D10 select the same four entries at 0x021793B8 for start,
pitch and stop. The caller passes the race state in r0. The start
routine reads the global context directly.

`Race_StopEffects` always stops each driver's cue. After the first
driver it checks up to 30 additional cues. The second mask argument
keeps selected entries in that group. The first mask keeps entries
in the following group of eight. A final group of seven has no mask.
A set bit skips both the activity query and the stop call. The last
two groups also run with zero drivers. `Race_StopSceneCue` uses the
separate cue at context +0x60. Both default wrappers supply 15 as
the second argument to the library stop routine. Its units remain open.

Three separate C units hold the remaining 180 bytes of cue IDs.

| Address | Table | Selection |
| --- | --- | --- |
| 0x02179484 | [gRaceSpatialCues](../src/ov029/race_spatial_cues.c) | Seven slots without a keep mask |
| 0x021794DC | [gRaceCommonCues](../src/ov029/race_common_cues.c) | Eight slots also addressed from byte offset +0x154 from `gRaceDefaults` |
| 0x0217A274 | [gRaceEventCues](../src/ov029/race_event_cues.c) | Thirty event bits including the [impact sounds](formats/race.md#swap-two-impact-sounds) |

In mode 0 with bit 0 clear at settings +8, the phase 4 dispatcher
at 0x02169290 passes a zero common mask and a fade of 180 on entry
to the result screen. A win keeps player bit 3 (318). With the
original settings, crash and timeout keep bits 3 and 6 (318 and 328).
The scene stop takes 180 on a win and 5 on either loss. A masked
slot skips its query, even if a different slot shares its ID. Slots
21 and 23 both use 352, and slots 22 and 24 both use 353.

At 0x0216989C the caller passes the same arguments for results 60
and 61. Setting bit 0 at settings +8 sends either result through
0x021698B8 and 0x0216980C instead. This path still passes the same
two masks and fade, but stops the scene with 180 and skips the call
to 0x02034DF4. The [crash options](formats/race.md#stop-the-crash-effect)
use the result and settings bit to distinguish these paths.

### Race input and relative motion

[Race_ReadPlayerKeys](../src/ov029/race_input.c) copies the held
buttons at 0x0215B928 + 4 into the driver's halfword at +0x51C.
Story captions use the halfword at +0. The opponent path clears
the driver's keys and skips the AI on course 5. The [speed update](formats/race.md#change-throttle-and-early-acceleration)
reads the keys at 0x0217049C. At 0x0216E0A0 the movement code
multiplies the driver's direction by speed at +0x1C0 and adds the
result to the X and Z coordinates.

The [start boost cost](formats/race.md#change-the-start-boost-cost-during-player-input)
uses the call at 0x02171038 in overlay 29. This is the only direct
call to the player reader. The original loop at 0x02170F2C skips
that reader if input is disabled, either bit 2 or 3 at driver +0x56C
is set or the control field at +0x570 differs from −1. At 0x0217105C
it still spends one tick from a positive timer at +0x54C for driver
0. Expiry clears bit 0x20 at context +0x5678 before the speed call
at 0x021710B0. The loop remains in the original object.

Course 5 enforces a minimum of 0xD000 after the speed update.
At 0x021711B8, A without B adds 0x2000 to context +0xE884 up to
0xB4000. Without a boost, B subtracts 0x2000 down to −0x37000
and releasing both approaches zero in steps of 0x800. With a
boost, braking and the return to zero are suppressed. At 0x0216FEC8
the game adds this signed offset and context +0xEBF0 to the rider's
Z to position an object. The player pitch at 0x02162488 uses the
same offset. The lower limit, zero and upper limit give 800, 1034
and 1800 respectively in the ARM command test.

### Rider pitch commands

`Race_UpdateDriverEffects` reads the scale through 0x02162984 and calls
0x020360F0 for the player at 0x021624B0 and rivals at 0x021623CC.
The cue IDs at 0x021793B8 are 319, 345, 346 and 347 in rider order.
For an active cue with no fade, the library writes the signed pitch at
slot +0x14. The path through 0x0207CDCC and 0x0208AC0C packs command 7
with a two-byte write to track offset 0x0C and track mask 0xFFFF.

In the original ARM7 image, 0x038014C6 dispatches the write to
0x038003B8. The track update reads that signed halfword at 0x03800702
and passes the combined pitch to channel +0x0E at 0x03800760.
The channel update adds it at 0x037FF804 to a calculation with 64 units
per key step (0x037FF7A4). The timer calculation at 0x037FF1FC shifts
the period by a power of two for each 0x300 units. The library names
remain open. The [ARM9 check](../tools/check_race_steering.py) stops
at command submission, before the ARM7 code runs.

## Race finish

[Race_CheckFinish](../src/ov029/race_finish.c) links from C in overlay
29 at 0x02167E14. All 1,000 bytes and the relocation at 0x021681F8
match. The caller at 0x021696C8 checks the result after movement and
advances from state 3 to 4 on a nonzero return. The
[short course 1 edit](formats/race.md#finish-on-the-opening-straight)
adds 20 bytes, moving the following routine from 0x021681FC to
0x02168210. The shared state moves by 32 bytes to 0x0218012C.
The [loaner comparison](formats/race.md#win-and-return-the-loaner)
checks the same growth with both loadouts. The defaults move from
0x02179388 to 0x021793A8, including the side part at 0x021793B4.

The [survival example](formats/race.md#win-a-time-trial-by-surviving)
adds 36 bytes to the finish check. The next function starts at
0x02168220 and `Race_ExportResult` moves from 0x02169A9C to 0x02169AC0.
The [result exporter](../src/ov029/race_result.c) now links from C.
Its 0x60-byte report reuses the main setup buffer. It copies settings
+0x2AC and +0x2B0 to result +0x30 and +0x34, then writes their low
halfwords to 0x020B9148 and 0x020B914A in the base link. Bit 8 at
settings +0xB8 adds the 0x4000 flag to the first value. The
[linked check](../tools/check_story_race.py) varies these fields
separately. They change the report and leave the mode 0 outcome
unchanged. The [course 5 object pattern](formats/race.md#choose-the-course-5-object-pattern)
at +0x2B0 selects timing and weight tables at 0x02166310 and
0x0216FC98. The story handler can change it for the 60-second
request from `lan03`. Both consumers still use original objects.

The clock is unsigned and 64 bits wide. In mode 0, zero life takes
precedence over timeout, which takes precedence over finishing.
The [ARM checks](../tools/check_story_race.py) also call the predicate
directly with two synthetic riders. The table shows the observed
result codes for nonzero life. The two position values are signed
words at context +0x736C and +0x7370. Their units remain open.

| Mode | First condition | Otherwise |
| --- | --- | --- |
| 0 | Expiry gives 61 and clamps elapsed time | Positive lap count or a terminal road gives −1 |
| 1 | First position value greater than second gives 62 | First rider on a terminal road gives −1 |
| 2 | First lap count above the configured limit gives −1 | Continue |
| 3 | Either lap count above the limit gives −1 | Continue |
| 4 | First position value less than second gives −1 | Second rider on a terminal road gives 63 |
| 5 | Expiry gives −1 and clamps elapsed time | Continue |
| 6 | Either rider on a terminal road gives −1 | Continue |

Zero life returns immediately with code 60 except in mode 6, where
it gives −1. For the other finishes, modes 0 and 5 mark the first
rider with bit 7 at +0x56C. Modes 1, 4 and 6 mark both riders and
copy their position values to +0x55C. Modes 2 and 3 set neither flag.

The [course 5 values](formats/race.md#change-course-5-pickup-values)
at 0x0217AB4C link from C. The update at 0x0216F318 accumulates
objects 2 to 4. The exporter at 0x02169A9C applies the
[controller multiplier](formats/race.md#change-the-race-pickup-multiplier)
and writes the total to result +0x38. On a successful direct return
0x0215D378 in overlay 34 calls the variable setter with this word.
The story script `black01` reads variable 21 at 0x4470 for the DP award.

The report also tests three groups of course objects. Bits 0 and 1
at +0x4C require at least one object of types 11–12 and 13–15
respectively and a zero word at +0x170 on every member of that group.
Bit 2 requires types 16–17 to be present as a group and each member's
signed word at +0x1E8 to be negative. The in-game meaning of those
states is open. Modes 2, 3 and 6 export the first position and up to
three lap durations. Each duration is the difference of two converted
times, starting at zero and stopping at the first non-increasing time.

For Toru's time trial, 0x02169A9C exports the outcome to main.
Bit 1 at `data_020b910c` +0x34 is clear on success and set on failure.
[Game_RequestPostDuelTransition](../src/main/game_startup.c) converts
that bit to story variable 8. Value 1 selects lines 100 and 103 in
`crs01`, while 2 selects lines 104 and 105. Both request overlays
31 and 28. Only mode 0 has a verified in-game result here.

## Overlay 31 title menu

The eight functions at 0x0215E708–0x0215F3CC add 3,268 bytes of
delinked game code. Five display configurations each assign bank I
to the sub OBJ extended palettes. The title uses the third at
0x0215EC6C, covered by the [palette replay](formats/nclr.md#title-palette-memory).
The setup and teardown at 0x0215F320 and 0x0215F398 use the same pair
of pointers at 0x021982F0. The literals at 0x0215F394 and 0x0215F3B4
move with overlay 31. The title calls the wrapper at 0x0215F3B8
from 0x02179E40, between display configuration and allocation.
It invokes three local helpers.

Starting at `Overlay31_RunThreeStages` (0x0217D094), following direct
ARM calls within 0x0217957C–0x0217D1B8 reaches all 55 functions there.
The first counts available choices by calling 0x021795C4 on indices
0–3. Initialization reads the profile and a story flag. The scene builder
at 0x0217AA28 calls 0x0217A4E0, which assembles localized title sprite
paths. The [label draw](formats/multicell.md#localized-title-labels) at
0x02179768 checks visibility with 0x021795C4 and positions each visible
row with 0x021796E0. The [wireless icon and wing draws](formats/multicell.md#selection-wing-and-wireless-icon)
at 0x0217B840 and 0x0217B7F0 use the profile language and selected row.
The [three groups of draw calls](formats/multicell.md#title-menu-draw-order)
finish with the bikes at 0x0217B570 and the copyright at 0x0217B5F0.
The update at 0x0217CB64 calls 0x0217BCDC to change the selection
used by the dispatcher's jump table. These functions cover 15,420 bytes.
The 292-byte dispatcher was already counted as a transition caller,
so this adds 15,128 bytes to the game map. All remain delinked.

Unicorn checks on the matching, mod and seventeen shifted links covered three
previous indices, consumption of the request, an idle second call and
all 50 index lookups. The [transition test](shift.md#follow-the-transition-from-overlay-2-to-16)
replays the path from stage 0 in overlay 2 through all four exits of
`Overlay31_RunThreeStages` on all nineteen links. It supplies results
for the first three startup stages and the overlay 31 stage handlers
in the dispatcher tests. A separate pass executes all three title stages
and reaches exits 0 and 3 with simulated buttons or touch.
It checks the label submissions and brightness on all 35 updates
from confirmation to black. The [New Game captures](formats/multicell.md#new-game-confirmation)
sample the same transition in melonDS with no profile.
Exit 0 runs the [New Game dispatchers](shift.md#new-game) at 0x0214CEF4
in overlay 13 and 0x0214E104 in overlay 18. Separate runs cover controlled
stage results and the actual setup handlers through [two outgoing requests](shift.md#main-menu-input-and-exits)
from overlay 18. Both destination dispatchers run with simulated stage results.
Exit 3 runs the ARM callback in overlay 6 and the Thumb argument
validator at 0x021B18FC. After one simulated frame the callback requests
28 then 31 and the dispatcher resumes at stage 0. Physical loading and
screen output on this path remain open.

## Menu destination handlers

The [two destination dispatchers](shift.md#main-menu-destinations) already
count as transition callers. The game map also includes their direct
local stage handlers. In overlay 31, the dispatcher passes 0x021982F8
to 0x0215F3CC, 0x0215F49C and 0x0215F558. In overlay 35, the context is
0x02167B0C. The dispatcher calls 0x0215DD60, the pair 0x0215E6F0 and
0x0215E758, then 0x02164184. The CPU test observes each call and checks
the context and order. These seven handlers add 412 and 2,156 bytes
respectively. They remain delinked.

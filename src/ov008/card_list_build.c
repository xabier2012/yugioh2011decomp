// Build the collection in internal ID order before applying the player's filters.
#include "ov008/card_list_view.h"

#include "card.h"
#include "card_archetype.h"
#include "card_lists.h"
#include "save_stats.h"

// In All Cards, prefer cards still owned over the full acquisition history.
#define ALL_CARDS_OWNED_ONLY FALSE

extern BOOL CardList_ClearRows(CardListMenu *menu, s32 list, BOOL filtered);
extern BOOL CardList_RemoveExcludedCards(CardListMenu *menu);

#pragma optimize_for_size off
// Mode 0 omits Speed Spells. Mode 1 omits other Spells. The high bit bypasses both restrictions.
BOOL CardList_BuildModeRows(CardListMenu *menu)
{
    CardListRow *row;
    s32 list;
    s32 count;
    s32 copies;
    s32 total;
    s32 limit;
    s32 id;
    s32 cid;
    s32 frame;

    for (list = 0; list < 5; list++) {
        CardList_ClearRows(menu, list, FALSE);
    }
    CardList_RemoveExcludedCards(menu);
    count = 0;
    total = 0;
    limit = gCardCount;
    for (id = 1; id < limit; id++) {
        cid = Card_GetCid(id);
        copies = Card_GetOwnedCount(cid);
        if (copies > 0 || Card_WasAcquired(cid)) {
            if (!Save_HasModeFlag()) {
                frame = Card_GetFrame(cid);
                if (Save_GetProfileMode() == 0) {
                    if (Archetype_IsSpeedSpell(cid)) {
                        continue;
                    }
                } else if (Save_GetProfileMode() == 1 && frame == CARD_FRAME_SPELL && !Archetype_IsSpeedSpell(cid)) {
                    continue;
                }
            }
            row = &menu->source[count];
            row->cid = cid;
            row->copies = copies;
            total += copies;
            count++;
        }
    }
    menu->sourceCount[data_ov008_0217c9a0] = count;
    menu->sourceTotal[data_ov008_0217c9a0] = total;
    return TRUE;
}

BOOL CardList_BuildCollectionRows(CardListMenu *menu)
{
    CardListRow *row;
    s32 list;
    s32 count;
    s32 copies;
    s32 total;
    s32 cid;
    s32 id;
    s32 limit;

    for (list = 0; list < 5; list++) {
        CardList_ClearRows(menu, list, FALSE);
    }
    CardList_RemoveExcludedCards(menu);
    count = 0;
    total = 0;
    limit = gCardCount;
    for (id = 1; id < limit; id++) {
        cid = Card_GetCid(id);
        copies = Card_GetOwnedCount(cid);
        if (copies > 0 || Card_WasAcquired(cid)) {
            row = &menu->source[count];
            row->cid = cid;
            row->copies = copies;
            total += copies;
            count++;
        }
    }
    menu->sourceCount[data_ov008_0217c9a0] = count;
    menu->sourceTotal[data_ov008_0217c9a0] = total;
    return TRUE;
}

// Pack zero is All Cards. Both counters count distinct rows here, even with zero copies.
BOOL CardList_BuildPackRows(CardListMenu *menu, s32 pack)
{
    CardListRow *rows;
    s32 list;
    s32 count;
    s32 total;
    s32 limit;
    s32 id;
    s32 copies;
    s32 cid;
    BOOL include;

    for (list = 0; list < 5; list++) {
        CardList_ClearRows(menu, list, FALSE);
    }
    CardList_RemoveExcludedCards(menu);
    count = 0;
    total = 0;
    limit = gCardCount;
    for (id = 1; id < limit; id++) {
        cid = Card_GetCid(id);
        copies = Card_GetOwnedCount(cid);
        if (pack == 0) {
            include = Card_WasAcquired(cid) != 0;
        } else {
            include = pack == Card_GetSlotPack(cid, pack >= CARD_PACK_SLOT1_FIRST && pack <= CARD_PACK_SLOT1_LAST);
        }
        if (include) {
            rows = menu->source;
            rows[count].cid = cid;
            rows[count].copies = copies;
            total++;
            count++;
        }
    }
#if ALL_CARDS_OWNED_ONLY
    if (pack == 0) {
        s32 owned = 0;

        for (id = 0; id < count; id++) {
            if (menu->source[id].copies != 0) {
                menu->source[owned++] = menu->source[id];
            }
        }
        // If every last copy was spent, the original history is still intact.
        if (owned != 0) {
            count = owned;
            total = owned;
        }
    }
#endif
    menu->sourceCount[data_ov008_0217c9a0] = count;
    menu->sourceTotal[data_ov008_0217c9a0] = total;
    return TRUE;
}
#pragma optimize_for_size reset

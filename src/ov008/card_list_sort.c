// Collect the linked CIDs before the visible rows get their own sort order.
#include "ov008/card_list_view.h"

#include "array.h"
#include "card.h"
#include "heap.h"

extern BOOL CardList_TransferCopies(CardListMenu *menu, s32 dest, s32 source, s32 cid, s32 copies);

#pragma optimize_for_size off
BOOL CardList_LoadLinks(CardListMenu *menu)
{
    Card_LoadLinks();
    if (menu->linkedCids == NULL) {
        menu->linkedCids = Heap_Alloc(CARD_RECORD_COUNT * sizeof(u16), 16, 0);
    }
    return TRUE;
}

BOOL CardList_FreeLinks(CardListMenu *menu)
{
    if (menu->linkedCids != NULL) {
        Heap_Free(menu->linkedCids);
        menu->linkedCids = NULL;
    }
    return TRUE;
}

BOOL CardList_FindLinks(CardListMenu *menu, s32 cid, BOOL probe, BOOL display)
{
    s32 i;

    // The menu probes before enabling the action. It only needs a yes or no.
    if (probe) {
        menu->linkedCount = Card_FindLinkedCards(cid, NULL) != 0;
        return TRUE;
    }
    menu->linkedCount = Card_FindLinkedCards(cid, menu->linkedCids);
    func_020948e8(menu->linkedCids, menu->linkedCount, sizeof(u16), CardList_CompareLinkCid);
    menu->linkedCount = Array_RemoveAdjacentDuplicates(menu->linkedCids, menu->linkedCount,
        sizeof(u16), CardList_CompareLinkCid);
    if (display) {
        CardList_ClearRows(menu, data_ov008_0217c9a8, FALSE);
        // Each unique link adds one row, regardless of the number of copies owned.
        for (i = 0; i < menu->linkedCount; i++) {
            if (i >= 256) {
                break;
            }
            CardList_TransferCopies(menu, data_ov008_0217c9a8, -1, CardList_GetLinkCid(menu, i), 1);
        }
        menu->sourceCount[data_ov008_0217c9a8] = menu->linkedCount;
        menu->sourceTotal[data_ov008_0217c9a8] = menu->linkedCount;
        CardList_SortVisibleRows(menu, data_ov008_0217c9a8);
    }
    return TRUE;
}

s32 CardList_GetLinkCount(CardListMenu *menu)
{
    return menu->linkedCount;
}

s32 CardList_GetLinkCid(CardListMenu *menu, s32 index)
{
    if (index >= menu->linkedCount) {
        return 0;
    }
    return menu->linkedCids[index];
}
#pragma optimize_for_size reset

#define SORT_BY_FRAME_AND_ICON 7
#define SORT_THEN_FRAME 0x4000
#define SORT_THEN_NAME 0x8000

// Set to TRUE to skip the name tie-break within a frame in the ungrouped collection.
#define CARD_LIST_FRAME_THEN_CID FALSE

BOOL CardList_BuildSortMask(CardListMenu *menu, s32 list)
{
    s32 mode = gCardListSortModes[list];

    gCardListMasks.sort = 1 << mode;
    if (mode != SORT_BY_NAME) {
        if (mode != SORT_BY_FRAME_AND_ICON && mode != SORT_BY_FRAME) {
            gCardListMasks.sort |= SORT_THEN_FRAME;
        }
        // The pack number is assigned after the first sort. Grouping is already set.
        if (CARD_LIST_FRAME_THEN_CID && mode == SORT_BY_FRAME && list == data_ov008_0217c9a0 &&
            !menu->groupByAcquisition) {
            return TRUE;
        }
        gCardListMasks.sort |= SORT_THEN_NAME;
    }
    return TRUE;
}

// The row lookup compares only the leading CID, ignoring the quantity and flags.
s32 CardList_CompareRowCid(const void *left, const void *right)
{
    return *(const u16 *)left - *(const u16 *)right;
}

// The deck sorter works on packed arrays of CIDs instead of four-byte rows.
s32 CardList_CompareDeckCid(const void *left, const void *right)
{
    return *(const u16 *)left - *(const u16 *)right;
}

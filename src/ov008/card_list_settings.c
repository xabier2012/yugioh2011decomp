// The five list views keep separate sorting and filtering settings.
#include "ov008/card_list_view.h"

#include "array.h"
#include "card.h"
#include "card_lists.h"

// Show missing cards first within each frame in an individual booster list.
#define CARD_LIST_MISSING_FIRST FALSE

extern s16 data_ov008_021fd1a8[5][7];
extern s32 data_ov008_0217c9b4;
extern s32 data_ov008_0217c9b0;
extern s32 data_ov008_0217c9ac;
extern s32 data_ov008_0217c9a8;
extern BOOL func_ov008_02154e44(CardListMenu *menu, s32 list); // Apply filters
extern BOOL func_ov008_02154fc4(CardListMenu *menu, s32 list, BOOL filtered); // Copy visible rows
extern BOOL func_ov008_0215524c(CardListMenu *menu, s32 list); // Format sorted rows
extern s32 func_ov008_02156324(const void *left, const void *right); // Booster comparison
extern s32 func_ov008_02155f08(const void *left, const void *right); // Collection comparison
extern void func_020948e8(void *base, u32 count, u32 size, ArrayCompare compare);

#if CARD_LIST_MISSING_FIRST
static s32 CompareMissingFirst(const void *left, const void *right)
{
    const CardListRow *a = left;
    const CardListRow *b = right;

    // Keep frame groups contiguous for the list's jump buttons. A traded card
    // can still count as acquired after the last copy leaves the collection.
    if (Card_GetFrame(a->cid) == Card_GetFrame(b->cid)) {
        s32 acquired = Card_WasAcquired(a->cid) - Card_WasAcquired(b->cid);
        if (acquired != 0) {
            return acquired;
        }
    }
    return func_ov008_02156324(left, right);
}
#endif

BOOL CardList_SortVisibleRows(CardListMenu *menu, s32 list)
{
    CardListRow *rows;
    u16 count;

    func_ov008_02154e44(menu, list);
    func_ov008_02154fc4(menu, list, TRUE);
    if (list == data_ov008_0217c9a0) {
        rows = menu->collection;
    } else if (list == data_ov008_0217c9b4) {
        rows = menu->rows1;
    } else if (list == data_ov008_0217c9b0) {
        rows = menu->rows2;
    } else if (list == data_ov008_0217c9ac) {
        rows = menu->rows3;
    } else if (list == data_ov008_0217c9a8) {
        rows = menu->rows4;
    }
    count = menu->visibleCount[list];
    CardList_BuildSortMask(menu, list);
    if (menu->groupByAcquisition) {
        ArrayCompare compare = func_ov008_02156324;
#if CARD_LIST_MISSING_FIRST
        if (list == data_ov008_0217c9a0 && gCardListSortModes[list] == SORT_BY_FRAME) {
            compare = CompareMissingFirst;
        }
#endif
        func_020948e8(rows, count, sizeof(CardListRow), compare);
    } else {
        func_020948e8(rows, count, sizeof(CardListRow), func_ov008_02155f08);
    }
    func_ov008_0215524c(menu, list);
    return TRUE;
}

BOOL CardList_SetSortMode(CardListMenu *menu, s32 list, s32 mode)
{
    gCardListSortModes[list] = mode;
    return TRUE;
}

s32 CardList_GetSortMode(CardListMenu *menu, s32 list)
{
    return gCardListSortModes[list];
}

BOOL CardList_SetFilter(CardListMenu *menu, s32 list, s32 filter, s32 value)
{
    data_ov008_021fd1a8[list][filter] = value;
    return TRUE;
}

s32 CardList_GetFilter(CardListMenu *menu, s32 list, s32 filter)
{
    return data_ov008_021fd1a8[list][filter];
}

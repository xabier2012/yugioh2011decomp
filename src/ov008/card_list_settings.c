// The five list views keep separate sorting and filtering settings.
#include "ov008/card_list_view.h"

#include "array.h"
#include "card.h"
#include "card_lists.h"

// Show missing cards first within each frame in an individual booster list.
#define CARD_LIST_MISSING_FIRST FALSE

// In the related list, put cards still owned first within each frame.
#define CARD_LINKS_OWNED_FIRST FALSE

extern BOOL func_ov008_0215524c(CardListMenu *menu, s32 list); // Format sorted rows
extern s32 func_ov008_02156324(const void *left, const void *right); // Booster comparison
extern s32 func_ov008_02155f08(const void *left, const void *right); // Collection comparison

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

#if CARD_LINKS_OWNED_FIRST
static s32 CompareOwnedLinks(const void *left, const void *right)
{
    const CardListRow *a = left;
    const CardListRow *b = right;

    // Linked rows always carry one copy, even after the last copy was spent.
    if (Card_GetFrame(a->cid) == Card_GetFrame(b->cid)) {
        BOOL ownedA = Card_GetOwnedCount(a->cid) > 0;
        BOOL ownedB = Card_GetOwnedCount(b->cid) > 0;

        if (ownedA != ownedB) {
            return ownedB - ownedA;
        }
    }
    return func_ov008_02155f08(left, right);
}
#endif

BOOL CardList_SortVisibleRows(CardListMenu *menu, s32 list)
{
    CardListRow *rows;
    u16 count;

    CardList_FilterRows(menu, list);
    CardList_CopyVisibleRows(menu, list, TRUE);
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
        ArrayCompare compare = func_ov008_02155f08;
#if CARD_LINKS_OWNED_FIRST
        if (list == data_ov008_0217c9a8 && gCardListSortModes[list] == SORT_BY_FRAME) {
            compare = CompareOwnedLinks;
        }
#endif
        func_020948e8(rows, count, sizeof(CardListRow), compare);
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
    gCardListFilters[list][filter] = value;
    return TRUE;
}

s32 CardList_GetFilter(CardListMenu *menu, s32 list, s32 filter)
{
    return gCardListFilters[list][filter];
}

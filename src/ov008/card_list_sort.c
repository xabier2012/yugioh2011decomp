// The list comparator uses CID as its last tie-break after all enabled comparisons.
#include "ov008/card_list_view.h"

#define SORT_BY_FRAME_AND_ICON 7
#define SORT_THEN_FRAME 0x4000
#define SORT_THEN_NAME 0x8000

// Set to TRUE to skip the name tie-break within a frame in the ungrouped collection.
#define CARD_LIST_FRAME_THEN_CID FALSE

typedef struct {
    /* 0x0 */ u16 sort;
    /* 0x2 */ u16 filter;
} CardListMasks;

extern CardListMasks gCardListMasks;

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

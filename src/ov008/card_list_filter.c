// Build the filtered rows and then copy the selected source into the visible list.
#include "ov008/card_list_view.h"

#include "card.h"
#include "mi.h"

extern BOOL CardList_MatchesFilters(s32 list, s32 cid);

// Restrict a booster to cards never acquired, keeping existing filters in effect.
#define CARD_LIST_MISSING_ONLY FALSE

#pragma optimize_for_size off
BOOL CardList_FilterRows(CardListMenu *menu, s32 list)
{
    CardListRow *row;
    CardListRow *out;
    CardListRow *dest;
    CardListRow *source;
    s32 count;
    s32 i;
    s32 kept;

    if (list == data_ov008_0217c9a0) {
        dest = menu->filtered;
        source = menu->source;
    } else if (list == data_ov008_0217c9b4) {
        dest = menu->filtered1;
        source = menu->source1;
    } else if (list == data_ov008_0217c9b0) {
        dest = menu->filtered2;
        source = menu->source2;
    } else if (list == data_ov008_0217c9ac) {
        dest = menu->filtered3;
        source = menu->source3;
    } else if (list == data_ov008_0217c9a8) {
        dest = menu->filtered4;
        source = menu->source4;
    }

    count = menu->sourceCount[list];
    gCardListMasks.filter = 0;
    for (i = 0; i < 7; i++) {
        if (gCardListFilters[list][i] >= 0) {
            gCardListMasks.filter |= (u16)(1 << i);
        }
    }

    kept = 0;
    for (i = 0; i < count; i++) {
        row = &source[i];
        if (CardList_MatchesFilters(list, row->cid)) {
            out = &dest[kept];
            out->cid = row->cid;
            out->copies = row->copies;
            kept++;
        }
    }
    menu->filteredCount[list] = kept;
    return TRUE;
}
#pragma optimize_for_size reset

BOOL CardList_CopyVisibleRows(CardListMenu *menu, s32 list, BOOL filtered)
{
    if (list == data_ov008_0217c9a0) {
        MIi_CpuCopy32(filtered ? menu->filtered : menu->source, menu->collection, sizeof(menu->collection));
    } else if (list == data_ov008_0217c9b4) {
        MIi_CpuCopy32(filtered ? menu->filtered1 : menu->source1, menu->rows1, sizeof(menu->rows1));
    } else if (list == data_ov008_0217c9b0) {
        MIi_CpuCopy32(filtered ? menu->filtered2 : menu->source2, menu->rows2, sizeof(menu->rows2));
    } else if (list == data_ov008_0217c9ac) {
        MIi_CpuCopy32(filtered ? menu->filtered3 : menu->source3, menu->rows3, sizeof(menu->rows3));
    } else if (list == data_ov008_0217c9a8) {
        MIi_CpuCopy32(filtered ? menu->filtered4 : menu->source4, menu->rows4, sizeof(menu->rows4));
    }
    menu->visibleCount[list] = filtered ? menu->filteredCount[list] : menu->sourceCount[list];
#if CARD_LIST_MISSING_ONLY
    if (filtered && list == data_ov008_0217c9a0 && menu->groupByAcquisition) {
        s32 i;
        s32 missing = 0;

        for (i = 0; i < menu->visibleCount[list]; i++) {
            if (!Card_WasAcquired(menu->collection[i].cid)) {
                menu->collection[missing++] = menu->collection[i];
            }
        }
        // With no missing cards the loop writes nothing. Keep the current list navigable.
        if (missing != 0) {
            menu->visibleCount[list] = missing;
        }
    }
#endif
    return TRUE;
}

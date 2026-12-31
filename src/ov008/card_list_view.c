// Initial order and filters for All Cards and individual booster lists.
#include "ov008/card_list_view.h"

#define SORT_BY_NAME 0
#define SORT_BY_FRAME 1
#define ALL_CARDS_SORT_MODE SORT_BY_FRAME
#if ALL_CARDS_SORT_MODE != SORT_BY_NAME && ALL_CARDS_SORT_MODE != SORT_BY_FRAME
#error Choose SORT_BY_NAME or SORT_BY_FRAME for All Cards
#endif

extern s32 data_ov008_0217c9a0; // Card List slot among the five list views
extern BOOL func_ov008_02154570(CardListMenu *menu, s32 pack); // Build the card rows
extern BOOL func_ov008_021542f8(CardListMenu *menu, s32 list, s32 mode); // Set sort mode
extern BOOL func_ov008_02154324(CardListMenu *menu, s32 list, s32 filter, s32 value); // Set filter
extern BOOL func_ov008_021541f0(CardListMenu *menu, s32 list); // Sort and format rows

#pragma optimize_for_size off
BOOL CardList_InitView(CardListMenu *menu, s32 pack)
{
    s32 list;

    func_ov008_02154570(menu, pack);
    // Only the booster lists distinguish acquired cards from unseen ones.
    menu->groupByAcquisition = pack != 0;
    for (list = 0; list < 5; list++) {
        if (list == data_ov008_0217c9a0) {
            func_ov008_021542f8(menu, list, pack ? SORT_BY_FRAME : ALL_CARDS_SORT_MODE);
            // Clear all seven filters before sorting the new list.
            func_ov008_02154324(menu, list, 0, -1);
            func_ov008_02154324(menu, list, 1, -1);
            func_ov008_02154324(menu, list, 2, -1);
            func_ov008_02154324(menu, list, 3, -1);
            func_ov008_02154324(menu, list, 4, -1);
            func_ov008_02154324(menu, list, 5, -1);
            func_ov008_02154324(menu, list, 6, -1);
            func_ov008_021541f0(menu, list);
        }
    }
    menu->pack = pack;
    return TRUE;
}
#pragma optimize_for_size reset

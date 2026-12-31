// Initial order and filters for All Cards and individual booster lists.
#include "ov008/card_list_view.h"

#include "card.h"

#define FILTER_FRAME 1
#define FILTER_OFF (-1)
// Set to CARD_FRAME_SPELL to start with spells only. Booster lists keep all frames.
#define ALL_CARDS_FRAME_FILTER FILTER_OFF
#if ALL_CARDS_FRAME_FILTER != FILTER_OFF && ALL_CARDS_FRAME_FILTER != CARD_FRAME_SPELL
#error Choose FILTER_OFF or CARD_FRAME_SPELL for All Cards
#endif

#define SORT_BY_NAME 0
#define SORT_BY_FRAME 1
#define ALL_CARDS_SORT_MODE SORT_BY_FRAME
#if ALL_CARDS_SORT_MODE != SORT_BY_NAME && ALL_CARDS_SORT_MODE != SORT_BY_FRAME
#error Choose SORT_BY_NAME or SORT_BY_FRAME for All Cards
#endif

extern s32 data_ov008_0217c9a0; // Card List slot among the five list views
extern BOOL func_ov008_02154570(CardListMenu *menu, s32 pack); // Build the card rows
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
            CardList_SetSortMode(menu, list, pack ? SORT_BY_FRAME : ALL_CARDS_SORT_MODE);
            // Initialize all seven filters before sorting the new list.
            CardList_SetFilter(menu, list, 0, FILTER_OFF);
            CardList_SetFilter(menu, list, FILTER_FRAME, pack ? FILTER_OFF : ALL_CARDS_FRAME_FILTER);
            CardList_SetFilter(menu, list, 2, FILTER_OFF);
            CardList_SetFilter(menu, list, 3, FILTER_OFF);
            CardList_SetFilter(menu, list, 4, FILTER_OFF);
            CardList_SetFilter(menu, list, 5, FILTER_OFF);
            CardList_SetFilter(menu, list, 6, FILTER_OFF);
            func_ov008_021541f0(menu, list);
        }
    }
    menu->pack = pack;
    return TRUE;
}
#pragma optimize_for_size reset

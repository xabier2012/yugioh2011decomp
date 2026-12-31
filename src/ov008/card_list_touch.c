// Card List touch targets and the active-filter indicator shared by the list views.
#include "ov008/card_list_touch.h"

#include "ov008/card_list_view.h"

extern CardListMenu data_ov008_021fe2c4;

#define CARD_LIST_TAP_TO_CLEAR FALSE
#define CARD_LIST_MODE 6
#define CLEAR_FILTERS 6

// Inclusive coordinates on the lower screen. Action 32 is ignored in mode 6.
CardListTouchArea gCardListTouchAreas[7] = {
    {234, 169, 254, 189, 0},
    {0, 1, 28, 28, 2},
    {31, 1, 51, 28, 3},
    {53, 1, 71, 28, 4},
    {224, 0, 255, 14, 5},
    {175, 167, 200, 190, 32},
    {203, 167, 228, 190, 33},
};

#pragma optimize_for_size off
BOOL CardList_UpdateFilterState(CardListView *view)
{
    BOOL active = FALSE;
    s32 filter;

    for (filter = 0; filter < 7; filter++) {
        if (CardList_GetFilter(&data_ov008_021fe2c4, view->list, filter) >= 0) {
            active = TRUE;
            break;
        }
    }
    view->filterActive = active;
#if CARD_LIST_TAP_TO_CLEAR
    if (view->mode == CARD_LIST_MODE) {
        const CardListTouchArea title = {80, 2, 220, 22, CLEAR_FILTERS};
        const CardListTouchArea original = {175, 167, 200, 190, 32};

        if (active && data_ov008_021fe2c4.pack == 0) {
            gCardListTouchAreas[5] = title;
        } else {
            gCardListTouchAreas[5] = original;
        }
    }
#endif
    return TRUE;
}
#pragma optimize_for_size reset

// The five list views keep separate sorting and filtering settings.
#include "ov008/card_list_view.h"

extern s16 data_ov008_021fd190[5];
extern s16 data_ov008_021fd1a8[5][7];

BOOL CardList_SetSortMode(CardListMenu *menu, s32 list, s32 mode)
{
    data_ov008_021fd190[list] = mode;
    return TRUE;
}

s32 CardList_GetSortMode(CardListMenu *menu, s32 list)
{
    return data_ov008_021fd190[list];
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

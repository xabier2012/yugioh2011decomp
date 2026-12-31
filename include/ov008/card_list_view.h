#ifndef OV008_CARD_LIST_VIEW_H
#define OV008_CARD_LIST_VIEW_H

#include "types.h"

typedef struct {
    /* 0x0000 */ u8 unk_0000[0xD8E0];
    /* 0xD8E0 */ s32 pack;
    /* 0xD8E4 */ u8 unk_D8E4[0xD9FC - 0xD8E4];
    /* 0xD9FC */ BOOL groupByAcquisition;
} CardListMenu;

BOOL CardList_InitView(CardListMenu *menu, s32 pack);
BOOL CardList_SetSortMode(CardListMenu *menu, s32 list, s32 mode);
s32 CardList_GetSortMode(CardListMenu *menu, s32 list);
BOOL CardList_SetFilter(CardListMenu *menu, s32 list, s32 filter, s32 value);
s32 CardList_GetFilter(CardListMenu *menu, s32 list, s32 filter);

#endif // OV008_CARD_LIST_VIEW_H

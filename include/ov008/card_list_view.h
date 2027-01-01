#ifndef OV008_CARD_LIST_VIEW_H
#define OV008_CARD_LIST_VIEW_H

#include "types.h"

#define SORT_BY_NAME 0
#define SORT_BY_FRAME 1

typedef struct {
    /* 0x0000 */ u8 unk_0000[0xD8E0];
    /* 0xD8E0 */ s32 pack;
    /* 0xD8E4 */ u8 unk_D8E4[0xD9FC - 0xD8E4];
    /* 0xD9FC */ BOOL groupByAcquisition;
} CardListMenu;

extern s32 data_ov008_0217c9a0; // Card List slot among the five list views
extern s16 gCardListSortModes[5];

BOOL CardList_BuildSortMask(CardListMenu *menu, s32 list);
s32 CardList_CompareRowCid(const void *left, const void *right);
s32 CardList_CompareDeckCid(const void *left, const void *right);
BOOL CardList_InitView(CardListMenu *menu, s32 pack);
BOOL CardList_SetSortMode(CardListMenu *menu, s32 list, s32 mode);
s32 CardList_GetSortMode(CardListMenu *menu, s32 list);
BOOL CardList_SetFilter(CardListMenu *menu, s32 list, s32 filter, s32 value);
s32 CardList_GetFilter(CardListMenu *menu, s32 list, s32 filter);

#endif // OV008_CARD_LIST_VIEW_H

#ifndef OV008_CARD_LIST_VIEW_H
#define OV008_CARD_LIST_VIEW_H

#include "types.h"

#define SORT_BY_NAME 0
#define SORT_BY_FRAME 1

typedef struct {
    /* 0x0 */ u16 cid;
    /* 0x2 */ u8 copies;
    /* 0x3 */ u8 unk_3;
} CardListRow;

typedef struct {
    /* 0x0000 */ u8 unk_0000[0xD8E0];
    /* 0xD8E0 */ s32 pack;
    /* 0xD8E4 */ u8 unk_D8E4[0xD9FC - 0xD8E4];
    /* 0xD9FC */ BOOL groupByAcquisition;
    /* 0xDA00 */ u8 unk_DA00[0x16D18 - 0xDA00];
    /* 0x16D18 */ CardListRow collection[4306];
    /* 0x1B060 */ u8 unk_1B060[0x400];
    /* 0x1B460 */ CardListRow rows1[256];
    /* 0x1B860 */ u8 unk_1B860[0x600];
    /* 0x1BE60 */ CardListRow rows2[128];
    /* 0x1C060 */ u8 unk_1C060[0x400];
    /* 0x1C460 */ CardListRow rows3[128];
    /* 0x1C660 */ u8 unk_1C660[0x600];
    /* 0x1CC60 */ CardListRow rows4[256];
    /* 0x1D060 */ u8 unk_1D060[0x400];
    /* 0x1D460 */ u16 filteredCount[5];
    /* 0x1D46A */ u16 visibleCount[5];
} CardListMenu;

extern s32 data_ov008_0217c9a0; // Card List slot among the five list views
extern s16 gCardListSortModes[5];

BOOL CardList_BuildSortMask(CardListMenu *menu, s32 list);
s32 CardList_CompareRowCid(const void *left, const void *right);
s32 CardList_CompareDeckCid(const void *left, const void *right);
BOOL CardList_InitView(CardListMenu *menu, s32 pack);
BOOL CardList_SortVisibleRows(CardListMenu *menu, s32 list);
BOOL CardList_SetSortMode(CardListMenu *menu, s32 list, s32 mode);
s32 CardList_GetSortMode(CardListMenu *menu, s32 list);
BOOL CardList_SetFilter(CardListMenu *menu, s32 list, s32 filter, s32 value);
s32 CardList_GetFilter(CardListMenu *menu, s32 list, s32 filter);

#endif // OV008_CARD_LIST_VIEW_H

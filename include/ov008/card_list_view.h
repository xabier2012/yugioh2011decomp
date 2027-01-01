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
    /* 0xDA00 */ CardListRow source[4306];
    /* 0x11D48 */ CardListRow source1[256];
    /* 0x12148 */ CardListRow source2[128];
    /* 0x12348 */ CardListRow source3[128];
    /* 0x12548 */ CardListRow source4[256];
    /* 0x12948 */ u16 sourceCount[5];
    /* 0x12952 */ u16 sourceTotal[5]; // Copies in deck views, rows in Card List
    /* 0x1295C */ u8 unk_1295C[0x129D0 - 0x1295C];
    /* 0x129D0 */ CardListRow filtered[4306];
    /* 0x16D18 */ CardListRow collection[4306];
    /* 0x1B060 */ CardListRow filtered1[256];
    /* 0x1B460 */ CardListRow rows1[256];
    /* 0x1B860 */ u8 unk_1B860[0x400];
    /* 0x1BC60 */ CardListRow filtered2[128];
    /* 0x1BE60 */ CardListRow rows2[128];
    /* 0x1C060 */ u8 unk_1C060[0x200];
    /* 0x1C260 */ CardListRow filtered3[128];
    /* 0x1C460 */ CardListRow rows3[128];
    /* 0x1C660 */ u8 unk_1C660[0x200];
    /* 0x1C860 */ CardListRow filtered4[256];
    /* 0x1CC60 */ CardListRow rows4[256];
    /* 0x1D060 */ u8 unk_1D060[0x400];
    /* 0x1D460 */ u16 filteredCount[5];
    /* 0x1D46A */ u16 visibleCount[5];
    /* 0x1D474 */ u8 unk_1D474[0x1D938 - 0x1D474];
    /* 0x1D938 */ u16 *linkedCids;
    /* 0x1D93C */ s32 linkedCount;
} CardListMenu;

typedef struct {
    /* 0x0 */ u16 sort;
    /* 0x2 */ u16 filter;
} CardListMasks;

extern s32 data_ov008_0217c9a0; // Card List slot among the five list views
extern s16 gCardListFilters[5][7];
extern s32 data_ov008_0217c9b4;
extern s32 data_ov008_0217c9b0;
extern s32 data_ov008_0217c9ac;
extern s32 data_ov008_0217c9a8;
extern s16 gCardListSortModes[5];
extern CardListMasks gCardListMasks;

BOOL CardList_ClearRows(CardListMenu *menu, s32 list, BOOL filtered);
BOOL CardList_BuildModeRows(CardListMenu *menu);
BOOL CardList_BuildCollectionRows(CardListMenu *menu);
BOOL CardList_BuildPackRows(CardListMenu *menu, s32 pack);
BOOL CardList_MatchesFilters(s32 list, s32 cid);
BOOL CardList_FilterRows(CardListMenu *menu, s32 list);
BOOL CardList_CopyVisibleRows(CardListMenu *menu, s32 list, BOOL filtered);
BOOL CardList_LoadLinks(CardListMenu *menu);
BOOL CardList_FreeLinks(CardListMenu *menu);
BOOL CardList_FindLinks(CardListMenu *menu, s32 cid, BOOL probe, BOOL display);
s32 CardList_GetLinkCount(CardListMenu *menu);
s32 CardList_GetLinkCid(CardListMenu *menu, s32 index);
s32 CardList_CompareLinkCid(const void *left, const void *right);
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

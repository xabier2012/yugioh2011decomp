#ifndef OV008_CARD_LIST_TOUCH_H
#define OV008_CARD_LIST_TOUCH_H

#include "types.h"

typedef struct {
    /* 0x000 */ u8 unk_000[0x10C];
    /* 0x10C */ s32 mode;
    /* 0x110 */ u8 unk_110[0xC];
    /* 0x11C */ s32 list;
    /* 0x120 */ u8 unk_120[0x3C];
    /* 0x15C */ BOOL filterActive;
} CardListView;

typedef struct {
    /* 0x0 */ s16 left;
    /* 0x2 */ s16 top;
    /* 0x4 */ s16 right;
    /* 0x6 */ s16 bottom;
    /* 0x8 */ s32 action;
} CardListTouchArea;

extern CardListTouchArea gCardListTouchAreas[7];

BOOL CardList_UpdateFilterState(CardListView *view);

#endif // OV008_CARD_LIST_TOUCH_H

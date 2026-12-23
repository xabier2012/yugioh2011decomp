#ifndef OV003_DUEL_FIELD_H
#define OV003_DUEL_FIELD_H

#include "ov003/duel_hand.h"

// Known fields through the hand marker timer. The field continues past +0x97C.
typedef struct {
    /* 0x000 */ u8 unk_000[0x610];
    /* 0x610 */ DuelHand hands[2];
    /* 0x898 */ u8 unk_898[0x18];
    /* 0x8B0 */ u32 selectable[2];
    /* 0x8B8 */ u16 cursor;
    /* 0x8BA */ u16 unk_8BA;
    /* 0x8BC */ u16 savedCursor;
    /* 0x8BE */ u8 unk_8BE[0xB2];
    /* 0x970 */ BOOL handMarkers[2];
    /* 0x978 */ s32 handRepeat;
} DuelField;

typedef struct {
    /* 0x0 */ s32 x;
    /* 0x4 */ s32 y;
} HandMarkerPos;

extern HandMarkerPos gDuelHandMarkerPos[2][2];

void DuelField_DrawHandMarker(DuelField *field, s32 row, s32 arrow, BOOL pressed);
BOOL DuelField_TouchHandMarker(DuelField *field, s32 side, s32 arrow, s32 x, s32 y);
void DuelField_UpdateHandMarkers(DuelField *field);
void DuelField_SetHandMarkers(DuelField *field, s32 row, BOOL enabled);

#endif // OV003_DUEL_FIELD_H

#ifndef OV003_DUEL_FIELD_H
#define OV003_DUEL_FIELD_H

#include "ov003/duel_hand.h"

typedef struct {
    u16 side : 1;
    u16 zone : 5;
    u16 index : 8;
    u16 flags : 2;
} DuelFieldCursor;

// Known fields through the hand marker timer. The field continues past +0x97C.
typedef struct {
    /* 0x000 */ u8 unk_000[0x610];
    /* 0x610 */ DuelHand hands[2];
    /* 0x898 */ u8 unk_898[0x18];
    /* 0x8B0 */ u32 selectable[2];
    /* 0x8B8 */ DuelFieldCursor cursor;
    /* 0x8BA */ u16 unk_8BA;
    /* 0x8BC */ DuelFieldCursor savedCursor;
    /* 0x8BE */ u8 unk_8BE[0x56];
    /* 0x914 */ s32 unk_914;
    /* 0x918 */ u8 unk_918[0x58];
    /* 0x970 */ BOOL handMarkers[2];
    /* 0x978 */ s32 handRepeat;
} DuelField;

typedef struct {
    /* 0x0 */ s32 x;
    /* 0x4 */ s32 y;
} HandMarkerPos;

extern HandMarkerPos gDuelHandMarkerPos[2][2];

extern struct {
    /* 0x0 */ u32 unk_0;
    /* 0x4 */ u32 flags;
} data_ov003_02299114;

// The upper hand belongs to the player opposite the viewer.
static inline s32 DuelField_HandRow(s32 side)
{
    return side == ((data_ov003_02299114.flags & 1) ^ 1);
}

void DuelField_Draw(DuelField *field);
void DuelField_DrawHandMarker(DuelField *field, s32 row, s32 arrow, BOOL pressed);
BOOL DuelField_TouchHandMarker(DuelField *field, s32 side, s32 arrow, s32 x, s32 y);
void DuelField_UpdateHandMarkers(DuelField *field);
void DuelField_SetHandMarkers(DuelField *field, s32 row, BOOL enabled);

#endif // OV003_DUEL_FIELD_H

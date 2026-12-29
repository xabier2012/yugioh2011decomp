#ifndef OV003_DUEL_EFFECT_CHOICE_H
#define OV003_DUEL_EFFECT_CHOICE_H

#include "ov003/duel_last_turn.h"

typedef struct {
    /* 0x00 */ u8 unk_00[0x24];
    /* 0x24 */ u16 choice;
} DuelEffectSelection;

extern DuelEffectSelection data_ov003_0229de54;

void Duel_AppendEffectChoice(DuelEffectSource *source, u16 choice);
void Duel_RequestRace(s32 side, u16 cid, u16 arg);
BOOL Duel_SelectEffectRace(DuelEffectSource *source);
void DuelSelection_StartAttribute(s32 side, s32 cid, s32 low, s32 high);
BOOL Duel_SelectEffectAttribute(DuelEffectSource *source);
void Duel_RequestAttributes(s32 side, s32 cid, s32 message, s32 count, s32 mask);
BOOL DuelSelection_UpdateAttributes(s32 side, s32 cid, s32 arg);

#endif // OV003_DUEL_EFFECT_CHOICE_H

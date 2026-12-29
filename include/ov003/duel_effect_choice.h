#ifndef OV003_DUEL_EFFECT_CHOICE_H
#define OV003_DUEL_EFFECT_CHOICE_H

#include "ov003/duel_last_turn.h"

typedef struct {
    /* 0x00 */ u8 unk_00[0x24];
    /* 0x24 */ u16 choice;
} DuelEffectSelection;

typedef struct {
    /* 0x00 */ u8 unk_00[0x58];
    /* 0x58 */ u32 unk_58;
} DuelChoiceState;

extern DuelChoiceState data_ov003_0229a9fc;

extern DuelEffectSelection data_ov003_0229de54;

void Duel_AppendEffectChoice(DuelEffectSource *source, u16 choice);
s32 Duel_GetTargetArgument(DuelEffectSource *source);
BOOL Duel_SelectEffectTarget(DuelEffectSource *source);
void Duel_AppendFieldTarget(DuelEffectSource *source, s32 side, s32 slot);
void Duel_AppendTargetChoice(DuelEffectSource *source, s32 side, s32 zone, s32 instance);
void Duel_AppendInstanceTarget(DuelEffectSource *source, s32 side, s32 zone, s32 instance);
void Duel_QueueInstanceTarget(s32 side, s32 zone, s32 instance, s32 index);
void Duel_RequestRace(s32 side, u16 cid, u16 arg);
BOOL Duel_SelectEffectRace(DuelEffectSource *source);
void DuelSelection_StartAttribute(s32 side, s32 cid, s32 low, s32 high);
BOOL Duel_SelectEffectAttribute(DuelEffectSource *source);
void Duel_RequestAttributes(s32 side, s32 cid, s32 message, s32 count, s32 mask);
BOOL DuelSelection_UpdateAttributes(s32 side, s32 cid, s32 arg);

#endif // OV003_DUEL_EFFECT_CHOICE_H

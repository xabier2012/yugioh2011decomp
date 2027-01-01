#ifndef OV003_DUEL_EFFECT_CHOICE_H
#define OV003_DUEL_EFFECT_CHOICE_H

#include "ov003/duel_last_turn.h"

#define CID_PYRAMID_ENERGY 0x153D

typedef union {
    struct {
        u16 side : 1;
        u16 zone : 4;
        u16 instance : 9;
        u16 unk_14 : 2;
    };
    u16 value;
} DuelPackedTarget;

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
BOOL Duel_IsMonsterEffectSource(const DuelEffectSource *source);
void Duel_AppendFieldChoice(DuelEffectSource *source, s32 side, s32 slot);
void Duel_AppendFieldTarget(DuelEffectSource *source, s32 side, s32 slot);
void Duel_AppendTargetChoice(DuelEffectSource *source, s32 side, s32 zone, s32 instance);
void Duel_AppendInstanceTarget(DuelEffectSource *source, s32 side, s32 zone, s32 instance);
void Duel_QueueInstanceTarget(s32 side, s32 zone, s32 instance, s32 index);
void Duel_RequestRace(s32 side, u16 cid, u16 arg);
BOOL Duel_SelectEffectRace(DuelEffectSource *source);
BOOL Duel_SelectEffectName(DuelEffectSource *source);
void DuelSelection_Start(s32 side, s32 kind, u16 value, u16 arg);
void DuelSelection_StartHandPenalty(s32 side, s32 argument);
void DuelSelection_StartOtherHand(s32 side, s32 sourceCid, s32 filter);
void DuelSelection_StartOwnHand(s32 side, s32 cid);
void DuelSelection_StartOwnHandWithArg(s32 side, s32 cid, s32 argument);
void DuelSelection_StartAttribute(s32 side, s32 cid, s32 low, s32 high);
s32 Duel_GetOptionLabel(s32 cid, s32 index);
void Duel_RequestLabeledOption(DuelEffectSource *source, s32 message, s32 first, s32 second, s32 third,
                               s32 fourth, s32 mask);
BOOL Duel_SelectLabeledOption(DuelEffectSource *source);
s32 Duel_QueueMonsterStatEffects(DuelEffectSource *source);
BOOL Duel_SelectEffectAttribute(DuelEffectSource *source);
void Duel_RequestAttributes(s32 side, s32 cid, s32 message, s32 count, s32 mask);
BOOL DuelSelection_UpdateAttributes(s32 side, s32 cid, s32 arg);

#endif // OV003_DUEL_EFFECT_CHOICE_H

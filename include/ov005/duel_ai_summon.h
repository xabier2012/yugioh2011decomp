#ifndef OV005_DUEL_AI_SUMMON_H
#define OV005_DUEL_AI_SUMMON_H

#include "ov005/duel_ai_effect.h"

typedef struct {
    /* 0x00 */ s16 cid;
    /* 0x02 */ s16 otherCid;
    /* 0x04 */ u8 unk_04[0x10 - 4];
    /* 0x10 */ s32 attack;
    /* 0x14 */ u8 unk_14[0x48 - 0x14];
} DuelAISummonCandidate;

typedef struct {
    /* 0x00 */ s8 index;
    /* 0x01 */ s8 unk_01;
    /* 0x02 */ s8 zone;
    /* 0x03 */ u8 unk_03 : 3;
    /* 0x03 */ u8 option : 3;
    /* 0x03 */ u8 special : 1;
    /* 0x03 */ u8 unk_03_7 : 1;
    /* 0x04 */ u32 mode : 2;
    /* 0x04 */ u32 unk_04 : 1;
    /* 0x04 */ u32 found : 1;
    /* 0x04 */ u32 instance : 14;
    /* 0x04 */ u32 cid : 14;
    /* 0x08 */ u32 unk_08[5];
} DuelAISummonPlan;

BOOL DuelAI_TrySaveSummonPlan(s32 side, s32 sourceCid, DuelAISummonCandidate *candidate,
                              DuelAISummonPlan *plan, DuelAIEffectDetails *best);

typedef u32 (*DuelAISummonFilter)(s32 side, s32 index, s32 mode);

s32 DuelAI_StepHandSummonSearch(s32 side, DuelAISummonFilter filter, s32 mode);

#endif // OV005_DUEL_AI_SUMMON_H

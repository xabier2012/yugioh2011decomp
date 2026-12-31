#ifndef OV005_DUEL_AI_SUMMON_H
#define OV005_DUEL_AI_SUMMON_H

#include "ov005/duel_ai_candidate.h"
#include "ov005/duel_ai_effect.h"

// Let Double Summon preview a hand summon before the spell grants it.
#define AI_PREVIEW_DOUBLE_SUMMON FALSE

typedef struct {
    /* 0x00 */ s16 cid;
    /* 0x02 */ s16 otherCid;
    /* 0x04 */ u8 unk_04[0x10 - 4];
    /* 0x10 */ s32 attack;
    /* 0x14 */ u8 unk_14[0x24 - 0x14];
} DuelAISummonCandidate;

typedef struct {
    /* 0x00 */ s8 index;
    /* 0x01 */ s8 unk_01;
    /* 0x02 */ s8 zone;
    /* 0x03 */ u8 tributeCount : 3;
    /* 0x03 */ u8 option : 3;
    /* 0x03 */ u8 special : 1;
    /* 0x03 */ u8 unk_03_7 : 1;
    /* 0x04 */ u32 mode : 2;
    /* 0x04 */ u32 unk_04 : 1;
    /* 0x04 */ u32 found : 1;
    /* 0x04 */ u32 instance : 14;
    /* 0x04 */ u32 cid : 14;
    /* 0x08 */ u16 tributes[10]; // Storage up to the next structure. Entries may repeat.
} DuelAISummonPlan;

typedef struct {
    /* 0x00 */ DuelAISummonPlan plan;
    /* 0x1C */ DuelAIEffectDetails details;
} DuelAISummonSnapshot;

typedef struct {
    /* 0x00 */ s16 stage;
    /* 0x02 */ s16 step;
    /* 0x04 */ u16 simulationStep;
    /* 0x06 */ s16 index;
    /* 0x08 */ u16 actions : 5;
    /* 0x08 */ u16 unk_08 : 11;
    /* 0x0A */ u16 unk_0A;
    /* 0x0C */ u16 targetAttack;
    /* 0x0E */ s16 instance;
    /* 0x10 */ u32 options[6];
    /* 0x28 */ DuelAISummonCandidate candidate;
    /* 0x4C */ u8 unk_4C[0x70 - 0x4C];
    /* 0x70 */ DuelAISummonPlan plan;
    /* 0x8C */ DuelAIEffectDetails best;
    /* 0x188 */ DuelAISummonSnapshot saved;
    /* 0x2A0 */ u8 unk_2A0[0x56C - 0x2A0];
} DuelAISummonSearch;

typedef struct {
    /* 0x00000 */ s16 side;
    /* 0x00002 */ u8 unk_00002[0x25508 - 2];
    /* 0x25508 */ DuelAIEffectDetails details;
    /* 0x25604 */ u8 unk_25604[0x25674 - 0x25604];
    /* 0x25674 */ DuelAISummonSearch search;
} DuelAISummonWork;

BOOL DuelAI_RunSummonSimulation(s32 side, s32 fieldSide, s32 index, s32 instance, s32 mode, s32 count, u16 *tributes,
                                s32 sourceCid, s32 argument, DuelAISummonCandidate *candidate, s32 sourceMode, s32 option,
                                u32 flags);
s32 DuelAI_StepFieldSummonPlan(s32 side, s32 zone, DuelAISummonCandidate *candidate, DuelAISummonPlan *plan,
                               DuelAISummonSearch *search);
BOOL DuelAI_TrySaveSummonPlan(s32 side, s32 sourceCid, DuelAISummonCandidate *candidate,
                              DuelAISummonPlan *plan, DuelAIEffectDetails *best);

typedef u32 (*DuelAISummonFilter)(s32 side, s32 zone, s32 index);

#if AI_PREVIEW_DOUBLE_SUMMON
BOOL DuelAI_PreviewExtraSummon(s32 side, const DuelAICandidate *card, s32 mode, s32 argument);
#endif
s32 func_ov005_022d10cc(s32 side, s32 cid, s32 a, s32 b, s32 option);
s32 DuelAI_EstimateSummonTributes(s32 side, s32 instance, s32 arg2, s32 sourceCid);
s32 DuelAI_AdjustSummonMode(s32 side, s32 instance, s32 arg2, s32 mode);
BOOL DuelAI_ResetHandSummonOptions(s32 side, u32 *options);
void DuelAI_BuildHandSummonOptions(s32 side, u32 *options, DuelAISummonFilter filter, s32 mode,
                                   s32 requestedIndex, BOOL firstPass);
s32 DuelAI_PruneAlternateSummons(s32 side, u32 *options);
s32 DuelAI_CollectHandSummonOptions(s32 side, u32 *options, DuelAISummonFilter filter, s32 mode, s32 requestedIndex);
u32 DuelAI_GetSummonActions(s32 side, s32 instance, s32 mode, s32 argument, BOOL filtered);

BOOL DuelAI_RunSummonSearch(s32 side, u32 actions, DuelAISummonFilter filter, s32 mode, s32 argument);
BOOL DuelAI_RunAutoSummonSearch(s32 side, DuelAISummonFilter filter, s32 mode, s32 argument);
s32 DuelAI_StepSummonSearch(s32 side);
s32 DuelAI_StepGeminiSummonSearch(s32 side, DuelAISummonFilter filter, s32 mode);
BOOL DuelAI_PrepareHandSummonAction(s32 side, s32 cid, s32 instance, s32 action, DuelAISummonPlan *plan, s32 mode);
s32 DuelAI_StepHandSimulation(s32 side, s32 index, DuelAISummonCandidate *candidate, s32 *priority, DuelAISummonPlan *plan,
                               DuelAISummonFilter filter, s32 mode, s32 option);
s32 DuelAI_PreviewHandSummon(s32 side, s32 index, DuelAISummonCandidate *candidate, s32 action, DuelAISummonPlan *plan);
s32 DuelAI_StepHandSummonSearch(s32 side, DuelAISummonFilter filter, s32 mode);

#endif // OV005_DUEL_AI_SUMMON_H

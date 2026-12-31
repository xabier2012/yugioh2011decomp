#ifndef OV005_DUEL_AI_RULES_H
#define OV005_DUEL_AI_RULES_H

#include "ov005/duel_ai_candidate.h"

typedef struct {
    /* 0x00 */ u8 unk_00[0x40];
    /* 0x40 */ s32 ruleDepth;
} DuelAIContext;

extern DuelAIContext data_ov003_0229a9fc;

struct DuelAICandidate {
    /* 0x00 */ u16 cid;
    /* 0x02 */ u8 side;
    /* 0x03 */ u8 zone;
    /* 0x04 */ u8 unk_04[2];
    /* 0x06 */ u8 sideXor;
    /* 0x07 */ u8 unk_07;
    /* 0x08 */ u8 unk_08[0x10 - 0x08];
    /* 0x10 */ u8 targetCount;
    /* 0x11 */ u8 unk_11;
    /* 0x12 */ u16 unk_12;
    /* 0x14 */ u8 work[12];
    /* 0x20 */ u8 unk_20[4];
}; // size 0x24

typedef s32 DuelAIRuleCallback(DuelAICandidate *card, const DuelAICandidate *other, u16 param);

struct DuelAIRule {
    /* 0x0 */ u32 cid : 14;
    /* 0x0 */ u32 unk_0_14 : 4;
    /* 0x0 */ u32 param : 14;
    /* 0x4 */ DuelAIRuleCallback *callback;
}; // size 8

extern DuelAICandidate data_ov003_0229a7fc[];
// Append one main-phase rule. 0 disables it, 1 accepts any deck,
// and 2 through 300 select a single opponent deck list row.
#define AI_PLAY_DD_DESIGNATOR 0
#if AI_PLAY_DD_DESIGNATOR < 0 || AI_PLAY_DD_DESIGNATOR >= 301
#error AI_PLAY_DD_DESIGNATOR must be between 0 and 300
#endif
#if AI_PLAY_DD_DESIGNATOR > 1
extern DuelAIRuleCallback DuelAI_CheckDesignatorDeck;
#endif
extern const DuelAIRule gDuelAIMainRules[1240 + (AI_PLAY_DD_DESIGNATOR != 0)];

s32 DuelAI_GetEffectArgument(const DuelAICandidate *card);
s32 DuelAI_EvaluateEffectMode(const DuelAICandidate *card, s32 mode, const s32 *argument);
extern DuelAIRuleCallback DuelAI_CheckEffectMode;
s32 DuelAI_EvaluateFusion(DuelAICandidate *card, const DuelAICandidate *other, s32 flags);
BOOL DuelAI_CheckTurtleFusion(const s16 *side);
BOOL DuelAI_CheckFusionWithoutTurtle(const s16 *side);
BOOL DuelAI_CheckFusionWithoutGate(const s16 *side);
extern DuelAIRuleCallback DuelAI_CheckFusion;
extern DuelAIRuleCallback DuelAI_CheckIndexedFusion;
BOOL DuelAI_HasSingleTarget(const DuelAICandidate *card);
BOOL DuelAI_PreviewFieldTarget(s32 side, s32 targetCid, s32 instance, s32 sourceCid, BOOL started);
s32 DuelAI_GetFieldScore(s32 side);
s32 DuelAI_GetSecondaryFieldScore(s32 side);
s32 DuelAI_GetFieldScoreDelta(s32 side);

u32 DuelAI_GetCandidateFieldMask(const DuelAICandidate *card);
extern DuelAIRuleCallback func_ov005_02310d3c;
extern DuelAIRuleCallback DuelAI_CheckArchfiendsOath;
extern DuelAIRuleCallback DuelAI_CheckDoubleSummon;
extern DuelAIRuleCallback DuelAI_CheckChainSummoning;
extern DuelAIRuleCallback DuelAI_CheckPrimeMaterial;
extern DuelAIRuleCallback DuelAI_CheckRivalry;
extern DuelAIRuleCallback DuelAI_CheckGozenMatch;
extern DuelAIRuleCallback DuelAI_HasEnoughEffectTargets;
extern DuelAIRuleCallback DuelAI_HasEnoughEffectOptions;
s32 DuelAI_RunRule(DuelAICandidate *card, const DuelAICandidate *other, const DuelAIRule *rule);
s32 DuelAI_CountRules(s32 side, const DuelAIRule *rules, s32 arg2);
const DuelAIRule *DuelAI_GetRule(s32 side, const DuelAIRule *rules, s32 index);

#endif // OV005_DUEL_AI_RULES_H

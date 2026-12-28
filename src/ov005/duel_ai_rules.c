// Count and index the opponent's rule lists, including shared prefixes.
#pragma thumb on

#include "ov005/duel_ai_rules.h"
#include "variables.h"

typedef struct {
    /* 0x00 */ u8 unk_00[0x40];
    /* 0x40 */ s32 ruleDepth;
} DuelAIContext;

extern DuelAIContext data_ov003_0229a9fc;
extern DuelAICandidate *DuelAI_PushCandidates(const DuelAICandidate *card, s32 count);
extern BOOL DuelAI_PopCandidates(DuelAICandidate *card, s32 count);
extern void Duel_ClearMemory(void *dest, u32 size);
extern BOOL func_ov005_02352d34(const DuelAICandidate *card);
extern BOOL func_ov005_02351294(s32 side);

extern const DuelAIRule data_ov005_023918e8[6];
extern const DuelAIRule gDuelAIPrefixRules[188];
extern const DuelAIRule data_ov005_023918c0[5];
extern const DuelAIRule data_ov005_023918a0[4];
extern const DuelAIRule data_ov005_02391820[2];
extern const DuelAIRule data_ov005_02391aa0[21];
extern const DuelAIRule data_ov005_02391ee4[75];
extern const DuelAIRule data_ov005_02391b48[27];
extern const DuelAIRule gDuelAIPhaseSuffix[28];
extern const DuelAIRule data_ov005_0239213c[101];
extern const DuelAIRule data_ov005_02391970[9];
extern const DuelAIRule gDuelAIPhaseRules[487];
extern const DuelAIRule data_ov005_023919b8[12];
extern const DuelAIRule data_ov005_02392e4c[267];

s32 DuelAI_RunRule(DuelAICandidate *card, const DuelAICandidate *other, const DuelAIRule *rule) {
    s32 result = 0;
    BOOL nested = TRUE;

    if (DuelAI_PushCandidates(card, 1)) {
        card->unk_07 = 0;
        card->unk_12 = 0;
        Duel_ClearMemory(card->work, sizeof(card->work));
        if (other == NULL || card != other + 1 || !func_ov005_02352d34(card)) {
            nested = FALSE;
        }
        if (nested) {
            data_ov003_0229a9fc.ruleDepth++;
        }
        result = rule->callback(card, other, (u16)rule->param);
        if (nested) {
            data_ov003_0229a9fc.ruleDepth--;
        }
        DuelAI_PopCandidates(card, 1);
    }
    return result;
}

s32 DuelAI_CountRules(s32 side, const DuelAIRule *rules, s32 arg2) {
    if (rules == data_ov005_023918e8) {
        return ARRAY_COUNT(data_ov005_023918e8) + ARRAY_COUNT(gDuelAIPrefixRules) + ARRAY_COUNT(data_ov005_023918c0);
    }
    if (rules == gDuelAIPrefixRules) {
        return ARRAY_COUNT(gDuelAIPrefixRules);
    }
    if (rules == data_ov005_023918c0) {
        return ARRAY_COUNT(data_ov005_023918c0);
    }
    if (rules == data_ov005_023918a0) {
        return ARRAY_COUNT(data_ov005_023918a0);
    }
    if (rules == data_ov005_02391820) {
        return ARRAY_COUNT(data_ov005_02391820);
    }
    if (rules == gDuelAIMainRules) {
        return ARRAY_COUNT(gDuelAIMainRules) + ARRAY_COUNT(gDuelAIPrefixRules);
    }
    if (rules == data_ov005_02391aa0) {
        return ARRAY_COUNT(data_ov005_02391aa0) + ARRAY_COUNT(data_ov005_023918a0);
    }
    if (rules == data_ov005_02391ee4) {
        return func_ov005_02351294(side) ? ARRAY_COUNT(data_ov005_02391ee4) : 0;
    }
    if (rules == data_ov005_02391b48) {
        return ARRAY_COUNT(data_ov005_02391b48);
    }
    if (rules == gDuelAIPhaseSuffix) {
        if (gDuelState.phase != 3) {
            return 0;
        }
        return DuelAI_CountRules(side, gDuelAIPhaseRules, 0) + ARRAY_COUNT(gDuelAIPhaseSuffix);
    }
    if (rules == data_ov005_0239213c) {
        return ARRAY_COUNT(data_ov005_0239213c);
    }
    if (rules == data_ov005_02391970) {
        return ARRAY_COUNT(data_ov005_02391970);
    }
    if (rules == gDuelAIPhaseRules) {
        return ARRAY_COUNT(gDuelAIPhaseRules);
    }
    if (rules == data_ov005_023919b8) {
        return arg2 ? ARRAY_COUNT(data_ov005_023919b8) : 0;
    }
    if (rules == data_ov005_02392e4c) {
        return arg2 ? ARRAY_COUNT(data_ov005_02392e4c) : 0;
    }
    return 0;
}

// The caller limits the index to the active list.
const DuelAIRule *DuelAI_GetRule(s32 side, const DuelAIRule *rules, s32 index) {
    s32 count;

    if (rules == data_ov005_023918e8) {
        count = DuelAI_CountRules(side, data_ov005_023918e8, 0) - DuelAI_CountRules(side, gDuelAIPrefixRules, 0);
        if (index >= count) {
            return &gDuelAIPrefixRules[index - count];
        }
        count -= DuelAI_CountRules(side, data_ov005_023918c0, 0);
        if (index >= count) {
            return &data_ov005_023918c0[index - count];
        }
    } else if (rules == gDuelAIMainRules) {
        count = DuelAI_CountRules(side, gDuelAIPrefixRules, 0);
        if (index < count) {
            return &gDuelAIPrefixRules[index];
        }
        index -= count;
    } else if (rules == data_ov005_02391aa0) {
        count = DuelAI_CountRules(side, data_ov005_023918a0, 0);
        if (index < count) {
            return &data_ov005_023918a0[index];
        }
        index -= count;
    } else if (rules == gDuelAIPhaseSuffix) {
        count = DuelAI_CountRules(side, gDuelAIPhaseRules, 0);
        if (index < count) {
            return &gDuelAIPhaseRules[index];
        }
        index -= count;
    }
    return &rules[index];
}

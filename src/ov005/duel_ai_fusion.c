#pragma thumb on

#include "ov005/duel_ai_rules.h"

typedef struct {
    u8 unk_00[6];
    u16 index;
} FusionCursor;

typedef struct {
    u32 count;
    u8 unk_04[0xB3C - 4];
} FusionCount;

extern s32 data_ov003_0229abfc[];
extern FusionCursor *data_ov003_022c572c[];
// The count is at player offset 0x18. Keep the original symbol and stride.
extern FusionCount data_ov003_0229acac[];
extern s32 func_ov003_022325b5_unk(s32 cid);
extern s32 func_ov005_023139d1_unk(DuelAICandidate *card, const DuelAICandidate *other, s32 flags);

s32 DuelAI_EvaluateFusion(DuelAICandidate *card, const DuelAICandidate *other, s32 flags)
{
    s32 saved = data_ov003_0229abfc[0x74 / 4];
    s32 result;

    data_ov003_0229abfc[0x74 / 4] = func_ov003_022325b5_unk(card->cid);
    result = func_ov005_023139d1_unk(card, other, flags);
    data_ov003_0229abfc[0x74 / 4] = saved;
    return result;
}

s32 DuelAI_CheckFusion(DuelAICandidate *card, const DuelAICandidate *other, u16 param)
{
    return DuelAI_EvaluateFusion(card, other, 0);
}

s32 DuelAI_CheckIndexedFusion(DuelAICandidate *card, const DuelAICandidate *other, u16 param)
{
    FusionCursor *cursor = data_ov003_022c572c[0x70 / 4];
    s32 result;

    // Zero starts a new search. The evaluator takes a zero-based index.
    if (!cursor->index) {
        cursor->index++;
    }
    result = DuelAI_EvaluateFusion(card, other, 0x10000000 | (cursor->index - 1));
    if (!result) {
        cursor->index++;
        if (cursor->index > 16 || cursor->index > data_ov003_0229acac[(card->side ^ card->sideXor) & 1].count) {
            cursor->index = 0;
        }
    } else {
        cursor->index = 0;
    }
    return result;
}

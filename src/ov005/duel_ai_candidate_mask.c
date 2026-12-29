#pragma thumb on

#include "ov005/duel_ai_rules.h"
#include "ov005/duel_ai_field_score.h"

u32 DuelAI_GetCandidateFieldMask(const DuelAICandidate *card)
{
    s32 i;

    for (i = 0; i < FIELD_MASK_COUNT; i++) {
        if (card == &data_ov003_0229a7fc[i]) {
            return FIELD_WORK->masks[i];
        }
    }
    return 0;
}

// Choose among the options offered by a card's effect.
#pragma thumb on

#include "ov005/duel_ai_effect.h"

#include "card_lists.h"
#include "functions.h"
#include "ov005/duel_ai_candidate.h"
#include "ov005/duel_ai_lists.h"
#include "variables.h"

// Prefer an available option from 0 to 3 when no rule returns a choice.
// Zero keeps the original lowest-bit priority.
#define DUEL_AI_DECLARATION_FALLBACK 0
#if DUEL_AI_DECLARATION_FALLBACK < 0 || DUEL_AI_DECLARATION_FALLBACK > 3
#error DUEL_AI_DECLARATION_FALLBACK must be between 0 and 3
#endif

typedef struct {
    /* 0x00 */ s16 cid;
    /* 0x02 */ u16 unk_02;
    /* 0x04 */ s32 (*choose)(const DuelEffectSource *source, s32 cid, u32 mask);
} DuelAIDeclarationRule;

extern const DuelAIDeclarationRule data_ov005_02399f6c[53];
s32 func_ov005_0233e48c(const DuelEffectSource *source, s32 mode);
s32 func_ov005_0238a699_unk(const DuelEffectSource *source, s32 cid, u32 mask);

s32 DuelAI_ChooseDeclaration(DuelEffectSource *source, u32 mask)
{
    if (Duel_CountBits(mask) > 1) {
        s32 cid = DuelAI_ResolveSpeedSpell(source->cid);
        s32 result = -1;

        if ((mask & 4) && func_ov005_0233e48c(source, 0) >= 1) {
            return 2;
        }
        // The candidate stack saves and restores one 0x24-byte effect source.
        gDuelResponse.unk_14--;
        if (DuelAI_PushCandidates((const DuelAICandidate *)source, 1)) {
            const DuelAIDeclarationRule *rule =
                CardTable_Find(cid, data_ov005_02399f6c, ARRAY_COUNT(data_ov005_02399f6c), sizeof(DuelAIDeclarationRule));
            if (rule) {
                result = rule->choose(source, cid, mask);
            } else if (Card_IsUnionMonster(cid)) {
                result = func_ov005_0238a699_unk(source, cid, mask);
            }
            DuelAI_PopCandidates((DuelAICandidate *)source, 1);
        }
        gDuelResponse.unk_14++;
        if (result >= 0) {
            return result;
        }
    }

    // Bit 12 declines the fallback, even if a low option bit is set.
    if (mask & 0x1000) {
        return -1;
    }
#if DUEL_AI_DECLARATION_FALLBACK
    if (mask & (1u << DUEL_AI_DECLARATION_FALLBACK)) {
        return DUEL_AI_DECLARATION_FALLBACK;
    }
#endif
    if (mask & 1) {
        return 0;
    }
    if (mask & 2) {
        return 1;
    }
    if (mask & 4) {
        return 2;
    }
    if (mask & 8) {
        return 3;
    }
    return 0;
}

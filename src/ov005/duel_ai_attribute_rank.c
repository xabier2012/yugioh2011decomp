// Count attribute preferences across the side's registered cards.
#pragma thumb on

#include "ov005/duel_ai_lists.h"

#include "ov003/duel_card_registry.h"

s32 Duel_CountBits(u32 value);

u32 DuelAI_RankAttributes(s32 side, s32 cid, s32 count, u32 mask, BOOL allowNone)
{
    s32 i;
    u32 result = 0;
    s32 scores[8] = { 0 };
    s32 attribute;
    s32 best;

    if (!count || Duel_CountBits(mask) < count) {
        return 0;
    }
    for (i = 1; i < 512; i++) {
        if ((i & 1) == side) {
            s32 preference = DuelAI_GetAttributePreference(data_ov003_0229c33c[i].cid, TRUE);

            if (preference) {
                for (attribute = 0; attribute < 8; attribute++) {
                    if (preference & (1u << attribute)) {
                        scores[attribute]++;
                    }
                }
            }
        }
    }

    // The original loop keeps the winning bit eligible on the next pass.
    while (count > 0) {
        best = -1;
        for (attribute = 0; attribute < 8; attribute++) {
            if (!attribute && !allowNone) {
                continue;
            }
            if (attribute && !(mask & (1u << attribute))) {
                continue;
            }
            if (best < 0 || scores[attribute] > scores[best]) {
                best = attribute;
            }
        }
        result |= 1u << best;
        count--;
    }
    if (result & 1) {
        result = 0;
    }
    return result;
}

// Try the effect's preliminary choice before the general declaration rules.
#pragma thumb on

#include "ov005/duel_ai_effect.h"

#include "ov005/duel_ai_target.h"

s32 DuelAI_SelectEffectOption(DuelEffectSource *source, u32 mask)
{
    s32 result = DuelAI_ChoosePreliminaryOption(source, mask);
    if (result < 0) {
        result = DuelAI_ChooseDeclaration(source, mask);
    }
    return result;
}

s32 DuelAI_RecordEffectOption(DuelEffectSource *source, u32 mask)
{
    s32 result = DuelAI_SelectEffectOption(source, mask);
    if (result >= 0 && data_ov003_022c432c.current) {
        EffectRequest *request = data_ov003_022c432c.current;
        request->options = (request->options & ~0xFF00) | (((s16)result & 0xFF) << 8);
    }
    return result;
}

// Gozen Match and Battle of the Elements count distinct attributes on one side.
#pragma thumb on

#include "ov005/duel_ai_rules.h"

#include "ov003/duel_field_attribute.h"

s32 Duel_CountBits(u32 value);
s32 func_ov005_023511fc(s32 side);
BOOL DuelAI_IsMonsterSlotOccupied(s32 side, s32 zone);

s32 DuelAI_CheckGozenMatch(DuelAICandidate *card, const DuelAICandidate *other, u16 param)
{
    s32 side = card->side ^ card->sideXor;
    u32 attributes = 0;
    s32 zone;

    if (other != NULL) {
        return FALSE;
    }
    if (func_ov005_023511fc(side) > 0) {
        for (zone = 0; zone <= 4; zone++) {
            if (DuelAI_IsMonsterSlotOccupied(side, zone)) {
                attributes |= Duel_GetFieldAttributeMask(side, zone);
            }
        }
        return Duel_CountBits(attributes) == 1;
    }
    for (zone = 0; zone <= 4; zone++) {
        if (DuelAI_IsMonsterSlotOccupied(1 - side, zone)) {
            attributes |= Duel_GetFieldAttributeMask(1 - side, zone);
        }
    }
    return Duel_CountBits(attributes) > 1;
}

// Remove every other field card, then banish one hand card per step.
#pragma thumb on

#include "ov003/duel_sanctity.h"

#include "ov003/duel_effect_dispatch.h"
#include "ov003/duel_field_transfer.h"
#include "variables.h"

extern void Duel_QueueHandBanish(s32 side, s32 index);

BOOL Duel_PaySanctityCost(const DuelEffectSource *source, const void *context)
{
    u32 mask;

    if (Duel_SkipsActivationCost(source)) {
        return TRUE;
    }
    switch (gDuelEffectDispatch.costStep) {
    case 0:
        mask = 0xFFFFu << (source->side * 16);
        mask &= ~(1u << (source->slot + source->side * 16));
        Duel_QueueFieldTransferByCid(source->side, mask, FIELD_TO_BANISHED, 0, 0);
        gDuelEffectDispatch.costStep++;
        return FALSE;
    case 1:
        if (gDuelState.players[source->side & 1].handCount) {
            Duel_QueueHandBanish(source->side, 0);
            return FALSE;
        }
        gDuelEffectDispatch.costStep++;
        return FALSE;
    }
    return TRUE;
}

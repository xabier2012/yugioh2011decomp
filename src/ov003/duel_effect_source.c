// Field slots take precedence over the current and registered card IDs.
#pragma thumb on

#include "ov003/duel_effect_choice.h"
#include "ov003/duel_card_registry.h"

#include "card.h"

BOOL Duel_IsMonsterEffectSource(const DuelEffectSource *source)
{
    if (source->slot <= 4) {
        return TRUE;
    }
    if (source->slot > 10) {
        if (Card_GetInternalIdBit15(source->cid)) {
            return TRUE;
        }
        if (source->instance && Card_GetInternalIdBit15(data_ov003_0229c33c[source->instance].cid)) {
            return TRUE;
        }
    }
    return FALSE;
}

// DNA Transplant and two other effects share the attribute declaration.
#pragma thumb on

#include "ov003/duel_effect_choice.h"

#include "card.h"
#include "functions.h"
#include "ov003/duel_field_value.h"
#include "variables.h"

BOOL Duel_SelectEffectAttribute(DuelEffectSource *source)
{
    s32 attribute;

    switch (gDuelResponse.selectionStep) {
    case 0:
        if (source->instance != gDuelState.players[source->side & 1].field[source->slot].instanceLow
                + (gDuelState.players[source->side & 1].field[source->slot].instanceHigh << 1)
            || ((gDuelState.players[source->side & 1].field[source->slot].flags >> 26) & 1)) {
            return TRUE;
        }
        DuelSelection_StartAttribute(source->side, source->cid, 1, 0xFF);
        gDuelResponse.selectionStep++;
        return FALSE;
    case 1:
        attribute = gDuelSelectionResult.attribute;
        if (!Card_GetInternalIdBit15(source->cid)) {
            Duel_QueueFieldValue(source->side, source->slot, attribute);
        }
        Duel_AppendEffectChoice(source, attribute);
        func_ov003_021c3bc8(8 | (source->side ? DUEL_COMMAND_SIDE : 0), 4, attribute, 0);
        gDuelResponse.selectionStep++;
        return FALSE;
    default:
        return TRUE;
    }
}

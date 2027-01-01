#pragma thumb on

#include "ov003/duel_zone_move.h"

#include "functions.h"
#include "ov003/duel_choice_effect.h"
#include "ov003/duel_field_value.h"

s32 Duel_ResolveZoneMove(DuelEffectSource *source)
{
    if (source->instance != gDuelState.players[source->side & 1].field[source->slot].instanceLow
            + (gDuelState.players[source->side & 1].field[source->slot].instanceHigh << 1)
        || ((gDuelState.players[source->side & 1].field[source->slot].flags >> 26) & 1)) {
        return 0;
    }
    if (!Duel_CheckFieldEffectSource(source)) {
        return 0;
    }
    if (source->choiceCount) {
        s32 zone = (u8)(source->choices[0] >> 8);
        if (func_ov003_021ad760(source->side, zone)) {
            Duel_QueueCommand(60 | (source->side ? DUEL_COMMAND_SIDE : 0), source->side | (source->slot << 8),
                              source->side | ((u8)zone << 8), 1);
        }
    }
    return 0;
}

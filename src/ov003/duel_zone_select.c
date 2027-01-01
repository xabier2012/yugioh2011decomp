#pragma thumb on

#include "ov003/duel_zone_move.h"

#include "ov003/duel_effect_choice.h"
#include "ov003/duel_target_list.h"

BOOL Duel_SelectMoveZone(DuelEffectSource *source)
{
    switch (gDuelResponse.selectionStep) {
    case 0:
        Duel_ShowSelectionPrompt(source->side, 0x145);
        Duel_RequestFieldTarget(source->side, source->cid, 0, Duel_CanMoveToZone);
        gDuelResponse.selectionStep++;
        return FALSE;
    case 1:
        if (Duel_HasFieldSelection()) {
            s32 side = gDuelState.selectedSide;
            s32 zone = gDuelState.selectedZone + gDuelFieldSelection.selectedIndex;

            Duel_QueueFieldZone(side, zone);
            Duel_AppendEffectChoice(source, (u8)side | ((u8)zone << 8));
            gDuelResponse.selectionStep++;
            return FALSE;
        }
        gDuelResponse.selectionStep--;
        return FALSE;
    }
    return TRUE;
}

// Six effects ask for a card name. The request mode depends on the source card.
#pragma thumb on

#include "ov003/duel_effect_choice.h"

#include "functions.h"
#include "ov003/duel_field_value.h"
#include "ov003/duel_target_list.h"
#include "variables.h"

enum {
    PROHIBITION = 0x1368,
    DARK_DESIGNATOR = 0x1568,
    GREAT_PHANTOM_THIEF = 0x15DE,
    ARCHFIENDS_OATH = 0x169D,
    DD_DESIGNATOR = 0x16D3,
    MIND_CRUSH = 0x1803
};

BOOL Duel_SelectEffectName(DuelEffectSource *source)
{
    switch (gDuelResponse.selectionStep) {
    case 0:
        Duel_ShowSelectionPrompt(source->side, 145);
        gDuelResponse.selectionStep++;
        return FALSE;
    case 1:
        switch (source->cid) {
        case PROHIBITION:
            Duel_RequestTargetSelection(source->side, 76, source->cid, 0);
            break;
        case DARK_DESIGNATOR:
            Duel_RequestTargetSelection(source->side, 78, source->cid, 0);
            break;
        case GREAT_PHANTOM_THIEF:
        case ARCHFIENDS_OATH:
        case DD_DESIGNATOR:
        case MIND_CRUSH:
            Duel_RequestTargetSelection(source->side, 77, source->cid, 0);
            break;
        }
        gDuelResponse.selectionStep++;
        return FALSE;
    case 2:
        Duel_AppendEffectChoice(source, gDuelState.queryAnswer);
        Duel_QueueFieldValue(source->side, source->slot, source->choices[0]);
        gDuelResponse.selectionStep++;
        return FALSE;
    case 3:
        func_ov003_021c3bc8(8 | (source->side ? DUEL_COMMAND_SIDE : 0), 0, source->choices[0], 0);
        return TRUE;
    default:
        return TRUE;
    }
}

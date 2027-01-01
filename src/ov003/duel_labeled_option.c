// Labeled effect choices store a one-based value but announce the zero-based answer.
#pragma thumb on

#include "ov003/duel_effect_choice.h"

#include "functions.h"
#include "ov003/duel_field_value.h"
#include "variables.h"

enum {
    CID_EVIGISHKI_TETROGRE = 0x24AD,
    MESSAGE_PYRAMID_ENERGY = 0x7F,
    MESSAGE_CHOOSE_OPTION = 0x104,
};

BOOL Duel_SelectLabeledOption(DuelEffectSource *source)
{
    switch (gDuelResponse.selectionStep) {
    case 0: {
        s32 count = 2;
        s32 message = MESSAGE_CHOOSE_OPTION;

        switch (source->cid) {
        case CID_PYRAMID_ENERGY:
            message = MESSAGE_PYRAMID_ENERGY;
            break;
        case CID_EVIGISHKI_TETROGRE:
            count = 3;
            break;
        }
        Duel_RequestLabeledOption(source, message, Duel_GetOptionLabel(source->cid, 0),
                                  Duel_GetOptionLabel(source->cid, 1),
                                  count == 2 ? 0 : Duel_GetOptionLabel(source->cid, 2), 0, 15);
        gDuelResponse.selectionStep++;
        return FALSE;
    }
    case 1:
        Duel_AppendEffectChoice(source, gDuelState.queryAnswer + 1);
        Duel_QueueCommand(8 | (source->side ? DUEL_COMMAND_SIDE : 0), 2, source->cid, gDuelState.queryAnswer);
        return TRUE;
    }
    return FALSE;
}

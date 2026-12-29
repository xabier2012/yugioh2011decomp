// Single-target selection shared by monster, spell and trap effects.
#pragma thumb on

#include "ov003/duel_effect_choice.h"
#include "ov003/duel_target_list.h"

#include "variables.h"

enum {
    BUILD_LIST,
    REQUEST_TARGET,
    STORE_TARGET,
};

#define TARGET_PROMPT 94
#define SINGLE_TARGET_MODE 6
#define LAST_FIELD_SLOT 10

BOOL Duel_SelectEffectTarget(DuelEffectSource *source)
{
    s32 side = source->side ^ source->targetSideXor;
    s32 argument = Duel_GetTargetArgument(source);
    s32 count;

    switch (gDuelResponse.selectionStep) {
    case BUILD_LIST:
        count = Duel_BuildTargetList(side, source->cid, argument);
        if (!count) {
            return TRUE;
        }
        if (count == 1) {
            switch (source->cid) {
            case 0x2019: // Tuner Capture
            case 0x2147: // Regretful Rebirth
            case 0x21FE: // Spawn Alligator
            case 0x228B: // Infernity Reflector
                Duel_SetTargetIndex(0);
                gDuelResponse.selectionStep = STORE_TARGET;
                return FALSE;
            }
        }
        Duel_ShowSelectionPrompt(side, TARGET_PROMPT);
        gDuelResponse.selectionStep++;
        return FALSE;
    case REQUEST_TARGET:
        Duel_RequestTargetSelection(side, SINGLE_TARGET_MODE, source->cid, argument);
        gDuelResponse.selectionStep++;
        return FALSE;
    case STORE_TARGET:
        if (Duel_GetSelectedTargetZone() <= LAST_FIELD_SLOT) {
            Duel_AppendFieldTarget(source, side, Duel_GetSelectedTargetZone());
        } else {
            Duel_AppendInstanceTarget(source, Duel_GetSelectedTarget()->owner, Duel_GetSelectedTargetZone(),
                                      Duel_GetSelectedTarget()->owner + (Duel_GetSelectedTarget()->serial << 1));
        }
        break;
    }
    return TRUE;
}

// Shared by DNA Surgery and five other effect records.
#pragma thumb on

#include "ov003/duel_effect_choice.h"

#include "card.h"
#include "functions.h"
#include "ov003/duel_field_value.h"
#include "variables.h"

typedef struct {
    /* 0x00 */ u8 unk_00[0x24];
    /* 0x24 */ u16 choice;
} DuelSelectionResult;

extern DuelSelectionResult data_ov003_0229de54;

BOOL Duel_SelectEffectRace(DuelEffectSource *source)
{
    switch (gDuelResponse.selectionStep) {
    case 0:
        Duel_RequestRace(source->side, source->cid, 0);
        gDuelResponse.selectionStep++;
        return FALSE;
    case 1:
        if (!Card_GetInternalIdBit15(source->cid)) {
            Duel_QueueFieldValue(source->side, source->slot, data_ov003_0229de54.choice);
        }
        Duel_AppendEffectChoice(source, data_ov003_0229de54.choice);
        gDuelResponse.selectionStep++;
        return FALSE;
    case 2:
        func_ov003_021c3bc8(8 | (source->side ? DUEL_COMMAND_SIDE : 0), 3, data_ov003_0229de54.choice, 0);
        gDuelResponse.selectionStep++;
        return FALSE;
    default:
        return TRUE;
    }
}

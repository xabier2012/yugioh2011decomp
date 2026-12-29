// Gozen Match and Battle of the Elements use only monsters with a single attribute.
#pragma thumb on

#include "ov003/duel_effect_choice.h"

#include "ov003/duel_field_attribute.h"
#include "variables.h"

enum {
    CID_GOZEN_MATCH = 0x1EFE,
    CID_BATTLE_OF_THE_ELEMENTS = 0x20AD
};

s32 Duel_CountBits(u32 value);

BOOL DuelSelection_ChooseFieldAttribute(s32 side, s32 cid)
{
    s32 message;
    u32 mask;
    s32 zone;

    if (gDuelFieldSelection.choiceStep == 0) {
        mask = ~0u;
        message = 242;
        if (cid == CID_GOZEN_MATCH || cid == CID_BATTLE_OF_THE_ELEMENTS) {
            message = 356;
            mask = 0;
            for (zone = 0; zone <= 4; zone++) {
                DuelPlayerState *player = &gDuelState.players[side & 1];

                if (player->field[zone].position
                    && !((player->field[zone].flags >> 21) & 1)) {
                    u32 attributes = Duel_GetFieldAttributeMask(side, zone) & 0xFE;
                    if (Duel_CountBits(attributes) == 1) {
                        mask |= attributes;
                    }
                }
            }
            if (Duel_CountBits(mask) == 1) {
                data_ov003_0229de54.choice = mask;
                return TRUE;
            }
            if (!mask) {
                data_ov003_0229de54.choice = 0;
                return TRUE;
            }
        }
        Duel_RequestAttributes(side, cid, message, 1, mask);
        gDuelFieldSelection.choiceStep++;
        return FALSE;
    }
    data_ov003_0229de54.choice = gDuelState.queryAnswer;
    return TRUE;
}

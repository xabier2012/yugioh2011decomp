// The AI can read the field ID when the slot is revealed or both perspectives match its side.
#pragma thumb on

#include "ov005/duel_ai_battle.h"

#include "variables.h"

#define AI_PERSPECTIVES ((const s16 *)data_ov003_0229deac)

BOOL DuelAI_IsFieldCardHidden(s32 side, s32 zone)
{
    BOOL hidden = TRUE;

    if ((gDuelState.players[side & 1].field[zone].flags >> 8) & 1) {
        return FALSE;
    }
    if (AI_PERSPECTIVES[0] == side && AI_PERSPECTIVES[0] == AI_PERSPECTIVES[1]) {
        hidden = FALSE;
    }
    return hidden;
}

// Activation check for Last Turn (CID 0x151E) in the third effect table.
// Neighboring rows have separate callbacks. The original file boundary is open.
#pragma thumb on

#include "ov003/duel_last_turn.h"
#include "variables.h"

#define LAST_TURN_LP_LIMIT 1000

typedef struct {
    /* 0x00 */ u8 unk_00[0xC];
    /* 0x0C */ s32 lpAdjustment;
} DuelResponseState;

extern DuelResponseState gDuelResponse;

// Returning 1 would ask the dispatcher to run a second check.
enum {
    DUEL_ACTIVATION_BLOCKED = 0,
    DUEL_ACTIVATION_ALLOWED = 2,
};

s32 Duel_CheckLastTurnActivation(const DuelEffectSource *source, const void *context) {
    s32 side = source->side;

    // Only the player index is masked. Compare the full side byte with the turn owner.
    if (gDuelResponse.lpAdjustment + gDuelState.players[side & 1].lifePoints > LAST_TURN_LP_LIMIT) {
        return DUEL_ACTIVATION_BLOCKED;
    }
    if (gDuelState.activeSide == side) {
        return DUEL_ACTIVATION_BLOCKED;
    }
    return DUEL_ACTIVATION_ALLOWED;
}

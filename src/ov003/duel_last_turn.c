// Activation checks for Drop Off, Fiend Comedian and Last Turn (CIDs 0x151C-0x151E).
// These are consecutive rows of the third effect table. The original file boundary is open.
#pragma thumb on

#include "ov003/duel_last_turn.h"
#include "variables.h"

#define DROP_OFF_EVENT 27
#define LAST_TURN_LP_LIMIT 1000

typedef struct {
    /* 0x00 */ u8 unk_00[0xC];
    /* 0x0C */ s32 lpAdjustment;
} DuelResponseState;

extern DuelResponseState gDuelResponse;

extern s32 Duel_FindHandInstance(s32 side, u32 instance);
extern BOOL Duel_CanBanishFromGraveyard(s32 side, s32 owner);
extern BOOL Duel_CanSendDeckToGraveyard(s32 side);

// A return value of 1 lets the dispatcher run a second check if present.
// Only Last Turn has that extra callback, and its success path skips it.
enum {
    DUEL_ACTIVATION_BLOCKED = 0,
    DUEL_ACTIVATION_CHECK_NEXT = 1,
    DUEL_ACTIVATION_ALLOWED = 2,
};

// The caller supplies the instance. This check also accepts older cards in hand.
s32 Duel_CheckDropOffActivation(const DuelEffectSource *source, const void *context) {
    s32 other = 1 - source->side;
    if (gDuelState.activeSide != other) {
        return DUEL_ACTIVATION_BLOCKED;
    }
    if (source->event == DROP_OFF_EVENT) {
        if (source->eventData.unk_10) {
            return DUEL_ACTIVATION_BLOCKED;
        }
        if (source->eventData.side != other) {
            return DUEL_ACTIVATION_BLOCKED;
        }
        if (Duel_FindHandInstance(other, source->eventData.instance) < 0) {
            return DUEL_ACTIVATION_BLOCKED;
        }
        return DUEL_ACTIVATION_CHECK_NEXT;
    }
    return DUEL_ACTIVATION_BLOCKED;
}

// The deck must cover the entire opposing graveyard, even on an exact tie.
s32 Duel_CheckFiendComedianActivation(const DuelEffectSource *source, const void *context) {
    if (gDuelState.players[(1 - source->side) & 1].graveyardCount == 0) {
        return DUEL_ACTIVATION_BLOCKED;
    }
    if (!Duel_CanBanishFromGraveyard(source->side, 1 - source->side)) {
        return DUEL_ACTIVATION_BLOCKED;
    }
    if (!Duel_CanSendDeckToGraveyard(source->side)) {
        return DUEL_ACTIVATION_BLOCKED;
    }
    return gDuelState.players[source->side & 1].deckCount >=
           gDuelState.players[(1 - source->side) & 1].graveyardCount;
}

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

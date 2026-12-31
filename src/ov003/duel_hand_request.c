// Start the hand selection jobs. The dispatcher stores the last two arguments as halfwords.
#pragma thumb on

#include "ov003/duel_effect_choice.h"

#include "variables.h"

#define FENGSHENG_MIRROR_KEEP_REVEALED 0

enum {
    HAND_ZONE = 11,
    HAND_REVEALED = 2,
    REQUEST_REVEAL = 1,
    DUEL_SELECTION_HAND_PENALTY = 5,
    DUEL_SELECTION_OTHER_HAND = 6,
    DUEL_SELECTION_OWN_HAND = 7,
};

void DuelSelection_StartHandPenalty(s32 side, s32 argument)
{
    DuelSelection_Start(side, DUEL_SELECTION_HAND_PENALTY, 0, argument);
}

void DuelSelection_StartOtherHand(s32 side, s32 sourceCid, s32 filter)
{
    // Bit 0 asks job 6 to open and close the hand. Keep an existing reveal intact.
    if (FENGSHENG_MIRROR_KEEP_REVEALED && sourceCid == 0x1509 &&
        (gDuelState.players[1 - side].field[HAND_ZONE].flags & HAND_REVEALED)) {
        filter &= ~REQUEST_REVEAL;
    }
    DuelSelection_Start(side, DUEL_SELECTION_OTHER_HAND, sourceCid, filter);
}

void DuelSelection_StartOwnHand(s32 side, s32 cid)
{
    DuelSelection_Start(side, DUEL_SELECTION_OWN_HAND, cid, 0);
}

void DuelSelection_StartOwnHandWithArg(s32 side, s32 cid, s32 argument)
{
    DuelSelection_Start(side, DUEL_SELECTION_OWN_HAND, cid, argument);
}

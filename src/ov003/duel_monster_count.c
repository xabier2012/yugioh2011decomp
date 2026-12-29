// The state at +6 and position at +8 are independent halfwords.
#pragma thumb on

#include "ov003/duel_field_order.h"

#include "variables.h"

s32 Duel_CountMonstersByPositionAndState(s32 side, s32 position, s32 state)
{
    s32 i;
    s32 count = 0;

    for (i = 0; i < 5; i++) {
        if (gDuelState.players[side & 1].field[i].cid && !((gDuelState.players[side & 1].field[i].flags >> 21) & 1)
            && gDuelState.players[side & 1].field[i].position == position
            && gDuelState.players[side & 1].field[i].unk_06 == state) {
            count++;
        }
    }
    return count;
}

s32 Duel_CountMonstersByPosition(s32 side, s32 position)
{
    s32 i;
    s32 count = 0;

    for (i = 0; i < 5; i++) {
        if (gDuelState.players[side & 1].field[i].cid && !((gDuelState.players[side & 1].field[i].flags >> 21) & 1)
            && gDuelState.players[side & 1].field[i].position == position) {
            count++;
        }
    }
    return count;
}

s32 Duel_CountMonstersByState(s32 side, s32 state)
{
    s32 i;
    s32 count = 0;

    for (i = 0; i < 5; i++) {
        if (gDuelState.players[side & 1].field[i].cid && !((gDuelState.players[side & 1].field[i].flags >> 21) & 1)
            && gDuelState.players[side & 1].field[i].unk_06 == state) {
            count++;
        }
    }
    return count;
}

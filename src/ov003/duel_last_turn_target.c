// Last Turn's field target (CID 0x151E, effect row 365).
#pragma thumb on

#include "ov003/duel_last_turn.h"

#include "functions.h"

enum {
    TARGET_SOURCE_SIDE = 0x001, // source side XOR the byte at +6
    TARGET_MONSTER_ZONE = 0x010,
    TARGET_SKIP_021AFCBC = 0x800,
};

s32 Duel_CheckLastTurnTarget(const DuelEffectSource *source, s32 side, s32 slot)
{
    return Duel_CheckFieldTargetMask(source, side, slot, TARGET_SOURCE_SIDE | TARGET_MONSTER_ZONE | TARGET_SKIP_021AFCBC);
}

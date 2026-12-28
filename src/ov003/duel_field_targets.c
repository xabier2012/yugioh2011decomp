// Shared spell and trap filters and the adjacent Major Riot monster filter.
#pragma thumb on

#include "ov003/duel_field_targets.h"

#include "functions.h"

enum {
    TARGET_MONSTER_ZONE = 0x10,
    TARGET_SPELL_TRAP_ZONE = 0x40,
    TARGET_EXCLUDE_SOURCE = 0x20000,
    TARGET_DESTROY_FLAGS = 0x1400,
    TARGET_RETURN_FLAGS = 0x80000,
};

s32 Duel_CheckSpellTrapDestructionTarget(const DuelEffectSource *source, s32 side, s32 slot)
{
    return Duel_CheckFieldTargetMask(source, side, slot, TARGET_SPELL_TRAP_ZONE | TARGET_EXCLUDE_SOURCE | TARGET_DESTROY_FLAGS);
}

s32 Duel_CheckSpellTrapReturnTarget(const DuelEffectSource *source, s32 side, s32 slot)
{
    return Duel_CheckFieldTargetMask(source, side, slot, TARGET_SPELL_TRAP_ZONE | TARGET_EXCLUDE_SOURCE | TARGET_RETURN_FLAGS);
}

s32 Duel_CheckMajorRiotTarget(const DuelEffectSource *source, s32 side, s32 slot)
{
    return Duel_CheckFieldTargetMask(source, side, slot, TARGET_MONSTER_ZONE | TARGET_RETURN_FLAGS);
}

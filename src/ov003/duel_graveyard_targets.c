// The rule mask filters rows. The last argument selects the graveyard checks.
#pragma thumb on

#include "ov003/duel_target_list.h"

enum {
    GRAVE_CHECK_REVIVAL = 8,
    GRAVE_CHECK_BANISH = 0x10000,
};

void Duel_ListGraveyardTargets(const DuelTargetRule *rule, s32 side, s32 argument)
{
    Duel_CollectGraveyardTargets(side, rule->cid, NULL, NULL, rule->mask, GRAVE_CHECK_REVIVAL);
}

void Duel_ListGraveyardArchetype(const DuelTargetRule *rule, s32 side, s32 argument)
{
    s32 archetype = rule->param;

    Duel_CollectGraveyardTargets(side, rule->cid, Duel_MatchesTargetArchetype, &archetype,
                                 rule->mask, GRAVE_CHECK_REVIVAL);
}

void Duel_ListBanishableTargets(const DuelTargetRule *rule, s32 side, s32 argument)
{
    Duel_CollectGraveyardTargets(side, rule->cid, NULL, NULL, rule->mask, GRAVE_CHECK_BANISH);
}

void Duel_ListBanishableArchetype(const DuelTargetRule *rule, s32 side, s32 argument)
{
    s32 archetype = rule->param;

    Duel_CollectGraveyardTargets(side, rule->cid, Duel_MatchesTargetArchetype, &archetype,
                                 rule->mask, GRAVE_CHECK_BANISH);
}

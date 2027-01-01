// Compare simulated attacks for a target search or a complete attack plan.
#pragma thumb on

#include "functions.h"
#include "ov003/duel_field_resolver.h"
#include "ov005/duel_ai_battle.h"
#include "ov005/duel_ai_field_score.h"
#include "variables.h"

// Prefer greater immediate damage between attackers facing the same monster.
// Zero preserves the original comparison of the full opposing score.
#define DUEL_AI_DAMAGE_FIRST FALSE

// In forced searches, rate two different monster targets by the damage of the same attacker.
#define DUEL_AI_TARGET_DAMAGE_FIRST FALSE
// Smaller damage differences fall through to the full score. One accepts any advantage.
#define DUEL_AI_TARGET_DAMAGE_MIN_GAIN 1
#if DUEL_AI_TARGET_DAMAGE_MIN_GAIN < 1 || DUEL_AI_TARGET_DAMAGE_MIN_GAIN > 0x7FFFFFFF
#error DUEL_AI_TARGET_DAMAGE_MIN_GAIN must be a positive signed 32-bit integer
#endif

// In the final defender tie break, give one extra point to this effect monster.
// The original prefers Patrician of Darkness. The AI must see the selected CID.
#define DUEL_AI_TIE_DEFENDER 0x139C
#if DUEL_AI_TIE_DEFENDER < 1 || DUEL_AI_TIE_DEFENDER > 0x3FFF
#error DUEL_AI_TIE_DEFENDER must be a nonzero 14-bit card ID
#endif

s32 Duel_CountOccupiedFieldSlots(s32 side);
BOOL func_ov005_02349120(s32 side, s32 zone);
s32 func_ov005_022f1890(s32 side, s32 attacker, s32 target);
BOOL func_ov005_02359cbc(s32 cid);

#define BASE(s) ((s).damage + (s).value)
#define TOTAL(s) ((s).extra + BASE(s))
#define ZONE_BIT(side, zone) (1 << ((zone) + (side) * 16))
#define AFFECTED(result, side) \
    (DuelAI_GetFilteredBattleStatus(result, side) || ((result)->zones & ZONE_BIT(side, DuelAI_GetBattleZone(result, side))))
#define MARK(side, zone) gDuelState.players[(side) & 1].field[zone].unk_06

BOOL DuelAI_PreferAttackResult(s32 side, DuelAIBattleResult *candidate, DuelAIBattleResult *current, s32 option)
{
    s32 oldAttacker = DuelAI_GetBattleZone(current, side);
    s32 attacker = DuelAI_GetBattleZone(candidate, side);
    s32 other = 1 - side;
    s32 oldTarget = DuelAI_GetBattleZone(current, other);
    s32 target = DuelAI_GetBattleZone(candidate, other);
    s32 count, oldCount;

    if (candidate->outcome > current->outcome) {
        return TRUE;
    }
    if (candidate->outcome != current->outcome) {
        return FALSE;
    }
    if (DuelAI_HasAttackTiePriority(side, attacker)) {
        if (!DuelAI_HasAttackTiePriority(side, oldAttacker)) {
            return TRUE;
        }
    } else if (DuelAI_HasAttackTiePriority(side, oldAttacker)) {
        return FALSE;
    }
    if (current->outcome == 7) {
        if (BASE(current->sides[other]) >= data_ov003_022c33ac.details.otherLP
            && BASE(candidate->sides[other]) > BASE(current->sides[other])) {
            return TRUE;
        }
        if (DuelAI_GetBattleCount(current, other)
            && DuelAI_GetBattleCount(current, other) >= data_ov003_022c33ac.details.otherDeck
            && DuelAI_GetBattleCount(candidate, other) > DuelAI_GetBattleCount(current, other)) {
            return TRUE;
        }
    }

    // Count affected zones on our side. Only the incumbent gets the extra exemption.
    count = Duel_CountBits((0xFFF << (side * 16)) & candidate->zones);
    if (!DuelAI_GetBattleFlag29(candidate, side) && !(candidate->zones & ZONE_BIT(side, attacker))
        && AFFECTED(candidate, side)) {
        count++;
    }
    oldCount = Duel_CountBits((0xFFF << (side * 16)) & current->zones);
    if (!DuelAI_GetBattleFlag29(current, side) && !(current->zones & ZONE_BIT(side, oldAttacker))
        && AFFECTED(current, side) && !func_ov005_02349120(side, oldAttacker)) {
        oldCount++;
    }

    if (target <= 4 && oldTarget <= 4) {
        if (DuelAI_IsFieldCardHidden(other, target)) {
            if (!DuelAI_IsFieldCardHidden(other, oldTarget)) {
                if (AFFECTED(current, other)) {
                    return FALSE;
                }
            } else if (attacker != oldAttacker) {
                if (candidate->zones & ZONE_BIT(other, oldTarget)) {
                    if (!(current->zones & ZONE_BIT(other, oldTarget))) {
                        return TRUE;
                    }
                } else if (DuelAI_GetFilteredBattleStatus(candidate, other)) {
                    if (current->zones & ZONE_BIT(other, oldTarget)) {
                        return FALSE;
                    }
                    if (!DuelAI_GetFilteredBattleStatus(current, other)) {
                        return TRUE;
                    }
                }
                if (DuelAI_DamagesMarkedTarget(side, target, candidate)) {
                    if (!DuelAI_DamagesMarkedTarget(side, oldTarget, current)) {
                        return TRUE;
                    }
                } else if (DuelAI_DamagesMarkedTarget(side, oldTarget, current)) {
                    return FALSE;
                }
                {
                    s32 value = func_ov005_022f1890(side, oldAttacker, oldTarget);
                    if (value <= 2000 && func_ov005_022f1890(side, attacker, target) > value) {
                        return TRUE;
                    }
                }
            }
        } else if (DuelAI_IsFieldCardHidden(other, oldTarget) && AFFECTED(candidate, other)) {
            return TRUE;
        }
    }

    // With an empty field and cards in hand, the smaller direct hit wins.
    if (target >= 5 && oldTarget >= 5 && gDuelState.players[other & 1].handCount
        && !Duel_CountOccupiedFieldSlots(other)) {
        return candidate->sides[other].damage < current->sides[other].damage;
    }

    if (attacker != oldAttacker && AFFECTED(candidate, side) && AFFECTED(current, side)
        && ATTACKER_AT(side, attacker)->value >= ATTACKER_AT(side, oldAttacker)->value) {
        return FALSE;
    }
    if (!DuelAI_GetBattleFlag29(candidate, side)
        && DuelAI_GetAttackerRank(candidate) > DuelAI_GetAttackerRank(current)) {
        return FALSE;
    }
    if (!DuelAI_GetAttackerRank(candidate) && TOTAL(candidate->sides[side]) > TOTAL(current->sides[side])) {
        return FALSE;
    }
    if (count > oldCount) {
        return FALSE;
    }
    if (count < oldCount) {
        return TRUE;
    }
#if DUEL_AI_TARGET_DAMAGE_FIRST
    if (option && attacker == oldAttacker && target != oldTarget && target < 5 && oldTarget < 5
        && candidate->outcome && candidate->sides[other].damage != current->sides[other].damage) {
        s32 damage = candidate->sides[other].damage;
        s32 oldDamage = current->sides[other].damage;
        // Order signed predictions before subtracting to avoid signed overflow.
        u32 gain = damage > oldDamage ? (u32)damage - oldDamage : (u32)oldDamage - damage;

        if (gain >= DUEL_AI_TARGET_DAMAGE_MIN_GAIN) {
            return damage > oldDamage;
        }
    }
#endif
#if DUEL_AI_DAMAGE_FIRST
    if (attacker != oldAttacker && target == oldTarget && target < 5
        && candidate->sides[other].damage != current->sides[other].damage) {
        return candidate->sides[other].damage > current->sides[other].damage;
    }
#endif
    if (TOTAL(candidate->sides[other]) > TOTAL(current->sides[other])) {
        return TRUE;
    }
    if (TOTAL(candidate->sides[other]) != TOTAL(current->sides[other])) {
        return FALSE;
    }
    if (TOTAL(candidate->sides[side]) < TOTAL(current->sides[side])) {
        return TRUE;
    }
    if (target <= 4 && oldTarget <= 4 && !DuelAI_IsFieldCardHidden(other, target) && candidate->outcome) {
        if ((!gDuelState.players[other & 1].field[oldTarget].position && DuelAI_IsFieldCardHidden(other, oldTarget))
            || (ATTACKER_AT(other, target)->unk_14 > ATTACKER_AT(other, oldTarget)->unk_14
                && MARK(other, target) && MARK(other, oldTarget))) {
            return TRUE;
        }
    }
    // Only the optional final tie break excludes extra from the own-side cost.
    if (option) {
        if (BASE(candidate->sides[side]) < BASE(current->sides[side])) {
            return TRUE;
        }
        if (BASE(candidate->sides[side]) > BASE(current->sides[side])) {
            return FALSE;
        }
        if (target <= 4 && oldTarget <= 4) {
            s32 score = 1;
            s32 oldScore = 1;

            if (Duel_IsFieldEffectMonsterOrGemini(other, target)) {
                s32 cid;
                score++;
                cid = func_ov005_022c5aa4(other, target);
                if (cid == DUEL_AI_TIE_DEFENDER) {
                    score++;
                } else if (func_ov005_02359cbc(cid) && candidate->sides[other].unk_00) {
                    score = 0;
                }
            }
            if (Duel_IsFieldEffectMonsterOrGemini(other, oldTarget)) {
                s32 cid;
                oldScore++;
                cid = func_ov005_022c5aa4(other, oldTarget);
                if (cid == DUEL_AI_TIE_DEFENDER) {
                    oldScore++;
                } else if (func_ov005_02359cbc(cid) && current->sides[other].unk_00) {
                    oldScore = 0;
                }
            }
            if (score > oldScore) {
                return TRUE;
            }
        }
    }
    return FALSE;
}

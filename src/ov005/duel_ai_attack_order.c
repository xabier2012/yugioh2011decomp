// Gather attackers with a possible target, rank them and apply effect priorities.
#pragma thumb on

#include "ov003/duel_field_order.h"
#include "ov003/duel_field_resolver.h"
#include "ov005/duel_ai_battle.h"
#include "ov005/duel_ai_field_score.h"
#include "variables.h"

// Zero uses Breakthrough! Otherwise promote the first active monster with this CID.
#define DUEL_AI_PRIORITY_ATTACKER 0

// Compare every ordinary candidate for the active side in battle, including simulations.
#define DUEL_AI_COMPARE_ALL_ATTACKERS FALSE

s32 func_ov003_021acf68(s32 side);
BOOL func_ov003_021ba910(s32 side, s32 option);
u32 func_ov003_02269b00(s32 side, s32 index);
BOOL func_ov005_02356ec0(s32 side, s32 zone);
BOOL func_ov003_021a6a98(s32 side, s32 zone);
BOOL func_ov003_021a6abc(s32 side, s32 zone, s32 option);
BOOL func_ov003_021a57bc(s32 side, s32 attacker, s32 opponent, s32 target, BOOL enabled);
s32 func_ov005_022f2948(s32 side, s32 zone, s32 *value, s32 count, s32 opposingCount, u32 mask, s32 flags);

s32 Duel_CountAvailableMonsterZones(s32 side);
s32 func_ov005_022cf4ac(s32 side, s32 zone, s32 cid, s32 mode, s32 a, s32 b, u32 excluded,
                        s32 c, s32 d, s32 e, s32 f, s32 g);
void *func_ov005_022cc958(s32 side, s32 zone);
void func_ov005_022c5d64(s32 mode, s32 side, s32 zone, s32 option);
void func_ov005_02347fc0(s32 side, s32 zone, s32 mode, s32 cid, s32 value);
s32 func_ov005_022dab80(s32 side, s32 cid, s32 mode);
s32 func_ov003_021a0af8(s32 side, s32 zone);
BOOL func_ov003_021ac204(s32 cid);
BOOL func_ov005_022da664(s32 side, s32 zone);

typedef struct {
    u8 unk_00[2];
    s16 cid;
    u8 unk_04[0x10 - 4];
    s32 value;
    u8 unk_14[0x34 - 0x14];
} DuelAIAttacker;

typedef struct {
    u8 unk_0000[0x5138];
    DuelAIAttacker rows[2][5];
} DuelAIAttackWork;

#define ATTACKER_ROWS ((DuelAIAttackWork *)data_ov003_0229deac)->rows
#define ATTACKER_AT(side, zone) ((const DuelAIAttacker *)(ATTACKER_ROWS[side] + (zone)))
#define TARGET_SIDE(pair) ((u8)(pair))
#define TARGET_ZONE(pair) ((u8)((u16)(pair) >> 8))

s32 DuelAI_ListAttackers(s32 side, s32 option, u8 *attackers, u32 mask)
{
    s32 opposingCount = func_ov003_021acf68(1 - side);
    s32 opponent = 1 - side;
    s32 flags = 0;
    u32 keys[5] = {0};
    s16 count = 0;
    s16 i, j;

    if (func_ov003_021ba910(opponent, 1)) {
        flags |= 1;
    }
    if (func_ov003_02269b00(opponent, 14)) {
        flags |= 2;
    }

    for (i = 0; i <= 4; i++) {
        if (!func_ov005_02356ec0(side, i)) {
            continue;
        }
        for (j = 0; j <= 5; j++) {
            // Direct attacks have separate checks and bypass the rejected monster pairs.
            if (j == 5) {
                if (!func_ov003_021a6a98(side, i) && !func_ov003_021a6abc(side, i, 0)) {
                    continue;
                }
            } else {
                if (!option && (FIELD_WORK->sides[side].rejectedAttacks & (1u << (6 * i + j)))) {
                    continue;
                }
                if (!func_ov003_021a57bc(side, i, opponent, j, TRUE)) {
                    continue;
                }
            }
            attackers[count] = i;
            count++;
            break;
        }
    }

    const DuelAIAttacker *row = ATTACKER_ROWS[side];
    for (i = 0; i < count; i++) {
        s32 zone = attackers[i];
        s32 value = row[zone].value;
        s32 score = func_ov005_022f2948(side, zone, &value, count, opposingCount, mask, flags);
        keys[i] = (u16)value | ((u32)(u16)score << 16);
    }

    // Lower unsigned keys come first. Use <= to pick the last equal minimum.
    for (i = 0; i < count - 1; i++) {
        u32 key = keys[i];
        s32 best = -1;

        for (j = i; j < count; j++) {
            if (keys[j] < key) {
                key = keys[j];
                best = j;
            }
        }
        if (best >= 0) {
            u8 zone = attackers[i];
            u32 temp;

            attackers[i] = attackers[best];
            attackers[best] = zone;
            temp = keys[i];
            keys[i] = keys[best];
            keys[best] = temp;
        }
    }
    return count;
}

BOOL DuelAI_AdjustAttackers(s32 side, s32 count, u8 *attackers)
{
    u32 excluded = 0;
    s32 value;
    s16 i, j;
    s32 copiedValue;
    s16 marked;
    s16 normal;
    s16 special;

    for (i = 0; i < count; i++) {
        u8 zone = attackers[i];
        s32 result;
        DuelAIAttacker *source;

        if (!Duel_IsFieldEffectEnabled(side, zone) || ((gDuelState.players[side & 1].field[zone].flags >> 26) & 1)) {
            continue;
        }
        if (ATTACKER_AT(side, zone)->cid != 0x18E5
            || func_ov003_0226969c(26) || !Duel_CountAvailableMonsterZones(side)) {
            continue;
        }
        result = func_ov005_022cf4ac(side, zone, 0x18E5, 34, 1, 0, excluded, 0, 1, 0, 0, 1);
        if (result < 0) {
            continue;
        }
        source = func_ov005_022cc958(TARGET_SIDE(result), TARGET_ZONE(result));
        copiedValue = source->value;
        ATTACKER_ROWS[side][zone] = *source;
        func_ov005_022c5d64(-1, TARGET_SIDE(result), TARGET_ZONE(result), 0);
        excluded |= 1u << (16 * TARGET_SIDE(result) + TARGET_ZONE(result));
        copiedValue &= ~1;
        if (!copiedValue) {
            copiedValue = 2;
        }
        func_ov005_02347fc0(side, zone, 1, 0x18E5, copiedValue | side);
    }

    // Tailor of the Fickle. After a swap the previous zone replaces the link count.
    if (func_ov005_022dab80(side, 0x1328, 0) > 0) {
        for (i = 0; i < count; i++) {
            value = func_ov003_021a0af8(side, attackers[i]);
            if (value <= 0) {
                continue;
            }
            for (j = i; j > 0; j--) {
                if (value > func_ov003_021a0af8(side, attackers[j - 1])) {
                    value = attackers[j - 1];
                    attackers[j - 1] = attackers[j];
                    attackers[j] = value;
                }
            }
        }
    }

    for (i = 0; i < count; i++) {
#if DUEL_AI_PRIORITY_ATTACKER
        if (count > 1 && Duel_IsFieldCardActive(side, attackers[i], DUEL_AI_PRIORITY_ATTACKER)) {
#else
        if (Duel_GetSlotEffectIndex(side, attackers[i], 0x1BDD, 1)) {
#endif
            for (; i > 0; i--) {
                u8 zone = attackers[i - 1];

                attackers[i - 1] = attackers[i];
                attackers[i] = zone;
            }
            break;
        }
    }

    // The planner stores this result in bit 0 of its flags at +0x67.
    if (count != 0) {
        // A single candidate or The Dark Door.
        if (count == 1 || func_ov003_021ac204(0x1469)) {
            return TRUE;
        }
        marked = 0;
        normal = 0;
        special = 0;
        for (i = 0; i <= 4; i++) {
            if (gDuelState.players[(1 - side) & 1].field[i].cid) {
                if (gDuelState.players[(1 - side) & 1].field[i].unk_06) {
                    marked++;
                } else if (!func_ov005_022da664(1 - side, i)) {
                    normal++;
                } else {
                    special++;
                }
            }
        }
        if (marked && normal == 1 && !special) {
            return TRUE;
        }
    }
#if DUEL_AI_COMPARE_ALL_ATTACKERS
    return count > 1 && gDuelState.activeSide == side && gDuelState.phase == 3;
#else
    return FALSE;
#endif
}

#ifndef OV005_DUEL_AI_BATTLE_H
#define OV005_DUEL_AI_BATTLE_H

#include "types.h"

typedef struct {
    /* 0x00 */ u32 status : 4;
    /* 0x00 */ u32 projectedCid : 14;
    /* 0x00 */ u32 unk_00 : 14;
    /* 0x04 */ u32 zone : 3;
    /* 0x04 */ u32 count : 5;
    /* 0x04 */ u32 value : 17;
    /* 0x04 */ u32 entryCount : 2;
    /* 0x04 */ u32 rank : 2;
    /* 0x04 */ u32 flag29 : 1;
    /* 0x04 */ u32 flag30 : 1;
    /* 0x04 */ u32 flag31 : 1;
    /* 0x08 */ s32 damage;
    /* 0x0C */ s32 extra;
    /* 0x10 */ u16 entries[2];
} DuelAIBattleSide;

typedef struct {
    /* 0x00 */ u16 attacker : 1;
    /* 0x00 */ u16 outcome : 3;
    /* 0x00 */ u16 unk_00 : 12;
    /* 0x02 */ u16 unk_02;
    /* 0x04 */ u32 zones;
    /* 0x08 */ DuelAIBattleSide sides[2];
} DuelAIBattleResult;

typedef struct {
    /* 0x00 */ u8 cursor : 3;
    /* 0x00 */ u8 first : 1;
    /* 0x00 */ u8 unk_00 : 4;
    /* 0x01 */ u8 legal;
    /* 0x02 */ u8 candidates;
    /* 0x03 */ u8 outcomes;
    /* 0x04 */ DuelAIBattleResult best;
} DuelAIAttackSearch;

typedef struct {
    /* 0x00 */ s8 cursor;
    /* 0x01 */ s8 count;
    /* 0x02 */ u8 attackers[5];
    /* 0x07 */ u8 compareAll : 1;
    /* 0x07 */ u8 accepted : 1;
    /* 0x07 */ u8 saved : 1;
    /* 0x07 */ u8 unk_07 : 5;
    /* 0x08 */ DuelAIAttackSearch search;
} DuelAIAttackQueue;

typedef struct {
    /* 0x00 */ u8 unk_00 : 4;
    /* 0x00 */ u8 state : 4;
    /* 0x01 */ u8 unk_01[0x2B];
    /* 0x2C */ u32 mask;
    /* 0x30 */ u8 unk_30[0x30];
    /* 0x60 */ DuelAIAttackQueue queue;
} DuelAIAttackPlan;

typedef struct {
    /* 0x00 */ u8 attacker;
    /* 0x01 */ u8 defender;
    /* 0x02 */ u8 direct;
    /* 0x03 */ u8 unk_03[3];
    /* 0x06 */ u8 fallback;
    /* 0x07 */ u8 unk_07;
    /* 0x08 */ s16 attackerZone;
    /* 0x0A */ s16 defenderZone;
} DuelAIBattleContext;

extern DuelAIBattleContext gDuelAIBattleContext;

void DuelAI_InitBattleResult(DuelAIBattleResult *result, s32 side, s32 attacker, s32 target);
BOOL DuelAI_IsFieldCardHidden(s32 side, s32 zone);
BOOL DuelAI_HasAttackTiePriority(s32 side, s32 zone);
BOOL DuelAI_DamagesMarkedTarget(s32 side, s32 zone, const DuelAIBattleResult *result);
BOOL DuelAI_PreferAttackResult(s32 side, DuelAIBattleResult *candidate, DuelAIBattleResult *current, s32 option);
s32 DuelAI_StepAttackPlan(s32 side, u32 excluded, s32 mode, s32 option, BOOL yieldAfterInit,
                          DuelAIAttackPlan *plan);

s32 DuelAI_ListAttackers(s32 side, s32 option, u8 *attackers, u32 mask);
BOOL DuelAI_AdjustAttackers(s32 side, s32 count, u8 *attackers);
s32 DuelAI_UpdateAttackPlan(s32 side, u32 excluded, s32 mode, s32 option, BOOL yieldAfterInit,
                            DuelAIAttackPlan *plan);
s32 DuelAI_ChooseAttacker(s32 side, s32 mode, s32 option);

s32 DuelAI_AdvanceAttackSearch(s32 side, s32 attacker, u32 excluded, s32 mode, BOOL force, s32 option,
                               DuelAIAttackSearch *search);
s32 DuelAI_ChooseAttackTarget(s32 side, s32 attacker, DuelAIBattleResult *best, u32 excluded, s32 mode,
                              BOOL force, s32 option);

s32 DuelAI_GetBattleZone(const DuelAIBattleResult *result, s32 side);
void DuelAI_SetBattleZone(DuelAIBattleResult *result, s32 side, s32 zone);
BOOL DuelAI_IsDirectAttack(const DuelAIBattleResult *result);
s32 DuelAI_GetBattleStatus(const DuelAIBattleResult *result, s32 side);
s32 DuelAI_GetFilteredBattleStatus(const DuelAIBattleResult *result, s32 side);
void DuelAI_SetBattleStatus(DuelAIBattleResult *result, s32 side, s32 status);
BOOL DuelAI_GetBattleFlag30(const DuelAIBattleResult *result, s32 side);
void DuelAI_SetBattleFlag30(DuelAIBattleResult *result, s32 side, BOOL enabled);
BOOL DuelAI_GetBattleFlag31(const DuelAIBattleResult *result, s32 side);
void DuelAI_SetBattleFlag31(DuelAIBattleResult *result, s32 side, BOOL enabled);
s32 DuelAI_GetAttackerRank(const DuelAIBattleResult *result);
void DuelAI_UpdateAttackerRank(DuelAIBattleResult *result, s32 rank);
BOOL DuelAI_GetBattleFlag29(const DuelAIBattleResult *result, s32 side);
void DuelAI_SetBattleFlag29(DuelAIBattleResult *result, s32 side, BOOL enabled);
s32 DuelAI_GetBattleCount(const DuelAIBattleResult *result, s32 side);
void DuelAI_AddBattleCount(DuelAIBattleResult *result, s32 side, s32 amount);
void DuelAI_ClearBattleCount(DuelAIBattleResult *result, s32 side);
void DuelAI_AddBattleEntry(DuelAIBattleResult *result, s32 side, s32 cid);
BOOL DuelAI_HasBattleEntry(const DuelAIBattleResult *result, s32 side, s32 cid);
void DuelAI_PreviewBattle(s32 side, s32 attacker, s32 target, DuelAIBattleResult *result);

#endif // OV005_DUEL_AI_BATTLE_H

#ifndef OV005_DUEL_AI_BATTLE_H
#define OV005_DUEL_AI_BATTLE_H

#include "types.h"

typedef struct {
    /* 0x00 */ u32 status : 4;
    /* 0x00 */ u32 unk_00 : 28;
    /* 0x04 */ u32 zone : 3;
    /* 0x04 */ u32 unk_04 : 29;
    /* 0x08 */ s32 damage;
    /* 0x0C */ u8 unk_0C[8];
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
    /* 0x00 */ u8 unk_00[0x60];
    /* 0x60 */ s8 cursor;
    /* 0x61 */ s8 count;
    /* 0x62 */ u8 attackers[5];
    /* 0x67 */ u8 flags;
    /* 0x68 */ DuelAIAttackSearch search;
} DuelAIAttackPlan;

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
void DuelAI_SetBattleStatus(DuelAIBattleResult *result, s32 side, s32 status);
void DuelAI_PreviewBattle(s32 side, s32 attacker, s32 target, DuelAIBattleResult *result);

#endif // OV005_DUEL_AI_BATTLE_H

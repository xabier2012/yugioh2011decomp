#pragma thumb on

#include "ov005/duel_ai_battle.h"
#include "variables.h"

// Optional AI-only valuation for direct attacks that predict zero damage.
// Zero disables the preference. Use a physical CID, independent of copied effects.
#define DUEL_AI_DIRECT_ATTACK_CID 0

typedef struct {
    /* 0x00 */ u8 attacker;
    /* 0x01 */ u8 defender;
    /* 0x02 */ u8 direct;
    /* 0x03 */ u8 unk_03[5];
    /* 0x08 */ s16 attackerZone;
    /* 0x0A */ s16 defenderZone;
} DuelAIBattleContext;

extern DuelAIBattleContext gDuelAIBattleContext;

void *func_ov005_022cc958(s32 side, s32 zone);
void func_ov005_022eaacc(DuelAIBattleResult *result, s32 side, s32 attacker, s32 target);
void func_ov005_022dc58c(void);
void func_ov005_022df74c(s32 side, s32 attacker, s32 target, void *source, void *opponent);
void func_ov005_022dca00(s32 side, s32 mode);
void func_ov005_022eeb04(s32 side, s32 attacker, s32 target, void *source, void *opponent,
                         void *first, void *second, DuelAIBattleResult *result);
void func_ov005_022dca3c(s32 side);
void func_ov005_022dc680(void);

void DuelAI_PreviewBattle(s32 side, s32 attacker, s32 target, DuelAIBattleResult *result)
{
    void *opponent;
    void *source;
    void *second;

    source = func_ov005_022cc958(side, attacker);
    opponent = NULL;
    second = NULL;

    func_ov005_022eaacc(result, side, attacker, target);
    func_ov005_022dc58c();
    gDuelAIBattleContext.attacker = side;
    gDuelAIBattleContext.attackerZone = attacker;
    gDuelAIBattleContext.defender = 1 - side;
    gDuelAIBattleContext.defenderZone = target;
    gDuelAIBattleContext.direct = TRUE;
    if (!DuelAI_IsDirectAttack(result)) {
        opponent = func_ov005_022cc958(1 - side, target);
        second = opponent;
        gDuelAIBattleContext.direct = FALSE;
    }
    func_ov005_022df74c(side, attacker, target, source, opponent);
    func_ov005_022dca00(side, 3);
    func_ov005_022eeb04(side, attacker, target, source, opponent, source, second, result);
    func_ov005_022dca3c(side);
    func_ov005_022dc680();

#if DUEL_AI_DIRECT_ATTACK_CID
    if (target == 5 && attacker >= 0 && attacker < 5
        && gDuelState.players[side].field[attacker].cid == DUEL_AI_DIRECT_ATTACK_CID
        && !result->sides[side].damage && !result->sides[1 - side].damage) {
        result->sides[1 - side].damage = 1;
    }
#endif
}

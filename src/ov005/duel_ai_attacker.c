#pragma thumb on

#include "ov005/duel_ai_battle.h"
#include "variables.h"

// Zero allows any attacker. A matching physical CID makes the AI decline this attack.
#define DUEL_AI_PASS_ATTACKER 0

typedef struct {
    /* 0x00 */ u8 unk_00[0x30];
    /* 0x30 */ u16 zonePlusOne : 3;
    /* 0x30 */ u16 unk_30 : 13;
} DuelAIAttackerChoice;

extern DuelAIAttackerChoice data_ov003_022c346c;

s32 func_ov005_02307994(s32 side, s32 mode, BOOL fallback, BOOL incremental, s32 option);

s32 DuelAI_ChooseAttacker(s32 side, s32 mode, s32 option)
{
    s32 zone;

    if (mode < 0) {
        func_ov005_02307994(side, 0, TRUE, FALSE, option);
    } else {
        func_ov005_02307994(side, mode, FALSE, FALSE, option);
    }
    zone = data_ov003_022c346c.zonePlusOne - 1;
#if DUEL_AI_PASS_ATTACKER
    if (mode == 0 && option == 0 && side >= 0 && side < 2 && zone >= 0 && zone < 5
        && gDuelState.activeSide == side && gDuelState.phase == 3
        && gDuelState.players[side].field[zone].cid == DUEL_AI_PASS_ATTACKER) {
        return -1;
    }
#endif
    return zone;
}

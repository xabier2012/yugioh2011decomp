#ifndef OV005_DUEL_AI_FIELD_SCORE_H
#define OV005_DUEL_AI_FIELD_SCORE_H

#include "ov005/duel_ai_battle.h"

enum {
    FIELD_SCORES_READY = 12,
    FIELD_SCORES_BUSY,
    FIELD_SCORES_SKIP_REFRESH
};

#define FIELD_MASK_COUNT 16

typedef struct {
    s16 score;
    s16 secondaryScore;
    s16 initialScore;
    s16 initialSecondaryScore;
    u8 unk_008[4];
    // One bit per attacker and target. Target 5 is a direct attack.
    u32 rejectedAttacks;
    u32 acceptedAttacks;
    u8 unk_014[0x1A0 - 0x14];
} DuelAIFieldScores;

typedef struct {
    u8 unk_00000[0x25604];
    DuelAIBattleResult currentAttack;
    u8 unk_25634[0x25F24 - 0x25634];
    DuelAIFieldScores sides[2];
    u8 unk_26264[0x262E4 - 0x26264];
    u32 combinedMask;
    u32 masks[FIELD_MASK_COUNT];
    s16 pairs[FIELD_MASK_COUNT][2];
} DuelAIFieldWork;

extern u8 data_ov003_0229deac[];
#define FIELD_WORK ((DuelAIFieldWork *)data_ov003_0229deac)

BOOL func_ov003_0226969c(s32 index);
void DuelAI_RefreshFieldScores(BOOL force);
u32 DuelAI_GetBattleTargetMask(s32 side, s32 attacker, s32 target, u32 *rejected, BOOL cached);
BOOL DuelAI_HasAttackTarget(s32 side, s32 attacker, BOOL includeDirect);
BOOL DuelAI_IsAttackTarget(s32 side, s32 target, u32 zones);

#endif // OV005_DUEL_AI_FIELD_SCORE_H

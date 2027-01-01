#ifndef OV005_DUEL_AI_FIELD_SCORE_H
#define OV005_DUEL_AI_FIELD_SCORE_H

#include "variables.h"
#include "ov005/duel_ai_battle.h"

typedef struct {
    s32 estimateMode : 3;
    u32 unk_00_3 : 9;
    // Signed bits 12..21. Their gameplay meaning is still unknown.
    s32 extraSummonValue : 10;
    u32 unk_00_22 : 10;
    u8 unk_004[0x1A0 - 4];
} DuelAISideSettings;

extern DuelAISideSettings data_ov003_022c3dd8[];

enum {
    FIELD_SCORES_READY = 12,
    FIELD_SCORES_BUSY,
    FIELD_SCORES_SKIP_REFRESH
};

typedef struct {
    /* 0x00 */ u8 unk_00[0xC];
    /* 0x0C */ s8 instance;
    /* 0x0D */ u8 unk_0D[2];
    /* 0x0F */ u8 unk_0F : 6;
    /* 0x0F */ u8 skip : 1;
    /* 0x10 */ u8 unk_10[0x64 - 0x10];
    /* 0x64 */ BOOL reevaluate;
} DuelAIRefreshState;

extern DuelAIRefreshState data_ov003_022c412c;

#define FIELD_MASK_COUNT 16
#define AI_CANDIDATE_CID_COUNT 16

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
    u8 unk_26264[0x262C0 - 0x26264];
    u16 candidateCids[AI_CANDIDATE_CID_COUNT];
    u8 unk_262E0[4];
    u32 combinedMask;
    u32 masks[FIELD_MASK_COUNT];
    s16 pairs[FIELD_MASK_COUNT][2];
} DuelAIFieldWork;

typedef struct {
    u8 unk_00[2];
    s16 cid;
    u8 unk_04[0x10 - 4];
    s32 value;
    s32 unk_14;
    u8 unk_18[0x26 - 0x18];
    /* 0x26 */ u16 side : 1;
    /* 0x26 */ u16 zonePlusOne : 3;
    /* 0x26 */ u16 needsRefresh : 1;
    /* 0x26 */ u16 statusFilter : 3;
    /* 0x26 */ u16 unk_26 : 8;
    u8 unk_28[0x34 - 0x28];
} DuelAIAttacker;

typedef struct {
    u8 unk_0000[0x5138];
    DuelAIAttacker rows[2][5];
} DuelAIAttackWork;

#define ATTACKER_ROWS ((DuelAIAttackWork *)data_ov003_0229deac)->rows
#define ATTACKER_AT(side, zone) ((const DuelAIAttacker *)(ATTACKER_ROWS[side] + (zone)))

#define FIELD_WORK ((DuelAIFieldWork *)data_ov003_0229deac)

void func_ov003_02269ad4(s32 index);
s32 DuelAI_GetHiddenMonsterLevel(s32 side, s32 zone, s32 cid);
s32 DuelAI_MaskFieldCid(s32 side, s32 zone, s32 cid);
s32 DuelAI_GetStoredFieldCid(s32 side, s32 zone);
s32 DuelAI_GetResolvedFieldCid(s32 side, s32 zone);
void DuelAI_InvalidateFieldRecord(s32 side, s32 zone);
void DuelAI_SetFieldCid(s32 side, s32 zone, s32 cid);
void DuelAI_ClearFieldCid(s32 side, s32 zone);
void DuelAI_SetFieldEffectValue(s32 side, s32 zone, s32 value);

void DuelAI_RefreshBattleRecord(s32 side, s32 zone, DuelAIAttacker *entry);
s32 DuelAI_GetRecordZone(const DuelAIAttacker *entry);
s32 DuelAI_GetBattleStatusFilter(DuelAIAttacker *entry);

void DuelAI_ClearCandidateCids(void);
BOOL DuelAI_AddCandidateCid(s32 cid);
s32 DuelAI_GetCandidateCid(u32 index);
BOOL DuelAI_HasCandidateCid(s32 cid);

BOOL func_ov003_0226969c(s32 index);
void DuelAI_RefreshFieldScores(BOOL force);
u32 DuelAI_GetBattleTargetMask(s32 side, s32 attacker, s32 target, u32 *rejected, BOOL cached);
BOOL DuelAI_HasAttackTarget(s32 side, s32 attacker, BOOL includeDirect);
BOOL DuelAI_IsAttackTarget(s32 side, s32 target, u32 zones);

#endif // OV005_DUEL_AI_FIELD_SCORE_H

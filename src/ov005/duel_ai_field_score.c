// The AI keeps two signed evaluations for each side of the field.
#pragma thumb on

#include "ov005/duel_ai_rules.h"

typedef struct {
    s16 score;
    s16 secondaryScore;
    u8 unk_004[0x1A0 - 4];
} DuelAIFieldScores;

typedef struct {
    u8 unk_00000[0x25F24];
    DuelAIFieldScores sides[2];
} DuelAIFieldWork;

extern u8 data_ov003_0229deac[];
#define FIELD_WORK ((DuelAIFieldWork *)data_ov003_0229deac)

BOOL func_ov003_0226969c(s32 index);
void func_ov005_023830f4(BOOL force);

s32 DuelAI_GetFieldScore(s32 side)
{
    if (!func_ov003_0226969c(14)) {
        func_ov005_023830f4(FALSE);
    }
    return FIELD_WORK->sides[side].score;
}

s32 DuelAI_GetSecondaryFieldScore(s32 side)
{
    if (!func_ov003_0226969c(14)) {
        func_ov005_023830f4(FALSE);
    }
    return FIELD_WORK->sides[side].secondaryScore;
}

#ifndef OV005_DUEL_AI_FIELD_SCORE_H
#define OV005_DUEL_AI_FIELD_SCORE_H

#include "types.h"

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
    u8 unk_008[0x1A0 - 8];
} DuelAIFieldScores;

typedef struct {
    u8 unk_00000[0x25F24];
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

#endif // OV005_DUEL_AI_FIELD_SCORE_H

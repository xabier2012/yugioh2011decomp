// Refresh both sides together. A nested evaluation must not restart this pass.
#pragma thumb on

#include "ov005/duel_ai_field_score.h"
#include "ov005/duel_ai_rules.h"
#include "variables.h"

typedef struct {
    u8 unk_00[0x64];
    BOOL reevaluate;
} DuelAIRefreshState;

extern DuelAICandidate data_ov003_0229a7fc[];
extern u8 data_ov003_022c3dac[];
extern u8 data_ov003_022c3f6c[];
extern DuelAIRefreshState data_ov003_022c412c;

// The copy path uses two different BSS bases for the same fields as FIELD_WORK->sides.
#define SIDE_0_SCORES ((DuelAIFieldScores *)(data_ov003_022c3dac + 0x24))
#define SIDE_1_SCORES ((DuelAIFieldScores *)(data_ov003_022c3f6c + 4))

void func_ov003_022696dc(s32 index);
void func_ov003_02269ad4(s32 index);
void func_ov005_02383044(void);
void DuelAI_EvaluateFieldScores(s16 *score0, s16 *secondary0, s16 *score1, s16 *secondary1,
                                u32 zoneMask, BOOL includeCandidates, BOOL arg6);
void func_ov005_022cc048(const DuelAICandidate *card, u32 *masks, s16 pairs[][2], s32 mode);
BOOL func_ov003_021ab210(const DuelAICandidate *card, s32 mode);
BOOL func_ov003_021b9ec1_unk(s32 side, s32 cid);
BOOL func_ov005_02351484(const DuelAICandidate *card);
BOOL func_ov005_02352d34(const DuelAICandidate *card);

void DuelAI_RefreshFieldScores(BOOL force)
{
    s32 i;
    const DuelAICandidate *top;
    BOOL reevaluate;

    if (func_ov003_0226969c(FIELD_SCORES_BUSY) || (!force && func_ov003_0226969c(FIELD_SCORES_READY))) {
        return;
    }
    top = data_ov003_0229a9fc.ruleDepth ? &data_ov003_0229a7fc[data_ov003_0229a9fc.ruleDepth - 1] : NULL;
    reevaluate = FALSE;
    gDuelResponse.unk_14--;
    func_ov003_022696dc(FIELD_SCORES_BUSY);
    for (i = 0; i < 2; i++) {
        FIELD_WORK->sides[i].score = 0;
        FIELD_WORK->sides[i].secondaryScore = 0;
        FIELD_WORK->sides[i].initialScore = 0;
        FIELD_WORK->sides[i].initialSecondaryScore = 0;
    }
    data_ov003_022c412c.reevaluate = FALSE;
    for (i = 0; i < FIELD_MASK_COUNT; i++) {
        FIELD_WORK->masks[i] = 0;
    }

    func_ov005_02383044();
    DuelAI_EvaluateFieldScores(&FIELD_WORK->sides[0].initialScore, &FIELD_WORK->sides[0].initialSecondaryScore,
                               &FIELD_WORK->sides[1].initialScore, &FIELD_WORK->sides[1].initialSecondaryScore,
                               0, FALSE, TRUE);
    if (top != NULL) {
        func_ov005_022cc048(top, FIELD_WORK->masks, FIELD_WORK->pairs, 0);
        for (i = 0; i < FIELD_MASK_COUNT; i++) {
            FIELD_WORK->combinedMask |= FIELD_WORK->masks[i];
        }
        // Paired candidates occupy two consecutive slots.
        for (i = data_ov003_0229a9fc.ruleDepth - 1; i >= 0; i--) {
            const DuelAICandidate *card = &data_ov003_0229a7fc[i];
            if (card->unk_08[2] != 0) {
                continue;
            }
            if (func_ov003_021ab210(card, 1) && func_ov003_021b9ec1_unk(card->side ^ card->sideXor, card->cid)
                && func_ov005_02351484(card)) {
                reevaluate = TRUE;
                break;
            }
            if (func_ov005_02352d34(card)) {
                i--;
            }
        }
    }

    if (reevaluate || data_ov003_022c412c.reevaluate) {
        func_ov005_02383044();
        DuelAI_EvaluateFieldScores(&FIELD_WORK->sides[0].score, &FIELD_WORK->sides[0].secondaryScore,
                                   &FIELD_WORK->sides[1].score, &FIELD_WORK->sides[1].secondaryScore,
                                   0, TRUE, TRUE);
    } else {
        SIDE_0_SCORES->score = SIDE_0_SCORES->initialScore;
        SIDE_0_SCORES->secondaryScore = SIDE_0_SCORES->initialSecondaryScore;
        SIDE_1_SCORES->score = SIDE_1_SCORES->initialScore;
        SIDE_1_SCORES->secondaryScore = SIDE_1_SCORES->initialSecondaryScore;
    }
    gDuelResponse.unk_14++;
    func_ov003_02269ad4(FIELD_SCORES_BUSY);
    func_ov003_022696dc(FIELD_SCORES_READY);
}

// Resume the AI's summon search at the next eligible card in hand.
#pragma thumb on

#include "functions.h"
#include "ov003/duel_card_registry.h"
#include "ov005/duel_ai_summon.h"
#include "variables.h"

// Zero allows every source. Exclude only the hand proposal, after simulation.
#define AI_HAND_SUMMON_EXCLUDE_CID 0

typedef struct {
    /* 0x00 */ s16 unk_00;
    /* 0x02 */ s16 step;
    /* 0x04 */ s16 unk_04;
    /* 0x06 */ s16 index;
    /* 0x08 */ u32 unk_08;
    /* 0x0C */ u16 target;
    /* 0x0E */ s16 instance;
    /* 0x10 */ u32 options[6];
    /* 0x28 */ DuelAISummonCandidate candidate;
    /* 0x70 */ DuelAISummonPlan plan;
    /* 0x8C */ DuelAIEffectDetails best;
} SummonSearch;

typedef struct {
    /* 0x00000 */ u8 unk_00000[0x25674];
    /* 0x25674 */ SummonSearch search;
} SummonWork;

#define OPTION(n) (search->options[(n) >> 5] & (1u << ((n) & 31)))

s32 func_ov005_0230e448(s32 side, s32 index, DuelAISummonCandidate *candidate, s32 arg3, DuelAISummonPlan *plan,
                         DuelAISummonFilter filter, s32 mode, s32 option);

s32 DuelAI_StepHandSummonSearch(s32 side, DuelAISummonFilter filter, s32 mode)
{
    SummonSearch *search = &((SummonWork *)data_ov003_0229deac)->search;
    s32 i;
    DuelPlayerState *player;

    if (search->index < 0) {
        search->index = 0;
        search->instance = 0;
        search->step = 0;
    }
    player = &gDuelState.players[side & 1];
    // A resumed simulation may already have changed the hand size.
    while ((i = search->index) >= 0 && (search->step || i < player->handCount)) {
        BOOL alternate;
        s32 result;
        s32 sourceCid;

        // Each slot has a pair of bits. The first enables the search.
        if (!search->step) {
            if (!OPTION(i * 2)) {
                search->index++;
                continue;
            }
            func_ov005_022dc58c();
            search->step++;
        }
        search->step--;
        alternate = TRUE;
        if (!OPTION(i * 2 + 1)) {
            alternate = FALSE;
        }
        result = func_ov005_0230e448(side, i, &search->candidate, 0, &search->plan, filter, mode, alternate ? 0 : -1);
        switch (result) {
        case 0:
            if (search->candidate.attack <= 0 || search->candidate.attack != search->target || !alternate) {
                func_ov005_022dc680();
                search->index++;
                search->instance = 0;
                search->step = 0;
                return 0;
            }
            // Fall through for a matching positive attack with the second bit set.
        case 1:
            func_ov005_022dc680();
            sourceCid = data_ov003_0229c33c[search->instance].cid;
            if (!AI_HAND_SUMMON_EXCLUDE_CID || sourceCid != AI_HAND_SUMMON_EXCLUDE_CID) {
                DuelAI_TrySaveSummonPlan(side, sourceCid, &search->candidate, &search->plan, &search->best);
            }
            search->index++;
            search->instance = 0;
            search->step = 0;
            return 1;
        default:
            search->step++;
            return 0;
        }
    }
    return -1;
}

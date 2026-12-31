// Consider a second Normal Summon of a Gemini monster already on the field.
#pragma thumb on

#include "card_lists.h"
#include "functions.h"
#include "ov003/duel_card_registry.h"
#include "ov005/duel_ai_summon.h"
#include "variables.h"

// Zero keeps all Gemini monsters eligible. Match the physical card in the zone.
#define AI_GEMINI_EXCLUDE_CID 0

s32 func_ov005_0230c15c(s32 side, s32 zone, DuelAISummonCandidate *candidate, DuelAISummonPlan *plan,
                         DuelAISummonSearch *search);

s32 DuelAI_StepGeminiSummonSearch(s32 side, DuelAISummonFilter filter, s32 mode)
{
    DuelAISummonSearch *search = &((DuelAISummonWork *)data_ov003_0229deac)->search;
    DuelPlayerState *player;
    s32 zone;

    if (mode || !(search->actions & 2)) {
        return -1;
    }
    if (search->index < 0) {
        search->index = 0;
        search->instance = 0;
        search->step = 0;
    }
    player = &gDuelState.players[side & 1];
    while ((zone = search->index) >= 0 && zone <= 4) {
        // Check eligibility only once. Later updates resume the same simulation.
        if (!search->step) {
            if (!player->field[zone].cid
                || (AI_GEMINI_EXCLUDE_CID && player->field[zone].cid == AI_GEMINI_EXCLUDE_CID)
                || !Card_IsGeminiMonster(func_ov005_022c5aa4(side, zone))
                || (filter && !(filter(side, zone, 0) & 0x10))) {
                search->index++;
                continue;
            }
            search->step++;
            search->simulationStep = 0;
        }
        switch (func_ov005_0230c15c(side, zone, &search->candidate, &search->plan, search)) {
        case 0:
            if ((data_ov003_022c33ac.details.unk_08 >> 10) <= (search->best.unk_08 >> 10)
                && (search->candidate.attack <= 0 || search->candidate.attack != search->targetAttack)) {
                search->index++;
                search->instance = 0;
                search->step = 0;
                return 0;
            }
            // Fall through.
        case 1:
            DuelAI_TrySaveSummonPlan(side, data_ov003_0229c33c[search->instance].cid, &search->candidate,
                                     &search->plan, &search->best);
            search->index++;
            search->instance = 0;
            search->step = 0;
            return 1;
        default:
            if (search->simulationStep) {
                return 0;
            }
            search->index++;
            search->instance = 0;
            search->step = 0;
        }
    }
    return -1;
}

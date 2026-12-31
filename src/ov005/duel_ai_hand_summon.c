// Simulate one summon from the hand or resume the search across all eligible slots.
#pragma thumb on

#include "functions.h"
#include "ov003/duel_card_registry.h"
#include "ov003/duel_summon_actions.h"
#include "ov005/duel_ai_field_score.h"
#include "ov005/duel_ai_summon.h"
#include "variables.h"

// Zero allows every source. Exclude only the hand proposal, after simulation.
#define AI_HAND_SUMMON_EXCLUDE_CID 0
// Zero lets the engine choose the phases for alternate slots and single-card previews.
#define AI_HAND_SIMULATION_FLAGS 0
#if AI_HAND_SIMULATION_FLAGS < 0 || AI_HAND_SIMULATION_FLAGS > 7
#error AI_HAND_SIMULATION_FLAGS must be a three-bit mask
#endif
// Only the default case in the single-card preview uses this three-bit mask.
#define AI_HAND_PREVIEW_ACTIONS 7
#if AI_HAND_PREVIEW_ACTIONS < 0 || AI_HAND_PREVIEW_ACTIONS > 7
#error AI_HAND_PREVIEW_ACTIONS must be a three-bit mask
#endif
#define HAND_PREVIEW_ID 10
#define CID_BOOK_OF_TAIYOU 0x1537
#define CID_LEVEL_WARRIOR 0x1FDB
#define CID_EMISSARY_FROM_PANDEMONIUM 0x1FF7

#define OPTION(n) (search->options[(n) >> 5] & (1u << ((n) & 31)))

BOOL DuelAI_EndSimulation(void);
s32 func_ov005_0234e848(s32 side, s32 cid, s32 arg2, s32 zone, s32 action, s32 mode);
void func_ov005_022f420c(s32 side, s32 arg1, s32 arg2, s32 arg3);
s32 DuelAI_EvaluateHandSummonAction(s32 side, s32 index, DuelAISummonCandidate *candidate, DuelAISummonPlan *plan, s32 mask);

#define CARD (gDuelState.players[side & 1].hand[index])
#define CURRENT (&((DuelAISummonWork *)data_ov003_0229deac)->details)

// Option 1 checks a single card against a running priority. The hand search uses 0 or -1.
s32 DuelAI_StepHandSimulation(s32 side, s32 index, DuelAISummonCandidate *candidate, s32 *priority, DuelAISummonPlan *plan,
                               DuelAISummonFilter filter, s32 mode, s32 option)
{
    DuelAISummonSearch *search = &((DuelAISummonWork *)data_ov003_0229deac)->search;
    s32 action;
    s16 cid;
    s32 result;

    if (!search->step) {
        s16 instance;

        cid = CARD.cid;
        instance = CARD.instanceLow + (CARD.instanceHigh << 1);
        plan->mode = 0;
        plan->cid = 0;
        plan->found = 0;
        plan->index = index;
        plan->instance = instance;
        plan->special = 0;
        if (!candidate) {
            return 0;
        }
        Duel_ClearMemory(&search->saved, sizeof(search->saved));
        candidate->attack = -1;
        if (!search->actions || (u32)index >= gDuelState.players[side & 1].handCount) {
            return 0;
        }
        plan->option = DuelAI_AdjustSummonMode(side, instance, 0, mode);
        if (option == 1) {
            s32 value;

            if (!(DuelAI_GetSummonActions(side, instance, 1, plan->option, filter != NULL) & DUEL_SUMMON_ACTION_NORMAL)) {
                return 0;
            }
            value = DuelAI_GetSummonPriority(side, cid, 1);
            if (value == 1 || value < *priority) {
                return 0;
            }
            *priority = value;
            if (func_ov005_0234e848(side, cid, 0, 11, DUEL_SUMMON_ACTION_NORMAL, plan->option) <= 0) {
                return 0;
            }
            if (func_ov005_022d10cc(side, cid, 0, 0, plan->option) == 1) {
                return 0;
            }
        } else if (DuelAI_HasCandidateCid(CID_BOOK_OF_TAIYOU) &&
                   !(DuelAI_GetSummonActions(side, instance, 1, plan->option, filter != NULL) & DUEL_SUMMON_ACTION_NORMAL)) {
            plan->mode = 1;
        }
        func_ov005_022f420c(side, 0, 0, 0);
        search->step = 3;
        search->simulationStep = 0;
    }

    // A negative simulation result suspends this action until the next call.
    for (action = search->step - 1; action >= 0; action--) {
        if (!search->simulationStep) {
            if (!DuelAI_PrepareHandSummonAction(side, CARD.cid, CARD.instanceLow + (CARD.instanceHigh << 1),
                                                action, plan, mode)) {
                search->step--;
                continue;
            }
            search->simulationStep++;
        }
        search->simulationStep--;
        if (action > 0 || plan->cid) {
            result = DuelAI_EvaluateHandSummonAction(side, index, candidate, plan, option == -1 ? 6 : AI_HAND_SIMULATION_FLAGS);
            if (result >= 0) {
                switch (CARD.cid) {
                case CID_LEVEL_WARRIOR:
                    if ((search->actions & 6) == 6) {
                        // Keep the first plan for comparison with the next action.
                        if (action == 1) {
                            search->saved.details = data_ov003_022c33b4;
                            search->saved.plan = *plan;
                            result = -1;
                            search->actions |= 1;
                        } else if (action == 0 && search->saved.details.entries[0].zonePlusOne) {
                            if (result == 1) {
                                if (DuelAI_CompareEffectDetails(&search->saved.details, CURRENT)) {
                                    data_ov003_022c33b4 = search->saved.details;
                                    *plan = search->saved.plan;
                                }
                            } else {
                                data_ov003_022c33b4 = search->saved.details;
                                *plan = search->saved.plan;
                            }
                        }
                    }
                    break;
                case CID_EMISSARY_FROM_PANDEMONIUM:
                    if (action == 2 && (search->actions & 6) == 6) {
                        if (!result) {
                            result = -1;
                        }
                        search->actions |= 1;
                        // A retry wraps the counter back to zero on the increment below.
                        search->simulationStep = -1;
                    }
                    break;
                }
                if (result >= 0) {
                    return result;
                }
            } else {
                search->simulationStep++;
                return -1;
            }
        }
        search->simulationStep++;
    }
    return 0;
}

// Preview a single hand slot to completion, then restore the suspended search.
s32 DuelAI_PreviewHandSummon(s32 side, s32 index, DuelAISummonCandidate *candidate, s32 action, DuelAISummonPlan *plan)
{
    DuelAISummonSearch *search = &((DuelAISummonWork *)data_ov003_0229deac)->search;
    DuelAISummonSearch saved = *search;
    s32 priority = -1;
    s32 result;

    switch (action) {
    case 0:
        search->actions = 1;
        break;
    case 1:
        search->actions = 2;
        break;
    case 2:
        search->actions = 4;
        break;
    default:
        search->actions = AI_HAND_PREVIEW_ACTIONS;
        break;
    }
    search->step = 0;
    DuelAI_BeginSimulation(HAND_PREVIEW_ID);
    do {
        result = DuelAI_StepHandSimulation(side, index, candidate, &priority, plan, NULL, 0, 1);
    } while (result == -1);
    DuelAI_EndSimulation();
    *search = saved;
    return result;
}

s32 DuelAI_StepHandSummonSearch(s32 side, DuelAISummonFilter filter, s32 mode)
{
    DuelAISummonSearch *search = &((DuelAISummonWork *)data_ov003_0229deac)->search;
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
        result = DuelAI_StepHandSimulation(side, i, &search->candidate, NULL, &search->plan, filter, mode,
                                           alternate ? 0 : -1);
        switch (result) {
        case 0:
            if (search->candidate.attack <= 0 || search->candidate.attack != search->targetAttack || !alternate) {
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

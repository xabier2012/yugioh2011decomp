// Advance the AI's Normal Summon search over successive duel updates.
#pragma thumb on

#include "ov005/duel_ai_summon.h"
#include "ov003/duel_summon_actions.h"
#include "ov005/duel_ai_rules.h"
#include "variables.h"

// Keep the automatic action mask even when skipping the field search.
#define AI_SUMMON_HAND_ONLY FALSE
// Independent of the update-driven search above. Keep the caller's hand mode.
#define AI_IMMEDIATE_HAND_ONLY FALSE
#define AI_SUMMON_AUTO_ACTIONS 0xFFFF

enum {
    SUMMON_START,
    SUMMON_FIELD,
    SUMMON_HAND
};

// The saved plan also has its own symbol four bytes into this record.
typedef struct {
    /* 0x00 */ u32 unk_00;
    /* 0x04 */ DuelAISummonPlan plan;
} SummonChoice;

// The synchronous search saves and restores this word instead of clearing it.
typedef struct {
    /* 0x00 */ u8 unk_00[0x64];
    /* 0x64 */ s32 unk_64;
} SummonContext;

extern SummonChoice data_ov003_022a2f8c;
extern SummonContext data_ov003_022c40ac;

BOOL DuelAI_CheckSummonAvailability(s32 side, BOOL checkOpponent);
void DuelAI_InitSummonSearch(s32 side, u32 actions, DuelAISummonFilter filter, s32 mode, s32 argument);

// Run both searches immediately without disturbing the caller's suspended search.
BOOL DuelAI_RunSummonSearch(s32 side, u32 actions, DuelAISummonFilter filter, s32 mode, s32 argument)
{
    DuelAISummonSearch *search = &((DuelAISummonWork *)data_ov003_0229deac)->search;
    DuelAISummonSearch saved = *search;
    s32 context = data_ov003_022c40ac.unk_64;
    BOOL found;

    DuelAI_InitSummonSearch(side, actions, filter, mode, argument);
    while (DuelAI_StepGeminiSummonSearch(side, filter, AI_IMMEDIATE_HAND_ONLY ? 1 : mode) != -1) {
    }
    search->index = -1;
    while (DuelAI_StepHandSummonSearch(side, filter, mode) != -1) {
    }
    data_ov003_022c40ac.unk_64 = context;
    found = FALSE;
    if (data_ov003_022a2f8c.plan.index >= 0) {
        data_ov003_022c33b4 = search->best;
        found = TRUE;
    }
    *search = saved;
    return found;
}

BOOL DuelAI_RunAutoSummonSearch(s32 side, DuelAISummonFilter filter, s32 mode, s32 argument)
{
    return DuelAI_RunSummonSearch(side, AI_SUMMON_AUTO_ACTIONS, filter, mode, argument);
}

#if AI_PREVIEW_DOUBLE_SUMMON
#define CID_DOUBLE_SUMMON 0x1C33

static u32 FilterHandSummons(s32 side, s32 zone, s32 index)
{
    return zone == 11 ? DUEL_SUMMON_ACTION_NORMAL : 0;
}

BOOL DuelAI_PreviewExtraSummon(s32 side, const DuelAICandidate *card, s32 mode, s32 argument)
{
    // Chain Summoning uses the same rule but keeps its original availability check.
    DuelAISummonFilter filter = card->cid == CID_DOUBLE_SUMMON ? FilterHandSummons : NULL;
    return DuelAI_RunAutoSummonSearch(side, filter, mode, argument);
}
#endif

// Return -1 while searching, 0 without a plan, or 1 after restoring its simulation.
s32 DuelAI_StepSummonSearch(s32 side)
{
    DuelAISummonWork *work = (DuelAISummonWork *)data_ov003_0229deac;
    DuelAISummonSearch *search = &work->search;

    switch (search->stage) {
    case SUMMON_START:
        search->instance = 0;
        if (data_ov003_02298a28.unk_14 || data_ov003_02298a28.active) {
            return 0;
        }
        if (side != work->side) {
            return 0;
        }
        if (gDuelState.phase == 5) {
            return 0;
        }
        if (!DuelAI_CheckSummonAvailability(side, TRUE)) {
            return 0;
        }
        DuelAI_InitSummonSearch(side, AI_SUMMON_AUTO_ACTIONS, NULL, 0, -1);
        if (!search->actions) {
            return 0;
        }
        search->stage++;
        search->step = 0;
        search->index = -1;
        // Fall through to the first field candidate.
    case SUMMON_FIELD:
        if (DuelAI_StepGeminiSummonSearch(side, NULL, AI_SUMMON_HAND_ONLY) < 0) {
            search->stage++;
            search->step = 0;
            search->index = -1;
        }
        break;
    case SUMMON_HAND:
        if (DuelAI_StepHandSummonSearch(side, NULL, 0) >= 0) {
            break;
        }
        search->stage++;
        search->step = 0;
        search->index = -1;
        // Fall through to publish the best plan on this update.
    default:
        search->stage = SUMMON_START;
        data_ov003_022c40ac.unk_64 = 0;
        if (data_ov003_022a2f8c.plan.index >= 0) {
            data_ov003_022c33b4 = search->best;
            return 1;
        }
        return 0;
    }
    return -1;
}

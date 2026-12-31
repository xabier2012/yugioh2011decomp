// Run a summon simulation to completion or advance it by one update.
#pragma thumb on

#include "functions.h"
#include "ov005/duel_ai_summon.h"
#include "variables.h"

#define CID_TUNED_MAGICIAN 0x2110
#define INSTANCE(card) ((card).instanceLow + ((card).instanceHigh << 1))

s32 DuelAI_StepSummonSimulation(s32 side, s32 fieldSide, s32 index, s32 instance, DuelAISummonPlan *plan,
                                s32 mode, s32 count, u16 *tributes, s32 sourceCid, s32 argument,
                                DuelAISummonCandidate *candidate, s32 sourceMode, s32 option, u32 flags,
                                DuelAISummonSearch *search);

BOOL DuelAI_RunSummonSimulation(s32 side, s32 fieldSide, s32 index, s32 instance, s32 mode, s32 count, u16 *tributes,
                                s32 sourceCid, s32 argument, DuelAISummonCandidate *candidate, s32 sourceMode, s32 option,
                                u32 flags)
{
    DuelAISummonSearch search = {0};
    DuelAISummonCandidate fallback = {0};
    DuelAISummonPlan plan = {0};
    s32 result;

    if (!candidate) {
        candidate = &fallback;
    }
    do {
        result = DuelAI_StepSummonSimulation(side, fieldSide, index, instance, &plan, mode, count, tributes,
                                             sourceCid, argument, candidate, sourceMode, option, flags, &search);
    } while (result < 0);
    return result;
}

s32 DuelAI_StepHandSummonPlan(s32 side, s32 index, DuelAISummonPlan *plan, DuelAISummonCandidate *candidate, u32 flags)
{
    return DuelAI_StepSummonSimulation(side, -1, index, 0, plan, plan->mode, plan->tributeCount, plan->tributes,
                                       plan->cid, 0, candidate, 0, plan->option, flags,
                                       &((DuelAISummonWork *)data_ov003_0229deac)->search);
}

s32 DuelAI_StepFieldSummonPlan(s32 side, s32 zone, DuelAISummonCandidate *candidate, DuelAISummonPlan *plan,
                               DuelAISummonSearch *search)
{
    s32 instance = 0;
    u32 flags = 1;

    // Only the first step reads the monster and chooses the simulation flags.
    if (!search->simulationStep) {
        s32 cid = func_ov005_022c5aa4(side, zone);
        if (cid) {
            instance = INSTANCE(gDuelState.players[side & 1].field[zone]);
        }
        switch (cid) {
        case CID_TUNED_MAGICIAN:
            flags = 2;
            break;
        case 0:
            return 0;
        }
    }
    return DuelAI_StepSummonSimulation(side, side, zone, instance, plan, 0, 0, NULL, 0, 0, candidate, -1, 0, flags, search);
}

s32 DuelAI_RunFieldSummonPlan(s32 side, s32 zone, DuelAISummonCandidate *candidate, DuelAISummonPlan *plan)
{
    DuelAISummonSearch search = {0};
    s32 result;

    do {
        result = DuelAI_StepFieldSummonPlan(side, zone, candidate, plan, &search);
    } while (result < 0);
    return result;
}

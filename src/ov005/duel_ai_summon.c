// Keep the best simulation and the corresponding summon plan together.
#pragma thumb on

#include "card_archetype.h"
#include "card_lists.h"
#include "functions.h"
#include "ov003/duel_hand_search.h"
#include "ov005/duel_ai_summon.h"
#include "variables.h"

// Ignore a value gain in the restricted comparison, leaving the full mask intact.
#define AI_SUMMON_IGNORE_VALUE FALSE

#define CID_CHAIN_DOG 0x2397
#define CID_VICE_DRAGON 0x1F37
#define CID_GULDFAXE 0x2456

typedef struct {
    /* 0x000 */ DuelAIEffectDetails details;
    /* 0x0FC */ u8 unk_0FC[0x1A0 - 0xFC];
} SummonScore;

typedef struct {
    /* 0x00000 */ u8 unk_00000[0x25508];
    /* 0x25508 */ DuelAIEffectDetails current;
    /* 0x25604 */ u8 unk_25604[0x25F44 - 0x25604];
    /* 0x25F44 */ SummonScore sides[2];
} SummonWork;

extern DuelAIPlanEntry data_ov003_022c349c[];
extern DuelAISummonPlan data_ov003_022a2f90;

#define WORK ((SummonWork *)data_ov003_0229deac)
#define CURRENT (&WORK->current)
#define SIMULATION data_ov003_022c33ac.details
#define ZONE(i) ((i) < 10 ? data_ov003_022c349c[i].zonePlusOne : 0)
#define INSTANCE(card) ((card).instanceLow + ((card).instanceHigh << 1))
#define HAS_FLAG_400(d) ((d)->flags & 0x400)

BOOL func_ov005_022f0f60(s32 side, s32 index, DuelAISummonCandidate *candidate, s32 mode);
s32 func_ov005_022d10cc(s32 side, s32 cid, s32 a, s32 b, s32 option);
void func_ov005_02308264(s32 side, DuelAISummonCandidate *candidate, DuelAISummonPlan *plan);
BOOL func_ov003_021b9dac(s32 side);
s32 func_ov003_021b135c(s32 side, s32 cid);

BOOL DuelAI_TrySaveSummonPlan(s32 side, s32 sourceCid, DuelAISummonCandidate *candidate,
                              DuelAISummonPlan *plan, DuelAIEffectDetails *best)
{
    u32 mask;
    BOOL force = FALSE;
    BOOL gain = FALSE;
    s32 cid;
    s32 index;

    if (!HAS_FLAG_400(side < 0 ? CURRENT : &WORK->sides[side].details) && HAS_FLAG_400(&SIMULATION)) {
        gain = TRUE;
    }
    if (gain) {
        BOOL better = TRUE;
        if (HAS_FLAG_400(best) && SIMULATION.score <= best->score) {
            better = FALSE;
        }
        if (better) {
            force = TRUE;
        }
    }
    mask = 0x1FE;
    if (!force && !HAS_FLAG_400(best) && SIMULATION.priority && !best->priority) {
        force = TRUE;
    }
    if (!force && !SIMULATION.unk_02) {
        s16 i = 0;
        if (!data_ov003_022c346c.zonePlusOne) {
            return FALSE;
        }
        for (; ZONE(i) && i < 10; i++) {
            if (plan->zone + 1 == ZONE(i)) {
                break;
            }
        }
        if (i >= 10) {
            return FALSE;
        }
        if (!plan->special && SIMULATION.otherLP > 0 && func_ov005_022f0f60(side, i, candidate, 0)) {
            s32 j;
            switch (func_ov005_022d10cc(side, candidate->otherCid, 0, 0, plan->option)) {
            case -1:
                if (!data_ov003_022c349c[i].marked) {
                    for (j = 0; ZONE(j); j++) {
                        if (j != i && WORK->current.entries[j].status && WORK->current.entries[j].marked) {
                            j = 0xFF;
                            break;
                        }
                    }
                    if (j == 0xFF) {
                        break;
                    }
                } else {
                    break;
                }
                // Fall through when the plan has no marked alternative.
            case 1:
                return FALSE;
            }
        }
    }
    if (plan->special) {
        func_ov005_02308264(side, candidate, plan);
    }
    if (best->score != -1 && best->score != -2 && !func_ov003_02269b00(side, 5)) {
        // Preserve the full comparison for the two sentinel scores or side flag 5.
        mask &= ~(0xA2 | (AI_SUMMON_IGNORE_VALUE ? 4 : 0));
    }
    if (force || (DuelAI_CompareEffectDetails(CURRENT, best) & mask)) {
        cid = SIMULATION.followUpCid;
        *best = data_ov003_022c33b4;
        plan->found = FALSE;
        switch (cid) {
        case 0:
            if (!plan->special && Card_IsFusion(candidate->cid) && Archetype_IsGladiatorBeast(candidate->cid)
                && Archetype_IsGladiatorBeast(sourceCid) && func_ov003_021b9dac(side)) {
                plan->mode = 1;
            }
            break;
        case 0xE3E:
        case CID_CHAIN_DOG:
            index = func_ov003_021b135c(side, cid);
            if (index >= 0) {
                plan->special = 0;
                plan->mode = 0;
                plan->index = index;
                plan->instance = INSTANCE(((DuelHandEntry *)gDuelState.players[side & 1].graveyard)[index]);
                plan->cid = cid;
                plan->found = TRUE;
            }
            break;
        case 0xE67:
        case CID_VICE_DRAGON:
        case CID_GULDFAXE:
            index = Duel_FindHandName(side, cid);
            if (index >= 0) {
                plan->special = 0;
                plan->mode = 0;
                plan->index = index;
                plan->instance = INSTANCE(gDuelState.players[side & 1].hand[index]);
                plan->cid = cid;
                plan->found = TRUE;
            }
            break;
        }
        data_ov003_022a2f90 = *plan;
        return TRUE;
    }
    return FALSE;
}

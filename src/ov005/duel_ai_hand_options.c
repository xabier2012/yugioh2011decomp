// Build the AI's two summon options for each card in hand.
#pragma thumb on

#include "ov005/duel_ai_summon.h"

#include "functions.h"
#include "ov003/duel_summon_actions.h"
#include "ov005/duel_ai_field_score.h"
#include "variables.h"

// Only unrestricted searches may change which physical copy represents a CID.
#define AI_PREFER_LAST_HAND_COPY FALSE
// Keep the later hand slot when the highest alternate priorities tie.
#define AI_LAST_ALTERNATE_ON_TIE FALSE
#define CID_BOOK_OF_TAIYOU 0x1537
#define OPTION_WORD(n) options[(n) >> 5]
#define OPTION_BIT(n) (1u << ((n) & 31))

s32 DuelAI_EstimateSummonTributes(s32 side, s32 instance, s32 arg2, s32 arg3);
BOOL DuelAI_CanPayChainEnergy(s32 side);
BOOL func_ov005_023802b0(s32 side);
s32 func_ov005_022d3d68(s32 side, s32 cid, s32 mode);
u32 func_ov005_0234e874(s32 side, s32 arg1, s32 cid, s32 arg3, s32 zone, s32 action,
                         s32 mode, s32 arg7, s32 arg8, s32 arg9);

s32 DuelAI_AdjustSummonMode(s32 side, s32 instance, s32 arg2, s32 mode)
{
    if (mode == 3) {
        // The original repeats the query when at least one tribute is needed.
        mode = DuelAI_EstimateSummonTributes(side, instance, arg2, 0) < 1
                   ? 1
                   : DuelAI_EstimateSummonTributes(side, instance, arg2, 0);
        if (mode * 1000 >= gDuelState.players[side & 1].lifePoints) {
            mode = 1;
        }
    }
    return mode;
}

BOOL DuelAI_ResetHandSummonOptions(s32 side, u32 *options)
{
    s32 i;

    for (i = 0; i < 5; i++) {
        options[i] = 0;
    }
    return DuelAI_CanPayChainEnergy(side);
}

void DuelAI_BuildHandSummonOptions(s32 side, u32 *options, DuelAISummonFilter filter, s32 mode, s32 requestedIndex, BOOL firstPass)
{
    s32 i;
    s32 count;
    u32 actions = DUEL_SUMMON_ACTION_NORMAL;
    s32 otherIndex = -1;

    count = gDuelState.players[side & 1].handCount;
    count = (u32)count > 60 ? 60 : count;
    if (DuelAI_HasCandidateCid(CID_BOOK_OF_TAIYOU)) {
        actions |= 0x40;
    }
    if (requestedIndex >= 0 && func_ov005_023802b0(side) && !data_ov003_022c412c.skip) {
        otherIndex = Duel_FindHandInstance(side, data_ov003_022c412c.instance);
    }
    for (i = 0; i < count; i++) {
        DuelHandEntry *card = &gDuelState.players[side & 1].hand[i];
        s32 cid = card->cid;
        s32 instance = card->instanceLow + (card->instanceHigh << 1);
        s32 adjusted = DuelAI_AdjustSummonMode(side, instance, 0, mode);
        s32 j;

        if (!cid || (requestedIndex >= 0 && i != requestedIndex && i != otherIndex)) {
            continue;
        }
        // The second pass keeps alternate options found on the first pass.
        if (!firstPass && (OPTION_WORD(2 * i + 1) & OPTION_BIT(2 * i + 1))) {
            continue;
        }
        // Compare CIDs before asking the filter or checking available actions.
        if (AI_PREFER_LAST_HAND_COPY && requestedIndex < 0 && !filter) {
            for (j = i + 1; j < count; j++) {
                if (cid == gDuelState.players[side & 1].hand[j].cid) {
                    break;
                }
            }
            if (j < count) {
                continue;
            }
        } else if (i > 0) {
            for (j = 0; j < i; j++) {
                if (cid == gDuelState.players[side & 1].hand[j].cid) {
                    break;
                }
            }
            if (j < i) {
                continue;
            }
        }
        if (filter && !(filter(side, 11, i) & actions)) {
            continue;
        }
        if (!(DuelAI_GetSummonActions(side, instance, 1, adjusted, filter != NULL) & actions)) {
            continue;
        }
        if (func_ov005_022d3d68(side, cid, 1) == 1) {
            continue;
        }
        if (!(func_ov005_0234e874(side, -1, cid, 0, 11, 0x10, adjusted, 0, 1, 0) & actions)) {
            continue;
        }
        // The even bit admits the slot. The alternate action needs a second check.
        OPTION_WORD(2 * i) |= OPTION_BIT(2 * i);
        if ((func_ov005_0234e874(side, -1, cid, 0, 11, 0x10, adjusted, 0, 0, 1) & actions)
            && func_ov005_022d10cc(side, cid, 0, 0, mode) != 1) {
            OPTION_WORD(2 * i + 1) |= OPTION_BIT(2 * i + 1);
        }
    }
}

// Only odd bits can be cleared here. The ordinary hand options remain intact.
s32 DuelAI_PruneAlternateSummons(s32 side, u32 *options)
{
    s32 i;
    s32 count;
    u32 remove[2] = { 0 };
    s32 best = 0;
    s32 winner = -1;
    s32 marked = 0;
    s32 remaining;

    count = gDuelState.players[side & 1].handCount;
    count = (u32)count > 60 ? 60 : count;
    remaining = 0;
    for (i = 0; i < count; i++) {
        s32 priority;

        if (!(OPTION_WORD(i * 2 + 1) & OPTION_BIT(i * 2 + 1))) {
            continue;
        }
        priority = func_ov005_022d3d68(side, gDuelState.players[side & 1].hand[i].cid, 1);
        // The builder normally excludes priority 1. Do not count it or clear its bit.
        if (priority == 1) {
            continue;
        }
        remaining++;
        if (priority > 1) {
            remove[i >> 5] |= OPTION_BIT(i);
            if (AI_LAST_ALTERNATE_ON_TIE ? priority >= best : priority > best) {
                best = priority;
                winner = i;
            }
            marked++;
        } else {
            best = 0x7FFFFFFF;
        }
    }
    if (!marked) {
        return remaining;
    }
    // Keep a single maximum only when every counted option was marked.
    if (marked == remaining) {
        remove[winner >> 5] &= ~OPTION_BIT(winner);
        marked--;
    }
    if (marked > 0) {
        for (i = 0; i < count; i++) {
            if (remove[i >> 5] & OPTION_BIT(i)) {
                OPTION_WORD(i * 2 + 1) &= ~OPTION_BIT(i * 2 + 1);
                remaining--;
            }
        }
    }
    return remaining;
}

s32 DuelAI_CollectHandSummonOptions(s32 side, u32 *options, DuelAISummonFilter filter, s32 mode, s32 requestedIndex)
{
    s32 result = 0;

    if (DuelAI_ResetHandSummonOptions(side, options)) {
        DuelAI_BuildHandSummonOptions(side, options, filter, mode, requestedIndex, TRUE);
        result = DuelAI_PruneAlternateSummons(side, options);
    }
    return result;
}

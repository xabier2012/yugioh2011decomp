// Unique card IDs considered during the AI's battle simulations.
#pragma thumb on

#include "ov005/duel_ai_field_score.h"

// Try Pyramid Energy first when it is present. Both scans use a pointer
// in the edited build to keep the four functions within their original span.
#define AI_PYRAMID_ENERGY_FIRST 0

extern void Duel_ClearMemory(void *dest, u32 size);

void DuelAI_ClearCandidateCids(void)
{
    Duel_ClearMemory(FIELD_WORK->candidateCids, sizeof(FIELD_WORK->candidateCids));
}

BOOL DuelAI_AddCandidateCid(s32 cid)
{
#if AI_PYRAMID_ENERGY_FIRST
    u16 *list = FIELD_WORK->candidateCids;
    u16 *item = list;
    s32 left = AI_CANDIDATE_CID_COUNT;

    if (!cid) {
        return FALSE;
    }
    do {
        if (*item == cid) {
            return TRUE;
        }
        if (!*item) {
            if (cid == 0x153D) {
                // Move the old first entry into the free slot.
                *item = list[0];
                item = list;
            }
            *item = cid;
            return TRUE;
        }
        item++;
    } while (--left);
#else
    s32 i;

    if (!cid) {
        return FALSE;
    }
    for (i = 0; i < AI_CANDIDATE_CID_COUNT; i++) {
        if (FIELD_WORK->candidateCids[i] == cid) {
            return TRUE;
        }
        if (!FIELD_WORK->candidateCids[i]) {
            FIELD_WORK->candidateCids[i] = cid;
            return TRUE;
        }
    }
#endif
    return FALSE;
}

s32 DuelAI_GetCandidateCid(u32 index)
{
    if (index >= AI_CANDIDATE_CID_COUNT) {
        return 0;
    }
    return FIELD_WORK->candidateCids[index];
}

// Zero matches an unused slot, even though it cannot be inserted.
BOOL DuelAI_HasCandidateCid(s32 cid)
{
#if AI_PYRAMID_ENERGY_FIRST
    u16 *item = FIELD_WORK->candidateCids;
    s32 left = AI_CANDIDATE_CID_COUNT;

    do {
        if (*item == cid) {
            return TRUE;
        }
        item++;
    } while (--left);
#else
    s32 i;

    for (i = 0; i < AI_CANDIDATE_CID_COUNT; i++) {
        if (FIELD_WORK->candidateCids[i] == cid) {
            return TRUE;
        }
    }
#endif
    return FALSE;
}

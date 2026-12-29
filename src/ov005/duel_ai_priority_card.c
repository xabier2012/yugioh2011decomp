// Priority checks shared by target selection and other card evaluations.
#pragma thumb on

#include "ov005/duel_ai_lists.h"
#include "ov005/duel_ai_target.h"

#include "card.h"
#include "variables.h"

// Optional extra priority for a single download. The pending request is one-based.
#define DUEL_AI_DOWNLOAD_PRIORITY 0
#define PRIORITY_DOWNLOAD_ID 189
#define PRIORITY_DOWNLOAD_CID 0x20CE // Jurrac Stauriko

BOOL DuelAI_IsPriorityCard(s32 cid, s32 param)
{
    if (DuelAI_GetCopyLimit(cid) < CARD_LIMIT_DEFAULT) {
        return TRUE;
    }
    if (DuelAI_HasConditionalPriority(cid, param)) {
        return TRUE;
    }
    if (DuelAI_IsDefenseCard(cid)) {
        return TRUE;
    }
    if (DuelAI_IsExtraPriorityCard(cid)) {
        return TRUE;
    }
    if (DUEL_AI_DOWNLOAD_PRIORITY && cid == PRIORITY_DOWNLOAD_CID && gDuelSetup.unk_7B0 == 0x2001 &&
        gDuelSetup.pendingDownload == PRIORITY_DOWNLOAD_ID + 1) {
        return TRUE;
    }
    return FALSE;
}

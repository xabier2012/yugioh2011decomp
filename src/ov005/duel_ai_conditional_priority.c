// Conditional priority is checked before the defense and extra lists.
#pragma thumb on

#include "ov005/duel_ai_lists.h"

extern BOOL func_ov003_0226969c(s32 index);

BOOL DuelAI_HasConditionalPriority(s32 cid, s32 param)
{
    if (!DuelAI_InConditionalList(cid, TRUE)) {
        return FALSE;
    }

    // Only the list lookup resolves Speed Spells. The exceptions use the original CID.
    switch (cid) {
    case 0x1466: // Dark Necrofear
        if (func_ov003_0226969c(26)) {
            return FALSE;
        }
        // fall through
    case 0x1522: // Vampire Lord
    case 0x1645: // Exodia Necross
    case 0x185C: // Sacred Phoenix of Nephthys
    case 0x1CF1: // Yubel
    case 0x1CF2: // Yubel - Terror Incarnate
    case 0x24A6: // Gusto Skwirl
    case 0x24E5: // Necro Fleur
        // The last two CIDs are absent from the original list.
        return !param;
    case 0x1322: // Snatch Steal
    case 0x1EDF: // Mark of the Rose
        return !func_ov003_0226969c(26);
    default:
        return TRUE;
    }
}

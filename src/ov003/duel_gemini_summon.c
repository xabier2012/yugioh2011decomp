// Check a Gemini monster's second Normal Summon on the field.
#pragma thumb on

#include "ov003/duel_gemini_summon.h"

#include "card_lists.h"
#include "ov003/duel_field_attribute.h"
#include "ov003/duel_field_order.h"
#include "ov003/duel_field_resolver.h"
#include "ov003/duel_target_list.h"
#include "variables.h"

// Zero keeps every monster eligible. Apply this only to the AI's action check.
#define DUEL_AI_SKIP_GEMINI_CID 0

#define CID_TUALATIN 0x197D
#define CID_WORM_BAIT 0x2146
#define CID_HEAT_WAVE 0x23B3

BOOL func_ov003_021a30ec(s32 side, s32 zone);
BOOL func_ov003_021b9e6c(s32 side);
BOOL func_ov003_021ae94c(s32 side, s32 zone, s32 cid);
s32 Duel_CountActiveFieldCopiesWithValue(s32 side, s32 cid, s32 value);
BOOL Duel_HasSlotEffectKind(s32 side, s32 zone, s32 cid, s32 kind);
s32 Duel_GetFieldLevel(s32 side, s32 zone);
s32 Duel_CountRemainingNormalSummons(s32 side);

// Some effects check the zone independently of the player's remaining summons.
BOOL Duel_CheckGeminiSummonZone(s32 side, s32 zone)
{
    BOOL ignoreTualatin;

    if (!gDuelState.players[side & 1].field[zone].position) {
        return FALSE;
    }
    // Bit 6 blocks the zone even when the remaining summon count is positive.
    if ((gDuelState.players[side & 1].field[zone].flags >> 6) & 1) {
        return FALSE;
    }
    if (!Card_IsGeminiMonster(Duel_GetFieldCid(side, zone))) {
        return FALSE;
    }
    if (func_ov003_021a30ec(side, zone)) {
        return FALSE;
    }
    if (!func_ov003_021b9e6c(side)) {
        return FALSE;
    }
    if (func_ov003_021ae94c(side, zone, func_ov003_021a3320(side, zone))) {
        return FALSE;
    }
    if (Card_IsSpecialSummonOnly(gDuelState.players[side & 1].field[zone].cid)) {
        return FALSE;
    }
    // Keep the monster effect check separate from Tualatin's attribute test.
    ignoreTualatin = (func_ov003_021afbdc(side, zone) & 2) > 0;
    if (!ignoreTualatin
        && Duel_CountActiveFieldCopiesWithValue(1 - side, CID_TUALATIN, Duel_GetFieldAttribute(side, zone))) {
        return FALSE;
    }
    if (Duel_HasSlotEffectKind(side, 11, CID_WORM_BAIT, 1)) {
        // Worm Bait excludes Levels 3 and 4.
        if ((u32)Duel_GetFieldLevel(side, zone) - 3 <= 1) {
            return FALSE;
        }
    }
    if (Duel_HasSlotEffect(0, 11, CID_HEAT_WAVE)) {
        return FALSE;
    }
    return TRUE;
}

BOOL Duel_CanGeminiSummon(s32 side, s32 zone)
{
    if (!Duel_CountRemainingNormalSummons(side)) {
        return FALSE;
    }
    if (DUEL_AI_SKIP_GEMINI_CID && (u32)side < 2 && gDuelControlModes[side] == DUEL_CONTROL_AI
        && gDuelState.players[side].field[zone].cid == DUEL_AI_SKIP_GEMINI_CID) {
        return FALSE;
    }
    return Duel_CheckGeminiSummonZone(side, zone);
}

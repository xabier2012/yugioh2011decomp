// Estimate the identity of a hidden field card for the AI's simulation.
#pragma thumb on

#include "ov005/duel_ai_field_score.h"

#include "card.h"
#include "functions.h"
#include "ov003/duel_field_order.h"
#include "ov003/duel_field_resolver.h"

#define CID_FUSILIER_DRAGON 0x1838
#define CID_BEAST_KING_BARBAROS 0x1CB2
#define CID_BEHEMOTH 0x1864
#define CID_MAGICAL_HATS 0x1362

// Choose existing monster IDs. The substitute's level also affects the battle forecast.
#define DUEL_AI_HIDDEN_LOW 0x129F  // Alligator's Sword
#define DUEL_AI_HIDDEN_MID 0x1270  // Firewing Pegasus
#define DUEL_AI_HIDDEN_HIGH 0x0FF8 // Red-Eyes B. Dragon
#define DUEL_AI_HIDDEN_FIELD CID_UMI
#define DUEL_AI_HIDDEN_BACK_ROW 0x1317 // Mirror Force

#if DUEL_AI_HIDDEN_LOW < 1 || DUEL_AI_HIDDEN_LOW > 0x3FFF || DUEL_AI_HIDDEN_MID < 1 || DUEL_AI_HIDDEN_MID > 0x3FFF \
    || DUEL_AI_HIDDEN_HIGH < 1 || DUEL_AI_HIDDEN_HIGH > 0x3FFF || DUEL_AI_HIDDEN_FIELD < 1 \
    || DUEL_AI_HIDDEN_FIELD > 0x3FFF || DUEL_AI_HIDDEN_BACK_ROW < 1 || DUEL_AI_HIDDEN_BACK_ROW > 0x3FFF
#error Hidden field substitutes must be nonzero 14-bit card IDs
#endif

__declspec(noinline) s32 DuelAI_GetHiddenMonsterLevel(s32 side, s32 zone, s32 cid)
{
    s32 level = 0;

    if (zone >= 0 && zone <= 4) {
        level = Duel_GetFieldLevel(side, zone);
        if (level > 0) {
            switch (cid) {
            case CID_FUSILIER_DRAGON:
            case CID_BEAST_KING_BARBAROS:
                if (gDuelState.players[side & 1].field[zone].effectValue) {
                    level = 4;
                }
                break;
            case CID_BEHEMOTH:
                if (gDuelState.players[side & 1].field[zone].effectValue) {
                    level = 6;
                }
                break;
            }
        }
    }
    return level;
}

__declspec(noinline) s32 DuelAI_MaskFieldCid(s32 side, s32 zone, s32 cid)
{
    if (cid && zone >= 0 && zone <= 10 && DuelAI_IsFieldCardHidden(side, zone)) {
        if (zone <= 4) {
            s32 level;
            s32 race = Card_GetRace(cid);

            if (Duel_HasSlotEffect(side, zone, CID_MAGICAL_HATS)) {
                s32 i;

                if (race != CARD_RACE_SPELL && race != CARD_RACE_TRAP) {
                    return cid;
                }
                for (i = 0; i <= 4; i++) {
                    if (i != zone && gDuelState.players[side & 1].field[i].cid
                        && Duel_HasSlotEffectKind(side, i, CID_MAGICAL_HATS, 5)) {
                        return gDuelState.players[side & 1].field[i].cid;
                    }
                }
                level = 1;
            } else {
                level = DuelAI_GetHiddenMonsterLevel(side, zone, cid);
            }
            if (level > 0) {
                if (level <= 4) {
                    cid = DUEL_AI_HIDDEN_LOW;
                } else if (level <= 6) {
                    cid = DUEL_AI_HIDDEN_MID;
                } else {
                    cid = DUEL_AI_HIDDEN_HIGH;
                }
            }
        } else {
            cid = DUEL_AI_HIDDEN_FIELD;
            if (zone != 10) {
                cid = DUEL_AI_HIDDEN_BACK_ROW;
            }
        }
    }
    return cid;
}

s32 DuelAI_GetStoredFieldCid(s32 side, s32 zone)
{
    return DuelAI_MaskFieldCid(side, zone, gDuelState.players[side & 1].field[zone].cid);
}

s32 DuelAI_GetResolvedFieldCid(s32 side, s32 zone)
{
    return DuelAI_MaskFieldCid(side, zone, func_ov003_021a3320(side, zone));
}

s32 DuelAI_GetFieldCid(s32 side, s32 zone)
{
    return DuelAI_MaskFieldCid(side, zone, Duel_GetFieldCid(side, zone));
}

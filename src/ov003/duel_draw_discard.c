// Resolve the draw first, then use the change in hand size to request a discard.
#pragma thumb on

#include "ov003/duel_draw.h"

#include "ov003/duel_effect_dispatch.h"
#include "ov003/duel_field_resolver.h"
#include "ov003/duel_field_transfer.h"
#include "variables.h"

// Only Helping Robo For Combat can opt into returning the card to the top.
#define HELPING_ROBO_RETURN_TO_TOP 0

// Keep this many of the cards gained before applying the Parasite Paracide adjustment.
#define GRACEFUL_CHARITY_KEEP 1

#if GRACEFUL_CHARITY_KEEP < 1 || GRACEFUL_CHARITY_KEEP > 2
#error "Choose one or two cards to keep for Graceful Charity"
#endif

extern s32 Duel_GetLinkedEffectCid(const DuelEffectSource *source);
extern s32 Duel_QueueEffectDraw(s32 side, s32 count);
extern void DuelSelection_StartOwnHand(s32 side, s32 cid);

s32 Duel_ResolveDrawDiscard(DuelEffectSource *source, const void *context)
{
    s32 side = source->side;
    s32 draw = Duel_GetDrawCount(source);
    s32 gained, discard, marked, i;

    // Mystical Refpanel redirects the draw to the other player.
    if (Duel_GetLinkedEffectCid(source) == 0x12DA) {
        side = 1 - side;
    }
    switch (gDuelEffectDispatch.stage) {
    case 0x80:
        gDuelEffectDispatch.handBeforeDraw = gDuelState.players[side & 1].handCount;
        return Duel_QueueEffectDraw(side, draw) <= 0 ? 0 : 0x7F;
    case 0x7F:
        gained = gDuelState.players[side & 1].handCount - gDuelEffectDispatch.handBeforeDraw;
        marked = 0;
        for (i = 0; i < gDuelState.players[side & 1].handCount; i++) {
            DuelHandEntry *card = &gDuelState.players[side & 1].hand[i];

            if (Duel_HasSlotEffectValue(side, 11, 0x12A1, card->instanceLow + (card->instanceHigh << 1))) {
                marked++;
            }
        }
        discard = gained - 1;
        if (GRACEFUL_CHARITY_KEEP != 1 && source->cid == 0x12CC) {
            discard = gained - GRACEFUL_CHARITY_KEEP;
        }
        if (marked > 1) {
            discard -= marked - 1;
        }
        switch (source->cid) {
        case 0x0DAE: // Speed Spell - Angel Baton
            if (discard > 0) {
                DuelSelection_StartDiscardMode2(side, discard, FALSE, FALSE, side != source->side);
            }
            break;
        case 0x15DC: // Helping Robo For Combat
        case 0x1888: // Good Goblin Housekeeping
            if (gDuelState.players[side & 1].handCount - marked) {
                DuelSelection_StartOwnHand(source->side, source->cid);
                return 0x7E;
            }
            break;
        default: // Graceful Charity, Treasure Map and Spiral Spear Strike
            if (discard > 0) {
                DuelSelection_StartDiscard(side, discard, FALSE, side != source->side);
            }
            break;
        }
        break;
    case 0x7E:
        if (gDuelSelectionResult.hasHandChoice) {
            BOOL onTop = HELPING_ROBO_RETURN_TO_TOP && source->cid == 0x15DC;

            Duel_QueueHandToDeck(source->side, gDuelSelectionResult.handIndex, onTop);
        }
        break;
    }
    return 0;
}

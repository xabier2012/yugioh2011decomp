// Resolve the signed number of cards to draw, including effects that depend on duel state.
#pragma thumb on

#include "ov003/duel_draw.h"

#include "card_archetype.h"
#include "card_lists.h"
#include "ov003/duel_field_resolver.h"
#include "variables.h"

// Card of Sanctity and Fabled Ragin normally refill to the same size.
#define SANCTITY_HAND_SIZE 2

#if SANCTITY_HAND_SIZE < 1 || SANCTITY_HAND_SIZE > 2
#error "Card of Sanctity checks for two cards before the cost is paid"
#endif

extern s32 Duel_CountGraveyardName(s32 side, s32 cid);
extern s32 Duel_CountOccupiedFieldSlots(s32 side);
extern s32 Duel_CountDistinctFieldMatches(s32 side, BOOL (*matches)(s32 cid));

s32 Duel_GetDrawCount(const DuelEffectSource *source)
{
    s32 side = source->side ^ source->targetSideXor;
    s32 count = 0;
    const DuelDrawCount *row;

    // Mystical Refpanel changes which hand determines the count.
    if (Duel_GetLinkedEffectCid(source) == 0x12DA) {
        side = 1 - side;
    }
    row = CardTable_Find(source->cid, gDuelDrawCounts, DUEL_DRAW_COUNT_ROWS, sizeof(*row));
    if (row) {
        return row->count;
    }

    switch (source->cid) {
    case 0x14E2: // Super Rejuvenation
        count = source->eventWord;
        break;
    case 0x1567: // Card of Sanctity
    case 0x20DF: // Fabled Ragin
        count = (source->cid == 0x1567 ? SANCTITY_HAND_SIZE : 2) - gDuelState.players[side & 1].handCount;
        if (count < 0) {
            count = 0;
        }
        break;
    case 0x1501: // Yamata Dragon
        count = 5 - gDuelState.players[side & 1].handCount;
        if (count < 0) {
            count = 0;
        }
        break;
    case 0x1776: // Legacy of Yata-Garasu
        count = 1 + (source->choices[2] == 2);
        break;
    case 0x17D6: // Dark Mimic LV3
        count = 1 + Duel_HasSlotEffect(source->side, 11, source->cid);
        break;
    case 0x1888: // Good Goblin Housekeeping
        count = 1 + Duel_CountGraveyardName(side, source->cid);
        break;
    case 0x18F9: // Elemental Hero Bubbleman
        if (!gDuelState.players[side & 1].handCount) {
            // When Bubbleman is still present, it must be the only card on this field.
            BOOL missing = source->instance != gDuelState.players[source->side & 1].field[source->slot].instanceLow
                + (gDuelState.players[source->side & 1].field[source->slot].instanceHigh << 1)
                || ((gDuelState.players[source->side & 1].field[source->slot].flags >> 26) & 1);
            s32 fields = Duel_CountOccupiedFieldSlots(side);

            if (fields == !missing) {
                count = 2;
            }
        }
        break;
    case 0x1966: // Broww, Huntsman of Dark World
        count = 1 + (source->side != source->eventData.otherSide
                     && source->side == source->eventData.side);
        break;
    case 0x1BF9: // Fifth Hope
        count = 2 + (source->choices[5] != 0);
        break;
    case 0x1CE9: // Vortex Trooper
        count = source->event == 7 ? 2 : 1;
        break;
    case 0x1CF5: // Cyber Valley
        count = 1 + (source->effectKind == 3);
        break;
    case 0x1D22: // Six Samurai United
    case 0x1F78: // Arcane Barrier
    case 0x23A5: // Karakuri Anatomy
        count = source->choices[5];
        break;
    case 0x1DC3: // Space Gift
        count = Duel_CountDistinctFieldMatches(source->side, Archetype_IsNeoSpacian);
        break;
    case 0x1E96: // Worm Hope
        count = source->event == 22 ? 1 : 0;
        break;
    case 0x22CC: // Vylon Vanguard
        count = source->eventWord >> 24;
        break;
    case 0x248A: // Hope for Escape
        count = gDuelState.players[0].lifePoints - gDuelState.players[1].lifePoints;
        if (count < 0) {
            count = -count;
        }
        count /= 2000;
        break;
    case 0x16BD: // Sasuke Samurai #3
        count = 7 - gDuelState.players[(1 - side) & 1].handCount;
        if (count < 0) {
            count = 0;
        }
        count = -count;
        break;
    }
    return count;
}

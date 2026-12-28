// Resolve the race used when checking a card in the graveyard.
#pragma thumb on

#include "ov003/duel_field_order.h"

#include "card.h"
#include "variables.h"

// The race override has its own effect key, distinct from DNA Surgery.
#define GRAVEYARD_RACE_OVERRIDE 0x0EB4
#define ZOMBIE_WORLD_CID        0x1EB1

s32 Duel_GetGraveyardRace(s32 cid)
{
    if (Card_GetInternalIdBit15(cid)) {
        s32 order = Duel_GetLastFieldOrder(GRAVEYARD_RACE_OVERRIDE);

        if (Duel_GetLastFieldOrder(ZOMBIE_WORLD_CID) > order) {
            return CARD_RACE_ZOMBIE;
        }
        if (order > 0) {
            s32 latest = 0;
            s32 race = 0;
            s32 side;
            s32 zone;

            for (side = 0; side < 2; side++) {
                for (zone = 5; zone <= 10; zone++) {
                    if (Duel_IsFieldCardActive(side, zone, GRAVEYARD_RACE_OVERRIDE)) {
                        if (latest == 0 || latest < gDuelState.players[side & 1].field[zone].order) {
                            latest = gDuelState.players[side & 1].field[zone].order;
                            race = gDuelState.players[side & 1].field[zone].effectValue;
                        }
                    }
                }
            }
            return race;
        }
    }
    return Card_GetRace(cid);
}

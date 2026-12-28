// The race mask may include Machine in addition to the effective race.
#pragma thumb on

#include "ov003/duel_field_race.h"

#include "ov003/duel_field_order.h"
#include "card.h"
#include "variables.h"

s32 Duel_ResolveFieldRace(s32 side, s32 zone, s32 mode);

s32 Duel_GetFieldRace(s32 side, s32 zone)
{
    return Duel_ResolveFieldRace(side, zone, -1);
}

s32 Duel_GetFieldBaseRace(s32 side, s32 zone)
{
    return Duel_ResolveFieldRace(side, zone, -3);
}

u32 Duel_GetFieldRaceMask(s32 side, s32 zone)
{
    s32 race = Duel_ResolveFieldRace(side, zone, -2);

    // In mode -2 the high byte marks a nonzero winning effect order.
    if (!(u8)((u16)race >> 8)
        && gDuelState.players[side & 1].field[zone].position
        && !((gDuelState.players[side & 1].field[zone].flags >> 6) & 1)
        && !((gDuelState.players[side & 1].field[zone].flags >> 1) & 1)
        && !((gDuelState.players[side & 1].field[zone].flags >> 21) & 1)
        && !((gDuelState.players[side & 1].field[zone].flags >> 26) & 1)) {
        switch (Duel_GetFieldCid(side, zone)) {
        case 0x0E66:
        case 0x0E67:
        case 0x0E68:
        case 0x0E69:
        case 0x0E6A:
        case 0x0E6B:
            return (1u << (u8)race) | (1u << CARD_RACE_MACHINE);
        }
    }
    return 1u << (u8)race;
}

BOOL Duel_HasFieldRace(s32 side, s32 zone, s32 race)
{
    return (Duel_GetFieldRaceMask(side, zone) & (1u << race)) != 0;
}

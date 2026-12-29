// The single effective attribute and the full set of attributes can differ.
#pragma thumb on

#include "ov003/duel_field_attribute.h"

#include "ov003/duel_field_order.h"
#include "card.h"
#include "variables.h"

// The resolver treats pointer value 1 as a request to skip field overrides.
s32 Duel_ResolveFieldAttribute(s32 side, s32 zone, s32 *order);

s32 Duel_GetFieldAttribute(s32 side, s32 zone)
{
    return Duel_ResolveFieldAttribute(side, zone, NULL);
}

s32 Duel_GetFieldBaseAttribute(s32 side, s32 zone)
{
    return Duel_ResolveFieldAttribute(side, zone, (s32 *)1);
}

u32 Duel_GetFieldAttributeMask(s32 side, s32 zone)
{
    s32 order;
    s32 attribute = Duel_ResolveFieldAttribute(side, zone, &order);

    if (order == 0
        && gDuelState.players[side & 1].field[zone].position
        && !((gDuelState.players[side & 1].field[zone].flags >> 6) & 1)
        && !((gDuelState.players[side & 1].field[zone].flags >> 1) & 1)
        && !((gDuelState.players[side & 1].field[zone].flags >> 21) & 1)
        && !((gDuelState.players[side & 1].field[zone].flags >> 26) & 1)) {
        switch (Duel_GetFieldCid(side, zone)) {
        case CID_ELEMENTAL_MISTRESS_DORIADO:
        case CID_ELEMENTAL_HERO_ELECTRUM:
            return (1u << attribute) | (1u << CARD_ATTRIBUTE_WATER) | (1u << CARD_ATTRIBUTE_FIRE)
                | (1u << CARD_ATTRIBUTE_EARTH) | (1u << CARD_ATTRIBUTE_WIND);
        case CID_LIGHT_AND_DARKNESS_DRAGON:
            return (1u << attribute) | (1u << CARD_ATTRIBUTE_DARK);
        case CID_DARK_SIMORGH:
            return (1u << attribute) | (1u << CARD_ATTRIBUTE_WIND);
        case CID_SPHERE_OF_CHAOS:
            return (1u << attribute) | (1u << CARD_ATTRIBUTE_LIGHT);
        }
    }
    return attribute ? 1u << attribute : 0;
}

BOOL Duel_HasFieldAttribute(s32 side, s32 zone, s32 attribute)
{
    return (Duel_GetFieldAttributeMask(side, zone) & (1u << attribute)) != 0;
}

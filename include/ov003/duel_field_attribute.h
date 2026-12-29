#ifndef OV003_DUEL_FIELD_ATTRIBUTE_H
#define OV003_DUEL_FIELD_ATTRIBUTE_H

#include "types.h"

// Pass NULL for the current attribute, (s32 *)1 for the base or storage for the field order.
s32 Duel_ResolveFieldAttribute(s32 side, s32 zone, s32 *order);
s32 Duel_GetFieldAttribute(s32 side, s32 zone);
s32 Duel_GetFieldBaseAttribute(s32 side, s32 zone);
u32 Duel_GetFieldAttributeMask(s32 side, s32 zone);
BOOL Duel_HasFieldAttribute(s32 side, s32 zone, s32 attribute);

#endif // OV003_DUEL_FIELD_ATTRIBUTE_H

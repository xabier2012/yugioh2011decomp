#ifndef LINK_DUEL_H
#define LINK_DUEL_H

#include "types.h"

BOOL LinkDuel_IsFirstPair(void);
s32 LinkDuel_ReceiveFromPlayer(s32 player, s32 type, void *dest, u32 size);
s32 LinkDuel_ReceiveAny(s32 type, void *dest, u32 size);
BOOL LinkDuel_Broadcast(s32 type, const void *data, u32 size);
BOOL LinkDuel_HasExpectedPlayers(void);
BOOL LinkDuel_ShouldLeave(void);

#endif // LINK_DUEL_H

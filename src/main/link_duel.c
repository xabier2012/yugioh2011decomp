// Duel messages use session order, which can differ from link peer order.
#pragma thumb on

#include "link_duel.h"
#include "duel_setup.h"
#include "overlay_session.h"
#include "variables.h"

#define LINK_ALL_PEERS 4

s32 Link_GetPlayerCount(void);
BOOL Link_Send(s32 peer, s32 type, const void *data, u32 size);
s32 Link_Receive(s32 peer, s32 type, void *dest, u32 size);
s32 Link_ReceiveAny(s32 type, void *dest, u32 size);

BOOL LinkDuel_IsFirstPair(void) {
    return gDuelSetup.playerSlot <= 1;
}

s32 LinkDuel_ReceiveFromPlayer(s32 player, s32 type, void *dest, u32 size) {
    return Link_Receive(OverlaySession_GetSlot(player), type, dest, size);
}

s32 LinkDuel_ReceiveAny(s32 type, void *dest, u32 size) {
    return Link_ReceiveAny(type, dest, size);
}

BOOL LinkDuel_Broadcast(s32 type, const void *data, u32 size) {
    return Link_Send(LINK_ALL_PEERS, type, data, size);
}

BOOL LinkDuel_HasExpectedPlayers(void) {
    s32 count = Link_GetPlayerCount();

    if (gDuelSetup.fourPlayers) {
        return count == 4;
    }
    return count == 2;
}

BOOL LinkDuel_ShouldLeave(void) {
    return DuelSetup_ShouldLeaveLinkDuel();
}

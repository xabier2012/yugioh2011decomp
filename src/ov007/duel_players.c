// Player ordering, link checks and BG1 destinations in the duel menu.
#pragma optimize_for_size off

#include "ov007/duel_messages.h"

#include "functions.h"
#include "link_duel.h"
#include "variables.h"

#include <gx.h>

// Menu positions 0 and 1 belong to the first pair, 2 and 3 to the second.
s32 DuelMenu_GetPlayerSlot(DuelMenu *menu, s32 player)
{
    switch (player) {
    case 0:
        return gGameState.duelSetup.playerSlot & 1;
    case 1:
        return ((gGameState.duelSetup.playerSlot & 1) ^ 1) & 1;
    case 2:
        return (gGameState.duelSetup.playerSlot & 1) + 2;
    case 3:
        return (((gGameState.duelSetup.playerSlot & 1) ^ 1) & 1) + 2;
    }
    // Out-of-range positions leave the incoming menu address in r0.
    return (s32)menu;
}

BOOL DuelMenu_HasExpectedPlayers(DuelMenu *menu)
{
    return LinkDuel_HasExpectedPlayers();
}

BOOL DuelMenu_IsLinked(DuelMenu *menu)
{
    return Link_GetMode() != 0;
}

u16 *DuelMenu_GetPlayerTilemap(DuelMenu *menu, s32 player)
{
    if (player % 2) {
        return G2_GetBG1ScrPtr();
    }
    return G2S_GetBG1ScrPtr();
}

u8 *DuelMenu_GetPlayerTiles(DuelMenu *menu, s32 player)
{
    if (player % 2) {
        return G2_GetBG1CharPtr();
    }
    return G2S_GetBG1CharPtr();
}

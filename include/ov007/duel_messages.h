#ifndef OV007_DUEL_MESSAGES_H
#define OV007_DUEL_MESSAGES_H

#include "types.h"

typedef struct {
    /* 0x000 */ u8 unk_000[0x9E5];
    /* 0x9E5 */ u8 received;
    /* 0x9E6 */ u8 unk_9E6[2];
} DuelMenu;

BOOL DuelMenu_IsLinked(DuelMenu *menu);
BOOL DuelMenu_HasExpectedPlayers(DuelMenu *menu);
s32 DuelMenu_GetPlayerSlot(DuelMenu *menu, s32 player);
void DuelMenu_DrawTrophyValue(DuelMenu *menu, s32 player);
u16 *DuelMenu_GetPlayerTilemap(DuelMenu *menu, s32 player);
u8 *DuelMenu_GetPlayerTiles(DuelMenu *menu, s32 player);
BOOL DuelMenu_ReceiveMessages(DuelMenu *menu);
BOOL DuelMenu_SendChoice(DuelMenu *menu, s32 choice, BOOL confirm);
BOOL DuelMenu_SendReady(DuelMenu *menu);

#endif // OV007_DUEL_MESSAGES_H

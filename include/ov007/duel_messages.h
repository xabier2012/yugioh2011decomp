#ifndef OV007_DUEL_MESSAGES_H
#define OV007_DUEL_MESSAGES_H

#include "types.h"

typedef struct {
    /* 0x000 */ u8 unk_000[0xA8];
    /* 0x0A8 */ BOOL promptActive;
    /* 0x0AC */ u8 unk_0AC[0x96C - 0xAC];
    /* 0x96C */ BOOL localPrompt;
    /* 0x970 */ s32 replyState;
    /* 0x974 */ s32 exitMode;
    /* 0x978 */ u8 unk_978[8];
    /* 0x980 */ s32 timer;
    /* 0x984 */ u8 unk_984[0x998 - 0x984];
    /* 0x998 */ BOOL exiting;
    /* 0x99C */ u8 unk_99C[0x9DC - 0x99C];
    /* 0x9DC */ s32 state;
    /* 0x9E0 */ s32 phase;
    /* 0x9E4 */ u8 unk_9E4;
    /* 0x9E5 */ u8 received;
    /* 0x9E6 */ u8 unk_9E6[2];
} DuelMenu;

void DuelMenu_ResetExitMode(DuelMenu *menu);
void DuelMenu_PulseBrightness(DuelMenu *menu, BOOL advance, s32 layer);
void DuelMenu_PulseWait(DuelMenu *menu, BOOL advance);
void DuelMenu_ResetBrightness(DuelMenu *menu);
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

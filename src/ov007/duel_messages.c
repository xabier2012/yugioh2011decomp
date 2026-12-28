// Overlay 7 duel menu. The surrounding display and touch routines still use original objects.
#pragma optimize_for_size off

#include "ov007/duel_messages.h"

#include "duel_setup.h"
#include "link_duel.h"
#include "variables.h"

#define DUEL_MENU_TAG 4

enum {
    MENU_COMMAND_0,
    MENU_CHOICE,
    MENU_CONFIRM,
    MENU_READY,
    MENU_REPLY,
    MENU_COMMAND_6 = 6
};

// Offsets are relative to the base used by the menu, including accesses
// past the next BSS label. The intervening storage is still opaque.
typedef struct {
    /* 0x000 */ u8 unk_00[0x50];
    /* 0x050 */ s32 value50;
    /* 0x054 */ s32 value54;
    /* 0x058 */ s32 choice;
    /* 0x05C */ s32 unk_5C;
    /* 0x060 */ s32 accepted;
    /* 0x064 */ BOOL flag64;
    /* 0x068 */ BOOL confirmed;
    /* 0x06C */ BOOL ready;
    /* 0x070 */ BOOL hasReply;
    /* 0x074 */ BOOL flags[4];
    /* 0x084 */ u8 unk_84[0x158 - 0x84];
    /* 0x158 */ BOOL flag158;
    /* 0x15C */ BOOL flag15C;
    /* 0x160 */ s32 unk_160;
    /* 0x164 */ u16 readyCount;
} DuelMessages;

extern DuelMessages sDuelMessages;

BOOL DuelMenu_IsLinked(DuelMenu *menu);
BOOL DuelMenu_HasExpectedPlayers(DuelMenu *menu);
s32 DuelMenu_GetPlayerSlot(DuelMenu *menu, s32 player);
void func_ov007_0215402c(DuelMenu *menu, s32 player);

BOOL DuelMenu_ReceiveMessages(DuelMenu *menu)
{
    DuelMessages *messages;
    u16 data[16];
    s32 slot;
    s32 i;
    s32 parity;
    u16 value;

    if (!DuelMenu_IsLinked(menu)) {
        return TRUE;
    }
    if (!DuelMenu_HasExpectedPlayers(menu)) {
        return FALSE;
    }

    messages = &sDuelMessages;
    if (gGameState.duelSetup.fourPlayers) {
        slot = gGameState.duelSetup.playerSlot;
        // Compare the player index itself with the local slot's parity.
        parity = slot % 2;
        for (i = 0; i < 4; i++) {
            if (i == slot || !LinkDuel_ReceiveFromPlayer(i, DUEL_MENU_TAG, data, sizeof(data))) {
                continue;
            }
            switch (data[0]) {
            case MENU_COMMAND_0:
                if (parity == i) {
                    messages->flag158 = TRUE;
                    messages->value50 = data[1];
                } else {
                    messages->flag15C = TRUE;
                    messages->flag64 = TRUE;
                    messages->value54 = data[1];
                }
                break;
            case MENU_CHOICE:
                if (parity == i) {
                    messages->choice = data[1];
                } else {
                    messages->choice = data[1] ^ 1;
                }
                break;
            case MENU_CONFIRM:
                if (parity == i) {
                    messages->choice = data[1];
                } else {
                    messages->confirmed = TRUE;
                    messages->choice = data[1] ^ 1;
                }
                break;
            case MENU_COMMAND_6:
                if (data[3] == 1) {
                    messages->flags[i] = TRUE;
                }
                break;
            case MENU_READY:
                messages->readyCount++;
                if (messages->readyCount >= 3) {
                    messages->ready = TRUE;
                }
                break;
            }
        }
    } else {
        if (!LinkDuel_ReceiveAny(DUEL_MENU_TAG, data, sizeof(data))) {
            return TRUE;
        }
        menu->received = TRUE;
        if (gLinkRematchState >= LINK_REMATCH_PENDING) {
            value = data[2];
            if (value != gDuelSetup.values[DuelMenu_GetPlayerSlot(menu, 1)]) {
                gDuelSetup.values[DuelMenu_GetPlayerSlot(menu, 1)] = value;
                func_ov007_0215402c(menu, 1);
            }
        }
        switch (data[0]) {
        case MENU_REPLY:
            messages->hasReply = TRUE;
            messages->accepted = data[1];
            break;
        case MENU_COMMAND_0:
            messages->flag64 = TRUE;
            messages->value54 = data[1];
            break;
        case MENU_CHOICE:
            messages->choice = data[1] ^ 1;
            break;
        case MENU_CONFIRM:
            messages->confirmed = TRUE;
            messages->choice = data[1] ^ 1;
            break;
        case MENU_COMMAND_6:
            if (data[3] == 0x4C1) {
                messages->flags[1] = TRUE;
            }
            break;
        case MENU_READY:
            messages->ready = TRUE;
            break;
        }
    }
    return TRUE;
}

// BYYP sends eight bytes but only initializes the first three halfwords
// for commands 1 to 3. Do not rely on the final halfword being zero.
BOOL DuelMenu_SendChoice(DuelMenu *menu, s32 choice, BOOL confirm)
{
    if (gGameState.duelSetup.playerSlot > 1) {
        return TRUE;
    }
    if (!confirm) {
        if (DuelMenu_IsLinked(menu)) {
            u16 data[4];

            data[0] = MENU_CHOICE;
            data[1] = choice;
            data[2] = PROFILE_VALUES->value1;
            LinkDuel_Broadcast(DUEL_MENU_TAG, data, sizeof(data));
        }
    } else {
        if (DuelMenu_IsLinked(menu)) {
            u16 data[4];

            data[0] = MENU_CONFIRM;
            data[1] = choice;
            data[2] = PROFILE_VALUES->value1;
            LinkDuel_Broadcast(DUEL_MENU_TAG, data, sizeof(data));
        }
    }
    return TRUE;
}

BOOL DuelMenu_SendReady(DuelMenu *menu)
{
    u16 data[4];

    if (!DuelMenu_IsLinked(menu)) {
        return TRUE;
    }
    data[0] = MENU_READY;
    data[1] = 0;
    data[2] = PROFILE_VALUES->value1;
    return LinkDuel_Broadcast(DUEL_MENU_TAG, data, sizeof(data));
}

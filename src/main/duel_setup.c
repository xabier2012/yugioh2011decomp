// Duel setup, mode selection and return to the link menus.
#pragma thumb on

#include "card.h"
#include "duel_setup.h"
#include "duel_slot.h"
#include "functions.h"
#include "portrait.h"
#include "std.h"
#include "string.h"
#include "variables.h"

BOOL func_0200ff68(void);
BOOL func_02010170(void);
BOOL func_0201af64(void);
s32 func_ov006_02151fb8(void);
s32 func_ov006_02152150(void);
s32 func_ov006_021a369c(void);

void DuelSetup_Reset(void) {
    gDuelSetup.unk_0A8 = 0;
    gDuelSetup.unk_0B4 = 0;
    gDuelSetup.unk_0B8 = -1;
    gDuelSetup.playerSlot = 0;
    if (func_0201b36c(0x2733) == FALSE && func_0201b36c(0x2734) == FALSE &&
        func_0201b36c(0x2735) == FALSE) {
        gDuelSetup.unk_488 = 2;
    }
    gDuelSetup.slotOptions[0] = 0;
    gDuelSetup.slotOptions[1] = 1;
    gDuelSetup.unk_460 = 0;
    gDuelSetup.unk_78C = 0;
    gDuelSetup.unk_0BC = 0;
    gDuelSetup.unk_0C0 = 0;
    gDuelSetup.unk_454 = 0;
    gDuelSetup.unk_458 = 0;
    gDuelSetup.unk_084 = 0;
}

void DuelSetup_InitMode0(s32 arg0, s32 arg1) {
    DuelSetup_Reset();
    gDuelSetup.mode = 0;
    gDuelSetup.unk_088 = 0;
    gDuelSetup.unk_07C = arg0;
    gDuelSetup.unk_0AC = arg1;
}

void func_02018e90(s32 arg, s32 param) {
}

void func_02018e94(s32 arg, s32 param) {
}

void DuelSetup_InitMode7(s32 id) {
    DuelSetup_Reset();
    gDuelSetup.unk_08C = 0;
    DuelSetup_SetPlayer(0);
    DuelSetup_SetOpponentFromRow(1, id, DeckList_GetParticipantRow(id & 0x7FFFFFFF));
    gDuelSetup.mode = 7;
    gDuelSetup.unk_07C = 0;
    gDuelSetup.unk_0AC = 0;
    gDuelSetup.unk_088 = 8000;
}

void DuelSetup_InitMode8(void) {
    DuelSetup_Reset();
    DuelSetup_SetPlayer(0);
    DuelSetup_SetPlayer(1);
    gDuelSetup.unk_488 = 0;
    gDuelSetup.unk_0A8 = 0;
    gDuelSetup.mode = 8;
    gDuelSetup.unk_084 = 16;
}

void DuelSetup_InitMode10(void) {
    DuelSetup_Reset();
    DuelSetup_SetPlayer(0);
    DuelSetup_SetPlayer(1);
    gDuelSetup.unk_488 = 0;
    gDuelSetup.unk_0A8 = 0;
    gDuelSetup.mode = 10;
    gDuelSetup.unk_084 = 0;
}

void DuelSetup_InitMode11(void) {
    DuelSetup_Reset();
    DuelSetup_SetPlayer(0);
    DuelSetup_SetPlayer(1);
    gDuelSetup.unk_488 = 0;
    gDuelSetup.unk_0A8 = 0;
    gDuelSetup.mode = 11;
    gDuelSetup.unk_084 = 0;
}

void DuelSetup_InitMode12(void) {
    DuelSetup_Reset();
    DuelSetup_SetPlayer(0);
    DuelSetup_SetPlayer(1);
    gDuelSetup.unk_488 = 0;
    gDuelSetup.unk_0A8 = 0;
    gDuelSetup.mode = 12;
    gDuelSetup.unk_084 = 0;
}

void DuelSetup_InitStoryMode8(s32 arg, s32 param) {
    s32 row = gDuelSetup.unk_7AA ? 278 : 280;
    s32 id;
    s32 i;
    const char *name;

    DuelSetup_SetPlayer(0);
    // The upper range replaces the opponent's label and appearance but keeps the cards.
    if (arg >= 10) {
        id = DeckList_MapIndexToParticipant(row);
        gDuelSetup.deckParticipants[1] = id;
        DuelSetup_SetName(1, id);
        gDuelSetup.nameLanguages[1] = SAVE_PROFILE->language;
        gDuelSetup.appearances[1] = id | PORTRAIT_NPC_FLAG;
        gDuelSetup.unk_3A4[1] = 0;
        gDuelSetup.unk_39C[1] = 0;
        gDuelSetup.unk_42C[1] = 0;
        for (i = 0; i < PROFILE_SELECTOR_COUNT; i++) {
            gGameState.duelSetup.selectors[1][i] = 0xAF;
        }
        name = DeckList_GetName(row >= 2 ? row + 1 : row);
        if (strlen(name) > DUEL_NAME_LENGTH) {
            strncpy(gDuelSetup.deckNames[1], name, DUEL_NAME_LENGTH);
            gDuelSetup.deckNames[1][DUEL_NAME_LENGTH - 2] = '.';
            gDuelSetup.deckNames[1][DUEL_NAME_LENGTH - 1] = '.';
            gDuelSetup.deckNames[1][DUEL_NAME_LENGTH] = 0;
        } else {
            strcpy(gDuelSetup.deckNames[1], name);
        }
        gDuelSetup.deckNameLanguages[1] = SAVE_PROFILE->language;
        gDuelSetup.participantIds[1] = row;
    } else {
        if (func_0201b36c(0x275C)) {
            row = 281;
        } else if (func_0201b36c(0x275D)) {
            row = 280;
        }
        gDuelSetup.deckParticipants[1] = DeckList_MapIndexToParticipant(row);
        DuelSetup_SetOpponentFromRow(1, gDuelSetup.deckParticipants[1], row);
        data_020b910c.opponentId = gDuelSetup.deckParticipants[1];
        param = arg + 1;
    }
    DuelSetup_Reset();
    gDuelSetup.unk_488 = 0;
    gDuelSetup.mode = 8;
    gDuelSetup.unk_088 = arg;
    gDuelSetup.unk_07C = 1;
    gDuelSetup.unk_0AC = param;
}

void DuelSetup_ResetStory(void) {
    DuelSetup_Reset();
}

void DuelSetup_InitStoryMode9(s32 arg, s32 mode) {
    s32 id;

    DuelSetup_Reset();
    DuelSetup_SetPlayer(0);
    id = DeckList_MapIndexToParticipant(278);
    gDuelSetup.deckParticipants[1] = id;
    DuelSetup_SetOpponentFromRow(1, id, DeckList_GetParticipantRow(id & 0x7FFFFFFF));
    if (arg == 15 || arg == 26) {
        id = gDuelSetup.deckParticipants[2] = 202;
        DuelSetup_SetOpponentFromRow(2, id, DeckList_GetParticipantRow(id & 0x7FFFFFFF));
        id = DeckList_MapIndexToParticipant(279);
        gDuelSetup.deckParticipants[3] = id;
        DuelSetup_SetOpponentFromRow(3, id, DeckList_GetParticipantRow(id & 0x7FFFFFFF));
        gDuelSetup.unk_0BC = 1;
    }
    gDuelSetup.unk_488 = 0;
    gDuelSetup.mode = 9;
    gDuelSetup.unk_088 = arg;
    gDuelSetup.unk_07C = 1;
    gDuelSetup.deckNameLanguages[0] = gDuelSetup.deckNameLanguages[1] = SAVE_PROFILE->language;
    STD_CopyString(gDuelSetup.deckNames[0], GameText_Get(0x9C6));
    STD_CopyString(gDuelSetup.deckNames[1], GameText_Get(0x9C6));
    gDuelSetup.teamNameLanguages[0] = gDuelSetup.teamNameLanguages[1] = SAVE_PROFILE->language;
    STD_CopyString(gDuelSetup.teamNames[0], GameText_Get(0x9C6));
    STD_CopyString(gDuelSetup.teamNames[1], GameText_Get(0x9C6));
}

void DuelSetup_InitMode0Slots(BOOL option) {
    DuelSetup_Reset();
    gDuelSetup.slotOptions[0] = 1;
    gDuelSetup.mode = 0;
    gDuelSetup.unk_07C = 0;
    if (option) {
        gDuelSetup.unk_454 = 1;
    }
}

void DuelSetup_InitLinkPair(s32 slot, s32 mode, s32 selector, s32 param) {
    DuelSetup_Reset();
    gDuelSetup.playerSlot = slot;
    gDuelSetup.slotOptions[slot] = 0;
    gDuelSetup.slotOptions[1 - slot] = 2;
    gDuelSetup.mode = mode;
    gDuelSetup.unk_084 = 0;
    gDuelSetup.unk_07C = selector;
    gDuelSetup.unk_0B4 = 1;
    // Modes 1 and 4 take precedence over the link mode's shorter timer.
    if (mode == 1 || mode == 4) {
        gDuelSetup.unk_0B8 = 144000;
    } else if (Link_GetMode() == 3) {
        gDuelSetup.unk_0B8 = 54000;
    }
    gDuelSetup.unk_460 = param;
}

void DuelSetup_InitLinkFour(s32 slot, s32 mode, s32 selector, s32 param) {
    DuelSetup_Reset();
    gDuelSetup.unk_0BC = 1;
    gDuelSetup.playerSlot = slot;
    gDuelSetup.slotOptions[0] = 2;
    gDuelSetup.slotOptions[1] = 2;
    gDuelSetup.slotOptions[2] = 2;
    gDuelSetup.slotOptions[3] = 2;
    gDuelSetup.slotOptions[slot] = 0;
    gDuelSetup.mode = mode;
    gDuelSetup.unk_084 = 0;
    gDuelSetup.unk_07C = selector;
    gDuelSetup.unk_0B4 = 1;
    gDuelSetup.unk_460 = param;
}

void DuelSetup_RequestLinkReturn(void) {
    switch (Link_GetMode()) {
    case 1:
        Overlay_RequestTransition(6, 1, func_ov006_02151fb8);
        break;
    case 2:
        Overlay_RequestTransition(6, 1, func_ov006_021a369c);
        break;
    case 3:
        Overlay_RequestTransition(6, 1, func_ov006_02152150);
        break;
    }
}

BOOL DuelSetup_ShouldLeaveLinkDuel(void) {
    if (!func_0200ff68()) {
        return TRUE;
    }
    if (func_02010170()) {
        return TRUE;
    }
    if (!func_0201af64()) {
        return TRUE;
    }
    return FALSE;
}

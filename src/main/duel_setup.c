// Duel setup, mode selection and return to the link menus.
#pragma thumb on

#include "card.h"
#include "duel_setup.h"
#include "duel_slot.h"
#include "functions.h"
#include "game_startup.h"
#include "link_duel.h"
#include "overlay_session.h"
#include "portrait.h"
#include "std.h"
#include "string.h"
#include "variables.h"

typedef struct {
    /* 0x00 */ u8 unk_00[0x44];
    /* 0x44 */ u32 flags;
} DuelOptions;

extern s32 data_020b4c1c;
extern u8 data_020b6d90[];
extern s32 data_020b990c;
extern s32 data_02122994;
extern const s32 data_020a9f0c[4];    // Opponent rows for selector 5.
extern const s32 data_020a9f3c[2][3]; // Opponent rows for selector 4, selected by story flags.

s32 func_ov003_0214651c(void);
s32 func_ov003_02148628(void);
s32 func_ov007_0214cf58(void);
s32 func_ov008_0214d860(void);
s32 func_ov040_0214dc9c(void);
s32 ReplayList_Update(void);
BOOL func_0200ff68(void);
BOOL func_02010170(void);
s32 func_ov006_02151fb8(void);
s32 func_ov006_02152150(void);
s32 func_ov006_021a369c(void);

void DuelSetup_Reset(void) {
    gDuelSetup.duelStage = 0;
    gDuelSetup.unk_0B4 = 0;
    gDuelSetup.unk_0B8 = -1;
    gDuelSetup.playerSlot = 0;
    if (Save_GetVariable(0x2733) == FALSE && Save_GetVariable(0x2734) == FALSE &&
        Save_GetVariable(0x2735) == FALSE) {
        gDuelSetup.firstTurn = 2;
    }
    gDuelSetup.slotOptions[0] = 0;
    gDuelSetup.slotOptions[1] = 1;
    gDuelSetup.shuffleSeed = 0;
    gDuelSetup.unk_78C = 0;
    gDuelSetup.fourPlayers = 0;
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
    gDuelSetup.roundIndex = 0;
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
    gDuelSetup.firstTurn = 0;
    gDuelSetup.duelStage = 0;
    gDuelSetup.mode = 8;
    gDuelSetup.unk_084 = 16;
}

void DuelSetup_InitMode10(void) {
    DuelSetup_Reset();
    DuelSetup_SetPlayer(0);
    DuelSetup_SetPlayer(1);
    gDuelSetup.firstTurn = 0;
    gDuelSetup.duelStage = 0;
    gDuelSetup.mode = 10;
    gDuelSetup.unk_084 = 0;
}

void DuelSetup_InitMode11(void) {
    DuelSetup_Reset();
    DuelSetup_SetPlayer(0);
    DuelSetup_SetPlayer(1);
    gDuelSetup.firstTurn = 0;
    gDuelSetup.duelStage = 0;
    gDuelSetup.mode = 11;
    gDuelSetup.unk_084 = 0;
}

void DuelSetup_InitMode12(void) {
    DuelSetup_Reset();
    DuelSetup_SetPlayer(0);
    DuelSetup_SetPlayer(1);
    gDuelSetup.firstTurn = 0;
    gDuelSetup.duelStage = 0;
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
        gDuelSetup.thirdPartColors[1] = 0;
        gDuelSetup.facePartColors[1] = 0;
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
        if (Save_GetVariable(0x275C)) {
            row = 281;
        } else if (Save_GetVariable(0x275D)) {
            row = 280;
        }
        gDuelSetup.deckParticipants[1] = DeckList_MapIndexToParticipant(row);
        DuelSetup_SetOpponentFromRow(1, gDuelSetup.deckParticipants[1], row);
        data_020b910c.opponentId = gDuelSetup.deckParticipants[1];
        param = arg + 1;
    }
    DuelSetup_Reset();
    gDuelSetup.firstTurn = 0;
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
        gDuelSetup.fourPlayers = 1;
    }
    gDuelSetup.firstTurn = 0;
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
    gDuelSetup.shuffleSeed = param;
}

void DuelSetup_InitLinkFour(s32 slot, s32 mode, s32 selector, s32 param) {
    DuelSetup_Reset();
    gDuelSetup.fourPlayers = 1;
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
    gDuelSetup.shuffleSeed = param;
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
    if (!LinkDuel_HasExpectedPlayers()) {
        return TRUE;
    }
    return FALSE;
}

s32 DuelSetup_Update(void) {
    if (gDuelSetup.mode != 12 && gDuelSetup.mode != 8 && Link_GetMode() &&
        DuelSetup_ShouldLeaveLinkDuel()) {
        if (!data_020b988c.cursor || gDuelSetup.unk_084 != 18 || !*data_020b988c.record) {
            gDuelSetup.duelStage = 0;
            DuelSetup_RequestLinkReturn();
            return 0;
        }
    }
    if (data_020b4c1c == 2) {
        data_020b4c1c = 0;
        gDuelSetup.duelStage = 0;
        Overlay_RequestTransition(6, 1, func_ov006_021a369c);
        return 0;
    }
    data_020b4c1c = 0;

    switch (gDuelSetup.duelStage) {
    case 0:
        // Initialize the round counters once, then enter the first duel.
        if (!Link_GetMode() && gDuelSetup.mode != 8 && gDuelSetup.mode != 9 &&
            gDuelSetup.mode != 10 && gDuelSetup.mode != 11 && gDuelSetup.mode != 12 &&
            !gDuelSetup.shuffleSeed) {
            gDuelSetup.shuffleSeed = (u16)gGameState.unk_38;
        }
        gDuelSetup.roundIndex = 0;
        gDuelSetup.opponentScore = 0;
        gDuelSetup.playerScore = 0;
        gDuelSetup.unk_0A0 = 0;
        gDuelSetup.unk_09C = 0;
        gDuelSetup.unk_098 = 0;
        gDuelSetup.seriesResult = 0;
        gDuelSetup.duelStage++;
        // fall through
    case 1:
        gDuelSetup.duelStage++;
        if (gDuelSetup.firstTurn >= 2 && gDuelSetup.mode != 13 &&
            (gDuelSetup.unk_7AA || gDuelSetup.unk_458 != 3)) {
            Overlay_RequestTransition(7, 5, func_ov007_0214cf58);
            return 0;
        }
        // fall through
    case 2:
        data_020b988c.unk_10 = gSaveProfile[0xD8] ? 2 : 0;
        if (Link_GetMode() || (u32)gDuelSetup.mode - 10 <= 2) {
            Overlay_RequestTransition(2, OVERLAY_NO_SECOND, func_ov003_0214651c);
        } else {
            Overlay_RequestTransition(2, OVERLAY_DUEL_SECOND, func_ov003_0214651c);
        }
        gDuelSetup.duelStage++;
        return 0;
    case 3:
        // Finish the action log before handling the return from overlay 3.
        if (data_020b988c.cursor && gDuelSetup.unk_084 != 17 && gDuelSetup.unk_084 != 19) {
            if (gDuelSetup.unk_084 == 0) {
                if (data_020b988c.cursor < (u8 *)data_020b988c.record + 0xEFC) {
                    *data_020b988c.record = data_020b988c.cursor - (u8 *)data_020b988c.record;
                } else {
                    *data_020b988c.record = 0;
                }
                if (Link_GetMode() || gDuelSetup.unk_0B4) {
                    if (gDuelSetup.mode != 1 && gDuelSetup.mode != 4 && gDuelSetup.mode != 2) {
                        data_020b988c.timer = 3600;
                    } else {
                        data_020b988c.timer = 10800;
                    }
                    data_020b988c.unk_6C |= 1 << 16;
                } else {
                    data_020b988c.timer = 0;
                    data_020b988c.unk_6C &= ~(1 << 16);
                }
            }
            if (gDuelSetup.unk_084 == 0 ||
                (gDuelSetup.unk_084 == 18 && *data_020b988c.record)) {
                gDuelSetup.unk_084 = 18;
                Overlay_SetCallback(func_ov003_02148628);
                return 0;
            }
            if (gDuelSetup.unk_084 == 18) {
                gDuelSetup.unk_084 = 0;
            }
        } else if (gDuelSetup.unk_084 == 17 || gDuelSetup.unk_084 == 19) {
            gDuelSetup.unk_084 = 0;
            data_020b990c = 1;
            Overlay_RequestTransition(7, 46, ReplayList_Update);
            return 0;
        }

        if (gDuelSetup.mode == 10 || gDuelSetup.mode == 11) {
            if (gDuelSetup.unk_084 == 4 || gDuelSetup.unk_084 == 9) {
                DuelSetup_InitMode11();
                gDuelSetup.mode = 11;
                gDuelSetup.unk_084 = 0;
                gDuelSetup.duelStage = 0;
                Overlay_SetCallback(DuelSetup_Update);
                return 0;
            }
            if (gDuelSetup.unk_084 == 11) {
                DuelSetup_InitMode10();
                gDuelSetup.mode = 10;
                gDuelSetup.unk_084 = 1;
                gDuelSetup.duelStage = 0;
                Overlay_SetCallback(DuelSetup_Update);
                return 0;
            }
            if (gDuelSetup.unk_084 == 6 || gDuelSetup.unk_084 == 12 ||
                gDuelSetup.unk_084 == 7 || gDuelSetup.unk_084 == 13) {
                gDuelSetup.duelStage = 0;
                if (gDuelSetup.unk_084 == 13) {
                    DuelOptions *options = (DuelOptions *)data_020b6d90;
                    options->flags |= 1 << 24;
                }
                Overlay_RequestTransition(7, 40, func_ov040_0214dc9c);
                return 0;
            }
        } else if (gDuelSetup.unk_084 == 15) {
            gDuelSetup.unk_084 = 0;
            if (Link_GetMode()) {
                DuelSetup_RequestLinkReturn();
                return 0;
            }
            Overlay_RequestTransition(7, 40, func_ov040_0214dc9c);
            return 0;
        }

        if (!gDuelSetup.seriesResult) {
            gLinkRematchState = LINK_REMATCH_NONE;
        }
        if (gLinkRematchState == LINK_REMATCH_ARMED && data_020b988c.unk_11 == 2) {
            gDuelSetup.duelStage = 10;
            gLinkRematchState++; // LINK_REMATCH_PENDING
            return 0;
        }

        // Select the next opponent in a series, or return to the story.
        if (gDuelSetup.mode == 7 ||
            (!gDuelSetup.unk_7AA && (gDuelSetup.unk_458 == 4 || gDuelSetup.unk_458 == 5))) {
            if (!gDuelSetup.seriesResult) {
                gDuelSetup.roundIndex++;
                gDuelSetup.duelStage = 1;
                gDuelSetup.firstTurn = 2;
                if (gDuelSetup.unk_7AA) {
                    u16 id = (u16)gDuelSetup.appearances[1];
                    DuelSetup_SetOpponentFromRow(1, id, DeckList_GetParticipantRow(id & 0x7FFFFFFF));
                } else if (gDuelSetup.roundIndex < 4 && gDuelSetup.unk_458 == 5) {
                    gDuelSetup.participantIds[1] = data_020a9f0c[gDuelSetup.roundIndex];
                    gDuelSetup.deckParticipants[1] = DeckList_MapIndexToParticipant(gDuelSetup.participantIds[1]);
                    DuelSetup_SetOpponentFromRow(1, gDuelSetup.deckParticipants[1], gDuelSetup.participantIds[1]);
                } else if (gDuelSetup.roundIndex < 3 && gDuelSetup.unk_458 == 4) {
                    s32 group = 0;
                    if (!Save_GetVariable(0x29D0) && Save_GetVariable(0x29D4)) {
                        group = 1;
                    }
                    gDuelSetup.participantIds[1] = data_020a9f3c[group][gDuelSetup.roundIndex];
                    gDuelSetup.deckParticipants[1] = DeckList_MapIndexToParticipant(gDuelSetup.participantIds[1]);
                    DuelSetup_SetOpponentFromRow(1, gDuelSetup.deckParticipants[1], gDuelSetup.participantIds[1]);
                } else {
                    Game_RequestPostDuelTransition();
                    return 0;
                }
                return 0;
            }
            if (gDuelSetup.unk_7AA) {
                return 1;
            }
            Game_RequestPostDuelTransition();
            return 0;
        }

        if ((u32)gDuelSetup.mode >= 5 && (u32)gDuelSetup.mode < 10) {
            if (data_020b910c.alternateOverlay18) {
                Game_RequestPostDuelTransition();
                return 0;
            }
            if (gDuelSetup.mode == 8) {
                if (Link_GetMode()) {
                    DuelSetup_RequestLinkReturn();
                } else if (gDuelSetup.unk_7AA) {
                    Overlay_RequestTransition(7, 40, func_ov040_0214dc9c);
                }
                return 0;
            }
            return 1;
        }
        if (gDuelSetup.seriesResult) {
            gDuelSetup.duelStage = 0;
            if (Link_GetMode()) {
                DuelSetup_RequestLinkReturn();
                return 0;
            }
            if (data_020b910c.alternateOverlay18) {
                Game_RequestPostDuelTransition();
                return 0;
            }
            if (data_020b910c.requestOverlay42) {
                if (gDuelSetup.seriesResult == 1) {
                    Overlay_RequestTransition(7, 42, func_ov042_0215cfbc);
                } else {
                    data_020b910c.requestOverlay42 = 0;
                    return 1;
                }
                return 0;
            }
            return 1;
        }
        gDuelSetup.roundIndex++;
        if ((gDuelSetup.roundIndex >= 3 && gDuelSetup.unk_7AA) ||
            (gDuelSetup.unk_0B8 <= 0 && gDuelSetup.unk_0B4)) {
            gDuelSetup.mode = 2;
        } else if (gDuelSetup.roundIndex >= 3 && !gDuelSetup.unk_7AA && gDuelSetup.mode != 7) {
            gDuelSetup.mode = 2;
        }
        gDuelSetup.duelStage++;
        return 0;
    case 4:
        // Overlay 8 returns here at stage 5 before the next round.
        data_02122994 = 0;
        Overlay_RequestTransition(7, 8, func_ov008_0214d860);
        gDuelSetup.duelStage++;
        return 0;
    case 5:
        gDuelSetup.duelStage = 1;
        if (Link_GetMode()) {
            if (Link_GetMode() == 2 && gDuelSetup.unk_0B0) {
                OverlaySession_SetField00(2);
                Overlay_RequestTransition(6, 1, func_ov006_021a369c);
                return 0;
            }
            DuelSetup_RequestLinkReturn();
        }
        return 0;
    case 10:
        Overlay_RequestTransition(7, 5, func_ov007_0214cf58);
        gDuelSetup.duelStage = 2;
        data_02122994 = 0;
        return 0;
    }
    return 1;
}

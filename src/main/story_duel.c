// Story duel setup and post-duel mode selection.
#pragma thumb on

#include "story_duel.h"
#include "bytes.h"
#include "duel_records.h"
#include "duel_setup.h"
#include "duel_slot.h"
#include "duelist.h"
#include "functions.h"
#include "save.h"
#include "save_stats.h"
#include "std.h"
#include "string.h"
#include "variables.h"

// Lend the player the opponent's deck for Narumi's shop encounter only.
#define STORY_MIRROR_NARUMI 0

// Partial view of the story save. The two deck indices are little-endian.
typedef struct {
    /* 0x00 */ u8 unk_00[0x36];
    /* 0x36 */ u8 deck36[2];
    /* 0x38 */ u8 unk_38[0x54 - 0x38];
    /* 0x54 */ u8 deck54[2];
} StoryDecks;

extern CardFiles data_020b992c;
extern const char data_020a9e8c[];

void func_02051aac(void);

void Story_PrepareDuel(const u8 *record, const char *name) {
    s32 i, count;
    DuelOptionBits *options;
    const u8 *decks;
    const u8 *deck36;
    const u8 *deck54;
    const StoryDecks *story;

    func_02051aac();
    strcpy((char *)gStorySave + 4, name);
    data_020b910c.alternateOverlay18 = 1;
    data_020b910c.postDuelMode = 0;
    gDuelSetup.unk_7AA = 0;
    gDuelSetup.duelStage = 0;
    Card_InitFiles(&data_020b992c);
    Card_LoadAll(SAVE_PROFILE->language);
    GameText_Load(SAVE_PROFILE->language);
    DuelSetup_ResetStory();
    gDuelSetup.firstTurn = Bytes_ReadLE16(record + 0x12);
    gDuelSetup.unk_0B4 = Bytes_ReadLE16(record + 0x14);
    gDuelSetup.shuffleSeed = Bytes_ReadLE16(record + 0x16);
    gDuelSetup.mode = Bytes_ReadLE16(record + 0x18);
    gDuelSetup.unk_088 = Bytes_ReadLE16(record + 0x1C);

    options = &gDuelSetup.storyOptions;
    options->option1 = Bytes_ReadLE16(record + 0x1E);
    options->option2 = Bytes_ReadLE16(record + 0x20);
    options->option3 = Bytes_ReadLE16(record + 0x22);
    options->option4 = Bytes_ReadLE16(record + 0x24);

    gDuelSetup.unk_458 = Bytes_ReadLE16(record + 0x26);
    gDuelSetup.unk_45C = Bytes_ReadLE16(record + 0x28);
    gDuelSetup.fourPlayers = Bytes_ReadLE16(record + 0x2A);
    gDuelSetup.unk_0CC = Bytes_ReadLE16(record + 0x2C);
    gDuelSetup.unk_07C = Bytes_ReadLE16(record + 0x1A);
    data_020b910c.unk_40 = Bytes_ReadLE16(record + 0x00);
    data_020b910c.requestOverlay42 = Bytes_ReadLE16(record + 0x2E);
    data_020b910c.unk_48 = Bytes_ReadLE16(record + 0x30);
    for (i = 0; i < 2; i++) {
        gGameState.storyParamsA[i] = Bytes_ReadLE16(&record[0x32] + i * 2);
    }
    for (i = 0; i < 3; i++) {
        gGameState.storyParamsB[i] = Bytes_ReadLE16(&record[0x36] + i * 2);
    }

    gDuelSetup.unk_0C0 = 0;
    // The script supplies four deck indices. Some slots instead use the story save.
    decks = record + 2;
    story = (const StoryDecks *)gStorySave;
    deck36 = story->deck36;
    deck54 = story->deck54;
    for (i = 0; i < 4; i++) {
        s32 slot;

        if (i == 2 && gDuelSetup.unk_458 != 7) {
            slot = i;
            if (gDuelSetup.mode == 3) {
                gGameState.duelSetup.participantIds[i] = Bytes_ReadLE16(deck54);
            } else {
                gGameState.duelSetup.participantIds[i] = Bytes_ReadLE16(deck36);
            }
        } else if (i == 3 && (gDuelSetup.unk_458 == 6 || gDuelSetup.unk_458 == 2)) {
            slot = i;
            if (gDuelSetup.mode == 3) {
                gGameState.duelSetup.participantIds[i] = Bytes_ReadLE16(deck54);
            } else {
                gGameState.duelSetup.participantIds[i] = Bytes_ReadLE16(deck36);
            }
        } else {
            slot = i;
            gGameState.duelSetup.participantIds[i] = Bytes_ReadLE16(decks + i * 2);
        }
        gGameState.duelSetup.slotOptions[slot] = Bytes_ReadLE16(&record[0x0A] + i * 2);
        if (gGameState.duelSetup.slotOptions[slot] == 0 && i < 2) {
            gDuelSetup.playerSlot = i;
        }
    }

    // The second test of 0x29D0 is present in the original.
    if (Save_GetVariable(0x29D0) || Save_GetVariable(0x29D4)) {
        gDuelSetup.unk_458 = 4;
    } else if (Save_GetVariable(0x29D0)) {
        gDuelSetup.unk_458 = 5;
    }

    switch (gDuelSetup.unk_458) {
    case 2:
    case 6:
        gDuelSetup.participantIds[3] = gDuelSetup.participantIds[1];
        gDuelSetup.fourPlayers = 1;
        break;
    case 7:
        gDuelSetup.participantIds[3] = gDuelSetup.participantIds[1];
        gDuelSetup.fourPlayers = 1;
        break;
    case 0:
    case 1:
    case 3:
    case 4:
    case 5:
    case 8:
    case 9:
    case 10:
    case 11:
    case 12:
        break;
    }

    if (gDuelSetup.unk_458 == 3) {
        s32 deck = gDuelSetup.participantIds[1];
        s32 option = 0;

        Save_SetProfileMode(1);
        DuelSetup_SetPlayer(0);
        DuelSetup_SetOpponent(1, DeckList_GetParticipantId(gDuelSetup.participantIds[1]));
        if (Save_GetVariable(0x278B)) {
            switch (deck) {
            case 88:
                option = 0;
                break;
            case 90:
                option = 1;
                break;
            }
        } else if (Save_GetVariable(0x278C)) {
            switch (deck) {
            case 91:
                option = 0;
                break;
            case 92:
                option = 1;
                break;
            }
        } else if (Save_GetVariable(0x278D)) {
            switch (deck) {
            case 80:
                option = 0;
                break;
            case 79:
                option = 1;
                break;
            }
        } else if (Save_GetVariable(0x278E)) {
            switch (deck) {
            case 95:
                option = 0;
                break;
            case 94:
            case 96:
                option = 1;
                break;
            }
        } else if (Save_GetVariable(0x278F)) {
            switch (deck) {
            case 75:
                option = 0;
                break;
            case 76:
            case 77:
                option = 1;
                break;
            }
        }
        gDuelSetup.firstTurn = option;
    } else if (gDuelSetup.unk_458 == 5) {
        Save_SetProfileMode(0);
        gDuelSetup.roundIndex = 0;
        DuelSetup_SetPlayer(0);
        DuelSetup_SetOpponent(1, DeckList_GetParticipantId(gDuelSetup.participantIds[1]));
        gDuelSetup.unk_0AC = 0;
        gDuelSetup.unk_088 = 8000;
    } else if (gDuelSetup.unk_458 == 4) {
        Save_SetProfileMode(1);
        gDuelSetup.roundIndex = 0;
        DuelSetup_SetPlayer(0);
        DuelSetup_SetOpponent(1, DeckList_GetParticipantId(gDuelSetup.participantIds[1]));
        gDuelSetup.unk_0AC = 0;
        gDuelSetup.unk_088 = 8000;
    } else if (gDuelSetup.mode == 8 || Save_GetVariable(0x275C) || Save_GetVariable(0x275D)) {
        DuelSetup_InitStoryMode8(gDuelSetup.unk_088, 0);
        gDuelSetup.unk_0CC = 5;
        gDuelSetup.unk_07C = Bytes_ReadLE16(record + 0x1A);
    } else if (gDuelSetup.mode == 9) {
        DuelSetup_InitStoryMode9(gDuelSetup.unk_088, gDuelSetup.mode);
        gDuelSetup.unk_0CC = 5;
    } else if (gDuelSetup.mode == 5) {
        func_02018e90(gDuelSetup.unk_088, 0);
    } else if (gDuelSetup.mode == 6) {
        func_02018e94(gDuelSetup.unk_088, 0);
    } else if (gDuelSetup.mode == 7) {
        s32 selector = gDuelSetup.unk_07C;

        DuelSetup_InitMode7(DeckList_GetParticipantId(gDuelSetup.participantIds[1]));
        gDuelSetup.unk_07C = selector;
        if (selector == 4 || selector == 5) {
            Save_SetProfileMode(1);
        } else {
            Save_SetProfileMode(0);
        }
    } else {
        s32 j;

        count = gDuelSetup.fourPlayers ? 4 : 2;
        if (gDuelSetup.mode == 1) {
            gDuelSetup.unk_0B8 = 144000;
        }
        for (j = 0; j < count; j++) {
            s32 deck = gGameState.duelSetup.participantIds[j];

            if (deck <= 1) {
                gGameState.duelSetup.deckParticipants[j] = 0;
            } else if (deck < DeckList_GetCount()) {
                gGameState.duelSetup.deckParticipants[j] = DeckList_GetParticipantId(deck);
            }
            if (gDuelSetup.unk_07C == 4 || gDuelSetup.unk_07C == 5) {
                Save_SetProfileMode(1);
            } else {
                Save_SetProfileMode(0);
            }
            deck = gGameState.duelSetup.participantIds[j];
            if (deck >= 0) {
                if (deck <= 1) {
                    DuelSetup_SetPlayer(j);
                } else if (deck < DeckList_GetCount()) {
                    if (deck <= 21) {
                        DuelSetup_SetOpponentFromRow(j, gGameState.duelSetup.deckParticipants[j], deck);
                    } else {
                        DuelSetup_SetOpponent(j, gGameState.duelSetup.deckParticipants[j]);
                    }
                }
            }
            if (gDuelSetup.fourPlayers) {
                s32 pair = DuelRecords_FindPairByDeck(
                    ((u32)gDuelSetup.participantIds[1] << 16) | gDuelSetup.participantIds[3]);
                strcpy(gDuelSetup.teamNames[0], (char *)gSaveProfile + 0x2448);
                gDuelSetup.teamNameLanguages[0] = (SAVE_PROFILE->unk_243C << 2) >> 29;
                if (pair != -1) {
                    STD_CopyString(gDuelSetup.teamNames[1], Duelist_GetTeamName(pair));
                } else {
                    STD_CopyString(gDuelSetup.teamNames[1], data_020a9e8c);
                }
                gDuelSetup.teamNameLanguages[1] = SAVE_PROFILE->language;
            }
        }
#if STORY_MIRROR_NARUMI
        // Match the shop record and both rows after the normal setup has loaded them.
        // Keep the player's identity, profile mode and saved decks.
        if (data_020b910c.unk_40 == 35 && gDuelSetup.mode == 0 && count == 2 && gDuelSetup.playerSlot == 0 &&
            gDuelSetup.participantIds[0] == 0 && gDuelSetup.participantIds[1] == 22) {
            gDuelSetup.decks[0] = gDuelSetup.decks[1];
            gDuelSetup.markerCids[0] = gDuelSetup.markerCids[1];
            gDuelSetup.deckNameLanguages[0] = gDuelSetup.deckNameLanguages[1];
            memcpy(gDuelSetup.deckNames[0], gDuelSetup.deckNames[1], sizeof(gDuelSetup.deckNames[0]));
        }
#endif
    }

    GameText_Free();
    Card_FreeAll();
}

// mwcc emits a call for an inline helper. Each original entry contains its own stores.
#define SET_POST_DUEL_MODE(name, mode)                  \
    do {                                                \
        if (name != NULL) {                             \
            strcpy((char *)gStorySave + 4, name);       \
        }                                               \
        data_020b910c.alternateOverlay18 = 1;           \
        data_020b910c.postDuelMode = (mode);            \
    } while (0)

void Story_SetPostDuelMode1(const u8 *record, const char *name) {
    SET_POST_DUEL_MODE(name, 1);
}

void Story_SetPostDuelMode2(const u8 *record, const char *name) {
    SET_POST_DUEL_MODE(name, 2);
}

void Story_SetPostDuelMode3(const u8 *record, const char *name) {
    SET_POST_DUEL_MODE(name, 3);
}

void Story_SetPostDuelMode4(const u8 *record, const char *name) {
    SET_POST_DUEL_MODE(name, 4);
}

void Story_SetPostDuelMode5(const u8 *record, const char *name) {
    SET_POST_DUEL_MODE(name, 5);
    // The final flag is queried even though both outcomes select 8.
    gDuelSetup.duelStage = 0;
    if (Save_GetVariable(0x2733)) {
        gDuelSetup.unk_0CC = 5;
    } else if (Save_GetVariable(0x2734)) {
        gDuelSetup.unk_0CC = 5;
    } else if (Save_GetVariable(0x2735)) {
        gDuelSetup.unk_0CC = 8;
    } else {
        Save_GetVariable(0x2736);
        gDuelSetup.unk_0CC = 8;
    }
}

void Story_SetPostDuelMode6(const u8 *record, const char *name) {
    SET_POST_DUEL_MODE(name, 6);
}

void Story_SetPostDuelMode7(const u8 *record, const char *name) {
    SET_POST_DUEL_MODE(name, 7);
}

void Story_SetPostDuelMode8(const u8 *record, const char *name) {
    SET_POST_DUEL_MODE(name, 8);
}

void Story_SetPostDuelMode9(const u8 *record, const char *name) {
    SET_POST_DUEL_MODE(name, 9);
}

void Story_SetPostDuelMode10(const u8 *record, const char *name) {
    SET_POST_DUEL_MODE(name, 10);
}

void Story_SetPostDuelMode11(const u8 *record, const char *name) {
    SET_POST_DUEL_MODE(name, 11);
}

void Story_SetPostDuelMode12(const u8 *record, const char *name) {
    SET_POST_DUEL_MODE(name, 12);
}

void Story_SetPostDuelMode13(const u8 *record, const char *name) {
    SET_POST_DUEL_MODE(name, 13);
}

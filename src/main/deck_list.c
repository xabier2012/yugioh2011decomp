// Deck lists: counts, name tables and the path of a deck file (Deck/<name>.ydc).
#pragma thumb on

#include "card.h"
#include "deck.h"
#include "functions.h"
#include "os.h"
#include "rom_file.h"
#include "save_stats.h"
#include "string.h"

extern const char *data_020a9f7c[];
extern const char *data_020a9fdc[];
extern const char *data_020aa018[];
extern const char *data_020aa584[];
extern const s32 data_0209b724[];
extern const u8 data_0209b6a0[];
extern const u16 data_020aa5d8[];
extern const char data_020aab84[]; // "Deck/%s.ydc"
extern const char data_020aab90[]; // "/Bin/DECK_FileIdx.bin"
extern const char data_020aaba8[]; // "/Bin/DECK_FileName.bin"
extern const char data_020aabc0[]; // "Deck/RPG001_0_Syoki.ydc"

s32 func_020180d0(void) {
    return 21;
}

s32 func_020180d4(void) {
    return 15;
}

s32 func_020180d8(void) {
    return 15;
}

const char *func_020180dc(s32 index) {
    return data_020aa584[index];
}

const char *func_020180e8(s32 index) {
    return data_020a9fdc[index];
}

const char *func_020180f4(s32 index) {
    return data_020aa018[index];
}

s32 DeckList_GetCount(void) {
    return 301;
}

const char *DeckList_GetFilePath(s32 index) {
    static char path[32];
    u16 *offsets;
    char *names;
    u16 offset;

    if (index >= 286) {
        OS_SPrintf(path, data_020aab84, data_020a9fdc[index - 286]);
    } else {
        path[0] = 0;
        offsets = File_Load(data_020aab90, 4, 0);
        offset = offsets[index];
        File_Free(offsets);
        names = File_Load(data_020aaba8, 4, 0);
        OS_SPrintf(path, data_020aab84, names + offset);
        File_Free(names);
    }
    if (path[0] != 0 && RomFile_Exists(path)) {
        return path;
    }
    return data_020aabc0;
}

s32 DeckList_GetParticipantId(s32 deckIndex) {
    return DeckList_MapIndexToParticipant(deckIndex);
}

const char *DeckList_GetName(s32 index) {
    if (index <= 1) {
        return Save_GetModeDeck()->name;
    }
    if (index >= 286) {
        return GameText_Get(data_0209b724[index - 286]);
    }
    if (index >= 286 - 7 && index <= 286 - 4) {
        return GameText_Get(0x9C6);
    }
    return GameText_Get(data_020aa5d8[index - 1]);
}

s32 func_020181f4(void) {
    return 10;
}

char *func_020181f8(s32 index) {
    static char name[64];

    strcpy(name, data_020a9f7c[index]);
    return name;
}

const char *func_02018218(s32 index) {
    return GameText_Get(data_0209b6a0[index] + 0x7E4);
}

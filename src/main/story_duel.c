// Script handlers following the duel setup for command 0xA81.
#pragma thumb on

#include "story_duel.h"
#include "functions.h"
#include "save.h"
#include "string.h"
#include "variables.h"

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
    gDuelSetup.unk_0A8 = 0;
    if (func_0201b36c(0x2733)) {
        gDuelSetup.unk_0CC = 5;
    } else if (func_0201b36c(0x2734)) {
        gDuelSetup.unk_0CC = 5;
    } else if (func_0201b36c(0x2735)) {
        gDuelSetup.unk_0CC = 8;
    } else {
        func_0201b36c(0x2736);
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

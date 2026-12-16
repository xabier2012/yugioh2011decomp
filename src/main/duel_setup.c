// Mode setters. DuelSetup_Reset resets the shared state (gDuelSetup, include/variables.h); the
// others call it and then pick a mode.
#pragma thumb on

#include "duel_setup.h"
#include "duel_slot.h"
#include "functions.h"
#include "variables.h"

void DuelSetup_Reset(void) {
    gDuelSetup.unk_0A8 = 0;
    gDuelSetup.unk_0B4 = 0;
    gDuelSetup.unk_0B8 = -1;
    gDuelSetup.unk_464 = 0;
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

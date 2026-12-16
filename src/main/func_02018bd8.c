#pragma thumb on

#include "duel_setup.h"
#include "functions.h"

void func_02018bd8(s32 arg0, s32 arg1) {
    func_020189b8(arg0, arg1, DeckList_GetParticipantRow(arg1 & 0x7FFFFFFF));
}

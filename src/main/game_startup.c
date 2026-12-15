// Interrupt and heap callbacks installed at startup, and post-duel record checks.
#pragma thumb on

#include "game_startup.h"

#include "functions.h"
#include "gx.h"
#include "os.h"
#include "overlay.h"
#include "registers.h"
#include "save.h"
#include "save_events.h"
#include "variables.h"

s32 func_ov031_0215f568(void);
s32 func_ov042_0215cfbc(void);

void Game_EnableInterrupts(void) {
    OS_SetIrqFunction(OS_IE_V_BLANK, Game_HandleVBlank);
    OS_EnableIrqMask(OS_IE_FIFO_RECV);
    OS_EnableIrqMask(OS_IE_V_BLANK);
    GX_VBlankIntr(TRUE);
    (void)REG_IME;
    REG_IME = 1;
    OS_EnableInterrupts();
}

void Game_DisableInterrupts(void) {
    (void)REG_IME;
    REG_IME = 0;
    OS_DisableInterrupts();
}

void *Game_AllocCallback(s32 size) {
    return Heap_Alloc(size, -4, 3);
}

void Game_FreeCallback(void *ptr) {
    if (ptr != NULL) {
        Heap_Free(ptr);
    }
}

// The reward check skips four singles and uses only the last 19 ordered pairs.
#define FIRST_REQUIRED_PAIR 30

BOOL DuelRecords_HasRequiredResults(void) {
    s32 i;

    for (i = 0; i < (s32)ARRAY_COUNT(SAVE_PROFILE->singleRecords); i++) {
        if (i == 0 || i == 1 || i == 72 || i == 111) {
            continue;
        }
        if (SAVE_PROFILE->singleRecords[i].result == 0) {
            return FALSE;
        }
    }

    for (i = 0; i < (s32)ARRAY_COUNT(SAVE_PROFILE->pairRecords) - FIRST_REQUIRED_PAIR; i++) {
        if (SAVE_PROFILE->pairRecords[FIRST_REQUIRED_PAIR + i].result == 0) {
            return FALSE;
        }
    }
    return TRUE;
}

s32 DuelRecords_GetCurrentResult(void) {
    s32 pair;

    if (gDuelSetup.unk_0BC != 0) {
        pair = DuelRecords_FindPair((u16)gDuelSetup.participantIds[1], (u16)gDuelSetup.participantIds[3]);
        if (pair == -1) {
            return 0;
        }
        return SAVE_PROFILE->pairRecords[pair].result;
    }
    return SAVE_PROFILE->singleRecords[gDuelSetup.participantIds[1]].result;
}

void Game_RequestPostDuelTransition(void) {
    BOOL won = FALSE;

    switch (data_020b910c.postDuelMode) {
    case 0:
    case 5:
        if (gDuelSetup.mode == 1 || gDuelSetup.mode == 4) {
            if (gDuelSetup.playerScore > gDuelSetup.opponentScore) {
                func_0201b2ac(4, 1);
                won = TRUE;
            } else {
                func_0201b2ac(4, 2);
            }
        } else {
            if (gDuelSetup.result == 1) {
                won = TRUE;
            }
            func_0201b2ac(4, gDuelSetup.result);
        }
        if (DuelRecords_HasRequiredResults()) {
            SAVE_PROFILE->rewards[0] |= 0x10;
            SaveEvent_TryAppend(0x142);
        }
        break;
    case 1:
        if (data_020b910c.alternateResult) {
            func_0201b2ac(8, 2);
        } else {
            func_0201b2ac(8, 1);
        }
        break;
    }

    data_020b910c.unk_2E = 0;
    if (!data_020b910c.requestOverlay42 || data_020b910c.unk_48 == 0xFFFF) {
        won = FALSE;
    }
    if (won == TRUE) {
        Overlay_RequestTransition(7, 42, func_ov042_0215cfbc);
    } else {
        data_020b910c.requestOverlay42 = 0;
        Overlay_RequestTransition(31, 28, func_ov031_0215f568);
    }
}

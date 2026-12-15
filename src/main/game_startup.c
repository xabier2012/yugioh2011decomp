// Game initialization, interrupt and heap callbacks, and post-duel routing.
#pragma thumb on

#include "game_startup.h"

#include "card.h"
#include "functions.h"
#include "gx.h"
#include "mi.h"
#include "os.h"
#include "ov002/startup.h"
#include "overlay.h"
#include "pac.h"
#include "registers.h"
#include "save.h"
#include "save_events.h"
#include "touch.h"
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

void func_020096c4(void);
void func_02009710(void *(*alloc)(s32 size));
void func_0200971c(void (*free)(void *ptr));
s32 func_02010124(void);
void func_02010130(void);
void func_020166dc(void);
void func_020176ac(void);
void func_0201dce4(void);
void func_0201dd54(void);
void func_0203e158(void);
void func_0204a90c(void *ptr);
void func_02051b90(void);
void func_02051d48(s32 value);
void func_02051d5c(s32 value);
void func_02052518(void);
void func_02052738(void);
const u8 *func_0207f41c(void);
void func_0208254c(s32 value);
void func_02082568(void);
void func_0208a1dc(void);
void func_0208a418(void);
void func_020920f0(s32 value);
void func_02092158(void);

extern s32 data_020aea38;
extern u32 data_020b6a74[];
extern u32 data_020b6a8c;
extern u32 data_0212e7e0[];

#define GAME_CODE_REGION_OFFSET 0x0F

void Game_Init(void) {
    s32 status;

    MIi_CpuClear16(0, &gGameState, sizeof(gGameState));
    func_02051b90();
    func_02052518();
    func_02052738();
    func_0203e158();
    data_020aea38 = 1;
    func_02082568();
    func_0208a1dc();
    func_0208a418();
    func_02092158();
    func_020920f0(1);
    REG_POWCNT1 = REG_POWCNT1 & ~POWER_SWAP_DISPLAYS;
    Touch_Init();
    data_020b6a74[4] = data_0212e7e0[1];
    Game_EnableInterrupts();
    func_0208254c(2);
    func_02051d5c(4);
    func_02051d48(4);

    gSaveLockId = OS_GetLockID();
    func_020176ac();
    func_020166dc();
    Pac_Init();
    status = func_02010124();
    func_02010130();
    func_020096c4();
    func_02009710(Game_AllocCallback);
    func_0200971c(Game_FreeCallback);

    switch (func_0207f41c()[GAME_CODE_REGION_OFFSET]) {
    case 'J':
        gGameState.region = 0;
        break;
    case 'E':
        gGameState.region = 1;
        break;
    case 'P':
        gGameState.region = 2;
        break;
    case 'K':
        gGameState.region = 3;
        break;
    }
    LimitList_ResetCache();
    Save_InitLanguage();

    REG_POWCNT1 = (REG_POWCNT1 & ~POWER_GRAPHICS) | POWER_GRAPHICS;
    GX_SetBankForLCDC(VRAM_BANK_ALL);
    MIi_CpuClearFast(0, VRAM_LCDC, VRAM_LCDC_SIZE);
    GX_DisableBankForLCDC();
    func_0204a90c(&data_020b6a8c);
    GX_VBlankIntr(TRUE);
    func_02052f50();

    if (status == 3) {
        func_0201dd54();
    }
    if (Save_HasSignatureError() || Save_IsProfileCorrupt()) {
        func_0201dce4();
    }
    gDuelSetup.unk_7AC = 1;
    if (gGameState.region == 0) {
        func_02011b84();
        Overlay_RequestTransition(0, 1, Startup_RunStages);
    } else {
        Overlay_RequestTransition(0, 1, Startup_RunStages);
    }
}

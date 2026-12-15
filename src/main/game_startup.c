// Game initialization, callbacks, post-duel routing, lid handling and the main loop.
#pragma thumb on

#include "game_startup.h"

#include "card.h"
#include "display_transfer.h"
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
#include "script.h"
#include "touch.h"
#include "variables.h"

void func_02009954(void);
void func_020104ec(void);
void func_02014efc(void);
s32 func_ov018_0214e104(void);
s32 func_ov018_0214e1f4(void);
s32 func_ov021_02152804(void);
void func_ov028_0214ca5c(void);
s32 func_ov031_0215f568(void);
s32 func_ov031_0217f7a4(void);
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

    data_020b910c.alternateOverlay18 = 0;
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
FrameState gFrameState;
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
    gFrameState.startupValue = data_0212e7e0[1];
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
    gDuelSetup.requestOverlay18 = 1;
    if (gGameState.region == 0) {
        func_02011b84();
        Overlay_RequestTransition(0, 1, Startup_RunStages);
    } else {
        Overlay_RequestTransition(0, 1, Startup_RunStages);
    }
}

// Reveal one additional pair of shaded colors at each step.
#define WHITE_PAIR 0x7FFF, 0x7FFF
#define GRAY_PAIR 0x294A, 0x3DEF

static u16 sVBlankPalettes[6][10] = {
    {WHITE_PAIR, WHITE_PAIR, WHITE_PAIR, WHITE_PAIR, WHITE_PAIR},
    {GRAY_PAIR, WHITE_PAIR, WHITE_PAIR, WHITE_PAIR, WHITE_PAIR},
    {GRAY_PAIR, GRAY_PAIR, WHITE_PAIR, WHITE_PAIR, WHITE_PAIR},
    {GRAY_PAIR, GRAY_PAIR, GRAY_PAIR, WHITE_PAIR, WHITE_PAIR},
    {GRAY_PAIR, GRAY_PAIR, GRAY_PAIR, GRAY_PAIR, WHITE_PAIR},
    {GRAY_PAIR, GRAY_PAIR, GRAY_PAIR, GRAY_PAIR, GRAY_PAIR},
};

#undef WHITE_PAIR
#undef GRAY_PAIR

typedef struct {
    /* 0x0000 */ u8 unk_0000[0x3FF8];
    /* 0x3FF8 */ vu32 irqCheckFlags;
} Dtcm;

extern u8 data_027e0000[];

#define IRQ_CHECK_FLAGS (((Dtcm *)data_027e0000)->irqCheckFlags)
#define BG3_PLANE (1 << 3)
#define PLANE_MASK 0x1F00
#define VISIBLE_PLANES ((REG_DISPCNT & PLANE_MASK) >> 8)
#define BG3_REVEAL_FRAME 60
#define BG3_PALETTE_PERIOD 44
#define BG3_PALETTE ((u16 *)MAIN_PALETTE + 241)

void Game_HandleVBlank(void) {
    u32 frame;

    gGameState.frameFlags |= 1;
    gGameState.pendingFrames++;
    if (gGameState.vblankCallbacks[2] != NULL) {
        gGameState.vblankCallbacks[2]();
    }
    if (gGameState.vblankCallbacks[1] != NULL) {
        gGameState.vblankCallbacks[1]();
    }
    if (gGameState.vblankCallbacks[0] != NULL) {
        gGameState.vblankCallbacks[0]();
    }

    if (gDuelSetup.animateBg3) {
        if (!(VISIBLE_PLANES & BG3_PLANE) && gDuelSetup.bg3Frame != 0) {
            if (gDuelSetup.bg3Frame == BG3_REVEAL_FRAME) {
                u32 planes;

                REG_BLDALPHA = 16;
                planes = VISIBLE_PLANES;
                REG_DISPCNT = (REG_DISPCNT & ~PLANE_MASK) | ((planes | BG3_PLANE) << 8);
                gDuelSetup.bg3Frame = 1;
            } else {
                gDuelSetup.bg3Frame++;
            }
        }

        // The reveal also advances the palette counter on this interrupt.
        if ((VISIBLE_PLANES & BG3_PLANE) && gDuelSetup.bg3Frame != 0) {
            frame = gDuelSetup.bg3Frame % BG3_PALETTE_PERIOD;
            if (frame >= 39) {
                MIi_CpuCopy16(sVBlankPalettes[5], BG3_PALETTE, sizeof(sVBlankPalettes[5]));
            } else if (frame >= 35) {
                MIi_CpuCopy16(sVBlankPalettes[4], BG3_PALETTE, sizeof(sVBlankPalettes[4]));
            } else if (frame >= 31) {
                MIi_CpuCopy16(sVBlankPalettes[3], BG3_PALETTE, sizeof(sVBlankPalettes[3]));
            } else if (frame >= 27) {
                MIi_CpuCopy16(sVBlankPalettes[2], BG3_PALETTE, sizeof(sVBlankPalettes[2]));
            } else if (frame >= 23) {
                MIi_CpuCopy16(sVBlankPalettes[1], BG3_PALETTE, sizeof(sVBlankPalettes[1]));
            } else if (frame >= 19) {
                MIi_CpuCopy16(sVBlankPalettes[0], BG3_PALETTE, sizeof(sVBlankPalettes[0]));
            }
            gDuelSetup.bg3Frame++;
        }
    }
    IRQ_CHECK_FLAGS |= OS_IE_V_BLANK;
}

void func_0208c43c(u32 triggers, u32 arg1, u32 arg2);
void func_0208c790(BOOL enabled);
BOOL func_0208c7b4(void);
s32 func_0208c7dc(s32 *value);

#define LID_SLEEP_TRIGGERS 12
#define LID_SAMPLE_THRESHOLD 10

// Mode 3 skips the sample loop. Only a successful read can change the streak.
void Game_UpdateLid(void) {
    if ((SHARED_BUTTONS & LID_CLOSED) >> 15) {
        if (!func_0202e50c() && !Link_GetMode()) {
            func_0208c43c(LID_SLEEP_TRIGGERS, 0, 0);
        } else if (Link_GetMode() == 3) {
            func_0208c790(FALSE);
        } else {
            BOOL sleep = FALSE;

            if (Link_GetMode()) {
                s32 sample;

                // Retry until the power management query succeeds.
                while (func_0208c7dc(&sample)) {
                }
                if (sample == 1) {
                    if (++gFrameState.consecutiveSamples >= LID_SAMPLE_THRESHOLD) {
                        sleep = TRUE;
                    }
                } else {
                    gFrameState.consecutiveSamples = 0;
                }
            }
            if (sleep) {
                func_0208c43c(LID_SLEEP_TRIGGERS, 0, 0);
            } else {
                func_0208c790(FALSE);
            }
        }
        GX_DispOn();
        gFrameState.lidOpenFrames = 0;
    } else {
        if (!func_0208c7b4()) {
            func_0208c790(TRUE);
            GXx_SetMasterBrightness_(&REG_MASTER_BRIGHT, data_020b910c.brightness);
            GXx_SetMasterBrightness_(&REG_DB_MASTER_BRIGHT, data_020b910c.subBrightness);
        }
        gFrameState.lidOpenFrames++;
    }
}

BOOL func_020019ec(void);
BOOL func_01ffb854(void);
BOOL func_01ffba68(void);
BOOL func_01ffbd00(void);

#define GAME_UPDATE_FRAME_COUNTERS()                     \
    do {                                                 \
        SAVE_PROFILE->frames += gGameState.pendingFrames; \
        gGameState.frameFlags = 0;                       \
        gGameState.unk_2C = gGameState.pendingFrames - 1; \
        gGameState.pendingFrames = 0;                    \
        gGameState.unk_38++;                             \
    } while (0)

void Game_ProcessFrameQueues(void) {
    func_020176f0();
    ScriptLoad_RunNext(SCRIPT_LOAD_ONLY);
    func_02052f50();
    GAME_UPDATE_FRAME_COUNTERS();

    if (gGameState.waitForIdle) {
        if (func_0201757c()) {
            while (func_01ffb854() || func_01ffba68()) {
            }
        }
        gGameState.waitForIdle = FALSE;
    }

    gFrameState.transferIndex = 0;
    gFrameState.textureCount = 0;
    // A forced drain ignores VCOUNT and finishes display transfers first.
    if (gGameState.drainQueues) {
        while (Display_RunNextTransfer(&gFrameState.transferIndex, &gFrameState.textureCount)) {
        }
        // Apply the oldest loaded request before trying to load another.
        for (;;) {
            if (func_0201757c()) {
                if (!func_020019ec() && !func_01ffbd00() &&
                    !ScriptLoad_RunNext(SCRIPT_APPLY_ONLY) && !ScriptLoad_RunNext(SCRIPT_LOAD_ONLY)) {
                    break;
                }
            } else {
                if (!func_020019ec() && !ScriptLoad_RunNext(SCRIPT_APPLY_ONLY) && !ScriptLoad_RunNext(SCRIPT_LOAD_ONLY)) {
                    break;
                }
            }
        }
        gGameState.drainQueues = FALSE;
    } else {
        // Each read samples the live scanline again.
        while ((s32)REG_VCOUNT >= 191 && (s32)REG_VCOUNT < 200) {
            if (gGameState.scanlineCallback != NULL && gGameState.scanlineCallback()) {
                gFrameState.transferIndex = DISPLAY_TRANSFER_COUNT;
                break;
            }
            if (func_020019ec()) {
                continue;
            }
            if (func_0201757c() && func_01ffbd00()) {
                continue;
            }
            if (ScriptLoad_RunNext(SCRIPT_APPLY_ONLY)) {
                continue;
            }
            if (!Display_RunNextTransfer(&gFrameState.transferIndex, &gFrameState.textureCount)) {
                break;
            }
        }
    }
}

static inline void Game_BeginFrame(void) {
    func_02014efc();
    Touch_Update();
    func_020104ec();
    func_02009954();
    Overlay_ApplyTransition();
    Game_UpdateLid();
}

// Both frame paths dispatch once. A completed callback can request only one destination.
#define GAME_RUN_CALLBACK()                                                                             \
    do {                                                                                                \
        if (gGameState.callback != NULL && gGameState.callback()) {                                     \
            if (gDuelSetup.requestOverlay21) {                                                          \
                Overlay_RequestTransition(22, 1, func_ov021_02152804);                                  \
            } else if (gDuelSetup.requestOverlay18) {                                                   \
                Overlay_RequestTransition(7, 18, data_020b910c.alternateOverlay18 ? func_ov018_0214e1f4 \
                                                                              : func_ov018_0214e104);   \
            } else if (gDuelSetup.requestOverlay31) {                                                   \
                Overlay_RequestTransition(31, 28, func_ov031_0217f7a4);                                 \
            }                                                                                           \
        }                                                                                               \
    } while (0)

BOOL Game_RunFrame(void) {
    Game_BeginFrame();
    GAME_RUN_CALLBACK();
    Game_ProcessFrameQueues();
    // A missed transfer window repeats the updates without rerunning the callback.
    while (gFrameState.transferIndex < DISPLAY_TRANSFER_COUNT) {
        Game_BeginFrame();
        Game_ProcessFrameQueues();
    }
    return TRUE;
}

void Game_MainLoop(void) {
    for (;;) {
        if (data_020b910c.frameCallback == NULL) {
            Game_RunFrame();
        } else {
            func_ov028_0214ca5c();
            Overlay_ApplyTransition();
            Game_UpdateLid();
            GAME_RUN_CALLBACK();
            // The overlay callback may have cleared the alternate frame handler.
            if (data_020b910c.frameCallback != NULL) {
                data_020b910c.frameCallback();
            } else {
                func_020176f0();
                func_02052f50();
                GAME_UPDATE_FRAME_COUNTERS();
            }
        }
    }
}

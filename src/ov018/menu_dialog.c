// Main menu notices, questions and the save indicator on the sub screen.
#pragma optimize_for_size off

#include "ov018/menu_dialog.h"

#include "overlay.h"
#include "registers.h"
#include "save_download.h"
#include "save_lists.h"
#include "sound.h"
#include "touch.h"
#include "variables.h"

enum {
    DIALOG_OPENING,
    DIALOG_ACTIVE,
    DIALOG_CLOSING
};

enum {
    DIALOG_TIMED,
    DIALOG_NOTICE,
    DIALOG_CHOICE,
    DIALOG_SAVE,
    DIALOG_KIND_MASK = 15
};

#define DIALOG_SLIDE_TICKS 8
#define DIALOG_BLINK_TICKS 32
#define DIALOG_DOWNLOAD_COUNT_LIMIT 255
// When enabled, a full counter still consumes the request and commits the profile.
#define DIALOG_SKIP_CAPPED_RESULTS 0
#define DIALOG_BUTTON_PALETTE 2
#define DIALOG_BUTTON_HEIGHT 24
#define DIALOG_OPEN_CUE 92
#define DIALOG_ACCEPT_CUE 74
#define DIALOG_CANCEL_CUE 78
#define DIALOG_CURSOR_CUE 73
// Base color behind the save text. Each channel uses five bits.
#define DIALOG_SAVE_RED 0
#define DIALOG_SAVE_GREEN 6
#define DIALOG_SAVE_BLUE 10
#define DIALOG_SAVE_COLOR (DIALOG_SAVE_RED | (DIALOG_SAVE_GREEN << 5) | (DIALOG_SAVE_BLUE << 10))

#if DIALOG_SAVE_RED < 0 || DIALOG_SAVE_RED > 31 || DIALOG_SAVE_GREEN < 0 || DIALOG_SAVE_GREEN > 31 \
    || DIALOG_SAVE_BLUE < 0 || DIALOG_SAVE_BLUE > 31
#error Save background channels must be between 0 and 31
#endif
#define DIALOG_SAVE_PALETTE_INDEX 0x52

MainMenuDialog gMainMenuDialog;

BOOL MainMenuDialog_Hide(MainMenuDialog *dialog)
{
    u32 layers;
    dialog->active = FALSE;
    layers = (REG_DB_DISPCNT & 0x1F00) >> 8;
    REG_DB_DISPCNT = (REG_DB_DISPCNT & ~0x1F00) | ((layers & ~3) << 8);
    REG_DB_BG_SCROLL[0] = 0;
    REG_DB_BG_SCROLL[1] = 0;
    return TRUE;
}

void MainMenuDialog_SaveVBlank(void)
{
    u16 color = DIALOG_SAVE_COLOR;
    MainMenuDialog_PulseColor(&gMainMenuDialog, (u16 *)SUB_PALETTE + DIALOG_SAVE_PALETTE_INDEX, &color);
}

BOOL MainMenuDialog_Update(MainMenuDialog *dialog)
{
    s32 x;
    s32 y;
    s32 margin = (192 - dialog->height) / 2;
    s32 top = margin - 8;
    s32 bottom = dialog->height + margin - 8;
    u32 buttons = gDuelSetup.pressedButtons;

    switch (dialog->phase) {
    case DIALOG_OPENING:
        if (dialog->onOpen) {
            dialog->onOpen();
            dialog->onOpen = NULL;
        }
        dialog->tick++;
        REG_DB_BG_SCROLL[0] = ((u32)(dialog->height - bottom * dialog->tick / DIALOG_SLIDE_TICKS) << 16) & 0x1FF0000;
        REG_DB_BG_SCROLL[1] = ((u32)(dialog->height - bottom * dialog->tick / DIALOG_SLIDE_TICKS) << 16) & 0x1FF0000;
        if (dialog->tick >= DIALOG_SLIDE_TICKS) {
            if ((dialog->flags & DIALOG_KIND_MASK) != DIALOG_SAVE) {
                func_02034b80(DIALOG_OPEN_CUE, -1, 0, 1);
            }
            dialog->phase = DIALOG_ACTIVE;
        }
        break;
    case DIALOG_ACTIVE:
        if ((dialog->flags & DIALOG_KIND_MASK) == DIALOG_TIMED) {
            if (--dialog->wait == 0) {
                dialog->phase = DIALOG_CLOSING;
            }
        } else if ((dialog->flags & DIALOG_KIND_MASK) == DIALOG_SAVE) {
            DuelistWithDeck record;
            s32 slot;
            s32 *pending;
            const s32 *outcome;

            // The request is one-based and is consumed even if the read fails.
            Overlay_SetVBlankCallback(MainMenuDialog_SaveVBlank);
            Save_CommitProfile();
            Overlay_ClearVBlankCallback();
            pending = &gDuelSetup.pendingDownload;
            if (*pending > 0) {
                slot = *pending - 1;
                *pending = 0;
                outcome = &gDuelSetup.result;
                if (*outcome != 0 && Save_ReadDownload((u16)slot, &record, TRUE)) {
                    BOOL writeResult = TRUE;

                    if (DIALOG_SKIP_CAPPED_RESULTS && *outcome >= 1 && *outcome <= 3 &&
                        record.duelist.resultCounts[*outcome - 1] >= DIALOG_DOWNLOAD_COUNT_LIMIT) {
                        writeResult = FALSE;
                    }
                    switch (*outcome) {
                    case 1:
                        if (record.duelist.resultCounts[0] < DIALOG_DOWNLOAD_COUNT_LIMIT) {
                            record.duelist.resultCounts[0]++;
                        }
                        break;
                    case 2:
                        if (record.duelist.resultCounts[1] < DIALOG_DOWNLOAD_COUNT_LIMIT) {
                            record.duelist.resultCounts[1]++;
                        }
                        break;
                    case 3:
                        if (record.duelist.resultCounts[2] < DIALOG_DOWNLOAD_COUNT_LIMIT) {
                            record.duelist.resultCounts[2]++;
                        }
                        break;
                    }
                    if (writeResult) {
                        Save_StoreDownload(slot & 0xFFFF, &record, 0, 2);
                    }
                }
            }
            dialog->phase = DIALOG_CLOSING;
        } else if (dialog->tick > DIALOG_SLIDE_TICKS) {
            dialog->blink = 0;
            if ((dialog->tick >> 2) & 1) {
                dialog->blink = 1;
            }
            if (--dialog->tick == DIALOG_SLIDE_TICKS) {
                dialog->phase = DIALOG_CLOSING;
            }
            MainMenuDialog_UpdateButtonPalette(dialog, DIALOG_BUTTON_PALETTE, TRUE);
        } else {
            MainMenuDialog_UpdateButtonPalette(dialog, DIALOG_BUTTON_PALETTE, FALSE);
            if (buttons) {
                switch (dialog->flags & DIALOG_KIND_MASK) {
                case DIALOG_NOTICE:
                    if (buttons & (KEY_A | KEY_B)) {
                        func_02034b80(DIALOG_ACCEPT_CUE, -1, 0, 1);
                        dialog->tick += DIALOG_BLINK_TICKS;
                    }
                    break;
                case DIALOG_CHOICE:
                    if (buttons & KEY_A) {
                        if (dialog->choice == 0) {
                            func_02034b80(DIALOG_ACCEPT_CUE, -1, 0, 1);
                        } else {
                            func_02034b80(DIALOG_CANCEL_CUE, -1, 0, 1);
                        }
                        dialog->tick += DIALOG_BLINK_TICKS;
                    } else if (buttons & KEY_B) {
                        func_02034b80(DIALOG_CANCEL_CUE, -1, 0, 1);
                        dialog->choice = 1;
                        dialog->phase = DIALOG_CLOSING;
                    } else if (buttons & (KEY_LEFT | KEY_RIGHT)) {
                        func_02034b80(DIALOG_CURSOR_CUE, -1, 0, 1);
                        dialog->choice = 1 - dialog->choice;
                    }
                    break;
                }
            } else {
                s32 row;
                switch (dialog->flags & DIALOG_KIND_MASK) {
                case DIALOG_NOTICE:
                    row = dialog->buttonY + top + 2;
                    Touch_GetReleasePosition(&x, &y);
                    if (x >= 107 && y >= row && x < 149 && y < row + DIALOG_BUTTON_HEIGHT) {
                        dialog->touching = TRUE;
                    } else {
                        dialog->touching = FALSE;
                    }
                    if (Touch_WasReleased() && dialog->touching) {
                        func_02034b80(DIALOG_ACCEPT_CUE, -1, 0, 1);
                        dialog->tick += DIALOG_BLINK_TICKS;
                    }
                    break;
                case DIALOG_CHOICE:
                    row = dialog->buttonY + top + 2;
                    Touch_GetPosition(&x, &y);
                    if (x >= 43 && y >= row && x < 85 && y < row + DIALOG_BUTTON_HEIGHT) {
                        dialog->touching = TRUE;
                        dialog->choice = 0;
                    } else if (x >= 171 && y >= row && x < 213 && y < row + DIALOG_BUTTON_HEIGHT) {
                        dialog->touching = TRUE;
                        dialog->choice = 1;
                    } else {
                        dialog->touching = FALSE;
                    }
                    if (Touch_WasReleased() && dialog->touching) {
                        if (dialog->choice == 0) {
                            func_02034b80(DIALOG_ACCEPT_CUE, -1, 0, 1);
                        } else {
                            func_02034b80(DIALOG_CANCEL_CUE, -1, 0, 1);
                        }
                        dialog->tick += DIALOG_BLINK_TICKS;
                    }
                    break;
                }
            }
        }
        break;
    case DIALOG_CLOSING:
        dialog->tick--;
        REG_DB_BG_SCROLL[0] = ((u32)(dialog->height - bottom * dialog->tick / DIALOG_SLIDE_TICKS) << 16) & 0x1FF0000;
        REG_DB_BG_SCROLL[1] = ((u32)(dialog->height - bottom * dialog->tick / DIALOG_SLIDE_TICKS) << 16) & 0x1FF0000;
        if (dialog->tick <= 0) {
            dialog->phase = DIALOG_OPENING;
            dialog->tick = 0;
            if (dialog->onClose) {
                dialog->onClose();
                dialog->onClose = NULL;
            }
            return TRUE;
        }
        break;
    }
    return FALSE;
}

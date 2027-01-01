#pragma optimize_for_size off

#include "ov006/dialog.h"

#include "sound.h"
#include "touch.h"
#include "variables.h"

#define DIALOG_CHOICE_FLASH_TICKS 32

#if DIALOG_CHOICE_FLASH_TICKS < 1 || DIALOG_CHOICE_FLASH_TICKS > 32
#error "Choose a two-button flash duration from 1 to 32"
#endif

enum {
    DIALOG_OPENING = 1,
    DIALOG_ACTIVE = 2,
    DIALOG_CLOSING = 3,
    DIALOG_SLIDE_TICKS = 8,
    DIALOG_FLASH_TICKS = 32,
    DIALOG_BUTTON_HEIGHT = 24,
    DIALOG_NOTICE = 3,
    DIALOG_CANCEL = 4,
    DIALOG_CHOICE = 5,
    DIALOG_CURSOR_CUE = 73,
    DIALOG_ACCEPT_CUE = 74,
    DIALOG_BACK_CUE = 76,
    DIALOG_CANCEL_CUE = 78
};

void func_ov006_021530e8(DownloadDialog *dialog, u32 dest, const u16 *colors, s32 size, s32 scale);

BOOL LinkDialog_Update(DownloadDialog *dialog)
{
    s32 x;
    s32 y;
    s32 top = (192 - dialog->height) / 2 - 8;
    s32 bottom = top + dialog->height;
    s32 mode = dialog->mode & 15;
    u32 buttons = gDuelSetup.pressedButtons;
    s32 width = dialog->buttonWidth;

    switch (dialog->state) {
    case DIALOG_OPENING:
        dialog->timer++;
        LinkDialog_SetScroll(dialog, dialog->height - bottom * dialog->timer / DIALOG_SLIDE_TICKS);
        if (dialog->timer >= DIALOG_SLIDE_TICKS) {
            dialog->state = DIALOG_ACTIVE;
        }
        break;
    case DIALOG_ACTIVE:
        if (mode <= 2) {
            break;
        }
        if (dialog->timer > DIALOG_SLIDE_TICKS) {
            dialog->flash = ((dialog->timer >> 2) & 1) ? 1 : 0;
            if (--dialog->timer == DIALOG_SLIDE_TICKS) {
                dialog->state = DIALOG_CLOSING;
            }
            func_ov006_021530e8(dialog, 0x05000618 + dialog->paletteOffset, dialog->colors, 4, 256);
        } else if (buttons) {
            switch (mode) {
            case DIALOG_NOTICE:
                if (buttons & (KEY_A | KEY_B)) {
                    func_02034b80(DIALOG_ACCEPT_CUE, -1, 0, 1);
                    dialog->timer += DIALOG_FLASH_TICKS;
                }
                break;
            case DIALOG_CANCEL:
                if (buttons & KEY_B) {
                    func_02034b80(DIALOG_BACK_CUE, -1, 0, 1);
                    dialog->timer += DIALOG_FLASH_TICKS;
                }
                break;
            case DIALOG_CHOICE:
                if (buttons & KEY_A) {
                    if (dialog->choice == 0) {
                        func_02034b80(DIALOG_ACCEPT_CUE, -1, 0, 1);
                    } else {
                        func_02034b80(DIALOG_CANCEL_CUE, -1, 0, 1);
                    }
                    dialog->timer += DIALOG_CHOICE_FLASH_TICKS;
                } else if (buttons & KEY_B) {
                    func_02034b80(DIALOG_CANCEL_CUE, -1, 0, 1);
                    dialog->choice = 1;
                    dialog->state = DIALOG_CLOSING;
                } else if (buttons & (KEY_LEFT | KEY_RIGHT)) {
                    func_02034b80(DIALOG_CURSOR_CUE, -1, 0, 1);
                    dialog->choice = 1 - dialog->choice;
                }
                break;
            }
        } else if (Touch_HasContact() || Touch_WasReleased()) {
            switch (mode) {
            case DIALOG_NOTICE:
            case DIALOG_CANCEL: {
                s32 buttonY = dialog->buttonY + top + 2;
                s32 left = (256 - dialog->buttonWidth) / 2;
                Touch_GetReleasePosition(&x, &y);
                if (x >= left && y >= buttonY && x < left + width && y < buttonY + DIALOG_BUTTON_HEIGHT) {
                    dialog->pressed = TRUE;
                } else {
                    dialog->pressed = FALSE;
                }
                if (Touch_WasReleased() && dialog->pressed) {
                    func_02034b80(DIALOG_ACCEPT_CUE, -1, 0, 1);
                    dialog->timer += DIALOG_FLASH_TICKS;
                }
                break;
            }
            case DIALOG_CHOICE: {
                s32 left = (128 - dialog->buttonWidth) / 2;
                s32 buttonY = dialog->buttonY + top + 2;
                s32 right = left + 128;
                // The two-button layout tracks the current position even before release.
                Touch_GetPosition(&x, &y);
                if (x >= left && y >= buttonY && x < left + width && y < buttonY + DIALOG_BUTTON_HEIGHT) {
                    dialog->pressed = TRUE;
                    dialog->choice = 0;
                } else if (x >= right && y >= buttonY && x < right + width && y < buttonY + DIALOG_BUTTON_HEIGHT) {
                    dialog->pressed = TRUE;
                    dialog->choice = 1;
                } else {
                    dialog->pressed = FALSE;
                }
                if (Touch_WasReleased() && dialog->pressed) {
                    if (dialog->choice == 0) {
                        func_02034b80(DIALOG_ACCEPT_CUE, -1, 0, 1);
                    } else {
                        func_02034b80(DIALOG_CANCEL_CUE, -1, 0, 1);
                    }
                    dialog->timer += DIALOG_CHOICE_FLASH_TICKS;
                }
                break;
            }
            }
        } else {
            dialog->pressed = FALSE;
        }
        break;
    case DIALOG_CLOSING:
        dialog->timer--;
        LinkDialog_SetScroll(dialog, dialog->height - bottom * dialog->timer / DIALOG_SLIDE_TICKS);
        if (dialog->timer <= 0) {
            dialog->state = 0;
            dialog->timer = 0;
            return TRUE;
        }
        break;
    }
    return FALSE;
}

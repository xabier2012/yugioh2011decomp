// Password entry, card lookup and purchase prompts.
#pragma optimize_for_size off

#include "ov011/password_keypad.h"

#include "card.h"
#include "card_info.h"
#include "sound.h"
#include "touch.h"
#include "variables.h"

// Applies only to this shop. Keep the collection's storage limit intact.
#define PASSWORD_COPY_LIMIT CARD_OWNED_MAX
#if PASSWORD_COPY_LIMIT < 1 || PASSWORD_COPY_LIMIT > CARD_OWNED_MAX
#error PASSWORD_COPY_LIMIT must be between 1 and CARD_OWNED_MAX
#endif

enum {
    PASSWORD_EXIT,
    PASSWORD_PREVIOUS,
    PASSWORD_NEXT,
    PASSWORD_SUBMIT,
    PASSWORD_CLEAR,
    PASSWORD_DIGIT
};

typedef struct {
    /* 0x00 */ s32 mode;
    /* 0x04 */ s32 frame;
} PasswordPicture;

typedef struct {
    /* 0x00 */ s32 result;
    /* 0x04 */ s32 close;
} PasswordDialog;

extern PasswordPicture gPasswordPreview;
extern PasswordDialog gPasswordDialog;
extern PasswordRect gPasswordPageRect;

BOOL Password_UpdateDialog(PasswordDialog *dialog);
void Password_SetPreviewVisible(PasswordPicture *picture, BOOL visible);
void Password_ShowCard(PasswordPicture *picture, s32 cid, BOOL show);
BOOL Password_OpenDialog(PasswordDialog *dialog, s32 request);
void Password_DrawDialogControls(PasswordDialog *dialog);
BOOL Password_CloseDialog(PasswordDialog *dialog);

#define MOVE_SOUND() func_02034b80(0x49, -1, 0, 1)

static inline BOOL ActivateKey(PasswordState *state)
{
    s32 key = Password_GetCursorKey(state);
    return Password_ApplyAction(state, Password_GetKeyAction(state, key));
}

BOOL Password_UpdateKeypad(PasswordState *state)
{
    BOOL done;

    switch (state->phase) {
    case 0:
        if (gDuelSetup.heldButtons) {
            if (gDuelSetup.pressedButtons & KEY_A) {
                return ActivateKey(state);
            } else if (gDuelSetup.pressedButtons & KEY_B) {
                if (state->digit == 7) {
                    return Password_ApplyAction(state, PASSWORD_EXIT);
                }
                state->digit++;
                MOVE_SOUND();
            } else if (gDuelSetup.repeatButtons & KEY_R) {
                return Password_ApplyAction(state, PASSWORD_NEXT);
            } else if (gDuelSetup.repeatButtons & KEY_L) {
                return Password_ApplyAction(state, PASSWORD_PREVIOUS);
            } else if (gDuelSetup.repeatButtons & KEY_UP) {
                if (state->column < 3) {
                    if (--state->row < 0) {
                        state->row = 3;
                    }
                } else if (--state->row < 1) {
                    state->row = 2;
                }
                MOVE_SOUND();
            } else if (gDuelSetup.repeatButtons & KEY_DOWN) {
                if (state->column < 3) {
                    if (++state->row > 3) {
                        state->row = 0;
                    }
                } else if (++state->row > 2) {
                    state->row = 1;
                }
                MOVE_SOUND();
            } else if (gDuelSetup.repeatButtons & KEY_LEFT) {
                if (state->row == 0) {
                    if (--state->column < 0) {
                        state->column = 2;
                    }
                } else if (state->row == 3) {
                    if (--state->column < 0) {
                        state->column = 3;
                        state->row = 2;
                    }
                } else if (--state->column < 0) {
                    state->column = 3;
                }
                MOVE_SOUND();
            } else if (gDuelSetup.repeatButtons & KEY_RIGHT) {
                if (state->row == 0) {
                    if (++state->column > 2) {
                        state->column = 0;
                    }
                } else if (state->row == 3) {
                    if (++state->column > 2) {
                        state->column = 3;
                        state->row = 2;
                    }
                } else if (++state->column > 3) {
                    state->column = 0;
                }
                MOVE_SOUND();
            }
        } else {
            Password_UpdateTouchCursor(state);
            if (Password_WasReleasedInside(state, &gPasswordKeyRects[0])) {
                return Password_ApplyAction(state, PASSWORD_EXIT);
            }
            if (Password_WasKeyReleased(state)) {
                return ActivateKey(state);
            }
        }
        break;
    case 1:
        done = Password_UpdateDialog(&gPasswordDialog);
        if (gPasswordPreview.frame == 0x80) {
            func_02034b80(0x56, -1, 0, 1);
        }
        if (gPasswordPreview.frame == 0x100) {
            if (state->price > 0) {
                gPasswordPreview.mode = 2;
                func_02034b80(0x57, -1, 0, 1);
            } else {
                gPasswordPreview.mode = 3;
                func_02034b80(0x58, -1, 0, 1);
            }
        }
        if (gPasswordPreview.frame == 0x178) {
            gPasswordDialog.close = TRUE;
        }
        if (gPasswordPreview.frame > 0x180 && done) {
            if (Card_GetOwnedCount(state->cid) >= PASSWORD_COPY_LIMIT) {
                Password_OpenDialog(&gPasswordDialog, 4);
            } else if (state->price > 0) {
                Password_SetPreviewVisible(&gPasswordPreview, TRUE);
                Password_ShowCard(&gPasswordPreview, state->cid, TRUE);
                Password_OpenDialog(&gPasswordDialog, 0);
            } else {
                Password_OpenDialog(&gPasswordDialog, 1);
            }
            state->phase = 2;
        }
        break;
    case 2:
        if (CardInfo_HasPagePrompt() && Password_IsTouchInside(state, &gPasswordPageRect) && Touch_WasPressed()) {
            CardInfo_AdvancePage();
        }
        if (Password_UpdateDialog(&gPasswordDialog)) {
            state->phase = 3;
        }
        Password_DrawDialogControls(&gPasswordDialog);
        break;
    case 3:
        if (Password_CloseDialog(&gPasswordDialog)) {
            gPasswordPreview.frame = 0;
            gPasswordPreview.mode = 0;
            Password_SetPreviewVisible(&gPasswordPreview, FALSE);
            if (gPasswordDialog.result) {
                state->digit = 7;
            }
            state->phase = 0;
        }
        break;
    }
    return FALSE;
}

// Rectangle zero is the exit arrow. The remaining fourteen are keypad buttons.
BOOL Password_WasKeyReleased(PasswordState *state)
{
    s32 i;

    for (i = 0; i < 14; i++) {
        if (Password_WasReleasedInside(state, &gPasswordKeyRects[i + 1])) {
            return TRUE;
        }
    }
    return FALSE;
}

void Password_UpdateTouchCursor(PasswordState *state)
{
    s32 key = 15;
    s32 i;

    for (i = 0; i < 14; i++) {
        if (Password_IsTouchInside(state, &gPasswordKeyRects[i + 1])) {
            key = i;
            break;
        }
    }
    if (key >= 15) {
        return;
    }
    switch (key) {
    case 0:
    case 1:
        state->column = key + 1;
        state->row = 3;
        break;
    case 2:
        state->column = 3;
        state->row = 2;
        break;
    case 3:
        state->column = 3;
        state->row = 1;
        break;
    default:
        key -= 4;
        if (key == 0) {
            state->column = 0;
            state->row = 3;
        } else if (key >= 1 && key <= 9) {
            state->column = (key - 1) % 3;
            state->row = (key - 1) / 3;
        }
        break;
    }
}

// Row 3 holds zero and the two cursor arrows. Column 3 holds Clear and Submit.
s32 Password_GetCursorKey(PasswordState *state)
{
    s32 key = 0;

    switch (state->row) {
    case 0:
        key = state->column + 1;
        break;
    case 1:
        if (state->column < 3) {
            key = state->column + 4;
        } else {
            key = 13;
        }
        break;
    case 2:
        if (state->column < 3) {
            key = state->column + 7;
        } else {
            key = 12;
        }
        break;
    case 3:
        switch (state->column) {
        case 2:
            key = 11;
            break;
        case 1:
            key = 10;
            break;
        }
        break;
    }
    return key;
}

s32 Password_GetKeyAction(PasswordState *state, s32 key)
{
    return key >= 10 ? key - 9 : key + PASSWORD_DIGIT;
}

BOOL Password_ApplyAction(PasswordState *state, s32 action)
{
    switch (action) {
    case PASSWORD_EXIT:
        func_02034b80(0x4B, -1, 0, 1);
        return TRUE;
    case PASSWORD_PREVIOUS:
        if (state->digit < 7) {
            state->digit++;
            MOVE_SOUND();
        }
        break;
    case PASSWORD_NEXT:
        if (state->digit > 0) {
            state->digit--;
            MOVE_SOUND();
        }
        break;
    case PASSWORD_CLEAR:
        state->digits = 0xFFFFFFFF;
        state->digit = 7;
        func_02034b80(0x4A, -1, 0, 1);
        break;
    case PASSWORD_SUBMIT:
        return Password_Submit(state);
    default: {
        state->digits &= ~(0xFu << (state->digit * 4));
        state->digits |= (u32)(action - PASSWORD_DIGIT) << (state->digit * 4);
        if (state->digit > 0) {
            state->digit--;
        }
        func_02034b80(0x4D, -1, 0, 1);
        break;
    }
    }
    return FALSE;
}

BOOL Password_Submit(PasswordState *state)
{
    u32 digits = state->digits;
    s32 value = 0;
    s32 place = 1;
    s32 i;

    state->cid = -1;
    state->unk_80 = 0;
    for (i = 0; i < 8; i++) {
        s32 digit = digits & 0xF;
        if (digit == 0xF) {
            func_02034b80(0x4C, -1, 0, 1);
            return FALSE;
        }
        value += digit * place;
        place *= 10;
        digits >>= 4;
    }
    func_02034b80(0x4A, -1, 0, 1);
    state->cid = Card_FindByPassword(value);
    state->price = 0;
    if (state->cid > 0 && Password_IsAvailable(state, state->cid)) {
        state->price = Password_GetPrice(state, state->cid);
    }
    state->phase = 1;
    Password_OpenDialog(&gPasswordDialog, 2);
    gPasswordPreview.mode = 1;
    gPasswordPreview.frame = 0;
    func_02034b80(0x56, -1, 0, 1);
    return FALSE;
}

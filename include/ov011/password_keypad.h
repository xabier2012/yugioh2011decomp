#ifndef OV011_PASSWORD_KEYPAD_H
#define OV011_PASSWORD_KEYPAD_H

#include "ov011/password_access.h"

// Require this many DP after paying the listed cost. The debit itself is unchanged.
#define PASSWORD_DP_RESERVE 0
#if PASSWORD_DP_RESERVE < 0 || PASSWORD_DP_RESERVE > 9999999
#error PASSWORD_DP_RESERVE must be between 0 and 9999999
#endif

enum {
    PASSWORD_MESSAGE_OFFER = 9,
    PASSWORD_MESSAGE_INSUFFICIENT_DP,
    PASSWORD_MESSAGE_UNAVAILABLE,
    PASSWORD_MESSAGE_ACQUIRED,
    PASSWORD_MESSAGE_COPY_LIMIT
};

struct PasswordState {
    /* 0x00 */ s32 price;
    /* 0x04 */ u8 unk_04[0x18 - 4];
    /* 0x18 */ u32 digits; // One nibble per digit, 0xF for an empty position.
    /* 0x1C */ s32 digit;
    /* 0x20 */ s32 cid;
    /* 0x24 */ s32 unk_24;
    /* 0x28 */ s32 phase;
    /* 0x2C */ u8 unk_2C[0x80 - 0x2C];
    /* 0x80 */ s32 unk_80;
    /* 0x84 */ s32 column;
    /* 0x88 */ s32 row;
};

typedef struct {
    /* 0x00 */ u16 x;
    /* 0x02 */ u16 y;
    /* 0x04 */ u16 width;
    /* 0x06 */ u16 height;
    /* 0x08 */ u16 unk_08;
    /* 0x0A */ u16 unk_0A;
} PasswordRect;

typedef struct {
    /* 0x00 */ s32 result;
    /* 0x04 */ BOOL close;
    /* 0x08 */ s32 kind;
    /* 0x0C */ s32 phase;
    /* 0x10 */ s32 message;
    /* 0x14 */ BOOL touching;
    /* 0x18 */ s32 choice;
    /* 0x1C */ s32 height;
    /* 0x20 */ s32 buttonY;
    /* 0x24 */ s32 tick;
    /* 0x28 */ u16 blink;
    /* 0x2A */ u16 unk_2A;
} PasswordDialog;

typedef struct {
    /* 0x00 */ s32 mode;
    /* 0x04 */ s32 frame;
    /* 0x08 */ s32 cid;
} PasswordPicture;

extern PasswordPicture gPasswordPreview;
extern PasswordDialog gPasswordDialog;
extern PasswordState gPasswordState;
extern PasswordRect gPasswordKeyRects[15];

static inline s32 Password_RequiredDP(void)
{
    return gPasswordState.price + PASSWORD_DP_RESERVE;
}

s32 Password_GetPreviewCid(PasswordPicture *picture);
BOOL Password_DrawDialogControls(PasswordDialog *dialog);
void Password_DrawDialogCursor(PasswordDialog *dialog, s32 x, s32 y);
void Password_UpdateButtonPalette(PasswordDialog *dialog, s32 palette, BOOL closing);
BOOL Password_SetupMessage(PasswordDialog *dialog, s32 kind, s32 message);
BOOL Password_OpenDialog(PasswordDialog *dialog, s32 request);
BOOL Password_CloseDialog(PasswordDialog *dialog);
BOOL Password_UpdateDialog(PasswordDialog *dialog);

BOOL Password_UpdateKeypad(PasswordState *state);
BOOL Password_WasKeyReleased(PasswordState *state);
void Password_UpdateTouchCursor(PasswordState *state);
s32 Password_GetCursorKey(PasswordState *state);
s32 Password_GetKeyAction(PasswordState *state, s32 key);
BOOL Password_ApplyAction(PasswordState *state, s32 action);
BOOL Password_Submit(PasswordState *state);
BOOL Password_IsTouchInside(PasswordState *state, const PasswordRect *rect);
BOOL Password_WasReleasedInside(PasswordState *state, const PasswordRect *rect);

#endif // OV011_PASSWORD_KEYPAD_H

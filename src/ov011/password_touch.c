#pragma optimize_for_size off

#include "ov011/password_keypad.h"
#include "touch.h"

// Exit, cursor arrows, Submit, Clear, zero, then digits 1 through 9.
// The last two halfwords are not used by the hit tests.
PasswordRect gPasswordKeyRects[15] = {
    {224, 160, 26, 26, 2, 2},
    {71, 140, 39, 28, 2, 2},
    {116, 140, 39, 28, 2, 2},
    {161, 106, 49, 62, 2, 2},
    {161, 72, 49, 28, 2, 2},
    {26, 140, 39, 28, 2, 2},
    {26, 38, 39, 28, 2, 2},
    {71, 38, 39, 28, 2, 2},
    {116, 38, 39, 28, 2, 2},
    {26, 72, 39, 28, 2, 2},
    {71, 72, 39, 28, 2, 2},
    {116, 72, 39, 28, 2, 2},
    {26, 106, 39, 28, 2, 2},
    {71, 106, 39, 28, 2, 2},
    {116, 106, 39, 28, 2, 2},
};

BOOL Password_IsTouchInside(PasswordState *state, const PasswordRect *rect)
{
    s32 x, y;

    Touch_GetPosition(&x, &y);
    if (Touch_HasContact() && rect->x <= x && rect->x + rect->width > x
        && rect->y <= y && rect->y + rect->height > y) {
        return TRUE;
    }
    return FALSE;
}

BOOL Password_WasReleasedInside(PasswordState *state, const PasswordRect *rect)
{
    s32 x, y;

    Touch_GetReleasePosition(&x, &y);
    if (Touch_WasReleased() && rect->x <= x && rect->x + rect->width > x
        && rect->y <= y && rect->y + rect->height > y) {
        return TRUE;
    }
    return FALSE;
}

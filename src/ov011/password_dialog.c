// Password purchase prompts and sub-screen cleanup.
#pragma optimize_for_size off

#include "ov011/password_keypad.h"

#include "card.h"
#include "gx.h"
#include "mi.h"
#include "registers.h"
#include "save.h"
#include "touch.h"

void Password_SetupMessage(PasswordDialog *dialog, s32 kind, s32 message);

// Require this many DP after paying the listed cost. The debit itself is unchanged.
#define PASSWORD_DP_RESERVE 0
#if PASSWORD_DP_RESERVE < 0 || PASSWORD_DP_RESERVE > 9999999
#error PASSWORD_DP_RESERVE must be between 0 and 9999999
#endif

BOOL Password_OpenDialog(PasswordDialog *dialog, s32 request)
{
    MIi_CpuClearFast(0, &gPasswordDialog, sizeof(gPasswordDialog));
    MIi_CpuClearFast(0, G2S_GetBG0ScrPtr(), 0x400);
    MIi_CpuClearFast(0, G2S_GetBG1ScrPtr(), 0x400);
    dialog->result = 0;
    dialog->choice = 0;
    switch (request) {
    case 0:
        if ((s32)SAVE_PROFILE->duelPoints >= gPasswordState.price + PASSWORD_DP_RESERVE) {
            Password_SetupMessage(dialog, 1, 9);
        } else {
            Password_SetupMessage(dialog, 0, 10);
            dialog->choice = 1;
        }
        break;
    case 1:
        Password_SetupMessage(dialog, 0, 11);
        break;
    case 2:
        Password_SetupMessage(dialog, 2, 2);
        break;
    case 3:
        Password_SetupMessage(dialog, 0, 12);
        break;
    case 4:
        Password_SetupMessage(dialog, 0, 13);
        break;
    }
    Touch_Init();
    return TRUE;
}

BOOL Password_CloseDialog(PasswordDialog *dialog)
{
    u32 layers = (REG_DB_DISPCNT & 0x1F00) >> 8;

    REG_DB_DISPCNT = (REG_DB_DISPCNT & ~0x1F00) | ((layers & ~3) << 8);
    REG_DB_BG_SCROLL[0] = 0;
    REG_DB_BG_SCROLL[1] = 0;
    return TRUE;
}

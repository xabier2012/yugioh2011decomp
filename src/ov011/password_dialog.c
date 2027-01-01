// Password purchase prompts and sub-screen cleanup.
#pragma optimize_for_size off

#include "ov011/password_keypad.h"

#include "card.h"
#include "gx.h"
#include "mi.h"
#include "registers.h"
#include "save.h"
#include "touch.h"

// Select No when a purchase is offered. A still confirms the highlighted button.
#define PASSWORD_DEFAULT_NO FALSE

BOOL Password_OpenDialog(PasswordDialog *dialog, s32 request)
{
    MIi_CpuClearFast(0, &gPasswordDialog, sizeof(gPasswordDialog));
    MIi_CpuClearFast(0, G2S_GetBG0ScrPtr(), 0x400);
    MIi_CpuClearFast(0, G2S_GetBG1ScrPtr(), 0x400);
    dialog->result = 0;
    dialog->choice = 0;
    switch (request) {
    case 0:
        if ((s32)SAVE_PROFILE->duelPoints >= Password_RequiredDP()) {
            Password_SetupMessage(dialog, 1, PASSWORD_MESSAGE_OFFER);
            if (PASSWORD_DEFAULT_NO) {
                dialog->choice = 1;
            }
        } else {
            Password_SetupMessage(dialog, 0, PASSWORD_MESSAGE_INSUFFICIENT_DP);
            dialog->choice = 1;
        }
        break;
    case 1:
        Password_SetupMessage(dialog, 0, PASSWORD_MESSAGE_UNAVAILABLE);
        break;
    case 2:
        Password_SetupMessage(dialog, 2, 2);
        break;
    case 3:
        Password_SetupMessage(dialog, 0, PASSWORD_MESSAGE_ACQUIRED);
        break;
    case 4:
        Password_SetupMessage(dialog, 0, PASSWORD_MESSAGE_COPY_LIMIT);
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

// Main menu notice queue and profile save callbacks.
#pragma optimize_for_size off

#include "ov018/menu_dialog.h"

#include "card.h"
#include "sound.h"
#include "variables.h"

#include <os.h>

enum {
    NOTICE_FORMATTED = 23,
    NOTICE_SAVE = 26,
    NOTICE_COUNT = 27,
};

typedef struct {
    /* 0x00 */ u8 unk_00[0x24];
    /* 0x24 */ u16 notices[NOTICE_COUNT];
} MainMenuState;

extern MainMenuState data_ov018_0215e68c;
extern s32 data_ov018_0215c184[NOTICE_COUNT];
extern void func_ov018_02156880(MainMenuDialog *dialog, u32 flags, const char *text);

void MainMenu_OpenSaveNotice(void)
{
    func_02034b80(92, -1, 0, 1);
}

void MainMenu_CloseSaveNotice(void)
{
    gGameState.pendingSave = FALSE;
}

BOOL MainMenu_ShowNextNotice(void)
{
    MainMenuState *menu = &data_ov018_0215e68c;
    s32 i;
    u32 flags;

    if (menu->notices[0]) {
        flags = 1;
        switch (menu->notices[0]) {
        case NOTICE_FORMATTED: {
            const char *format;
            char text[64] = {0};

            format = GameText_Get(data_ov018_0215c184[menu->notices[0]]);
            OS_SPrintf(text, format, GameText_Get(0x1CDF));
            func_ov018_02156880(&gMainMenuDialog, 1, text);
            break;
        }
        case NOTICE_SAVE:
            gMainMenuDialog.onOpen = MainMenu_OpenSaveNotice;
            gMainMenuDialog.onClose = MainMenu_CloseSaveNotice;
            func_ov018_02156880(&gMainMenuDialog, 3,
                                GameText_Get(data_ov018_0215c184[menu->notices[0]]));
            break;
        case 2:
        case 3:
            flags |= 0x10;
            // Fall through.
        default:
            func_ov018_02156880(&gMainMenuDialog, flags,
                                GameText_Get(data_ov018_0215c184[menu->notices[0]]));
            break;
        }
        for (i = 0; i < NOTICE_COUNT - 1; i++) {
            menu->notices[i] = menu->notices[i + 1];
        }
        menu->notices[NOTICE_COUNT - 1] = 0;
        return TRUE;
    }
    return FALSE;
}

void MainMenu_QueueNotice(u16 notice)
{
    MainMenuState *menu = &data_ov018_0215e68c;
    s32 i;

    for (i = 0; i < NOTICE_COUNT; i++) {
        if (menu->notices[i] == notice) {
            return;
        }
        if (menu->notices[i] == 0) {
            menu->notices[i] = notice;
            return;
        }
    }
}

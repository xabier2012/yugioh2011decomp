#pragma optimize_for_size off

#include "ov032/race_menu.h"

#include "sound.h"
#include "touch.h"
#include "variables.h"

// Swap only the physical shortcuts. The touch targets keep their actions.
#define RACE_MENU_SWAP_SHORTCUTS 0
#if RACE_MENU_SWAP_SHORTCUTS
#define RACE_MENU_RECORDS_KEY KEY_X
#define RACE_MENU_EQUIPMENT_KEY KEY_L
#else
#define RACE_MENU_RECORDS_KEY KEY_L
#define RACE_MENU_EQUIPMENT_KEY KEY_X
#endif

extern s32 data_ov032_021614a0[];
extern u8 data_ov032_02161b6c[];

void func_ov032_0215d7cc(RaceMenuInput *menu);
BOOL func_ov032_021601f4(RaceMenuInput *menu, s32 action);
void func_ov032_02160164(RaceMenuInput *menu);
BOOL func_ov032_021604cc(RaceMenuInput *menu, u8 *rect);
BOOL func_ov032_0216015c(RaceMenuInput *menu);
s32 func_ov032_02160168(RaceMenuInput *menu);
s32 func_ov032_021601e4(RaceMenuInput *menu, s32 index);
void func_ov032_02160614(RaceMenuInput *menu, s32 value);

BOOL RaceMenu_HandleInput(RaceMenuInput *menu)
{
    BOOL blocked;
    s32 rowCount, delay, row;

    switch (menu->state) {
    case 0:
        if (gDuelSetup.heldButtons != 0) {
            if (Touch_HasContact()) {
                break;
            }
            if (gDuelSetup.pressedButtons & KEY_A) {
                func_ov032_0215d7cc(menu);
            } else if (gDuelSetup.pressedButtons & KEY_B) {
                func_02034b80(75, -1, 0, 1);
                return func_ov032_021601f4(menu, 14);
            } else if ((gDuelSetup.repeatButtons & RACE_MENU_RECORDS_KEY) && menu->page < 4) {
                func_02034b80(74, -1, 0, 1);
                RaceMenu_RequestRecords();
                return func_ov032_021601f4(menu, 6);
            } else if ((gDuelSetup.pressedButtons & RACE_MENU_EQUIPMENT_KEY) && menu->page < 4) {
                func_02034b80(74, -1, 0, 1);
                RaceMenu_RequestEquipment();
            } else if (gDuelSetup.repeatButtons & KEY_UP) {
                blocked = FALSE;
                if (--menu->row < 0) {
                    menu->row = data_ov032_021614a0[menu->page] - 1;
                }
                if (menu->page == 2 && menu->selected[1] == 4 && menu->row > 0) {
                    menu->row = 0;
                    blocked = TRUE;
                }
                if (!blocked) {
                    func_02034b80(73, -1, 0, 1);
                }
                if (menu->page == 1) {
                    menu->changed = TRUE;
                }
            } else if (gDuelSetup.repeatButtons & KEY_DOWN) {
                blocked = FALSE;
                row = menu->row;
                rowCount = data_ov032_021614a0[menu->page];
                menu->row = ++row;
                if (row > rowCount - 1) {
                    menu->row = 0;
                }
                if (menu->page == 2 && menu->selected[1] == 4 && menu->row > 0) {
                    menu->row = 0;
                    blocked = TRUE;
                }
                if (!blocked) {
                    func_02034b80(73, -1, 0, 1);
                }
                if (menu->page == 1) {
                    menu->changed = TRUE;
                }
            }
        } else {
            func_ov032_02160164(menu);
            if (menu->unk_68 == 0) {
                if (func_ov032_021604cc(menu, data_ov032_02161b6c)) {
                    func_02034b80(75, -1, 0, 1);
                    return func_ov032_021601f4(menu, 14);
                }
                if (func_ov032_0216015c(menu)) {
                    return func_ov032_021601f4(menu, func_ov032_021601e4(menu, func_ov032_02160168(menu)));
                }
            } else if (Touch_WasPressed()) {
                func_ov032_02160614(menu, 0);
            }
        }
        break;
    case 4:
        delay = menu->delay;
        if (menu->counter++ > delay) {
            menu->counter = 0;
            menu->done = func_ov032_021601f4(menu, 8);
            menu->unk_64 = FALSE;
        } else {
            menu->unk_64 = TRUE;
            menu->unk_80 = TRUE;
        }
        break;
    }
    return menu->done == TRUE;
}

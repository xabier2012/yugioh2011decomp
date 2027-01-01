// Format the password machine's prompts, load the buttons and draw the frame.
#pragma optimize_for_size off

#include "ov011/password_keypad.h"

#include "card.h"
#include "display_target.h"
#include "file.h"
#include "registers.h"
#include "text_page.h"

#include <gx.h>
#include <mi.h>
#include <os.h>

#define DIALOG_TEXT_TILE 0x158
#define DIALOG_COLUMNS 28
#define DIALOG_ROWS 8

#define PASSWORD_MESSAGE_BASE 440

typedef struct {
    char ok[28];
    char yesNo[32];
    char frame[24];
} PasswordDialogPaths;

PasswordDialogPaths gPasswordDialogPaths = {
    "/Common/OKButton_OBJ.LZ5bg",
    "/Common/YesNoButton_OBJ_#.LZ5bg",
    "/Common/MojiWaku.LZ5bg",
};

static inline void LoadButton(PasswordDialog *dialog, ScriptLoadTarget *target, const char *path)
{
    dialog->height += 8;
    dialog->buttonY = dialog->height;
    Display_InitLoadTarget(target);
    target->handle = File_Load(path, 4, 0);
    target->layer = DISPLAY_SUB_OBJ;
    target->charOffset = 0x2800;
    target->paletteOffset = -1;
    Display_LoadGraphics(target);
    File_Free(target->handle);
    dialog->height += 12;
}

static inline void SelectFrameRow(ScriptLoadTarget *target, s32 row)
{
    target->left = 0;
    target->top = row;
    target->right = 32;
    target->bottom = row + 1;
    target->cropped = TRUE;
    target->mapX = 0;
}

BOOL Password_SetupMessage(PasswordDialog *dialog, s32 kind, s32 message)
{
    char text[256];
    ScriptLoadTarget target;
    u8 *tiles;
    u16 *map;
    s32 rows;
    s32 row, column;
    u16 tile;
    u32 layers;

    MIi_CpuClearFast(0, &gPasswordDialog, sizeof(gPasswordDialog));
    MIi_CpuClearFast(0, G2S_GetBG0ScrPtr(), 0x400);
    MIi_CpuClearFast(0, G2S_GetBG1ScrPtr(), 0x400);
    dialog->result = 0;
    dialog->choice = 0;
    dialog->message = message;
    switch (kind) {
    case 0:
        dialog->kind = 0;
        switch (message) {
        case PASSWORD_MESSAGE_INSUFFICIENT_DP:
            OS_SPrintf(text, GameText_Get(message + PASSWORD_MESSAGE_BASE), Password_RequiredDP());
            break;
        case PASSWORD_MESSAGE_UNAVAILABLE:
            OS_SPrintf(text, GameText_Get(message + PASSWORD_MESSAGE_BASE));
            break;
        case PASSWORD_MESSAGE_ACQUIRED:
            OS_SPrintf(text, GameText_Get(message + PASSWORD_MESSAGE_BASE),
                       Card_GetName(Password_GetPreviewCid(&gPasswordPreview)));
            break;
        case PASSWORD_MESSAGE_COPY_LIMIT:
            OS_SPrintf(text, GameText_Get(7576));
            break;
        }
        break;
    case 1:
        dialog->kind = 1;
        OS_SPrintf(text, GameText_Get(message + PASSWORD_MESSAGE_BASE), gPasswordState.price);
        break;
    case 2:
        dialog->kind = 2;
        OS_SPrintf(text, GameText_Get(message + PASSWORD_MESSAGE_BASE));
        break;
    }

    tiles = G2S_GetBG0CharPtr();
    MIi_CpuClearFast(0, tiles + DIALOG_TEXT_TILE * 32, DIALOG_COLUMNS * DIALOG_ROWS * 32);
    TextPage_Init(&gTextPage, DIALOG_COLUMNS, DIALOG_ROWS);
    TextPage_DrawOutlined(&gTextPage, text, tiles + DIALOG_TEXT_TILE * 32, 2, 2, 12);
    dialog->height = gTextPage.y + 12;
    switch (dialog->kind) {
    case 0:
        LoadButton(dialog, &target, gPasswordDialogPaths.ok);
        break;
    case 1:
        LoadButton(dialog, &target, gPasswordDialogPaths.yesNo);
        break;
    }

    map = G2S_GetBG0ScrPtr() + 34;
    tile = DIALOG_TEXT_TILE;
    rows = dialog->height / 8;
    if (dialog->height % 8) {
        rows++;
    }
    for (row = 0; row < rows; row++) {
        for (column = 0; column < DIALOG_COLUMNS; column++) {
            map[column] = tile | 0x4000;
            tile++;
        }
        map += 32;
    }

    Display_InitLoadTarget(&target);
    target.handle = File_Load(gPasswordDialogPaths.frame, 4, 0);
    target.layer = DISPLAY_SUB_BG1;
    target.charOffset = 0x2440;
    target.skipTiles = TRUE;
    target.extendedPalette = FALSE;
    target.paletteOffset = 0xA0;
    target.paletteSlot = -1;
    // Stretch the three-row BG1 frame by repeating only its middle row.
    rows += 2;
    for (row = 0; row < rows; row++) {
        if (row == 0) {
            SelectFrameRow(&target, 0);
        } else if (row < rows - 1) {
            SelectFrameRow(&target, 1);
        } else {
            SelectFrameRow(&target, 2);
        }
        target.mapY = row;
        Display_LoadGraphics(&target);
    }
    File_Free(target.handle);

    dialog->height += 16;
    REG_DB_BG_SCROLL[0] = ((u32)dialog->height << 16) & 0x1FF0000;
    REG_DB_BG_SCROLL[1] = ((u32)dialog->height << 16) & 0x1FF0000;
    layers = (REG_DB_DISPCNT & 0x1F00) >> 8;
    REG_DB_DISPCNT = (REG_DB_DISPCNT & ~0x1F00) | ((layers | 3) << 8);
    return TRUE;
}

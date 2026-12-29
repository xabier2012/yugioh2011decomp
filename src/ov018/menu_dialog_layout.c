// Main menu text, frame and buttons on the sub screen.
#pragma optimize_for_size off

#include "ov018/menu_dialog.h"

#include "display_target.h"
#include "file.h"
#include "registers.h"
#include "text_page.h"
#include "touch.h"

#include <gx.h>
#include <mi.h>

#define DIALOG_TEXT_X 2
#define DIALOG_SAVE_TEXT_X 2
#define DIALOG_TEXT_TILE 0x84
#define DIALOG_COLUMNS 30
#define DIALOG_ROWS 16

// Leave room for the outline. Check line wrapping in each language after edits.
#if DIALOG_SAVE_TEXT_X < 1 || DIALOG_SAVE_TEXT_X >= DIALOG_COLUMNS * 8 - 1
#error Save text must start inside the dialog
#endif

extern const char gMenuDialogFramePath[23];
extern const char gMenuDialogCautionPath[26];
extern const char gMenuDialogOkPath[];
extern const char gMenuDialogYesNoPath[];

static inline void LoadButton(MainMenuDialog *dialog, ScriptLoadTarget *target, const char *path)
{
    dialog->height += 8;
    dialog->buttonY = dialog->height;
    Display_InitLoadTarget(target);
    target->handle = File_Load(path, 4, 0);
    target->layer = DISPLAY_SUB_OBJ;
    target->charOffset = 0x8C00;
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

void MainMenuDialog_Show(MainMenuDialog *dialog, u32 flags, const char *text)
{
    ScriptLoadTarget target;
    char path[32];
    u32 oldFlags = dialog->flags;
    u8 *tiles;
    u16 *map;
    s32 rows;
    s32 row, column;
    u16 tile;
    u32 layers;

    dialog->flags = flags;
    if (flags & DIALOG_SECOND_CHOICE) {
        dialog->choice = 1;
    } else {
        dialog->choice = 0;
    }
    MIi_CpuClearFast(0, G2S_GetBG0ScrPtr(), 0x400);
    MIi_CpuClearFast(0, G2S_GetBG1ScrPtr(), 0x400);
    if ((flags & 0xF0) != (oldFlags & 0xF0) || oldFlags == DIALOG_SAVE) {
        if (flags & DIALOG_CAUTION) {
            __memcpy(path, gMenuDialogCautionPath, sizeof(gMenuDialogCautionPath));
        } else {
            __memcpy(path, gMenuDialogFramePath, sizeof(gMenuDialogFramePath));
        }
        Display_InitLoadTarget(&target);
        target.handle = File_Load(path, 4, 0);
        target.layer = DISPLAY_SUB_BG1;
        target.extendedPalette = FALSE;
        target.charOffset = -1;
        target.screenDest = -1;
        target.paletteOffset = 0xA0;
        Display_LoadGraphics(&target);
        target.layer = DISPLAY_SUB_OBJ;
        target.extendedPalette = FALSE;
        target.charOffset = -1;
        target.screenDest = -1;
        target.paletteOffset = 0x20;
        Display_LoadGraphics(&target);
        File_Free(target.handle);
    }

    tiles = G2S_GetBG0CharPtr();
    MIi_CpuClearFast(0, tiles + DIALOG_TEXT_TILE * 32, DIALOG_COLUMNS * DIALOG_ROWS * 32);
    TextPage_Init(&gTextPage, DIALOG_COLUMNS, DIALOG_ROWS);
    TextPage_DrawOutlined(&gTextPage, text, tiles + DIALOG_TEXT_TILE * 32,
                          (flags & DIALOG_KIND_MASK) == DIALOG_SAVE ? DIALOG_SAVE_TEXT_X : DIALOG_TEXT_X, 2, 12);
    dialog->height = gTextPage.y + 12;
    switch (dialog->flags & DIALOG_KIND_MASK) {
    case DIALOG_TIMED:
        dialog->wait = 64;
        break;
    case DIALOG_NOTICE:
        LoadButton(dialog, &target, gMenuDialogOkPath);
        break;
    case DIALOG_CHOICE:
        LoadButton(dialog, &target, gMenuDialogYesNoPath);
        break;
    }

    // BG0 starts one tile inside the frame on both axes.
    map = G2S_GetBG0ScrPtr() + 33;
    tile = DIALOG_TEXT_TILE;
    rows = dialog->height / 8;
    if (dialog->height % 8) {
        rows++;
    }
    for (row = 0; row < rows; row++) {
        for (column = 0; column < DIALOG_COLUMNS; column++) {
            map[column] = tile | 0x6000;
            tile++;
        }
        map += 32;
    }

    Display_InitLoadTarget(&target);
    target.handle = File_Load(gMenuDialogFramePath, 4, 0);
    target.layer = DISPLAY_SUB_BG1;
    target.charOffset = 0xC80;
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
    Touch_Init();
    dialog->active = TRUE;
}

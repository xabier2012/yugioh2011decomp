// Format the password machine's prompts, load the buttons and draw the frame.
#pragma optimize_for_size off

#include "ov011/password_keypad.h"

#include "card.h"
#include "display_sprites.h"
#include "display_target.h"
#include "file.h"
#include "registers.h"
#include "text_page.h"
#include "touch.h"
#include "variables.h"

#include <gx.h>
#include <mi.h>
#include <os.h>

#define DIALOG_TEXT_TILE 0x158
#define DIALOG_COLUMNS 28
#define DIALOG_ROWS 8

#define PASSWORD_MESSAGE_BASE 440

// Pixel offset for the Yes/No cursor only. Keep the buttons and touch targets fixed.
#define PASSWORD_CHOICE_CURSOR_Y 0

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

static inline void DrawDialogSprite(GXOamAttr *attr)
{
    DisplaySprite *sprite = Display_AllocSprite(DISPLAY_SUB, 0);
    MIi_CpuCopy16(attr, sprite, sizeof(attr->attributes));
}

BOOL Password_DrawDialogControls(PasswordDialog *dialog)
{
    s32 x, y;
    GXOamAttr attr;
    s32 tile, left;
    s32 top = dialog->buttonY + ((192 - dialog->height) / 2 - 8);
    s32 i, choice;
    BOOL inside;

    // The pressed artwork includes the right and bottom edges. Release checks differ.
    if (dialog->phase == 1) {
        switch (dialog->kind) {
        case 0:
            inside = FALSE;
            Touch_GetPosition(&x, &y);
            if (x >= 107 && y >= top && x <= 149 && y <= top + 24) {
                inside = TRUE;
            }
            tile = 80;
            if (Touch_HasContact() && inside) {
                tile += 8;
            }
            Password_DrawDialogCursor(dialog, 107, top);
            attr.attr01 = 0xC0004000u | (top & 255) | (107 << 16);
            attr.attr2 = tile | 0x2400;
            DrawDialogSprite(&attr);
            break;
        case 1:
            // Emit the selected button first so its cursor precedes both button sprites.
            choice = dialog->choice;
            Touch_GetPosition(&x, &y);
            for (i = 0; i < 2; i++) {
                inside = FALSE;
                if (choice) {
                    if (x >= 171 && y >= top && x <= 213 && y <= top + 24) {
                        inside = TRUE;
                    }
                    tile = 96;
                    if (Touch_HasContact() && inside) {
                        tile += 8;
                    }
                    left = 171;
                } else {
                    if (x >= 43 && y >= top && x <= 85 && y <= top + 24) {
                        inside = TRUE;
                    }
                    tile = 80;
                    if (Touch_HasContact() && inside) {
                        tile += 8;
                    }
                    left = 43;
                }
                if (choice == dialog->choice) {
                    Password_DrawDialogCursor(dialog, left, top + PASSWORD_CHOICE_CURSOR_Y);
                }
                attr.attr01 = 0xC0004000u | (top & 255) | ((left & 511) << 16);
                attr.attr2 = tile | 0x2400;
                DrawDialogSprite(&attr);
                choice = 1 - choice;
            }
            break;
        }
    }
    return TRUE;
}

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

// Mirror the left edge to complete the three-piece selection frame.
void Password_DrawDialogCursor(PasswordDialog *dialog, s32 x, s32 y)
{
    GXOamAttr attr;

    if (Touch_HasContact() || dialog->blink) {
        return;
    }
    y--;
    attr.attr01 = 0x80008000u | (y & 255) | (((x - 1) & 511) << 16);
    attr.attr2 = 0x3070;
    DrawDialogSprite(&attr);
    attr.attr01 = 0x80008000u | (y & 255) | (((x + 15) & 511) << 16);
    attr.attr2 = 0x3072;
    DrawDialogSprite(&attr);
    attr.attr01 = 0x80008000u | (y & 255) | (((x + 27) & 511) << 16) | (1 << 28);
    attr.attr2 = 0x3070;
    DrawDialogSprite(&attr);
}

#define BUTTON_PERIOD     32
#define BUTTON_HALF       (BUTTON_PERIOD / 2)
#define PASSWORD_BUTTON_COLOR_1    0x3DE0
#define PASSWORD_BUTTON_COLOR_2    0x7FE0
#define CHANNEL_MAX       31
#define SUB_OBJ_PALETTE   ((u16 *)SUB_PALETTE + 256)

static inline u16 PackColor(u16 red, u16 green, u16 blue)
{
    if (red > CHANNEL_MAX) {
        red = CHANNEL_MAX;
    }
    if (green > CHANNEL_MAX) {
        green = CHANNEL_MAX;
    }
    if (blue > CHANNEL_MAX) {
        blue = CHANNEL_MAX;
    }
    return red | (green << 5) | (blue << 10);
}

static inline u16 ButtonChannel(s32 channel, s32 tick)
{
    return channel + (CHANNEL_MAX - channel) * tick / BUTTON_HALF;
}

void Password_UpdateButtonPalette(PasswordDialog *dialog, s32 palette, BOOL closing)
{
    s32 tick = gGameState.unk_38 & (BUTTON_PERIOD - 1);
    u16 indices[2] = { 1, 2 };
    s32 i;

    for (i = 0; i < 2; i++) {
        s32 color = i == 0 ? PASSWORD_BUTTON_COLOR_1 : PASSWORD_BUTTON_COLOR_2;
        u16 *dest = SUB_OBJ_PALETTE + palette * 16 + indices[i];
        u16 red;
        u16 green;
        u16 blue;

        if (closing) {
            *dest = color;
            continue;
        }

        if (tick < BUTTON_HALF) {
            red = ButtonChannel(color & CHANNEL_MAX, tick);
            green = ButtonChannel((color >> 5) & CHANNEL_MAX, tick);
            blue = ButtonChannel((color >> 10) & CHANNEL_MAX, tick);
        } else {
            red = ButtonChannel(color & CHANNEL_MAX, BUTTON_PERIOD - tick);
            green = ButtonChannel((color >> 5) & CHANNEL_MAX, BUTTON_PERIOD - tick);
            blue = ButtonChannel((color >> 10) & CHANNEL_MAX, BUTTON_PERIOD - tick);
        }

        *dest = PackColor(red, green, blue);
    }
}

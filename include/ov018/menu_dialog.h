#ifndef OV018_MENU_DIALOG_H
#define OV018_MENU_DIALOG_H

#include "types.h"

enum {
    DIALOG_TIMED,
    DIALOG_NOTICE,
    DIALOG_CHOICE,
    DIALOG_SAVE,
    DIALOG_KIND_MASK = 15,
    DIALOG_CAUTION = 0x10,
    DIALOG_SECOND_CHOICE = 0x20
};

typedef struct {
    /* 0x00 */ s32 phase;
    /* 0x04 */ BOOL active;
    /* 0x08 */ BOOL touching;
    /* 0x0C */ s32 choice;
    /* 0x10 */ s32 height;
    /* 0x14 */ s32 buttonY;
    /* 0x18 */ s32 tick;
    /* 0x1C */ s32 wait;
    /* 0x20 */ u16 blink;
    /* 0x22 */ u16 flags;
    /* 0x24 */ s32 pulseTick;
    /* 0x28 */ s32 unk_28;
    /* 0x2C */ void (*onOpen)(void);
    /* 0x30 */ void (*onClose)(void);
} MainMenuDialog;

extern MainMenuDialog gMainMenuDialog;

void MainMenu_OpenSaveNotice(void);
void MainMenu_CloseSaveNotice(void);
BOOL MainMenu_ShowNextNotice(void);
void MainMenu_QueueNotice(u16 notice);

void MainMenuDialog_Show(MainMenuDialog *dialog, u32 flags, const char *text);
BOOL MainMenuDialog_Hide(MainMenuDialog *dialog);
void MainMenuDialog_SaveVBlank(void);
BOOL MainMenuDialog_Update(MainMenuDialog *dialog);
void MainMenuDialog_PulseColor(MainMenuDialog *dialog, u16 *dest, const u16 *color);
void MainMenuDialog_UpdateButtonPalette(MainMenuDialog *dialog, s32 palette, BOOL closing);

#endif // OV018_MENU_DIALOG_H

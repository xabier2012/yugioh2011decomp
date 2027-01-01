#pragma optimize_for_size off

#include "ov006/dialog.h"

#include "overlay.h"
#include "registers.h"

BOOL func_ov006_02191b04(DownloadDialog *dialog, const char *text, s32 mode, BOOL show);

BOOL LinkDialog_Show(DownloadDialog *dialog, const char *text, s32 mode)
{
    return func_ov006_02191b04(dialog, text, mode, TRUE);
}

void LinkDialog_Close(DownloadDialog *dialog)
{
    s32 mode = dialog->mode & 15;
    u32 planes;

    switch (mode) {
    case 1:
    case 2:
        dialog->state = 0;
        LinkDialog_SetScroll(dialog, dialog->height);
        break;
    default:
        dialog->state = 3;
        break;
    }
    planes = (REG_DB_DISPCNT & 0x1F00) >> 8;
    REG_DB_DISPCNT = (REG_DB_DISPCNT & ~0x1F00) | ((planes & ~3) << 8);
}

BOOL LinkDialog_Shutdown(DownloadDialog *dialog)
{
    Overlay_ClearVBlankCallback();
    dialog->planes = 0;
    LinkDialog_Close(dialog);
    return TRUE;
}

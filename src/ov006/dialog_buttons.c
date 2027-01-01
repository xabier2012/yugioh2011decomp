#pragma optimize_for_size off

#include "ov006/dialog.h"

void func_ov006_021926b4(DownloadDialog *dialog, s32 x, s32 y, s32 offset, BOOL selected);

BOOL LinkDialog_DrawButtons(DownloadDialog *dialog)
{
    if (dialog->state == 2) {
        s32 y = dialog->buttonY;
        s32 top = (192 - dialog->height) / 2 - 6;

        switch (dialog->mode & 15) {
        case 3:
            func_ov006_021926b4(dialog, (256 - dialog->buttonWidth) / 2, y + top, 0, TRUE);
            break;
        case 4:
            func_ov006_021926b4(dialog, (256 - dialog->buttonWidth) / 2, y + top, 0, TRUE);
            break;
        case 5:
            func_ov006_021926b4(dialog, (128 - dialog->buttonWidth) / 2, y + top, 0, !dialog->choice);
            func_ov006_021926b4(dialog, (128 - dialog->buttonWidth) / 2 + 128, y + top, 16, dialog->choice);
            break;
        }
    }
    return TRUE;
}

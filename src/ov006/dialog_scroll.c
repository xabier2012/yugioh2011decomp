#pragma optimize_for_size off

#include "ov006/dialog.h"

#include "registers.h"

void LinkDialog_SetScroll(DownloadDialog *dialog, s32 y)
{
    u32 offset = ((u32)y << 16) & 0x1FF0000;

    REG_DB_BG_SCROLL[0] = offset;
    REG_DB_BG_SCROLL[1] = offset;
}

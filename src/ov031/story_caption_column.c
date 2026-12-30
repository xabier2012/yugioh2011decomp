// The field graphics loader saves five columns from the mess_w screen map.
#pragma optimize_for_size off

#include "ov031/story_caption.h"
#include "ov031/story_field.h"

#define SUB_MAP ((vu16 *)0x0620E000)

void StoryCaption_DrawFrameColumn(s32 piece, s32 x, s32 y)
{
    s32 i;

    for (i = 0; i < 3; i++) {
        SUB_MAP[x + (y + i) * 32] = data_ov031_021bcb24.speakerColumns[piece][i];
    }
}

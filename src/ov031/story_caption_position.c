#pragma optimize_for_size off

#include "ov031/story_caption.h"

// DrawGlyph adds one pixel to Y before drawing the foreground.
#define CAPTION_LEFT 8
#define CAPTION_TOP 136

void StoryCaption_GetPosition(StoryCaption *box, s32 *x, s32 *y)
{
    *x = box->column * 6 + CAPTION_LEFT;
    *y = box->line * 16 + CAPTION_TOP;
}

s32 StoryCaption_ReadTwoDigits(StoryCaption *box)
{
    u8 tens = *box->cursor++ - '0';
    u8 ones = *box->cursor++ - '0';

    return tens * 10 + ones;
}

s32 StoryCaption_ReadThreeDigits(StoryCaption *box)
{
    u8 hundreds = *box->cursor++ - '0';
    u8 tens = *box->cursor++ - '0';
    u8 ones = *box->cursor++ - '0';

    return hundreds * 100 + tens * 10 + ones;
}

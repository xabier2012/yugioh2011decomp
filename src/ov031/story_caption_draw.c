// The speaker and the body share the font, but only the body uses a per-glyph buffer.
#pragma optimize_for_size off

#include "ov031/story_caption.h"

extern BOOL gTextWideLatin; // Also accessed as gTextState[TEXT_WIDE_LATIN].

void StoryCaption_DrawSpeaker(StoryCaption *box, s32 x, s32 y, const char *text, s32 color)
{
    BOOL previous;

    TextPage_SetPageColors(&box->page, color, 8);
    previous = gTextWideLatin;
    gTextWideLatin = TRUE;
    TextPage_DrawLCShadowed(&box->page, text, StoryCaption_GetTiles(box), x, y + 1, 12);
    TextPage_Resume(&box->page);
    gTextWideLatin = previous;
}

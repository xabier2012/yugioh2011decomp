#ifndef OV031_STORY_SPEAKER_H
#define OV031_STORY_SPEAKER_H

#include <string.h>

#include "font.h"
#include "ov031/story_caption.h"
#include "registers.h"
#include "variables.h"

// Move the name and its frame together in units of eight pixels.
#define CAPTION_SPEAKER_INSET 0
#if CAPTION_SPEAKER_INSET < 0 || CAPTION_SPEAKER_INSET > 21
#error CAPTION_SPEAKER_INSET must fit the 21 inner columns
#endif

// Extend the right edge without moving the name. Keep the requested
// inset first, and add the full padding only if it still fits.
#define CAPTION_SPEAKER_PADDING 0
#if CAPTION_SPEAKER_PADDING < 0 || CAPTION_SPEAKER_PADDING > 20
#error CAPTION_SPEAKER_PADDING must leave at least one inner column for the name
#endif

enum {
    FRAME_LEFT,
    FRAME_EMPTY,
    FRAME_MIDDLE,
    FRAME_BLANK,
    FRAME_RIGHT
};

extern const char gCaptionEmptyText[];

static inline s32 LayoutSpeaker(s32 length)
{
    StoryCaption_DrawSpeakerFrame(length);
#if CAPTION_SPEAKER_INSET || CAPTION_SPEAKER_PADDING
    // Keep an empty label or a long name at its original position.
    if (length != 0) {
        s32 width = length;
        s32 i;

        if (data_0212606c.options.language != TEXT_JAPANESE && data_0212606c.options.language != TEXT_KOREAN) {
            width = (length * 6 + 11) >> 3;
        }
        if (CAPTION_SPEAKER_INSET && width + CAPTION_SPEAKER_INSET <= 21) {
            if (width + CAPTION_SPEAKER_INSET + CAPTION_SPEAKER_PADDING <= 21) {
                width += CAPTION_SPEAKER_PADDING;
            }
            // Column zero carries the top left corner of the message body.
            StoryCaption_DrawFrameColumn(FRAME_EMPTY, 0, 14);
            for (i = 1; i < CAPTION_SPEAKER_INSET; i++) {
                StoryCaption_DrawFrameColumn(FRAME_BLANK, i, 14);
            }
            StoryCaption_DrawFrameColumn(FRAME_LEFT, i++, 14);
            while (width-- > 0) {
                StoryCaption_DrawFrameColumn(FRAME_MIDDLE, i++, 14);
            }
            StoryCaption_DrawFrameColumn(FRAME_RIGHT, i, 14);
            return 8 + CAPTION_SPEAKER_INSET * 8;
        }
        if (CAPTION_SPEAKER_PADDING && width + CAPTION_SPEAKER_PADDING <= 21) {
            // The original left edge and middle are already in place.
            for (i = 1; i <= CAPTION_SPEAKER_PADDING; i++) {
                StoryCaption_DrawFrameColumn(FRAME_MIDDLE, width + i, 14);
            }
            StoryCaption_DrawFrameColumn(FRAME_RIGHT, width + i, 14);
        }
    }
#endif
    return 8;
}

static inline void ShowObjects(void)
{
    u32 layers = (REG_DB_DISPCNT & 0x1F00) >> 8;

    REG_DB_DISPCNT = (REG_DB_DISPCNT & ~0x1F00) | ((layers | 0x10) << 8);
}

static inline void StartPrinting(StoryCaption *box, BOOL player)
{
    s32 x;

    box->language = data_0212606c.options.language;
    box->visible = TRUE;
    if (box->language != TEXT_JAPANESE && box->language != TEXT_KOREAN) {
        box->language = 1;
    }
    Font_SetLanguage(box->language);
    StoryCaption_ClearRows(box, 0);
    StoryCaption_ClearPanel(box);
    StoryCaption_ClearPage(box);
    x = LayoutSpeaker(strlen(box->speaker));
    box->mode = CAPTION_PRINTING;
    if (player == TRUE) {
        Font_Reset();
        Font_SetLanguage(0);
        Font_LoadPairs(0x80);
    }
    StoryCaption_DrawSpeaker(box, x, 116, box->speaker, 15);
    // The original checks for an empty label but enables sprites in both branches.
    if (strcmp(box->speaker, gCaptionEmptyText)) {
        ShowObjects();
    } else {
        ShowObjects();
    }
    if (player == TRUE) {
        Font_SetLanguage(box->language);
        Font_LoadPairs(0x80);
    }
}

#endif // OV031_STORY_SPEAKER_H

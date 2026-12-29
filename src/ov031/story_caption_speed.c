// Page boundaries and fast-forward input for story captions.
#pragma optimize_for_size off

#include <os.h>

#include "ov031/story_caption.h"
#include "ov031/story_touch.h"
#include "touch.h"
#include "variables.h"

// Zero preserves script timing. A positive cap also applies to explicit speed commands.
#define CAPTION_MAX_INTERVAL 0

enum {
    CAPTION_WAITING = 2,
    CAPTION_PRINTING = 3,
    CAPTION_CLOSED = 6
};

void StoryCaption_NewLine(StoryCaption *box)
{
    box->column = 0;
    box->line++;
    if (box->line > 2) {
        box->mode = CAPTION_WAITING;
    }
}

void StoryCaption_Close(StoryCaption *box)
{
    box->mode = CAPTION_CLOSED;
}

void StoryCaption_CheckSkip(StoryCaption *box)
{
    u16 keys = data_ov028_0215b928.captionKeys;

    if (CAPTION_MAX_INTERVAL && box->mode == CAPTION_PRINTING && !box->skipLocked
        && box->interval > CAPTION_MAX_INTERVAL) {
        box->interval = CAPTION_MAX_INTERVAL;
    }
    if ((keys & KEY_A) || (keys & KEY_B)
        || (StoryTouch_WasPressed(STORY_TOUCH_DEFAULT)
            && StoryTouch_GetValidity(STORY_TOUCH_DEFAULT, STORY_TOUCH_CURRENT) == TP_VALID)) {
        if (!box->skipLocked) {
            box->interval = 0;
        }
    }
}

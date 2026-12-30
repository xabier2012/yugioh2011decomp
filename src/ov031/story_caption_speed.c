// Inserted text, page boundaries and fast-forward input for story captions.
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

extern u8 StoryCaption_ReadTag(StoryCaption *box, BOOL insertion);
extern BOOL StoryCaption_ConvertKoreanGlyph(u8 *first, u8 *second);
extern void StoryCaption_GetPosition(StoryCaption *box, s32 *x, s32 *y);
extern void StoryCaption_DrawGlyph(StoryCaption *box, s32 x, s32 y, const u8 *text, s32 color, BOOL wide);

// The ordinary reader writes the second glyph through the same BSS base.
// The name initializer clears 31 bytes. The last three bytes may be padding.
struct {
    u8 insertion[3];
    u8 body[3];
    u8 name[31];
    u8 unk_25[3];
} gCaptionScratch;

// Zero keeps the inherited delay. An insertion waits one update longer than ordinary text.
#define CAPTION_INSERT_MAX_INTERVAL 0

static inline void AdvanceColumn(StoryCaption *box, s32 width)
{
    box->column += width;
    if (box->column >= 40) {
        StoryCaption_NewLine(box);
    }
}

void StoryCaption_PrintInsertion(StoryCaption *box)
{
    s32 x;
    s32 y;
    u8 first;
    u8 second;

    if (++box->elapsed <= box->interval
        && (!CAPTION_INSERT_MAX_INTERVAL || box->skipLocked || box->elapsed <= CAPTION_INSERT_MAX_INTERVAL)) {
        return;
    }
    do {
        first = *box->insertCursor++;
        if (first == 0 || first == '\n') {
            box->visible = TRUE;
        }
        if (first == '@') {
            first = StoryCaption_ReadTag(box, TRUE);
        }
    } while (!box->visible);
    if (!first) {
#if CAPTION_INSERT_MAX_INTERVAL
        // Resume with the same counter as an uncapped insertion.
        if (box->elapsed <= box->interval) {
            box->elapsed = box->interval + 1;
        }
#endif
        box->mode = CAPTION_PRINTING;
        return;
    }
    if (first < 0x80 || box->language == 1) {
        BOOL converted = FALSE;

        if (box->language == 6) {
            converted = StoryCaption_ConvertKoreanGlyph(&first, &second);
        }
        if (!converted) {
            StoryCaption_GetPosition(box, &x, &y);
            if (box->interval > 0) {
                StoryCaption_PlayTick(box, TRUE);
            }
            StoryCaption_DrawGlyph(box, x, y, box->insertCursor - 1, box->color, FALSE);
            AdvanceColumn(box, 1);
        } else {
            gCaptionScratch.insertion[0] = first;
            gCaptionScratch.insertion[1] = second;
            gCaptionScratch.insertion[2] = 0;
            StoryCaption_GetPosition(box, &x, &y);
            if (box->interval > 0) {
                StoryCaption_PlayTick(box, TRUE);
            }
            StoryCaption_DrawGlyph(box, x, y, gCaptionScratch.insertion, box->color, TRUE);
            AdvanceColumn(box, 2);
        }
    } else {
        second = *box->insertCursor++;
        StoryCaption_GetPosition(box, &x, &y);
        if (box->interval > 0) {
            StoryCaption_PlayTick(box, TRUE);
        }
        StoryCaption_DrawGlyph(box, x, y, box->insertCursor - 2, box->color, TRUE);
        AdvanceColumn(box, 2);
    }
    box->elapsed = 0;
}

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

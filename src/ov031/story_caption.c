// A button or touch can advance a page or return control to the script.
#pragma optimize_for_size off

#include <os.h>

#include "ov031/story_caption.h"
#include "ov031/story_touch.h"
#include "save.h"
#include "sound.h"

#include "touch.h"
#include "variables.h"

#define KEY_B               (1 << 1)
#define CAPTION_CONFIRM_CUE 0x105
#define CAPTION_FIRST_ROW   17
#define CAPTION_TOUCH_ENABLED TRUE
#define CAPTION_REQUIRE_HOLD  FALSE

enum {
    FIELD_RUNNING = 1,
    FIELD_CAPTION = 14
};

enum {
    CAPTION_PRINTING = 3,
    CAPTION_CLOSED = 6
};

typedef struct {
    /* 0x00 */ u8 unk_00[0xC8];
    /* 0xC8 */ s32 mode;
} StoryFieldState;

extern StoryFieldState data_ov031_021bcb24;
extern u16 data_ov028_0215b928;

static inline BOOL CaptionTouchReady(void)
{
    if (!CAPTION_TOUCH_ENABLED) {
        return FALSE;
    }
    if (CAPTION_REQUIRE_HOLD) {
        // Skip the immediate pulse. Further pulses can advance consecutive pages.
        return gStoryTouch.frames > 1 && gStoryTouch.repeat;
    }
    return StoryTouch_WasPressed(STORY_TOUCH_DEFAULT);
}

void StoryCaption_Confirm(StoryCaption *box)
{
    if (!(data_ov028_0215b928 & KEY_A) && !(data_ov028_0215b928 & KEY_B)
        && (!CaptionTouchReady()
            || StoryTouch_GetValidity(STORY_TOUCH_DEFAULT, STORY_TOUCH_CURRENT) != TP_VALID)) {
        return;
    }
    if (data_ov031_021bcb24.mode == FIELD_CAPTION) {
        Story_PlayCue(CAPTION_CONFIRM_CUE);
        if (*box->cursor == 0) {
            StoryCaption_ClearRows(box, 0);
            data_ov031_021bcb24.mode = FIELD_RUNNING;
        } else {
            StoryCaption_ClearRows(box, CAPTION_FIRST_ROW);
            box->line = 0;
            box->mode = CAPTION_PRINTING;
            return;
        }
    }
    box->mode = CAPTION_CLOSED;
}

#define SUB_BG_TILES ((u8 *)0x06200000)
#define ROW_BYTES 0x400
#define PAGE_ROWS 24

extern s32 gGxDmaChannel;

static inline void WaitForFrame(void)
{
    Sound_Update();
    OS_WaitVBlankIntr();
    SAVE_PROFILE->frames += gGameState.pendingFrames;
    gGameState.frameFlags = 0;
    gGameState.unk_2C = gGameState.pendingFrames - 1;
    gGameState.pendingFrames = 0;
    gGameState.unk_38++;
}

void StoryCaption_ClearPanel(void)
{
    WaitForFrame();
    Story_Clear16(gGxDmaChannel, SUB_BG_TILES + 14 * ROW_BYTES, 0, 3 * ROW_BYTES);
}

void StoryCaption_ClearPage(void)
{
    WaitForFrame();
    Story_Clear16(gGxDmaChannel, SUB_BG_TILES, 0, PAGE_ROWS * ROW_BYTES);
}

void StoryCaption_ClearRows(StoryCaption *box, s32 firstRow)
{
    WaitForFrame();
    Story_Clear16(gGxDmaChannel, SUB_BG_TILES + firstRow * ROW_BYTES, 0, (PAGE_ROWS - firstRow) * ROW_BYTES);
}

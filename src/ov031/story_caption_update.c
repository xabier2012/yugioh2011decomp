// Advance one field caption update, including commands that run before the next glyph.
#pragma optimize_for_size off

#include "ov031/story_caption.h"
#include "ov031/story_field.h"

// Zero keeps the full delay requested by a wait command.
#define CAPTION_MAX_WAIT 0

extern void StoryCaption_ReadCommand(StoryCaption *box);

void StoryCaption_Update(StoryCaption *box)
{
    s32 x;
    s32 y;
    u8 first;
    u8 second;

    switch (box->mode) {
    case CAPTION_PRINTING:
        StoryCaption_CheckSkip(box);
        if (box->wait > 0) {
            box->wait--;
            return;
        }
        if (++box->elapsed < box->interval) {
            return;
        }
        do {
            first = *box->cursor++;
            if (first == 0 || first == '\n') {
                box->visible = TRUE;
            }
            if (first == '@') {
                first = StoryCaption_ReadTag(box, FALSE);
            }
            if (first == '\r') {
                box->cursor++;
            }
        } while (!box->visible);
        if (!first) {
            box->elapsed = 0;
            box->mode = CAPTION_WAITING;
            return;
        }
        if (first == '\\' && *box->cursor == 'n') {
            StoryCaption_NewLine(box);
            box->cursor++;
            return;
        }
        if (first == '\n') {
            StoryCaption_NewLine(box);
            return;
        }
        if (first == '\\') {
            StoryCaption_ReadCommand(box);
            if (CAPTION_MAX_WAIT && box->wait > CAPTION_MAX_WAIT) {
                box->wait = CAPTION_MAX_WAIT;
            }
            // A wait consumes its first update here. Other commands may print immediately.
            StoryCaption_Update(box);
        } else if (first < 0x80 || box->language == 1) {
            BOOL converted = FALSE;

            if (box->language == 6) {
                converted = StoryCaption_ConvertKoreanGlyph(&first, &second);
            }
            if (!converted) {
                StoryCaption_GetPosition(box, &x, &y);
                if (box->interval > 0) {
                    StoryCaption_PlayTick(box, TRUE);
                }
                StoryCaption_DrawGlyph(box, x, y, (char *)box->cursor - 1, box->color, FALSE);
                StoryCaption_AdvanceColumn(box, 1);
            } else {
                gCaptionScratch.body[0] = first;
                gCaptionScratch.body[1] = second;
                gCaptionScratch.body[2] = 0;
                StoryCaption_GetPosition(box, &x, &y);
                if (box->interval > 0) {
                    StoryCaption_PlayTick(box, TRUE);
                }
                StoryCaption_DrawGlyph(box, x, y, (char *)gCaptionScratch.body, box->color, TRUE);
                StoryCaption_AdvanceColumn(box, 2);
            }
        } else {
            second = *box->cursor++;
            StoryCaption_GetPosition(box, &x, &y);
            if (box->interval > 0) {
                StoryCaption_PlayTick(box, TRUE);
            }
            StoryCaption_DrawGlyph(box, x, y, (char *)box->cursor - 2, box->color, TRUE);
            StoryCaption_AdvanceColumn(box, 2);
        }
        box->elapsed = 0;
        break;
    case CAPTION_INSERTION:
        StoryCaption_PrintInsertion(box);
        StoryCaption_CheckSkip(box);
        break;
    case CAPTION_WAITING:
        if (data_ov031_021bcb24.mode != FIELD_CHOICE) {
            StoryCaption_Confirm(box);
        }
        break;
    case 0:
    case 1:
    case 4:
    case CAPTION_CLOSED:
        break;
    }
}

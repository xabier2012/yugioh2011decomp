// Open a field caption supplied as strings by commands 0x880 and 0x881.
#pragma optimize_for_size off

#include "ov031/story_speaker.h"

extern const char gCaptionNamePrefix[];

void StoryCaption_OpenStrings(StoryCaption *box, const char *name, u8 *body, s32 arg, s32 unused)
{
    BOOL player = FALSE;

    if (strncmp(name, gCaptionNamePrefix, 3) == 0) {
        s32 id;

        box->cursor = (u8 *)name + 3;
        id = StoryCaption_ReadFourDigits(box);
        if (id == 1) {
            StoryCaption_PreparePlayerName();
            box->speaker = gCaptionNameText;
            player = TRUE;
        } else {
            box->nameId = id;
            box->insertKind = INSERT_NAME;
            box->speaker = StoryCaption_LookupInsertion(box);
        }
    } else {
        box->speaker = name;
    }
    box->body = body;
    strcpy(box->unk_50, gCaptionEmptyText);
    box->unk_0C = 0;
    box->unk_10 = arg;
    box->cursor = body;
    box->elapsed = 0;
    box->interval = box->defaultInterval;
    box->wait = 0;
    box->column = 0;
    box->line = 0;
    box->unk_44 = 0;
    box->unk_4C = 0;
    box->skipLocked = FALSE;
    box->color = 15;
    StartPrinting(box, player);
}

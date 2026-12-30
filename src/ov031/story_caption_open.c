// Open a field caption from the name and message IDs supplied by the script.
#pragma optimize_for_size off

#include <mi.h>
#include "ov031/story_speaker.h"

// Use the localized unknown speaker for Klaus's home message 52.
#define CAPTION_HIDE_KLAUS_52 0

extern char gCaptionBodyText[256];

void StoryCaption_OpenMessage(StoryCaption *box)
{
    BOOL player = FALSE;
    BOOL system;

    MI_CpuFill8(gCaptionScratch.name, 0, sizeof(gCaptionScratch.name));
    MI_CpuFill8(gCaptionBodyText, 0, sizeof(gCaptionBodyText));
    box->insertKind = INSERT_NAME;
    if (box->nameId == 1) {
        StoryCaption_PreparePlayerName();
        box->speaker = gCaptionNameText;
        player = TRUE;
    } else {
#if CAPTION_HIDE_KLAUS_52
        s32 original = box->nameId;

        if (original == 201 && box->messageId == 52 && strcmp(box->group, "hom01") == 0) {
            box->nameId = 204;
        }
#endif
        strcpy((char *)gCaptionScratch.name, StoryCaption_LookupInsertion(box));
#if CAPTION_HIDE_KLAUS_52
        box->nameId = original;
#endif
        box->speaker = (char *)gCaptionScratch.name;
    }
    system = FALSE;
    if (box->nameId & 0x8000) {
        system = TRUE;
    }
    if ((box->messageId >= 5000 && box->messageId <= 5006) || system || box->messageId >= 7011) {
        box->insertKind = INSERT_SYSTEM_BODY;
    } else {
        box->insertKind = INSERT_LOCAL;
    }
    strcpy(gCaptionBodyText, StoryCaption_LookupInsertion(box));
    box->body = (u8 *)gCaptionBodyText;
    strcpy(box->unk_50, gCaptionEmptyText);
    box->unk_0C = 0;
    box->cursor = box->body;
    box->elapsed = 0;
    box->interval = box->defaultInterval;
    box->wait = 0;
    box->color = 15;
    box->column = 0;
    box->line = 0;
    box->unk_44 = 0;
    box->unk_4C = 0;
    box->skipLocked = FALSE;
    box->unk_80 = -1;
    StartPrinting(box, player);
}

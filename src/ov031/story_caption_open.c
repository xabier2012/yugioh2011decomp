// Open a field caption from the name and message IDs supplied by the script.
#pragma optimize_for_size off

#include <mi.h>
#include <string.h>

#include "font.h"
#include "ov031/story_caption.h"
#include "registers.h"
#include "variables.h"

// Use the localized unknown speaker for Klaus's home message 52.
#define CAPTION_HIDE_KLAUS_52 0

extern const char gCaptionEmptyText[];
extern char gCaptionBodyText[256];

static inline void ShowObjects(void)
{
    u32 layers = (REG_DB_DISPCNT & 0x1F00) >> 8;

    REG_DB_DISPCNT = (REG_DB_DISPCNT & ~0x1F00) | ((layers | 0x10) << 8);
}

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
    box->language = data_0212606c.options.language;
    box->visible = TRUE;
    if (box->language != TEXT_JAPANESE && box->language != TEXT_KOREAN) {
        box->language = 1;
    }
    Font_SetLanguage(box->language);
    StoryCaption_ClearRows(box, 0);
    StoryCaption_ClearPanel(box);
    StoryCaption_ClearPage(box);
    StoryCaption_DrawSpeakerFrame(strlen(box->speaker));
    box->mode = CAPTION_PRINTING;
    if (player == TRUE) {
        Font_Reset();
        Font_SetLanguage(0);
        Font_LoadPairs(0x80);
    }
    StoryCaption_DrawSpeaker(box, 8, 116, box->speaker, 15);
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

#pragma optimize_for_size off

#include "font.h"
#include "ov031/story_caption.h"
#include "text_page.h"
#include "variables.h"

// -1 follows appearance bit 20. Use 0 for @M or 1 for @F without editing the save.
#define CAPTION_PROFILE_BRANCH (-1)

static inline u8 NextByte(StoryCaption *box, BOOL insertion)
{
    if (!insertion) {
        return *box->cursor++;
    }
    return *box->insertCursor++;
}

static inline void LoadCaptionFonts(StoryCaption *box)
{
    Font_SetLanguage(box->language);
    Font_Reset();
    Font_LoadPairs(0x80);
}

u8 StoryCaption_ReadTag(StoryCaption *box, BOOL insertion)
{
    u8 tag = NextByte(box, insertion);
    u32 branch = (SAVE_PROFILE->appearance & (1 << 20)) >> 20;

    if (CAPTION_PROFILE_BRANCH >= 0) {
        branch = CAPTION_PROFILE_BRANCH;
    }
    switch (tag) {
    case 'O':
    case '0':
        box->visible = TRUE;
        box->language = data_0212606c.options.language;
        if (box->language != TEXT_JAPANESE && box->language != TEXT_KOREAN) {
            box->language = 1;
        }
        LoadCaptionFonts(box);
        break;
    case 'M':
        if (branch == 0) {
            box->visible = TRUE;
        } else {
            box->visible = FALSE;
        }
        break;
    case 'F':
        if (branch == 0) {
            box->visible = FALSE;
        } else {
            box->visible = TRUE;
        }
        break;
    case 'J':
        box->language = TEXT_JAPANESE;
        LoadCaptionFonts(box);
        break;
    case 'E':
        box->language = 1;
        LoadCaptionFonts(box);
        break;
    }
    // The byte following the tag is processed during the same update.
    return NextByte(box, insertion);
}

void StoryCaption_PlayTick(StoryCaption *box, BOOL unused)
{
    Story_PlayCue(0x104);
}

u8 *StoryCaption_GetTiles(StoryCaption *box)
{
    return (u8 *)0x06200000;
}

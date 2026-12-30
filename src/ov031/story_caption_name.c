// Read name IDs and wrap the saved name with the original font controls.
#pragma optimize_for_size off

#include <string.h>

#include "ov031/story_caption.h"
#include "save.h"

char gCaptionNameText[256];

s32 StoryCaption_ReadFourDigits(StoryCaption *box)
{
    u8 thousands = *box->cursor++ - '0';
    u8 hundreds = *box->cursor++ - '0';
    u8 tens = *box->cursor++ - '0';
    u8 ones = *box->cursor++ - '0';

    return thousands * 1000 + hundreds * 100 + tens * 10 + ones;
}

void StoryCaption_PreparePlayerName(void)
{
    if (SAVE_PROFILE->textLanguage == 0) {
        strcpy(gCaptionNameText, "@J");
    } else {
        strcpy(gCaptionNameText, "@E");
    }
    strcat(gCaptionNameText, SAVE_PROFILE->playerName);
    strcat(gCaptionNameText, "@O");
}

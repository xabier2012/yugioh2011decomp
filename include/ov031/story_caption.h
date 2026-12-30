#ifndef OV031_STORY_CAPTION_H
#define OV031_STORY_CAPTION_H

#include "text_page.h"

typedef struct {
    /* 0x00 */ s32 mode;
    /* 0x04 */ u8 unk_04[0x10];
    /* 0x14 */ u8 *cursor;
    /* 0x18 */ s32 column;
    /* 0x1C */ s32 line;
    /* 0x20 */ s32 color;
    /* 0x24 */ s32 defaultInterval;
    /* 0x28 */ s32 interval;
    /* 0x2C */ s32 elapsed;
    /* 0x30 */ s32 wait;
    /* 0x34 */ s32 skipLocked;
    /* 0x38 */ u8 unk_38[0x48 - 0x38];
    /* 0x48 */ u8 *insertCursor;
    /* 0x4C */ u8 unk_4C[0xA4 - 0x4C];
    /* 0xA4 */ TextPage page;
    /* 0xFC */ s32 language;
    /* 0x100 */ BOOL visible;
} StoryCaption; // Known prefix of the field message box.

void StoryCaption_GetPosition(StoryCaption *box, s32 *x, s32 *y);
void StoryCaption_DrawGlyph(StoryCaption *box, s32 x, s32 y, char *text, s32 color, BOOL wide);
void StoryCaption_DrawSpeaker(StoryCaption *box, s32 x, s32 y, const char *text, s32 color);
s32 StoryCaption_ReadTwoDigits(StoryCaption *box);
s32 StoryCaption_ReadThreeDigits(StoryCaption *box);
void StoryCaption_PrintInsertion(StoryCaption *box);
void StoryCaption_NewLine(StoryCaption *box);
void StoryCaption_Close(StoryCaption *box);
void StoryCaption_CheckSkip(StoryCaption *box);
void StoryCaption_Confirm(StoryCaption *box);
void StoryCaption_ClearPanel(void);
void StoryCaption_ClearPage(void);
void StoryCaption_ClearRows(StoryCaption *box, s32 firstRow);
void Story_Clear16(s32 channel, void *dest, u16 fill, u32 size);
u8 StoryCaption_ReadTag(StoryCaption *box, BOOL insertion);
u8 *StoryCaption_GetTiles(StoryCaption *box);
void StoryCaption_PlayTick(StoryCaption *box, BOOL unused);
void Story_PlayCue(s32 cue);

#endif // OV031_STORY_CAPTION_H

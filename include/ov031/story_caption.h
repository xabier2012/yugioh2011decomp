#ifndef OV031_STORY_CAPTION_H
#define OV031_STORY_CAPTION_H

#include "text_page.h"

enum {
    CAPTION_WAITING = 2,
    CAPTION_PRINTING = 3,
    CAPTION_INSERTION = 5,
    CAPTION_CLOSED = 6
};

enum {
    INSERT_NAME = 0,
    INSERT_LOCAL = 1,
    INSERT_SYSTEM_BODY = 2,
    INSERT_SYSTEM = 3,
    INSERT_CARD = 4
};

// The ordinary reader writes the second glyph through the same BSS base.
// The name initializer clears 31 bytes. The last three bytes may be padding.
typedef struct {
    /* 0x00 */ u8 insertion[3];
    /* 0x03 */ u8 body[3];
    /* 0x06 */ u8 name[31];
    /* 0x25 */ u8 unk_25[3];
} StoryCaptionScratch;

extern StoryCaptionScratch gCaptionScratch;
extern char gCaptionNameText[256];

typedef struct {
    /* 0x00 */ s32 mode;
    /* 0x04 */ const char *speaker;
    /* 0x08 */ u8 *body;
    /* 0x0C */ s32 unk_0C;
    /* 0x10 */ s32 unk_10;
    /* 0x14 */ u8 *cursor;
    /* 0x18 */ s32 column;
    /* 0x1C */ s32 line;
    /* 0x20 */ s32 color;
    /* 0x24 */ s32 defaultInterval;
    /* 0x28 */ s32 interval;
    /* 0x2C */ s32 elapsed;
    /* 0x30 */ s32 wait;
    /* 0x34 */ s32 skipLocked;
    /* 0x38 */ u8 unk_38[0x44 - 0x38];
    /* 0x44 */ s32 unk_44;
    /* 0x48 */ u8 *insertCursor;
    /* 0x4C */ s32 unk_4C;
    /* 0x50 */ char unk_50[0x80 - 0x50];
    /* 0x80 */ s32 unk_80;
    /* 0x84 */ u8 unk_84[0xA4 - 0x84];
    /* 0xA4 */ TextPage page;
    /* 0xFC */ s32 language;
    /* 0x100 */ BOOL visible;
    /* 0x104 */ s32 nameId;
    /* 0x108 */ s32 messageId;
    /* 0x10C */ s32 insertValue;
    /* 0x110 */ u32 recordKeys[4];
    /* 0x120 */ s32 insertKind;
    /* 0x124 */ char group[];
} StoryCaption; // Known prefix of the field message box.

void StoryCaption_OpenStrings(StoryCaption *box, const char *name, u8 *body, s32 arg, s32 unused);
void StoryCaption_DrawFrameColumn(s32 piece, s32 x, s32 y);
void StoryCaption_OpenMessage(StoryCaption *box);
void StoryCaption_DrawSpeakerFrame(s32 length);
void StoryCaption_GetPosition(StoryCaption *box, s32 *x, s32 *y);
void StoryCaption_DrawGlyph(StoryCaption *box, s32 x, s32 y, char *text, s32 color, BOOL wide);
void StoryCaption_DrawSpeaker(StoryCaption *box, s32 x, s32 y, const char *text, s32 color);
s32 StoryCaption_ReadTwoDigits(StoryCaption *box);
s32 StoryCaption_ReadThreeDigits(StoryCaption *box);
s32 StoryCaption_ReadFourDigits(StoryCaption *box);
void StoryCaption_PreparePlayerName(void);
void StoryCaption_PrintInsertion(StoryCaption *box);
void StoryCaption_NewLine(StoryCaption *box);
void StoryCaption_Close(StoryCaption *box);
void StoryCaption_CheckSkip(StoryCaption *box);
BOOL StoryCaption_ConvertKoreanGlyph(u8 *first, u8 *second);
void StoryCaption_ReadCommand(StoryCaption *box);
const char *StoryCaption_LookupInsertion(StoryCaption *box);
void StoryCaption_Update(StoryCaption *box);
void StoryCaption_Confirm(StoryCaption *box);
void StoryCaption_ClearPanel(StoryCaption *box);
void StoryCaption_ClearPage(StoryCaption *box);
void StoryCaption_ClearRows(StoryCaption *box, s32 firstRow);
void Story_Clear16(s32 channel, void *dest, u16 fill, u32 size);
u8 StoryCaption_ReadTag(StoryCaption *box, BOOL insertion);
u8 *StoryCaption_GetTiles(StoryCaption *box);
void StoryCaption_PlayTick(StoryCaption *box, BOOL unused);
void Story_PlayCue(s32 cue);

static inline void StoryCaption_AdvanceColumn(StoryCaption *box, s32 width)
{
    box->column += width;
    if (box->column >= 40) {
        StoryCaption_NewLine(box);
    }
}

#endif // OV031_STORY_CAPTION_H

// Start input after the choice labels have been loaded.
#include "ov031/story_field.h"

#define FORTUNE_DEFAULT_BACK 0

enum {
    CHOICE_IMMEDIATE = 1,
    CHOICE_INPUT = 4,
    CHOICE_OFFER = 2,
    TEXT_OFFER = 301,
    TEXT_READ_FORTUNE = 371,
    TEXT_BACK = 356
};

typedef struct {
    /* 0x000 */ s32 phase;
    /* 0x004 */ const char *speaker;
    /* 0x008 */ const char *title;
    /* 0x00C */ const char *rows[5];
    /* 0x020 */ s32 action;
    /* 0x024 */ s32 mode;
    /* 0x028 */ u8 unk_028[0xCC];
    /* 0x0F4 */ s32 speakerId;
    /* 0x0F8 */ s32 titleId;
    /* 0x0FC */ s32 currentId;
    /* 0x100 */ s32 rowIds[5];
} StoryChoiceMenu;

extern char data_ov031_021c9f54[];

void StoryChoice_BeginInput(StoryChoiceMenu *menu)
{
    // Direct strings bypass the ID stores. Only the localized loader uses this title buffer.
    if (FORTUNE_DEFAULT_BACK && menu->title == data_ov031_021c9f54 && menu->action == 0
        && menu->mode == CHOICE_OFFER && data_ov031_021bcb24.choiceCount == 2
        && menu->speakerId == 0 && menu->titleId == TEXT_OFFER
        && menu->rowIds[0] == TEXT_READ_FORTUNE && menu->rowIds[1] == TEXT_BACK) {
        data_ov031_021bcb24.choiceCursor = 1;
    }
    if (menu->action == CHOICE_IMMEDIATE) {
        menu->phase = CHOICE_INPUT;
    }
}

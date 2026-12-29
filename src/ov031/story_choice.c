// Command 0x887 adds a star rating to each of the five choice slots.
#pragma optimize_for_size off

#include "ov031/story_field.h"

enum { CHOICE_ROWS = 5 };

void func_ov031_021771bc(const u16 *stars);
void func_ov031_021773a0(void);

void StoryChoice_OpenWithStars(const s32 *args)
{
    u16 stars[CHOICE_ROWS];
    u16 i;

    for (i = 0; i < CHOICE_ROWS; i++) {
        stars[i] = args[i + 8];
    }
    StoryChoice_Open(args);
    func_ov031_021771bc(stars);
    func_ov031_021773a0();
}

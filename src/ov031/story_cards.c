// Field scripts load separate card tables for grants and ownership queries.
#pragma optimize_for_size off

#include "ov031/story_commands.h"
#include "card.h"
#include "save.h"

#define STORY_DOUBLE_HANDCUFFS FALSE

CardFiles gStoryGrantFiles;
CardFiles gStoryCountFiles;

void Story_GrantCard(s32 cid, s32 count)
{
    Card_InitFiles(&gStoryGrantFiles);
    Card_LoadAll(SAVE_PROFILE->language);
    GameText_Load(SAVE_PROFILE->language);
#if STORY_DOUBLE_HANDCUFFS
    if (cid == 0x1E1F && count == 1) {
        count = 2;
    }
#endif
    Card_AddCopies(cid, count);
    GameText_Free();
    Card_FreeAll();
}

s32 Story_GetCardCount(s32 cid)
{
    s32 count;

    Card_InitFiles(&gStoryCountFiles);
    Card_LoadAll(SAVE_PROFILE->language);
    GameText_Load(SAVE_PROFILE->language);
    count = Card_GetOwnedCount(cid);
    GameText_Free();
    Card_FreeAll();
    return count;
}

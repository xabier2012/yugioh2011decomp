// Sound commands 0x980 through 0x98B take their arguments from the field VM.
#pragma optimize_for_size off

#include "ov031/story_caption.h"
#include "ov031/story_commands.h"
#include "ov031/story_sound.h"

// Set to FALSE to skip the first of the two consecutive cues in std03.
#define PLAY_CUE_348 TRUE

// Both track requests clear these bytes. Their roles are still unknown.
extern u8 data_ov031_021b89cc[];

static inline void ClearTrackFlags(void)
{
    data_ov031_021b89cc[0x4E] = 0;
    data_ov031_021b89cc[0x51] = 0;
}

void StoryCmd_PlayCue(const s32 *args)
{
    if (PLAY_CUE_348 || args[0] != 348) {
        Story_PlayCue(args[0]);
    }
}

void StoryCmd_StopCueGroup(const s32 *args)
{
    Story_StopCueGroup(args[0]);
}

void StoryCmd_StartCue(const s32 *args)
{
    Story_StartCue(args[0], args[1]);
}

void StoryCmd_StopCue(const s32 *args)
{
    Story_StopCue(args[0], args[1]);
}

void StoryCmd_SetCueLevel(const s32 *args)
{
    Story_SetCueLevel(args[0], args[1]);
}

void StoryCmd_PlayTrack(const s32 *args)
{
    Story_PlayTrack(args[0]);
    ClearTrackFlags();
}

void StoryCmd_PlayTrackWithOptions(const s32 *args)
{
    Story_PlayTrackWithOptions(args[0], args[1], args[2]);
    ClearTrackFlags();
}

void StoryCmd_StopTrackGroup(const s32 *args)
{
    Story_StopTrackGroup();
}

void StoryCmd_FadeTrack(const s32 *args)
{
    Story_FadeTrack();
}

void StoryCmd_FadeTrackOver(const s32 *args)
{
    Story_FadeTrackOver(args[0]);
}

void StoryCmd_SetTrackLevel(const s32 *args)
{
    Story_SetTrackLevel(args[0], args[1]);
}

void StoryCmd_SetCueParameter(const s32 *args)
{
    Story_SetCueParameter(args[0], args[1]);
}

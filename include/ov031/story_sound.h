#ifndef OV031_STORY_SOUND_H
#define OV031_STORY_SOUND_H

#include "types.h"

void Story_StopCueGroup(s32 unused);
void Story_StartCue(s32 cue, s32 option);
void Story_StopCue(s32 cue, s32 frames);
void Story_SetCueLevel(s32 cue, s32 level);
void Story_PlayTrack(s32 track);
void Story_PlayTrackWithOptions(s32 track, s32 option1, s32 option2);
void Story_StopTrackGroup(void);
void Story_FadeTrack(void);
void Story_FadeTrackOver(s32 frames);
void Story_SetTrackLevel(s32 track, s32 level);
void Story_SetCueParameter(s32 cue, u8 value);

#endif // OV031_STORY_SOUND_H

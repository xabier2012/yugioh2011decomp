// Field audio requests shared by script commands, menus and dialogue.
#pragma optimize_for_size off

#include "ov031/story_caption.h"
#include "ov031/story_field.h"
#include "ov031/story_sound.h"
#include "sound.h"

// ARM library calls. Keep the arguments whose meanings are still unknown explicit.
s32 func_02034df4(s32 track, s32 flags, s32 option1, s32 option2);
void func_02035fc0(s32 cue, s32 arg1, s32 arg2);
void func_020360f0(s32 cue, s32 arg1, s32 arg2, s32 arg3);
void func_020362e4(s32 cue, s32 arg1);
void func_02035d38_unk(s32 cue, s32 arg1, s32 arg2);

enum {
    TRACK_OPTIONS = 0x2001,
    TRACK_GROUP = 0x08F00000,
    CUE_GROUP = 0x08F00001,
    TRACK_FADE_FRAMES = 60,
    NO_TRACK = -1
};

// The library uses the same initial settings for both request types.
static inline void ApplyDefaults(s32 cue)
{
    func_02035fc0(cue, 64, 0);
    func_020360f0(cue, 0, 60, 0xFFFF);
    func_020362e4(cue, 0);
    func_02035d38_unk(cue, 127, 0);
}

// A nonzero high nibble selects the stop path, including the -1 sentinel.
void Story_PlayTrack(s32 track)
{
    if (!(track & 0xF0000000)) {
        func_02034df4(track, TRACK_OPTIONS, 0, 0);
        ApplyDefaults(track);
        data_ov031_021bcb24.track = track;
    } else {
        Story_StopTrackGroup();
        data_ov031_021bcb24.track = NO_TRACK;
    }
}

void Story_PlayTrackWithOptions(s32 track, s32 option1, s32 option2)
{
    if (!(track & 0xF0000000)) {
        func_02034df4(track, TRACK_OPTIONS, option1, option2);
        ApplyDefaults(track);
        data_ov031_021bcb24.track = track;
    } else {
        Story_StopTrackGroup();
        data_ov031_021bcb24.track = NO_TRACK;
    }
}

void Story_StopTrackGroup(void)
{
    func_02033b5c(TRACK_GROUP, 0);
}

void Story_FadeTrack(void)
{
    func_02033b5c(data_ov031_021bcb24.track, TRACK_FADE_FRAMES);
}

void Story_FadeTrackOver(s32 frames)
{
    func_02033b5c(data_ov031_021bcb24.track, frames);
}

void Story_SetTrackLevel(s32 track, s32 level)
{
    func_02035d38_unk(track, level, 0);
}

void Story_PlayCue(s32 cue)
{
    func_02034b80(cue, -1, 0, 1);
    ApplyDefaults(cue);
}

// Command 0x981 supplies a value, but the library receives the whole group.
void Story_StopCueGroup(s32 unused)
{
    func_02033b5c(CUE_GROUP, 0);
}

void Story_SetCueLevel(s32 cue, s32 level)
{
    func_02035d38_unk(cue, level, 0);
}

void Story_StartCue(s32 cue, s32 option)
{
    func_02034b80(cue, -1, option, 1);
}

void Story_StopCue(s32 cue, s32 frames)
{
    func_02033b5c(cue, frames);
}

void Story_SetCueParameter(s32 cue, u8 value)
{
    func_02035fc0(cue, value, 0);
}

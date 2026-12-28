#ifndef SOUND_H
#define SOUND_H

#include "types.h"

typedef struct {
    /* 0x00 */ s32 cue;
    /* 0x04 */ s32 frames;
} SoundTimer;

extern SoundTimer gSoundTimer;
extern u8 gSoundWork[0x55730];

// ARM library entry used for both timed cues and save errors.
void func_02033b5c(s32 cue, s32 arg1);
// Shared by card pages, story cues and memory tile movement.
s32 func_02034b80(s32 cue, s32 channel, s32 arg2, s32 arg3);

void Sound_Init(void);
void Sound_Shutdown(void);
void Sound_Update(void);
void Sound_ResetTimer(void);
void Sound_StartTimer(s32 frames);
s32 Sound_PollTimer(void);

#endif // SOUND_H

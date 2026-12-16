#ifndef SOUND_H
#define SOUND_H

#include "types.h"

typedef struct {
    /* 0x00 */ s32 cue;
    /* 0x04 */ s32 frames;
} SoundTimer;

extern SoundTimer gSoundTimer;
extern u8 gSoundWork[0x55730];

void Sound_Init(void);
void Sound_Shutdown(void);
void Sound_Update(void);
void Sound_ResetTimer(void);
void Sound_StartTimer(s32 frames);
s32 Sound_PollTimer(void);

#endif // SOUND_H

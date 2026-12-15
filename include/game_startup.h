#ifndef GAME_STARTUP_H
#define GAME_STARTUP_H

#include "types.h"

void Game_EnableInterrupts(void);
void Game_DisableInterrupts(void);
void *Game_AllocCallback(s32 size);
void Game_FreeCallback(void *ptr);
BOOL DuelRecords_HasRequiredResults(void);
s32 DuelRecords_GetCurrentResult(void);
void Game_RequestPostDuelTransition(void);
void Game_Init(void);
void Game_HandleVBlank(void);

#endif // GAME_STARTUP_H

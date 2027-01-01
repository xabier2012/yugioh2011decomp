#ifndef OV032_RACE_MENU_H
#define OV032_RACE_MENU_H

#include "types.h"

typedef struct {
    /* 0x00 */ s32 unk_00;
    /* 0x04 */ BOOL startRace;
    /* 0x08 */ BOOL openEquipment;
    /* 0x0C */ u8 unk_0C[8];
    /* 0x14 */ BOOL openRecords;
} RaceMenuRequests;

typedef struct {
    /* 0x00 */ u8 unk_00[0x50];
    /* 0x50 */ s32 state;
    /* 0x54 */ u8 unk_54[0x10];
    /* 0x64 */ BOOL unk_64;
    /* 0x68 */ s32 unk_68;
    /* 0x6C */ s32 row;
    /* 0x70 */ u8 unk_70[8];
    /* 0x78 */ s32 page;
    /* 0x7C */ s32 counter;
    /* 0x80 */ BOOL unk_80;
    /* 0x84 */ s32 selected[5];
    /* 0x98 */ BOOL done;
    /* 0x9C */ BOOL changed;
    /* 0xA0 */ s32 delay;
} RaceMenuInput;

extern RaceMenuRequests gRaceMenuRequests;

BOOL RaceMenu_HandleInput(RaceMenuInput *menu);
void RaceMenu_RequestStart(void);
void RaceMenu_RequestEquipment(void);
void RaceMenu_RequestRecords(void);
s32 RaceMenu_Update(void);

#endif // OV032_RACE_MENU_H

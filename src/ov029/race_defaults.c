// The race overlay also uses this block as a base for tables that follow it.
#include "types.h"

#define BETA_FRAME_I 4
#define SIDE_ARMOR_I 4

// Pitch units at speed 30. The player on course 5 uses a separate calculation.
#define RACE_SPEED_PITCH_SCALE 5000

typedef struct {
    /* 0x00 */ const char *radarName;
    /* 0x04 */ s32 speedPitchScale;
    /* 0x08 */ u8 frame;
    /* 0x09 */ u8 engine;
    /* 0x0A */ u8 controller;
    /* 0x0B */ u8 part3;
    /* 0x0C */ u8 side;
    /* 0x0D */ u8 part5;
    /* 0x0E */ u8 chip;
    /* 0x0F */ u8 colors[3];
    /* 0x12 */ u8 unk_12[2];
} RaceDefaults;

extern char data_ov029_021798a0[];

// Keep the 0x14-byte layout. The story loaner replaces seven parts and three colors.
RaceDefaults gRaceDefaults = {
    data_ov029_021798a0,
    RACE_SPEED_PITCH_SCALE,
    BETA_FRAME_I,
    1, // engine
    1, // controller
    0,
    0, // side
    0,
    0, // chip
    {0, 0, 0},
    {0, 0},
};

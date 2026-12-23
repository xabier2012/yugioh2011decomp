#ifndef SCRIPT_H
#define SCRIPT_H

// Types and functions shared by the script files: the script contexts
// (src/main/script.c), the interpreter (src/main/script_interp.c), the queue of
// resource loads it feeds (src/main/script_load.c) and the camera objects
// (src/main/script_camera_pool.c).

#include "display_target.h"
#include "fx.h"
#include "types.h"

// A script is a list of u32 words. The top byte of a command word is its opcode; the rest of the
// word and the words after it are its operands. The opcodes below are the ones whose effect is
// known from the code that runs them; the others are still written as numbers in the `switch`
// that handles them.
#define SCRIPT_OPCODE(word) ((word) >> 24)

#define SCRIPT_MAX_CONTEXTS 8  // scripts running at once
#define SCRIPT_MAX_OBJECTS 162 // objects of one script

// The kinds of object a script creates (the second word of each pair of its object list). Every
// kind starts with a ScriptObject and adds its own commands to the common ones.
enum {
    SCRIPT_OBJECT_BASE,      // ScriptObject: only the common commands
    SCRIPT_OBJECT_CAMERA,    // ScriptCamera
    SCRIPT_OBJECT_LIGHTS,    // ScriptLights
    SCRIPT_OBJECT_OBJ3D,     // ScriptObj3d
    SCRIPT_OBJECT_BG,        // ScriptBg
    SCRIPT_OBJECT_SPRITE,    // ScriptSprite
    SCRIPT_OBJECT_SCREEN_FX, // ScriptScreenFx
    SCRIPT_OBJECT_TYPE_COUNT
};

// Commands of every object (ScriptObject_Run).
enum {
    SCRIPT_CMD_EOF = 0x00,            // end of the script data
    SCRIPT_CMD_CALL = 0x10,           // jumps to word 1, keeping the next command on the return stack
    SCRIPT_CMD_RETURN = 0x11,         // goes back to the last command kept by SCRIPT_CMD_CALL
    SCRIPT_CMD_NOP = 0x12,            // evaluates its operand and goes on
    SCRIPT_CMD_END = 0xF0,            // the object stays here; also ends the object list
    SCRIPT_CMD_OBJECTS = 0xF1,        // starts the object list: pairs of {argument, type} words
    SCRIPT_CMD_WAIT = 0xF2,           // waits until the object has stood still for N frames
    SCRIPT_CMD_SET_VAR = 0xF5,        // variable = the low 16 bits of the command
    SCRIPT_CMD_COPY_VAR = 0xF6,       // variable = variable
    SCRIPT_CMD_CALC = 0xF7,           // variable = variable <op> operand (ScriptObject_Calculate)
    SCRIPT_CMD_JUMP = 0xF8,           // jumps to word 1
    SCRIPT_CMD_SWITCH = 0xF9,         // jumps, calls or replaces the script through a table
    SCRIPT_CMD_WAIT_UNTIL = 0xFA,     // waits until a condition holds (ScriptObject_TestCondition)
    SCRIPT_CMD_JUMP_IF = 0xFB,        // jumps to word 2 if a condition holds; else waits, up to a timeout
    SCRIPT_CMD_TRIGGER = 0xFC,        // registers itself as a trigger: {condition, value, target}
    SCRIPT_CMD_CLEAR_TRIGGERS = 0xFD, // forgets the object's triggers
    SCRIPT_CMD_REPLACE = 0xFE,        // replaces the context's script with the one at word 1
    SCRIPT_CMD_REQUEST = 0xFF         // asks the context to stop (0), pause (1) or resume (2)
};

// Commands of a ScriptCamera (ScriptCamera_Run).
enum {
    SCRIPT_CAMERA_CMD_RESET = 0x20,
    SCRIPT_CAMERA_CMD_STOP = 0x21,
    SCRIPT_CAMERA_CMD_DEFAULT_VIEW = 0x22, // from (0, 1, 1) at the origin, +y up
    SCRIPT_CAMERA_CMD_SET_POS = 0x23,
    SCRIPT_CAMERA_CMD_MOVE_POS = 0x24,
    SCRIPT_CAMERA_CMD_SET_TARGET = 0x25,
    SCRIPT_CAMERA_CMD_MOVE_TARGET = 0x26,
    SCRIPT_CAMERA_CMD_SHAKE = 0x27, // moves the offset, which ends back at 0
    SCRIPT_CAMERA_CMD_SET_BG0_VISIBLE = 0x28,
    SCRIPT_CAMERA_CMD_SET_BG0_PRIORITY = 0x29,
    SCRIPT_CAMERA_CMD_SET_CLEAR_COLOR = 0x2A
};

// Commands of a ScriptLights (ScriptLights_Run).
enum {
    SCRIPT_LIGHTS_CMD_RESET = 0x30,
    SCRIPT_LIGHTS_CMD_SET_DIR = 0x31,
    SCRIPT_LIGHTS_CMD_SET_COLOR = 0x32
};

// Commands of a ScriptObj3d (ScriptObj3d_Run).
enum {
    SCRIPT_OBJ3D_CMD_SET_POLYGON = 0x40,        // becomes a polygon list, from a table of descriptions
    SCRIPT_OBJ3D_CMD_SET_POLYGON_OFFSET = 0x41, // the same, moving its texture and palette addresses
    SCRIPT_OBJ3D_CMD_SET_MODEL = 0x42,          // becomes a model, from a table of descriptions
    SCRIPT_OBJ3D_CMD_SET_MODEL_SHARED = 0x43,   // the same, using the files of another object
    SCRIPT_OBJ3D_CMD_FREE = 0x44,               // drops the polygon list or the model
    SCRIPT_OBJ3D_CMD_SET_POS = 0x46,
    SCRIPT_OBJ3D_CMD_MOVE_POS = 0x47,
    SCRIPT_OBJ3D_CMD_MOVE_ROT = 0x48,
    SCRIPT_OBJ3D_CMD_MOVE_SCALE = 0x49,
    SCRIPT_OBJ3D_CMD_MOVE_ALPHA = 0x4A,
    SCRIPT_OBJ3D_CMD_SHAKE = 0x4B, // moves the offset, which ends back at 0
    SCRIPT_OBJ3D_CMD_MOVE_FRAME = 0x4C,
    SCRIPT_OBJ3D_CMD_SET_TEXTURE = 0x4E, // by name, and starts loading it
    SCRIPT_OBJ3D_CMD_SET_VERTICES = 0x4F,
    SCRIPT_OBJ3D_CMD_SET_TEX_COORDS = 0x50,
    SCRIPT_OBJ3D_CMD_SET_COLOR = 0x51, // diffuse, ambient, specular or emission
    SCRIPT_OBJ3D_CMD_SET_USE_LIGHT_MASK = 0x59,
    SCRIPT_OBJ3D_CMD_SET_LIGHT = 0x5A,
    SCRIPT_OBJ3D_CMD_SET_ANIM_FRAME = 0x62,
    SCRIPT_OBJ3D_CMD_LOAD_ANIMS = 0x63,
    SCRIPT_OBJ3D_CMD_FREE_ANIMS = 0x64,
    SCRIPT_OBJ3D_CMD_SET_TEXTURE_DESC = 0x65, // texture format and size, from a polygon description
    SCRIPT_OBJ3D_CMD_SET_TEX_ADDR = 0x66,
    SCRIPT_OBJ3D_CMD_SET_PAL_ADDR = 0x67,
    SCRIPT_OBJ3D_CMD_SET_POLYGON_ID_RANGES = 0x6C,
    SCRIPT_OBJ3D_CMD_SET_POLYGON_ID = 0x6D,
    SCRIPT_OBJ3D_CMD_WAIT_LOADED = 0x71,
    SCRIPT_OBJ3D_CMD_SET_POLYGON_VARS = 0x73, // like SET_POLYGON, with the addresses in variables
    SCRIPT_OBJ3D_CMD_SET_HEAP = 0x75,
    SCRIPT_OBJ3D_CMD_SET_TEX_FORMAT = 0x76
};

// Commands of a ScriptBg (ScriptBg_Run).
enum {
    SCRIPT_BG_CMD_SET_IMAGE = 0x4E,
    SCRIPT_BG_CMD_SKIP = 0x6E,
    SCRIPT_BG_CMD_FILL_PALETTE = 0x6F,
    SCRIPT_BG_CMD_BRIGHTNESS = 0x70,
    SCRIPT_BG_CMD_WAIT_LOADED = 0x71,
    SCRIPT_BG_CMD_CONFIGURE = 0x80,
    SCRIPT_BG_CMD_CONFIGURE_AT = 0x81,
    SCRIPT_BG_CMD_SET_OFFSETS = 0x82,
    SCRIPT_BG_CMD_RELEASE = 0x83,
    SCRIPT_BG_CMD_SET_LAYER = 0x84,
    SCRIPT_BG_CMD_SET_VISIBLE = 0x85,
    SCRIPT_BG_CMD_SET_POS = 0x86,
    SCRIPT_BG_CMD_MOVE_POS = 0x87,
    SCRIPT_BG_CMD_SET_PRIORITY = 0x88
};

// Commands of a ScriptSprite (ScriptSprite_Run).
enum {
    SCRIPT_SPRITE_CMD_SET_IMAGE = 0x4E,
    SCRIPT_SPRITE_CMD_SKIP = 0x6E,
    SCRIPT_SPRITE_CMD_FILL_PALETTE = 0x6F,
    SCRIPT_SPRITE_CMD_BRIGHTNESS = 0x70,
    SCRIPT_SPRITE_CMD_WAIT_LOADED = 0x71,
    SCRIPT_SPRITE_CMD_CONFIGURE_OBJ = 0x90,
    SCRIPT_SPRITE_CMD_CONFIGURE_OBJ_AT = 0x91,
    SCRIPT_SPRITE_CMD_CONFIGURE_CELLS = 0x92,
    SCRIPT_SPRITE_CMD_CONFIGURE_CELLS_AT = 0x93,
    SCRIPT_SPRITE_CMD_SHARE_CELLS = 0x94,
    SCRIPT_SPRITE_CMD_SET_OFFSETS = 0x95,
    SCRIPT_SPRITE_CMD_RELEASE = 0x96,
    SCRIPT_SPRITE_CMD_SET_SCREEN = 0x97,
    SCRIPT_SPRITE_CMD_SET_VISIBLE = 0x98,
    SCRIPT_SPRITE_CMD_SET_POS = 0x99,
    SCRIPT_SPRITE_CMD_MOVE_POS = 0x9A,
    SCRIPT_SPRITE_CMD_SET_PRIORITY = 0x9B,
    SCRIPT_SPRITE_CMD_SET_TRANSLUCENT = 0x9C,
    SCRIPT_SPRITE_CMD_DEFER_DRAW = 0x9D,
    SCRIPT_SPRITE_CMD_SET_CELL_PLAYBACK = 0x9E,
    SCRIPT_SPRITE_CMD_SET_CELL_MASK = 0x9F,
    SCRIPT_SPRITE_CMD_SET_FRAME = 0xA0
};

// Commands of a ScriptScreenFx (ScriptScreenFx_Run).
enum {
    SCRIPT_SCREEN_FX_CMD_MOVE_BRIGHTNESS = 0xB0,
    SCRIPT_SCREEN_FX_CMD_OPEN_WINDOW = 0xB1,
    SCRIPT_SCREEN_FX_CMD_CLOSE_WINDOW = 0xB2,
    SCRIPT_SCREEN_FX_CMD_SET_WINDOW_RECT = 0xB3,
    SCRIPT_SCREEN_FX_CMD_MOVE_WINDOW_START = 0xB4,
    SCRIPT_SCREEN_FX_CMD_MOVE_WINDOW_END = 0xB5,
    SCRIPT_SCREEN_FX_CMD_SET_WINDOW_INSIDE = 0xB6,
    SCRIPT_SCREEN_FX_CMD_SET_WINDOW_OUTSIDE = 0xB7,
    SCRIPT_SCREEN_FX_CMD_MOVE_BLEND = 0xB8,
    SCRIPT_SCREEN_FX_CMD_SET_BLEND_TARGETS = 0xB9,
    SCRIPT_SCREEN_FX_CMD_SET_BLEND_MODE = 0xBA
};

// What a script can ask of its context (ScriptContext.requests, Script_Request).
#define SCRIPT_REQUEST_STOP 1
#define SCRIPT_REQUEST_PAUSE 2
#define SCRIPT_REQUEST_RESUME 4
#define SCRIPT_REQUEST_RESTARTED 8 // the script was replaced: its objects are new

// ScriptScreenFx.mode
enum {
    SCRIPT_SCREEN_FX_MODE_NONE,
    SCRIPT_SCREEN_FX_MODE_BRIGHTNESS,
    SCRIPT_SCREEN_FX_MODE_WINDOW,
    SCRIPT_SCREEN_FX_MODE_BLEND
};

// A value moved by script commands: three components eased towards a target over some
// frames. While a move runs, it holds a data slot with the start frame as its id.
typedef struct {
    /* 0x0 */ VecFx32 value;
    /* 0xC */ s16 slot;  // -1: none
    /* 0xE */ s8 interp; // index into sScriptInterpFuncs; 1 also ends the move at 0
    /* 0xF */ u8 active : 1;
} ScriptTrack;

typedef struct {
    /* 0x00 */ u32 unk_00;
    /* 0x04 */ u32 unk_04;
    /* 0x08 */ u32 *target;
} ScriptTrigger;

// The base object (SCRIPT_OBJECT_BASE; created by ScriptObject_Create, run by ScriptObject_Run)
// and the first part of every other kind of object.
typedef struct {
    /* 0x00 */ u32 *pc;
    /* 0x04 */ s32 idleFrames;
    /* 0x08 */ s16 vars[0x20]; // variables 0x20-0x3F
    /* 0x48 */ ScriptTrigger *triggers[4];
    /* 0x58 */ u32 *returnStack[4];
} ScriptObject; // size 0x68

typedef struct {
    /* 0x00 */ s32 id; // -1 when free
    /* 0x04 */ u32 data[3];
} ScriptSlot;

// A queued load. type 0: a card or monster picture picked by the path ("/card16/1234...");
// 1, 2: a file whose handle goes to target->handle; 3: like 2, with the callback on cancel;
// 4: callbackArg is a {size at +8, data at +0xC} block uploaded to the extended OBJ palettes of
//    the sub screen (GXS_LoadOBJExtPltt).
typedef struct {
    /* 0x00 */ s32 type;
    /* 0x04 */ char path[0x20];
    /* 0x24 */ s32 textureOffset;
    /* 0x28 */ s32 paletteOffset;
    /* 0x2C */ ScriptLoadTarget *target;
    /* 0x30 */ void (*callback)(void *arg);
    /* 0x34 */ void *callbackArg;
    /* 0x38 */ void *handle;
} ScriptLoadRequest; // size 0x3C

typedef struct {
    /* 0x0 */ s32 by;
    /* 0x4 */ void *key;
    /* 0x8 */ s32 what;
} ScriptLoadCancel;

typedef struct {
    /* 0x0000 */ s32 frame;
    /* 0x0004 */ u32 seed;
    /* 0x0008 */ s16 vars[0x20]; // variables 0x00-0x1F
    /* 0x0048 */ ScriptSlot slots[0x100];
    /* 0x1048 */ ScriptObject objs[1]; // sScriptDefaultInitArgs[0] objects (1)
    /* 0x10B0 */ s32 objCount;
    /* 0x10B4 */ u32 words[0x80]; // includes image names used by command 0x4E
    /* 0x12B4 */ ScriptLoadRequest requests[0x90]; // ring buffer
    /* 0x3474 */ s16 requestTail; // next entry to fill
    /* 0x3476 */ s16 requestHead; // next entry to run
    /* 0x3478 */ MtxFx43 cameraRotation; // saved by ScriptCamera_Draw
} ScriptState; // size 0x34A8

extern ScriptState sScriptState;

// A camera (SCRIPT_OBJECT_CAMERA): a ScriptObject with its own commands (0x20-0x2C,
// SCRIPT_CAMERA_CMD_*). It looks from pos + offset at target + offset; moves of the offset end back
// at 0. The 3D engine draws on BG0 of the main screen.
typedef struct {
    /* 0x00 */ ScriptObject base;
    /* 0x68 */ VecFx32 pos;
    /* 0x74 */ VecFx32 target;
    /* 0x80 */ VecFx32 up;
    /* 0x8C */ VecFx32 offset;
    /* 0x98 */ ScriptTrack tracks[3]; // moves of pos, target and offset
    /* 0xC8 */ s16 bg0Priority;
    /* 0xCA */ s16 clearAlpha;
    /* 0xCC */ u16 clearColor; // BGR555
    /* 0xCE */ u16 active : 1;
    /* 0xCE */ u16 bg0Visible : 1;
} ScriptCamera; // size 0xD0

typedef struct {
    /* 0x0 */ VecFx16 dir; // normalized
    /* 0x6 */ u16 color; // BGR555
} ScriptLight;

// The four 3D lights (SCRIPT_OBJECT_LIGHTS): a ScriptObject with its own commands (0x30-0x32,
// SCRIPT_LIGHTS_CMD_*).
typedef struct {
    /* 0x00 */ ScriptObject base;
    /* 0x68 */ ScriptLight lights[4];
} ScriptLights; // size 0x88

// How a polygon object (see ScriptObj3d) is built: a list of triangles or quads with an
// optional texture, loaded by name. The scripts keep tables of these (0x2C bytes each).
typedef struct {
    /* 0x00 */ s16 primType;  // 0: triangles, 1: quads
    /* 0x02 */ s16 primCount;
    /* 0x04 */ VecFx16 *vertices; // 3 or 4 per primitive
    /* 0x08 */ s16 (*texCoords)[2];
    /* 0x0C */ char *texName;    // NULL: no texture
    /* 0x10 */ u8 texFormat;
    /* 0x11 */ u8 texSizeS;
    /* 0x12 */ u8 texSizeT;
    /* 0x13 */ u8 texFlags; // bit 0: color 0 is transparent
    /* 0x14 */ s32 texAddr; // in texture VRAM
    /* 0x18 */ s32 palAddr; // in palette VRAM
    /* 0x1C */ VecFx32 pos;
    /* 0x28 */ u32 unk_28;
} ScriptPolygonDesc; // size 0x2C

// How a model object is built: a model file and its animations, loaded by name.
typedef struct {
    /* 0x00 */ char *dir;  // "/monmodel/..." for the monster models
    /* 0x04 */ char *name; // of the files inside the archive: "<name>_mdlanm.bin", ...
    /* 0x08 */ VecFx32 pos;
    /* 0x14 */ u32 flags;
} ScriptModelDesc; // size 0x18

// The loaded model of a 3D object (see ScriptObj3d_SetModel). Only the fields the script objects use.
typedef struct {
    /* 0x000 */ u8 unk_000[0x34];
    /* 0x034 */ VecFx32 pos;
    /* 0x040 */ u16 rot[3];
    /* 0x046 */ u8 unk_046[2];
    /* 0x048 */ VecFx32 scale;
    /* 0x054 */ u8 unk_054[0xC];
    /* 0x060 */ u32 unk_060_0 : 1;
    /* 0x060 */ u32 busy : 1;
    /* 0x060 */ u32 unk_060_2 : 2;
    /* 0x060 */ u32 unk_060_4 : 1;
    /* 0x060 */ u32 unk_060_5 : 1;
    /* 0x060 */ u32 translucent : 1; // alpha below 31
    /* 0x060 */ u32 useLightMask : 1;
    /* 0x060 */ u32 farPlane : 1;
    /* 0x060 */ u32 unk_060_9 : 4;
    /* 0x060 */ u32 unk_060_13 : 1;
    /* 0x060 */ u32 unk_060_14 : 3;
    /* 0x060 */ u32 unk_060_17 : 1;
    /* 0x060 */ u32 lightMask : 4;
    /* 0x064 */ u16 unk_064;
    /* 0x066 */ u8 unk_066[0x16];
    /* 0x07C */ u32 alpha : 5;
    /* 0x07C */ u32 polygonId : 6;
    /* 0x07C */ u32 unk_07C_11 : 10;
    /* 0x07C */ u32 unk_07C_21 : 4;
    /* 0x07C */ u32 unk_07C_25 : 1;
    /* 0x07C */ u32 unk_07C_26 : 3;
    /* 0x07C */ u32 unk_07C_29 : 1;
    /* 0x07C */ u32 unk_07C_30 : 1;
    /* 0x080 */ void *unk_080; // from "<name>_mdlanm.bin", freed with func_01ffa630
    /* 0x084 */ u8 unk_084[4];
    /* 0x088 */ void *unk_088; // from "<name>_texanm.bin", freed with func_01ffa6f0
    /* 0x08C */ void *unk_08C;
    /* 0x090 */ void *unk_090; // from "<name>_matanm.bin"
    /* 0x094 */ void *unk_094;
    /* 0x098 */ u8 unk_098[8];
    /* 0x0A0 */ void *unk_0A0; // from "<name>_texptn.bin"
    /* 0x0A4 */ void *unk_0A4; // from "<name>_visanm.bin"
    /* 0x0A8 */ void *unk_0A8;
    /* 0x0AC */ u8 unk_0AC[0x1D8];
    /* 0x284 */ s16 unk_284;
} Model;

// The loaded files and the render object of a model object (ScriptObj3d_SetModel, freed by
// ScriptObj3d_FreeModel).
typedef struct {
    /* 0x00 */ void *modelFile;
    /* 0x04 */ void *texFiles[2];
    /* 0x0C */ void *mdlFile; // "<name>_mdl.bin" inside the model file
    /* 0x10 */ Model *renderObj;
    /* 0x14 */ s16 sharedIndex; // of the ScriptObj3d whose files it uses
    /* 0x16 */ u8 shared : 1;
    /* 0x17 */ u8 anims;
} ScriptModelRes; // size 0x18

// A 3D object (SCRIPT_OBJECT_OBJ3D): a ScriptObject with its own commands (0x40-0x76,
// SCRIPT_OBJ3D_CMD_*). It is either a polygon list (isPolygon) or a model.
typedef struct {
    /* 0x000 */ ScriptObject base;
    union {
        struct {
            /* 0x068 */ ScriptPolygonDesc desc;
            /* 0x094 */ u16 diffuse; // BGR555
            /* 0x096 */ u16 ambient;
            /* 0x098 */ u16 specular;
            /* 0x09A */ u16 emission;
        } poly;
        struct {
            /* 0x068 */ ScriptModelDesc desc;
            /* 0x080 */ ScriptModelRes res;
        } model;
    } u;
    /* 0x09C */ VecFx32 pos;
    /* 0x0A8 */ VecFx32 rot;
    /* 0x0B4 */ VecFx32 scale;
    /* 0x0C0 */ VecFx32 alpha; // x only, 1.27.4
    /* 0x0CC */ VecFx32 offset;
    /* 0x0D8 */ VecFx32 frame; // x only, 1.27.4
    /* 0x0E4 */ ScriptTrack tracks[6]; // moves of pos, rot, scale, alpha, offset, frame
    /* 0x144 */ u32 unk_144;
    /* 0x148 */ u32 unk_148;
    /* 0x14C */ u32 unk_14C;
    /* 0x150 */ s16 lastFrame;
    /* 0x152 */ s16 polygonIdMode; // 0: id 0; 1: next of range 1; 2: range 2 + polygonId
    /* 0x154 */ s16 polygonId;
    /* 0x156 */ s16 unk_156;
    /* 0x158 */ u16 active : 1;
    /* 0x158 */ u16 unk_158_1 : 1;
    /* 0x158 */ u16 isPolygon : 1;
    /* 0x158 */ u16 unk_158_3 : 1;
    /* 0x158 */ u16 unk_158_4 : 1;
    /* 0x158 */ u16 unk_158_5 : 1;
    /* 0x158 */ u16 unk_158_6 : 1;
    /* 0x158 */ u16 unk_158_7 : 1;
    /* 0x158 */ u16 unk_158_8 : 1;
    /* 0x158 */ u16 unk_158_9 : 1;
    /* 0x158 */ u16 useLightMask : 1;
    /* 0x158 */ u16 unk_158_11 : 1;
    /* 0x158 */ u16 texLoading : 1;
    /* 0x15A */ u16 lightMask : 4;
} ScriptObj3d; // size 0x15C

// Script layers omit the two OBJ entries in the DISPLAY_* numbering.
enum {
    SCRIPT_BG_MAIN_0,
    SCRIPT_BG_MAIN_1,
    SCRIPT_BG_MAIN_2,
    SCRIPT_BG_MAIN_3,
    SCRIPT_BG_SUB_0,
    SCRIPT_BG_SUB_1,
    SCRIPT_BG_SUB_2,
    SCRIPT_BG_SUB_3
};

#define SCRIPT_BG_EXTENDED_PALETTE 1
#define SCRIPT_BG_USE_CHAR_BLOCK 2
#define SCRIPT_BG_SKIP_TILES 4
#define SCRIPT_BG_SKIP_PALETTE 8

typedef struct {
    /* 0x00 */ const char *prefix;
    /* 0x04 */ const char *name;
    /* 0x08 */ u8 color256;
    /* 0x09 */ u8 size;
    /* 0x0A */ u8 unk_0A[2];
    /* 0x0C */ s32 charOffset;
    /* 0x10 */ s32 paletteOffset;
    /* 0x14 */ VecFx32 pos;
    /* 0x20 */ u32 flags;
} ScriptBgDesc; // size 0x24

// A scrolling background (SCRIPT_OBJECT_BG) on either 2D engine.
typedef struct {
    /* 0x00 */ ScriptObject base;
    /* 0x68 */ ScriptBgDesc desc;
    /* 0x8C */ const ScriptBgDesc *source;
    /* 0x90 */ ScriptLoadTarget target;
    /* 0xB8 */ VecFx32 pos;
    /* 0xC4 */ ScriptTrack track;
    /* 0xD4 */ u16 *palette;
    /* 0xD8 */ s16 layer;
    /* 0xDA */ s16 priority;
    /* 0xDC */ s16 brightness;
    /* 0xDE */ s16 duration;
    /* 0xE0 */ s16 frame;
    /* 0xE2 */ u16 active : 1;
    /* 0xE2 */ u16 visible : 1;
    /* 0xE2 */ u16 configured : 1;
    /* 0xE2 */ u16 pulsing : 1;
    /* 0xE2 */ u16 loading : 1;
} ScriptBg; // size 0xE4

// A 2D screen effect (SCRIPT_OBJECT_SCREEN_FX): a ScriptObject with its own commands (0xB0-0xBA,
// SCRIPT_SCREEN_FX_CMD_*) that sets, depending on `mode`, the master brightness of both screens, a
// window of one screen, or the color blending of one screen. Values are 1.27.4 fixed point.
typedef struct {
    /* 0x00 */ ScriptObject base;
    /* 0x68 */ VecFx32 brightness; // x: main screen, y: sub screen
    /* 0x74 */ VecFx32 winStart;   // x, y: left and top of the window
    /* 0x80 */ VecFx32 winEnd;     // x, y: right and bottom
    /* 0x8C */ VecFx32 blend;      // x, y: blend coefficients of the two targets; z: brightness
    /* 0x98 */ ScriptTrack tracks[4]; // moves of brightness, winStart, winEnd and blend
    /* 0xD8 */ s32 mode;          // SCRIPT_SCREEN_FX_MODE_*
    /* 0xDC */ s16 window;        // 0, 1: window 0 or 1 of the main screen; 2, 3: of the sub screen
    /* 0xDE */ u16 winInside;     // layers shown inside the window (bits 0-5)
    /* 0xE0 */ u16 winOutside;    // layers shown outside it
    /* 0xE2 */ s16 blendScreen;   // 0: main, 1: sub
    /* 0xE4 */ u16 blendTargets1; // first target layers
    /* 0xE6 */ u16 blendTargets2; // second target layers
    /* 0xE8 */ s16 blendMode;     // 0: alpha blending; 1: alpha blending with brightness
    /* 0xEA */ u16 active : 1;
    /* 0xEA */ u16 winEnabled : 1; // the window has an area
} ScriptScreenFx; // size 0xEC

// One object of a script context: its type (0-6), the object and the word it was created from.
typedef struct {
    /* 0x00 */ s32 type;
    /* 0x04 */ void *obj;
    /* 0x08 */ u32 arg;
} ScriptEntry;

// A script context: one running script and its objects.
typedef struct {
    /* 0x000 */ u32 paused : 1;
    /* 0x000 */ u32 unk_000_1 : 1;
    /* 0x004 */ u32 *script;
    /* 0x008 */ u32 requests; // SCRIPT_REQUEST_*
    /* 0x00C */ void (*callback)(void *arg);
    /* 0x010 */ void *callbackArg;
    /* 0x014 */ s32 entryCount;
    /* 0x018 */ ScriptEntry entries[SCRIPT_MAX_OBJECTS];
} ScriptContext; // size 0x7B0

// script.c
enum {
    SCRIPT_OPTION_MANAGE_SPRITES,
    SCRIPT_OPTION_SKIP_3D,
    SCRIPT_OPTION_SKIP_2D,
    SCRIPT_OPTION_COUNT
};

BOOL Script_SetOption(s32 index, void *value);
void *Script_GetOption(s32 index);
BOOL Script_Replace(ScriptContext *elem, u32 *script);
BOOL Script_Request(u32 requests);
ScriptContext *Script_GetCurrent(void);
void *Script_GetObject(ScriptContext *elem, s32 type, s32 nth);

// script_interp.c
BOOL ScriptState_Init(s32 objCount);
BOOL ScriptObject_DeleteAll(void);
BOOL ScriptState_AdvanceFrame(void);
BOOL func_02024ec0(void);
ScriptObject *ScriptObject_Create(u32 *pc);
BOOL ScriptObject_Delete(ScriptObject *obj);
BOOL ScriptObject_Run(ScriptObject *obj);
BOOL ScriptObject_SetVar(ScriptObject *obj, s32 index, s16 value);
s16 ScriptObject_GetVar(ScriptObject *obj, s32 index);
BOOL ScriptObject_Calculate(ScriptObject *obj, s32 op, s32 dest, s32 value);
BOOL ScriptObject_TestCondition(ScriptObject *obj, u8 cond, u8 index, s16 value);
s32 ScriptObject_GetOperand(ScriptObject *obj, s32 kind, s32 value);
u32 ScriptState_Random(void);
BOOL ScriptSlot_Free(s32 slot);
BOOL ScriptTrack_RunCommand(ScriptObject *obj, ScriptTrack *track, VecFx32 *out);
BOOL ScriptTrack_Update(ScriptObject *obj, ScriptTrack *track, VecFx32 *out);
s32 ScriptState_GetFrame(void);
BOOL ScriptState_SetVar(s32 index, s16 value);
BOOL ScriptState_SetWord(s32 index, u32 value);
u32 ScriptState_GetWord(s32 index);
BOOL ScriptLoad_Cancel(ScriptLoadCancel *cancel);
BOOL ScriptLoad_Queue(ScriptLoadRequest *request);

// script_load.c
enum {
    SCRIPT_LOAD_AND_APPLY,
    SCRIPT_LOAD_ONLY,
    SCRIPT_APPLY_ONLY,
};

BOOL ScriptLoad_RunNext(s32 mode);
BOOL ScriptLoad_Flush(void);
BOOL ScriptState_SetCameraRotation(MtxFx43 *src);

// script_camera_pool.c
BOOL ScriptCamera_InitPool(s32 count);
BOOL ScriptCamera_FreePool(void);
ScriptCamera *ScriptCamera_Create(u32 arg);
BOOL ScriptCamera_Delete(ScriptCamera *cam);
BOOL ScriptCamera_Run(ScriptCamera *cam);
BOOL ScriptCamera_Draw(ScriptCamera *cam);
BOOL ScriptCamera_GetVectors(ScriptCamera *cam, VecFx32 *pos, VecFx32 *target, VecFx32 *up);
BOOL ScriptCamera_Reset(ScriptCamera *cam);
BOOL ScriptCamera_Stop(ScriptCamera *cam);
BOOL ScriptCamera_UpdateBg0Visibility(ScriptCamera *cam);
BOOL ScriptCamera_UpdateBg0Priority(ScriptCamera *cam);

// script_lights.c
BOOL ScriptLights_InitPool(s32 count);
BOOL ScriptLights_FreePool(void);
ScriptLights *ScriptLights_Create(u32 arg);
BOOL ScriptLights_Delete(ScriptLights *lights);
BOOL ScriptLights_Run(ScriptLights *lights);
BOOL ScriptLights_Draw(ScriptLights *lights);
BOOL ScriptLights_Reset(ScriptLights *lights);

// script_obj3d.c
BOOL ScriptObj3d_InitPool(s32 count);
BOOL ScriptObj3d_FreePool(void);
BOOL ScriptObj3d_BeginDraw(void);
ScriptObj3d *ScriptObj3d_Create(u32 arg);
BOOL ScriptObj3d_Delete(ScriptObj3d *obj);
BOOL ScriptObj3d_Run(ScriptObj3d *obj);
BOOL ScriptObj3d_Draw(ScriptObj3d *obj);
BOOL ScriptObj3d_IsLoading(ScriptObj3d *obj);
BOOL ScriptObj3d_SetPolygon(ScriptObj3d *obj, ScriptPolygonDesc *desc);

// Script backgrounds (type 4)
BOOL ScriptBg_InitPool(s32 count);
BOOL ScriptBg_FreePool(void);
ScriptBg *ScriptBg_Create(u32 arg);
BOOL ScriptBg_Delete(ScriptBg *obj);
BOOL ScriptBg_Run(ScriptBg *obj);
BOOL ScriptBg_Draw(ScriptBg *obj);
BOOL ScriptBg_Configure(ScriptBg *obj, const ScriptBgDesc *desc);
BOOL ScriptBg_Release(ScriptBg *obj);
BOOL ScriptBg_QueueLoad(ScriptBg *obj);
void ScriptBg_FinishLoad(void *arg);
BOOL ScriptBg_ApplyVisibility(ScriptBg *obj);
BOOL ScriptBg_ApplyPriority(ScriptBg *obj);
BOOL ScriptBg_LoadPalette(ScriptBg *obj, const u16 *colors, s32 offset, u32 size);
BOOL ScriptBg_SetBrightness(ScriptBg *obj, s32 brightness, s32 duration);
BOOL ScriptBg_UpdatePalette(ScriptBg *obj);

// script_screen_fx.c
BOOL ScriptScreenFx_InitPool(s32 count);
BOOL ScriptScreenFx_FreePool(void);
ScriptScreenFx *ScriptScreenFx_Create(u32 arg);
BOOL ScriptScreenFx_Delete(ScriptScreenFx *obj);
BOOL ScriptScreenFx_Run(ScriptScreenFx *obj);
BOOL ScriptScreenFx_Draw(ScriptScreenFx *obj);

#endif // SCRIPT_H

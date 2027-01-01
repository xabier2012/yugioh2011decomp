#ifndef VARIABLES_H
#define VARIABLES_H

// Data that no decompiled file defines yet and that more than one source file uses, with its
// type. One definition of the struct, here, instead of a partial copy in each file.
// A declaration moves to its own file's header when that file is decompiled.
// Sorted by address.

#include "deck.h"
#include "link_adhoc.h"
#include "overlay.h"
#include "ov003/duel_card_registry.h"
#include "ov003/duel_field_resolver.h"
#include "ov003/duel_last_turn.h"
#include "ov005/duel_ai_effect.h"
#include "ov031/story_actor.h"
#include "save.h"
#include "task.h"
#include "types.h"

#define DUEL_NAME_LENGTH 56

// Command 0xA81 copies the low bits of four consecutive halfwords here.
typedef struct {
    /* 0x00 */ u32 unk_00 : 9;
    /* 0x00 */ u32 option1 : 1;
    /* 0x00 */ u32 option2 : 1;
    /* 0x00 */ u32 option3 : 1;
    /* 0x00 */ u32 option4 : 1;
} DuelOptionBits;

// One global struct. dsd gave many of its fields a `data_` symbol of their own, because the
// code reaches them through literal pool constants that point inside it (docs/dsd_fixes.md,
// fix 6): the fields used from C are folded back; the others still have their symbol, so a
// `data_` symbol a little after 0x020b878c is probably a field of this struct.
// The per-slot tables have 4 entries: inferred from the layout (with 4, each table ends exactly
// where the next field begins); the functions decompiled so far do not check the slot.
typedef struct {
    /* 0x000 */ u8 unk_000[0x50];
    /* 0x050 */ u16 previousButtons;
    /* 0x052 */ u16 heldButtons;
    /* 0x054 */ u16 pressedButtons;
    /* 0x056 */ u16 repeatButtons;
    /* 0x058 */ u8 unk_058[0x64 - 0x58];
    /* 0x064 */ s32 overlayStage;
    /* 0x068 */ u32 unk_068;
    /* 0x06C */ u32 unk_06C;
    /* 0x070 */ u32 unk_070;
    /* 0x074 */ u8 unk_074[0x7C - 0x74];
    /* 0x07C */ s32 unk_07C;
    /* 0x080 */ s32 mode; // set by the functions of src/main/duel_setup.c; meanings not known yet
    /* 0x084 */ s32 unk_084;
    /* 0x088 */ s32 unk_088;
    /* 0x08C */ u32 roundIndex;
    /* 0x090 */ u32 playerScore;
    /* 0x094 */ u32 opponentScore;
    /* 0x098 */ s32 unk_098;
    /* 0x09C */ s32 unk_09C;
    /* 0x0A0 */ s32 unk_0A0;
    /* 0x0A4 */ s32 seriesResult;
    /* 0x0A8 */ s32 duelStage;
    /* 0x0AC */ s32 unk_0AC;
    /* 0x0B0 */ s32 unk_0B0;
    /* 0x0B4 */ s32 unk_0B4;
    /* 0x0B8 */ s32 unk_0B8;
    /* 0x0BC */ s32 fourPlayers;
    /* 0x0C0 */ s32 unk_0C0;
    /* 0x0C4 */ u8 unk_0C4[0xCC - 0xC4];
    /* 0x0CC */ s32 unk_0CC;
    /* 0x0D0 */ u8 unk_0D0[8];
    /* 0x0D8 */ s32 deckParticipants[4];
    /* 0x0E8 */ s32 participantIds[4];
    /* 0x0F8 */ s8 nameLanguages[4]; // the game language when each name was set
    /* 0x0FC */ char names[4][DUEL_NAME_LENGTH + 2]; // set by DuelSetup_SetName
    /* 0x1E4 */ s8 deckNameLanguages[4];
    /* 0x1E8 */ char deckNames[4][DUEL_NAME_LENGTH + 2];
    /* 0x2D0 */ u8 unk_2D0[4];
    /* 0x2D4 */ u16 markerCids[4];
    /* 0x2DC */ u16 values[4];
    /* 0x2E4 */ u32 identities[4][3];
    /* 0x314 */ s8 teamNameLanguages[2];
    /* 0x316 */ char teamNames[2][DUEL_NAME_LENGTH + 2];
    /* 0x38A */ u8 unk_38A[2];
    /* 0x38C */ u32 appearances[4];
    /* 0x39C */ u16 facePartColors[4];
    /* 0x3A4 */ u16 thirdPartColors[4];
    /* 0x3AC */ u8 selectors[4][PROFILE_SELECTOR_COUNT];
    /* 0x41C */ u8 option0[4];
    /* 0x420 */ u8 option7[4];
    /* 0x424 */ u8 option8[4];
    /* 0x428 */ u8 option9[4];
    /* 0x42C */ u8 unk_42C[4];
    /* 0x430 */ u8 weights[4][PROFILE_WEIGHT_COUNT];
    /* 0x444 */ u8 unk_444[0x454 - 0x444];
    /* 0x454 */ s32 unk_454;
    /* 0x458 */ u8 unk_458;
    /* 0x459 */ u8 unk_459[3];
    /* 0x45C */ s32 unk_45C;
    /* 0x460 */ s32 shuffleSeed;
    /* 0x464 */ s32 playerSlot;
    /* 0x468 */ s32 slotOptions[4];
    /* 0x478 */ u8 unk_478[0x488 - 0x478];
    /* 0x488 */ s32 firstTurn; // 0 or 1 for a fixed player. Higher values can enter the order contest.
    /* 0x48C */ Deck decks[4];
    /* 0x78C */ s32 unk_78C;
    /* 0x790 */ s32 result;
    /* 0x794 */ u8 unk_794[4];
    /* 0x798 */ DuelOptionBits storyOptions;
    /* 0x79C */ u8 unk_79C[4];
    /* 0x7A0 */ BOOL animateBg3;
    /* 0x7A4 */ u32 bg3Frame;
    /* 0x7A8 */ u8 unk_7A8[2];
    /* 0x7AA */ u16 unk_7AA;
    /* 0x7AC */ s32 requestOverlay18;
    /* 0x7B0 */ u32 unk_7B0;
    /* 0x7B4 */ u8 unk_7B4[0x7C4 - 0x7B4];
    /* 0x7C4 */ s32 requestOverlay31;
    /* 0x7C8 */ u8 unk_7C8[0x7E0 - 0x7C8];
    /* 0x7E0 */ s32 pendingDownload; // slot + 1, zero for none
    /* 0x7E4 */ s32 requestOverlay21;
} DuelSetup; // at least 0x7E8 bytes

#define DISPLAY_TRANSFER_COUNT 51

typedef struct {
    /* 0x00 */ s32 kind;
    /* 0x04 */ void *source;
    /* 0x08 */ u32 unk_08;
    /* 0x0C */ u32 textureOffset;
    /* 0x10 */ u32 paletteOffset;
    /* 0x14 */ u32 size;
    /* 0x18 */ BOOL *done;
    /* 0x1C */ void *allocation;
    /* 0x20 */ u32 unk_20;
} DisplayTransfer;

// Overlay 2 indexes the stage through the game state. Main also addresses
// the same storage through the separate gDuelSetup symbol at +0xB00.
typedef struct {
    /* 0x000 */ OverlayCallback callback;
    /* 0x004 */ VBlankCallback vblankCallbacks[3];
    /* 0x010 */ OverlayCallback scanlineCallback;
    /* 0x014 */ u32 frameFlags;
    /* 0x018 */ u32 unk_18;
    /* 0x01C */ BOOL drainQueues;
    /* 0x020 */ BOOL waitForIdle;
    /* 0x024 */ u32 lastSearchMidpoint;
    /* 0x028 */ u32 pendingFrames;
    /* 0x02C */ u32 unk_2C;
    /* 0x030 */ s32 region; // chooses the console language mapping and card back
    /* 0x034 */ BOOL pendingSave;
    /* 0x038 */ u32 unk_38;
    /* 0x03C */ u8 unk_03C[0xB00 - 0x3C];
    /* 0xB00 */ DuelSetup duelSetup;
    /* 0x12E8 */ u8 unk_12E8[0x14B4 - 0x12E8];
    /* 0x14B4 */ u32 showRaceResults : 1; // Also addressed through DisplayEffects and data_020b9140.
    /* 0x14B4 */ u32 unk_14B4 : 31;
    /* 0x14B8 */ u8 raceObject0Count;
    /* 0x14B9 */ u8 raceObject1Count;
    /* 0x14BA */ u8 unk_14BA[0x14CC - 0x14BA];
    /* 0x14CC */ s32 storyParamsA[2];
    /* 0x14D4 */ s32 storyParamsB[3];
    /* 0x14E0 */ DisplayTransfer transfers[DISPLAY_TRANSFER_COUNT];
    /* 0x1C0C */ u8 unk_1C0C[0x1C98 - 0x1C0C];
} GameState;

extern const u16 gTextGrayPalette[16];
extern const s16 data_0209d568[]; // 4096 {sin, cos} pairs, 1.3.12 fixed point (0x1000 = 1.0)
extern s32 gTextState[]; // The text renderer also accesses later words through this base.
extern BOOL gTextSingleByte; // Also accessed as gTextState[2].
typedef struct LinkAdHocTask {
    /* 0x00 */ Task task;
    /* 0x30 */ u32 unk_30;
    /* 0x34 */ BOOL disconnected;
    /* 0x38 */ BOOL endRequested;
    /* 0x3C */ BOOL sendReady;
    /* 0x40 */ u32 unk_40;
    /* 0x44 */ BOOL listChanged;
    /* 0x48 */ BOOL parent;
    /* 0x4C */ BOOL sendPaused;
    /* 0x50 */ u8 packetOption;
    /* 0x54 */ LinkAdHocCallback onConnect;
    /* 0x58 */ LinkAdHocCallback onDisconnect;
} LinkAdHocTask;

extern LinkAdHocTask *sLinkAdHocTask;
extern GameState gGameState;
extern DuelSetup gDuelSetup;
extern u8 data_020b6d90[]; // Shared by duel setup and race settings.
extern DisplayTransfer gDisplayTransfers[DISPLAY_TRANSFER_COUNT]; // gGameState.transfers

typedef struct {
    /* 0x00 */ s32 transferIndex;
    /* 0x04 */ s32 textureCount;
    /* 0x08 */ s32 consecutiveSamples;
    /* 0x0C */ u32 lidOpenFrames;
    /* 0x10 */ u32 startupValue;
} FrameState;

extern FrameState gFrameState;

// Script effects address the same brightness fields through a base 0x80 bytes later.
typedef struct {
    /* 0x00 */ u8 unk_00[0x18];
    /* 0x18 */ u16 opponentId;
    /* 0x1A */ u8 unk_1A[0x24 - 0x1A];
    /* 0x24 */ s16 brightness;    // last value written to REG_MASTER_BRIGHT
    /* 0x26 */ s16 subBrightness; // to REG_DB_MASTER_BRIGHT
    /* 0x28 */ void (*frameCallback)(void);
    /* 0x2C */ u16 postDuelMode;
    /* 0x2E */ u16 alternateOverlay18;
    /* 0x30 */ u16 returnToRaceMenu;
    /* 0x32 */ u16 unk_32;
    /* 0x34 */ u32 showRaceResults : 1;
    /* 0x34 */ u32 alternateResult : 1;
    /* 0x38 */ u16 unk_38;
    /* 0x3A */ u16 racePickupValue;
    /* 0x3C */ u16 raceCourseValue;
    /* 0x3E */ u16 raceObjectPattern;
    /* 0x40 */ s32 unk_40;
    /* 0x44 */ s32 requestOverlay42;
    /* 0x48 */ s32 unk_48;
} DisplayEffects;

typedef struct {
    /* 0x00 */ u8 unk_00[0x80];
    /* 0x80 */ DisplayEffects effects;
} DisplayState;

// The first 16 bytes at this address overlap the end of the display transfer queue.
typedef struct {
    /* 0x00 */ u8 unk_00[0x10];
    /* 0x10 */ u8 unk_10;
    /* 0x11 */ u8 unk_11;
    /* 0x12 */ u8 unk_12[0x68 - 0x12];
    /* 0x68 */ s32 timer;
    /* 0x6C */ u32 unk_6C;
    /* 0x70 */ u8 unk_70[4];
    /* 0x74 */ u32 *record;
    /* 0x78 */ u8 *cursor;
    /* 0x7C */ u8 unk_7C;
} DuelRecordState;

extern DuelRecordState data_020b988c;

extern DisplayState data_020b908c;
extern DisplayEffects data_020b910c;
extern u32 data_020b9140; // Same word as the flags at DisplayEffects +0x34.

// The loader and heap manager also address some of these fields separately.
typedef struct {
    /* 0x00 */ s32 firstIndex;
    /* 0x04 */ s32 secondIndex;
    /* 0x08 */ s32 extraFirstId;
    /* 0x0C */ s32 extraSecondId;
    /* 0x10 */ s32 firstId;
    /* 0x14 */ s32 secondId;
    /* 0x18 */ s32 secondaryHeapDepth;
    /* 0x1C */ BOOL loaded;
    /* 0x20 */ BOOL pending;
    /* 0x24 */ OverlayCallback callback;
    /* 0x28 */ s32 allocationCount;
    /* 0x2C */ void *heap;
    /* 0x30 */ u8 unk_30[0x34 - 0x30];
    /* 0x34 */ BOOL reserveOverlays;
    /* 0x38 */ BOOL secondaryHeapEnabled;
    /* 0x3C */ s32 currentHeap;
    /* 0x40 */ u8 unk_40[0x48 - 0x40];
    /* 0x48 */ BOOL overlay41Active;
    /* 0x4C */ s32 modelState;
    /* 0x50 */ void *secondaryHeap;
} OverlayState;

extern OverlayState gOverlayState;

// The profile language is also read through a literal at gSaveProfile + 0x2000.
extern struct {
    /* 0x000 */ u8 unk_000[0x400];
    /* 0x400 */ DeckProfileOptions options;
} data_0212606c;

typedef struct {
    /* 0x0 */ u32 cid : 14;
    /* 0x0 */ u32 instanceLow : 1;
    /* 0x0 */ u32 unk_0_15 : 8;
    /* 0x0 */ u32 instanceHigh : 8;
    /* 0x0 */ u32 unk_0_31 : 1;
} DuelHandEntry; // size 4

typedef struct {
    /* 0x00 */ u32 cid : 14;
    /* 0x00 */ u32 instanceLow : 1;
    /* 0x00 */ u32 unk_00_15 : 8;
    /* 0x00 */ u32 instanceHigh : 8;
    /* 0x00 */ u32 unk_00_31 : 1;
    /* 0x04 */ u16 order;
    /* 0x06 */ u16 unk_06;
    /* 0x08 */ u16 position;
    /* 0x0A */ u16 effectHead;
    /* 0x0C */ s32 effectValue;
    /* 0x10 */ u32 flags;
} DuelFieldSlot; // size 0x14

// Overlay 3. The first two records have the same stride. Text_Get in main
// reads the composed message further into this same block of duel state.
typedef struct {
    /* 0x000 */ s32 lifePoints;
    /* 0x004 */ u8 unk_004[8];
    /* 0x00C */ u32 handCount;
    /* 0x010 */ u32 deckCount;
    /* 0x014 */ u32 graveyardCount;
    /* 0x018 */ u32 extraCount;
    /* 0x01C */ u8 unk_01C[0x34 - 0x01C];
    // Slots 0 to 10 hold cards. Slot 11 has the hand effect list and reveal flag (bit 1).
    /* 0x034 */ DuelFieldSlot field[12];
    /* 0x124 */ DuelHandEntry hand[120]; // Storage before the deck, not the hand limit.
    /* 0x304 */ DuelHandEntry deck[120];
    /* 0x4E4 */ DuelHandEntry extra[30];
    /* 0x55C */ u32 graveyard[150];
    /* 0x7B4 */ u8 unk_7B4[0xB3C - 0x7B4];
} DuelPlayerState; // size 0xB3C

typedef struct {
    /* 0x0000 */ DuelPlayerState players[2];
    /* 0x1678 */ u32 fieldFlags;
    /* 0x167C */ u32 transferMask;
    /* 0x1680 */ u32 disabledZones;
    /* 0x1684 */ u8 unk_1684[0x1694 - 0x1684];
    /* 0x1694 */ u32 unk_1694;
    /* 0x1698 */ u32 unk_1698;
    /* 0x169C */ u8 unk_169C[0x16A8 - 0x169C];
    /* 0x16A8 */ DuelCardInstance instances[512];
    /* 0x26A8 */ DuelEffectNode effects[DUEL_EFFECT_NODE_COUNT];
    /* 0x30A8 */ u32 randomSeed;
    /* 0x30AC */ u32 effectOrder;
    /* 0x30B0 */ u8 unk_30B0[4];
    /* 0x30B4 */ s32 activeSide;
    /* 0x30B8 */ u8 unk_30B8[0x30C0 - 0x30B8];
    /* 0x30C0 */ u32 turn;
    /* 0x30C4 */ u8 unk_30C4[4];
    /* 0x30C8 */ s32 phase;
    /* 0x30CC */ u8 unk_30CC[0x3128 - 0x30CC];
    /* 0x3128 */ s32 unk_3128;
    /* 0x312C */ s32 queryType;
    /* 0x3130 */ s32 querySide;
    /* 0x3134 */ u32 queryAnswer;
    /* 0x3138 */ s32 textTokenCount;
    /* 0x313C */ u32 textTokens[4]; // Span before the query kind. Write limit unknown.
    /* 0x314C */ s32 queryKind;
    /* 0x3150 */ u8 unk_3150[0x3178 - 0x3150];
    /* 0x3178 */ s32 selectedSide;
    /* 0x317C */ s32 selectedZone;
} DuelState;

typedef struct {
    /* 0x00 */ s32 selectionStep;
    /* 0x04 */ u8 unk_04[8];
    /* 0x0C */ s32 lpAdjustment;
    /* 0x10 */ u8 unk_10[4];
    /* 0x14 */ s32 unk_14;
    /* 0x18 */ u8 unk_18[0x28 - 0x18];
    /* 0x28 */ u32 unk_28;
} DuelResponseState;

typedef BOOL (*DuelTargetFilter)(DuelEffectSource *source, s32 side, s32 slot);

typedef struct {
    /* 0x00 */ s32 selectedIndex;
    /* 0x04 */ u8 unk_04[8];
    /* 0x0C */ DuelTargetFilter filter;
    /* 0x10 */ u8 unk_10[8];
    /* 0x18 */ BOOL transferPending;
    /* 0x1C */ u8 unk_1C[4];
    /* 0x20 */ DuelEffectSource transferSource;
    /* 0x44 */ s32 destination;
    /* 0x48 */ u32 transferFlags;
    /* 0x4C */ u8 unk_4C[0x5C - 0x4C];
    /* 0x5C */ s32 choiceStep;
    /* 0x60 */ u8 unk_60[0x78 - 0x60];
    /* 0x78 */ s32 jobStep;
} DuelFieldSelection;

extern DuelFieldSelection gDuelFieldSelection;

typedef struct {
    /* 0x00 */ u8 unk_00[6];
    /* 0x06 */ union {
        u16 coinBits;
        u16 attributeMask;
        u16 handIndex;
    };
    /* 0x08 */ union {
        u16 coinMatchCount;
        u16 attribute;
        u16 handInstance; // Job 7 stores the packed instance. Job 6 only writes handIndex.
    };
} DuelSelectionResult;

extern DuelSelectionResult gDuelSelectionResult;

extern DuelResponseState gDuelResponse;

typedef struct {
    /* 0x00 */ u16 controller;
    /* 0x02 */ u16 side;
    /* 0x04 */ u16 unk_04;
    /* 0x06 */ u16 faceUp;
    /* 0x08 */ u16 position;
    /* 0x0A */ u16 zone;
    /* 0x0C */ u16 instance;
    /* 0x0E */ u16 cid;
    /* 0x10 */ u16 flags;
    /* 0x12 */ u16 effectCid;
    /* 0x14 */ u16 unk_14;
    /* 0x16 */ u8 unk_16[8];
    /* 0x1E */ u16 active;
    /* 0x20 */ u16 remote;
    /* 0x22 */ u16 kind;
    /* 0x24 */ u16 step;
    /* 0x26 */ u16 unk_26;
    /* 0x28 */ u16 unk_28;
    /* 0x2A */ u16 unk_2A;
    /* 0x2C */ u16 count;
    /* 0x2E */ u16 unk_2E;
    /* 0x30 */ u16 unk_30[10];
    /* 0x44 */ u16 unk_44[10];
} DuelSummonRequest; // size 0x58

extern DuelSummonRequest data_ov003_02298a28;
extern DuelState gDuelState;

// Overlay 5 addresses the same simulation by its header and by individual fields.
typedef struct {
    /* 0x00 */ u8 unk_00[8];
    /* 0x08 */ DuelAIEffectDetails details;
} DuelAISimulation;

typedef struct {
    /* 0x00 */ u8 unk_00[0x30];
    /* 0x30 */ u16 zonePlusOne : 3;
    /* 0x30 */ u16 unk_30 : 13;
} DuelAIAttackerChoice;

extern u8 data_ov003_0229deac[];
extern DuelAISimulation data_ov003_022c33ac;
extern DuelAIEffectDetails data_ov003_022c33b4;
extern DuelAIAttackerChoice data_ov003_022c346c;

typedef struct {
    /* 0x00 */ u16 captionKeys;
    /* 0x02 */ u16 unk_02;
    /* 0x04 */ u16 held;
    /* 0x06 */ u16 unk_06;
} StoryButtons;

extern StoryButtons data_ov028_0215b928;

extern s32 gStoryVmStatus;
extern StoryActor data_ov031_021bd348[];

#endif // VARIABLES_H

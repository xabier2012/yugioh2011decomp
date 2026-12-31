// Field script commands 0x888 through 0xB00 and actor save helpers.
#pragma optimize_for_size off

#include "ov031/story_commands.h"
#include "ov031/story_actor.h"
#include "ov031/story_caption.h"
#include "ov031/story_field.h"
#include "ov031/story_packs.h"
#include "ov031/story_sound.h"
#include "ov031/story_vm.h"
#include "ov029/race.h"
#include "bytes.h"
#include "card.h"
#include "msl_rand.h"
#include "portrait.h"
#include "save.h"
#include "story_duel.h"
#include "string.h"
#include "variables.h"

// Set to FALSE to unlock Nico without dating event 266 in either script.
#define STAMP_WEST TRUE
// Set only this switch to FALSE to keep the stamp in s_0010.
#define STAMP_WEST_IN_KCH01 TRUE

// Only the 60-second course 5 request returning to black01 uses this override.
#define LAN03_OBJECT_PATTERN 0
#if LAN03_OBJECT_PATTERN < 0 || LAN03_OBJECT_PATTERN > 2
#error LAN03_OBJECT_PATTERN must be between 0 and 2
#endif

enum {
    WEST_FLAG = 0x27E9,
    MILESTONE_FLAGS = 31,
    MILESTONE_FIRST_EVENT = 266,
    GATE_FLAG = 0x27E0,
    GATE_REWARD = 1,
    GATE_EVENT = 318,
    COUNTER = 46,
    COUNTER_GOAL = 22,
    COUNTER_EVENT = 297,
    COUNTER_REWARD = 4,
    COUNTER_REWARD_EVENT = 336,
    VARIABLE_TAG = 0x8000
};

// 0x888 also restores the blend settings when it hides the layer.
void StoryCmd_SetSubBg1Visible(const s32 *args)
{
    Story_SetSubBg1Visible(args[0] != 0);
}

// 0x900 writes directly. Only 0x901 changes the command result.
void StoryCmd_SetVariable(const s32 *args)
{
    Save_SetVariable(args[0], args[1]);
}

void StoryCmd_GetVariable(const s32 *args)
{
    Story_SetCommandResult(Save_GetVariable(args[0]));
}

static inline BOOL ShouldStampMilestone(s32 key)
{
    if (key != WEST_FLAG) {
        return TRUE;
    }
    if (!STAMP_WEST_IN_KCH01 && gStoryVmBase.code != NULL) {
        // Use the loaded script's header even if the next map has been requested.
        const u8 *header = gStoryVmBase.code - 0x200;
        const char *sourcePath = (const char *)(header + 0x38);

        if (strcmp(sourcePath, "src\\kch01.ws") == 0) {
            return FALSE;
        }
    }
    return STAMP_WEST;
}

// 0x902 dates a flag on its first write. The last slot is a repeatable counter.
void StoryCmd_SetMilestone(const s32 *args)
{
    // The order assigns consecutive event IDs starting at 266.
    s32 keys[] = {
        WEST_FLAG, 0x27EC, 0x27F2, 0x27FA, 0x2817, 0x281C, 0x281F, 0x2837,
        0x2840, 0x2846, 0x2860, 0x2867, 0x2868, 0x286D, 0x2870, 0x2888,
        0x288D, 0x2896, 0x289A, 0x28B0, 0x28B5, 0x28C0, 0x28C8, 0x28CB,
        0x28EF, 0x2901, 0x291A, 0x292A, 0x293A, 0x2954, GATE_FLAG, COUNTER
    };
    s32 i;

    for (i = 0; i < (s32)ARRAY_COUNT(keys); i++) {
        if (args[0] == (keys[i] & ~VARIABLE_TAG)) {
            if (i < MILESTONE_FLAGS) {
                if (!Save_GetVariable(args[0])) {
                    if (ShouldStampMilestone(args[0])) {
                        SaveEvent_Update(MILESTONE_FIRST_EVENT + i);
                    }
                    if (args[0] == GATE_FLAG) {
                        SAVE_PROFILE->rewards[0] |= GATE_REWARD;
                        SaveEvent_TryAppend(GATE_EVENT);
                    }
                    Save_SetVariable(args[0], args[1]);
                }
            } else {
                Save_SetVariable(args[0], args[1]);
            }
            break;
        }
    }

    // Even an unknown key or an already set flag can trigger this award.
    if (!(SAVE_PROFILE->unk_DF & COUNTER_REWARD) && Save_GetVariable(COUNTER) >= COUNTER_GOAL) {
        SaveEvent_Update(COUNTER_EVENT);
        SAVE_PROFILE->unk_DF |= COUNTER_REWARD;
        SaveEvent_TryAppend(COUNTER_REWARD_EVENT);
    }
}

// Sound commands 0x980 through 0x98B take their arguments from the field VM.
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

// Field commands 0xA00 through 0xA07 handle random choices, waits and map options.
enum {
    WAIT_DEFAULT = -1,
    DEFAULT_WAIT_TICKS = 30,
    VM_SUSPENDED = 2
};

void Story_SetTimeLimit(s32 minutes, s32 seconds);
void Story_SetMapReturnVisible(u16 enabled);
void Story_SetMapParameter(s32 value);

void StoryCmd_Random(const s32 *args)
{
    Story_SetCommandResult(rand() % args[0]);
}

// Only the frame-based path replaces the sentinel in the VM argument buffer.
void StoryCmd_Wait(s32 *args)
{
    if (!Story_GetWaitMode()) {
        if (args[0] == WAIT_DEFAULT) {
            args[0] = DEFAULT_WAIT_TICKS;
        }
        data_ov031_021bcb24.waitTicks = args[0];
        data_ov031_021bcb24.mode = FIELD_WAIT;
        gStoryVmStatus = VM_SUSPENDED;
    } else {
        u32 count = args[0];

        // The alternate mode spends the delay in this call without yielding.
        while (count-- != 0) {
        }
    }
}

void StoryCmd_WaitForActor(const s32 *args)
{
    StoryActor *actor = &data_ov031_021bd348[args[0]];

    if (!Story_GetWaitMode()) {
        actor->waitRequested = TRUE;
        data_ov031_021bcb24.mode = FIELD_WAIT_ACTOR;
        gStoryVmStatus = VM_SUSPENDED;
    }
}

void StoryCmd_SetProfileBit(const s32 *args)
{
    SAVE_PROFILE->scriptBits[args[0]] |= 1u << args[1];
}

void StoryCmd_SetPortraitMark(const s32 *args)
{
    SAVE_PROFILE->appearance |= PORTRAIT_MARK_FLAG;
}

void StoryCmd_SetTimeLimit(const s32 *args)
{
    Story_SetTimeLimit(args[0], args[1]);
}

void StoryCmd_SetMapReturnVisible(const s32 *args)
{
    Story_SetMapReturnVisible(args[0]);
}

void StoryCmd_SetMapParameter(const s32 *args)
{
    Story_SetMapParameter(args[0]);
}

// The story file stores positions and angles in separate arrays.
void Story_SaveActorPositions(s32 restoreMode)
{
    s32 i;

    for (i = 0; i < SAVE_STORY_ACTOR_COUNT; i++) {
        SAVE_STORY->actorPositions[i].x = data_ov031_021bd348[i].position.x;
        SAVE_STORY->actorPositions[i].y = data_ov031_021bd348[i].position.y;
        SAVE_STORY->actorPositions[i].z = data_ov031_021bd348[i].position.z;
        SAVE_STORY->actorAngles[i] = data_ov031_021bd348[i].angle;
    }
    Save_SetVariable(1, restoreMode);
}

void Story_LoadActorPositions(void)
{
    s32 i;

    for (i = 0; i < SAVE_STORY_ACTOR_COUNT; i++) {
        data_ov031_021bd348[i].position.x = SAVE_STORY->actorPositions[i].x;
        data_ov031_021bd348[i].position.y = SAVE_STORY->actorPositions[i].y;
        data_ov031_021bd348[i].position.z = SAVE_STORY->actorPositions[i].z;
        data_ov031_021bd348[i].angle = SAVE_STORY->actorAngles[i];
    }
    Save_SetVariable(1, 0);
}

// Field commands 0xA80 through 0xA8D set up the next activity.
enum {
    REQUEST_ACTIVITY = 1
};

extern s32 data_ov031_021bca0c;

static inline void RequestActivity(void)
{
    gStoryVmStatus = VM_SUSPENDED;
    data_ov031_021bca0c = REQUEST_ACTIVITY;
}

void StoryCmd_SetFieldMode13(s32 *args)
{
    data_ov031_021bcb24.mode = 13;
    Save_SetVariable(0x2725, args[0]);
    Save_SetVariable(0x2728, args[1]);
}

void StoryCmd_PrepareDuel(const s32 *args)
{
    const u8 *record = StoryVm_ResolveData(args[0]);
    const char *name = StoryVm_ResolveData(args[1]);

    Story_PrepareDuel(record, name);
    Save_SetVariable(4, 0);
    RequestActivity();
}

void StoryCmd_PrepareRace(const s32 *args)
{
    const u8 *record = StoryVm_ResolveData(args[0]);
    const char *name = StoryVm_ResolveData(args[1]);
    RaceSettings *settings;
    u32 seconds;

    Story_SetPostDuelMode1(record, name);
    record = StoryVm_ResolveData(args[0]);
    settings = (RaceSettings *)data_020b6d90;
    memset(settings, 0, RACE_SETTINGS_SIZE);
    settings->course = (u16)(*(const u32 *)record + 1);
    settings->mode = Bytes_ReadLE32(record + 4);
    {
        u32 courseValues[] = { 0, 0, 1, 0, 2, 3, 0, 4 };
        settings->courseValue = courseValues[settings->course];
    }
    settings->objectPattern = 0;
    settings->elapsed = 0;
    settings->unk_08 = 1;
    seconds = Bytes_ReadLE32(record + 12);
    // The biased millisecond count wraps at 32 bits before conversion.
    settings->timeLimit = (u64)(seconds * 1000 + 9) * 0x82EA / 0xFA00;
    settings->lapLimit = 2;
    settings->lineup = Bytes_ReadLE32(record + 8);
#if LAN03_OBJECT_PATTERN != 0
    if (settings->course == 5 && settings->mode == 0 && settings->lineup == 0 && seconds == 60
        && name != NULL && strcmp(name, "data/black01.ws") == 0) {
        settings->objectPattern = LAN03_OBJECT_PATTERN;
    }
#endif
    RequestActivity();
}

// Commands 0xA83 through 0xA8D skip mode 9. Only five save the actors.
void StoryCmd_RequestMode2(const s32 *args)
{
    const u8 *record = StoryVm_ResolveData(args[0]);
    const char *name = StoryVm_ResolveData(args[1]);

    Story_SetPostDuelMode2(record, name);
    Story_SaveActorPositions(2);
    RequestActivity();
}

void StoryCmd_RequestMode3(const s32 *args)
{
    const u8 *record = StoryVm_ResolveData(args[0]);
    const char *name = StoryVm_ResolveData(args[1]);

    Story_SetPostDuelMode3(record, name);
    Story_SaveActorPositions(2);
    RequestActivity();
}

void StoryCmd_RequestMode4(const s32 *args)
{
    const u8 *record = StoryVm_ResolveData(args[0]);
    const char *name = StoryVm_ResolveData(args[1]);

    Story_SetPostDuelMode4(record, name);
    Story_SaveActorPositions(2);
    RequestActivity();
}

void StoryCmd_RequestMode5(const s32 *args)
{
    const u8 *record = StoryVm_ResolveData(args[0]);
    const char *name = StoryVm_ResolveData(args[1]);

    Story_SetPostDuelMode5(record, name);
    RequestActivity();
    gGameState.duelSetup.unk_7AA = 0;
}

void StoryCmd_RequestMode6(const s32 *args)
{
    const u8 *record = StoryVm_ResolveData(args[0]);
    const char *name = StoryVm_ResolveData(args[1]);

    Story_SetPostDuelMode6(record, name);
    Story_SaveActorPositions(2);
    RequestActivity();
}

void StoryCmd_RequestMode7(const s32 *args)
{
    const u8 *record = StoryVm_ResolveData(args[0]);
    const char *name = StoryVm_ResolveData(args[1]);

    Story_SetPostDuelMode7(record, name);
    Story_SaveActorPositions(2);
    RequestActivity();
}

void StoryCmd_OpenTrade(const s32 *args)
{
    const u8 *record = StoryVm_ResolveData(args[0]);
    const char *name = StoryVm_ResolveData(args[1]);

    Story_SetPostDuelMode8(record, name);
    RequestActivity();
}

void StoryCmd_RequestMode10(const s32 *args)
{
    Story_SetPostDuelMode10(NULL, NULL);
    RequestActivity();
}

void StoryCmd_RequestCredits(const s32 *args)
{
    Story_SetPostDuelMode11(NULL, NULL);
    RequestActivity();
}

void StoryCmd_RequestMode12(const s32 *args)
{
    Story_SetPostDuelMode12(NULL, NULL);
    RequestActivity();
}

void StoryCmd_RequestMode13(const s32 *args)
{
    const u8 *record = StoryVm_ResolveData(args[0]);
    const char *name = StoryVm_ResolveData(args[1]);

    Story_SetPostDuelMode13(record, name);
    RequestActivity();
}

// Command 0xB00 draws from one available pack. The trade menu owns a separate list.
const s32 gStoryExcludedCids[] = {
    3400, 3500,
    3900, 3901, 3902, 3903, 3904, 3905, 3906, 3907, 3908, 3909,
    3910, 3911, 3912, 3913, 3914, 3915, 3916, 3917, 3918, 3919,
    3920, 3921, 3922, 3923, 3924, 3925, 3926, 3927, 3929,
    3931, 3933, 3934, 3935, 3936, 3937, 3938, 3939,
    3940, 3941, 3942, 3943, 3944, 3945, 3946, 3947, 3948, 3949,
    3950, 3951, 3952, 3953, 3954, 3955, 3956, 3957, 3958, 3959,
    3960, 3961, 3962, 3963, 3964, 3965, 3966, 3967, 3969,
    3970, 3971, 3972, 3973, 3974, 3975,
};

void *func_ov028_0214c8e4(u32 size);
void func_ov028_0214c940(void *ptr);

void StoryCmd_DrawPackCard(const s32 *args)
{
    CardFiles files;
    u32 mask[3];
    PackFiles text;
    s32 packCount;
    s32 *cards = func_ov028_0214c8e4(CARD_RECORD_COUNT * sizeof(s32));
    s32 *choices = func_ov028_0214c8e4(CARD_RECORD_COUNT * sizeof(s32));
    s32 *packs = func_ov028_0214c8e4((CARD_PACK_ALL - 1) * sizeof(s32));
    s32 result = 0;
    s32 i, count;

    mask[0] = 0;
    mask[1] = 0;
    mask[2] = 0;
    srand(gGameState.unk_38);
    Card_InitFiles(&files);
    Card_LoadAll(SAVE_PROFILE->language);
    GameText_Load(SAVE_PROFILE->language);
    StoryPack_AddAvailable(mask, 0);
    packCount = 0;
    for (i = 0; i < CARD_PACK_ALL - 1; i++) {
        if (mask[i / 32] & (1u << (i % 32))) {
            packs[packCount] = i + 1;
            packCount++;
        }
    }

    if (packCount > 0) {
        s32 *card;

        PackText_Init(&text);
        PackText_Load(SAVE_PROFILE->language);
        PackText_LoadNames(SAVE_PROFILE->language);
        Card_ListPackCards(packs[rand() % packCount], cards, CARD_RECORD_COUNT);
        count = 0;
        for (card = cards; *card != 0; card++) {
            BOOL allowed = TRUE;
            s32 j;
            s32 cid = *card;

            for (j = 0; j < ARRAY_COUNT(gStoryExcludedCids); j++) {
                if (cid == gStoryExcludedCids[j]) {
                    allowed = FALSE;
                    break;
                }
            }
            if (allowed) {
                choices[count++] = cid;
            }
        }
        result = choices[rand() % count];
        PackText_Free();
    }
    GameText_Free();
    Card_FreeAll();
    Story_SetCommandResult(result);
    func_ov028_0214c940(cards);
    func_ov028_0214c940(choices);
    func_ov028_0214c940(packs);
}

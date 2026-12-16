// Player evaluation weights and the range reader used by the opponent status loaders.
#pragma thumb on

#include "duel_profile.h"

#include "os.h"
#include "rom_file.h"
#include "save.h"

// The two bonuses are capped separately. Only the low byte of each result is stored.
void DuelProfile_GetWeights(u8 *out) {
    u32 value = PROFILE_VALUES->value1 / 50;
    s32 successes;
    s32 factor;
    s32 i;

    if (value >= 350) {
        value = 350;
    }
    successes = PROFILE_RESULTS->successes / 2;
    if (successes >= 250) {
        successes = 250;
    }
    factor = 150 + successes + value;
    for (i = 0; i < PROFILE_WEIGHT_COUNT; i++) {
        u8 weight = SAVE_PROFILE->evaluationWeights[i];

        if (weight < PROFILE_WEIGHT_MIN) {
            weight = PROFILE_WEIGHT_MIN;
        }
        out[i] = weight * (factor * 100) / 1000 / 20;
    }
}

// The callers supply a fixed path and the reader returns the result of RomFile_Read.
s32 RomFile_ReadRange(const char *path, s32 offset, u32 size, void *dest) {
    RomFile file;
    s32 result;

    RomFile_Init(&file);
    RomFile_Open(&file, path);
    RomFile_Seek(&file, offset, ROM_FILE_SEEK_SET);
    DC_FlushRange(dest, size);
    result = RomFile_Read(&file, dest, size);
    RomFile_Close(&file);
    return result;
}

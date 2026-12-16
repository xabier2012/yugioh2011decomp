// Profile adjustment used by the duel routine at 0x02159F1C.
// The boundary with that caller is provisional.
#include "ov003/evalplayer.h"

#include "functions.h"
#include "save.h"

extern const char data_ov003_022910dc[]; // "/bin/EvalPlayer.bin"

#pragma optimize_for_size off
void Duel_ApplyPlayerEvaluation(s32 selector) {
    s32 changes[PROFILE_WEIGHT_COUNT];
    s32 i;
    BOOL valid = TRUE;
    const u8 *record;
    u8 *data = File_Load(data_ov003_022910dc, 4, 0);

    // Five letters and CRLF per row. Selector groups of 40 span 32 rows.
    record = data + (selector / 40 * 32 + selector % 40 - 1) * 7;
    for (i = 0; i < PROFILE_WEIGHT_COUNT; i++) {
        s32 value;

        changes[i] = record[i] - 'F';
        value = changes[i] + SAVE_PROFILE->evaluationWeights[i];
        if (value < PROFILE_WEIGHT_MIN) {
            valid = FALSE;
        }
        if (value > PROFILE_WEIGHT_MAX) {
            valid = FALSE;
        }
    }
    Heap_Free(data);
    if (valid) {
        for (i = 0; i < PROFILE_WEIGHT_COUNT; i++) {
            SAVE_PROFILE->evaluationWeights[i] += (u8)changes[i];
        }
    }
}
#pragma optimize_for_size reset

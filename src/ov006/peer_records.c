// Save and release the temporary table of type 3 peer records.
#pragma optimize_for_size off

#include "ov006/peer_records.h"

#include "duelist.h"
#include "functions.h"
#include "heap.h"
#include "mi.h"
#include "os.h"
#include "save.h"

typedef struct {
    /* 0x000 */ u8 unk_000[0x128];
    /* 0x128 */ u32 flags;
} PeerRecordContext;

extern void func_ov006_021557dc(PeerRecords *state, Duelist *duelist);

// Extra available blocks required only when the number of active records grows.
#define PEER_RECORDS_MARGIN 0

#if PEER_RECORDS_MARGIN < 0 || PEER_RECORDS_MARGIN > SAVE_BLOCK_COUNT
#error PEER_RECORDS_MARGIN must be a nonnegative block count within the cartridge
#endif

// Keep the block count as a separate multiplier in the original capacity check.
#pragma push
#pragma opt_propagation off
BOOL PeerRecords_Save(PeerRecords *state)
{
    s32 active;
    s32 stored;
    s32 i;

    if (!state->records) {
        return FALSE;
    }
    active = 0;
    func_ov006_021557dc(state, NULL);
    i = 0;
    do {
        if (state->records[i].active) {
            active++;
        }
    } while (++i < SAVE_RECORD3_COUNT);
    stored = Save_CountType3();
    if (active > stored) {
        // Each 128-byte payload needs a second block for its checksum.
        s32 growth = active - stored;
        s32 blocks = (sizeof(SaveRecord3) + sizeof(u32) + SAVE_BLOCK_SIZE - 1) / SAVE_BLOCK_SIZE;
        blocks *= growth;

        if (blocks + PEER_RECORDS_MARGIN > Save_CountAvailableBlocks() || Save_CountAvailableBlocks() <= 0) {
            return FALSE;
        }
    }
    Save_WriteRecords3(state->records);
    state->pending = FALSE;
    if (func_0200cf4c()) {
        PeerRecordContext *context = func_0200cf4c();
        u32 mask = OS_DisableInterrupts();

        context->flags &= ~0x100;
        OS_RestoreInterrupts(mask);
    }
    if (Save_HasIoError()) {
        return FALSE;
    }
    return TRUE;
}

#pragma pop

void PeerRecords_Reset(PeerRecords *state)
{
    if (!state->records) {
        state->records = Heap_Alloc(SAVE_RECORD3_COUNT * sizeof(SaveRecord3), 4, 3);
    }
    MI_CpuFill8(state->records, 0, SAVE_RECORD3_COUNT * sizeof(SaveRecord3));
}

void PeerRecords_Free(PeerRecords *state)
{
    if (state->records) {
        Heap_Free(state->records);
        state->records = NULL;
    }
}

void PeerRecords_Close(PeerRecords *state)
{
    // Closing discards the table even when the save fails.
    if (state->pending) {
        PeerRecords_Save(state);
    }
    PeerRecords_Free(state);
    state->pending = FALSE;
}

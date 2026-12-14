// The card database (include/card.h), part 1 of 3: takes over the block of loaded files, and
// loads and frees the card tables of bin2.pac and the texts that go with them.
// The original file starts at 0x02029744 and goes on past 0x02029ec4. It is split because
// CardCache_FindNode and CardCache_Get do not match yet; CardCache_ReadRecord, between
// them, matches but inlines Card_GetPropIndex, defined further down, so it stays out too. The rest
// is in card_cache.c and card.c.
#pragma thumb on

#include "card.h"
#include "functions.h"
#include "mi.h"

extern const char data_020ab6c4[]; // "bin2/DLG_Indx_#.bin"
extern const char data_020ab6d8[]; // "bin2/DLG_Text_#.bin"
extern const char data_020ab6ec[]; // "bin2/CARD_Prop.bin"
extern const char data_020ab714[]; // "card/CARD_5bg24x32_idx.bin"
extern const char data_020ab760[]; // "bin2/CARD_Sort_#.bin"

void File_ReadPart(const char *path, void *dest, s32 offset, s32 size);

// Takes over `files` (cleared) as the block that holds the loaded files.
void Card_InitFiles(CardFiles *files) {
    sCardDb.files = files;
    MIi_CpuClear32(0, files, sizeof(CardFiles));
}

void Card_SetFiles(CardFiles *files) {
    sCardDb.files = files;
}

// Loads entries 500-579 of the dialog index and their texts.
void Card_LoadDialogTexts(void) {
    s32 start;
    s32 size;

    sCardDb.files->dlgIndex = Heap_Alloc(80 * sizeof(u32), 4, 0);
    File_ReadPart(data_020ab6c4, sCardDb.files->dlgIndex, 500 * sizeof(u32), 80 * sizeof(u32));
    start = sCardDb.files->dlgIndex[0];
    size = sCardDb.files->dlgIndex[79] - start;
    sCardDb.files->dlgText = Heap_Alloc(size, 4, 0);
    File_ReadPart(data_020ab6d8, sCardDb.files->dlgText, start, size);
}

// Loads the card tables whole; with a language (>= 0), also the names and the dialog texts.
void Card_LoadAll(s32 language) {
    Card_FreeAll();
    sCardDb.files->props = File_Load(data_020ab6ec, 4, 0);
    sCardDb.files->intIds = File_Load(data_020ab700, 4, 0);
    sCardDb.files->unk_30 = File_Load(data_020ab714, 4, 0);
    if (language >= 0) {
        sCardDb.files->language = language;
        sCardDb.files->index = File_Load(data_020ab730, 4, 0);
        sCardDb.files->names = File_Load(data_020ab748, 4, 0);
        sCardDb.files->sort = File_Load(data_020ab760, 4, 0);
        Card_LoadDialogTexts();
    }
}

// Frees everything loaded.
void Card_FreeAll(void) {
    if (sCardDb.files->props != NULL) {
        Heap_Free(sCardDb.files->props);
        sCardDb.files->props = NULL;
    }
    if (sCardDb.files->intIds != NULL) {
        Heap_Free(sCardDb.files->intIds);
        sCardDb.files->intIds = NULL;
    }
    if (sCardDb.files->unk_30 != NULL) {
        Heap_Free(sCardDb.files->unk_30);
        sCardDb.files->unk_30 = NULL;
    }
    if (sCardDb.files->unk_40 != NULL) {
        Heap_Free(sCardDb.files->unk_40);
        sCardDb.files->unk_40 = NULL;
    }
    if (sCardDb.files->index != NULL) {
        Heap_Free(sCardDb.files->index);
        sCardDb.files->index = NULL;
    }
    if (sCardDb.files->names != NULL) {
        Heap_Free(sCardDb.files->names);
        sCardDb.files->names = NULL;
    }
    if (sCardDb.files->sort != NULL) {
        Heap_Free(sCardDb.files->sort);
        sCardDb.files->sort = NULL;
    }
    if (sCardDb.files->unk_10 != NULL) {
        Heap_Free(sCardDb.files->unk_10);
        sCardDb.files->unk_10 = NULL;
    }
    if (sCardDb.files->dlgIndex != NULL) {
        Heap_Free(sCardDb.files->dlgIndex);
        sCardDb.files->dlgIndex = NULL;
    }
    if (sCardDb.files->dlgText != NULL) {
        Heap_Free(sCardDb.files->dlgText);
        sCardDb.files->dlgText = NULL;
    }
    if (sCardDb.cache != NULL) {
        Heap_Free(sCardDb.cache);
        sCardDb.cache = NULL;
    }
    if (sCardDb.nodes != NULL) {
        Heap_Free(sCardDb.nodes);
        sCardDb.nodes = NULL;
    }
    sCardDb.unk_08 = 0;
}

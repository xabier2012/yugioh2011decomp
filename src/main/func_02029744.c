// The card database (include/card.h), part 1 of 3: takes over the block of loaded files, and
// loads and frees the card tables of bin2.pac and the texts that go with them.
// The original file starts at 0x02029744 and goes on past 0x02029ec4. It is split because
// func_02029930 and func_02029c0c do not match yet (notas: intentos.md); func_02029b90, between
// them, matches but inlines func_02029e4c, defined further down, so it stays out too. The rest
// is in func_02029984.c and func_02029ce0.c.
#pragma thumb on

#include "card.h"
#include "functions.h"

extern const char data_020ab6c4[]; // "bin2/DLG_Indx_#.bin"
extern const char data_020ab6d8[]; // "bin2/DLG_Text_#.bin"
extern const char data_020ab6ec[]; // "bin2/CARD_Prop.bin"
extern const char data_020ab714[]; // "card/CARD_5bg24x32_idx.bin"
extern const char data_020ab760[]; // "bin2/CARD_Sort_#.bin"

void func_02016a48(const char *path, void *dest, s32 offset, s32 size);

// Takes over `files` (cleared) as the block that holds the loaded files.
void func_02029744(CardFiles *files) {
    data_02121a5c.files = files;
    func_020894c8(0, files, sizeof(CardFiles));
}

void func_0202975c(CardFiles *files) {
    data_02121a5c.files = files;
}

// Loads entries 500-579 of the dialog index and their texts.
void func_02029768(void) {
    s32 start;
    s32 size;

    data_02121a5c.files->dlgIndex = func_02016468(80 * sizeof(u32), 4, 0);
    func_02016a48(data_020ab6c4, data_02121a5c.files->dlgIndex, 500 * sizeof(u32), 80 * sizeof(u32));
    start = data_02121a5c.files->dlgIndex[0];
    size = data_02121a5c.files->dlgIndex[79] - start;
    data_02121a5c.files->dlgText = func_02016468(size, 4, 0);
    func_02016a48(data_020ab6d8, data_02121a5c.files->dlgText, start, size);
}

// Loads the card tables whole; with a language (>= 0), also the names and the dialog texts.
void func_020297c4(s32 language) {
    func_02029850();
    data_02121a5c.files->props = func_020168e8(data_020ab6ec, 4, 0);
    data_02121a5c.files->intIds = func_020168e8(data_020ab700, 4, 0);
    data_02121a5c.files->unk_30 = func_020168e8(data_020ab714, 4, 0);
    if (language >= 0) {
        data_02121a5c.files->language = language;
        data_02121a5c.files->index = func_020168e8(data_020ab730, 4, 0);
        data_02121a5c.files->names = func_020168e8(data_020ab748, 4, 0);
        data_02121a5c.files->sort = func_020168e8(data_020ab760, 4, 0);
        func_02029768();
    }
}

// Frees everything loaded.
void func_02029850(void) {
    if (data_02121a5c.files->props != NULL) {
        func_020164dc(data_02121a5c.files->props);
        data_02121a5c.files->props = NULL;
    }
    if (data_02121a5c.files->intIds != NULL) {
        func_020164dc(data_02121a5c.files->intIds);
        data_02121a5c.files->intIds = NULL;
    }
    if (data_02121a5c.files->unk_30 != NULL) {
        func_020164dc(data_02121a5c.files->unk_30);
        data_02121a5c.files->unk_30 = NULL;
    }
    if (data_02121a5c.files->unk_40 != NULL) {
        func_020164dc(data_02121a5c.files->unk_40);
        data_02121a5c.files->unk_40 = NULL;
    }
    if (data_02121a5c.files->index != NULL) {
        func_020164dc(data_02121a5c.files->index);
        data_02121a5c.files->index = NULL;
    }
    if (data_02121a5c.files->names != NULL) {
        func_020164dc(data_02121a5c.files->names);
        data_02121a5c.files->names = NULL;
    }
    if (data_02121a5c.files->sort != NULL) {
        func_020164dc(data_02121a5c.files->sort);
        data_02121a5c.files->sort = NULL;
    }
    if (data_02121a5c.files->unk_10 != NULL) {
        func_020164dc(data_02121a5c.files->unk_10);
        data_02121a5c.files->unk_10 = NULL;
    }
    if (data_02121a5c.files->dlgIndex != NULL) {
        func_020164dc(data_02121a5c.files->dlgIndex);
        data_02121a5c.files->dlgIndex = NULL;
    }
    if (data_02121a5c.files->dlgText != NULL) {
        func_020164dc(data_02121a5c.files->dlgText);
        data_02121a5c.files->dlgText = NULL;
    }
    if (data_02121a5c.cache != NULL) {
        func_020164dc(data_02121a5c.cache);
        data_02121a5c.cache = NULL;
    }
    if (data_02121a5c.nodes != NULL) {
        func_020164dc(data_02121a5c.nodes);
        data_02121a5c.nodes = NULL;
    }
    data_02121a5c.unk_08 = 0;
}

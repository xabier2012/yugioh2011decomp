// Decks: loading a .ydc file, checking card limits, and the per-slot deck and name tables
// (fields of data_020b878c, include/variables.h).
#pragma thumb on

#include "functions.h"
#include "variables.h"

typedef struct {
    /* 0x00 */ u8 unk_00;
    /* 0x01 */ char name[0x15];
    /* 0x16 */ u16 unk_16;
    /* 0x18 */ u8 unk_18;
    /* 0x1C */ Deck deck;
} UnkStruct_02018448; // size 0xDC

typedef struct {
    /* 0x00 */ u8 unk_00[0x38];
    /* 0x38 */ u32 unk_38_0 : 8;
    /* 0x38 */ u32 unk_38_8 : 3;
} UnkStruct_0212646c;

extern UnkStruct_0212646c data_0212646c;

const char *func_02019ad0(s32 id);
s32 func_0202af48(s32 card);
void func_0202f6a4(void);
void func_02089494(u32 value, void *dest, u32 size);
void func_02089774(const void *src, void *dest, u32 size);
u32 func_02094b00(const char *str);
char *func_02094b8c(char *dest, const char *src, u32 n);

BOOL func_02018230(Deck *deck, const char *path) {
    u32 i = 0;
    u8 *file = func_020168e8(path, 4, 0);
    u16 *p;

    func_02089494(0, deck, sizeof(Deck));
    p = (u16 *)(file + 10);
    deck->mainCount = *(u16 *)(file + 8);
    for (; i < deck->mainCount; i++) {
        deck->main[i] = *p++;
    }
    deck->extraCount = *p++;
    for (i = 0; i < deck->extraCount; i++) {
        deck->extra[i] = *p++;
    }
    deck->sideCount = *p++;
    for (i = 0; i < deck->sideCount; i++) {
        deck->side[i] = *p++;
    }
    func_02016aa8(file);
    return TRUE;
}

// Clears every card beyond the limit that func_0202af48 returns for it (the main deck shares
// the count with the side deck). Returns the percentage of cards kept, at least 1 if any is.
s32 func_020182b0(Deck *deck) {
    u32 i, j;
    u32 side = deck->sideCount;
    u32 rest = deck->mainCount + deck->extraCount;
    s32 total = side + rest;

    func_0202f6a4();
    for (i = 0; i < deck->mainCount; i++) {
        s32 card;
        s32 limit;
        s32 n;

        card = deck->main[i];
        if (card != 0) {
            limit = func_0202af48(card);
            n = 1;
            if (limit < 1) {
                deck->main[i] = 0;
                total--;
            }
            for (j = i + 1; j < deck->mainCount; j++) {
                if (card == deck->main[j]) {
                    n++;
                    if (n > limit) {
                        deck->main[j] = 0;
                        total--;
                    }
                }
            }
            for (j = 0; j < deck->sideCount; j++) {
                if (card == deck->side[j]) {
                    n++;
                    if (n > limit) {
                        deck->side[j] = 0;
                        total--;
                    }
                }
            }
        }
    }
    for (i = 0; i < deck->sideCount; i++) {
        s32 card;
        s32 limit;
        s32 n;

        card = deck->side[i];
        if (card != 0) {
            limit = func_0202af48(card);
            n = 1;
            if (limit < 1) {
                deck->side[i] = 0;
                total--;
            }
            for (j = i + 1; j < deck->sideCount; j++) {
                if (card == deck->side[j]) {
                    n++;
                    if (n > limit) {
                        deck->side[j] = 0;
                        total--;
                    }
                }
            }
        }
    }
    for (i = 0; i < deck->extraCount; i++) {
        s32 card;
        s32 limit;
        s32 n;

        card = deck->extra[i];
        if (card != 0) {
            limit = func_0202af48(card);
            n = 1;
            if (limit < 1) {
                deck->extra[i] = 0;
                total--;
            }
            for (j = i + 1; j < deck->extraCount; j++) {
                if (card == deck->extra[j]) {
                    n++;
                    if (n > limit) {
                        deck->extra[j] = 0;
                        total--;
                    }
                }
            }
        }
    }
    if (total != 0 && total * 100 / (s32)(side + rest) == 0) {
        return 1;
    }
    return total * 100 / (s32)(side + rest);
}

s32 func_0201842c(Deck *deck) {
    Deck copy = *deck;
    return func_020182b0(&copy);
}

void func_02018448(s32 slot, UnkStruct_02018448 *src) {
    if (src != NULL) {
        data_020b878c.unk_1E4[slot] = src->unk_00;
        data_020b878c.unk_2D0[slot] = src->unk_18;
        func_02094b8c(data_020b878c.unk_1E8[slot], src->name, 0x14);
        data_020b878c.unk_1E8[slot][0x14] = '\0';
        func_02089774(&src->deck, &data_020b878c.decks[slot], sizeof(Deck));
        data_020b878c.unk_2D4[slot] = src->unk_16;
    }
}

void func_020184a8(s32 slot, UnkStruct_02018448 *dst) {
    dst->unk_00 = data_020b878c.unk_1E4[slot];
    dst->unk_18 = data_020b878c.unk_2D0[slot];
    func_02094b8c(dst->name, data_020b878c.unk_1E8[slot], 0x14);
    dst->name[0x14] = '\0';
    func_02089774(&data_020b878c.decks[slot], &dst->deck, sizeof(Deck));
    dst->unk_16 = data_020b878c.unk_2D4[slot];
}

// Names that do not fit in 0x38 characters end in "..".
void func_02018500(s32 slot, s32 id) {
    const char *name;

    if (data_020b878c.unk_7AA == 0 && func_0201a428(id & 0x7FFFFFFF) >= 286) {
        if (func_0201b36c(0x2733)) {
            name = func_0202b64c(0x5BC);
        } else if (func_0201b36c(0x2734)) {
            name = func_0202b64c(0x5BB);
        } else if (func_0201b36c(0x2735)) {
            name = func_0202b64c(0x599);
        } else if (func_0201b36c(0x2736)) {
            name = func_0202b64c(0x5A1);
        }
    } else {
        name = func_02019ad0(id & 0x7FFFFFFF);
    }
    func_02094b8c(data_020b878c.unk_0FC[slot], name, 0x38);
    if (func_02094b00(name) > 0x38) {
        data_020b878c.unk_0FC[slot][0x36] = '.';
        data_020b878c.unk_0FC[slot][0x37] = '.';
        data_020b878c.unk_0FC[slot][0x38] = '\0';
    }
    data_020b878c.unk_0F8[slot] = data_0212646c.unk_38_8;
}

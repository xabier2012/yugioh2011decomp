// The card database (include/card.h). It takes over the block of loaded files, loads and frees
// the card tables of bin2.pac and the texts that go with them, keeps the cache of CARD_Prop.bin
// records with its search tree, and turns card ids into internal ids and back; reads what the
// tables say about a card: its name and description, its record, its place in name order, its
// genres, the cards linked to it (CARD_Link.bin), whose name it counts as, the packs it comes
// in and the cards of a pack (CARD_Pack.bin), and the card with a password (CARD_Pass.bin);
// and handles texts: copying, appending and filling in "%s" and "%d" in texts given as text
// ids or strings, the text overlay 3 composes from tokens, the names of races, attributes,
// types and icons (dialog texts 500-579), and the fields of a card's CARD_Prop.bin record.
// The original file starts at 0x02029744 and goes on past 0x0202ac90, where this unit ends:
// the rest is not decompiled yet.
#pragma thumb on

#include "card.h"
#include "functions.h"
#include "mi.h"
#include "os.h"
#include "string.h"
#include "variables.h"

extern const char data_020ab6c4[]; // "bin2/DLG_Indx_#.bin"
extern const char data_020ab6d8[]; // "bin2/DLG_Text_#.bin"
extern const char data_020ab6ec[]; // "bin2/CARD_Prop.bin"
extern const char data_020ab700[]; // "bin2/CARD_IntID.bin"
extern const char data_020ab714[]; // "card/CARD_5bg24x32_idx.bin"
extern const char data_020ab730[]; // "bin2/CARD_Indx_#.bin"
extern const char data_020ab748[]; // "bin2/CARD_Name_#.bin"
extern const char data_020ab760[]; // "bin2/CARD_Sort_#.bin"
extern const char data_020ab778[]; // "bin2/CARD_Indx_R.bin"
extern const char data_020ab790[]; // "bin2/CARD_Name_R.bin"
extern const char data_020ab7a8[]; // "bin2/CARD_Desc_#.bin"
extern const char data_020ab7c0[]; // "bin2/CARD_Desc_R.bin"
extern const char data_020ab7d8[]; // "bin2/CARD_Sort2_#.bin"
extern const char data_020ab7f0[]; // "bin2/CARD_Genre.bin"
extern const char data_020ab804[]; // "bin2/CARD_Link.bin"
extern const char data_020ab818[]; // "bin2/CARD_Pack.bin"
extern const char data_020ab82c[]; // "bin2/CARD_Pass.bin"

// The alternate artworks and the names that count as others (0x02022e14-0x02023xxx, not
// decompiled). An artwork is a cid of its own, 0xED8-0xF13 and two more, standing for a base
// card and an artwork number.
BOOL Card_IsSameName(s32 cidA, s32 cidB);
s32 Card_GetBaseCid(s32 cid);
s32 Card_GetArtworkCid(s32 cid, s32 artwork);
// The archetype lists (0x02023750-0x020240f0, not decompiled).
BOOL Card_IsInArchetype(s32 cid, s32 archetype);

// An entry of a table of overlay 3 (0x0229c33c) that starts with a cid and an artwork number.
typedef struct {
    /* 0x0 */ u32 cid : 14;
    /* 0x0 */ u32 artwork : 3;
    /* 0x4 */ u32 unk_04;
} UnkStruct_ov003_0229c33c; // size 0x8

extern UnkStruct_ov003_0229c33c data_ov003_0229c33c[];

// The frame (CARD_FRAME_*) and token test of a card (0x02022d70, 0x020230ac; not decompiled).
s32 Card_GetFrame(s32 cid);
BOOL Card_IsToken(s32 cid);

extern const char data_020ab840[]; // "\n"
extern const char data_020ab844[]; // ""

// A large struct of overlay 3 (0x0229ac94, purpose open), of which this file reads only the
// list of tokens that make up a composed text (Text_Get). dsd cut it into several symbols: the
// count is reached through data_ov003_0229dd94 (+0x3100) and overlay 3 reaches the tokens
// through data_ov003_0229ddd0 (+0x313C).
typedef struct {
    /* 0x0000 */ u8 unk_0000[0x3138];
    /* 0x3138 */ s32 textTokenCount;
    /* 0x313C */ u32 textTokens[1]; // how many is not known yet
} UnkStruct_ov003_0229ac94;

extern UnkStruct_ov003_0229ac94 data_ov003_0229ac94;

// A token: the kind in bits 28-31, a value in bits 0-27.
#define TEXT_TOKEN_KIND(token) ((token) >> 28)
#define TEXT_TOKEN_VALUE(token) ((token) & 0x0FFFFFFF)

enum TextTokenKind {
    TEXT_TOKEN_NONE,
    TEXT_TOKEN_DLG,       // append dialog text `value`
    TEXT_TOKEN_NEWLINE,   // append "\n"
    TEXT_TOKEN_FORMAT,    // the text so far goes into the "%s" of dialog text `value`
    TEXT_TOKEN_INSERT,    // dialog text `value`, without its codes, goes into the "%s" so far
    TEXT_TOKEN_CARD_NAME, // the name of card `value` goes into the "%s" so far
    TEXT_TOKEN_RACE,      // the name of race `value`, the same way
    TEXT_TOKEN_ATTRIBUTE, // the name of attribute `value`, the same way
    TEXT_TOKEN_NUMBER,    // `value` goes into the "%d" so far
};

// The composed text.
extern char sComposedText[TEXT_BUFFER_SIZE];

// A dialog text from the ones Card_LoadDialogTexts loaded: `index` counts from CARD_DLG_FIRST.
// A macro: written as a static inline function, mwcc calls it instead of inlining it.
#define DIALOG_TEXT(index) \
    (sCardDb.files->dlgText + sCardDb.files->dlgIndex[index] - sCardDb.files->dlgIndex[0])

// A large struct at 0x0212406c (purpose open: it also holds the bits of Card_TestFlag), of
// which this file reads the word with the language settings. deck.c reads the language from
// the same word through data_0212646c, a symbol dsd cut out of the struct at +0x2400.
typedef struct {
    /* 0x0000 */ u8 unk_0000[0x2438];
    /* 0x2438 */ u32 unk_2438_0 : 8;
    /* 0x2438 */ u32 language : 3; // the game language; 0 is Japanese
    /* 0x2438 */ u32 unk_2438_11 : 3;
    /* 0x2438 */ u32 ruby : 1; // show the Japanese descriptions with furigana
} UnkStruct_0212406c;

// Declared as bytes and reached through a pointer cast (Card_GetRubyDesc): that is how the
// original loads the address and the field's offset apart. With the struct declared as an
// object, mwcc folds the offset into the address.
extern u8 data_0212406c[];

// Takes over `files` (cleared) as the block that holds the loaded files.
void Card_InitFiles(CardFiles *files) {
    sCardDb.files = files;
    MIi_CpuClear32(0, files, sizeof(CardFiles));
}

void Card_SetFiles(CardFiles *files) {
    sCardDb.files = files;
}

// Loads entries 500-579 of the dialog index and the texts of the first 79 (the last entry only
// says where the one before ends).
void Card_LoadDialogTexts(void) {
    s32 start;
    s32 size;

    sCardDb.files->dlgIndex = Heap_Alloc(CARD_DLG_COUNT * sizeof(u32), 4, 0);
    File_ReadPart(data_020ab6c4, sCardDb.files->dlgIndex, CARD_DLG_FIRST * sizeof(u32),
                  CARD_DLG_COUNT * sizeof(u32));
    start = sCardDb.files->dlgIndex[0];
    size = sCardDb.files->dlgIndex[CARD_DLG_COUNT - 1] - start;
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
    if (sCardDb.files->links != NULL) {
        Heap_Free(sCardDb.files->links);
        sCardDb.files->links = NULL;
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
    if (sCardDb.files->packs != NULL) {
        Heap_Free(sCardDb.files->packs);
        sCardDb.files->packs = NULL;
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
    sCardDb.packRefs = 0;
}

// Looks for `id` in the tree, starting at node *index. Returns its node, or NULL; *index is left
// at the last node visited.
CardCacheNode *CardCache_FindNode(s16 *index, s32 id) {
    CardCacheNode *node = &sCardDb.nodes[*index];

    while (TRUE) {
        if (node->key == id) {
            return node;
        }
        // The step to the next node is written in both branches: mwcc merges the two tails only
        // after it has allocated the registers, and written once after the if it keeps `id` out
        // of r1.
        if (node->key > id && node->left != -1) {
            *index = node->left;
            node = &sCardDb.nodes[*index];
        } else if (node->key < id && node->right != -1) {
            *index = node->right;
            node = &sCardDb.nodes[*index];
        } else {
            break;
        }
    }
    return NULL;
}

// Removes `id` from the cache and from the tree.
void CardCache_Remove(s16 id) {
    s16 index = sCardDb.root;
    CardCacheNode *node = CardCache_FindNode(&index, id);
    CardCacheNode *parent;
    CardCacheNode *pred;
    CardCacheNode *child;

    if (node == NULL) {
        return;
    }
    MI_CpuFill8(&sCardDb.cache[node->slot], 0xFF, sizeof(CardProp));
    if (node->left == -1 && node->right == -1) {
        if (node->parent != -1) {
            parent = &sCardDb.nodes[node->parent];
            if (parent->left == node->slot) {
                parent->left = -1;
            } else if (parent->right == node->slot) {
                parent->right = -1;
            }
        } else {
            sCardDb.root = 0;
        }
        MI_CpuFill8(&sCardDb.nodes[node->slot], 0xFF, sizeof(CardCacheNode));
    } else if (node->left != -1 && node->right != -1) {
        // Replace it with the largest node of its left subtree.
        pred = &sCardDb.nodes[node->left];
        while (pred->right != -1) {
            pred = &sCardDb.nodes[pred->right];
        }
        parent = &sCardDb.nodes[pred->parent];
        if (parent->left == pred->slot) {
            if (pred->left != -1) {
                child = &sCardDb.nodes[pred->left];
                parent->left = child->slot;
                child->parent = parent->slot;
            } else {
                parent->left = -1;
            }
        } else if (parent->right == pred->slot) {
            if (pred->left != -1) {
                child = &sCardDb.nodes[pred->left];
                parent->right = child->slot;
                child->parent = parent->slot;
            } else {
                parent->right = -1;
            }
        }
        pred->left = node->left;
        pred->right = node->right;
        pred->parent = node->parent;
        if (node->parent != -1) {
            parent = &sCardDb.nodes[node->parent];
            if (parent->left == node->slot) {
                parent->left = pred->slot;
            } else if (parent->right == node->slot) {
                parent->right = pred->slot;
            }
        } else {
            sCardDb.root = pred->slot;
        }
        if (node->left != -1) {
            sCardDb.nodes[node->left].parent = pred->slot;
        }
        if (node->right != -1) {
            sCardDb.nodes[node->right].parent = pred->slot;
        }
        MI_CpuFill8(&sCardDb.nodes[node->slot], 0xFF, sizeof(CardCacheNode));
    } else {
        s16 childIndex = node->left != -1 ? node->left : node->right;

        child = &sCardDb.nodes[childIndex];
        if (node->parent != -1) {
            parent = &sCardDb.nodes[node->parent];
            if (parent->left == node->slot) {
                parent->left = childIndex;
            } else if (parent->right == node->slot) {
                parent->right = childIndex;
            }
            child->parent = parent->slot;
        } else {
            child->parent = -1;
            sCardDb.root = child->slot;
        }
        MI_CpuFill8(&sCardDb.nodes[node->slot], 0xFF, sizeof(CardCacheNode));
    }
}

// Reads record `id` of CARD_Prop.bin into the next cache slot, dropping the oldest record if
// the cache is full. Returns the slot. `slot` is declared after `head` and assigned before it:
// with the initializers in the declarations their registers come out swapped.
s16 CardCache_ReadRecord(s32 id) {
    s32 head;
    s16 slot;

    slot = sCardDb.cacheTail;
    head = sCardDb.cacheHead;

    if ((slot + 1) % CARD_CACHE_SIZE == head) {
        CardCache_Remove(Card_GetPropIndex(sCardDb.cache[head].cid));
        sCardDb.cacheHead = (sCardDb.cacheHead + 1) % CARD_CACHE_SIZE;
    }
    File_ReadPart(data_020ab6ec, &sCardDb.cache[sCardDb.cacheTail], id * sizeof(CardProp),
                  sizeof(CardProp));
    sCardDb.cacheTail = (sCardDb.cacheTail + 1) % CARD_CACHE_SIZE;
    return slot;
}

// The record of internal id `id`, read into the cache, and added to the tree, if it is not
// there yet.
CardProp *CardCache_Get(s16 id) {
    s16 index = sCardDb.root;
    CardCacheNode *node = CardCache_FindNode(&index, id);
    s32 side = 1;
    s16 slot;

    if (node != NULL) {
        return &sCardDb.cache[node->slot];
    }
    slot = CardCache_ReadRecord(id);
    // Look again for the place of `id`, from the node the search stopped at: `side` says
    // which child of `node` the new node becomes.
    node = &sCardDb.nodes[index];
    while (TRUE) {
        if (node->key == -1) {
            break;
        }
        if (node->key > id) {
            if (node->left != -1) {
                index = node->left;
                node = &sCardDb.nodes[index];
            } else {
                side = -1;
                break;
            }
        } else if (node->key < id) {
            if (node->right != -1) {
                index = node->right;
                node = &sCardDb.nodes[index];
            } else {
                side = 1;
                break;
            }
        } else if (node->key == id) {
            return &sCardDb.cache[node->slot];
        }
    }
    if (node->slot == -1) {
        // An empty tree: the node becomes the root.
        node->key = id;
        node->slot = slot;
        node->left = -1;
        node->right = -1;
        node->parent = -1;
    } else {
        CardCacheNode *child;
        s16 parent;

        // The child is filled in in both branches: mwcc merges the two tails only after it
        // has allocated the registers, and written once after the if the stores come out with
        // other registers.
        if (side == -1) {
            node->left = slot;
            parent = node->slot;
            child = &sCardDb.nodes[node->left];
            child->key = id;
            child->slot = slot;
            child->left = -1;
            child->right = -1;
            child->parent = parent;
        } else {
            node->right = slot;
            parent = node->slot;
            child = &sCardDb.nodes[node->right];
            child->key = id;
            child->slot = slot;
            child->left = -1;
            child->right = -1;
            child->parent = parent;
        }
    }
    return &sCardDb.cache[slot];
}

// Loads CARD_IntID.bin, sets up an empty record cache and fills it with the cards of the four
// decks; with a language (>= 0), also loads the dialog texts.
void Card_LoadWithCache(s32 language) {
    s32 i;
    u32 j;
    Deck *deck;

    Card_FreeAll();
    sCardDb.files->intIds = File_Load(data_020ab700, 4, 0);
    sCardDb.cache = Heap_Alloc(CARD_CACHE_SIZE * sizeof(CardProp), 4, 0);
    sCardDb.nodes = Heap_Alloc(CARD_CACHE_SIZE * sizeof(CardCacheNode), 4, 0);
    MI_CpuFill8(sCardDb.cache, 0xFF, CARD_CACHE_SIZE * sizeof(CardProp));
    MI_CpuFill8(sCardDb.nodes, 0xFF, CARD_CACHE_SIZE * sizeof(CardCacheNode));
    sCardDb.cacheHead = 0;
    sCardDb.cacheTail = 0;
    sCardDb.root = 0;
    for (i = 0; i < 4; i++) {
        deck = &gDuelSetup.decks[i];
        for (j = 0; j < deck->mainCount; j++) {
            CardCache_Get(Card_GetPropIndex(deck->main[j]));
        }
        for (j = 0; j < deck->sideCount; j++) {
            CardCache_Get(Card_GetPropIndex(deck->side[j]));
        }
        for (j = 0; j < deck->extraCount; j++) {
            CardCache_Get(Card_GetPropIndex(deck->extra[j]));
        }
    }
    if (language >= 0) {
        sCardDb.files->language = language;
        Card_LoadDialogTexts();
    }
}

// Loads CARD_IntID.bin and the card names.
void Card_LoadNames(void) {
    sCardDb.files->intIds = File_Load(data_020ab700, 4, 0);
    sCardDb.files->names = File_Load(data_020ab748, 4, 0);
    sCardDb.files->index = File_Load(data_020ab730, 4, 0);
}

// The internal id of a card (CARD_IntID.bin); 0 for a cid out of range.
u16 Card_GetInternalId(s32 cid) {
    if (cid < CID_FIRST) {
        return 0;
    }
    if (cid >= CID_END) {
        return 0;
    }
    return sCardDb.files->intIds[cid - CID_FIRST];
}

// The index of a card's record in CARD_Prop.bin.
s32 Card_GetPropIndex(s32 cid) {
    return Card_GetInternalId(cid & CID_MASK) & INTERNAL_ID_INDEX_MASK;
}

BOOL Card_GetInternalIdBit15(s32 cid) {
    if (Card_GetInternalId(cid & CID_MASK) & INTERNAL_ID_FLAG_15) {
        return TRUE;
    }
    return FALSE;
}

BOOL Card_GetInternalIdBit14(s32 cid) {
    if (Card_GetInternalId(cid & CID_MASK) & INTERNAL_ID_FLAG_14) {
        return TRUE;
    }
    return FALSE;
}

// The cid of the card with internal id `id`.
s32 Card_GetCid(s32 id) {
    u32 cid;

    if (sCardDb.files->props != NULL) {
        cid = sCardDb.files->props[id].cid;
    } else {
        cid = CardCache_Get(id)->cid;
    }
    return cid;
}

// The name and the description of a card are in CARD_Name_#.bin and CARD_Desc_#.bin, at the
// offsets CARD_Indx_#.bin gives (see CardFiles). The four getters below, like Text_ReadDialog,
// read the index entries and then the text with the same two locals, `offset` and `size`.
// Three things in how they are written are there for the match (docs/toolchain.md, "Statements,
// arguments and addresses"). `offset` is reused: mwcc keeps its first assignment as a statement
// of its own, ahead of the call's other arguments, only because the variable is assigned again.
// `size` is computed at the end of each branch, which the compiler merges into one subtraction
// after the `if`. And the loaded index is read as *(index + n) instead of index[n], which puts
// the constant part of n in the load.

// The name of a card, from the loaded tables or from the files; three cards take theirs from
// the game texts.
const char *Card_GetName(s32 cid) {
    s32 id = Card_GetPropIndex(cid);
    s32 offset;
    s32 size;

    if (cid == CID_TERRORKING_SALMON) {
        return GameText_Get(0xC58);
    }
    if (cid == CID_D_D_TRAINER) {
        return GameText_Get(0xC59);
    }
    if (cid == CID_ABARE_USHIONI) {
        return GameText_Get(0xC5A);
    }
    if (sCardDb.files->index == NULL) {
        offset = id * 2 * sizeof(u32);
        File_ReadPart(data_020ab730, &sCardNameBuffer, offset, 3 * sizeof(u32));
        offset = sCardNameBuffer.index[0];
        size = sCardNameBuffer.index[2] - offset;
    } else {
        offset = *(sCardDb.files->index + id * 2);
        size = *(sCardDb.files->index + id * 2 + 2) - offset;
    }
    if (sCardDb.files->names == NULL) {
        File_ReadPart(data_020ab748, &sCardNameBuffer, offset, size);
        return sCardNameBuffer.text;
    }
    strcpy(sCardNameBuffer.text, sCardDb.files->names + offset);
    return sCardNameBuffer.text;
}

// The name with furigana (CARD_Name_R.bin, through CARD_Indx_R.bin), in Japanese only.
const char *Card_GetRubyName(s32 cid) {
    s32 offset;
    s32 size;

    if (sCardDb.files->language != 0) {
        return Card_GetName(cid);
    }
    offset = Card_GetPropIndex(cid) * 2 * sizeof(u32);
    File_ReadPart(data_020ab778, &sCardTextBuffer, offset, 3 * sizeof(u32));
    offset = sCardTextBuffer.index[0];
    size = sCardTextBuffer.index[2] - offset;
    File_ReadPart(data_020ab790, &sCardTextBuffer, offset, size);
    return sCardTextBuffer.text;
}

// The description of a card: the second offset of its index entry.
const char *Card_GetDesc(s32 cid) {
    s32 id = Card_GetPropIndex(cid);
    s32 offset;
    s32 size;

    if (sCardDb.files->index == NULL) {
        offset = (id * 2 + 1) * sizeof(u32);
        File_ReadPart(data_020ab730, &sCardTextBuffer, offset, 3 * sizeof(u32));
        offset = sCardTextBuffer.index[0];
        size = sCardTextBuffer.index[2] - offset;
    } else {
        offset = *(sCardDb.files->index + id * 2 + 1);
        size = *(sCardDb.files->index + id * 2 + 3) - offset;
    }
    File_ReadPart(data_020ab7a8, &sCardTextBuffer, offset, size);
    return sCardTextBuffer.text;
}

// The description with furigana (CARD_Desc_R.bin), when the game is in Japanese and the
// setting asks for it. It reads the game's language, not the one the names were loaded in.
const char *Card_GetRubyDesc(s32 cid) {
    UnkStruct_0212406c *settings = (UnkStruct_0212406c *)data_0212406c;
    s32 offset;
    s32 size;

    if (settings->language != 0 || !settings->ruby) {
        return Card_GetDesc(cid);
    }
    offset = (Card_GetPropIndex(cid) * 2 + 1) * sizeof(u32);
    File_ReadPart(data_020ab778, &sCardTextBuffer, offset, 3 * sizeof(u32));
    offset = sCardTextBuffer.index[0];
    size = sCardTextBuffer.index[2] - offset;
    File_ReadPart(data_020ab7c0, &sCardTextBuffer, offset, size);
    return sCardTextBuffer.text;
}

// The record of a card in CARD_Prop.bin, from the whole table or from the cache.
CardProp *Card_GetProp(s32 cid) {
    if (sCardDb.files->props != NULL) {
        return &sCardDb.files->props[Card_GetPropIndex(cid)];
    }
    return CardCache_Get(Card_GetPropIndex(cid));
}

// The place of a card when the cards are sorted by name (CARD_Sort_#.bin).
u16 Card_GetSortIndex(s32 cid) {
    s32 id = Card_GetPropIndex(cid);
    u16 *sort = sCardDb.files->sort;

    if (sort == NULL) {
        File_ReadPart(data_020ab760, &sCardNameBuffer, id * sizeof(u16), sizeof(u16));
        return sCardNameBuffer.sort;
    }
    return sort[id];
}

// The cid of the card at place `index` in name order (CARD_Sort2_#.bin, the inverse of
// CARD_Sort_#.bin).
s32 Card_GetSortedCid(s32 index) {
    File_ReadPart(data_020ab7d8, &sCardNameBuffer, index * sizeof(u16), sizeof(u16));
    return Card_GetCid(sCardNameBuffer.sort);
}

// Reads a card's 64 genre bits (CARD_Genre.bin) into genres[2].
void Card_GetGenres(s32 cid, u32 *genres) {
    s32 id = Card_GetPropIndex(cid);

    genres[1] = 0;
    genres[0] = 0;
    File_ReadPart(data_020ab7f0, genres, id * (2 * sizeof(u32)), 2 * sizeof(u32));
    DC_StoreRange(genres, 2 * sizeof(u32));
}

BOOL Card_HasGenre(s32 cid, s32 genre) {
    u32 genres[2];

    Card_GetGenres(cid, genres);
    return (genres[genre / 32] >> (genre & 31)) & 1;
}

// The cid that shows entry `index` of the overlay 3 table with its artwork.
s32 Card_GetOv3EntryArtworkCid(s32 index) {
    return Card_GetArtworkCid(data_ov003_0229c33c[index].cid, data_ov003_0229c33c[index].artwork);
}

void Card_LoadLinks(void) {
    sCardDb.files->links = File_Load(data_020ab804, 4, 0);
}

// The name checks: whether a card's name is X, or is always treated as X (a card text rule).
// They are the targets 0-12 of CARD_Link.bin (sNameChecks).

BOOL Card_IsNamedBlueEyesWhiteDragon(s32 cid) {
    return Card_IsSameName(CID_BLUE_EYES_WHITE_DRAGON, cid);
}

BOOL Card_IsNamedSkullServant(s32 cid) {
    if (cid == CID_SKULL_SERVANT || cid == CID_THE_LADY_IN_WIGHT) {
        return TRUE;
    }
    return FALSE;
}

BOOL Card_IsNamedDarkMagician(s32 cid) {
    return Card_IsSameName(CID_DARK_MAGICIAN, cid);
}

BOOL Card_IsNamedHarpieLady(s32 cid) {
    if (Card_IsSameName(CID_HARPIE_LADY, cid) || cid == CID_HARPIE_QUEEN) {
        return TRUE;
    }
    return FALSE;
}

BOOL Card_IsNamedUmi(s32 cid) {
    if (Card_IsSameName(CID_UMI, cid) || cid == CID_FORGOTTEN_TEMPLE_OF_THE_DEEP) {
        return TRUE;
    }
    return FALSE;
}

BOOL Card_IsNamedPolymerization(s32 cid) {
    return Card_IsSameName(CID_POLYMERIZATION, cid);
}

BOOL Card_IsNamedCyberDragon(s32 cid) {
    if (cid == CID_CYBER_DRAGON || cid == CID_PROTO_CYBER_DRAGON || cid == CID_CYBER_DRAGON_ZWEI) {
        return TRUE;
    }
    return FALSE;
}

BOOL Card_IsNamedBubbleman(s32 cid) {
    if (cid == CID_ELEMENTAL_HERO_BUBBLEMAN || cid == CID_ELEMENTAL_HERO_NEO_BUBBLEMAN) {
        return TRUE;
    }
    return FALSE;
}

BOOL Card_IsNamedDesFrog(s32 cid) {
    if (cid == CID_DES_FROG || cid == CID_DUPE_FROG) {
        return TRUE;
    }
    return FALSE;
}

BOOL Card_IsNamedNeos(s32 cid) {
    if (cid == CID_ELEMENTAL_HERO_NEOS || cid == CID_ELEMENTAL_HERO_NEOS_ALIUS) {
        return TRUE;
    }
    return FALSE;
}

BOOL Card_IsNamedAquaDolphin(s32 cid) {
    if (cid == CID_NEO_SPACIAN_AQUA_DOLPHIN || cid == CID_NEO_SPACIAN_MARINE_DOLPHIN) {
        return TRUE;
    }
    return FALSE;
}

BOOL Card_IsNamedGlowMoss(s32 cid) {
    if (cid == CID_NEO_SPACIAN_GLOW_MOSS || cid == CID_NEO_SPACIAN_TWINKLE_MOSS) {
        return TRUE;
    }
    return FALSE;
}

BOOL Card_IsNamedGenexController(s32 cid) {
    if (cid == CID_GENEX_CONTROLLER || cid == CID_GENEX_SPARE || cid == CID_GENEX_ALLY_REMOTE) {
        return TRUE;
    }
    return FALSE;
}

static const CardNameCheck sNameChecks[CARD_NAME_CHECK_COUNT] = {
    Card_IsNamedBlueEyesWhiteDragon,
    Card_IsNamedSkullServant,
    Card_IsNamedDarkMagician,
    Card_IsNamedHarpieLady,
    Card_IsNamedUmi,
    Card_IsNamedPolymerization,
    Card_IsNamedCyberDragon,
    Card_IsNamedBubbleman,
    Card_IsNamedDesFrog,
    Card_IsNamedNeos,
    Card_IsNamedAquaDolphin,
    Card_IsNamedGlowMoss,
    Card_IsNamedGenexController,
};

// Lists the cards linked to a card through CARD_Link.bin, both ways, that have bit 0 of their
// flags set (Card_TestFlag); a card may be listed more than once. With `out` NULL, only says
// whether there is one. Returns how many were written.
// The first loop compares a signed index with an unsigned count (sizeof), and the card count
// is a named local: in the original, both shape the code.
s32 Card_FindLinkedCards(s32 cid, u16 *out) {
    s32 count;
    CardLink *links;
    CardNameCheck check;
    s32 cardCount;
    CardLink *link;
    CardLink *other;
    s32 baseCid;
    BOOL matches[CARD_LINK_GROUP_FIRST]; // the base card against each name check and archetype
    s32 i;
    s32 j;
    s32 id;
    u16 linkCid;
    u16 target;
    s32 found;

    count = 0;
    links = sCardDb.files->links;
    baseCid = Card_GetBaseCid(cid);
    for (i = 0; i < sizeof(sNameChecks) / sizeof(sNameChecks[0]); i++) {
        matches[i] = sNameChecks[i](baseCid);
    }
    for (i = 0; i < CARD_ARCHETYPE_COUNT; i++) {
        matches[CARD_LINK_ARCHETYPE_FIRST + i] = Card_IsInArchetype(baseCid, i);
    }
    cardCount = gCardCount;
    for (i = 0; i < CARD_LINK_COUNT; i++) {
        link = &links[i];
        linkCid = link->cid;
        if (baseCid == linkCid) {
            // The card's own links: every card that fits the target.
            target = link->target;
            if (target < CARD_LINK_ARCHETYPE_FIRST) {
                check = sNameChecks[target];
                for (id = 1; id < cardCount; id++) {
                    found = Card_GetCid(id);
                    if (Card_TestFlag(found, 0) && check(found)) {
                        if (out == NULL) {
                            return TRUE;
                        }
                        out[count++] = found;
                    }
                }
            } else if (target < CARD_LINK_GROUP_FIRST) {
                for (id = 1; id < cardCount; id++) {
                    found = Card_GetCid(id);
                    if (Card_TestFlag(found, 0)
                        && Card_IsInArchetype(found, link->target - CARD_LINK_ARCHETYPE_FIRST)) {
                        if (out == NULL) {
                            return TRUE;
                        }
                        out[count++] = found;
                    }
                }
            } else if (target < CARD_LINK_CID_FIRST) {
                for (j = 0; j < CARD_LINK_COUNT; j++) {
                    other = &links[j];
                    if (other->target == link->target && i != j && Card_TestFlag(other->cid, 0)) {
                        if (out == NULL) {
                            return TRUE;
                        }
                        out[count++] = other->cid;
                    }
                }
            } else if (Card_TestFlag(target, 0)) {
                if (out == NULL) {
                    return TRUE;
                }
                out[count++] = target;
            }
        } else if (baseCid == link->target) {
            // Another card linked to this one.
            if (Card_TestFlag(linkCid, 0)) {
                if (out == NULL) {
                    return TRUE;
                }
                out[count++] = linkCid;
            }
        } else if (link->target < CARD_LINK_GROUP_FIRST && matches[link->target]) {
            // Another card linked to a name or an archetype this one has.
            if (Card_TestFlag(linkCid, 0)) {
                if (out == NULL) {
                    return TRUE;
                }
                out[count++] = linkCid;
            }
        }
    }
    return count;
}

// Loads CARD_Pack.bin on the first call; the others only count.
void Card_LoadPacks(void) {
    if (sCardDb.packRefs++ == 0) {
        sCardDb.files->packs = File_Load(data_020ab818, 4, 0);
    }
}

// The rarity of a card in its first pack; 2 for a card in no pack.
s32 Card_GetRarity(s32 cid) {
    s32 id = Card_GetPropIndex(cid);
    CardPack *packs = sCardDb.files->packs;
    CardPack *pack;
    s32 rarity;

    if (packs == NULL) {
        pack = &sCardTextBuffer.pack;
        File_ReadPart(data_020ab818, pack, id * sizeof(CardPack), sizeof(CardPack));
    } else {
        pack = &packs[id];
    }
    rarity = pack->rarity[0];
    if (pack->pack[0] == 0) {
        rarity = 2;
    }
    return rarity;
}

u8 Card_GetSlotRarity(s32 cid, s32 slot) {
    s32 id = Card_GetPropIndex(cid);
    CardPack *packs = sCardDb.files->packs;
    CardPack *pack;

    if (packs == NULL) {
        pack = &sCardTextBuffer.pack;
        File_ReadPart(data_020ab818, pack, id * sizeof(CardPack), sizeof(CardPack));
    } else {
        pack = &packs[id];
    }
    return pack->rarity[slot];
}

u8 Card_GetPack(s32 cid) {
    s32 id = Card_GetPropIndex(cid);
    CardPack *packs = sCardDb.files->packs;
    CardPack *pack;

    if (packs == NULL) {
        pack = &sCardTextBuffer.pack;
        File_ReadPart(data_020ab818, pack, id * sizeof(CardPack), sizeof(CardPack));
    } else {
        pack = &packs[id];
    }
    return pack->pack[0];
}

u8 Card_GetSlotPack(s32 cid, s32 slot) {
    s32 id = Card_GetPropIndex(cid);
    CardPack *packs = sCardDb.files->packs;
    CardPack *pack;

    if (packs == NULL) {
        pack = &sCardTextBuffer.pack;
        File_ReadPart(data_020ab818, pack, id * sizeof(CardPack), sizeof(CardPack));
    } else {
        pack = &packs[id];
    }
    return pack->pack[slot];
}

// Lists in `cids` the cards of a pack (CARD_Pack.bin), followed by a 0 if there is room; the
// packs of slot 1 are looked up in slot 1. CARD_PACK_ALL lists every card that is in a pack,
// apart from tokens, some frames and a few cards. Returns how many, or -1 when they do not fit.
s32 Card_ListPackCards(s32 pack, s32 *cids, s32 max) {
    s32 id;
    s32 slot;
    s32 count;
    s32 cid;

    slot = 0;
    if (pack >= CARD_PACK_SLOT1_FIRST && pack <= CARD_PACK_SLOT1_LAST) {
        slot = 1;
    }
    id = 1;
    count = 0;
    if (max == 0) {
        return -1;
    }
    for (; id < CARD_RECORD_COUNT; id++) {
        cid = Card_GetCid(id);
        if (pack == CARD_PACK_ALL) {
            switch (Card_GetFrame(cid)) {
            case CARD_FRAME_NORMAL:
            case CARD_FRAME_EFFECT:
            case CARD_FRAME_RITUAL:
            case CARD_FRAME_FUSION:
            case CARD_FRAME_SPELL:
            case CARD_FRAME_TRAP:
            case CARD_FRAME_SYNCHRO:
                if (!Card_IsToken(cid) && cid != CID_OBELISK_THE_TORMENTOR
                    && cid != CID_SLIFER_THE_SKY_DRAGON && cid != CID_THE_WINGED_DRAGON_OF_RA
                    && cid != CID_SPEED_WORLD_2 && cid != CID_SPEED_WORLD
                    && cid != CID_BLUE_EYES_WHITE_DRAGON_ART4 && cid != CID_SUMMONED_SKULL_ART3
                    && cid != CID_DARK_MAGICIAN_ART4 && cid != CID_RED_EYES_B_DRAGON_ART4
                    && cid != CID_BUSTER_BLADER_ART1 && cid != CID_OBELISK_THE_TORMENTOR_ART1
                    && cid != CID_THE_WINGED_DRAGON_OF_RA_ART1 && cid != CID_SHIBA_WARRIOR_TARO
                    && Card_GetPack(cid) != 0) {
                    if (count >= max) {
                        return -1;
                    }
                    cids[count++] = cid;
                }
                break;
            }
        } else if (pack == Card_GetSlotPack(cid, slot)) {
            if (count >= max) {
                return -1;
            }
            cids[count++] = cid;
        }
    }
    if (count < max) {
        cids[count] = 0;
    }
    return count;
}

// The cid of the card with a password (CARD_Pass.bin), or -1.
s32 Card_FindByPassword(u32 password) {
    s32 found = -1;
    s32 id;
    u32 *passwords;
    s32 cardCount;

    if (password == 0) {
        return found;
    }
    passwords = File_Load(data_020ab82c, 4, 0);
    cardCount = gCardCount;
    for (id = 1; id < cardCount; id++) {
        if (password == passwords[id] && Card_GetCid(id) >= CID_PASSWORD_FIRST) {
            found = Card_GetCid(id);
            break;
        }
    }
    if (passwords != NULL) {
        Heap_Free(passwords);
    }
    return found;
}

// Reads text `id` of DLG_Text_#.bin from the file, through DLG_Indx_#.bin.
char *Text_ReadDialog(s32 id) {
    s32 offset;
    s32 size;

    offset = id * sizeof(u32);
    File_ReadPart(data_020ab6c4, &sCardTextBuffer, offset, 2 * sizeof(u32));
    offset = sCardTextBuffer.index[0];
    size = sCardTextBuffer.index[1] - offset;
    File_ReadPart(data_020ab6d8, &sCardTextBuffer, offset, size);
    return sCardTextBuffer.text;
}

// The text functions below take either a text or a text id (TEXT_IS_ID), which they look up
// with Text_Get.
void Text_Copy(char *dest, const char *src) {
    if (TEXT_IS_ID(src)) {
        src = Text_Get((s32)src);
    }
    strcpy(dest, src);
}

void Text_Append(char *dest, const char *src) {
    if (TEXT_IS_ID(src)) {
        src = Text_Get((s32)src);
    }
    strcat(dest, src);
}

// Copies `format` to `dest` with its first "%s" replaced by `arg`.
void Text_FormatString(char *dest, const char *format, const char *arg) {
    *dest = '\0';
    if (TEXT_IS_ID(format)) {
        format = Text_Get((s32)format);
    }
    if (TEXT_IS_ID(arg)) {
        arg = Text_Get((s32)arg);
    }
    if (format == NULL) {
        return;
    }
    while (format[0] != '\0') {
        if (format[0] == '%' && format[1] == 's') {
            *dest = '\0';
            Text_Append(dest, arg);
            Text_Append(dest, format + 2);
            return;
        }
        *dest++ = *format++;
    }
    *dest = '\0';
}

// Copies `format` to `dest` with its first "%d" replaced by `value` (not negative).
void Text_FormatNumber(char *dest, const char *format, s32 value) {
    char digits[16];
    s32 i;

    *dest = '\0';
    if (TEXT_IS_ID(format)) {
        format = Text_Get((s32)format);
    }
    while (format[0] != '\0') {
        if (format[0] == '%' && format[1] == 'd') {
            *dest = '\0';
            i = sizeof(digits);
            digits[--i] = '\0';
            do {
                digits[--i] = value % 10 + '0';
                value /= 10;
            } while (value != 0);
            Text_Append(dest, &digits[i]);
            Text_Append(dest, format + 2);
            return;
        }
        *dest++ = *format++;
    }
    *dest = '\0';
}

// Copies `src` to `dest` without its codes, "@" followed by a digit.
void Text_StripCodes(char *dest, const char *src) {
    *dest = '\0';
    if (TEXT_IS_ID(src)) {
        src = Text_Get((s32)src);
    }
    if (src == NULL) {
        return;
    }
    while (src[0] != '\0') {
        if (src[0] == '@' && src[1] >= '0' && src[1] <= '9') {
            src += 2;
        } else {
            *dest++ = *src++;
        }
    }
    *dest = '\0';
}

// Text `id` of DLG_Text_#.bin, or, for TEXT_ID_COMPOSED, the text that overlay 3 has put
// together as a list of tokens.
const char *Text_Get(s32 id) {
    char format[TEXT_BUFFER_SIZE];
    char copy[TEXT_BUFFER_SIZE];
    char stripped[TEXT_BUFFER_SIZE];
    char name[TEXT_BUFFER_SIZE];
    char race[TEXT_BUFFER_SIZE];
    char attribute[TEXT_BUFFER_SIZE];
    char number[TEXT_BUFFER_SIZE];
    s32 i;
    u32 token;

    if (id == TEXT_ID_COMPOSED) {
        sComposedText[0] = '\0';
        for (i = 0; i < data_ov003_0229ac94.textTokenCount; i++) {
            token = data_ov003_0229ac94.textTokens[i];
            switch (TEXT_TOKEN_KIND(token)) {
            case TEXT_TOKEN_DLG:
                Text_Append(sComposedText, Text_ReadDialog(TEXT_TOKEN_VALUE(token)));
                break;
            case TEXT_TOKEN_NEWLINE:
                Text_Append(sComposedText, data_020ab840);
                break;
            case TEXT_TOKEN_FORMAT:
                Text_FormatString(format, sComposedText, Text_ReadDialog(TEXT_TOKEN_VALUE(token)));
                Text_Copy(sComposedText, format);
                break;
            case TEXT_TOKEN_INSERT:
                // The original reads the token again here, after the copy.
                Text_Copy(copy, sComposedText);
                Text_StripCodes(stripped,
                                Text_ReadDialog(TEXT_TOKEN_VALUE(data_ov003_0229ac94.textTokens[i])));
                Text_FormatString(sComposedText, copy, stripped);
                break;
            case TEXT_TOKEN_CARD_NAME:
                Text_FormatString(name, sComposedText, Card_GetName(TEXT_TOKEN_VALUE(token)));
                Text_Copy(sComposedText, name);
                break;
            case TEXT_TOKEN_RACE:
                Text_FormatString(race, sComposedText, Card_GetRaceText(TEXT_TOKEN_VALUE(token)));
                Text_Copy(sComposedText, race);
                break;
            case TEXT_TOKEN_ATTRIBUTE:
                Text_FormatString(attribute, sComposedText,
                                  Card_GetAttributeText(TEXT_TOKEN_VALUE(token)));
                Text_Copy(sComposedText, attribute);
                break;
            case TEXT_TOKEN_NUMBER:
                Text_FormatNumber(number, sComposedText, TEXT_TOKEN_VALUE(token));
                Text_Copy(sComposedText, number);
                break;
            }
        }
        return sComposedText;
    }
    return Text_ReadDialog(id);
}

// sCardTextBuffer and its size, for overlay 3.
char *Text_GetBuffer(void) {
    return sCardTextBuffer.text;
}

s32 Text_GetBufferSize(void) {
    return sizeof(sCardTextBuffer.text);
}

// The name of a race (from the dialog texts loaded by Card_LoadDialogTexts).
const char *Card_GetRaceText(s32 race) {
    if (race == CARD_RACE_NONE) {
        return data_020ab844;
    }
    return DIALOG_TEXT(CARD_DLG_RACE + race);
}

// The text of a type ("/Effect", "/Synchro", ...); the tuners share one, and the types between
// the token and the tuners show as effect monsters.
const char *Card_GetTypeText(s32 type) {
    if (type == CARD_TYPE_NORMAL) {
        return data_020ab844;
    }
    switch (type) {
    case CARD_TYPE_TUNER:
        type = CARD_TYPE_TEXT_TUNER;
        break;
    case CARD_TYPE_TUNER_EFFECT:
        type = CARD_TYPE_TEXT_TUNER;
        break;
    case CARD_TYPE_SYNCHRO:
        type = CARD_TYPE_TEXT_SYNCHRO;
        break;
    case CARD_TYPE_SYNCHRO_EFFECT:
        type = CARD_TYPE_TEXT_SYNCHRO_EFFECT;
        break;
    case CARD_TYPE_SYNCHRO_TUNER:
        type = CARD_TYPE_TEXT_SYNCHRO_TUNER;
        break;
    case CARD_TYPE_DARK_TUNER:
        type = CARD_TYPE_TEXT_DARK_TUNER;
        break;
    case CARD_TYPE_DARK_SYNCHRO:
        type = CARD_TYPE_TEXT_DARK_SYNCHRO;
        break;
    default:
        if (type > CARD_TYPE_TOKEN) {
            type = CARD_TYPE_EFFECT;
        }
        break;
    }
    return DIALOG_TEXT(CARD_DLG_TYPE + type);
}

const char *Card_GetAttributeText(s32 attribute) {
    if (attribute == CARD_ATTRIBUTE_NONE) {
        return data_020ab844;
    }
    return DIALOG_TEXT(CARD_DLG_ATTRIBUTE + attribute);
}

const char *Card_GetIconText(s32 icon) {
    if (icon == CARD_ICON_NONE) {
        return data_020ab844;
    }
    return DIALOG_TEXT(CARD_DLG_ICON + icon);
}

// The fields of a card's CARD_Prop.bin record.
s32 Card_GetRace(s32 cid) {
    return Card_GetProp(cid)->race;
}

s32 Card_GetAttribute(s32 cid) {
    return Card_GetProp(cid)->attribute;
}

s32 Card_GetLevel(s32 cid) {
    return Card_GetProp(cid)->level;
}

s32 Card_GetIcon(s32 cid) {
    return Card_GetProp(cid)->icon;
}

s32 Card_GetType(s32 cid) {
    return Card_GetProp(cid)->type;
}

// ATK and DEF; "?" is 0 here and CARD_STAT_UNKNOWN_SHOWN in the two after.
s32 Card_GetAtk(s32 cid) {
    u32 atk = Card_GetProp(cid)->atk;

    if (atk == CARD_STAT_UNKNOWN) {
        return 0;
    }
    return atk * 10;
}

s32 Card_GetDef(s32 cid) {
    u32 def = Card_GetProp(cid)->def;

    if (def == CARD_STAT_UNKNOWN) {
        return 0;
    }
    return def * 10;
}

s32 Card_GetShownAtk(s32 cid) {
    u32 atk = Card_GetProp(cid)->atk;

    if (atk == CARD_STAT_UNKNOWN) {
        return CARD_STAT_UNKNOWN_SHOWN;
    }
    return atk * 10;
}

s32 Card_GetShownDef(s32 cid) {
    u32 def = Card_GetProp(cid)->def;

    if (def == CARD_STAT_UNKNOWN) {
        return CARD_STAT_UNKNOWN_SHOWN;
    }
    return def * 10;
}

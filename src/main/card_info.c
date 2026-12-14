// The card database (include/card.h), part 4 of 5: a card's record, its place in name order,
// its genres, the cards linked to it (CARD_Link.bin), whose name it counts as, the packs it
// comes in and the cards of a pack (CARD_Pack.bin), and the card with a password
// (CARD_Pass.bin). See card_load.c for why the file is split; part 5 is card_text.c.
#pragma thumb on

#include "card.h"
#include "functions.h"
#include "os.h"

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

// Card_GetPropIndex (card.c). The original file defines it before these functions, which inline
// it; this part cannot see that definition, so it carries a copy until the parts are joined.
static inline s32 GetPropIndex(s32 cid) {
    return Card_GetInternalId(cid & CID_MASK) & INTERNAL_ID_INDEX_MASK;
}

// The record of a card in CARD_Prop.bin, from the whole table or from the cache.
CardProp *Card_GetProp(s32 cid) {
    if (sCardDb.files->props != NULL) {
        return &sCardDb.files->props[GetPropIndex(cid)];
    }
    return CardCache_Get(GetPropIndex(cid));
}

// The place of a card when the cards are sorted by name (CARD_Sort_#.bin).
u16 Card_GetSortIndex(s32 cid) {
    s32 id = GetPropIndex(cid);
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
    s32 id = GetPropIndex(cid);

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
    s32 id = GetPropIndex(cid);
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
    s32 id = GetPropIndex(cid);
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
    s32 id = GetPropIndex(cid);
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
    s32 id = GetPropIndex(cid);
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

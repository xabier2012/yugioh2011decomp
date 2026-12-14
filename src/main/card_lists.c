// The frame of a card, the tests on its type and frame, and the properties that the game keeps
// in tables of card ids instead of in CARD_Prop.bin: the cards that share a name, the alternate
// artworks, how a monster can be Summoned, Spell Speeds, turn counts, Speed Spells, and a number
// of card lists whose use is not known yet.
//
// The tables are this file's .rodata (0x0209ba10-0x0209c56c), sorted by size, as the compiler
// leaves them. They are not defined here yet: they still come from the delinked objects. The
// length of each one is the count its functions pass to the search.
#pragma thumb on

#include "card_lists.h"

#include "card.h"
#include "card_archetype.h"

// A cid and a value for it. The tables of these are sorted by cid.
typedef struct {
    /* 0x0 */ s16 cid;
    /* 0x2 */ s16 value;
} CardValue; // size 0x4

// Cards that count as having the same name are linked in a ring: `next` is another cid with the
// name of `cid`, and following the links comes back to the first one (Harpie Lady, Cyber Harpie
// Lady and Harpie Lady 1-3; the four Sheep Tokens; Umi and A Legendary Ocean).
typedef struct {
    /* 0x0 */ s16 cid;
    /* 0x2 */ s16 next;
} SameNameLink; // size 0x4

// An alternate artwork is a cid of its own (ARTWORK_CID_FIRST + its index in the table) that
// stands for artwork number `artwork` of the card `baseCid`.
typedef struct {
    /* 0x0 */ s16 baseCid;
    /* 0x2 */ s16 artwork;
} ArtworkRecord; // size 0x4

#define ARTWORK_CID_FIRST 0xED8
// The two artworks that keep an older cid (CID_POLYMERIZATION_ART1, CID_DARK_MAGICIAN_ART2)
// instead of the cid of their record.
#define ARTWORK_INDEX_POLYMERIZATION_ART1 0x23
#define ARTWORK_INDEX_DARK_MAGICIAN_ART2 7

// The other cards of the line of a monster that levels up: the LV monsters (Horus the Black
// Flame Dragon LV6: LV8; Ultimate Insect LV3: LV1 and LV5) and the Chrysalis monsters, with
// their Neo-Spacian. `second` is 0 when there is only one.
typedef struct {
    /* 0x0 */ s16 cid;
    /* 0x2 */ s16 first;
    /* 0x4 */ s16 second;
} LevelUpRecord; // size 0x6

// A monster that is not Tributed, Fusion or Synchro Summoned, in the kinds that
// Card_GetSpecialSummonKind and Card_GetExtraDeckSummonKind return. What tells the kinds apart is
// not known; the comments name some of the cards.
extern const s16 sSpecialSummonKind3Cids[3];    // kind 3: Harpie Lady Sisters, Wall Shadow
extern const s16 sSpecialSummonKind4Cids[0x1D]; // kind 4: Mirage Knight, Armed Dragon LV7, the /Assault Mode monsters
extern const s16 sSpecialSummonKind1Cids[0x37]; // kind 1: Great Moth, Gate Guardian, the Toon monsters, Chaos Sorcerer
extern const s16 sSpecialSummonKind2Cids[0x39]; // kind 2: Armed Dragon LV10, the Sacred Beasts, Judgment Dragon
extern const s16 sExtraDeckKind3Cids[4];    // kind 3: four cids without a card
extern const s16 sExtraDeckKind5Cids[4];    // kind 5: two Neo-Spacians and two Masked Heroes
extern const s16 sExtraDeckKind2Cids[6];    // kind 2: the Evil Hero Fusion Monsters
extern const s16 sExtraDeckKind4Cids[0x15]; // kind 4: XYZ-Dragon Cannon, the Neos and Gladiator Beast fusions
extern const s16 sExtraDeckKind1Cids[0x26]; // kind 1: Five-Headed Dragon, the Elemental Hero fusions

extern const s16 sTrapMonsterCids[9];    // Embodiment of Apophis, Metal Reflect Slime, Zoma the Spirit...
extern const s16 sNoSpecialSummonCids[0x30]; // The Winged Dragon of Ra, Gandora, Vanity's Fiend, the Wicked Gods...
extern const s16 sQuickEffectMonsterCids[0x76]; // Kuriboh, Sanga of the Thunder, Injection Fairy Lily, Honest...
extern const s16 sFusionSubstituteCids[8];    // King of the Swamp, Versago the Destroyer, the Hex-Sealed Fusions...
extern const s16 sRitualDjinnCids[5];    // the five Djinn of Rituals

// Lists whose use is not known; each comment names some of its cards.
extern const s16 data_0209bb5c[0x13]; // Maharaghi, Otohime, Tsukuyomi, Nightmare Penguin, Snowman Eater
extern const s16 data_0209bb1a[15];   // Victory Dragon and 14 cids without a card
extern const s16 data_0209ba9e[11];   // Skilled Dark Magician, Royal Magical Library, Tower of Babel
extern const s16 data_0209bae4[12];   // Big Core, the B.E.S. monsters, Ancient Gear Castle, Metal Shooter
extern const s16 data_0209bc4e[30];   // Kuriboh, Thunder Dragon, D.D. Crow, Hanewata, Swift Scarecrow
extern const s16 data_0209bc8c[36];   // Honest, the Heralds, Gravekeeper's Watcher, Effect Veiler
extern const s16 data_0209bd20[38];   // Watapon, Gorz the Emissary of Darkness, Tragoedia, Puppet King
extern const s16 data_0209ba5c[7];    // Fusion Gate, Royal Oppression, Mausoleum of the Emperor
extern const s16 data_0209bb38[18];   // Five-Headed Dragon, Cyber End Dragon, Arcana Knight Joker
extern const s16 data_0209ba20[4];    // Blindly Loyal Goblin, Mataza the Zapper, Botanical Lion
extern const s16 data_0209ba3a[5];    // Speed World 2, Speed World, Amplifier, Spiritualism
extern const s16 data_0209ba10[1];    // cid 0x1A9F, which has no card
extern const s16 data_0209ba44[6];    // Spirit Message "I", "N", "A", "L", The Second and Third Sarcophagus
extern const s16 data_0209ba8c[9];    // Phantom of Chaos, Neo-Spacian Dark Panther, Hundred Eyes Dragon
extern const s16 data_0209bafc[15];   // Kunai with Chain, Metalmorph, Blast with Chain, Hero Ring

extern const SameNameLink sSameNameRing[0x2E];
extern const ArtworkRecord sArtworks[0x3C];
extern const LevelUpRecord sLevelUpCids[0x23];
extern const CardValue sTurnCounts[14];   // turn counts, first table
extern const CardValue sTurnCounts2[31];   // turn counts, second table
extern const CardValue sSpellCounterLimits[0x18]; // Spell Counter limits
extern const CardValue data_0209bab4[6];    // see func_02023600
extern const CardValue sAssaultModeCounterparts[12];   // each /Assault Mode monster and its base monster
extern const SpeedSpellRecord sSpeedSpells[SPEED_SPELL_COUNT];

// A card that is not a Spell or Trap Card. Card_GetType gives the type of cid 0 too, so 0 is
// ruled out apart.
#define CARD_IS_MONSTER(cid, type) ((cid) != 0 && (type) != CARD_TYPE_SPELL && (type) != CARD_TYPE_TRAP)

// The frame (CARD_FRAME_*) the card is drawn with.
s32 Card_GetFrame(s32 cid) {
    switch (Card_GetType(cid)) {
    case CARD_TYPE_NORMAL:
        return CARD_FRAME_NORMAL;
    case CARD_TYPE_EFFECT:
        return CARD_FRAME_EFFECT;
    case CARD_TYPE_FUSION:
        return CARD_FRAME_FUSION;
    case CARD_TYPE_FUSION_EFFECT:
        return CARD_FRAME_FUSION;
    case CARD_TYPE_RITUAL:
        return CARD_FRAME_RITUAL;
    case CARD_TYPE_RITUAL_EFFECT:
        return CARD_FRAME_RITUAL;
    case CARD_TYPE_TOON:
        return CARD_FRAME_EFFECT;
    case CARD_TYPE_SPIRIT:
        return CARD_FRAME_EFFECT;
    case CARD_TYPE_UNION:
        return CARD_FRAME_EFFECT;
    case CARD_TYPE_GEMINI:
        return CARD_FRAME_EFFECT;
    case CARD_TYPE_TOKEN:
        return CARD_FRAME_TOKEN;
    case CARD_TYPE_11:
        // No record has this type. With the three Egyptian Gods (cids 0x1386-0x1388) this gives
        // frames 4, 5 and 6, which no other type uses.
        return cid - (CID_OBELISK_THE_TORMENTOR - 4);
    case CARD_TYPE_SPELL:
        return CARD_FRAME_SPELL;
    case CARD_TYPE_TRAP:
        return CARD_FRAME_TRAP;
    case CARD_TYPE_TUNER:
        return CARD_FRAME_NORMAL;
    case CARD_TYPE_TUNER_EFFECT:
        return CARD_FRAME_EFFECT;
    case CARD_TYPE_SYNCHRO:
        return CARD_FRAME_SYNCHRO;
    case CARD_TYPE_SYNCHRO_EFFECT:
        return CARD_FRAME_SYNCHRO;
    case CARD_TYPE_SYNCHRO_TUNER:
        return CARD_FRAME_SYNCHRO;
    case CARD_TYPE_DARK_TUNER:
        return CARD_FRAME_EFFECT;
    case CARD_TYPE_DARK_SYNCHRO:
        return CARD_FRAME_DARK_SYNCHRO;
    }
    return CARD_FRAME_NORMAL;
}

// Whether `cid` is one of the `count` cids of `list`, which is sorted (binary search).
BOOL CardList_Contains(s32 cid, const s16 *list, s32 count) {
    s32 low = 0;

    // The upper bound of the search stays in `count`; a variable of its own compiles differently.
    count--;
    while (low < count) {
        s32 mid = (low + count) >> 1;

        if (list[mid] < cid) {
            low = mid + 1;
        } else {
            count = mid;
        }
    }
    if (cid == list[low]) {
        return TRUE;
    }
    return FALSE;
}

// The record of `cid` in `table`, or NULL: `count` records of `size` bytes that start with an
// s16 cid and are sorted by it (binary search).
void *CardTable_Find(s32 cid, const void *table, s32 count, s32 size) {
    s32 low = 0;
    s32 high = count - 1;
    const s16 *record;

    while (low < high) {
        s32 mid = (low + high) >> 1;

        if (*(const s16 *)((const u8 *)table + mid * size) < cid) {
            low = mid + 1;
        } else {
            high = mid;
        }
    }
    record = (const s16 *)((const u8 *)table + low * size);
    if (cid != *record) {
        record = NULL;
    }
    return (void *)record;
}

// The next card of the same-name ring of `cid`, or `cid` itself when it is in no ring.
s32 Card_GetNextSameName(s32 cid) {
    const SameNameLink *link =
        CardTable_Find(cid, sSameNameRing, ARRAY_COUNT(sSameNameRing), sizeof(SameNameLink));

    if (link != NULL) {
        cid = link->next;
    }
    return cid;
}

// Whether `otherCid` is `cid` or a card of its same-name ring.
BOOL Card_IsInSameNameRing(s32 cid, s32 otherCid) {
    SameNameLink *link;

    if (cid == otherCid) {
        return TRUE;
    }
    link = CardTable_Find(cid, sSameNameRing, ARRAY_COUNT(sSameNameRing), sizeof(SameNameLink));
    while (link != NULL && link->next != cid) {
        if (link->next == otherCid) {
            return TRUE;
        }
        link = CardTable_Find(link->next, sSameNameRing, ARRAY_COUNT(sSameNameRing), sizeof(SameNameLink));
    }
    return FALSE;
}

// The card an alternate artwork stands for; any other cid is returned as it is. Two artworks
// are older cids, outside the table.
s32 Card_GetBaseCid(s32 cid) {
    // ARRAY_COUNT is unsigned, and so is the second comparison in the original.
    if (cid >= ARTWORK_CID_FIRST && cid < ARTWORK_CID_FIRST + ARRAY_COUNT(sArtworks)) {
        return sArtworks[cid - ARTWORK_CID_FIRST].baseCid;
    }
    switch (cid) {
    case CID_POLYMERIZATION_ART1:
        return CID_POLYMERIZATION;
    case CID_DARK_MAGICIAN_ART2:
        return CID_DARK_MAGICIAN;
    }
    return cid;
}

// The artwork number of an alternate artwork, and 0 for any other cid.
s32 Card_GetArtwork(s32 cid) {
    if (cid >= ARTWORK_CID_FIRST && cid < ARTWORK_CID_FIRST + ARRAY_COUNT(sArtworks)) {
        return sArtworks[cid - ARTWORK_CID_FIRST].artwork;
    }
    switch (cid) {
    case CID_POLYMERIZATION_ART1:
        return 1;
    case CID_DARK_MAGICIAN_ART2:
        return 2;
    default:
        return 0;
    }
}

// The cid of artwork number `artwork` of the card `cid`, or `cid` if it has no such artwork.
s32 Card_GetArtworkCid(s32 cid, s32 artwork) {
    u32 index;

    for (index = 0; index < ARRAY_COUNT(sArtworks); index++) {
        if (cid == sArtworks[index].baseCid && artwork == sArtworks[index].artwork) {
            if (index == ARTWORK_INDEX_POLYMERIZATION_ART1) {
                return CID_POLYMERIZATION_ART1;
            }
            if (index == ARTWORK_INDEX_DARK_MAGICIAN_ART2) {
                return CID_DARK_MAGICIAN_ART2;
            }
            return ARTWORK_CID_FIRST + index;
        }
    }
    return cid;
}

// Whether the two cids are the same card: the same base card or two of a same-name ring.
BOOL Card_IsSameName(s32 cid, s32 otherCid) {
    s32 baseCid = Card_GetBaseCid(cid);

    return Card_IsInSameNameRing(baseCid, Card_GetBaseCid(otherCid));
}

BOOL Card_IsSpell(s32 cid) {
    if (Card_GetType(cid) == CARD_TYPE_SPELL) {
        return TRUE;
    }
    return FALSE;
}

BOOL Card_IsTrap(s32 cid) {
    if (Card_GetType(cid) == CARD_TYPE_TRAP) {
        return TRUE;
    }
    return FALSE;
}

// A Normal Monster, Tuner or not.
BOOL Card_IsNormalMonster(s32 cid) {
    s32 type = Card_GetType(cid);

    if (type == CARD_TYPE_NORMAL || type == CARD_TYPE_TUNER) {
        return TRUE;
    }
    return FALSE;
}

// A monster with an effect, whatever its frame.
BOOL Card_IsEffectMonster(s32 cid) {
    switch (Card_GetType(cid)) {
    case CARD_TYPE_EFFECT:
    case CARD_TYPE_FUSION_EFFECT:
    case CARD_TYPE_RITUAL_EFFECT:
    case CARD_TYPE_TOON:
    case CARD_TYPE_SPIRIT:
    case CARD_TYPE_UNION:
    case CARD_TYPE_GEMINI:
    case CARD_TYPE_11:
    case CARD_TYPE_TUNER_EFFECT:
    case CARD_TYPE_SYNCHRO_EFFECT:
    case CARD_TYPE_SYNCHRO_TUNER:
    case CARD_TYPE_DARK_TUNER:
    case CARD_TYPE_DARK_SYNCHRO:
        return TRUE;
    default:
        return FALSE;
    }
}

BOOL Card_IsFusion(s32 cid) {
    if (Card_GetFrame(cid) == CARD_FRAME_FUSION) {
        return TRUE;
    }
    return FALSE;
}

// A Synchro or Dark Synchro Monster. The frame tests of two or three values are `switch`es:
// written with `||`, the compiler joins the neighbouring values in one range test.
BOOL Card_IsSynchro(s32 cid) {
    switch (Card_GetFrame(cid)) {
    case CARD_FRAME_SYNCHRO:
    case CARD_FRAME_DARK_SYNCHRO:
        return TRUE;
    default:
        return FALSE;
    }
}

BOOL Card_IsDarkSynchro(s32 cid) {
    if (Card_GetFrame(cid) == CARD_FRAME_DARK_SYNCHRO) {
        return TRUE;
    }
    return FALSE;
}

// A Fusion, Synchro or Dark Synchro Monster.
BOOL Card_IsExtraDeckMonster(s32 cid) {
    switch (Card_GetFrame(cid)) {
    case CARD_FRAME_FUSION:
    case CARD_FRAME_SYNCHRO:
    case CARD_FRAME_DARK_SYNCHRO:
        return TRUE;
    default:
        return FALSE;
    }
}

BOOL Card_IsRitual(s32 cid) {
    if (Card_GetFrame(cid) == CARD_FRAME_RITUAL) {
        return TRUE;
    }
    return FALSE;
}

BOOL Card_IsToken(s32 cid) {
    if (Card_GetType(cid) == CARD_TYPE_TOKEN) {
        return TRUE;
    }
    return FALSE;
}

BOOL Card_IsToonMonster(s32 cid) {
    if (Card_GetType(cid) == CARD_TYPE_TOON) {
        return TRUE;
    }
    return FALSE;
}

BOOL Card_IsSpiritMonster(s32 cid) {
    if (Card_GetType(cid) == CARD_TYPE_SPIRIT) {
        return TRUE;
    }
    return FALSE;
}

BOOL Card_IsUnionMonster(s32 cid) {
    if (Card_GetType(cid) == CARD_TYPE_UNION) {
        return TRUE;
    }
    return FALSE;
}

BOOL Card_IsGeminiMonster(s32 cid) {
    if (Card_GetType(cid) == CARD_TYPE_GEMINI) {
        return TRUE;
    }
    return FALSE;
}

// A Tuner of any kind, Dark Tuners included.
BOOL Card_IsTuner(s32 cid) {
    switch (Card_GetType(cid)) {
    case CARD_TYPE_TUNER:
    case CARD_TYPE_TUNER_EFFECT:
    case CARD_TYPE_SYNCHRO_TUNER:
    case CARD_TYPE_DARK_TUNER:
        return TRUE;
    default:
        return FALSE;
    }
}

BOOL Card_IsDarkTuner(s32 cid) {
    if (Card_GetType(cid) == CARD_TYPE_DARK_TUNER) {
        return TRUE;
    }
    return FALSE;
}

// Stores in `cids` (two entries; may be NULL) the other cards of the level-up line of `cid` and
// returns how many there are: 0, 1 or 2. With one, cids[1] is 0.
s32 Card_GetLevelUpCids(s32 cid, s32 *cids) {
    s32 unused[2];
    LevelUpRecord *record = CardTable_Find(cid, sLevelUpCids, ARRAY_COUNT(sLevelUpCids), sizeof(LevelUpRecord));
    s16 second;
    s32 hasSecond;

    if (cids == NULL) {
        cids = unused;
    }
    if (record != NULL) {
        cids[0] = record->first;
        second = record->second;
        cids[1] = second;
        if (second > 0) {
            hasSecond = 1;
        } else {
            hasSecond = 0;
        }
        return hasSecond + 1;
    }
    return 0;
}

// 0 for a card that is not a monster of genre 0x16; for those, 2 if it is in the list and 1 if
// not. The listed monsters have an effect when they are flipped face-up without being FLIP
// monsters, so genre 0x16 may be the flip effects.
s32 func_02023188(s32 cid) {
    s32 type = Card_GetType(cid);

    if (CARD_IS_MONSTER(cid, type) && Card_HasGenre(cid, 0x16)) {
        if (CardList_Contains(cid, data_0209bb5c, ARRAY_COUNT(data_0209bb5c))) {
            return 2;
        }
        return 1;
    }
    return 0;
}

// 1 to 4 for the monsters of the four lists of monsters that are only Special Summoned, and 0
// for the rest. Card_CanBeSpecialSummoned refuses kinds 2 and 4, so those may be the ones that
// only their own way of Summoning brings out.
s32 Card_GetSpecialSummonKind(s32 cid) {
    if (CardList_Contains(cid, sSpecialSummonKind1Cids, ARRAY_COUNT(sSpecialSummonKind1Cids))) {
        return 1;
    }
    if (CardList_Contains(cid, sSpecialSummonKind2Cids, ARRAY_COUNT(sSpecialSummonKind2Cids))) {
        return 2;
    }
    if (CardList_Contains(cid, sSpecialSummonKind3Cids, ARRAY_COUNT(sSpecialSummonKind3Cids))) {
        return 3;
    }
    if (CardList_Contains(cid, sSpecialSummonKind4Cids, ARRAY_COUNT(sSpecialSummonKind4Cids))) {
        return 4;
    }
    return 0;
}

// 1 to 5 for the Fusion Monsters of five lists; of the rest, 4 for a Synchro or Dark Synchro
// Monster and 0 for any other card. Kind 4 are the Fusion Monsters that are Summoned without
// Polymerization (XYZ-Dragon Cannon, the Neos fusions), which is what they share with Synchros.
s32 Card_GetExtraDeckSummonKind(s32 cid) {
    s32 kind;

    if (CardList_Contains(cid, sExtraDeckKind1Cids, ARRAY_COUNT(sExtraDeckKind1Cids))) {
        return 1;
    }
    if (CardList_Contains(cid, sExtraDeckKind4Cids, ARRAY_COUNT(sExtraDeckKind4Cids))) {
        return 4;
    }
    // Set this early: that is where the original loads the 4.
    kind = 4;
    if (CardList_Contains(cid, sExtraDeckKind5Cids, ARRAY_COUNT(sExtraDeckKind5Cids))) {
        return 5;
    }
    if (CardList_Contains(cid, sExtraDeckKind2Cids, ARRAY_COUNT(sExtraDeckKind2Cids))) {
        return 2;
    }
    if (CardList_Contains(cid, sExtraDeckKind3Cids, ARRAY_COUNT(sExtraDeckKind3Cids))) {
        return 3;
    }
    if (Card_IsSynchro(cid) == FALSE) {
        kind = 0;
    }
    return kind;
}

// A monster that cannot be Normal Summoned: by its frame (Ritual, Fusion, Synchro, Dark Synchro)
// or, with any other monster frame, by being in the Card_GetSpecialSummonKind lists.
BOOL Card_IsSpecialSummonOnly(s32 cid) {
    s32 frame = Card_GetFrame(cid);

    switch (frame) {
    case CARD_FRAME_NORMAL:
    case CARD_FRAME_SPELL:
    case CARD_FRAME_TRAP:
        return FALSE;
    case CARD_FRAME_RITUAL:
    case CARD_FRAME_FUSION:
    case CARD_FRAME_SYNCHRO:
    case CARD_FRAME_DARK_SYNCHRO:
        return TRUE;
    }
    if (Card_GetSpecialSummonKind(cid) > 0) {
        return TRUE;
    }
    return FALSE;
}

// A monster that can be Normal Summoned. Rare Metal Dragon and Wulf, Lightsworn Beast cannot,
// and are in none of the Special Summon lists.
BOOL Card_CanBeNormalSummoned(s32 cid) {
    s32 type = Card_GetType(cid);

    if (!CARD_IS_MONSTER(cid, type)) {
        return FALSE;
    }
    if (cid == CID_RARE_METAL_DRAGON || cid == CID_WULF_LIGHTSWORN_BEAST) {
        return FALSE;
    }
    if (!Card_IsSpecialSummonOnly(cid)) {
        return TRUE;
    }
    return FALSE;
}

// A Synchro or Dark Synchro Monster, or a Fusion Monster of kind 4.
BOOL Card_IsSynchroOrExtraDeckKind4(s32 cid) {
    if (Card_IsSynchro(cid)) {
        return TRUE;
    }
    if (Card_GetExtraDeckSummonKind(cid) == 4) {
        return TRUE;
    }
    return FALSE;
}

// Whether Card_GetExtraDeckSummonKind gives 0 to 3 for `cid`.
BOOL func_02023354(s32 cid) {
    switch (Card_GetExtraDeckSummonKind(cid)) {
    case 0:
    case 1:
    case 2:
    case 3:
        return TRUE;
    default:
        return FALSE;
    }
}

// A Trap Card that is Summoned as a monster.
BOOL Card_IsTrapMonster(s32 cid) {
    return CardList_Contains(cid, sTrapMonsterCids, ARRAY_COUNT(sTrapMonsterCids));
}

// Victory Dragon and 14 cids without a card.
BOOL func_02023388(s32 cid) {
    return CardList_Contains(cid, data_0209bb1a, ARRAY_COUNT(data_0209bb1a));
}

// Whether an effect can Special Summon the monster. The name comes from what it refuses:
// Spirit monsters, the list of func_02023388, the monsters whose text says they cannot be
// Special Summoned (sNoSpecialSummonCids), Fusion and Synchro Monsters of Card_GetExtraDeckSummonKind 1,
// 2, 3 and 5, and the other monsters of Card_GetSpecialSummonKind 2 and 4.
BOOL Card_CanBeSpecialSummoned(s32 cid) {
    BOOL isSpirit = Card_GetType(cid) == CARD_TYPE_SPIRIT;

    if (isSpirit) {
        return FALSE;
    }
    if (CardList_Contains(cid, data_0209bb1a, ARRAY_COUNT(data_0209bb1a))) {
        return FALSE;
    }
    if (CardList_Contains(cid, sNoSpecialSummonCids, ARRAY_COUNT(sNoSpecialSummonCids))) {
        return FALSE;
    }
    if (Card_IsExtraDeckMonster(cid)) {
        s32 kind = Card_GetExtraDeckSummonKind(cid);

        if (kind != 0 && kind != 4) {
            return FALSE;
        }
    } else {
        s32 kind = Card_GetSpecialSummonKind(cid);

        if (kind == 2 || kind == 4) {
            return FALSE;
        }
    }
    return TRUE;
}

// TRUE for a Synchro or Dark Synchro Monster and for a card of Card_GetExtraDeckSummonKind 0,
// except the Gem-Knight cards and three Fusion Monsters. What it decides is not known.
BOOL func_02023410(s32 cid) {
    if (Card_IsSynchro(cid)) {
        return TRUE;
    }
    if (Archetype_IsGemKnight(cid)) {
        return FALSE;
    }
    if (cid == CID_DRAGON_KNIGHT_DRACO_EQUISTE || cid == CID_ULTIMATE_AXON_KICKER
        || cid == CID_SUPREME_ARCANITE_MAGICIAN) {
        return FALSE;
    }
    if (Card_GetExtraDeckSummonKind(cid) == 0) {
        return TRUE;
    }
    return FALSE;
}

// The Spell Speed of the card's effect: 2 for Quick-Play Spells, Traps and the monsters with a
// Quick Effect, 3 for Counter Traps and 1 for the rest.
s32 Card_GetSpellSpeed(s32 cid) {
    s32 race = Card_GetRace(cid);
    s32 icon = Card_GetIcon(cid);

    if (race != CARD_RACE_SPELL) {
        if (race == CARD_RACE_TRAP) {
            if (icon == CARD_ICON_COUNTER) {
                return 3;
            }
            return 2;
        }
    } else {
        if (icon == CARD_ICON_QUICK_PLAY) {
            return 2;
        }
        return 1;
    }
    if (CardList_Contains(cid, sQuickEffectMonsterCids, ARRAY_COUNT(sQuickEffectMonsterCids))) {
        return 2;
    }
    return 1;
}

#define TURN_COUNT_NO_LIMIT 0xFFF

// The number of turns the card counts (Swords of Revealing Light: 3; Final Countdown: -20), 0
// for a card that counts none and 0xFFFF for one that counts without a limit (Wave-Motion
// Cannon). What the sign tells is not known.
s32 Card_GetTurnCount(s32 cid) {
    CardValue *record = CardTable_Find(cid, sTurnCounts, ARRAY_COUNT(sTurnCounts), sizeof(CardValue));
    s32 count;

    if (record != NULL) {
        count = record->value;
        if (count == TURN_COUNT_NO_LIMIT) {
            return 0xFFFF;
        }
    } else {
        CardValue *otherRecord =
            CardTable_Find(cid, sTurnCounts2, ARRAY_COUNT(sTurnCounts2), sizeof(CardValue));

        if (otherRecord != NULL) {
            count = otherRecord->value;
            if (count == TURN_COUNT_NO_LIMIT) {
                return 0xFFFF;
            }
        } else {
            count = 0;
        }
    }
    return count;
}

// How many Spell Counters the card can hold (Royal Magical Library: 3; 255 for the ones without
// a limit), or 0 for a card that holds none.
s32 Card_GetSpellCounterLimit(s32 cid) {
    CardValue *record = CardTable_Find(cid, sSpellCounterLimits, ARRAY_COUNT(sSpellCounterLimits), sizeof(CardValue));

    if (record != NULL) {
        return record->value;
    }
    return 0;
}

// The list tests from here to func_02023650 have no name because what they decide is not known.
// The comments on the lists name some of their cards.

BOOL func_0202351c(s32 cid) {
    return CardList_Contains(cid, data_0209ba9e, ARRAY_COUNT(data_0209ba9e));
}

BOOL func_0202352c(s32 cid) {
    return CardList_Contains(cid, data_0209bae4, ARRAY_COUNT(data_0209bae4));
}

BOOL func_0202353c(s32 cid) {
    return CardList_Contains(cid, data_0209bc4e, ARRAY_COUNT(data_0209bc4e));
}

BOOL func_0202354c(s32 cid) {
    if (CardList_Contains(cid, data_0209bc4e, ARRAY_COUNT(data_0209bc4e))) {
        return TRUE;
    }
    return CardList_Contains(cid, data_0209bc8c, ARRAY_COUNT(data_0209bc8c));
}

BOOL func_02023574(s32 cid) {
    return CardList_Contains(cid, data_0209bd20, ARRAY_COUNT(data_0209bd20));
}

BOOL func_02023584(s32 cid) {
    return CardList_Contains(cid, data_0209ba5c, ARRAY_COUNT(data_0209ba5c));
}

// A monster that can take the place of a Fusion Material Monster.
BOOL Card_IsFusionSubstitute(s32 cid) {
    return CardList_Contains(cid, sFusionSubstituteCids, ARRAY_COUNT(sFusionSubstituteCids));
}

// The only test that is TRUE for the cards that are not in its list.
BOOL func_020235a4(s32 cid) {
    if (CardList_Contains(cid, data_0209bb38, ARRAY_COUNT(data_0209bb38))) {
        return FALSE;
    }
    return TRUE;
}

BOOL func_020235c0(s32 cid) {
    return CardList_Contains(cid, data_0209ba20, ARRAY_COUNT(data_0209ba20));
}

BOOL func_020235d0(s32 cid) {
    return CardList_Contains(cid, data_0209ba3a, ARRAY_COUNT(data_0209ba3a));
}

BOOL func_020235e0(s32 cid) {
    return CardList_Contains(cid, data_0209ba10, ARRAY_COUNT(data_0209ba10));
}

BOOL func_020235f0(s32 cid) {
    return CardList_Contains(cid, data_0209ba44, ARRAY_COUNT(data_0209ba44));
}

// The value of `cid` in a table of six cids without a card (0x164A-0x164F, with the values
// 0x165C-0x1661, which have no card either), or 0.
s32 func_02023600(s32 cid) {
    CardValue *record = CardTable_Find(cid, data_0209bab4, ARRAY_COUNT(data_0209bab4), sizeof(CardValue));

    if (record != NULL) {
        return record->value;
    }
    return 0;
}

// The /Assault Mode monster of a monster that has one, the base monster of an /Assault Mode
// monster, and 0 for any other card.
s32 Card_GetAssaultModeCounterpart(s32 cid) {
    CardValue *record = CardTable_Find(cid, sAssaultModeCounterparts, ARRAY_COUNT(sAssaultModeCounterparts), sizeof(CardValue));

    if (record != NULL) {
        return record->value;
    }
    return 0;
}

BOOL func_02023640(s32 cid) {
    return CardList_Contains(cid, data_0209ba8c, ARRAY_COUNT(data_0209ba8c));
}

BOOL func_02023650(s32 cid) {
    return CardList_Contains(cid, data_0209bafc, ARRAY_COUNT(data_0209bafc));
}

// What the three cards share is not known.
BOOL func_02023660(s32 cid) {
    if (cid == CID_TRAP_OF_DARKNESS || cid == CID_FAKE_FEATHER || cid == CID_JUNK_COLLECTOR) {
        return TRUE;
    }
    return FALSE;
}

BOOL Card_IsRitualDjinn(s32 cid) {
    return CardList_Contains(cid, sRitualDjinnCids, ARRAY_COUNT(sRitualDjinnCids));
}

// The record of a Speed Spell, or NULL for any other card.
const SpeedSpellRecord *Card_GetSpeedSpellRecord(s32 cid) {
    if (Archetype_IsSpeedSpell(cid)) {
        if (cid < CID_SPEED_WORLD) {
            cid += SPEED_SPELL_LOW_CID_SHIFT;
        }
        if ((u32)(cid - SPEED_SPELL_TABLE_CID_FIRST) < SPEED_SPELL_COUNT) {
            return &sSpeedSpells[cid - SPEED_SPELL_TABLE_CID_FIRST];
        }
    }
    return NULL;
}

s32 Card_GetSpeedSpellUnk0(s32 cid) {
    const SpeedSpellRecord *record = Card_GetSpeedSpellRecord(cid);

    if (record != NULL) {
        return record->unk_0;
    }
    return 0;
}

s32 Card_GetSpeedSpellUnk1(s32 cid) {
    const SpeedSpellRecord *record = Card_GetSpeedSpellRecord(cid);

    if (record != NULL) {
        return record->unk_1;
    }
    return 0;
}

// The Spell Card that the Speed Spell `cid` is a version of (Speed Spell - Shift Down: Pot of
// Greed), or 0.
s32 Card_GetSpeedSpellSourceCid(s32 cid) {
    const SpeedSpellRecord *record = Card_GetSpeedSpellRecord(cid);

    if (record != NULL) {
        return record->sourceCid;
    }
    return 0;
}

// The Speed Spell version of the Spell Card `cid`, or 0 if it has none or is a Speed Spell.
s32 Card_GetSpeedSpellCid(s32 cid) {
    s32 i;

    if (Archetype_IsSpeedSpell(cid) == FALSE) {
        for (i = 0; i < SPEED_SPELL_COUNT; i++) {
            if (cid == sSpeedSpells[i].sourceCid) {
                return i + SPEED_SPELL_TABLE_CID_FIRST
                       - ((i + SPEED_SPELL_TABLE_CID_FIRST > SPEED_SPELL_CID_END) ? SPEED_SPELL_LOW_CID_SHIFT : 0);
            }
        }
    }
    return 0;
}

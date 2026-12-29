#ifndef CARD_H
#define CARD_H

// The card database: the card tables of bin2.pac (docs/formats/cards.md) and the texts and
// pictures that go with them. See src/main/card.c for the tables and the collection state.

#include "types.h"

// A card id (cid) runs from 0xD48 to 0x24E8. CARD_IntID.bin turns it into an internal id: bits
// 0-13 are the index of the card's record in CARD_Prop.bin and of its entry in CARD_Indx_#.bin
// (0: no card), bits 14 and 15 are flags (docs/formats/cards.md, "Internal ids").
#define CID_FIRST 0xD48
#define CID_END 0x24E9
#define CID_MASK 0x3FFF // a cid takes 14 bits

#define INTERNAL_ID_INDEX_MASK 0x3FFF
#define INTERNAL_ID_FLAG_14 0x4000 // field spells in BYYP
#define INTERNAL_ID_FLAG_15 0x8000 // monsters, including tokens, in BYYP

// Cards the code names by cid.
#define CID_BLUE_EYES_WHITE_DRAGON 0xFA7
#define CID_SUMMONED_SKULL 0xFBC
#define CID_SKULL_SERVANT 0xFBE
#define CID_DARK_MAGICIAN 0xFC9
#define CID_HARPIE_LADY 0xFE4
#define CID_UMI 0x10F4
#define CID_POLYMERIZATION 0x12E5
#define CID_D_D_TRAINER 0x1680 // no record (internal id 0)
#define CID_TERRORKING_SALMON 0x16F3 // no record (internal id 0)
#define CID_ABARE_USHIONI 0x186F // no record (internal id 0)
#define CID_CYBER_DRAGON 0x18F6
#define CID_ELEMENTAL_HERO_BUBBLEMAN 0x18F9
#define CID_DES_FROG 0x1918
#define CID_ELEMENTAL_HERO_NEO_BUBBLEMAN 0x19A6
#define CID_PROTO_CYBER_DRAGON 0x19BC
#define CID_ELEMENTAL_HERO_NEOS 0x19FD
#define CID_NEO_SPACIAN_AQUA_DOLPHIN 0x1A70
#define CID_NEO_SPACIAN_GLOW_MOSS 0x1A73
#define CID_HARPIE_QUEEN 0x1BC7
#define CID_NEO_SPACIAN_MARINE_DOLPHIN 0x1C06
#define CID_ELEMENTAL_HERO_NEOS_ALIUS 0x1C1B
#define CID_NEO_SPACIAN_TWINKLE_MOSS 0x1D11
#define CID_THE_LADY_IN_WIGHT 0x1DBB
#define CID_DUPE_FROG 0x1E6C
#define CID_GENEX_CONTROLLER 0x1E7F
#define CID_GENEX_SPARE 0x1F0E
#define CID_GENEX_ALLY_REMOTE 0x2165
#define CID_CYBER_DRAGON_ZWEI 0x21C6
#define CID_FORGOTTEN_TEMPLE_OF_THE_DEEP 0x21EF
// Related cards sharing a lookup key in overlay 3 (Card_GetOv3LookupCid).
#define CID_KURIBOH_TOKEN 0xF3D
#define CID_SHEEP_TOKEN 0xF41
#define CID_OJAMA_TOKEN_GREEN 0xF4B
#define CID_OJAMA_TOKEN_YELLOW 0xF4C
#define CID_OJAMA_TOKEN_BLACK 0xF4D
#define CID_LAMB_TOKEN 0xF4E
#define CID_TRICKY_TOKEN 0xF50
#define CID_FLUFF_TOKEN_1 0xF55
#define CID_FLUFF_TOKEN_2 0xF56
#define CID_OPTION_TOKEN 0xF57
#define CID_BATTLE_OX 0xFC0
#define CID_GAIA_THE_FIERCE_KNIGHT 0xFCC
#define CID_CELTIC_GUARDIAN 0xFCF
#define CID_KURIBOH 0xFE0
#define CID_BLACK_LUSTER_SOLDIER 0x1112
#define CID_THE_STATUE_OF_EASTER_ISLAND 0x11A9
#define CID_MAGICIAN_OF_BLACK_CHAOS 0x1278
#define CID_THE_UNHAPPY_MAIDEN 0x130B
#define CID_SWIFT_GAIA_THE_FIERCE_KNIGHT 0x147B
#define CID_OBNOXIOUS_CELTIC_GUARD 0x147C
#define CID_GRADIUS_OPTION 0x14FC
#define CID_OJAMA_GREEN 0x1681
#define CID_SKULL_ARCHFIEND_OF_LIGHTNING 0x1692
#define CID_OJAMA_YELLOW 0x16B3
#define CID_OJAMA_BLACK 0x16B4
#define CID_BLACK_LUSTER_SOLDIER_ENVOY_OF_THE_BEGINNING 0x16CB
#define CID_DARK_MAGICIAN_OF_CHAOS 0x16F8
#define CID_ENRAGED_BATTLE_OX 0x16FC
#define CID_THE_UNHAPPY_GIRL 0x1743
#define CID_THE_TRICKY 0x1806
#define CID_MOAI_INTERCEPTOR_CANNONS 0x18B3
// Left out of the list of every card (Card_ListPackCards with CARD_PACK_ALL).
#define CID_SPEED_WORLD_2 0xD48
#define CID_SPEED_WORLD 0xDAC
#define CID_BLUE_EYES_WHITE_DRAGON_ART4 0xF09 // alternate artworks (Card_GetBaseCid)
#define CID_SUMMONED_SKULL_ART3 0xF0A
#define CID_DARK_MAGICIAN_ART4 0xF0B
#define CID_RED_EYES_B_DRAGON_ART4 0xF0D
#define CID_BUSTER_BLADER_ART1 0xF11
#define CID_OBELISK_THE_TORMENTOR_ART1 0xF12
#define CID_THE_WINGED_DRAGON_OF_RA_ART1 0xF13
#define CID_OBELISK_THE_TORMENTOR 0x1386
#define CID_SLIFER_THE_SKY_DRAGON 0x1387
#define CID_THE_WINGED_DRAGON_OF_RA 0x1388
#define CID_SHIBA_WARRIOR_TARO 0x204B
// The two alternate artworks with a cid outside the artwork table (card_lists.c).
#define CID_POLYMERIZATION_ART1 0x1303
#define CID_DARK_MAGICIAN_ART2 0x142D
// Cards that the tests of card_lists.c single out.
#define CID_RARE_METAL_DRAGON 0x17C4
#define CID_TRAP_OF_DARKNESS 0x1935
#define CID_WULF_LIGHTSWORN_BEAST 0x1DAC
#define CID_FAKE_FEATHER 0x201E
#define CID_JUNK_COLLECTOR 0x219E
#define CID_DRAGON_KNIGHT_DRACO_EQUISTE 0x2309
#define CID_ULTIMATE_AXON_KICKER 0x230A
#define CID_SUPREME_ARCANITE_MAGICIAN 0x239B
// Mode 5 targets (Duel_GetMode5TargetCid).
#define CID_FIVE_HEADED_DRAGON 0x157E
#define CID_MEGA_TON_MAGICAL_CANNON 0x162D
#define CID_VICTORY_DRAGON 0x16EC
#define CID_THE_LAW_OF_THE_NORMAL 0x17A8
#define CID_MASTER_OF_OZ 0x17EF
#define CID_FUH_RIN_KA_ZAN 0x184E
#define CID_ELEMENTAL_BURST 0x188D
#define CID_ELEMENTAL_MISTRESS_DORIADO 0x18C7
#define CID_OCEAN_DRAGON_LORD_NEO_DAEDALUS 0x18E8
#define CID_THE_WICKED_DREADROOT 0x1905
#define CID_VWXYZ_DRAGON_CATAPULT_CANNON 0x1954
#define CID_ELEMENTAL_HERO_TEMPEST 0x1957
#define CID_URIA_LORD_OF_SEARING_FLAMES 0x19A3
#define CID_HAMON_LORD_OF_STRIKING_THUNDER 0x19A4
#define CID_RAVIEL_LORD_OF_PHANTASMS 0x19A5
#define CID_ELEMENTAL_HERO_ELECTRUM 0x19EF
#define CID_EXXOD_MASTER_OF_THE_GUARD 0x19F0
#define CID_LIGHT_AND_DARKNESS_DRAGON 0x1AA5
#define CID_CYBERDARK_DRAGON 0x1AB1
#define CID_RAINBOW_DRAGON 0x1C03
#define CID_VENNOMINAGA_THE_DEITY_OF_POISONOUS_SNAKES 0x1C10
#define CID_ELEMENTAL_HERO_CHAOS_NEOS 0x1C6B
#define CID_ARMITYLE_THE_CHAOS_PHANTOM 0x1CAE
#define CID_EXODIUS_THE_ULTIMATE_FORBIDDEN_LORD 0x1CE0
#define CID_DARK_SIMORGH 0x1E5A
#define CID_SPHERE_OF_CHAOS 0x1E9E

// Card_FindByPassword ignores the cids below this one.
#define CID_PASSWORD_FIRST 0xFA0

// Internal ids run from 0 to CARD_RECORD_COUNT - 1; gCardCount holds the same number.
#define CARD_RECORD_COUNT 0x10D2

// A record of CARD_Prop.bin (indexed by internal id; record 0 is empty). The values of type,
// attribute, race and icon are the ones whose names are in the dialog texts (CARD_DLG_*).
typedef struct {
    /* 0x0 */ u32 cid : 14;
    /* 0x0 */ u32 atk : 9; // / 10; CARD_STAT_UNKNOWN: "?"
    /* 0x0 */ u32 def : 9; // / 10; CARD_STAT_UNKNOWN: "?"
    /* 0x4 */ u32 unk_04_0 : 1; // 1 except in the empty record 0
    /* 0x4 */ u32 type : 5;      // CardType
    /* 0x4 */ u32 attribute : 4; // CardAttribute
    /* 0x4 */ u32 level : 4;
    /* 0x4 */ u32 icon : 3;      // CardIcon: the kind of a spell or trap
    /* 0x4 */ u32 race : 5;      // CardRace
    /* 0x4 */ u32 unk_04_22 : 10;
} CardProp; // size 0x8

#define CARD_STAT_UNKNOWN 0x1FF // the ATK or DEF of a record is "?"
#define CARD_STAT_UNKNOWN_SHOWN 0xFFFF

// CardProp.type (the suffixes after the race in a card's text, "/Effect", ...).
enum CardType {
    CARD_TYPE_NORMAL,
    CARD_TYPE_EFFECT,
    CARD_TYPE_FUSION,
    CARD_TYPE_FUSION_EFFECT,
    CARD_TYPE_RITUAL,
    CARD_TYPE_RITUAL_EFFECT,
    CARD_TYPE_TOON,
    CARD_TYPE_SPIRIT,
    CARD_TYPE_UNION,
    CARD_TYPE_GEMINI,
    CARD_TYPE_TOKEN,
    CARD_TYPE_11, // in no record
    CARD_TYPE_12, // in no record
    CARD_TYPE_SPELL,
    CARD_TYPE_TRAP,
    CARD_TYPE_TUNER,
    CARD_TYPE_TUNER_EFFECT, // the text of both tuners is "/Tuner"
    CARD_TYPE_SYNCHRO,
    CARD_TYPE_SYNCHRO_EFFECT,
    CARD_TYPE_SYNCHRO_TUNER,
    CARD_TYPE_DARK_TUNER,
    CARD_TYPE_DARK_SYNCHRO,
};

// CardProp.attribute.
enum CardAttribute {
    CARD_ATTRIBUTE_NONE,
    CARD_ATTRIBUTE_LIGHT,
    CARD_ATTRIBUTE_DARK,
    CARD_ATTRIBUTE_WATER,
    CARD_ATTRIBUTE_FIRE,
    CARD_ATTRIBUTE_EARTH,
    CARD_ATTRIBUTE_WIND,
    CARD_ATTRIBUTE_DIVINE,
    CARD_ATTRIBUTE_SPELL,
    CARD_ATTRIBUTE_TRAP,
};

// CardProp.race.
enum CardRace {
    CARD_RACE_NONE,
    CARD_RACE_DRAGON,
    CARD_RACE_ZOMBIE,
    CARD_RACE_FIEND,
    CARD_RACE_PYRO,
    CARD_RACE_SEA_SERPENT,
    CARD_RACE_ROCK,
    CARD_RACE_MACHINE,
    CARD_RACE_FISH,
    CARD_RACE_DINOSAUR,
    CARD_RACE_INSECT,
    CARD_RACE_BEAST,
    CARD_RACE_BEAST_WARRIOR,
    CARD_RACE_PLANT,
    CARD_RACE_AQUA,
    CARD_RACE_WARRIOR,
    CARD_RACE_WINGED_BEAST,
    CARD_RACE_FAIRY,
    CARD_RACE_SPELLCASTER,
    CARD_RACE_THUNDER,
    CARD_RACE_REPTILE,
    CARD_RACE_PSYCHIC,
    CARD_RACE_DIVINE_BEAST,
    CARD_RACE_SPELL,
    CARD_RACE_TRAP,
};

// CardProp.icon.
enum CardIcon {
    CARD_ICON_NONE, // monsters, and normal spells and traps
    CARD_ICON_COUNTER,
    CARD_ICON_FIELD,
    CARD_ICON_EQUIP,
    CARD_ICON_CONTINUOUS,
    CARD_ICON_QUICK_PLAY,
    CARD_ICON_RITUAL,
    CARD_ICON_NORMAL, // in no record
};

// Card_GetFrame (card_lists.c) groups the types by frame. Frames 4 to 6 are not named: only a
// type that no record has would give them.
#define CARD_FRAME_NORMAL 0
#define CARD_FRAME_EFFECT 1
#define CARD_FRAME_RITUAL 2
#define CARD_FRAME_FUSION 3
#define CARD_FRAME_4 4
#define CARD_FRAME_5 5
#define CARD_FRAME_6 6
#define CARD_FRAME_SPELL 7
#define CARD_FRAME_TRAP 8
#define CARD_FRAME_TOKEN 9
#define CARD_FRAME_SYNCHRO 10
#define CARD_FRAME_DARK_SYNCHRO 11

// Entries CARD_DLG_FIRST to CARD_DLG_FIRST + CARD_DLG_COUNT - 1 of DLG_Indx_#.bin, loaded by
// Card_LoadDialogTexts: the names of the races, attributes, types and icons, each from its
// own base (an empty text for the value 0).
#define CARD_DLG_FIRST 500
#define CARD_DLG_COUNT 80
#define CARD_DLG_RACE 0
#define CARD_DLG_ATTRIBUTE 30
#define CARD_DLG_TYPE 50
#define CARD_DLG_ICON 70

// The type texts of the tuners and synchros come after the token's, so their numbers there are
// not their CardType values.
#define CARD_TYPE_TEXT_TUNER 11
#define CARD_TYPE_TEXT_SYNCHRO 12
#define CARD_TYPE_TEXT_SYNCHRO_EFFECT 13
#define CARD_TYPE_TEXT_SYNCHRO_TUNER 14
#define CARD_TYPE_TEXT_DARK_TUNER 15
#define CARD_TYPE_TEXT_DARK_SYNCHRO 16

// The text functions take a text or the id of one: a value below 0x20000 cannot be an address.
#define TEXT_IS_ID(text) (((u32)(text) & 0xFFFE0000) == 0)
#define TEXT_ID_COMPOSED 1 // the text overlay 3 composes from tokens (Text_Get)
#define TEXT_BUFFER_SIZE 0x200

// A record of CARD_Pack.bin (indexed by internal id): a card can be in two packs, each with its
// rarity. A card in no pack has pack[0] == 0. The packs of slot 1 are numbered
// CARD_PACK_SLOT1_FIRST to CARD_PACK_SLOT1_LAST; CARD_PACK_ALL stands for every card.
typedef struct {
    /* 0x0 */ u8 rarity[2];
    /* 0x2 */ u8 unk_2; // 0 in every record
    /* 0x3 */ u8 pack[2];
    /* 0x5 */ u8 unk_5[3]; // 0 in every record
} CardPack; // size 0x8

#define CARD_PACK_SLOT1_FIRST 32
#define CARD_PACK_SLOT1_LAST 42
#define CARD_PACK_ALL 60

// CARD_Link.bin: CARD_LINK_COUNT pairs that tie a card to a target, which is, by range:
// a name check (sNameChecks, card.c), an archetype (Card_IsInArchetype), a group (every
// card paired with the same group is linked to the others) or a cid. Card_FindLinkedCards.
#define CARD_LINK_COUNT 0x76F
#define CARD_NAME_CHECK_COUNT 13
#define CARD_ARCHETYPE_COUNT 0x70 // 0: the Toon cards
#define CARD_LINK_ARCHETYPE_FIRST CARD_NAME_CHECK_COUNT
#define CARD_LINK_GROUP_FIRST (CARD_LINK_ARCHETYPE_FIRST + CARD_ARCHETYPE_COUNT)
#define CARD_LINK_CID_FIRST 0x9F

typedef struct {
    /* 0x0 */ u16 cid;
    /* 0x2 */ u16 target;
} CardLink; // size 0x4

typedef BOOL (*CardNameCheck)(s32 cid);

// PACK_Indx records point into the two pack text files for one language.
typedef struct {
    /* 0x00 */ u32 nameOffset;
    /* 0x04 */ u32 descOffset;
} PackIndexEntry;

typedef struct {
    /* 0x00 */ PackIndexEntry *packIndex;
    /* 0x04 */ char *packNames;
    /* 0x08 */ char *packDescs;
} PackFiles; // size 0xC

// A forbidden/limited list. The ROM file has only count entries. The in-memory
// buffer is the size of the saved list, which is also the cache allocation.
typedef struct {
    /* 0x0 */ u16 cid : 14;
    /* 0x0 */ u16 limit : 2;
} CardLimitEntry;

#define CARD_LIMIT_BUFFER_SIZE 0x280
#define CARD_LIMIT_MAX_ENTRIES 248
#define CARD_LIMIT_TEXT_BASE 1300
#define CARD_LIMIT_SAVED 1
#define CARD_LIMIT_FORBID_LISTED 1
#define CARD_LIMIT_ALLOW_ONE 2
#define CARD_LIMIT_FORBID_TEXT 83
#define CARD_LIMIT_ALLOW_ONE_TEXT 84
#define CARD_LIMIT_DEFAULT 3

typedef struct {
    /* 0x0 */ u16 count;
    /* 0x2 */ u16 textIndex;
    /* 0x4 */ u16 code;
    /* 0x6 */ u16 flags;
    /* 0x8 */ CardLimitEntry entries[CARD_LIMIT_MAX_ENTRIES];
    /* 0x1F8 */ u8 unk_1F8[CARD_LIMIT_BUFFER_SIZE - 0x1F8];
} CardLimitList;

#define CARD_OWNED_MAX 9
#define CARD_COUNT_OFFSET 0x906
#define CARD_FLAGS_OFFSET 0x116F
enum CardFlag {
    CARD_FLAG_ACQUIRED,
    CARD_FLAG_PICTURE,
    CARD_FLAG_2,
    CARD_FLAG_NEW,
    CARD_FLAG_4,
    CARD_FLAG_5,
};

// The loaded files. The caller owns this block and hands it over with Card_InitFiles.
// CARD_Indx_#.bin holds two offsets per internal id, the name's (in CARD_Name_#.bin) and the
// description's (in CARD_Desc_#.bin); the next entry's offsets say where they end.
typedef struct {
    /* 0x00 */ s32 language; // the names' language; with 0, Japanese, Card_GetRubyName reads _R
    /* 0x04 */ char *names;  // CARD_Name_#.bin
    /* 0x08 */ u32 *index;   // CARD_Indx_#.bin
    /* 0x0C */ u16 *sort;    // CARD_Sort_#.bin: each card's place in name order
    /* 0x10 */ CardPack *packs; // CARD_Pack.bin
    /* 0x14 */ u32 *dlgIndex; // entries 500-579 of DLG_Indx_#.bin
    /* 0x18 */ char *dlgText; // the texts of those entries
    /* 0x1C */ u32 *gameIndex; // GAME_Indx_#.bin (GameText_Get)
    /* 0x20 */ char *gameText; // GAME_Text_#.bin
    /* 0x24 */ u8 unk_24[0x30 - 0x24];
    /* 0x30 */ u32 *pictureIndex; // card/CARD_5bg24x32_idx.bin
    /* 0x34 */ u8 unk_34[4];
    /* 0x38 */ CardProp *props; // CARD_Prop.bin, whole; NULL: read records into the cache
    /* 0x3C */ u16 *intIds;     // CARD_IntID.bin
    /* 0x40 */ CardLink *links; // CARD_Link.bin
} CardFiles; // size 0x44

// When CARD_Prop.bin is not loaded whole, its records are read one at a time into a cache of
// CARD_CACHE_SIZE records, found through a binary search tree keyed by internal id.
#define CARD_CACHE_SIZE 301

// A node of the cache's search tree. Node i describes cache slot i.
typedef struct {
    /* 0x0 */ s16 key;  // internal id; -1: free
    /* 0x2 */ s16 slot; // in the cache, the node's own index
    /* 0x4 */ s16 left;
    /* 0x6 */ s16 right;
    /* 0x8 */ s16 parent; // -1: the root
} CardCacheNode; // size 0xA

typedef struct {
    /* 0x00 */ s16 cacheHead; // oldest record, replaced when the cache is full
    /* 0x02 */ s16 cacheTail; // next slot to fill
    /* 0x04 */ s16 root;
    /* 0x06 */ u8 unk_06[2];
    /* 0x08 */ s32 packRefs; // Card_LoadPacks loads CARD_Pack.bin only when this was 0
    /* 0x0C */ CardCacheNode *nodes;
    /* 0x10 */ CardFiles *files;
    /* 0x14 */ PackFiles *packFiles;
    /* 0x18 */ u8 unk_18[4];
    /* 0x1C */ CardProp *cache;
    /* 0x20 */ void *talkSame;
    /* 0x24 */ u16 *talkCat;
    /* 0x28 */ u32 *talkIndex;
    /* 0x2C */ char *talkMsg;
} CardDb; // size 0x30

// The buffers the getters read into when a table is not loaded, and return texts in.
typedef union {
    u32 index[3]; // entries of CARD_Indx_#.bin
    u16 sort;     // a value of CARD_Sort_#.bin or CARD_Sort2_#.bin
    char text[0x50];
} CardNameBuffer;

typedef union {
    u32 index[3];
    CardPack pack;
    char text[0x800];
} CardTextBuffer;

// Internal ids run from 0 to gCardCount - 1 (4306 records in CARD_Prop.bin).
extern const s32 gCardCount;

// card.c
void Card_InitFiles(CardFiles *files);
void Card_SetFiles(CardFiles *files);
void Card_LoadDialogTexts(void);
void Card_LoadAll(s32 language);
void Card_FreeAll(void);
CardCacheNode *CardCache_FindNode(s16 *index, s32 id);
void CardCache_Remove(s16 id);
s16 CardCache_ReadRecord(s32 id);
CardProp *CardCache_Get(s16 id);
void Card_LoadWithCache(s32 language);
void Card_LoadNames(void);
u16 Card_GetInternalId(s32 cid);
s32 Card_GetPropIndex(s32 cid);
BOOL Card_GetInternalIdBit15(s32 cid);
BOOL Card_GetInternalIdBit14(s32 cid);
s32 Card_GetCid(s32 id);
const char *Card_GetName(s32 cid);
const char *Card_GetRubyName(s32 cid);
const char *Card_GetDesc(s32 cid);
const char *Card_GetRubyDesc(s32 cid);
CardProp *Card_GetProp(s32 cid);
u16 Card_GetSortIndex(s32 cid);
s32 Card_GetSortedCid(s32 index);
void Card_GetGenres(s32 cid, u32 *genres);
BOOL Card_HasGenre(s32 cid, s32 genre);
s32 Card_GetOv3EntryArtworkCid(s32 index);
void Card_LoadLinks(void);
BOOL Card_IsNamedBlueEyesWhiteDragon(s32 cid);
BOOL Card_IsNamedSkullServant(s32 cid);
BOOL Card_IsNamedDarkMagician(s32 cid);
BOOL Card_IsNamedHarpieLady(s32 cid);
BOOL Card_IsNamedUmi(s32 cid);
BOOL Card_IsNamedPolymerization(s32 cid);
BOOL Card_IsNamedCyberDragon(s32 cid);
BOOL Card_IsNamedBubbleman(s32 cid);
BOOL Card_IsNamedDesFrog(s32 cid);
BOOL Card_IsNamedNeos(s32 cid);
BOOL Card_IsNamedAquaDolphin(s32 cid);
BOOL Card_IsNamedGlowMoss(s32 cid);
BOOL Card_IsNamedGenexController(s32 cid);
s32 Card_FindLinkedCards(s32 cid, u16 *out);
void Card_LoadPacks(void);
s32 Card_GetRarity(s32 cid);
u8 Card_GetSlotRarity(s32 cid, s32 slot);
u8 Card_GetPack(s32 cid);
u8 Card_GetSlotPack(s32 cid, s32 slot);
s32 Card_ListPackCards(s32 pack, s32 *cids, s32 max);
s32 Card_FindByPassword(u32 password);
char *Text_ReadDialog(s32 id);
void Text_Copy(char *dest, const char *src);
void Text_Append(char *dest, const char *src);
void Text_FormatString(char *dest, const char *format, const char *arg);
void Text_FormatNumber(char *dest, const char *format, s32 value);
void Text_StripCodes(char *dest, const char *src);
const char *Text_Get(s32 id);
char *Text_GetBuffer(void);
s32 Text_GetBufferSize(void);
const char *Card_GetRaceText(s32 race);
const char *Card_GetTypeText(s32 type);
const char *Card_GetAttributeText(s32 attribute);
const char *Card_GetIconText(s32 icon);
s32 Card_GetRace(s32 cid);
s32 Card_GetAttribute(s32 cid);
s32 Card_GetLevel(s32 cid);
s32 Card_GetIcon(s32 cid);
s32 Card_GetType(s32 cid);
s32 Card_GetAtk(s32 cid);
s32 Card_GetDef(s32 cid);
s32 Card_GetShownAtk(s32 cid);
s32 Card_GetShownDef(s32 cid);

// Limits, collection and images
CardLimitList *LimitList_Load(s32 kind, s32 index, u8 *tag);
CardLimitList *LimitList_Get(s32 kind, s32 index, u8 *tag);
s32 Card_GetLimit(s32 cid);
s32 Card_GetLimitBySelection(s32 cid, s32 selection);
s32 Card_GetLimitInList(s32 cid, s32 kind, s32 index);
s32 LimitList_GetCurrentTextId(void);
s32 LimitList_GetTextId(s32 kind, s32 index);
u16 LimitList_GetCode(s32 kind, s32 index);
u16 LimitList_GetCurrentFlags(void);
u16 LimitList_GetFlags(s32 kind, s32 index);
void LimitList_Select(s32 kind, s32 index);
BOOL LimitList_IsSaved(void);
u8 LimitList_GetIndex(void);
void LimitList_ResetCache(void);
u8 Card_GetOwnedCountById(s32 id);
s32 Card_GetOwnedCount(s32 cid);
void Card_SetOwnedCount(s32 cid, s32 count);
void Card_AddCopies(s32 cid, s32 count);
void Card_RemoveCopies(s32 cid, s32 count);
BOOL Card_WasAcquired(s32 cid);
void Card_SetPictureFlag(s32 cid, s32 value);
BOOL Card_TestPictureFlag(s32 cid);
void Card_SetFlag2(s32 cid, s32 value);
BOOL Card_TestFlag2(s32 cid);
BOOL Card_IsNew(s32 cid);
void Card_ClearNewFlags(void);
void Card_SetFlag4(s32 cid, BOOL on);
BOOL Card_TestFlag4(s32 cid);
void Card_SetFlag5(s32 cid, BOOL on);
void Card_SetFlag(s32 cid, s32 bit, BOOL on);
BOOL Card_TestFlag(s32 cid, s32 bit);
s32 Card_GetOv3LookupCid(s32 cid);
void *Card_LoadPicture24(s32 cid);
void *Card_LoadTexture64(s32 cid);
void *Card_LoadTexture32(s32 cid);
void *Card_LoadPicture128(s32 cid);
void *Card_LoadPicture64(s32 cid);
void *Card_LoadFrame48(s32 frame);
void *Card_LoadFrame128(s32 frame);
u16 Card_GetPasswordCost(s32 cid);

// Game, pack and dialogue texts
void GameText_Load(s32 language);
const char *GameText_Get(s32 id);
void GameText_Free(void);
void PackText_Init(PackFiles *files);
void PackText_Load(s32 index);
void PackText_LoadNames(s32 index);
void PackText_Free(void);
const char *PackText_GetName(s32 index);
char *PackText_GetDesc(s32 index);
void MonsterImage_Stub(void);
void *MonsterImage_Load(const char *path, s32 slot);
void Talk_Free(void);
void Talk_Load(void);
char *Talk_GetMessage(s32 index);
char *Talk_GetGroupMessage(s32 group, s32 entry);
char *Talk_GetText(s32 index);
char *Talk_GetCategoryMessage(s32 index);
u16 Talk_GetCategoryOffset(void);
void Card_ReloadProps(void);
void Card_FreeProps(void);
BOOL Card_ArePropsLoaded(void);
void Card_ReloadInternalIds(void);
void Card_FreeInternalIds(void);
BOOL Card_AreInternalIdsLoaded(void);

#endif // CARD_H

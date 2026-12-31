// Card frames, summon rules and other properties stored separately from CARD_Prop.bin.
// Keep each binary search table sorted by cid. The artwork and Speed Spell tables use
// their own index order. Declaration order matters because mwcc sorts tables by size.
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

#define TURN_COUNT_NO_LIMIT 0xFFF

static const s16 data_0209ba10[] = {
    0x1A9F, // No record
};

static const s16 sSpecialSummonKind3Cids[] = {
    0x0FE5, // Harpie Lady Sisters
    0x1117, // Wall Shadow
    0x1534, // No record
};

static const s16 sFixedControlCids[] = {
    0x1652, // Blindly Loyal Goblin
    0x170A, // Mataza the Zapper
    0x17D2, // Horus the Black Flame Dragon LV4
    0x1BE7, // Botanical Lion
};

static const s16 sExtraDeckKind3Cids[] = {
    0x0EA1, // No record
    0x0EA2, // No record
    0x1C55, // No record
    0x1C5F, // No record
};

static const s16 sExtraDeckKind5Cids[] = {
    CID_NEO_SPACIAN_MARINE_DOLPHIN, // Neo-Spacian Marine Dolphin
    CID_NEO_SPACIAN_TWINKLE_MOSS,   // Neo-Spacian Twinkle Moss
    0x236B,                         // Masked Hero Goka
    0x236D,                         // Masked Hero Vapor
};

static const s16 sCannotBeNegatedCids[] = {
    CID_SPEED_WORLD_2, // Speed World 2
    CID_SPEED_WORLD,   // Speed World
    0x0E89,            // No record
    0x12D3,            // Amplifier
    0x147E,            // Spiritualism
};

static const s16 sRitualDjinnCids[] = {
    0x2118, // Djinn Releaser of Rituals
    0x2119, // Djinn Presider of Rituals
    0x21C8, // Djinn Cursenchanter of Rituals
    0x21C9, // Djinn Prognosticator of Rituals
    0x2237, // Djinn Disserere of Rituals
};

static const s16 sExtraDeckKind2Cids[] = {
    0x1C59, // Evil Hero Inferno Wing
    0x1C5C, // Evil Hero Lightning Golem
    0x1C5D, // Evil Hero Dark Gaia
    0x1CD2, // Evil Hero Wild Cyclone
    0x1CD3, // Evil Hero Infernal Sniper
    0x1CD4, // Evil Hero Malicious Fiend
};

static const s16 sPlacedOnlyByEffectCids[] = {
    0x1497, // Spirit Message "I"
    0x1498, // Spirit Message "N"
    0x1499, // Spirit Message "A"
    0x149A, // Spirit Message "L"
    0x17AD, // The Third Sarcophagus
    0x17AE, // The Second Sarcophagus
};

static const s16 data_0209ba5c[] = {
    0x0E47, // No record
    0x0E88, // No record
    0x1232, // Magical Labyrinth
    0x149C, // Fusion Gate
    0x1517, // Royal Oppression
    0x1A67, // Mausoleum of the Emperor
    0x209B, // Brain Research Lab
};

static const s16 sFusionSubstituteCids[] = {
    0x1013, // Goddess with the Third Eye
    0x10A8, // Beastking of the Swamps
    0x10B3, // Versago the Destroyer
    0x1228, // Mystical Sheep #1
    0x179C, // King of the Swamp
    0x1870, // The Light - Hex-Sealed Fusion
    0x1871, // The Dark - Hex-Sealed Fusion
    0x1872, // The Earth - Hex-Sealed Fusion
};

static const s16 sTrapMonsterCids[] = {
    0x0EA9, // No record
    0x1472, // Embodiment of Apophis
    0x1636, // Metal Reflect Slime
    0x172F, // Zoma the Spirit
    0x1809, // Stronghold the Moving Fortress
    0x1ACA, // Cyber Shadow Gardna
    0x21ED, // Machine King - 3000 B.C.
    0x249A, // Tiki Curse
    0x249B, // Tiki Soul
};

static const s16 sEffectCopyCids[] = {
    0x1A74,                          // Neo-Spacian Dark Panther
    0x1CB7,                          // Phantom of Chaos
    0x1E7E,                          // Elemental Hero Divine Neos
    0x211B,                          // Majestic Star Dragon
    0x2150,                          // Pseudo Space
    0x219C,                          // Hundred Eyes Dragon
    0x221D,                          // The Tyrant Neptune
    CID_DRAGON_KNIGHT_DRACO_EQUISTE, // Dragon Knight Draco-Equiste
    0x2385,                          // Blackwing - Aurora the Northern Lights
};

static const s16 sSpellCounterOnActivationCids[] = {
    0x1610, // Skilled White Magician
    0x1611, // Skilled Dark Magician
    0x1615, // Magical Marionette
    0x161A, // Royal Magical Library
    0x1695, // No record
    0x16DE, // Tower of Babel
    0x186A, // Blast Magician
    0x1983, // Mythical Beast Cerberus
    0x199B, // Dark Red Enchanter
    0x1E77, // Magical Exemplar
    0x1FC7, // Magical Citadel of Endymion
};

// The six Guardian monsters have no records here. Their Equip Spells do.
static const CardValue sGuardianEquips[] = {
    { 0x164A, 0x165C }, // Butterfly Dagger - Elma
    { 0x164B, 0x165D }, // Shooting Star Bow - Ceal
    { 0x164C, 0x165E }, // Gravity Axe - Grarl
    { 0x164D, 0x165F }, // Wicked-Breaking Flamberge - Baou
    { 0x164E, 0x1660 }, // Rod of Silence - Kay'est
    { 0x164F, 0x1661 }, // Twin Swords of Flashing Light - Tryce
};

// Twelve sorted cids at 0x0209BACC. No code points into this table.
static const s16 sUnusedCids[] = {
    0x12D6, // No record
    0x1AB2, // No record
    0x1ABD, // No record
    0x1ABE, // No record
    0x1ABF, // No record
    0x1AC2, // No record
    0x1C55, // No record
    0x1C5F, // No record
    0x2188, // Ape Fighter
    0x2189, // Closed Forest
    0x218A, // Roaring Earth
    0x218B, // Ape Magician
};

static const s16 sGenericCounterCids[] = {
    0x16FE, // No record
    0x1837, // Big Core
    0x18F8, // No record
    0x1913, // B.E.S. Crystal Core
    0x1962, // B.E.S. Tetran
    0x19B2, // Ancient Gear Castle
    0x19BF, // B.E.S. Covered Core
    0x1A8D, // Miracle Jurassic Egg
    0x1B6A, // Metal Shooter
    0x1B6B, // No record
    0x1C8B, // Colosseum - Cage of the Gladiator Beasts
    0x1DFE, // B.E.S. Big Core MK-2
};

static const s16 sEquipTrapCids[] = {
    0x0EB6, // No record
    0x1231, // Kunai with Chain
    0x1238, // Metalmorph
    0x1514, // Blast with Chain
    0x1980, // Hero Ring
    0x1A18, // D - Shield
    0x1A69, // D - Chain
    0x1CBA, // Brutal Potion
    0x1D47, // Evil Blast
    0x1EFB, // Plant Food Chain
    0x20B1, // At One With the Sword
    0x213F, // Gemini Booster
    0x2286, // Power Frame
    0x2290, // Assault Spirits
    0x232E, // Horn of the Phantom Beast
};

static const s16 sThreeSameRaceTributeCids[] = {
    0x16EC, // Victory Dragon
    0x1725, // No record
    0x1729, // No record
    0x1985, // No record
    0x1986, // No record
    0x1B2E, // No record
    0x1B2F, // No record
    0x1CCE, // No record
    0x1CCF, // No record
    0x1F38, // No record
    0x1F39, // No record
    0x21A2, // No record
    0x21A3, // No record
    0x241F, // No record
    0x2420, // No record
};

static const s16 sNoFusionSubstituteCids[] = {
    0x14B6, // Dark Balter the Terrible
    0x14C7, // Ryu Senshi
    0x14DA, // Fiend Skull Dragon
    0x157E, // Five-Headed Dragon
    0x18FB, // UFOroid Fighter
    0x18FC, // Cyber Twin Dragon
    0x18FD, // Cyber End Dragon
    0x1936, // Arcana Knight Joker
    0x1955, // Cyber Blader
    0x19D6, // D.3.S. Frog
    0x1A53, // Super Vehicroid Jumbo Drill
    0x1AC8, // Cyber Ogre 2
    0x1D13, // Rainbow Neos
    0x1DBF, // Destiny End Dragoon
    0x2217, // Naturia Exterio
    0x22CF, // Gem-Knight Ruby
    0x22D0, // Gem-Knight Aquamarine
    0x22D1, // Gem-Knight Topaz
};

static const s16 sFlipTriggerCids[] = {
    0x14FD, // Maharaghi
    0x1503, // Otohime
    0x1526, // Dark Dust Spirit
    0x1527, // No record
    0x1534, // No record
    0x1535, // No record
    0x1694, // Tsukuyomi
    0x16AB, // Nightmare Penguin
    0x1CED, // Fossil Dyna Pachycephalo
    0x1DFD, // Izanami
    0x1E2C, // Mecha Bunny
    0x1E30, // Kinka-byo
    0x1F07, // Flip Flop Frog
    0x2047, // Snowman Eater
    0x20DC, // Worm Yagan
    0x2209, // The Fabled Peggulsus
    0x226A, // Batteryman AAA
    0x238B, // Karakuri Ninja mdl 339 "Sazank"
    0x2470, // Yaksha
};

static const s16 sExtraDeckKind4Cids[] = {
    0x15B1, // XY-Dragon Cannon
    0x15B4, // XYZ-Dragon Cannon
    0x15F9, // XZ-Tank Cannon
    0x15FA, // YZ-Tank Dragon
    0x1953, // VW-Tiger Catapult
    0x1954, // VWXYZ-Dragon Catapult Cannon
    0x1A6D, // Elemental Hero Dark Neos
    0x1A6E, // Elemental Hero Aqua Neos
    0x1A6F, // Elemental Hero Flare Neos
    0x1B4C, // Elemental Hero Glow Neos
    0x1B4D, // Elemental Hero Air Neos
    0x1B4E, // Elemental Hero Grand Neos
    0x1C07, // Elemental Hero Marine Neos
    0x1C09, // Elemental Hero Magma Neos
    0x1C6B, // Elemental Hero Chaos Neos
    0x1C86, // Gladiator Beast Gaiodiaz
    0x1C87, // Gladiator Beast Heraklinos
    0x1CAE, // Armityle the Chaos Phantom
    0x1CEB, // Chimeratech Fortress Dragon
    0x1D12, // Elemental Hero Storm Neos
    0x1DC1, // Gladiator Beast Gyzarus
};

static const CardValue sAssaultModeCounterparts[] = {
    { 0x1E12, 0x1FCA }, // Colossal Fighter
    { 0x1E36, 0x1F9B }, // Stardust Dragon
    { 0x1E37, 0x1F47 }, // Red Dragon Archfiend
    { 0x1EA8, 0x1F51 }, // Doomkaiser Dragon
    { 0x1F47, 0x1E37 }, // Red Dragon Archfiend/Assault Mode
    { 0x1F51, 0x1EA8 }, // Doomkaiser Dragon/Assault Mode
    { 0x1F52, 0x1F65 }, // Hyper Psychic Blaster/Assault Mode
    { 0x1F53, 0x1F66 }, // Arcanite Magician/Assault Mode
    { 0x1F65, 0x1F52 }, // Hyper Psychic Blaster
    { 0x1F66, 0x1F53 }, // Arcanite Magician
    { 0x1F9B, 0x1E36 }, // Stardust Dragon/Assault Mode
    { 0x1FCA, 0x1E12 }, // Colossal Fighter/Assault Mode
};

static const CardValue sTurnCounts[] = {
    { 0x0D72, -20 },                 // Speed Spell - Final Countdown
    { 0x0DC5, -2 },                  // Speed Spell - Acceleration Limiter
    { 0x0E9A, -3 },                  // No record
    { 0x1102, 3 },                   // Swords of Revealing Light
    { 0x123B, -3 },                  // Crush Card Virus
    { 0x12C8, -4 },                  // Lightforce Sword
    { 0x1400, 2 },                   // Nightmare's Steelcage
    { 0x169C, -20 },                 // Final Countdown
    { 0x1810, TURN_COUNT_NO_LIMIT }, // Blockman
    { 0x188C, -3 },                  // Deck Devastation Virus
    { 0x1AA3, 3 },                   // Big Evolution Pill
    { 0x1BB3, -2 },                  // The Wicked Avatar
    { 0x1BF1, -3 },                  // Eradicator Epidemic Virus
    { 0x1F8B, -3 },                  // Planet Pollutant Virus
};

static const s16 sSpecialSummonKind4Cids[] = {
    0x0E22, // No record
    0x1643, // Mirage Knight
    0x1644, // Berserk Dragon
    0x1645, // Exodia Necross
    0x167C, // No record
    0x1788, // Spirit of the Pharaoh
    0x17D4, // Horus the Black Flame Dragon LV8
    0x17DB, // Armed Dragon LV7
    0x1816, // Silent Swordsman LV7
    0x181A, // Silent Magician LV8
    0x186B, // Gearfried the Swordmaster
    0x18A4, // Machina Force
    0x1906, // Winged Kuriboh LV10
    0x1951, // Water Dragon
    0x19A8, // No record
    0x19A9, // Cyber Laser Dragon
    0x19CD, // Princess Pikeru
    0x19CE, // Princess Curran
    0x1AD2, // Elemental Hero Poison Rose
    0x1C10, // Vennominaga the Deity of Poisonous Snakes
    0x1CF2, // Yubel - Terror Incarnate
    0x1CF3, // Yubel - The Ultimate Nightmare
    0x1F3F, // Flying Fortress SKY FIRE
    0x1F47, // Red Dragon Archfiend/Assault Mode
    0x1F51, // Doomkaiser Dragon/Assault Mode
    0x1F52, // Hyper Psychic Blaster/Assault Mode
    0x1F53, // Arcanite Magician/Assault Mode
    0x1F9B, // Stardust Dragon/Assault Mode
    0x1FCA, // Colossal Fighter/Assault Mode
};

static const s16 sSelfDiscardEffectCids[] = {
    0x0EB2,           // No record
    0x0FE0,           // Kuriboh
    0x114F,           // Thunder Dragon
    0x1594,           // Charm of Shabti
    0x179C,           // King of the Swamp
    0x1A60,           // Destiny Hero - Blade Master
    0x1AC6,           // Cyber Ogre
    0x1B41,           // Electric Virus
    0x1B42,           // No record
    0x1B43,           // Marionette Mite
    0x1B44,           // D.D. Crow
    0x1BC1,           // Elemental Hero Captain Gold
    0x1BC2,           // Gravekeeper's Commandant
    0x1BC3,           // Warrior of Atlantis
    0x1BC4,           // Destroyersaurus
    0x1BC5,           // Zeradias, Herald of Heaven
    0x1BC6,           // Archfiend General
    CID_HARPIE_QUEEN, // Harpie Queen
    0x1C29,           // Neo Space Pathfinder
    0x1D94,           // Hecatrice
    0x1DA3,           // Arcana Force XIV - Temperance
    0x1DED,           // Hanewata
    0x1F56,           // Assault Beast
    0x1F58,           // Lifeforce Harmonizer
    0x20D9,           // Ally of Justice Cycle Reader
    0x2204,           // Genex Ally Chemistrer
    0x2376,           // Swift Scarecrow
    0x2398,           // Wightmare
    0x23C7,           // Gishki Vanity
    0x23CB,           // Gishki Shadow
};

static const s16 sOtherHandEffectCids[] = {
    0x0E63, // No record
    0x0FEE, // Cocoon of Evolution
    0x158A, // Gravekeeper's Watcher
    0x168F, // Desrook Archfiend
    0x1774, // No record
    0x1A24, // Herald of Purple Light
    0x1A25, // Herald of Green Light
    0x1A86, // No record
    0x1CFC, // Dark Nephthys
    0x1D66, // Winged Kuriboh LV9
    0x1D96, // Honest
    0x1DF9, // Herald of Orange Light
    0x1E32, // Silent Strider
    0x1E33, // Noisy Gnat
    0x1E5A, // Dark Simorgh
    0x1ECA, // Gadget Driver
    0x1F09, // Naturia Rock
    0x1F17, // Flamvell Baby
    0x1F2D, // Gallis the Star Beast
    0x1F9D, // Fabled Grimro
    0x1FE0, // Hedge Guard
    0x1FE4, // Blackwing - Kalut the Moon Shadow
    0x202D, // Fabled Miztoji
    0x204F, // Skull Conductor
    0x20B9, // King of the Beasts
    0x216A, // The Fabled Chawa
    0x216E, // The Fabled Nozoochee
    0x21B8, // Weeping Idol
    0x2205, // Genex Ally Birdman
    0x22C2, // Gem-Merchant
    0x22E5, // Effect Veiler
    0x22E9, // Stronghold Guardian
    0x2415, // Big One Warrior
    0x241B, // Blackwing - Jetstream the Blue Sky
    0x2451, // Barrier Resonator
    0x2465, // Shien's Squire
};

static const s16 sExtraDeckKind1Cids[] = {
    0x0ECB, // No record
    0x157D, // Dragon Master Knight
    0x157E, // Five-Headed Dragon
    0x15FC, // Dark Paladin
    0x18C8, // Elemental Hero Flame Wingman
    0x18C9, // Elemental Hero Thunder Giant
    0x1943, // Elemental Hero Shining Flare Wingman
    0x1956, // Elemental Hero Rampart Blaster
    0x1957, // Elemental Hero Tempest
    0x1958, // Elemental Hero Wildedge
    0x1981, // Elemental Hero Mudballman
    0x1987, // Elemental Hero Steam Healer
    0x19EF, // Elemental Hero Electrum
    0x19F3, // Elemental Hero Wild Wingman
    0x19F4, // Elemental Hero Necroid Shaman
    0x19FF, // Elemental Hero Phoenix Enforcer
    0x1A00, // Elemental Hero Shining Phoenix Enforcer
    0x1A01, // Elemental Hero Mariner
    0x1A4B, // Elemental Hero Terra Firma
    0x1A4E, // Chimeratech Overdragon
    0x1A58, // No record
    0x1AB1, // Cyberdark Dragon
    0x1B72, // Elemental Hero Inferno
    0x1C08, // Elemental Hero Darkbright
    0x1C54, // Elemental Hero Plasma Vice
    0x1D13, // Rainbow Neos
    0x1DC0, // Ultimate Ancient Gear Golem
    0x1E7E, // Elemental Hero Divine Neos
    0x1F25, // Ally of Justice Field Marshal
    0x1FBA, // Elemental Hero Gaia
    0x1FC1, // Elemental Hero Absolute Zero
    0x2003, // Trident Dragion
    0x2161, // Elemental Hero The Shining
    0x2190, // Elemental Hero Great Tornado
    0x22A2, // Elemental Hero Neos Knight
    0x241F, // No record
    0x2420, // No record
    0x24DF, // Elemental Hero Nova Master
};

static const s16 sHandSummonTriggerCids[] = {
    0x0E68, // No record
    0x17C9, // Theinen the Great Sphinx
    0x17CC, // Watapon
    0x18EC, // Green Baboon, Defender of the Forest
    0x190A, // Van'Dalgyon the Dark Dragon Lord
    0x197D, // Tualatin
    0x199E, // Gorz the Emissary of Darkness
    0x1A28, // Voltanis the Adjudicator
    0x1A43, // Puppet King
    0x1A47, // Cyber Dinosaur
    0x1D3C, // Dragon Ice
    0x1DBE, // Phantom Dragon
    0x1F99, // Tragoedia
    0x1FA7, // Naturia Cosmobeet
    0x1FCB, // Dark Voltanis
    0x1FF9, // Alien Dog
    0x2050, // Infernity Archfiend
    0x20D3, // R-Genex Oracle
    0x2157, // Orichalcos Shunoros
    0x2159, // Darkness Neosphere
    0x2176, // Jurrac Herra
    0x2195, // Yellow Baboon, Archer of the Forest
    0x21A8, // Ogre of the Scarlet Sorrow
    0x21A9, // Battle Fader
    0x21AE, // Sword Master
    0x21B0, // Rose Fairy
    0x2208, // Genex Ally Reliever
    0x2249, // Blackwing - Ghibli the Searing Wind
    0x224B, // Blackwing - Breeze the Zephyr
    0x2253, // Synchro Magnet
    0x2352, // Malefic Truth Dragon
    0x2380, // Extra Veiler
    0x23FF, // Junk Defender
    0x2430, // Meklord Emperor Wisel
    0x2431, // Meklord Emperor Granel
    0x2432, // Meklord Emperor Skiel
    0x244D, // Doppelwarrior
    0x2458, // Tanngnjostr of the Nordic Beasts
};

static const s16 sNoSpecialSummonCids[] = {
    CID_THE_WINGED_DRAGON_OF_RA, // The Winged Dragon of Ra
    0x1771,                      // Doomcaliber Knight
    0x17BC,                      // Gandora the Dragon of Destruction
    0x18AB,                      // Ancient Gear Golem
    0x18AC,                      // Ancient Gear Beast
    0x18E0,                      // Infernal Flame Emperor
    0x1905,                      // The Wicked Dreadroot
    0x1938,                      // Gilford the Legend
    0x193B,                      // No record
    0x19A8,                      // No record
    0x19A9,                      // Cyber Laser Dragon
    0x19CD,                      // Princess Pikeru
    0x19CE,                      // Princess Curran
    0x1A40,                      // Simorgh, Bird of Divinity
    0x1A62,                      // Destiny Hero - Double Dude
    0x1AA5,                      // Light and Darkness Dragon
    0x1AE1,                      // Vanity's Fiend
    0x1AE8,                      // Vanity's Ruler
    0x1B1A,                      // No record
    0x1BB3,                      // The Wicked Avatar
    0x1BB4,                      // The Wicked Eraser
    0x1BCA,                      // Sky Scourge Invicil
    0x1BEA,                      // Diabolos, King of the Abyss
    0x1C61,                      // Cloudian - Ghost Fog
    0x1C72,                      // Gladiator Beast Alexander
    0x1C73,                      // Gladiator Beast Spartacus
    0x1D7B,                      // Worm Erokin
    0x1E76,                      // Dark General Freed
    0x1F1C,                      // Ally of Justice Thunder Armor
    0x1F2F,                      // Darkness Destroyer
    0x1F30,                      // White Night Queen
    0x1F43,                      // Rose Tentacles
    0x1F90,                      // Overdrive Teleporter
    0x1FDF,                      // Phoenixian Cluster Amaryllis
    0x1FE2,                      // Blackwing - Blizzard the Far North
    0x1FF4,                      // Minoan Centaur
    0x1FF7,                      // Emissary from Pandemonium
    0x20B5,                      // Immortal Ruler
    0x20C2,                      // Darklord Desire
    0x20CC,                      // Jurrac Titano
    0x20DA,                      // Worm Warlord
    0x214F,                      // Flamvell Commando
    0x218B,                      // Ape Magician
    0x21AF,                      // Witch of the Black Rose
    0x221D,                      // The Tyrant Neptune
    0x2234,                      // Cactus Bouncer
    0x2386,                      // Blackwing - Abrolhos the Megaquake
    0x24AC,                      // Steelswarm Hercules
};

static const CardValue sSpellCounterLimits[] = {
    { 0x128E, 1 },                          // Hannibal Necromancer
    { 0x1610, 3 },                          // Skilled White Magician
    { 0x1611, 3 },                          // Skilled Dark Magician
    { 0x1615, 255 },                        // Magical Marionette
    { 0x1617, 1 },                          // Breaker the Magical Warrior
    { 0x161A, 3 },                          // Royal Magical Library
    { 0x1624, 255 },                        // Pitch-Black Power Stone
    { 0x1695, 255 },                        // No record
    { 0x16DE, 255 },                        // Tower of Babel
    { 0x1817, 5 },                          // Silent Magician LV4
    { 0x186A, 255 },                        // Blast Magician
    { 0x1983, 255 },                        // Mythical Beast Cerberus
    { 0x199B, 255 },                        // Dark Red Enchanter
    { 0x1DB0, 255 },                        // Dark Valkyria
    { 0x1DEC, 255 },                        // Maiden of Macabre
    { 0x1E0A, 1 },                          // Frequency Magician
    { 0x1E77, 255 },                        // Magical Exemplar
    { 0x1F53, 255 },                        // Arcanite Magician/Assault Mode
    { 0x1F66, 255 },                        // Arcanite Magician
    { 0x1F78, 4 },                          // Arcane Barrier
    { 0x1F95, 255 },                        // Tempest Magician
    { 0x1FC6, 1 },                          // Defender, the Magical Knight
    { 0x1FC7, 255 },                        // Magical Citadel of Endymion
    { CID_SUPREME_ARCANITE_MAGICIAN, 255 }, // Supreme Arcanite Magician
};

static const s16 sSpecialSummonKind1Cids[] = {
    0x0E3F, // No record
    0x0E60, // No record
    0x0E61, // No record
    0x0FDE, // Larvae Moth
    0x0FDF, // Great Moth
    0x0FE9, // Perfectly Ultimate Great Moth
    0x111C, // Gate Guardian
    0x112E, // Metalzoa
    0x127D, // Manga Ryu-Ran
    0x127E, // Toon Mermaid
    0x127F, // Toon Summoned Skull
    0x128C, // Red-Eyes Black Metal Dragon
    0x12A5, // Blue-Eyes Toon Dragon
    0x138A, // Valkyrion the Magna Warrior
    0x13E9, // Masked Beast Des Gardius
    0x1466, // Dark Necrofear
    0x146E, // Dark Sage
    0x1483, // Soul of Purity and Light
    0x1484, // Spirit of Flames
    0x1485, // Aqua Spirit
    0x1486, // The Rock Spirit
    0x1487, // Garuda the Wind Spirit
    0x14FC, // Gradius' Option
    0x154A, // Toon Dark Magician Girl
    0x1578, // Lava Golem
    0x16C5, // Inferno
    0x16C6, // Fenrir
    0x16C7, // Gigantes
    0x16C8, // Silpheed
    0x16C9, // Chaos Sorcerer
    0x16CB, // Black Luster Soldier - Envoy of the Beginning
    0x16E4, // Chaos Emperor Dragon - Envoy of the End
    0x17C9, // Theinen the Great Sphinx
    0x1BAD, // Volcanic Doomfire
    0x1CDA, // Grinder Golem
    0x1CFB, // The Dark Creator
    0x1D9A, // Volcanic Queen
    0x1DBD, // Cloudian - Storm Dragon
    0x1FF8, // Gigastone Omega
    0x204C, // Supersonic Skull Flame
    0x2157, // Orichalcos Shunoros
    0x2192, // Koa'ki Meiru Maximus
    0x219F, // Backup Warrior
    0x21B1, // Dragon Queen of Tragic Endings
    0x221E, // The Atmosphere
    0x224D, // Card Breaker
    0x2253, // Synchro Magnet
    0x22A0, // Malefic Blue-Eyes White Dragon
    0x22BC, // Malefic Red-Eyes B. Dragon
    0x22EB, // Egotistical Ape
    0x22ED, // Monoceros
    0x22EE, // D.D. Unicorn Knight
    0x234F, // No record
    0x24DA, // Machina Cannon
    0x24DE, // Scrap Orthros
};

static const s16 sSpecialSummonKind2Cids[] = {
    0x0E63,                           // No record
    0x0EB3,                           // No record
    0x1758,                           // No record
    0x176C,                           // No record
    0x17C2,                           // Blue-Eyes Shining Dragon
    0x17C6,                           // Sorcerer of Dark Magic
    0x1894,                           // Red-Eyes Darkness Dragon
    0x1895,                           // Vampire Genesis
    0x18B4,                           // Megarock Dragon
    0x18B9,                           // No record
    0x18E8,                           // Ocean Dragon Lord - Neo-Daedalus
    0x1982,                           // Dark Eradicator Warlock
    0x198C,                           // Armed Dragon LV10
    0x19A3,                           // Uria, Lord of Searing Flames
    0x19A4,                           // Hamon, Lord of Striking Thunder
    0x19A5,                           // Raviel, Lord of Phantasms
    CID_ELEMENTAL_HERO_NEO_BUBBLEMAN, // Elemental Hero Neo Bubbleman
    0x19C8,                           // Anteatereatingant
    0x19CA,                           // Doom Dozer
    0x19F0,                           // Exxod, Master of The Guard
    0x1A65,                           // Destiny Hero - Dogma
    0x1BB8,                           // Destiny Hero - Plasma
    0x1BC8,                           // Sky Scourge Enrise
    0x1BC9,                           // Sky Scourge Norleras
    0x1C03,                           // Rainbow Dragon
    0x1C2A,                           // Frost and Flame Dragon
    0x1C2B,                           // Desert Twister
    0x1C81,                           // Enishi, Shien's Chancellor
    0x1CA6,                           // Thousand-Eyes Jellyfish
    0x1CB0,                           // Arcana Force EX - The Light Ruler
    0x1CE0,                           // Exodius the Ultimate Forbidden Lord
    0x1CEE,                           // Rainbow Dark Dragon
    0x1CFD,                           // Dark Armed Dragon
    0x1D62,                           // Evil Dragon Ananta
    0x1D91,                           // Aztekipede, the Worm Warrior
    0x1D9C,                           // Jinzo - Lord
    0x1DA6,                           // Arcana Force EX - The Dark Ruler
    0x1DAF,                           // Judgment Dragon
    0x1DB4,                           // Batteryman Industrial Strength
    0x1E20,                           // Montage Dragon
    0x1E31,                           // Yamato-no-Kami
    0x1E7D,                           // Neos Wiseman
    0x1F01,                           // Kasha
    0x1F48,                           // Trap Eater
    0x2086,                           // XX-Saber Faultroll
    0x20EE,                           // Cyber Eltanin
    0x2112,                           // Woodland Archer
    0x2159,                           // Darkness Neosphere
    0x21B5,                           // Reptilianne Vaskii
    0x22A1,                           // Malefic Stardust Dragon
    0x2351,                           // Malefic Cyber End Dragon
    0x2352,                           // Malefic Truth Dragon
    0x2354,                           // Malefic Rainbow Dragon
    0x2385,                           // Blackwing - Aurora the Northern Lights
    0x2430,                           // Meklord Emperor Wisel
    0x2431,                           // Meklord Emperor Granel
    0x2432,                           // Meklord Emperor Skiel
};

static const CardValue sTurnCounts2[] = {
    { 0x0DF6, -2 },                  // Speed Spell - Gold Sarcophagus
    { 0x0E7C, 3 },                   // No record
    { 0x0FEE, TURN_COUNT_NO_LIMIT }, // Cocoon of Evolution
    { 0x0FF9, TURN_COUNT_NO_LIMIT }, // Castle of Dark Illusions
    { 0x1009, TURN_COUNT_NO_LIMIT }, // Pumpking the King of Ghosts
    { 0x130D, TURN_COUNT_NO_LIMIT }, // Germ Infection
    { 0x131A, TURN_COUNT_NO_LIMIT }, // Stim-Pack
    { 0x149D, 2 },                   // Ekibyo Drakmord
    { 0x14AC, 3 },                   // Viser Des
    { 0x1529, TURN_COUNT_NO_LIMIT }, // No record
    { 0x159C, 2 },                   // Different Dimension Capsule
    { 0x15A0, TURN_COUNT_NO_LIMIT }, // Dark Snake Syndrome
    { 0x15EE, TURN_COUNT_NO_LIMIT }, // Wave-Motion Cannon
    { 0x17A1, 2 },                   // Dust Barrier
    { 0x180F, TURN_COUNT_NO_LIMIT }, // Shattered Axe
    { 0x1811, -2 },                  // Gold Sarcophagus
    { 0x187C, 2 },                   // Swords of Concealing Light
    { 0x18D5, -2 },                  // Pikeru's Second Sight
    { 0x1909, TURN_COUNT_NO_LIMIT }, // Spark Blaster
    { 0x1A7E, 2 },                   // Future Fusion
    { 0x1AA9, 3 },                   // Seismic Shockwave
    { 0x1C91, 2 },                   // Soul Devouring Bamboo Sword
    { 0x1DD1, 2 },                   // Deck Lockdown
    { 0x1DE2, 2 },                   // Sanguine Swamp
    { 0x1EE4, 2 },                   // Morphtronic Engine
    { 0x201A, 2 },                   // Overdoom Line
    { 0x20A6, 3 },                   // Discord
    { 0x20A8, 3 },                   // Depth Amulet
    { 0x21D7, 3 },                   // Break! Draw!
    { 0x2477, -2 },                  // Watthydra
    { 0x248E, 2 },                   // Solemn Authority
};

static const SameNameLink sSameNameRing[] = {
    { 0x0E10, 0x2400 },                                               // No record
    { 0x0E11, 0x2401 },                                               // No record
    { 0x0E12, 0x219C },                                               // No record
    { 0x0E13, 0x219B },                                               // No record
    { 0x0E14, 0x219D },                                               // No record
    { 0x0E40, 0x2402 },                                               // No record
    { 0x0E41, 0x21CE },                                               // No record
    { 0x0E4C, 0x2430 },                                               // No record
    { 0x0E51, 0x2432 },                                               // No record
    { 0x0E56, 0x2431 },                                               // No record
    { 0x0F3E, 0x0F3F },                                               // Sheep Token
    { 0x0F3F, 0x0F40 },                                               // Sheep Token
    { 0x0F40, 0x0F41 },                                               // Sheep Token
    { 0x0F41, 0x0F3E },                                               // Sheep Token
    { 0x0F4B, 0x0F4C },                                               // Ojama Token
    { 0x0F4C, 0x0F4D },                                               // Ojama Token
    { 0x0F4D, 0x0F4B },                                               // Ojama Token
    { 0x0F4E, 0x0F4F },                                               // Lamb Token
    { 0x0F4F, 0x0F4E },                                               // Lamb Token
    { 0x0F55, 0x0F56 },                                               // Fluff Token
    { 0x0F56, 0x0F55 },                                               // Fluff Token
    { CID_DARK_MAGICIAN, CID_DARK_MAGICIAN_ART2 },                    // Dark Magician
    { CID_HARPIE_LADY, 0x1477 },                                      // Harpie Lady
    { CID_UMI, 0x150B },                                              // Umi
    { CID_POLYMERIZATION, CID_POLYMERIZATION_ART1 },                  // Polymerization
    { CID_POLYMERIZATION_ART1, CID_POLYMERIZATION },                  // No record
    { CID_DARK_MAGICIAN_ART2, CID_DARK_MAGICIAN },                    // Dark Magician
    { 0x1477, 0x182A },                                               // Cyber Harpie Lady
    { 0x150B, CID_UMI },                                              // A Legendary Ocean
    { 0x182A, 0x182B },                                               // Harpie Lady 1
    { 0x182B, 0x182C },                                               // Harpie Lady 2
    { 0x182C, CID_HARPIE_LADY },                                      // Harpie Lady 3
    { CID_NEO_SPACIAN_AQUA_DOLPHIN, CID_NEO_SPACIAN_MARINE_DOLPHIN }, // Neo-Spacian Aqua Dolphin
    { CID_NEO_SPACIAN_GLOW_MOSS, CID_NEO_SPACIAN_TWINKLE_MOSS },      // Neo-Spacian Glow Moss
    { CID_NEO_SPACIAN_MARINE_DOLPHIN, CID_NEO_SPACIAN_AQUA_DOLPHIN }, // Neo-Spacian Marine Dolphin
    { CID_NEO_SPACIAN_TWINKLE_MOSS, CID_NEO_SPACIAN_GLOW_MOSS },      // Neo-Spacian Twinkle Moss
    { 0x219B, 0x0E13 },                                               // Underground Arachnid
    { 0x219C, 0x0E12 },                                               // Hundred Eyes Dragon
    { 0x219D, 0x0E14 },                                               // Zeman the Ape King
    { 0x21CE, 0x0E41 },                                               // Moon Dragon Quilla
    { 0x2400, 0x0E10 },                                               // Frozen Fitzgerald
    { 0x2401, 0x0E11 },                                               // Dark Diviner
    { 0x2402, 0x0E40 },                                               // Dark Flattop
    { 0x2430, 0x0E4C },                                               // Meklord Emperor Wisel
    { 0x2431, 0x0E56 },                                               // Meklord Emperor Granel
    { 0x2432, 0x0E51 },                                               // Meklord Emperor Skiel
};

static const LevelUpRecord sLevelUpCids[] = {
    { 0x0E20, 0x0E21, 0 },                       // No record
    { 0x0E21, 0x0E22, 0 },                       // No record
    { 0x0E22, 0x0E21, 0 },                       // No record
    { 0x17D1, 0x1822, 0 },                       // Ultimate Insect LV1
    { 0x17D2, 0x17D3, 0 },                       // Horus the Black Flame Dragon LV4
    { 0x17D3, 0x17D4, 0 },                       // Horus the Black Flame Dragon LV6
    { 0x17D4, 0x17D3, 0 },                       // Horus the Black Flame Dragon LV8
    { 0x17D5, 0x17D6, 0 },                       // Dark Mimic LV1
    { 0x17D6, 0x17D5, 0 },                       // Dark Mimic LV3
    { 0x17D7, 0x17D8, 0 },                       // Mystic Swordsman LV2
    { 0x17D8, 0x1823, 0 },                       // Mystic Swordsman LV4
    { 0x17D9, 0x17DA, 0 },                       // Armed Dragon LV3
    { 0x17DA, 0x17DB, 0 },                       // Armed Dragon LV5
    { 0x17DB, 0x17DA, 0 },                       // Armed Dragon LV7
    { 0x1812, 0x1814, 0 },                       // Silent Swordsman LV3
    { 0x1814, 0x1816, 0 },                       // Silent Swordsman LV5
    { 0x1816, 0x1814, 0 },                       // Silent Swordsman LV7
    { 0x1817, 0x181A, 0 },                       // Silent Magician LV4
    { 0x181A, 0x1817, 0 },                       // Silent Magician LV8
    { 0x1822, 0x17D1, 0x185E },                  // Ultimate Insect LV3
    { 0x185E, 0x1822, 0x18AF },                  // Ultimate Insect LV5
    { 0x18AF, 0x185E, 0 },                       // Ultimate Insect LV7
    { 0x198C, 0x17DB, 0 },                       // Armed Dragon LV10
    { 0x1A6C, CID_NEO_SPACIAN_AQUA_DOLPHIN, 0 }, // Chrysalis Dolphin
    { 0x1AD6, 0x1AD7, 0 },                       // Allure Queen LV3
    { 0x1AD7, 0x1AD6, 0x1AD8 },                  // Allure Queen LV5
    { 0x1AD8, 0x1AD7, 0 },                       // Allure Queen LV7
    { 0x1ADC, 0x1ADD, 0 },                       // Dark Lucius LV4
    { 0x1ADD, 0x1ADC, 0x1ADE },                  // Dark Lucius LV6
    { 0x1ADE, 0x1ADD, 0 },                       // Dark Lucius LV8
    { 0x1BF3, 0x1A71, 0 },                       // Chrysalis Chicky
    { 0x1BF4, 0x1A74, 0 },                       // Chrysalis Pantail
    { 0x1BF5, CID_NEO_SPACIAN_GLOW_MOSS, 0 },    // Chrysalis Pinny
    { 0x1C04, 0x1A75, 0 },                       // Chrysalis Larva
    { 0x1C05, 0x1A72, 0 },                       // Chrysalis Mole
};

static const s16 sQuickEffectMonsterCids[] = {
    0x0E5B,             // No record
    0x0E63,             // No record
    0x0E64,             // No record
    0x0E6B,             // No record
    0x0E6C,             // No record
    0x0E82,             // No record
    0x0EB2,             // No record
    0x0FE0,             // Kuriboh
    0x1119,             // Sanga of the Thunder
    0x111A,             // Kazejin
    0x111B,             // Suijin
    0x13A7,             // Injection Fairy Lily
    0x148C,             // Maryokutai
    0x14B6,             // Dark Balter the Terrible
    0x14C7,             // Ryu Senshi
    0x1529,             // No record
    0x1534,             // No record
    0x158A,             // Gravekeeper's Watcher
    0x1594,             // Charm of Shabti
    0x15FC,             // Dark Paladin
    0x168F,             // Desrook Archfiend
    0x16B9,             // Strike Ninja
    0x1724,             // Winged Rhynos
    0x1771,             // Doomcaliber Knight
    0x1774,             // No record
    0x17C2,             // Blue-Eyes Shining Dragon
    0x17C6,             // Sorcerer of Dark Magic
    0x17D4,             // Horus the Black Flame Dragon LV8
    0x183A,             // A-Team: Trap Disposal Unit
    0x1906,             // Winged Kuriboh LV10
    0x1936,             // Arcana Knight Joker
    0x1A24,             // Herald of Purple Light
    0x1A25,             // Herald of Green Light
    0x1A60,             // Destiny Hero - Blade Master
    0x1A86,             // No record
    0x1AA5,             // Light and Darkness Dragon
    0x1AC6,             // Cyber Ogre
    0x1B2C,             // Phantom Beast Thunder-Pegasus
    0x1B44,             // D.D. Crow
    0x1B90,             // Carrierroid
    0x1C03,             // Rainbow Dragon
    0x1C0A,             // Necro Gardna
    0x1C87,             // Gladiator Beast Heraklinos
    0x1CAF,             // White Night Dragon
    0x1CB0,             // Arcana Force EX - The Light Ruler
    0x1CCC,             // Light End Dragon
    0x1CE5,             // Thunder King Rai-Oh
    0x1D0A,             // Superancient Deepsea King Coelacanth
    0x1D66,             // Winged Kuriboh LV9
    0x1D8F,             // Prime Material Dragon
    0x1D96,             // Honest
    0x1DA3,             // Arcana Force XIV - Temperance
    0x1DED,             // Hanewata
    0x1DF9,             // Herald of Orange Light
    0x1DFA,             // Herald of Perfection
    0x1E17,             // Shield Warrior
    0x1E26,             // Psychic Commander
    0x1E36,             // Stardust Dragon
    0x1E3A,             // Thought Ruler Archfiend
    0x1ECA,             // Gadget Driver
    0x1ED5,             // Tytannial, Princess of Camellias
    0x1F09,             // Naturia Rock
    0x1F0B,             // Naturia Vein
    0x1F21,             // Naturia Beast
    0x1F40,             // Trap Reactor -Y FI
    0x1F42,             // Spell Reactor -RE
    0x1F58,             // Lifeforce Harmonizer
    0x1F5A,             // Inmato
    0x1F9B,             // Stardust Dragon/Assault Mode
    0x1FAE,             // Mist Valley Apex Avian
    0x1FB9,             // Mist Valley Thunder Lord
    0x1FCC,             // Prime Material Falcon
    0x1FE0,             // Hedge Guard
    0x1FE4,             // Blackwing - Kalut the Moon Shadow
    0x1FEF,             // Koa'ki Meiru Guardian
    0x2033,             // Naturia Sunflower
    0x2044,             // Naturia Barkion
    0x207B,             // Shiny Black "C"
    0x20CA,             // Fabled Ashenveil
    0x20CF,             // Naturia Horneedle
    0x20D9,             // Ally of Justice Cycle Reader
    0x20DE,             // Dragunity Knight - Gae Bulg
    0x20EF,             // Phoenix Gearfried
    0x20F9,             // Zero Gardna
    0x211B,             // Majestic Star Dragon
    0x2177,             // Naturia Butterfly
    0x2182,             // Naturia Landoise
    0x2183,             // Gauntlet Warrior
    CID_JUNK_COLLECTOR, // Junk Collector
    0x2204,             // Genex Ally Chemistrer
    0x2210,             // Naturia Stinkbug
    0x2213,             // Naturia White Oak
    0x2217,             // Naturia Exterio
    0x2264,             // Koa'ki Meiru Sandman
    0x22C2,             // Gem-Merchant
    0x22C6,             // Magflare the Molten Swordsman
    0x22E5,             // Effect Veiler
    0x22E7,             // Damage Eater
    0x22E9,             // Stronghold Guardian
    0x2355,             // Junk Gardna
    0x2376,             // Swift Scarecrow
    0x2395,             // Naturia Stag Beetle
    0x239D,             // Shooting Star Dragon
    0x239E,             // Formula Synchron
    0x23EF,             // Chevalier de Fleur
    0x23FF,             // Junk Defender
    0x2413,             // Justice Bringer
    0x241B,             // Blackwing - Jetstream the Blue Sky
    0x2430,             // Meklord Emperor Wisel
    0x2451,             // Barrier Resonator
    0x2454,             // Blackwing - Calima the Haze
    0x2460,             // Legendary Six Samurai - Enishi
    0x2464,             // Kagemusha of the Six Samurai
    0x2465,             // Shien's Squire
    0x2472,             // Loki, Lord of the Aesir
    0x2474,             // Legendary Six Samurai - Shi En
    0x24B0,             // Laval Stannon
    0x24B2,             // Vylon Omega
};

static const ArtworkRecord sArtworks[] = {
    { CID_BLUE_EYES_WHITE_DRAGON, 1 },  // 0x0ED8 Blue-Eyes White Dragon
    { CID_BLUE_EYES_WHITE_DRAGON, 2 },  // 0x0ED9 Blue-Eyes White Dragon
    { CID_BLUE_EYES_WHITE_DRAGON, 3 },  // 0x0EDA Blue-Eyes White Dragon
    { 0x0FB5, 1 },                      // 0x0EDB Flame Swordsman
    { 0x0FBC, 1 },                      // 0x0EDC Summoned Skull
    { 0x0FBC, 2 },                      // 0x0EDD Summoned Skull
    { CID_DARK_MAGICIAN, 1 },           // 0x0EDE Dark Magician
    { CID_DARK_MAGICIAN, 2 },           // 0x0EDF Dark Magician
    { CID_DARK_MAGICIAN, 3 },           // 0x0EE0 Dark Magician
    { 0x0FCC, 1 },                      // 0x0EE1 Gaia The Fierce Knight
    { 0x0FCF, 1 },                      // 0x0EE2 Celtic Guardian
    { 0x0FE0, 1 },                      // 0x0EE3 Kuriboh
    { 0x0FE0, 2 },                      // 0x0EE4 Kuriboh
    { 0x0FE6, 1 },                      // 0x0EE5 Tiger Axe
    { 0x0FEB, 1 },                      // 0x0EE6 Thousand Dragon
    { 0x0FF8, 1 },                      // 0x0EE7 Red-Eyes B. Dragon
    { 0x0FF8, 2 },                      // 0x0EE8 Red-Eyes B. Dragon
    { 0x0FF8, 3 },                      // 0x0EE9 Red-Eyes B. Dragon
    { 0x1110, 1 },                      // 0x0EEA Millennium Shield
    { 0x1121, 1 },                      // 0x0EEB La Jinn the Mystical Genie of the Lamp
    { 0x1122, 1 },                      // 0x0EEC Blue-Eyes Ultimate Dragon
    { 0x112A, 1 },                      // 0x0EED Pendulum Machine
    { 0x112C, 1 },                      // 0x0EEE Launcher Spider
    { 0x11BA, 1 },                      // 0x0EEF Gemini Elf
    { 0x1231, 1 },                      // 0x0EF0 Kunai with Chain
    { 0x1238, 1 },                      // 0x0EF1 Metalmorph
    { 0x123B, 1 },                      // 0x0EF2 Crush Card Virus
    { 0x1246, 1 },                      // 0x0EF3 Harpie's Feather Duster
    { 0x1253, 1 },                      // 0x0EF4 Acid Trap Hole
    { 0x1254, 1 },                      // 0x0EF5 Widespread Ruin
    { 0x128C, 1 },                      // 0x0EF6 Red-Eyes Black Metal Dragon
    { 0x128F, 1 },                      // 0x0EF7 Panther Warrior
    { 0x129E, 1 },                      // 0x0EF8 Dark Magician Girl
    { 0x129E, 2 },                      // 0x0EF9 Dark Magician Girl
    { 0x12BE, 1 },                      // 0x0EFA Toon World
    { CID_POLYMERIZATION, 1 },          // 0x0EFB Polymerization
    { 0x138C, 1 },                      // 0x0EFC Vorse Raider
    { 0x14AC, 1 },                      // 0x0EFD Viser Des
    { 0x154B, 1 },                      // 0x0EFE Gilford the Lightning
    { 0x15B4, 1 },                      // 0x0EFF XYZ-Dragon Cannon
    { 0x15B4, 2 },                      // 0x0F00 XYZ-Dragon Cannon
    { 0x15FC, 1 },                      // 0x0F01 Dark Paladin
    { 0x15FC, 2 },                      // 0x0F02 Dark Paladin
    { 0x18A6, 1 },                      // 0x0F03 Elemental Hero Avian
    { 0x18A7, 1 },                      // 0x0F04 Elemental Hero Burstinatrix
    { 0x18A9, 1 },                      // 0x0F05 Elemental Hero Sparkman
    { 0x18AA, 1 },                      // 0x0F06 Winged Kuriboh
    { CID_CYBER_DRAGON, 1 },            // 0x0F07 Cyber Dragon
    { 0x18FD, 1 },                      // 0x0F08 Cyber End Dragon
    { CID_BLUE_EYES_WHITE_DRAGON, 4 },  // 0x0F09 Blue-Eyes White Dragon
    { 0x0FBC, 3 },                      // 0x0F0A Summoned Skull
    { CID_DARK_MAGICIAN, 4 },           // 0x0F0B Dark Magician
    { 0x0FCF, 2 },                      // 0x0F0C Celtic Guardian
    { 0x0FF8, 4 },                      // 0x0F0D Red-Eyes B. Dragon
    { 0x1000, 1 },                      // 0x0F0E Gyakutenno Megami
    { 0x1296, 1 },                      // 0x0F0F Jinzo
    { 0x129E, 3 },                      // 0x0F10 Dark Magician Girl
    { 0x1377, 1 },                      // 0x0F11 Buster Blader
    { CID_OBELISK_THE_TORMENTOR, 1 },   // 0x0F12 Obelisk the Tormentor
    { CID_THE_WINGED_DRAGON_OF_RA, 1 }, // 0x0F13 The Winged Dragon of Ra
};

// Vision Wind spends counters. Synchro Return only checks the balance.
#define VISION_WIND_COST 2
#define SYNCHRO_RETURN_MINIMUM 3

#if VISION_WIND_COST < 0 || VISION_WIND_COST > 12 || SYNCHRO_RETURN_MINIMUM < 0 || SYNCHRO_RETURN_MINIMUM > 12
#error "Choose Speed Counter thresholds between 0 and 12"
#endif

// Only Spells pass the lookup test. Some slots correspond to traps or empty cids.
static const SpeedSpellRecord sSpeedSpells[SPEED_SPELL_COUNT] = {
    { 0, VISION_WIND_COST, 0 },   // 0x0DAD Speed Spell - Vision Wind
    { 0, 4, 0 },                  // 0x0DAE Speed Spell - Angel Baton
    { 0, 0, 0 },                  // 0x0DAF Speed Spell - Gap Storm
    { 0, 6, 0x12EC },             // 0x0DB0 Speed Spell - Shift Down
    { 0, 1, 0 },                  // 0x0DB1 Speed Spell - Silver Contrails
    { SYNCHRO_RETURN_MINIMUM, 0, 0 }, // 0x0DB2 Speed Spell - Synchro Return
    { 2, 1, 0 },                  // 0x0DB3 Speed Spell - Speed Energy
    { 0, 2, 0 },                  // 0x0DB4 Speed Spell - Zero Reverse
    { 4, 0, 0 },                  // 0x0DB5 Speed Spell - Dash Pilfer
    { 5, 2, 0 },                  // 0x0DB6 Speed Spell - Final Attack
    { 3, 0, 0 },                  // 0x0DB7 Speed Spell - Reactor Pod
    { 0, 0, 0 },                  // 0x0DB8 Speed Spell - Overboost
    { 0, 8, 0 },                  // 0x0DB9 Speed Spell - The End of the Storm
    { 2, 0, CID_POLYMERIZATION }, // 0x0DBA Speed Spell - Speed Fusion
    { 0, 2, 0 },                  // 0x0DBB Speed Spell - Sonic Buster
    { 3, 0, 0 },                  // 0x0DBC Speed Spell - Rapid Shotwing
    { 12, 0, 0 },                 // 0x0DBD Speed Spell - Accelerator Draw
    { 2, 0, 0 },                  // 0x0DBE Speed Spell - Summon Speeder
    { 3, 0, 0 },                  // 0x0DBF Speed Spell - Power Baton
    { 0, 0, 0 },                  // 0x0DC0 Slip Stream
    { 0, 0, 0 },                  // 0x0DC1 Speed Booster
    { 0, 0, 0 },                  // 0x0DC2 Acceleration Zone
    { 0, 0, 0 },                  // 0x0DC3 Des Accelerator
    { 2, 0, 0 },                  // 0x0DC4 Speed Spell - Speed Jammer
    { 0, 0, 0 },                  // 0x0DC5 Speed Spell - Acceleration Limiter
    { 0, 0, 0 },                  // 0x0DC6 Speed Spell - Slowdown Machine
    { 0, 6, 0 },                  // 0x0DC7 Speed Spell - Wheelie Breaker
    { 0, 12, 0x10F7 },            // 0x0DC8 Speed Spell - Raigeki
    { 1, 0, 0x1101 },             // 0x0DC9 Speed Spell - Tremendous Fire
    { 0, 12, 0x1246 },            // 0x0DCA Speed Spell - Harpie's Feather Duster
    { 0, 6, 0x12C3 },             // 0x0DCB Speed Spell - Brain Control
    { 6, 3, 0x12D1 },             // 0x0DCC Speed Spell - Mind Control
    { 0, 4, 0x12D2 },             // 0x0DCD Speed Spell - Scapegoat
    { 0, 5, 0x12D5 },             // 0x0DCE Speed Spell - Card Destruction
    { 4, 0, 0x12E3 },             // 0x0DCF Speed Spell - Fissure
    { 0, 10, 0x12EA },            // 0x0DD0 Speed Spell - Monster Reborn
    { 2, 0, 0x12F8 },             // 0x0DD1 Speed Spell - Tribute to The Doomed
    { 0, 5, 0x1315 },             // 0x0DD2 Speed Spell - Last Will
    { 0, 6, 0x131B },             // 0x0DD3 Speed Spell - Heavy Storm
    { 2, 0, 0x131F },             // 0x0DD4 Speed Spell - Upstart Goblin
    { 1, 0, 0x1321 },             // 0x0DD5 Speed Spell - Final Destiny
    { 0, 8, 0x1325 },             // 0x0DD6 Speed Spell - Delinquent Duo
    { 0, 2, 0x132D },             // 0x0DD7 Speed Spell - Mystical Space Typhoon
    { 0, 4, 0x132E },             // 0x0DD8 Speed Spell - Giant Trunade
    { 0, 12, 0x132F },            // 0x0DD9 Speed Spell - Painful Choice
    { 0, 3, 0x1363 },             // 0x0DDA Speed Spell - Nobleman of Crossout
    { 0, 2, 0x1364 },             // 0x0DDB Speed Spell - Nobleman of Extermination
    { 2, 0, 0x1365 },             // 0x0DDC Speed Spell - The Shallow Grave
    { 2, 0, 0x1391 },             // 0x0DDD Speed Spell - Riryoku
    { 0, 2, 0x13EB },             // 0x0DDE Speed Spell - Soul Exchange
    { 2, 0, 0x13FE },             // 0x0DDF Speed Spell - De-Fusion
    { 6, 3, 0x1407 },             // 0x0DE0 Speed Spell - Cold Wave
    { 0, 6, 0x1409 },             // 0x0DE1 Speed Spell - Limiter Removal
    { 0, 3, 0x142A },             // 0x0DE2 Speed Spell - Creature Swap
    { 2, 0, 0x1430 },             // 0x0DE3 Speed Spell - Mystic Box
    { 2, 0, 0x145E },             // 0x0DE4 Speed Spell - Offerings to the Doomed
    { 0, 2, 0x1474 },             // 0x0DE5 Speed Spell - Foolish Burial
    { 2, 0, 0x149B },             // 0x0DE6 Speed Spell - Bait Doll
    { 0, 2, 0x14EB },             // 0x0DE7 Speed Spell - Shrink
    { 0, 2, 0x1538 },             // 0x0DE8 Speed Spell - Book of Moon
    { 3, 0, 0x1581 },             // 0x0DE9 Speed Spell - Enemy Controller
    { 0, 8, 0x15A3 },             // 0x0DEA Speed Spell - Metamorphosis
    { 2, 0, 0x15E9 },             // 0x0DEB Speed Spell - Dark Core
    { 0, 1, 0x1600 },             // 0x0DEC Speed Spell - Fiend's Sanctuary
    { 2, 0, 0x162B },             // 0x0DED Speed Spell - My Body as a Shield
    { 0, 2, 0x166F },             // 0x0DEE Speed Spell - Soul Taker
    { 2, 0, 0x16D1 },             // 0x0DEF Speed Spell - Chaos End
    { 1, 0, 0x16D9 },             // 0x0DF0 Speed Spell - Reload
    { 0, 2, 0x1710 },             // 0x0DF1 Speed Spell - Stray Lambs
    { 0, 3, 0x1711 },             // 0x0DF2 Speed Spell - Smashing Ground
    { 0, 2, 0x1773 },             // 0x0DF3 Speed Spell - Shield Crush
    { 3, 0, 0x179E },             // 0x0DF4 Speed Spell - Special Hurricane
    { 0, 2, 0x17F2 },             // 0x0DF5 Speed Spell - Hammer Shot
    { 0, 3, 0x1811 },             // 0x0DF6 Speed Spell - Gold Sarcophagus
    { 3, 0, 0x1844 },             // 0x0DF7 Speed Spell - Back to Square One
    { 0, 3, 0x1920 },             // 0x0DF8 Speed Spell - Miracle Fusion
    { 0, 2, 0x196F },             // 0x0DF9 Speed Spell - Pot of Avarice
    { 2, 0, 0x198D },             // 0x0DFA Speed Spell - Magical Mallet
    { 0, 1, 0x198E },             // 0x0DFB Speed Spell - Inferno Reckless Summon
    { 0, 2, 0x1AF8 },             // 0x0DFC Speed Spell - Chain Strike
    { 2, 0, 0x1B53 },             // 0x0DFD Speed Spell - Ancient Rules
    { 2, 0, 0x1B57 },             // 0x0DFE Speed Spell - Twister
    { 2, 0, 0x1BD6 },             // 0x0DFF Speed Spell - Tornado
    { 2, 0, 0x1C33 },             // 0x0E00 Speed Spell - Double Summon
    { 2, 0, 0x1C34 },             // 0x0E01 Speed Spell - Summoner's Art
    { 2, 0, 0x1E3E },             // 0x0E02 Speed Spell - Battle Tuned
    { 2, 0, 0 },                  // 0x0E03 Speed Spell - Curse of Fate
    { 3, 0, 0 },                  // 0x0E04 Speed Spell - Half Seize
    { 2, 0, 0 },                  // 0x0E05 Speed Spell - Tune Up 123
    { 2, 0, 0 },                  // 0x0E06 Speed Spell - Count Up
    { 2, 0, 0 },                  // 0x0E07 Speed Spell - High Speed Crash
    { 2, 0, 0 },                  // 0x0E08 Speed Spell - Synchro Defuse
    { 3, 0, 0 },                  // 0x0E09 Speed Spell - Speed Storm
    { 0, 3, 0 },                  // 0x0E0A Speed Spell - Summon Close
    { 0, 0, 0 },                  // 0x0E0B Speed Edge
    { 0, 0, 0 },                  // 0x0E0C Full Throttle
    { 0, 0, 0 },                  // 0x0E0D Slowdown Trap
    { 0, 0, 0 },                  // 0x0E0E No record
    { 0, 0, 0 },                  // 0x0E0F No record
    { 0, 0, 0 },                  // 0x0E10 No record
    { 2, 0, 0x12F9 },             // 0x0D49 Speed Spell - Soul Release
    { 0, 7, 0x1324 },             // 0x0D4A Speed Spell - Confiscation
    { 0, 8, 0x132B },             // 0x0D4B Speed Spell - The Forceful Sentry
    { 2, 0, 0x140B },             // 0x0D4C Speed Spell - Insect Imitation
    { 0, 3, 0x14D0 },             // 0x0D4D Speed Spell - Reinforcement of the Army
    { 3, 0, 0x14D2 },             // 0x0D4E Speed Spell - The Warrior Returning Alive
    { 2, 0, 0x14DF },             // 0x0D4F Speed Spell - A Wingbeat of Giant Dragon
    { 3, 0, 0x14E1 },             // 0x0D50 Speed Spell - Stamping Destruction
    { 0, 3, 0x1536 },             // 0x0D51 Speed Spell - Book of Life
    { 2, 0, 0x15FF },             // 0x0D52 Speed Spell - Diffusion Wave-Motion
    { 2, 0, 0x16CE },             // 0x0D53 Speed Spell - Wild Nature's Release
    { 2, 0, 0x1714 },             // 0x0D54 Speed Spell - Salvage
    { 2, 0, 0x17F1 },             // 0x0D55 Speed Spell - Dark Factory of Mass Production
    { 2, 0, 0x1845 },             // 0x0D56 Speed Spell - Monster Reincarnation
    { 0, 3, 0x1A7F },             // 0x0D57 Speed Spell - Overload Fusion
    { 2, 0, 0x1AA6 },             // 0x0D58 Speed Spell - Tail Swipe
    { 3, 0, 0x1AF5 },             // 0x0D59 Speed Spell - Instant Fusion
    { 0, 3, 0x1B1D },             // 0x0D5A Speed Spell - Burial from a Different Dimension
    { 0, 2, 0x1B26 },             // 0x0D5B Speed Spell - Destiny Draw
    { 2, 0, 0x1C50 },             // 0x0D5C Speed Spell - Trade-In
    { 2, 0, 0x1C58 },             // 0x0D5D Speed Spell - Swing of Memories
    { 0, 2, 0x1D1E },             // 0x0D5E Speed Spell - Fires of Doomsday
    { 0, 3, 0x1D24 },             // 0x0D5F Speed Spell - Gladiator Proving Ground
    { 0, 3, 0x1D92 },             // 0x0D60 Speed Spell - Allure of Darkness
    { 4, 0, 0x1DC9 },             // 0x0D61 Speed Spell - Solar Recharge
    { 0, 4, 0x1E43 },             // 0x0D62 Speed Spell - Emergency Teleport
    { 0, 4, 0x1EBC },             // 0x0D63 Speed Spell - Charge of the Light Brigade
    { 0, 4, 0x2005 },             // 0x0D64 Speed Spell - One for One
    { 0, 1, 0x2015 },             // 0x0D65 Speed Spell - Forbidden Chalice
    { 0, 3, 0x209C },             // 0x0D66 Speed Spell - Saber Slash
    { 0, 1, 0x209F },             // 0x0D67 Speed Spell - Ancient Leaf
    { 0, 2, 0x2121 },             // 0x0D68 Speed Spell - Earthbound Whirlwind
    { 0, 2, 0x212D },             // 0x0D69 Speed Spell - Moray of Greed
    { 2, 0, 0x2131 },             // 0x0D6A Speed Spell - Faustian Bargain
    { 0, 8, 0 },                  // 0x0D6B Speed Spell - Deceased Synchron
    { 0, 7, 0 },                  // 0x0D6C Speed Spell - Tyrant Force
    { 2, 0, 0 },                  // 0x0D6D Speed Spell - Ignition
    { 4, 0, 0 },                  // 0x0D6E Speed Spell - Speed Force
    { 2, 0, 0 },                  // 0x0D6F Speed Spell - Star Force
    { 3, 0, 0 },                  // 0x0D70 Speed Spell - Overtune
    { 2, 0, 0x1698 },             // 0x0D71 Speed Spell - Contract with the Abyss
    { 0, 3, 0x169C },             // 0x0D72 Speed Spell - Final Countdown
    { 2, 0, 0x1716 },             // 0x0D73 Speed Spell - Earth Chant
    { 0, 4, 0x1B54 },             // 0x0D74 Speed Spell - Advanced Ritual Art
    { 2, 0, 0x1E47 },             // 0x0D75 Speed Spell - Recycling Batteries
    { 2, 0, 0x1EE8 },             // 0x0D76 Speed Spell - Psychokinesis
    { 0, 2, 0x1F72 },             // 0x0D77 Speed Spell - Telekinetic Power Well
    { 0, 4, 0x209E },             // 0x0D78 Speed Spell - Rekindling
    { 0, 2, 0x20BA },             // 0x0D79 Speed Spell - Swallow's Nest
    { 2, 0, 0x212C },             // 0x0D7A Speed Spell - Preparation of Rites
    { 3, 0, 0x21D0 },             // 0x0D7B Speed Spell - Cards of Consonance
    { 0, 2, 0x2282 },             // 0x0D7C Speed Spell - Dawn of the Herald
    { 2, 0, 0x2313 },             // 0x0D7D Speed Spell - Scrapstorm
    { 0, 2, 0x231C },             // 0x0D7E Speed Spell - Miracle Synchro Fusion
    { 4, 0, 0x2321 },             // 0x0D7F Speed Spell - Pot of Duality
    { 0, 3, 0x23A2 },             // 0x0D80 Speed Spell - Tuning
    { 0, 5, 0x2482 },             // 0x0D81 Speed Spell - Stardust Shimmer
    { 0, 1, 0x2488 },             // 0x0D82 Speed Spell - Forbidden Lance
};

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

    // Keep this unreferenced table in the small constant pool without emitting a load.
    (void)sUnusedCids;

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

#define CARD_GENRE_FLIP_EFFECT 0x16

// Soul Reversal also has this genre bit. Only monsters pass the type test.
s32 Card_GetFlipEffectKind(s32 cid) {
    s32 type = Card_GetType(cid);

    if (CARD_IS_MONSTER(cid, type) && Card_HasGenre(cid, CARD_GENRE_FLIP_EFFECT)) {
        if (CardList_Contains(cid, sFlipTriggerCids, ARRAY_COUNT(sFlipTriggerCids))) {
            return CARD_FLIP_EFFECT_TRIGGER;
        }
        return CARD_FLIP_EFFECT_STANDARD;
    }
    return CARD_FLIP_EFFECT_NONE;
}

// Kinds 2 and 4 specify an exclusive Summoning condition. Kinds 3 and 4 name the
// card that performs the Summon. Card_CanBeSpecialSummoned rejects kinds 2 and 4.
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

// Kind 1 includes monsters that require a Fusion or Synchro Summon. Kind 2 names
// Dark Fusion and kind 5 names NEX or Mask Change. Kind 4 includes fusions such as
// XYZ-Dragon Cannon and is the default for unlisted Synchro and Dark Synchro Monsters.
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
BOOL Card_IsExtraDeckKind0To3(s32 cid) {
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
BOOL Card_RequiresThreeSameRaceTributes(s32 cid) {
    return CardList_Contains(cid, sThreeSameRaceTributeCids, ARRAY_COUNT(sThreeSameRaceTributeCids));
}

// Whether an effect can Special Summon the monster. The name comes from what it refuses:
// Spirit monsters, the list of Card_RequiresThreeSameRaceTributes, the monsters whose text says they cannot be
// Special Summoned (sNoSpecialSummonCids), Fusion and Synchro Monsters of Card_GetExtraDeckSummonKind 1,
// 2, 3 and 5, and the other monsters of Card_GetSpecialSummonKind 2 and 4.
BOOL Card_CanBeSpecialSummoned(s32 cid) {
    BOOL isSpirit = Card_GetType(cid) == CARD_TYPE_SPIRIT;

    if (isSpirit) {
        return FALSE;
    }
    if (CardList_Contains(cid, sThreeSameRaceTributeCids, ARRAY_COUNT(sThreeSameRaceTributeCids))) {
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

// The number of turns the card counts (Swords of Revealing Light: 3; Final Countdown: -20), 0
// for a card that counts none and 0xFFFF for one that counts without a limit (Wave-Motion
// Cannon). What the sign tells is not known.
s32 Card_GetTurnCount(s32 cid) {
    CardValue *record =
        CardTable_Find(cid, sTurnCounts, ARRAY_COUNT(sTurnCounts), sizeof(CardValue));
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
    CardValue *record =
        CardTable_Find(cid, sSpellCounterLimits, ARRAY_COUNT(sSpellCounterLimits), sizeof(CardValue));

    if (record != NULL) {
        return record->value;
    }
    return 0;
}

BOOL Card_GainsSpellCountersOnSpellActivation(s32 cid) {
    return CardList_Contains(cid, sSpellCounterOnActivationCids, ARRAY_COUNT(sSpellCounterOnActivationCids));
}

BOOL Card_HoldsGenericCounters(s32 cid) {
    return CardList_Contains(cid, sGenericCounterCids, ARRAY_COUNT(sGenericCounterCids));
}

BOOL Card_HasSelfDiscardEffect(s32 cid) {
    return CardList_Contains(cid, sSelfDiscardEffectCids, ARRAY_COUNT(sSelfDiscardEffectCids));
}

BOOL Card_HasHandEffect(s32 cid) {
    if (CardList_Contains(cid, sSelfDiscardEffectCids, ARRAY_COUNT(sSelfDiscardEffectCids))) {
        return TRUE;
    }
    return CardList_Contains(cid, sOtherHandEffectCids, ARRAY_COUNT(sOtherHandEffectCids));
}

BOOL Card_HasHandSummonTrigger(s32 cid) {
    return CardList_Contains(cid, sHandSummonTriggerCids, ARRAY_COUNT(sHandSummonTriggerCids));
}

// Includes Fusion Gate, Royal Oppression and Mausoleum of the Emperor.
BOOL func_02023584(s32 cid) {
    return CardList_Contains(cid, data_0209ba5c, ARRAY_COUNT(data_0209ba5c));
}

// A monster that can take the place of a Fusion Material Monster.
BOOL Card_IsFusionSubstitute(s32 cid) {
    return CardList_Contains(cid, sFusionSubstituteCids, ARRAY_COUNT(sFusionSubstituteCids));
}

// These Fusion Monsters require their listed materials.
BOOL Card_AllowsFusionSubstitute(s32 cid) {
    if (CardList_Contains(cid, sNoFusionSubstituteCids, ARRAY_COUNT(sNoFusionSubstituteCids))) {
        return FALSE;
    }
    return TRUE;
}

BOOL Card_CannotSwitchControl(s32 cid) {
    return CardList_Contains(cid, sFixedControlCids, ARRAY_COUNT(sFixedControlCids));
}

// Both Speed Worlds, Amplifier, Spiritualism and a cid without a record.
BOOL Card_CannotBeNegated(s32 cid) {
    return CardList_Contains(cid, sCannotBeNegatedCids, ARRAY_COUNT(sCannotBeNegatedCids));
}

// The only entry, 0x1A9F, has no record.
BOOL func_020235e0(s32 cid) {
    return CardList_Contains(cid, data_0209ba10, ARRAY_COUNT(data_0209ba10));
}

BOOL Card_IsPlacedOnlyByEffect(s32 cid) {
    return CardList_Contains(cid, sPlacedOnlyByEffectCids, ARRAY_COUNT(sPlacedOnlyByEffectCids));
}

// The Equip Spell that corresponds to this Guardian, or 0.
s32 Card_GetGuardianEquipCid(s32 cid) {
    CardValue *record =
        CardTable_Find(cid, sGuardianEquips, ARRAY_COUNT(sGuardianEquips), sizeof(CardValue));

    if (record != NULL) {
        return record->value;
    }
    return 0;
}

// The /Assault Mode monster of a monster that has one, the base monster of an /Assault Mode
// monster, and 0 for any other card.
s32 Card_GetAssaultModeCounterpart(s32 cid) {
    CardValue *record =
        CardTable_Find(cid, sAssaultModeCounterparts, ARRAY_COUNT(sAssaultModeCounterparts), sizeof(CardValue));

    if (record != NULL) {
        return record->value;
    }
    return 0;
}

BOOL Card_CopiesEffect(s32 cid) {
    return CardList_Contains(cid, sEffectCopyCids, ARRAY_COUNT(sEffectCopyCids));
}

BOOL Card_IsEquipTrap(s32 cid) {
    return CardList_Contains(cid, sEquipTrapCids, ARRAY_COUNT(sEquipTrapCids));
}

// Each card can copy the effect of a Normal Trap in a Graveyard.
BOOL Card_CopiesNormalTrapEffect(s32 cid) {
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

s32 Card_GetSpeedSpellMinimumCounters(s32 cid) {
    const SpeedSpellRecord *record = Card_GetSpeedSpellRecord(cid);

    if (record != NULL) {
        return record->minimumCounters;
    }
    return 0;
}

s32 Card_GetSpeedSpellCounterCost(s32 cid) {
    const SpeedSpellRecord *record = Card_GetSpeedSpellRecord(cid);

    if (record != NULL) {
        return record->counterCost;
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

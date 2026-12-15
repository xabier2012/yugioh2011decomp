// Card_IsInArchetype dispatches by index. Overlay 3 also calls many tests directly.
// Keep each list sorted by cid for binary search. Some tests combine multiple lists.
// Declaration order matters because mwcc sorts the tables by size, including ties.
#pragma thumb on

#include "card_archetype.h"

#include "card.h"
#include "card_lists.h"

// A cid and a value for it. The tables of these are sorted by cid.
typedef struct {
    /* 0x0 */ s16 cid;
    /* 0x2 */ s16 value;
} CardValue; // size 0x4

static const s16 sNitroWarriorCids[] = {
    0x1E35, // Nitro Warrior
};

static const s16 sHeroOtherCids[] = {
    0x1A81, // Hero's Bond
};

static const s16 sBrokenBambooSwordCids[] = {
    0x1C39, // Broken Bamboo Sword
};

static const s16 data_0209c582[] = {
    0x1433, // No record
    0x1434, // No record
};

static const s16 sMaskedHeroCids[] = {
    0x236B, // Masked Hero Goka
    0x236D, // Masked Hero Vapor
};

static const s16 sVisionHeroCids[] = {
    0x2374, // Vision Hero Adoration
    0x23EC, // Vision Hero Trinity
};

static const s16 sRainbowDragonCids[] = {
    0x1C03, // Rainbow Dragon
    0x1CEE, // Rainbow Dark Dragon
};

static const s16 sInmatoCids[] = {
    0x1F5A, // Inmato
    0x225E, // Cherry Inmato
};

static const s16 sBlazeAcceleratorCids[] = {
    0x1BAE, // Blaze Accelerator
    0x1BB0, // Tri-Blaze Accelerator
};

static const s16 sSkyblasterCids[] = {
    0x0F5F, // Skyblaster Token
    0x1CD8, // Phantom Skyblaster
};

static const s16 data_0209c5a0[] = {
    0x250E, // No record
    0x2542, // No record
    0x2551, // No record
};

static const s16 sAesirCids[] = {
    0x2471, // Thor, Lord of the Aesir
    0x2472, // Loki, Lord of the Aesir
    0x2473, // Odin, Father of the Aesir
};

static const s16 sAllureQueenCids[] = {
    0x1AD6, // Allure Queen LV3
    0x1AD7, // Allure Queen LV5
    0x1AD8, // Allure Queen LV7
};

static const s16 sMajesticCids[] = {
    0x20F4, // Majestic Dragon
    0x211B, // Majestic Star Dragon
    0x21CB, // Majestic Red Dragon
};

static const s16 sVehicroidCids[] = {
    0x1A53, // Super Vehicroid Jumbo Drill
    0x1A5C, // Vehicroid Connection Zone
    0x1AB3, // Super Vehicroid - Stealth Union
};

static const s16 sSymphonicWarriorCids[] = {
    0x246C, // Symphonic Warrior Basses
    0x246D, // Symphonic Warrior Drumss
    0x246E, // Symphonic Warrior Piaano
};

static const s16 data_0209c5ca[] = {
    0x250B, // No record
    0x250C, // No record
    0x250D, // No record
    0x2532, // No record
};

static const s16 sCyberDragonFusionCids[] = {
    0x18FC, // Cyber Twin Dragon
    0x18FD, // Cyber End Dragon
    0x1A4E, // Chimeratech Overdragon
    0x1CEB, // Chimeratech Fortress Dragon
};

static const s16 sSixSamuraiSpellTrapCids[] = {
    0x1B5F, // Return of the Six Samurai
    0x1C92, // Cunning of the Six Samurai
    0x1D22, // Six Samurai United
    0x247D, // Asceticism of the Six Samurai
};

static const s16 sExtraDeckKind3ArchetypeCids[] = {
    0x0EA1, // No record
    0x0EA2, // No record
    0x1C55, // No record
    0x1C5F, // No record
};

static const s16 sGladiatorBeastsBattleCids[] = {
    0x1C8C, // Gladiator Beast's Battle Halberd
    0x1C8D, // Gladiator Beast's Battle Gladius
    0x1C8E, // Gladiator Beast's Battle Manica
    0x1D23, // Gladiator Beast's Battle Archfiend Shield
};

static const s16 sForbiddenOneCids[] = {
    0x0FB7, // Right Leg of the Forbidden One
    0x0FB8, // Left Leg of the Forbidden One
    0x0FB9, // Right Arm of the Forbidden One
    0x0FBA, // Left Arm of the Forbidden One
    0x0FBB, // Exodia the Forbidden One
};

static const s16 sReactorCids[] = {
    0x0DB7, // Speed Spell - Reactor Pod
    0x1F3E, // Summon Reactor -SK
    0x1F40, // Trap Reactor -Y FI
    0x1F42, // Spell Reactor -RE
    0x2546, // No record
};

static const s16 sIronChainCids[] = {
    0x1ECD, // Iron Chain Repairman
    0x1ECE, // Iron Chain Snake
    0x1ECF, // Iron Chain Blaster
    0x1ED0, // Iron Chain Coil
    0x1EDB, // Iron Chain Dragon
};

static const s16 sAssaultModeCids[] = {
    0x1F47, // Red Dragon Archfiend/Assault Mode
    0x1F51, // Doomkaiser Dragon/Assault Mode
    0x1F52, // Hyper Psychic Blaster/Assault Mode
    0x1F53, // Arcanite Magician/Assault Mode
    0x1F9B, // Stardust Dragon/Assault Mode
    0x1FCA, // Colossal Fighter/Assault Mode
};

static const s16 sSphinxCids[] = {
    0x152E, // Guardian Sphinx
    0x17C7, // Andro Sphinx
    0x17C8, // Sphinx Teleia
    0x17C9, // Theinen the Great Sphinx
    0x18B1, // Hieracosphinx
    0x18B2, // Criosphinx
};

static const s16 sChrysalisCids[] = {
    0x1A6C, // Chrysalis Dolphin
    0x1BF3, // Chrysalis Chicky
    0x1BF4, // Chrysalis Pantail
    0x1BF5, // Chrysalis Pinny
    0x1C04, // Chrysalis Larva
    0x1C05, // Chrysalis Mole
};

static const s16 sBesCids[] = {
    0x0EA5, // No record
    0x1837, // Big Core
    0x1913, // B.E.S. Crystal Core
    0x1962, // B.E.S. Tetran
    0x19BF, // B.E.S. Covered Core
    0x1DFE, // B.E.S. Big Core MK-2
};

static const s16 sAgentCids[] = {
    0x173F, // The Agent of Judgment - Saturn
    0x1740, // The Agent of Wisdom - Mercury
    0x1741, // The Agent of Creation - Venus
    0x1742, // The Agent of Force - Mars
    0x2448, // The Agent of Mystery - Earth
    0x2449, // The Agent of Miracles - Jupiter
};

static const s16 sFortuneLadyCids[] = {
    0x206D, // Fortune Lady Light
    0x206E, // Fortune Lady Fire
    0x20FC, // Fortune Lady Wind
    0x20FD, // Fortune Lady Water
    0x20FE, // Fortune Lady Dark
    0x20FF, // Fortune Lady Earth
};

static const s16 sSaberOtherCids[] = {
    0x0D66, // Speed Spell - Saber Slash
    0x19C9, // Saber Beetle
    0x1A8C, // Sabersaurus
    0x209C, // Saber Slash
    0x21EC, // Saber Hole
    0x2348, // No record
};

static const s16 sGemOtherCids[] = {
    0x1BE5, // Gem Flash Energy
    0x1CDB, // Crystal Counter
    0x22C1, // Gem-Armadillo
    0x22C2, // Gem-Merchant
    0x22D9, // Gem-Enhancement
    0x24E1, // Gem-Turtle
};

static const s16 data_0209c640[] = {
    0x0E24, // No record
    0x0E25, // No record
    0x0E26, // No record
    0x0E27, // No record
    0x0E28, // No record
    0x0E29, // No record
};

static const s16 sRedEyesCids[] = {
    0x0FF8, // Red-Eyes B. Dragon
    0x128C, // Red-Eyes Black Metal Dragon
    0x1894, // Red-Eyes Darkness Dragon
    0x1D85, // Red-Eyes Darkness Metal Dragon
    0x1EAE, // Red-Eyes Zombie Dragon
    0x1F2E, // Red-Eyes Wyvern
    0x22BC, // Malefic Red-Eyes B. Dragon
};

static const s16 sCrystalBeastCids[] = {
    0x1B9F, // Crystal Beast Amethyst Cat
    0x1BA0, // Crystal Beast Amber Mammoth
    0x1BA2, // Crystal Beast Ruby Carbuncle
    0x1BA3, // Crystal Beast Emerald Tortoise
    0x1BA4, // Crystal Beast Topaz Tiger
    0x1BA5, // Crystal Beast Cobalt Eagle
    0x1BA6, // Crystal Beast Sapphire Pegasus
};

static const s16 data_0209c68e[] = {
    0x0E4C, // No record
    0x0E51, // No record
    0x0E56, // No record
    0x2430, // Meklord Emperor Wisel
    0x2431, // Meklord Emperor Granel
    0x2432, // Meklord Emperor Skiel
    0x2551, // No record
};

static const s16 sClearCids[] = {
    0x0EBE, // No record
    0x0EBF, // No record
    0x0EC0, // No record
    0x0EC1, // No record
    0x0EC4, // No record
    0x215A, // Clear Vice Dragon
    0x215B, // Clear World
};

static const s16 sGadgetCids[] = {
    0x13E4, // Gadget Soldier
    0x1807, // Green Gadget
    0x180B, // Red Gadget
    0x180C, // Yellow Gadget
    0x1EC9, // Gadget Hauler
    0x1ECA, // Gadget Driver
    0x1FE9, // Gadget Arms
};

static const s16 sShienCids[] = {
    0x19C3, // No record
    0x1B39, // Great Shogun Shien
    0x1B3A, // Shien's Footsoldier
    0x1C81, // Enishi, Shien's Chancellor
    0x2465, // Shien's Squire
    0x24EB, // No record
    0x251C, // No record
};

static const s16 sVenomCids[] = {
    0x1BFC, // Venom Swamp
    0x1C0C, // Venom Snake
    0x1C0D, // Venom Boa
    0x1C0E, // Venom Serpent
    0x1C15, // Venom Shot
    0x1C1A, // Venom Cobra
    0x1C3B, // Venom Burn
};

static const s16 sMeklordEmperorCids[] = {
    0x0E4C, // No record
    0x0E51, // No record
    0x0E56, // No record
    0x2430, // Meklord Emperor Wisel
    0x2431, // Meklord Emperor Granel
    0x2432, // Meklord Emperor Skiel
    0x2531, // No record
};

static const s16 sPhantomBeastCids[] = {
    0x1291, // Gazelle the King of Mythical Beasts
    0x1294, // Chimera the Flying Mythical Beast
    0x1B2A, // Phantom Beast Cross-Wing
    0x1B2B, // Phantom Beast Wild-Horn
    0x1B2C, // Phantom Beast Thunder-Pegasus
    0x1B2D, // Phantom Beast Rock-Lizard
    0x232E, // Horn of the Phantom Beast
};

static const s16 sResonatorCids[] = {
    0x1E1C, // Dark Resonator
    0x2252, // Flare Resonator
    0x2382, // Creation Resonator
    0x2451, // Barrier Resonator
    0x2483, // Resonator Engine
    0x2505, // No record
    0x2506, // No record
    0x252E, // No record
};

static const s16 sBatterymanCids[] = {
    0x18C3, // Batteryman AA
    0x191C, // Batteryman C
    0x1A2F, // Batteryman D
    0x1DB3, // Batteryman Charger
    0x1DB4, // Batteryman Industrial Strength
    0x1DB5, // Batteryman Micro-Cell
    0x226A, // Batteryman AAA
    0x226B, // Batteryman Fuel Cell
};

static const s16 sNeoSpacianCids[] = {
    CID_NEO_SPACIAN_AQUA_DOLPHIN,   // Neo-Spacian Aqua Dolphin
    0x1A71,                         // Neo-Spacian Air Hummingbird
    0x1A72,                         // Neo-Spacian Grand Mole
    CID_NEO_SPACIAN_GLOW_MOSS,      // Neo-Spacian Glow Moss
    0x1A74,                         // Neo-Spacian Dark Panther
    0x1A75,                         // Neo-Spacian Flare Scarab
    CID_NEO_SPACIAN_MARINE_DOLPHIN, // Neo-Spacian Marine Dolphin
    CID_NEO_SPACIAN_TWINKLE_MOSS,   // Neo-Spacian Twinkle Moss
};

static const s16 sSixSamuraiReplacementCids[] = {
    0x1B33, // The Six Samurai - Yariza
    0x1B34, // The Six Samurai - Zanji
    0x1B35, // The Six Samurai - Nisashi
    0x1B36, // The Six Samurai - Yaichi
    0x1B37, // The Six Samurai - Kamon
    0x1B38, // The Six Samurai - Irou
    0x1B39, // Great Shogun Shien
    0x2474, // Legendary Six Samurai - Shi En
};

static const s16 sEvilHeroCids[] = {
    0x1C59, // Evil Hero Inferno Wing
    0x1C5A, // Evil Hero Malicious Edge
    0x1C5B, // Evil Hero Infernal Gainer
    0x1C5C, // Evil Hero Lightning Golem
    0x1C5D, // Evil Hero Dark Gaia
    0x1CD0, // Evil Hero Infernal Prodigy
    0x1CD2, // Evil Hero Wild Cyclone
    0x1CD3, // Evil Hero Infernal Sniper
    0x1CD4, // Evil Hero Malicious Fiend
};

static const s16 sNinjaCids[] = {
    0x117B, // Armed Ninja
    0x16B8, // Crimson Ninja
    0x16B9, // Strike Ninja
    0x1754, // Lady Ninja Yae
    0x17DF, // Ninja Grandmaster Sasuke
    0x18BE, // White Ninja
    0x1BCB, // Goe Goe the Gallant Ninja
    0x238B, // Karakuri Ninja mdl 339 "Sazank"
    0x2467, // Karakuri Ninja mdl 919 "Kuick"
};

static const s16 sMachinaCids[] = {
    0x189E, // Machina Soldier
    0x189F, // Machina Defender
    0x18A0, // Machina Sniper
    0x18A4, // Machina Force
    0x21F4, // Machina Fortress
    0x21F5, // Machina Gearframe
    0x21F6, // Machina Peacekeeper
    0x21F8, // Machina Armored Unit
    0x24DA, // Machina Cannon
};

static const s16 sDarkScorpionCids[] = {
    0x143F, // No record
    0x1440, // No record
    0x1531, // Dark Scorpion Burglars
    0x161E, // Cliff the Trap Remover
    0x1656, // Dark Scorpion - Chick the Yellow
    0x1685, // Dark Scorpion - Gorg the Strong
    0x1686, // Dark Scorpion - Meanae the Thorn
    0x169E, // Mustering of the Dark Scorpions
    0x16A3, // Dark Scorpion Combination
};

static const s16 sEarthboundCids[] = {
    0x1FEB, // Earthbound Immortal Aslla piscu
    0x1FEC, // Earthbound Immortal Ccapac Apu
    0x2073, // Earthbound Immortal Cusillu
    0x2074, // Earthbound Immortal Chacu Challhua
    0x210B, // Earthbound Immortal Ccarayhua
    0x210C, // Earthbound Immortal Uru
    0x210D, // Earthbound Immortal Wiraqocha Rasca
    0x213A, // Roar of the Earthbound
    0x2198, // Earthbound Revival
};

static const s16 sRGenexCids[] = {
    0x2036, // R-Genex Turbo
    0x2037, // R-Genex Overseer
    0x2038, // R-Genex Crusher
    0x2039, // R-Genex Magma
    0x2045, // Locomotion R-Genex
    0x20D2, // R-Genex Accelerator
    0x20D3, // R-Genex Oracle
    0x20D4, // R-Genex Ultimum
    0x20E0, // Vindikite R-Genex
};

static const s16 sNeosOtherCids[] = {
    0x1A77,                        // Neo Space
    0x1B51,                        // Neos Force
    0x1BFB,                        // Reverse of Neos
    CID_ELEMENTAL_HERO_NEOS_ALIUS, // Elemental Hero Neos Alius
    0x1C29,                        // Neo Space Pathfinder
    0x1D17,                        // Instant Neo Space
    0x1D81,                        // Wrath of Neos
    0x1E7D,                        // Neos Wiseman
    0x1E7E,                        // Elemental Hero Divine Neos
    0x2159,                        // Darkness Neosphere
};

static const s16 sMaleficCids[] = {
    0x22A0, // Malefic Blue-Eyes White Dragon
    0x22A1, // Malefic Stardust Dragon
    0x22A3, // Malefic Paradox Dragon
    0x22BC, // Malefic Red-Eyes B. Dragon
    0x2351, // Malefic Cyber End Dragon
    0x2352, // Malefic Truth Dragon
    0x2353, // Malefic Parallel Gear
    0x2354, // Malefic Rainbow Dragon
    0x2410, // Malefic World
    0x2411, // Malefic Claw Stream
};

static const s16 sFrogCids[] = {
    0x0ECA,        // No record
    CID_DES_FROG,  // Des Frog
    0x191A,        // Poison Draw Frog
    0x19CB,        // Treeborn Frog
    0x19CC,        // Beelze Frog
    0x19D6,        // D.3.S. Frog
    0x1DB2,        // Unifrog
    CID_DUPE_FROG, // Dupe Frog
    0x1F07,        // Flip Flop Frog
    0x1FD1,        // Submarine Frog
    0x2115,        // Swap Frog
};

static const s16 sMistValleyCids[] = {
    0x1D6A, // Mist Valley Thunderbird
    0x1D6B, // Mist Valley Shaman
    0x1D6C, // Mist Valley Soldier
    0x1E87, // Mist Valley Watcher
    0x1E89, // Mist Valley Windmaster
    0x1F14, // Mist Valley Baby Roc
    0x1F15, // Mist Valley Executor
    0x1FAD, // Mist Valley Falcon
    0x1FAE, // Mist Valley Apex Avian
    0x1FB9, // Mist Valley Thunder Lord
    0x2486, // Divine Wind of Mist Valley
};

static const s16 sMorphtronicSpellTrapCids[] = {
    0x1EE2, // Morphtronic Accelerator
    0x1EE3, // Morphtronic Cord
    0x1EE4, // Morphtronic Engine
    0x1EF7, // Morphtronic Monitron
    0x1F6C, // Morphtronic Rusty Engine
    0x1F6D, // Morphtronic Map
    0x1F83, // Morphtronic Forcefield
    0x1F84, // Morphtronic Mix-up
    0x200E, // Morphtronic Repair Unit
    0x2020, // Morphtronic Bind
    0x2292, // Morphtronics, Scramble!
};

static const s16 sGemKnightCids[] = {
    0x22BD, // Gem-Knight Garnet
    0x22BE, // Gem-Knight Sapphire
    0x22BF, // Gem-Knight Tourmaline
    0x22C0, // Gem-Knight Alexandrite
    0x22CF, // Gem-Knight Ruby
    0x22D0, // Gem-Knight Aquamarine
    0x22D1, // Gem-Knight Topaz
    0x22D6, // Gem-Knight Fusion
    0x23FC, // Gem-Knight Emerald
    0x249C, // Gem-Knight Crystal
    0x24AE, // Gem-Knight Citrine
    0x24AF, // Gem-Knight Prism Aura
};

static const s16 sVolcanicCids[] = {
    0x0EBC, // No record
    0x1BAA, // Volcanic Shell
    0x1BAB, // Volcanic Scattershot
    0x1BAD, // Volcanic Doomfire
    0x1BBE, // No record
    0x1BBF, // Volcanic Slicer
    0x1BC0, // Volcanic Hammerer
    0x1BDB, // Volcanic Recharge
    0x1C17, // No record
    0x1C4B, // Volcanic Rocket
    0x1CF7, // Volcanic Counter
    0x1D9A, // Volcanic Queen
};

static const s16 sReptilianneCids[] = {
    0x0F7A, // Reptilianne Token
    0x2107, // Reptilianne Gorgon
    0x2108, // Reptilianne Medusa
    0x2109, // Reptilianne Scylla
    0x210A, // Reptilianne Viper
    0x211D, // Reptilianne Hydra
    0x2125, // Reptilianne Spawn
    0x2199, // Reptilianne Poison
    0x21B2, // Reptilianne Servant
    0x21B3, // Reptilianne Gardna
    0x21B4, // Reptilianne Naga
    0x21B5, // Reptilianne Vaskii
    0x21D2, // Reptilianne Rage
};

static const s16 sJunkCids[] = {
    0x1E07,             // Junk Synchron
    0x1E10,             // Junk Warrior
    0x1E3D,             // Junk Barrage
    0x200C,             // Junk Box
    0x2185,             // Junk Archer
    CID_JUNK_COLLECTOR, // Junk Collector
    0x221F,             // Junk Blader
    0x229C,             // Junk Destroyer
    0x2335,             // Junk Forward
    0x2355,             // Junk Gardna
    0x23FF,             // Junk Defender
    0x2500,             // No record
    0x2524,             // No record
};

static const s16 sGustoCids[] = {
    0x23CC, // Gusto Gulldo
    0x23CD, // Gusto Egul
    0x23CE, // Gusto Thunbolt
    0x23CF, // Wynnda, Priestess of Gusto
    0x23D0, // Caam, Serenity of Gusto
    0x23D1, // Windaar, Sage of Gusto
    0x23DC, // Daigusto Gulldos
    0x23DD, // Daigusto Eguls
    0x23DF, // Contact with Gusto
    0x23E2, // Blessings for Gusto
    0x24A6, // Gusto Skwirl
    0x24A7, // Reeze, Whirlwind of Gusto
    0x24B3, // Daigusto Sphreeze
};

static const s16 sSteelswarmCids[] = {
    0x23D2, // Steelswarm Cell
    0x23D3, // Steelswarm Scout
    0x23D4, // Steelswarm Gatekeeper
    0x23D5, // Steelswarm Caller
    0x23D6, // Steelswarm Mantis
    0x23D7, // Steelswarm Moth
    0x23D8, // Steelswarm Girastag
    0x23D9, // Steelswarm Caucastag
    0x24A8, // Steelswarm Genesoid
    0x24A9, // Steelswarm Sentinel
    0x24AA, // Steelswarm Needle
    0x24AB, // Steelswarm Longhorn
    0x24AC, // Steelswarm Hercules
};

static const s16 sElementalHeroNeosCids[] = {
    CID_ELEMENTAL_HERO_NEOS, // Elemental Hero Neos
    0x1A6D,                  // Elemental Hero Dark Neos
    0x1A6E,                  // Elemental Hero Aqua Neos
    0x1A6F,                  // Elemental Hero Flare Neos
    0x1B4C,                  // Elemental Hero Glow Neos
    0x1B4D,                  // Elemental Hero Air Neos
    0x1B4E,                  // Elemental Hero Grand Neos
    0x1C07,                  // Elemental Hero Marine Neos
    0x1C09,                  // Elemental Hero Magma Neos
    0x1C6B,                  // Elemental Hero Chaos Neos
    0x1D12,                  // Elemental Hero Storm Neos
    0x1D13,                  // Rainbow Neos
    0x22A2,                  // Elemental Hero Neos Knight
};

static const s16 sLavalCids[] = {
    0x0F7F, // Laval Token
    0x22C3, // Laval Miller
    0x22C5, // Laval Warrior
    0x22C7, // Laval Forest Sprite
    0x22C9, // Laval Burner
    0x22CA, // Laval Judgment Lord
    0x22D2, // Lavalval Dragon
    0x22D3, // Laval the Greater
    0x23FE, // Laval Twin Slayer
    0x249D, // Tender of the Laval Volcano
    0x249E, // Laval Cannoneer
    0x24B0, // Laval Stannon
    0x24E2, // Laval Lancelord
};

static const s16 sHarpieCids[] = {
    0x0DCA,           // Speed Spell - Harpie's Feather Duster
    CID_HARPIE_LADY,  // Harpie Lady
    0x0FE5,           // Harpie Lady Sisters
    0x1128,           // Harpie's Pet Dragon
    0x1246,           // Harpie's Feather Duster
    0x1477,           // Cyber Harpie Lady
    0x181F,           // Harpie Girl
    0x182A,           // Harpie Lady 1
    0x182B,           // Harpie Lady 2
    0x182C,           // Harpie Lady 3
    0x183F,           // Harpies' Hunting Ground
    0x1A1E,           // Harpie's Pet Baby Dragon
    CID_HARPIE_QUEEN, // Harpie Queen
};

static const s16 sCloudianCids[] = {
    0x0F5D, // Cloudian Token
    0x1C60, // Cloudian - Eye of the Typhoon
    0x1C61, // Cloudian - Ghost Fog
    0x1C62, // Cloudian - Nimbusman
    0x1C63, // Cloudian - Sheep Cloud
    0x1C64, // Cloudian - Poison Cloud
    0x1C6D, // Cloudian - Smoke Ball
    0x1C6E, // Cloudian - Acid Cloud
    0x1C6F, // Cloudian - Cirrostratus
    0x1C70, // Cloudian - Altus
    0x1C71, // Cloudian - Turbulence
    0x1C89, // Cloudian Squall
    0x1DBD, // Cloudian - Storm Dragon
};

static const s16 sArcanaForceCids[] = {
    0x0E8C, // No record
    0x0E8F, // No record
    0x1CB0, // Arcana Force EX - The Light Ruler
    0x1D9D, // Arcana Force 0 - The Fool
    0x1D9E, // Arcana Force I - The Magician
    0x1D9F, // Arcana Force III - The Empress
    0x1DA0, // Arcana Force IV - The Emperor
    0x1DA1, // Arcana Force VI - The Lovers
    0x1DA2, // Arcana Force VII - The Chariot
    0x1DA3, // Arcana Force XIV - Temperance
    0x1DA4, // Arcana Force XVIII - The Moon
    0x1DA5, // Arcana Force XXI - The World
    0x1DA6, // Arcana Force EX - The Dark Ruler
};

static const s16 sGishkiCids[] = {
    0x23C6, // Gishki Abyss
    0x23C7, // Gishki Vanity
    0x23C8, // Gishki Marker
    0x23C9, // Gishki Chain
    0x23CA, // Gishki Erial
    0x23CB, // Gishki Shadow
    0x23DA, // Evigishki Mind Augus
    0x23DB, // Evigishki Soul Ogre
    0x23DE, // Gishki Ceremonial Mirror
    0x24A4, // Gishki Eater
    0x24A5, // Gishki Noelia
    0x24AD, // Evigishki Tetrogre
    0x24B6, // Forbidden Arts of the Gishki
    0x24E3, // Gishki Beast
};

static const s16 sToonCids[] = {
    0x0ECD, // No record
    0x1123, // Toon Alligator
    0x127D, // Manga Ryu-Ran
    0x127E, // Toon Mermaid
    0x127F, // Toon Summoned Skull
    0x12A5, // Blue-Eyes Toon Dragon
    0x12BE, // Toon World
    0x154A, // Toon Dark Magician Girl
    0x1561, // Toon Defense
    0x1562, // Toon Table of Contents
    0x1563, // Toon Masked Sorcerer
    0x1564, // Toon Gemini Elf
    0x1565, // Toon Cannon Soldier
    0x1566, // Toon Goblin Attack Force
};

static const s16 sLightswornCids[] = {
    0x1DA7,                    // Jain, Lightsworn Paladin
    0x1DA8,                    // Lyla, Lightsworn Sorceress
    0x1DA9,                    // Garoth, Lightsworn Warrior
    0x1DAA,                    // Lumina, Lightsworn Summoner
    0x1DAB,                    // Ryko, Lightsworn Hunter
    CID_WULF_LIGHTSWORN_BEAST, // Wulf, Lightsworn Beast
    0x1DAD,                    // Celestia, Lightsworn Angel
    0x1DAE,                    // Gragonith, Lightsworn Dragon
    0x1E2B,                    // Jenis, Lightsworn Mender
    0x1E45,                    // Lightsworn Sabre
    0x1E54,                    // Lightsworn Barrier
    0x1E74,                    // Aurkus, Lightsworn Druid
    0x1E75,                    // Ehren, Lightsworn Monk
    0x2193,                    // Shire, Lightsworn Spirit
    0x2194,                    // Rinyan, Lightsworn Rogue
};

static const s16 sSynchronCids[] = {
    0x0D6B, // Speed Spell - Deceased Synchron
    0x1E07, // Junk Synchron
    0x1E14, // Nitro Synchron
    0x1E4E, // Synchro Deflector
    0x1EA1, // Road Synchron
    0x1EBE, // Turbo Synchron
    0x1F46, // Hyper Synchron
    0x20F7, // Quickdraw Synchron
    0x21A7, // Drill Synchron
    0x224C, // Changer Synchron
    0x229E, // Synchron Explorer
    0x239E, // Formula Synchron
    0x23EE, // Fleur Synchron
    0x2414, // Bri Synchron
    0x2501, // No record
};

static const s16 sGravekeepersCids[] = {
    0x131D, // Gravekeeper's Servant
    0x1585, // Gravekeeper's Spy
    0x1586, // Gravekeeper's Curse
    0x1587, // Gravekeeper's Guard
    0x1588, // Gravekeeper's Spear Soldier
    0x1589, // Gravekeeper's Vassal
    0x158A, // Gravekeeper's Watcher
    0x158B, // Gravekeeper's Chief
    0x158C, // Gravekeeper's Cannonholder
    0x158D, // Gravekeeper's Assailant
    0x1BC2, // Gravekeeper's Commandant
    0x21BE, // Gravekeeper's Visionary
    0x21BF, // Gravekeeper's Descendant
    0x21DB, // Gravekeeper's Stele
    0x2239, // Gravekeeper's Priestess
    0x2442, // No record
};

static const s16 sMorphtronicMonsterCids[] = {
    0x1EC2, // Morphtronic Celfon
    0x1EC3, // Morphtronic Magnen
    0x1EC4, // Morphtronic Datatron
    0x1EC5, // Morphtronic Boomboxen
    0x1EC6, // Morphtronic Cameran
    0x1EC7, // Morphtronic Radion
    0x1EC8, // Morphtronic Clocken
    0x1F4F, // Morphtronic Boarden
    0x1F50, // Morphtronic Slingen
    0x1FE6, // Morphtronic Remoten
    0x1FE7, // Morphtronic Videon
    0x1FE8, // Morphtronic Scopen
    0x206A, // Morphtronic Magnen Bar
    0x2259, // Morphtronic Vacuumen
    0x2509, // No record
    0x250A, // No record
};

static const s16 sDestinyHeroCids[] = {
    0x1A02, // Destiny Hero - Doom Lord
    0x1A03, // Destiny Hero - Captain Tenacious
    0x1A04, // Destiny Hero - Diamond Dude
    0x1A05, // Destiny Hero - Dreadmaster
    0x1A60, // Destiny Hero - Blade Master
    0x1A61, // Destiny Hero - Dasher
    0x1A62, // Destiny Hero - Double Dude
    0x1A63, // Destiny Hero - Defender
    0x1A64, // Destiny Hero - Fear Monger
    0x1A65, // Destiny Hero - Dogma
    0x1B25, // Destiny Hero - Malicious
    0x1BB7, // Destiny Hero - Disk Commander
    0x1BB8, // Destiny Hero - Plasma
    0x1CF8, // Destiny Hero - Dunker
    0x1CF9, // Destiny Hero - Departed
    0x1D99, // Destiny Hero - Dread Servant
};

static const s16 sOjamaCids[] = {
    0x0EB0, // No record
    0x0F4B, // Ojama Token
    0x0F4C, // Ojama Token
    0x0F4D, // Ojama Token
    0x166A, // Ojama Trio
    0x1681, // Ojama Green
    0x16B3, // Ojama Yellow
    0x16B4, // Ojama Black
    0x16CF, // Ojama Delta Hurricane!!
    0x17EE, // Ojama King
    0x1945, // Ojamuscle
    0x1946, // Ojamagic
    0x1C0B, // Ojama Knight
    0x2048, // Ojama Red
    0x2049, // Ojama Blue
    0x204A, // Ojama Country
};

static const s16 sDarkWorldCids[] = {
    0x0EC9, // No record
    0x1961, // Zure, Knight of Dark World
    0x1965, // Beiige, Vanguard of Dark World
    0x1966, // Broww, Huntsman of Dark World
    0x1967, // Brron, Mad King of Dark World
    0x1968, // Sillva, Warlord of Dark World
    0x1969, // Goldd, Wu-Lord of Dark World
    0x196A, // Scarr, Scout of Dark World
    0x1970, // Dark World Lightning
    0x1973, // Gateway to Dark World
    0x1B3D, // Reign-Beaux, Overlord of Dark World
    0x1B3E, // Kahkki, Guerilla of Dark World
    0x1B3F, // Gren, Tactician of Dark World
    0x1B5A, // Dark World Dealings
    0x1C18, // Renge, Gatekeeper of Dark World
    0x1D25, // Dark World Grimoire
};

static const s16 sAlienCids[] = {
    0x1A90, // Alien Grey
    0x1A91, // Alien Mars
    0x1A92, // Alien Skull
    0x1A93, // Alien Hunter
    0x1A94, // Alien Warrior
    0x1A95, // Alien Mother
    0x1AF1, // Alien Infiltrator
    0x1B4B, // Alien Psychic
    0x1C16, // Alien Shocktrooper
    0x1C83, // Alien Telepath
    0x1C84, // Alien Hypno
    0x1F61, // Alien Overlord
    0x1F62, // Alien Ammonite
    0x1FCE, // Alien Kid
    0x1FF9, // Alien Dog
    0x21EE, // Alien Brain
};

static const s16 sAncientGearCids[] = {
    0x18AB, // Ancient Gear Golem
    0x18AC, // Ancient Gear Beast
    0x18AD, // Ancient Gear Soldier
    0x19AA, // Ancient Gear
    0x19AD, // Ancient Gear Factory
    0x19AE, // Ancient Gear Drill
    0x19B2, // Ancient Gear Castle
    0x19BB, // Ancient Gear Cannon
    0x1AB9, // Ancient Gear Engineer
    0x1ABA, // Ancient Gear Tank
    0x1ABB, // Ancient Gear Explosive
    0x1ABC, // Ancient Gear Fist
    0x1B14, // Ancient Gear Gadjiltron Dragon
    0x1B15, // Ancient Gear Gadjiltron Chimera
    0x1B17, // Ancient Gear Workshop
    0x1C7E, // Ancient Gear Knight
    0x1DC0, // Ultimate Ancient Gear Golem
};

static const s16 sFlamvellCids[] = {
    0x1D6D, // Flamvell Dragnov
    0x1D6E, // Flamvell Magician
    0x1D6F, // Flamvell Guard
    0x1D7E, // Flamvell Uruquizas
    0x1E8A, // Flamvell Poun
    0x1E8B, // Flamvell Archer
    0x1E8C, // Flamvell Fiend
    0x1F16, // Flamvell Grunika
    0x1F17, // Flamvell Baby
    0x2088, // Flamvell Firedog
    0x20B0, // Flamvell Counter
    0x214F, // Flamvell Commando
    0x21FF, // Neo Flamvell Origin
    0x2200, // Neo Flamvell Hedgehog
    0x2201, // Neo Flamvell Shaman
    0x2202, // Neo Flamvell Garuda
    0x2203, // Neo Flamvell Sabre
    0x2218, // Ancient Flamvell Deity
};

static const s16 sSixSamuraiMonsterCids[] = {
    0x1B33, // The Six Samurai - Yariza
    0x1B34, // The Six Samurai - Zanji
    0x1B35, // The Six Samurai - Nisashi
    0x1B36, // The Six Samurai - Yaichi
    0x1B37, // The Six Samurai - Kamon
    0x1B38, // The Six Samurai - Irou
    0x1BE9, // Grandmaster of the Six Samurai
    0x1C6C, // Chamberlain of the Six Samurai
    0x1C82, // Spirit of the Six Samurai
    0x1EAD, // Hand of the Six Samurai
    0x245F, // Legendary Six Samurai - Kizan
    0x2460, // Legendary Six Samurai - Enishi
    0x2461, // Legendary Six Samurai - Kageki
    0x2462, // Legendary Six Samurai - Shinai
    0x2463, // Legendary Six Samurai - Mizuho
    0x2464, // Kagemusha of the Six Samurai
    0x2474, // Legendary Six Samurai - Shi En
    0x251B, // No record
};

static const s16 sAmazonessCids[] = {
    0x143E, // No record
    0x144B, // Amazoness Archer
    0x14A4, // Amazoness Swords Woman
    0x14A6, // Amazoness Archers
    0x14AB, // Amazoness Chain Master
    0x14AF, // Amazoness Fighter
    0x14B0, // Amazoness Spellcaster
    0x160D, // Amazoness Paladin
    0x160E, // Amazoness Blowpiper
    0x160F, // Amazoness Tiger
    0x2301, // Amazoness Sage
    0x2302, // Amazoness Trainee
    0x2303, // Amazoness Queen
    0x2318, // Amazoness Village
    0x2319, // Amazoness Fighting Spirit
    0x232B, // Amazoness Willpower
    0x23F3, // No record
    0x23F9, // No record
    0x23FA, // No record
};

static const s16 sVylonCids[] = {
    0x22CB, // Vylon Cube
    0x22CC, // Vylon Vanguard
    0x22CD, // Vylon Charger
    0x22CE, // Vylon Soldier
    0x22D4, // Vylon Sigma
    0x22D5, // Vylon Epsilon
    0x22D8, // Vylon Material
    0x23E4, // Vylon Delta
    0x23FD, // Vylon Ohm
    0x2487, // Vylon Matter
    0x249F, // Vylon Sphere
    0x24A0, // Vylon Tetrah
    0x24A1, // Vylon Stella
    0x24A2, // Vylon Prism
    0x24A3, // Vylon Hapt
    0x24B1, // Vylon Alpha
    0x24B2, // Vylon Omega
    0x24B4, // Vylon Component
    0x24B5, // Vylon Element
};

static const s16 sJurracCids[] = {
    0x0F77, // Jurrac Token
    0x1FA0, // Jurrac Protops
    0x1FA1, // Jurrac Velo
    0x1FA2, // Jurrac Monoloph
    0x1FA3, // Jurrac Tyrannus
    0x1FB6, // Jurrac Giganoto
    0x202E, // Jurrac Ptera
    0x202F, // Jurrac Iguanon
    0x2030, // Jurrac Brachis
    0x2031, // Jurrac Spinos
    0x2043, // Jurrac Velphito
    0x20CC, // Jurrac Titano
    0x20CD, // Jurrac Guaiba
    0x20CE, // Jurrac Stauriko
    0x2173, // Jurrac Dino
    0x2174, // Jurrac Gallim
    0x2175, // Jurrac Aeolo
    0x2176, // Jurrac Herra
    0x2181, // Jurrac Meteor
};

static const s16 sInfernityCids[] = {
    0x0E63, // No record
    0x0E64, // No record
    0x2050, // Infernity Archfiend
    0x2051, // Infernity Dwarf
    0x2052, // Infernity Guardian
    0x2053, // Infernity Destroyer
    0x206F, // Infernity Beast
    0x20FB, // Infernity Necromancer
    0x213C, // Infernity Force
    0x2254, // Infernity Mirage
    0x2255, // Infernity Randomizer
    0x2256, // Infernity Beetle
    0x2257, // Infernity Avenger
    0x2271, // Infernity Doom Dragon
    0x2277, // Infernity Launcher
    0x228B, // Infernity Reflector
    0x228C, // Infernity Break
    0x228E, // Infernity Inferno
    0x234C, // No record
};

static const s16 data_0209cb48[] = {
    0x0E66, // No record
    0x0E67, // No record
    0x0E68, // No record
    0x0E69, // No record
    0x0E6A, // No record
    0x0E6B, // No record
    0x0E6C, // No record
    0x250F, // No record
    0x2510, // No record
    0x2511, // No record
    0x2512, // No record
    0x2513, // No record
    0x2514, // No record
    0x2526, // No record
    0x2527, // No record
    0x2528, // No record
    0x2529, // No record
    0x252A, // No record
    0x2552, // No record
};

static const s16 sXSaberCids[] = {
    0x1D70, // X-Saber Axel
    0x1D71, // X-Saber Airbellum
    0x1D72, // X-Saber Uruz
    0x1D7F, // X-Saber Urbellum
    0x1E8D, // X-Saber Anu Piranha
    0x1E8E, // X-Saber Galahad
    0x1E8F, // X-Saber Palomuro
    0x1E90, // X-Saber Pashuul
    0x1E9B, // X-Saber Wayne
    0x2086, // XX-Saber Faultroll
    0x2087, // XX-Saber Ragigura
    0x208E, // XX-Saber Gottoms
    0x2149, // XX-Saber Gardestrike
    0x214A, // XX-Saber Fulhelmknight
    0x21BD, // XX-Saber Garsem
    0x21CF, // XX-Saber Hyunlei
    0x2231, // XX-Saber Emmersblade
    0x2346, // No record
    0x2347, // No record
    0x24E4, // X-Saber Souza
};

static const s16 sAllyOfJusticeCids[] = {
    0x1D74, // Ally of Justice Clausolas
    0x1D75, // Ally of Justice Garadholg
    0x1D76, // Ally of Justice Rudra
    0x1D80, // Ally of Justice Catastor
    0x1E92, // Ally of Justice Thousand Arms
    0x1E93, // Ally of Justice Unknown Crusher
    0x1E9C, // Ally of Justice Light Gazer
    0x1EA0, // Ally of Justice Cyclone Creator
    0x1F19, // Ally of Justice Nullfier
    0x1F1A, // Ally of Justice Searcher
    0x1F1B, // Ally of Justice Enemy Catcher
    0x1F1C, // Ally of Justice Thunder Armor
    0x1F1D, // Ally of Justice Cosmic Gateway
    0x1F25, // Ally of Justice Field Marshal
    0x1FAF, // Ally of Justice Reverse Break
    0x1FB0, // Ally of Justice Unlimiter
    0x20D7, // Ally of Justice Omni-Weapon
    0x20D8, // Ally of Justice Quarantine
    0x20D9, // Ally of Justice Cycle Reader
    0x20E1, // Ally of Justice Decisive Armor
    0x226D, // Ally of Justice Core Destroyer
};

static const s16 sDragunityCids[] = {
    0x20C4, // Dragunity Dux
    0x20C5, // Dragunity Legionnaire
    0x20C6, // Dragunity Tribus
    0x20C7, // Dragunity Darkspear
    0x20C8, // Dragunity Phalanx
    0x20DE, // Dragunity Knight - Gae Bulg
    0x20EB, // Dragunity Knight - Gae Dearg
    0x2164, // Dragunity Knight - Vajrayana
    0x216F, // Dragunity Militum
    0x2170, // Dragunity Primus Pilus
    0x2171, // Dragunity Brandistock
    0x2172, // Dragunity Javelin
    0x2180, // Dragunity Knight - Trident
    0x220C, // Dragunity Corsesca
    0x220D, // Dragunity Partisan
    0x220E, // Dragunity Pilum
    0x220F, // Dragunity Angusticlavii
    0x221B, // Dragunity Knight - Barcha
    0x2356, // Dragunity Arma Leyvaten
    0x2357, // Dragunity Arma Mystletainn
    0x2358, // Dragunity Aklys
};

static const s16 sWattCids[] = {
    0x0FD3, // Wattkid
    0x2261, // Wattgiraffe
    0x2262, // Wattfox
    0x2263, // Wattwoodpecker
    0x227D, // Wattcube
    0x22FB, // Wattbetta
    0x22FC, // Wattlemur
    0x22FD, // Wattpheasant
    0x230F, // Wattchimera
    0x2315, // Wattcine
    0x232A, // Wattcannon
    0x238F, // Wattkiwi
    0x2390, // Watthopper
    0x2391, // Wattdragonfly
    0x2392, // Wattsquirrel
    0x23A7, // Wattcastle
    0x23A8, // Wattjustment
    0x23BF, // Wattkeeper
    0x246A, // Wattberyx
    0x246B, // Wattmole
    0x2477, // Watthydra
    0x2481, // Wattkey
};

static const s16 sKarakuriCids[] = {
    0x1140, // No record
    0x2388, // Karakuri Soldier mdl 236 "Nisamu"
    0x2389, // Karakuri Merchant mdl 177 "Inashichi"
    0x238A, // Karakuri Strategist mdl 248 "Nishipachi"
    0x238B, // Karakuri Ninja mdl 339 "Sazank"
    0x238C, // Karakuri Bushi mdl 6318 "Muzanichiha"
    0x23A0, // Karakuri Shogun mdl 00 "Burei"
    0x23A3, // Karakuri Showdown Castle
    0x23A5, // Karakuri Anatomy
    0x23BC, // Karakuri Trick House
    0x23BD, // Karakuri Klock
    0x2445, // No record
    0x2466, // Karakuri Watchdog mdl 313 "Saizan"
    0x2467, // Karakuri Ninja mdl 919 "Kuick"
    0x2475, // Karakuri Steel Shogun mdl 00X "Bureido"
    0x247F, // Karakuri Cash Cache
    0x2480, // Karakuri Gold Dust
    0x24EC, // No record
    0x251D, // No record
    0x251E, // No record
    0x2539, // No record
    0x2549, // No record
};

static const s16 sGuardianCids[] = {
    0x0FFE, // Metal Guardian
    0x111C, // Gate Guardian
    0x11A7, // No record
    0x1266, // No record
    0x1452, // No record
    0x152E, // Guardian Sphinx
    0x164A, // No record
    0x164B, // No record
    0x164C, // No record
    0x164D, // No record
    0x164E, // No record
    0x164F, // No record
    0x170B, // Guardian Angel Joan
    0x18B0, // Lost Guardian
    0x18BA, // Guardian Statue
    0x1E38, // Goyo Guardian
    0x1E73, // Guardian of Order
    0x1F0A, // Naturia Guardian
    0x1FEF, // Koa'ki Meiru Guardian
    0x2052, // Infernity Guardian
    0x2158, // Guardian Eatos
    0x2251, // Trust Guardian
    0x22E9, // Stronghold Guardian
};

static const s16 sScrapCids[] = {
    0x0D7D, // Speed Spell - Scrapstorm
    0x21F7, // Scrap Recycler
    0x22F6, // Scrap Chimera
    0x22F7, // Scrap Goblin
    0x22F8, // Scrap Beast
    0x22F9, // Scrap Hunter
    0x22FA, // Scrap Golem
    0x230E, // Scrap Dragon
    0x2312, // Scrapyard
    0x2313, // Scrapstorm
    0x2314, // Scrap Sheen
    0x2329, // Scrap Rage
    0x238D, // Scrap Soldier
    0x238E, // Scrap Searcher
    0x23A1, // Scrap Twin Dragon
    0x23A6, // Scrap Lube
    0x23BE, // Scrap Crash
    0x23F2, // No record
    0x2441, // No record
    0x2468, // Scrap Worm
    0x2469, // Scrap Shark
    0x2476, // Atomic Scrap Dragon
    0x24DE, // Scrap Orthros
    0x24ED, // No record
    0x251F, // No record
};

static const s16 sKoakiMeiruCids[] = {
    0x0F80, // No record
    0x1FED, // Koa'ki Meiru Valafar
    0x1FEE, // Koa'ki Meiru Powerhand
    0x1FEF, // Koa'ki Meiru Guardian
    0x1FF0, // Koa'ki Meiru Drago
    0x1FF1, // Koa'ki Meiru Ice
    0x1FF2, // Koa'ki Meiru Doom
    0x200F, // Iron Core of Koa'ki Meiru
    0x2075, // Koa'ki Meiru Boulder
    0x2076, // Koa'ki Meiru Crusader
    0x2077, // Koa'ki Meiru Speeder
    0x2078, // Koa'ki Meiru Tornado
    0x2079, // Koa'ki Meiru Hydro Barrier
    0x20B4, // Koa'ki Meiru War Arms
    0x210E, // Koa'ki Meiru Sea Panther
    0x210F, // Koa'ki Meiru Rooklord
    0x2144, // Koa'ki Meiru Bergzak
    0x214B, // Koa'ki Meiru Ghoulungulate
    0x214C, // Koa'ki Meiru Gravirose
    0x2191, // Koa'ki Meiru Beetle
    0x2192, // Koa'ki Meiru Maximus
    0x21BC, // Koa'ki Meiru Urnight
    0x2264, // Koa'ki Meiru Sandman
    0x2281, // Koa'ki Meiru Initialize!
    0x2294, // Koa'ki Meiru Shield
    0x2349, // No record
    0x2444, // No record
};

static const s16 sFabledCids[] = {
    0x1ED6, // Fabled Raven
    0x1F9C, // Fabled Lurrie
    0x1F9D, // Fabled Grimro
    0x1F9E, // Fabled Gallabas
    0x1F9F, // Fabled Kushano
    0x1FB5, // Fabled Valkyrus
    0x2029, // Fabled Urustos
    0x202A, // Fabled Krus
    0x202B, // Fabled Topi
    0x202C, // Fabled Soulkius
    0x202D, // Fabled Miztoji
    0x2042, // Fabled Leviathan
    0x20C9, // Fabled Dyf
    0x20CA, // Fabled Ashenveil
    0x20CB, // Fabled Oltro
    0x20DF, // Fabled Ragin
    0x2163, // The Fabled Rubyruda
    0x216A, // The Fabled Chawa
    0x216B, // The Fabled Catsith
    0x216C, // The Fabled Cerburrel
    0x216D, // The Fabled Ganashia
    0x216E, // The Fabled Nozoochee
    0x217F, // The Fabled Unicore
    0x2209, // The Fabled Peggulsus
    0x220A, // The Fabled Kokkator
    0x220B, // Fabled Dianaira
    0x221A, // The Fabled Kudabbi
};

static const s16 sRoidCids[] = {
    0x0EB2, // No record
    0x157B, // Dark Jeroid
    0x18EF, // No record
    0x18F0, // Patroid
    0x18F1, // Gyroid
    0x18F2, // Steamroid
    0x18F3, // Drillroid
    0x18F4, // UFOroid
    0x18F5, // Jetroid
    0x18FA, // Steam Gyroid
    0x18FB, // UFOroid Fighter
    0x19F4, // Elemental Hero Necroid Shaman
    0x1A4F, // Expressroid
    0x1A50, // No record
    0x1A52, // Submarineroid
    0x1A53, // Super Vehicroid Jumbo Drill
    0x1A55, // Stealthroid
    0x1A56, // No record
    0x1A57, // Truckroid
    0x1A58, // No record
    0x1A59, // No record
    0x1A5C, // Vehicroid Connection Zone
    0x1AB3, // Super Vehicroid - Stealth Union
    0x1B8F, // No record
    0x1B90, // Carrierroid
    0x1B91, // Armoroid
    0x1E39, // Magical Android
    0x24BA, // Barbaroid, the Ultimate Battle Machine
};

static const s16 data_0209cd46[] = {
    0x0E4C, // No record
    0x0E4D, // No record
    0x0E4E, // No record
    0x0E4F, // No record
    0x0E50, // No record
    0x0E51, // No record
    0x0E52, // No record
    0x0E53, // No record
    0x0E54, // No record
    0x0E55, // No record
    0x0E56, // No record
    0x0E57, // No record
    0x0E58, // No record
    0x0E59, // No record
    0x0E5A, // No record
    0x0E5B, // No record
    0x0E5C, // No record
    0x0E5D, // No record
    0x0E5E, // No record
    0x0E5F, // No record
    0x0E60, // No record
    0x0E61, // No record
    0x2430, // Meklord Emperor Wisel
    0x2431, // Meklord Emperor Granel
    0x2432, // Meklord Emperor Skiel
    0x250B, // No record
    0x250C, // No record
    0x250D, // No record
};

static const s16 sIceBarrierCids[] = {
    0x1D67, // Blizzed, Defender of the Ice Barrier
    0x1D69, // Cryomancer of the Ice Barrier
    0x1D7C, // Brionac, Dragon of the Ice Barrier
    0x1E85, // Royal Knight of the Ice Barrier
    0x1E86, // Numbing Grub in the Ice Barrier
    0x1F12, // Dai-sojo of the Ice Barrier
    0x1F13, // Medium of the Ice Barrier
    0x1F22, // Dewloren, Tiger King of the Ice Barrier
    0x1FAB, // Pilgrim of the Ice Barrier
    0x1FAC, // Geomancer of the Ice Barrier
    0x203A, // Shock Troops of the Ice Barrier
    0x203B, // Samurai of the Ice Barrier
    0x203C, // Dewdark of the Ice Barrier
    0x203D, // Caravan of the Ice Barrier
    0x2046, // Gungnir, Dragon of the Ice Barrier
    0x20D5, // Spellbreaker of the Ice Barrier
    0x20D6, // General Grunard of the Ice Barrier
    0x217A, // Defender of the Ice Barrier
    0x217B, // Warlock of the Ice Barrier
    0x217C, // Sacred Spirit of the Ice Barrier
    0x217D, // General Raiho of the Ice Barrier
    0x2214, // Strategist of the Ice Barrier
    0x2215, // Secret Guards of the Ice Barrier
    0x2216, // General Gantala of the Ice Barrier
    0x221C, // Trishula, Dragon of the Ice barrier
    0x2280, // Magic Triangle of the Ice Barrier
    0x2396, // Dance Princess of the Ice Barrier
    0x23AB, // Medallion of the Ice Barrier
    0x23AC, // Mirror of the Ice Barrier
};

static const s16 sFusionCids[] = {
    0x0D57,                  // Speed Spell - Overload Fusion
    0x0D59,                  // Speed Spell - Instant Fusion
    0x0D7E,                  // Speed Spell - Miracle Synchro Fusion
    0x0DBA,                  // Speed Spell - Speed Fusion
    0x0DDF,                  // Speed Spell - De-Fusion
    0x0DF8,                  // Speed Spell - Miracle Fusion
    0x0EA4,                  // No record
    0x0EAB,                  // No record
    CID_POLYMERIZATION,      // Polymerization
    CID_POLYMERIZATION_ART1, // No record
    0x1308,                  // Fusion Sage
    0x13FE,                  // De-Fusion
    0x149C,                  // Fusion Gate
    0x150C,                  // Fusion Sword Murasame Blade
    0x1712,                  // Dimension Fusion
    0x17FA,                  // Fusion Weapon
    0x1881,                  // Re-Fusion
    0x191F,                  // Fusion Recovery
    0x1920,                  // Miracle Fusion
    0x1A7E,                  // Future Fusion
    0x1A7F,                  // Overload Fusion
    0x1AF5,                  // Instant Fusion
    0x1C5E,                  // Dark Fusion
    0x1CD6,                  // Revoke Fusion
    0x1D15,                  // Super Polymerization
    0x1F06,                  // Parallel World Fusion
    0x22D6,                  // Gem-Knight Fusion
    0x231C,                  // Miracle Synchro Fusion
    0x24B7,                  // Pyroxene Fusion
};

static const s16 sGladiatorBeastCids[] = {
    0x1C72, // Gladiator Beast Alexander
    0x1C73, // Gladiator Beast Spartacus
    0x1C74, // Gladiator Beast Murmillo
    0x1C75, // Gladiator Beast Bestiari
    0x1C76, // Gladiator Beast Laquari
    0x1C77, // Gladiator Beast Hoplomus
    0x1C78, // Gladiator Beast Dimacari
    0x1C79, // Gladiator Beast Secutor
    0x1C86, // Gladiator Beast Gaiodiaz
    0x1C87, // Gladiator Beast Heraklinos
    0x1C8B, // Colosseum - Cage of the Gladiator Beasts
    0x1C8C, // Gladiator Beast's Battle Halberd
    0x1C8D, // Gladiator Beast's Battle Gladius
    0x1C8E, // Gladiator Beast's Battle Manica
    0x1C8F, // Gladiator Beast's Respite
    0x1CC5, // Gladiator Beast Andal
    0x1D08, // Gladiator Beast Darius
    0x1D23, // Gladiator Beast's Battle Archfiend Shield
    0x1D38, // Gladiator Beast Octavius
    0x1D39, // Gladiator Beast Torax
    0x1DC1, // Gladiator Beast Gyzarus
    0x1E2A, // Gladiator Beast Equeste
    0x1E53, // Gladiator Beast War Chariot
    0x1F59, // Gladiator Beast Samnite
    0x1F73, // Indomitable Gladiator Beast
    0x1F89, // Trojan Gladiator Beast
    0x1F93, // Gladiator Beast Retiari
    0x24DC, // Gladiator Beast Lanista
    0x2521, // No record
};

static const s16 sBlackwingCids[] = {
    0x1F4B, // Blackwing - Gale the Whirlwind
    0x1F4C, // Blackwing - Bora the Spear
    0x1F4D, // Blackwing - Sirocco the Dawn
    0x1F64, // Blackwing Armor Master
    0x1FE2, // Blackwing - Blizzard the Far North
    0x1FE3, // Blackwing - Shura the Blue Flame
    0x1FE4, // Blackwing - Kalut the Moon Shadow
    0x1FE5, // Blackwing - Elphin the Raven
    0x2001, // Blackwing Armed Wing
    0x2067, // Blackwing - Mistral the Silver Shield
    0x2068, // Blackwing - Vayu the Emblem of Honor
    0x2069, // Blackwing - Fane the Steel Chain
    0x211C, // Blackwing - Silverwind the Ascendant
    0x2249, // Blackwing - Ghibli the Searing Wind
    0x224A, // Blackwing - Gust the Backblast
    0x224B, // Blackwing - Breeze the Zephyr
    0x2287, // Blackwing - Backlash
    0x2288, // Blackwing - Bombardment
    0x2384, // Blackwing - Etesian of Two Swords
    0x2385, // Blackwing - Aurora the Northern Lights
    0x2386, // Blackwing - Abrolhos the Megaquake
    0x23B9, // Blackwing - Boobytrap
    0x241A, // Blackwing - Kochi the Daybreak
    0x241B, // Blackwing - Jetstream the Blue Sky
    0x241C, // Blackwing - Zephyrus the Elite
    0x2452, // Blackwing - Boreas the Sharp
    0x2453, // Blackwing - Brisote the Tailwind
    0x2454, // Blackwing - Calima the Haze
    0x24DD, // Blackwing - Jin the Rain Shadow
    0x2507, // No record
    0x2508, // No record
};

static const s16 sGenexOtherCids[] = {
    CID_GENEX_CONTROLLER,  // Genex Controller
    0x1E80,                // Genex Undine
    0x1E81,                // Genex Power Planner
    0x1E82,                // Genex Searcher
    0x1E83,                // Genex Worker
    0x1E9A,                // Hydro Genex
    0x1E9F,                // Genex Neutron
    0x1F0C,                // Genex Furnace
    0x1F0D,                // Genex Gaia
    CID_GENEX_SPARE,       // Genex Spare
    0x1F0F,                // Genex Turbine
    0x1F10,                // Genex Doctor
    0x1F11,                // Genex Solar
    0x1F23,                // Thermal Genex
    0x1F24,                // Geo Genex
    0x1FA8,                // Genex Blastfan
    0x1FA9,                // Genex Recycled
    0x1FAA,                // Genex Army
    0x1FB8,                // Windmill Genex
    0x2162,                // Genex Ally Duradark
    CID_GENEX_ALLY_REMOTE, // Genex Ally Remote
    0x2166,                // Genex Ally Powercell
    0x2167,                // Genex Ally Changer
    0x2168,                // Genex Ally Volcannon
    0x2169,                // Genex Ally Solid
    0x217E,                // Genex Ally Triarm
    0x2204,                // Genex Ally Chemistrer
    0x2205,                // Genex Ally Birdman
    0x2206,                // Genex Ally Bellflame
    0x2207,                // Genex Ally Crusher
    0x2208,                // Genex Ally Reliever
    0x2219,                // Genex Ally Triforce
    0x223B,                // Genex Ally Axel
};

static const s16 sNaturiaCids[] = {
    0x1F08, // Naturia Beetle
    0x1F09, // Naturia Rock
    0x1F0A, // Naturia Guardian
    0x1F0B, // Naturia Vein
    0x1F21, // Naturia Beast
    0x1FA4, // Naturia Antjaw
    0x1FA5, // Naturia Spiderfang
    0x1FA6, // Naturia Rosewhip
    0x1FA7, // Naturia Cosmobeet
    0x1FB7, // Naturia Leodrake
    0x2032, // Naturia Dragonfly
    0x2033, // Naturia Sunflower
    0x2034, // Naturia Cliff
    0x2035, // Naturia Tulip
    0x2044, // Naturia Barkion
    0x20CF, // Naturia Horneedle
    0x20D0, // Naturia Fruitfly
    0x20D1, // Naturia Hydrangea
    0x2177, // Naturia Butterfly
    0x2178, // Naturia Ladybug
    0x2179, // Naturia Strawberry
    0x2182, // Naturia Landoise
    0x2210, // Naturia Stinkbug
    0x2211, // Naturia Mantis
    0x2212, // Naturia Ragweed
    0x2213, // Naturia White Oak
    0x2217, // Naturia Exterio
    0x22FE, // Naturia Mosquito
    0x22FF, // Naturia Beans
    0x2300, // Naturia Bamboo Shoot
    0x2316, // Naturia Forest
    0x2393, // Naturia Cherries
    0x2394, // Naturia Pumpkin
    0x2395, // Naturia Stag Beetle
    0x23F4, // No record
    0x24E0, // Naturia Eggplant
};

static const CardValue sNordicKinds[] = {
    { 0x0F85, NORDIC_KIND_BEAST },     // Nordic Beast Token
    { 0x2455, NORDIC_KIND_BEAST },     // Tanngrisnir of the Nordic Beasts
    { 0x2456, NORDIC_KIND_BEAST },     // Guldfaxe of the Nordic Beasts
    { 0x2457, NORDIC_KIND_BEAST },     // Garmr of the Nordic Beasts
    { 0x2458, NORDIC_KIND_BEAST },     // Tanngnjostr of the Nordic Beasts
    { 0x2459, NORDIC_KIND_ALFAR },     // Ljosalf of the Nordic Alfar
    { 0x245A, NORDIC_KIND_ALFAR },     // Svartalf of the Nordic Alfar
    { 0x245B, NORDIC_KIND_ALFAR },     // Dverg of the Nordic Alfar
    { 0x245C, NORDIC_KIND_ASCENDANT }, // Valkyrie of the Nordic Ascendant
    { 0x245D, NORDIC_KIND_ASCENDANT }, // Mimir of the Nordic Ascendant
    { 0x245E, NORDIC_KIND_CHAMPION },  // Tyr of the Nordic Champions
    { 0x2478, NORDIC_KIND_RELIC },     // Nordic Relic Draupnir
    { 0x248F, NORDIC_KIND_RELIC },     // Nordic Relic Brisingamen
    { 0x2490, NORDIC_KIND_RELIC },     // Nordic Relic Laevateinn
    { 0x2491, NORDIC_KIND_RELIC },     // Nordic Relic Gungnir
    { 0x24EA, NORDIC_KIND_ASCENDANT }, // No record
    { 0x24F0, 6 },                     // No record
    { 0x24F1, NORDIC_KIND_RELIC },     // No record
};

static const s16 sWormCids[] = {
    0x0F78, // Worm Token
    0x0FBD, // The Wicked Worm Beast
    0x111D, // Dungeon Worm
    0x11D8, // Needle Worm
    0x13C5, // Worm Drake
    0x140C, // Dimensionhole
    0x18BB, // Medusa Worm
    0x1B41, // Electric Virus
    0x1D77, // Worm Apocalypse
    0x1D78, // Worm Barses
    0x1D79, // Worm Cartaros
    0x1D7A, // Worm Dimikles
    0x1D7B, // Worm Erokin
    0x1D91, // Aztekipede, the Worm Warrior
    0x1E94, // Worm Falco
    0x1E95, // Worm Gulse
    0x1E96, // Worm Hope
    0x1E97, // Worm Illidan
    0x1E98, // Worm Jetelikpse
    0x1E99, // Worm King
    0x1F1E, // Worm Linx
    0x1F1F, // Worm Millidith
    0x1F20, // Worm Noble
    0x1FB1, // Worm Opera
    0x1FB2, // Worm Prince
    0x1FB3, // Worm Queen
    0x1FB4, // Worm Rakuyeh
    0x203E, // Worm Solid
    0x203F, // Worm Tentacles
    0x2040, // Worm Ugly
    0x2041, // Worm Victory
    0x20DA, // Worm Warlord
    0x20DB, // Worm Xex
    0x20DC, // Worm Yagan
    0x20DD, // Worm Zero
    0x2145, // Warm Worm
    0x2146, // Worm Bait
    0x2148, // Shield Worm
    0x227F, // Worm Call
    0x2468, // Scrap Worm
};

static const s16 sArchfiendCids[] = {
    0x0F71, // Nightmare Archfiend Token
    0x0FBC, // Summoned Skull
    0x1070, // Archfiend Marmot of Nefariousness
    0x107F, // B. Skull Dragon
    0x10AB, // No record
    0x10D6, // Axe of Despair
    0x127F, // Toon Summoned Skull
    0x12B5, // No record
    0x13E3, // Archfiend of Gilfer
    0x1441, // No record
    0x14B7, // No record
    0x14CD, // Shadow Tamer
    0x14DA, // Fiend Skull Dragon
    0x165A, // A Deal with Dark Ruler
    0x1682, // Archfiend Soldier
    0x168C, // No record
    0x168D, // Shadowknight Archfiend
    0x168E, // Darkbishop Archfiend
    0x168F, // Desrook Archfiend
    0x1690, // Infernalqueen Archfiend
    0x1691, // Terrorking Archfiend
    0x1692, // Skull Archfiend of Lightning
    0x169D, // Archfiend's Oath
    0x16A4, // Archfiend's Roar
    0x1911, // Cyber Archfiend
    0x1BC6, // Archfiend General
    0x1BED, // Mist Archfiend
    0x1CCA, // Imprisoned Queen Archfiend
    0x1D23, // Gladiator Beast's Battle Archfiend Shield
    0x1E37, // Red Dragon Archfiend
    0x1E3A, // Thought Ruler Archfiend
    0x1EBF, // Mad Archfiend
    0x1F47, // Red Dragon Archfiend/Assault Mode
    0x1F7F, // Nightmare Archfiends
    0x2050, // Infernity Archfiend
    0x208C, // Archfiend Zombie-Skull
    0x224F, // Archfiend Interceptor
    0x2270, // Chaos King Archfiend
    0x237E, // Lancer Archfiend
    0x23F2, // No record
    0x243D, // No record
    0x252B, // No record
};

static const s16 sElementalHeroCids[] = {
    0x18A6,                           // Elemental Hero Avian
    0x18A7,                           // Elemental Hero Burstinatrix
    0x18A8,                           // Elemental Hero Clayman
    0x18A9,                           // Elemental Hero Sparkman
    0x18C8,                           // Elemental Hero Flame Wingman
    0x18C9,                           // Elemental Hero Thunder Giant
    CID_ELEMENTAL_HERO_BUBBLEMAN,     // Elemental Hero Bubbleman
    0x1943,                           // Elemental Hero Shining Flare Wingman
    0x194D,                           // Elemental Hero Bladedge
    0x194E,                           // Elemental Hero Wildheart
    0x1956,                           // Elemental Hero Rampart Blaster
    0x1957,                           // Elemental Hero Tempest
    0x1958,                           // Elemental Hero Wildedge
    0x197F,                           // Elemental Hero Necroshade
    0x1981,                           // Elemental Hero Mudballman
    0x1987,                           // Elemental Hero Steam Healer
    CID_ELEMENTAL_HERO_NEO_BUBBLEMAN, // Elemental Hero Neo Bubbleman
    0x19EF,                           // Elemental Hero Electrum
    0x19F3,                           // Elemental Hero Wild Wingman
    0x19F4,                           // Elemental Hero Necroid Shaman
    CID_ELEMENTAL_HERO_NEOS,          // Elemental Hero Neos
    0x19FF,                           // Elemental Hero Phoenix Enforcer
    0x1A00,                           // Elemental Hero Shining Phoenix Enforcer
    0x1A01,                           // Elemental Hero Mariner
    0x1A48,                           // Elemental Hero Woodsman
    0x1A4B,                           // Elemental Hero Terra Firma
    0x1A4D,                           // Elemental Hero Ocean
    0x1A6D,                           // Elemental Hero Dark Neos
    0x1A6E,                           // Elemental Hero Aqua Neos
    0x1A6F,                           // Elemental Hero Flare Neos
    0x1A80,                           // Elemental Hero Stratos
    0x1ACF,                           // Elemental Hero Knospe
    0x1AD2,                           // Elemental Hero Poison Rose
    0x1B0F,                           // Elemental Hero Heat
    0x1B4C,                           // Elemental Hero Glow Neos
    0x1B4D,                           // Elemental Hero Air Neos
    0x1B4E,                           // Elemental Hero Grand Neos
    0x1B70,                           // Elemental Hero Lady Heat
    0x1B72,                           // Elemental Hero Inferno
    0x1B92,                           // Elemental Hero Voltic
    0x1BC1,                           // Elemental Hero Captain Gold
    0x1C07,                           // Elemental Hero Marine Neos
    0x1C08,                           // Elemental Hero Darkbright
    0x1C09,                           // Elemental Hero Magma Neos
    CID_ELEMENTAL_HERO_NEOS_ALIUS,    // Elemental Hero Neos Alius
    0x1C54,                           // Elemental Hero Plasma Vice
    0x1C6B,                           // Elemental Hero Chaos Neos
    0x1D12,                           // Elemental Hero Storm Neos
    0x1D43,                           // Elemental Hero Prisma
    0x1E7E,                           // Elemental Hero Divine Neos
    0x1FBA,                           // Elemental Hero Gaia
    0x1FBE,                           // Elemental Hero Ice Edge
    0x1FC1,                           // Elemental Hero Absolute Zero
    0x215F,                           // Elemental Hero Flash
    0x2161,                           // Elemental Hero The Shining
    0x2190,                           // Elemental Hero Great Tornado
    0x22A2,                           // Elemental Hero Neos Knight
    0x24DF,                           // Elemental Hero Nova Master
};

static const CardValue sLvSeries[] = {
    { 0x0E20, 11 }, // No record
    { 0x0E21, 11 }, // No record
    { 0x0E22, 11 }, // No record
    { 0x17D1, 1 },  // Ultimate Insect LV1
    { 0x17D2, 2 },  // Horus the Black Flame Dragon LV4
    { 0x17D3, 2 },  // Horus the Black Flame Dragon LV6
    { 0x17D4, 2 },  // Horus the Black Flame Dragon LV8
    { 0x17D5, 3 },  // Dark Mimic LV1
    { 0x17D6, 3 },  // Dark Mimic LV3
    { 0x17D7, 4 },  // Mystic Swordsman LV2
    { 0x17D8, 4 },  // Mystic Swordsman LV4
    { 0x17D9, 5 },  // Armed Dragon LV3
    { 0x17DA, 5 },  // Armed Dragon LV5
    { 0x17DB, 5 },  // Armed Dragon LV7
    { 0x1812, 6 },  // Silent Swordsman LV3
    { 0x1814, 6 },  // Silent Swordsman LV5
    { 0x1816, 6 },  // Silent Swordsman LV7
    { 0x1817, 7 },  // Silent Magician LV4
    { 0x181A, 7 },  // Silent Magician LV8
    { 0x1822, 1 },  // Ultimate Insect LV3
    { 0x1823, 4 },  // Mystic Swordsman LV6
    { 0x185E, 1 },  // Ultimate Insect LV5
    { 0x18AF, 1 },  // Ultimate Insect LV7
    { 0x1906, 8 },  // Winged Kuriboh LV10
    { 0x198C, 5 },  // Armed Dragon LV10
    { 0x1AD6, 9 },  // Allure Queen LV3
    { 0x1AD7, 9 },  // Allure Queen LV5
    { 0x1AD8, 9 },  // Allure Queen LV7
    { 0x1ADC, 10 }, // Dark Lucius LV4
    { 0x1ADD, 10 }, // Dark Lucius LV6
    { 0x1ADE, 10 }, // Dark Lucius LV8
    { 0x1D66, 8 },  // Winged Kuriboh LV9
};

static const ArchetypeCheck sArchetypeChecks[ARCHETYPE_COUNT] = {
    Archetype_IsToon,                  // 0
    Archetype_IsArchfiend,             // 1
    Archetype_IsGravekeepers,          // 2
    Archetype_IsGuardian,              // 3
    Archetype_IsDarkScorpion,          // 4
    Archetype_IsAmazoness,             // 5
    Archetype_IsNinja,                 // 6
    Archetype_IsLv,                    // 7
    Archetype_IsElementalHero,         // 8
    Archetype_IsDestinyHero,           // 9
    Archetype_IsElementalHeroNeos,     // 10
    Archetype_IsNeosFusion,            // 11
    Archetype_IsNeos,                  // 12
    Archetype_IsOjama,                 // 13
    Archetype_IsBatteryman,            // 14
    Archetype_IsDarkWorld,             // 15
    Archetype_IsBes,                   // 16
    Archetype_IsAncientGear,           // 17
    Archetype_IsSphinx,                // 18
    Archetype_IsMachina,               // 19
    Archetype_IsHarpie,                // 20
    Archetype_IsRoid,                  // 21
    Archetype_IsVehicroid,             // 22
    Archetype_IsNeoSpacian,            // 23
    Archetype_IsChrysalis,             // 24
    Archetype_IsAlien,                 // 25
    Archetype_IsPhantomBeast,          // 26
    Archetype_IsHero,                  // 27
    Archetype_IsAllureQueen,           // 28
    Archetype_IsGadget,                // 29
    Archetype_IsSixSamurai,            // 30
    Archetype_IsCrystalBeast,          // 31
    Archetype_IsVolcanic,              // 32
    Archetype_IsBlazeAccelerator,      // 33
    Archetype_IsVenom,                 // 34
    Archetype_IsCloudian,              // 35
    Archetype_IsGladiatorBeast,        // 36
    Archetype_IsGladiatorBeastsBattle, // 37
    Archetype_IsBrokenBambooSword,     // 38
    Archetype_IsEvilHero,              // 39
    func_02023af0,                     // 40
    Archetype_IsArcanaForce,           // 41
    Archetype_IsExtraDeckKind3,        // 42
    Archetype_IsSkyblaster,            // 43
    Archetype_IsForbiddenOne,          // 44
    Archetype_IsRainbowDragon,         // 45
    Archetype_IsCyberDragonFusion,     // 46
    Archetype_IsIceBarrier,            // 47
    Archetype_IsAllyOfJustice,         // 48
    Archetype_IsSaber,                 // 49
    Archetype_IsWorm,                  // 50
    Archetype_IsLightsworn,            // 51
    Archetype_IsFrog,                  // 52
    Archetype_IsNitroWarrior,          // 53
    Archetype_IsGenex,                 // 54
    Archetype_IsMistValley,            // 55
    Archetype_IsFlamvell,              // 56
    Archetype_IsHeroNeosOrNeoSpacian,  // 57
    Archetype_IsMorphtronic,           // 58
    Archetype_IsIronChain,             // 59
    Archetype_IsNaturia,               // 60
    Archetype_IsClear,                 // 61
    Archetype_IsRedEyes,               // 62
    Archetype_IsBlackwing,             // 63
    Archetype_IsAssaultMode,           // 64
    Archetype_IsFabled,                // 65
    Archetype_IsJurrac,                // 66
    Archetype_IsSpeedSpell,            // 67
    Archetype_IsRGenex,                // 68
    Archetype_IsEarthbound,            // 69
    Archetype_IsKoakiMeiru,            // 70
    Archetype_IsInfernity,             // 71
    Archetype_IsXSaber,                // 72
    Archetype_IsFortuneLady,           // 73
    Archetype_IsDragunity,             // 74
    func_02023e0c,                     // 75
    Archetype_IsSynchron,              // 76
    Archetype_IsMajestic,              // 77
    Archetype_IsReptilianne,           // 78
    Archetype_IsShien,                 // 79
    Archetype_IsJunk,                  // 80
    Archetype_IsInmato,                // 81
    Archetype_IsMalefic,               // 82
    Archetype_IsGem,                   // 83
    Archetype_IsGemKnight,             // 84
    Archetype_IsLaval,                 // 85
    Archetype_IsVylon,                 // 86
    Archetype_IsScrap,                 // 87
    Archetype_IsWatt,                  // 88
    Archetype_IsFusion,                // 89
    func_02023f14,                     // 90
    func_02023f24,                     // 91
    func_02023f34,                     // 92
    Archetype_IsKarakuri,              // 93
    Archetype_IsGishki,                // 94
    Archetype_IsGusto,                 // 95
    Archetype_IsSteelswarm,            // 96
    Archetype_IsReactor,               // 97
    Archetype_IsAgent,                 // 98
    Archetype_IsNordic,                // 99
    Archetype_IsNordicBeast,           // 100
    Archetype_IsNordicAlfar,           // 101
    Archetype_IsNordicAscendant,       // 102
    Archetype_IsNordicRelic,           // 103
    Archetype_IsAesir,                 // 104
    Archetype_IsSymphonicWarrior,      // 105
    Archetype_IsResonator,             // 106
    Archetype_IsMaskedHero,            // 107
    Archetype_IsVisionHero,            // 108
    Archetype_IsMeklordEmperor,        // 109
    func_02024088,                     // 110
    func_02024098,                     // 111
};

BOOL Archetype_IsToon(s32 cid) {
    return CardList_Contains(cid, sToonCids, ARRAY_COUNT(sToonCids));
}

BOOL Archetype_IsArchfiend(s32 cid) {
    return CardList_Contains(cid, sArchfiendCids, ARRAY_COUNT(sArchfiendCids));
}

BOOL Archetype_IsGravekeepers(s32 cid) {
    return CardList_Contains(cid, sGravekeepersCids, ARRAY_COUNT(sGravekeepersCids));
}

// The three tests of this kind set a result instead of returning it, and call the archetype
// test that comes before them, which the compiler puts inline. Bit 15 of CARD_IntID.bin
// selects the monster cards in each list, excluding spells like Gravekeeper's Servant.
BOOL Archetype_IsGravekeepersWithIdBit15(s32 cid) {
    BOOL result = FALSE;

    if (Card_GetInternalIdBit15(cid) && Archetype_IsGravekeepers(cid)) {
        result = TRUE;
    }
    return result;
}

BOOL Archetype_IsGuardian(s32 cid) {
    return CardList_Contains(cid, sGuardianCids, ARRAY_COUNT(sGuardianCids));
}

BOOL Archetype_IsDarkScorpion(s32 cid) {
    return CardList_Contains(cid, sDarkScorpionCids, ARRAY_COUNT(sDarkScorpionCids));
}

BOOL Archetype_IsAmazoness(s32 cid) {
    return CardList_Contains(cid, sAmazonessCids, ARRAY_COUNT(sAmazonessCids));
}

BOOL Archetype_IsNinja(s32 cid) {
    return CardList_Contains(cid, sNinjaCids, ARRAY_COUNT(sNinjaCids));
}

// The number of the series of an LV monster (1 Ultimate Insect, 2 Horus the Black Flame Dragon,
// 3 Dark Mimic, 4 Mystic Swordsman, 5 Armed Dragon, 6 Silent Swordsman, 7 Silent Magician,
// 8 Winged Kuriboh, 9 Allure Queen, 10 Dark Lucius, 11 three cids without a card), or 0.
s32 Card_GetLvSeries(s32 cid) {
    CardValue *record = CardTable_Find(cid, sLvSeries, ARRAY_COUNT(sLvSeries), sizeof(CardValue));

    if (record != NULL) {
        return record->value;
    }
    return 0;
}

BOOL Archetype_IsLv(s32 cid) {
    s32 series = Card_GetLvSeries(cid);

    if (series > 0) {
        return TRUE;
    }
    return FALSE;
}

BOOL Archetype_IsElementalHero(s32 cid) {
    return CardList_Contains(cid, sElementalHeroCids, ARRAY_COUNT(sElementalHeroCids));
}

BOOL Archetype_IsElementalHeroNeos(s32 cid) {
    return CardList_Contains(cid, sElementalHeroNeosCids, ARRAY_COUNT(sElementalHeroNeosCids));
}

// A Neos card that is a Fusion Monster.
BOOL Archetype_IsNeosFusion(s32 cid) {
    if (Card_IsFusion(cid)) {
        if (Archetype_IsNeos(cid)) {
            return TRUE;
        }
    }
    return FALSE;
}

BOOL Archetype_IsNeos(s32 cid) {
    if (CardList_Contains(cid, sElementalHeroNeosCids, ARRAY_COUNT(sElementalHeroNeosCids))) {
        return TRUE;
    }
    return CardList_Contains(cid, sNeosOtherCids, ARRAY_COUNT(sNeosOtherCids));
}

BOOL Archetype_IsDestinyHero(s32 cid) {
    return CardList_Contains(cid, sDestinyHeroCids, ARRAY_COUNT(sDestinyHeroCids));
}

BOOL Archetype_IsOjama(s32 cid) {
    return CardList_Contains(cid, sOjamaCids, ARRAY_COUNT(sOjamaCids));
}

BOOL Archetype_IsBatteryman(s32 cid) {
    return CardList_Contains(cid, sBatterymanCids, ARRAY_COUNT(sBatterymanCids));
}

BOOL Archetype_IsDarkWorld(s32 cid) {
    return CardList_Contains(cid, sDarkWorldCids, ARRAY_COUNT(sDarkWorldCids));
}

BOOL Archetype_IsBes(s32 cid) {
    return CardList_Contains(cid, sBesCids, ARRAY_COUNT(sBesCids));
}

BOOL Archetype_IsAncientGear(s32 cid) {
    return CardList_Contains(cid, sAncientGearCids, ARRAY_COUNT(sAncientGearCids));
}

BOOL Archetype_IsSphinx(s32 cid) {
    return CardList_Contains(cid, sSphinxCids, ARRAY_COUNT(sSphinxCids));
}

BOOL Archetype_IsMachina(s32 cid) {
    return CardList_Contains(cid, sMachinaCids, ARRAY_COUNT(sMachinaCids));
}

BOOL Archetype_IsHarpie(s32 cid) {
    return CardList_Contains(cid, sHarpieCids, ARRAY_COUNT(sHarpieCids));
}

BOOL Archetype_IsRoid(s32 cid) {
    return CardList_Contains(cid, sRoidCids, ARRAY_COUNT(sRoidCids));
}

BOOL Archetype_IsVehicroid(s32 cid) {
    return CardList_Contains(cid, sVehicroidCids, ARRAY_COUNT(sVehicroidCids));
}

BOOL Archetype_IsChrysalis(s32 cid) {
    return CardList_Contains(cid, sChrysalisCids, ARRAY_COUNT(sChrysalisCids));
}

BOOL Archetype_IsNeoSpacian(s32 cid) {
    return CardList_Contains(cid, sNeoSpacianCids, ARRAY_COUNT(sNeoSpacianCids));
}

BOOL Archetype_IsAlien(s32 cid) {
    return CardList_Contains(cid, sAlienCids, ARRAY_COUNT(sAlienCids));
}

BOOL Archetype_IsPhantomBeast(s32 cid) {
    return CardList_Contains(cid, sPhantomBeastCids, ARRAY_COUNT(sPhantomBeastCids));
}

BOOL Archetype_IsHero(s32 cid) {
    if (CardList_Contains(cid, sElementalHeroCids, ARRAY_COUNT(sElementalHeroCids))) {
        return TRUE;
    }
    if (CardList_Contains(cid, sDestinyHeroCids, ARRAY_COUNT(sDestinyHeroCids))) {
        return TRUE;
    }
    if (CardList_Contains(cid, sEvilHeroCids, ARRAY_COUNT(sEvilHeroCids))) {
        return TRUE;
    }
    if (CardList_Contains(cid, sMaskedHeroCids, ARRAY_COUNT(sMaskedHeroCids))) {
        return TRUE;
    }
    if (CardList_Contains(cid, sVisionHeroCids, ARRAY_COUNT(sVisionHeroCids))) {
        return TRUE;
    }
    return CardList_Contains(cid, sHeroOtherCids, ARRAY_COUNT(sHeroOtherCids));
}

BOOL Archetype_IsAllureQueen(s32 cid) {
    return CardList_Contains(cid, sAllureQueenCids, ARRAY_COUNT(sAllureQueenCids));
}

BOOL Archetype_IsGadget(s32 cid) {
    return CardList_Contains(cid, sGadgetCids, ARRAY_COUNT(sGadgetCids));
}

BOOL Archetype_IsSixSamurai(s32 cid) {
    if (CardList_Contains(cid, sSixSamuraiMonsterCids, ARRAY_COUNT(sSixSamuraiMonsterCids))) {
        return TRUE;
    }
    return CardList_Contains(cid, sSixSamuraiSpellTrapCids, ARRAY_COUNT(sSixSamuraiSpellTrapCids));
}

// Not an entry of the archetype table.
BOOL Archetype_IsSixSamuraiMonster(s32 cid) {
    return CardList_Contains(cid, sSixSamuraiMonsterCids, ARRAY_COUNT(sSixSamuraiMonsterCids));
}

// These monsters can avoid destruction by destroying a Six Samurai monster instead.
BOOL Card_CanReplaceDestructionWithSixSamurai(s32 cid) {
    return CardList_Contains(cid, sSixSamuraiReplacementCids, ARRAY_COUNT(sSixSamuraiReplacementCids));
}

BOOL Archetype_IsCrystalBeast(s32 cid) {
    return CardList_Contains(cid, sCrystalBeastCids, ARRAY_COUNT(sCrystalBeastCids));
}

BOOL Archetype_IsVolcanic(s32 cid) {
    return CardList_Contains(cid, sVolcanicCids, ARRAY_COUNT(sVolcanicCids));
}

BOOL Archetype_IsBlazeAccelerator(s32 cid) {
    return CardList_Contains(cid, sBlazeAcceleratorCids, ARRAY_COUNT(sBlazeAcceleratorCids));
}

BOOL Archetype_IsVenom(s32 cid) {
    return CardList_Contains(cid, sVenomCids, ARRAY_COUNT(sVenomCids));
}

BOOL Archetype_IsCloudian(s32 cid) {
    return CardList_Contains(cid, sCloudianCids, ARRAY_COUNT(sCloudianCids));
}

BOOL Archetype_IsGladiatorBeast(s32 cid) {
    return CardList_Contains(cid, sGladiatorBeastCids, ARRAY_COUNT(sGladiatorBeastCids));
}

BOOL Archetype_IsGladiatorBeastsBattle(s32 cid) {
    return CardList_Contains(cid, sGladiatorBeastsBattleCids, ARRAY_COUNT(sGladiatorBeastsBattleCids));
}

BOOL Archetype_IsBrokenBambooSword(s32 cid) {
    return CardList_Contains(cid, sBrokenBambooSwordCids, ARRAY_COUNT(sBrokenBambooSwordCids));
}

BOOL Archetype_IsEvilHero(s32 cid) {
    return CardList_Contains(cid, sEvilHeroCids, ARRAY_COUNT(sEvilHeroCids));
}

// Archetype 40.
BOOL func_02023af0(s32 cid) {
    return CardList_Contains(cid, data_0209c582, ARRAY_COUNT(data_0209c582));
}

BOOL Archetype_IsArcanaForce(s32 cid) {
    return CardList_Contains(cid, sArcanaForceCids, ARRAY_COUNT(sArcanaForceCids));
}

// The same four cids as Extra Deck Summon kind 3. None has a record here.
BOOL Archetype_IsExtraDeckKind3(s32 cid) {
    return CardList_Contains(cid, sExtraDeckKind3ArchetypeCids, ARRAY_COUNT(sExtraDeckKind3ArchetypeCids));
}

BOOL Archetype_IsSkyblaster(s32 cid) {
    return CardList_Contains(cid, sSkyblasterCids, ARRAY_COUNT(sSkyblasterCids));
}

BOOL Archetype_IsForbiddenOne(s32 cid) {
    return CardList_Contains(cid, sForbiddenOneCids, ARRAY_COUNT(sForbiddenOneCids));
}

BOOL Archetype_IsRainbowDragon(s32 cid) {
    return CardList_Contains(cid, sRainbowDragonCids, ARRAY_COUNT(sRainbowDragonCids));
}

BOOL Archetype_IsCyberDragonFusion(s32 cid) {
    return CardList_Contains(cid, sCyberDragonFusionCids, ARRAY_COUNT(sCyberDragonFusionCids));
}

BOOL Archetype_IsIceBarrier(s32 cid) {
    return CardList_Contains(cid, sIceBarrierCids, ARRAY_COUNT(sIceBarrierCids));
}

BOOL Archetype_IsAllyOfJustice(s32 cid) {
    return CardList_Contains(cid, sAllyOfJusticeCids, ARRAY_COUNT(sAllyOfJusticeCids));
}

BOOL Archetype_IsSaber(s32 cid) {
    if (CardList_Contains(cid, sXSaberCids, ARRAY_COUNT(sXSaberCids))) {
        return TRUE;
    }
    return CardList_Contains(cid, sSaberOtherCids, ARRAY_COUNT(sSaberOtherCids));
}

BOOL Archetype_IsWorm(s32 cid) {
    return CardList_Contains(cid, sWormCids, ARRAY_COUNT(sWormCids));
}

BOOL Archetype_IsLightsworn(s32 cid) {
    return CardList_Contains(cid, sLightswornCids, ARRAY_COUNT(sLightswornCids));
}

BOOL Archetype_IsFrog(s32 cid) {
    return CardList_Contains(cid, sFrogCids, ARRAY_COUNT(sFrogCids));
}

BOOL Archetype_IsNitroWarrior(s32 cid) {
    return CardList_Contains(cid, sNitroWarriorCids, ARRAY_COUNT(sNitroWarriorCids));
}

BOOL Archetype_IsGenex(s32 cid) {
    if (CardList_Contains(cid, sRGenexCids, ARRAY_COUNT(sRGenexCids))) {
        return TRUE;
    }
    return CardList_Contains(cid, sGenexOtherCids, ARRAY_COUNT(sGenexOtherCids));
}

BOOL Archetype_IsMistValley(s32 cid) {
    return CardList_Contains(cid, sMistValleyCids, ARRAY_COUNT(sMistValleyCids));
}

BOOL Archetype_IsFlamvell(s32 cid) {
    return CardList_Contains(cid, sFlamvellCids, ARRAY_COUNT(sFlamvellCids));
}

BOOL Archetype_IsFlamvellWithIdBit15(s32 cid) {
    BOOL result = FALSE;

    if (Card_GetInternalIdBit15(cid) && Archetype_IsFlamvell(cid)) {
        result = TRUE;
    }
    return result;
}

BOOL Archetype_IsHeroNeosOrNeoSpacian(s32 cid) {
    if (Archetype_IsNeos(cid)) {
        return TRUE;
    }
    if (CardList_Contains(cid, sNeoSpacianCids, ARRAY_COUNT(sNeoSpacianCids))) {
        return TRUE;
    }
    if (Archetype_IsHero(cid)) {
        return TRUE;
    }
    return FALSE;
}

BOOL Archetype_IsMorphtronic(s32 cid) {
    if (CardList_Contains(cid, sMorphtronicMonsterCids, ARRAY_COUNT(sMorphtronicMonsterCids))) {
        return TRUE;
    }
    return CardList_Contains(cid, sMorphtronicSpellTrapCids, ARRAY_COUNT(sMorphtronicSpellTrapCids));
}

// Not an entry of the archetype table.
BOOL Archetype_IsMorphtronicMonster(s32 cid) {
    return CardList_Contains(cid, sMorphtronicMonsterCids, ARRAY_COUNT(sMorphtronicMonsterCids));
}

BOOL Archetype_IsIronChain(s32 cid) {
    return CardList_Contains(cid, sIronChainCids, ARRAY_COUNT(sIronChainCids));
}

BOOL Archetype_IsNaturia(s32 cid) {
    return CardList_Contains(cid, sNaturiaCids, ARRAY_COUNT(sNaturiaCids));
}

BOOL Archetype_IsClear(s32 cid) {
    return CardList_Contains(cid, sClearCids, ARRAY_COUNT(sClearCids));
}

BOOL Archetype_IsRedEyes(s32 cid) {
    return CardList_Contains(cid, sRedEyesCids, ARRAY_COUNT(sRedEyesCids));
}

BOOL Archetype_IsBlackwing(s32 cid) {
    return CardList_Contains(cid, sBlackwingCids, ARRAY_COUNT(sBlackwingCids));
}

BOOL Archetype_IsAssaultMode(s32 cid) {
    return CardList_Contains(cid, sAssaultModeCids, ARRAY_COUNT(sAssaultModeCids));
}

BOOL Archetype_IsFabled(s32 cid) {
    return CardList_Contains(cid, sFabledCids, ARRAY_COUNT(sFabledCids));
}

BOOL Archetype_IsJurrac(s32 cid) {
    return CardList_Contains(cid, sJurracCids, ARRAY_COUNT(sJurracCids));
}

// A Spell Card with a cid of the Speed Spells.
BOOL Archetype_IsSpeedSpell(s32 cid) {
    if (cid >= SPEED_SPELL_CID_FIRST && cid < SPEED_SPELL_CID_END && cid != CID_SPEED_WORLD && Card_IsSpell(cid)) {
        return TRUE;
    }
    return FALSE;
}

BOOL Archetype_IsRGenex(s32 cid) {
    return CardList_Contains(cid, sRGenexCids, ARRAY_COUNT(sRGenexCids));
}

BOOL Archetype_IsEarthbound(s32 cid) {
    return CardList_Contains(cid, sEarthboundCids, ARRAY_COUNT(sEarthboundCids));
}

BOOL Archetype_IsKoakiMeiru(s32 cid) {
    return CardList_Contains(cid, sKoakiMeiruCids, ARRAY_COUNT(sKoakiMeiruCids));
}

BOOL Archetype_IsInfernity(s32 cid) {
    return CardList_Contains(cid, sInfernityCids, ARRAY_COUNT(sInfernityCids));
}

BOOL Archetype_IsInfernityWithIdBit15(s32 cid) {
    BOOL result = FALSE;

    if (Card_GetInternalIdBit15(cid) && Archetype_IsInfernity(cid)) {
        result = TRUE;
    }
    return result;
}

BOOL Archetype_IsXSaber(s32 cid) {
    return CardList_Contains(cid, sXSaberCids, ARRAY_COUNT(sXSaberCids));
}

BOOL Archetype_IsFortuneLady(s32 cid) {
    return CardList_Contains(cid, sFortuneLadyCids, ARRAY_COUNT(sFortuneLadyCids));
}

BOOL Archetype_IsDragunity(s32 cid) {
    return CardList_Contains(cid, sDragunityCids, ARRAY_COUNT(sDragunityCids));
}

// Archetype 75.
BOOL func_02023e0c(s32 cid) {
    return CardList_Contains(cid, data_0209c640, ARRAY_COUNT(data_0209c640));
}

BOOL Archetype_IsSynchron(s32 cid) {
    return CardList_Contains(cid, sSynchronCids, ARRAY_COUNT(sSynchronCids));
}

BOOL Archetype_IsMajestic(s32 cid) {
    return CardList_Contains(cid, sMajesticCids, ARRAY_COUNT(sMajesticCids));
}

BOOL Archetype_IsReptilianne(s32 cid) {
    return CardList_Contains(cid, sReptilianneCids, ARRAY_COUNT(sReptilianneCids));
}

BOOL Archetype_IsShien(s32 cid) {
    return CardList_Contains(cid, sShienCids, ARRAY_COUNT(sShienCids));
}

BOOL Archetype_IsJunk(s32 cid) {
    return CardList_Contains(cid, sJunkCids, ARRAY_COUNT(sJunkCids));
}

BOOL Archetype_IsInmato(s32 cid) {
    return CardList_Contains(cid, sInmatoCids, ARRAY_COUNT(sInmatoCids));
}

BOOL Archetype_IsMalefic(s32 cid) {
    return CardList_Contains(cid, sMaleficCids, ARRAY_COUNT(sMaleficCids));
}

BOOL Archetype_IsGem(s32 cid) {
    if (CardList_Contains(cid, sGemKnightCids, ARRAY_COUNT(sGemKnightCids))) {
        return TRUE;
    }
    return CardList_Contains(cid, sGemOtherCids, ARRAY_COUNT(sGemOtherCids));
}

BOOL Archetype_IsGemKnight(s32 cid) {
    return CardList_Contains(cid, sGemKnightCids, ARRAY_COUNT(sGemKnightCids));
}

BOOL Archetype_IsLaval(s32 cid) {
    return CardList_Contains(cid, sLavalCids, ARRAY_COUNT(sLavalCids));
}

BOOL Archetype_IsVylon(s32 cid) {
    return CardList_Contains(cid, sVylonCids, ARRAY_COUNT(sVylonCids));
}

BOOL Archetype_IsScrap(s32 cid) {
    return CardList_Contains(cid, sScrapCids, ARRAY_COUNT(sScrapCids));
}

BOOL Archetype_IsWatt(s32 cid) {
    return CardList_Contains(cid, sWattCids, ARRAY_COUNT(sWattCids));
}

BOOL Archetype_IsFusion(s32 cid) {
    return CardList_Contains(cid, sFusionCids, ARRAY_COUNT(sFusionCids));
}

// Archetype 90.
BOOL func_02023f14(s32 cid) {
    return CardList_Contains(cid, data_0209c68e, ARRAY_COUNT(data_0209c68e));
}

// Archetype 91.
BOOL func_02023f24(s32 cid) {
    return CardList_Contains(cid, data_0209cd46, ARRAY_COUNT(data_0209cd46));
}

// Archetype 92.
BOOL func_02023f34(s32 cid) {
    return CardList_Contains(cid, data_0209cb48, ARRAY_COUNT(data_0209cb48));
}

BOOL Archetype_IsKarakuri(s32 cid) {
    return CardList_Contains(cid, sKarakuriCids, ARRAY_COUNT(sKarakuriCids));
}

BOOL Archetype_IsGishki(s32 cid) {
    return CardList_Contains(cid, sGishkiCids, ARRAY_COUNT(sGishkiCids));
}

BOOL Archetype_IsGusto(s32 cid) {
    return CardList_Contains(cid, sGustoCids, ARRAY_COUNT(sGustoCids));
}

BOOL Archetype_IsSteelswarm(s32 cid) {
    return CardList_Contains(cid, sSteelswarmCids, ARRAY_COUNT(sSteelswarmCids));
}

BOOL Archetype_IsReactor(s32 cid) {
    return CardList_Contains(cid, sReactorCids, ARRAY_COUNT(sReactorCids));
}

BOOL Archetype_IsAgent(s32 cid) {
    return CardList_Contains(cid, sAgentCids, ARRAY_COUNT(sAgentCids));
}

// Which of the Nordic cards `cid` is (NORDIC_KIND_*), or 0 if it is not one.
s32 Card_GetNordicKind(s32 cid) {
    CardValue *record = CardTable_Find(cid, sNordicKinds, ARRAY_COUNT(sNordicKinds), sizeof(CardValue));

    if (record != NULL) {
        return record->value;
    }
    return 0;
}

BOOL Archetype_IsNordic(s32 cid) {
    if (Card_GetNordicKind(cid) > 0) {
        return TRUE;
    }
    return FALSE;
}

BOOL Archetype_IsNordicBeast(s32 cid) {
    if (Card_GetNordicKind(cid) == NORDIC_KIND_BEAST) {
        return TRUE;
    }
    return FALSE;
}

BOOL Archetype_IsNordicAlfar(s32 cid) {
    if (Card_GetNordicKind(cid) == NORDIC_KIND_ALFAR) {
        return TRUE;
    }
    return FALSE;
}

BOOL Archetype_IsNordicAscendant(s32 cid) {
    if (Card_GetNordicKind(cid) == NORDIC_KIND_ASCENDANT) {
        return TRUE;
    }
    return FALSE;
}

BOOL Archetype_IsNordicRelic(s32 cid) {
    if (Card_GetNordicKind(cid) == NORDIC_KIND_RELIC) {
        return TRUE;
    }
    return FALSE;
}

BOOL Archetype_IsAesir(s32 cid) {
    return CardList_Contains(cid, sAesirCids, ARRAY_COUNT(sAesirCids));
}

BOOL Archetype_IsSymphonicWarrior(s32 cid) {
    return CardList_Contains(cid, sSymphonicWarriorCids, ARRAY_COUNT(sSymphonicWarriorCids));
}

BOOL Archetype_IsResonator(s32 cid) {
    return CardList_Contains(cid, sResonatorCids, ARRAY_COUNT(sResonatorCids));
}

BOOL Archetype_IsMaskedHero(s32 cid) {
    return CardList_Contains(cid, sMaskedHeroCids, ARRAY_COUNT(sMaskedHeroCids));
}

BOOL Archetype_IsVisionHero(s32 cid) {
    return CardList_Contains(cid, sVisionHeroCids, ARRAY_COUNT(sVisionHeroCids));
}

// The group used by Meklord Fortress.
BOOL Archetype_IsMeklordEmperor(s32 cid) {
    return CardList_Contains(cid, sMeklordEmperorCids, ARRAY_COUNT(sMeklordEmperorCids));
}

// Archetype 110.
BOOL func_02024088(s32 cid) {
    return CardList_Contains(cid, data_0209c5ca, ARRAY_COUNT(data_0209c5ca));
}

// The cards of archetypes 109 and 110, and three cids without a card in this game.
BOOL func_02024098(s32 cid) {
    if (CardList_Contains(cid, sMeklordEmperorCids, ARRAY_COUNT(sMeklordEmperorCids))) {
        return TRUE;
    }
    if (CardList_Contains(cid, data_0209c5ca, ARRAY_COUNT(data_0209c5ca))) {
        return TRUE;
    }
    return CardList_Contains(cid, data_0209c5a0, ARRAY_COUNT(data_0209c5a0));
}

// Whether the card belongs to the archetype (ARCHETYPE_*).
BOOL Card_IsInArchetype(s32 cid, s32 archetype) {
    if (archetype >= ARCHETYPE_COUNT) {
        return FALSE;
    }
    return sArchetypeChecks[archetype](cid);
}

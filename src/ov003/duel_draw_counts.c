// Sorted by card ID. Negative counts apply to the opposite player.
#include "ov003/duel_draw.h"

#define GRACEFUL_CHARITY_DRAW 3

// A negative value would change the recipient.
#if GRACEFUL_CHARITY_DRAW < 1 || GRACEFUL_CHARITY_DRAW > 32767
#error "Use a positive signed halfword for Graceful Charity"
#endif

const DuelDrawCount gDuelDrawCounts[DUEL_DRAW_COUNT_ROWS] = {
    { 0x0D48, 1 }, // Speed World 2
    { 0x0D5B, 2 }, // Speed Spell - Destiny Draw
    { 0x0D5C, 2 }, // Speed Spell - Trade-In
    { 0x0D60, 2 }, // Speed Spell - Allure of Darkness
    { 0x0D61, 2 }, // Speed Spell - Solar Recharge
    { 0x0D67, 2 }, // Speed Spell - Ancient Leaf
    { 0x0D69, 3 }, // Speed Spell - Moray of Greed
    { 0x0D7B, 2 }, // Speed Spell - Cards of Consonance
    { 0x0D7D, 1 }, // Speed Spell - Scrapstorm
    { 0x0D7E, 1 }, // Speed Spell - Miracle Synchro Fusion
    { 0x0DAE, 2 }, // Speed Spell - Angel Baton
    { 0x0DB0, 2 }, // Speed Spell - Shift Down
    { 0x0DBD, 2 }, // Speed Spell - Accelerator Draw
    { 0x0DD4, 1 }, // Speed Spell - Upstart Goblin
    { 0x0DF9, 2 }, // Speed Spell - Pot of Avarice
    { 0x0E0A, 1 }, // Speed Spell - Summon Close
    { 0x0E19, 1 }, // No BYYP text entry
    { 0x0E7F, 1 }, // No BYYP text entry
    { 0x0E86, 1 }, // No BYYP text entry
    { 0x0E88, 2 }, // No BYYP text entry
    { 0x0EAE, -1 }, // No BYYP text entry
    { 0x0ECE, 1 }, // No BYYP text entry
    { 0x1082, 1 }, // Masked Sorcerer
    { 0x1175, 2 }, // No BYYP text entry
    { 0x11B1, -2 }, // The Bistro Butcher
    { 0x11C2, 1 }, // Skelengel
    { 0x12CC, GRACEFUL_CHARITY_DRAW }, // Graceful Charity
    { 0x12EC, 2 }, // Pot of Greed
    { 0x131F, 1 }, // Upstart Goblin
    { 0x1353, 2 }, // Appropriate
    { 0x139F, 1 }, // Airknight Parshath
    { 0x1403, 1 }, // Card of Safe Return
    { 0x145A, 1 }, // Jar of Greed
    { 0x1533, 1 }, // Des Lacooda
    { 0x1548, 2 }, // Reckless Greed
    { 0x1563, 1 }, // Toon Masked Sorcerer
    { 0x15DC, 1 }, // Helping Robo For Combat
    { 0x161A, 1 }, // Royal Magical Library
    { 0x162A, 1 }, // Jar Robber
    { 0x1662, 2 }, // Precious Cards from Beyond
    { 0x16BB, 1 }, // Spirit of the Pot of Greed
    { 0x16C1, 1 }, // No BYYP text entry
    { 0x16CD, 1 }, // Heart of the Underdog
    { 0x16D2, 2 }, // Chaos Greed
    { 0x16F7, 1 }, // Molten Zombie
    { 0x16FB, 1 }, // Sacred Crane
    { 0x1740, 1 }, // The Agent of Wisdom - Mercury
    { 0x1748, 3 }, // No BYYP text entry
    { 0x1774, 1 }, // No BYYP text entry
    { 0x1790, 3 }, // No BYYP text entry
    { 0x17A5, 3 }, // 7
    { 0x17D5, 1 }, // Dark Mimic LV1
    { 0x1847, 1 }, // Lighten the Load
    { 0x184E, 2 }, // Fuh-Rin-Ka-Zan
    { 0x187D, 2 }, // Spiral Spear Strike
    { 0x1911, 1 }, // Cyber Archfiend
    { 0x191A, 1 }, // Poison Draw Frog
    { 0x1944, -2 }, // Level Modulation
    { 0x196F, 2 }, // Pot of Avarice
    { 0x19B7, 2 }, // Treasure Map
    { 0x19C7, -1 }, // Chainsaw Insect
    { 0x1A07, 1 }, // Cyber Phoenix
    { 0x1A0B, 1 }, // Guard Penalty
    { 0x1A1F, 1 }, // No BYYP text entry
    { 0x1A22, 1 }, // Bountiful Artemis
    { 0x1A5B, 2 }, // Supercharge
    { 0x1A63, -1 }, // Destiny Hero - Defender
    { 0x1A90, 1 }, // Alien Grey
    { 0x1AE9, 1 }, // No BYYP text entry
    { 0x1B04, 2 }, // Accumulated Fortune
    { 0x1B1A, 1 }, // No BYYP text entry
    { 0x1B1B, 1 }, // Card Trooper
    { 0x1B26, 2 }, // Destiny Draw
    { 0x1B59, 1 }, // Card Trader
    { 0x1B5E, 1 }, // Hero Medal
    { 0x1B86, 1 }, // Neo-Parshath, the Sky Paladin
    { 0x1BA7, 1 }, // Ancient City - Rainbow Ruins
    { 0x1BA8, 2 }, // Rare Value
    { 0x1BAF, -1 }, // Soul of Fire
    { 0x1BB7, 2 }, // Destiny Hero - Disk Commander
    { 0x1BC9, 1 }, // Sky Scourge Norleras
    { 0x1BD5, 1 }, // Lucky Iron Axe
    { 0x1BF7, 2 }, // Convert Contact
    { 0x1C1E, 1 }, // Lucky Pied Piper
    { 0x1C3C, 2 }, // Common Charity
    { 0x1C3D, 1 }, // Destructive Draw
    { 0x1C43, -2 }, // The Gift of Greed
    { 0x1C50, 2 }, // Trade-In
    { 0x1C65, 1 }, // Diamond-Dust Cyclone
    { 0x1C67, 2 }, // Lucky Cloud
    { 0x1C82, 1 }, // Spirit of the Six Samurai
    { 0x1C8F, 3 }, // Gladiator Beast's Respite
    { 0x1C90, 1 }, // Gladiator's Return
    { 0x1CB5, -1 }, // Dark Bribe
    { 0x1CBE, 1 }, // Shutendoji
    { 0x1CD0, 1 }, // Evil Hero Infernal Prodigy
    { 0x1CF6, 1 }, // Cyber Ouroboros
    { 0x1D05, 1 }, // Vengeful Shinobi
    { 0x1D1C, 3 }, // The Beginning of the End
    { 0x1D2B, 1 }, // Alchemy Cycle
    { 0x1D2D, 2 }, // Dark Spirit Art - Greed
    { 0x1D39, 1 }, // Gladiator Beast Torax
    { 0x1D3D, 2 }, // Tongue Twister
    { 0x1D3F, 2 }, // Royal Firestorm Guards
    { 0x1D40, 1 }, // Veil of Darkness
    { 0x1D67, 1 }, // Blizzed, Defender of the Ice Barrier
    { 0x1D70, 1 }, // X-Saber Axel
    { 0x1D88, 1 }, // Tethys, Goddess of Light
    { 0x1D8B, 1 }, // Darknight Parshath
    { 0x1D92, 2 }, // Allure of Darkness
    { 0x1DB5, 1 }, // Batteryman Micro-Cell
    { 0x1DC9, 2 }, // Solar Recharge
    { 0x1DD3, 2 }, // Golden Bamboo Sword
    { 0x1DE3, 1 }, // Lucky Chance
    { 0x1E14, 1 }, // Nitro Synchron
    { 0x1E42, -3 }, // Psi-Impulse
    { 0x1E4B, 1 }, // Defense Draw
    { 0x1E58, 1 }, // Fish Depth Charge
    { 0x1E6D, 2 }, // Psychic Overload
    { 0x1E7A, 1 }, // Super-Ancient Dinobeast
    { 0x1EA2, 1 }, // Goblin Decoy Squad
    { 0x1EE2, 1 }, // Morphtronic Accelerator
    { 0x1EE9, 1 }, // Fragrance Storm
    { 0x1EF8, 2 }, // Psychic Trigger
    { 0x1F1E, 1 }, // Worm Linx
    { 0x1F25, 1 }, // Ally of Justice Field Marshal
    { 0x1F32, 1 }, // Tuningware
    { 0x1F5A, 2 }, // Inmato
    { 0x1F5F, 2 }, // Bee List Soldier
    { 0x1F6F, 2 }, // Assault Teleport
    { 0x1F81, 1 }, // Ivy Shackles
    { 0x1F89, 1 }, // Trojan Gladiator Beast
    { 0x1FB5, 1 }, // Fabled Valkyrus
    { 0x2008, 2 }, // Magic Planter
    { 0x2017, -1 }, // Miracle Locus
    { 0x2028, 1 }, // Mirror of Oaths
    { 0x203B, 1 }, // Samurai of the Ice Barrier
    { 0x2059, 2 }, // Pride of the Weak
    { 0x2070, 1 }, // Darksea Rescue
    { 0x2071, 1 }, // Darksea Float
    { 0x2077, 1 }, // Koa'ki Meiru Speeder
    { 0x2091, 2 }, // Advance Draw
    { 0x2096, 2 }, // Core Compression
    { 0x209F, 2 }, // Ancient Leaf
    { 0x20B1, 1 }, // At One With the Sword
    { 0x20DD, 1 }, // Worm Zero
    { 0x20F1, 1 }, // Featherizer
    { 0x20FD, 2 }, // Fortune Lady Water
    { 0x2126, 2 }, // Fortune's Future
    { 0x212A, 1 }, // Gemini Spark
    { 0x212D, 3 }, // Moray of Greed
    { 0x2151, 2 }, // Greed Grado
    { 0x2169, 2 }, // Genex Ally Solid
    { 0x2173, 2 }, // Jurrac Dino
    { 0x217E, 1 }, // Genex Ally Triarm
    { 0x2194, 1 }, // Rinyan, Lightsworn Rogue
    { 0x21A7, 1 }, // Drill Synchron
    { 0x21AF, 1 }, // Witch of the Black Rose
    { 0x21B1, 1 }, // Dragon Queen of Tragic Endings
    { 0x21C7, 1 }, // Oilman
    { 0x21D0, 2 }, // Cards of Consonance
    { 0x21D7, 1 }, // Break! Draw!
    { 0x21F7, 1 }, // Scrap Recycler
    { 0x220A, 1 }, // The Fabled Kokkator
    { 0x2212, 2 }, // Naturia Ragweed
    { 0x2214, 1 }, // Strategist of the Ice Barrier
    { 0x2255, 1 }, // Infernity Randomizer
    { 0x2266, 1 }, // Delta Tri
    { 0x2275, 2 }, // Cards for Black Feathers
    { 0x2278, 1 }, // Into the Void
    { 0x2296, -1 }, // Synchro Ejection
    { 0x22F1, 1 }, // Mine Mole
    { 0x2313, 1 }, // Scrapstorm
    { 0x231C, 1 }, // Miracle Synchro Fusion
    { 0x232E, 1 }, // Horn of the Phantom Beast
    { 0x239B, 1 }, // Supreme Arcanite Magician
    { 0x239E, 1 }, // Formula Synchron
    { 0x23A8, 1 }, // Wattjustment
    { 0x23B2, 2 }, // White Elephant's Gift
    { 0x23B9, 1 }, // Blackwing - Boobytrap
    { 0x23D0, 1 }, // Caam, Serenity of Gusto
    { 0x23E0, 1 }, // First Step Towards Infestation
    { 0x2418, 2 }, // Card of Sacrifice
    { 0x244A, 2 }, // Cards from the Sky
    { 0x2473, 1 }, // Odin, Father of the Aesir
    { 0x2475, 1 }, // Karakuri Steel Shogun mdl 00X "Bureido"
    { 0x2487, 1 }, // Vylon Matter
    { 0x248C, 2 }, // Blackboost
    { 0x24DF, 1 }, // Elemental Hero Nova Master
};

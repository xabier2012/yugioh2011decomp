// Build a set of type preferences. A card can appear in more than one list.
#pragma thumb on

#include "ov005/duel_ai_lists.h"

#include "card.h"
#include "card_lists.h"

#define HAS_VOTE(cid, list) DuelAI_CardListContains(cid, list, sizeof(list), FALSE)
#define ALL_MONSTER_TYPES ((1u << (CARD_RACE_DIVINE_BEAST + 1)) - 2)

// Keep the CIDs in ascending order for CardList_Contains.
const s16 gDuelAIFieldDragonVotes[] = {
    0x119A, // Dragon Seeker
    0x128B, // Lord of D.
    0x1377, // Buster Blader
    0x14CE, // Dragon Manipulator
    0x14DE, // The Dragon's Bead
    0x14DF, // A Wingbeat of Giant Dragon
    0x14E0, // Dragon's Gunfire
    0x14E1, // Stamping Destruction
    0x14E2, // Super Rejuvenation
    0x14E3, // Dragon's Rage
    0x14E4, // Burst Breath
    0x157E, // Five-Headed Dragon
    0x15FC, // Dark Paladin
    0x1879, // King Dragun
    0x1921, // Dragon's Mirror
    0x1D85, // Red-Eyes Darkness Metal Dragon
    0x1EBD, // Healing Wave Generator
    0x1FDC, // Strong Wind Dragon
    0x2000, // Exploder Dragonwing
    0x2003, // Trident Dragion
    0x2090, // Silver Wing
    0x20C7, // Dragunity Darkspear
    0x20E4, // Golem Dragon
    0x20E6, // Dragonic Tactics
};

extern const s16 gDuelAIFieldNoneVotes[9];
extern const s16 gDuelAIFieldZombieVotes[13];
extern const s16 gDuelAIFieldFiendVotes[16];
extern const s16 gDuelAIFieldPyroVotes[5];
extern const s16 gDuelAIFieldSeaSerpentVotes[3];
extern const s16 gDuelAIFieldMachineVotes[36];
extern const s16 gDuelAIFieldFishVotes[7];
extern const s16 gDuelAIFieldDinosaurVotes[5];
extern const s16 gDuelAIFieldInsectVotes[18];
extern const s16 gDuelAIFieldBeastVotes[26];
extern const s16 gDuelAIFieldBeastWarriorVotes[5];
extern const s16 gDuelAIFieldPlantVotes[28];
extern const s16 gDuelAIFieldAquaVotes[5];
extern const s16 gDuelAIFieldWarriorVotes[28];
extern const s16 gDuelAIFieldWingedBeastVotes[9];
extern const s16 gDuelAIFieldFairyVotes[8];
extern const s16 gDuelAIFieldSpellcasterVotes[21];
extern const s16 gDuelAIFieldThunderVotes[10];
extern const s16 gDuelAIFieldReptileVotes[19];
extern const s16 gDuelAIFieldPsychicVotes[14];
extern const s16 gDuelAIFieldAllVotes[1];

u32 DuelAI_GetFieldRacePreference(s32 cid, BOOL resolve)
{
    u32 votes = 0;

    if (resolve) {
        cid = DuelAI_ResolveSpeedSpell((s16)cid);
    }

    if (HAS_VOTE(cid, gDuelAIFieldNoneVotes)) {
        votes |= 1u << CARD_RACE_NONE;
    }
    if (HAS_VOTE(cid, gDuelAIFieldDragonVotes)) {
        votes |= 1u << CARD_RACE_DRAGON;
    }
    if (HAS_VOTE(cid, gDuelAIFieldZombieVotes)) {
        votes |= 1u << CARD_RACE_ZOMBIE;
    }
    if (HAS_VOTE(cid, gDuelAIFieldFiendVotes)) {
        votes |= 1u << CARD_RACE_FIEND;
    }
    if (HAS_VOTE(cid, gDuelAIFieldPyroVotes)) {
        votes |= 1u << CARD_RACE_PYRO;
    }
    if (HAS_VOTE(cid, gDuelAIFieldSeaSerpentVotes)) {
        votes |= 1u << CARD_RACE_SEA_SERPENT;
    }
    if (HAS_VOTE(cid, gDuelAIFieldMachineVotes)) {
        votes |= 1u << CARD_RACE_MACHINE;
    }
    if (HAS_VOTE(cid, gDuelAIFieldFishVotes)) {
        votes |= 1u << CARD_RACE_FISH;
    }
    if (HAS_VOTE(cid, gDuelAIFieldDinosaurVotes)) {
        votes |= 1u << CARD_RACE_DINOSAUR;
    }
    if (HAS_VOTE(cid, gDuelAIFieldInsectVotes)) {
        votes |= 1u << CARD_RACE_INSECT;
    }
    if (HAS_VOTE(cid, gDuelAIFieldBeastVotes)) {
        votes |= 1u << CARD_RACE_BEAST;
    }
    if (HAS_VOTE(cid, gDuelAIFieldBeastWarriorVotes)) {
        votes |= 1u << CARD_RACE_BEAST_WARRIOR;
    }
    if (HAS_VOTE(cid, gDuelAIFieldPlantVotes)) {
        votes |= 1u << CARD_RACE_PLANT;
    }
    if (HAS_VOTE(cid, gDuelAIFieldAquaVotes)) {
        votes |= 1u << CARD_RACE_AQUA;
    }
    if (HAS_VOTE(cid, gDuelAIFieldWarriorVotes)) {
        votes |= 1u << CARD_RACE_WARRIOR;
    }
    if (HAS_VOTE(cid, gDuelAIFieldWingedBeastVotes)) {
        votes |= 1u << CARD_RACE_WINGED_BEAST;
    }
    if (HAS_VOTE(cid, gDuelAIFieldFairyVotes)) {
        votes |= 1u << CARD_RACE_FAIRY;
    }
    if (HAS_VOTE(cid, gDuelAIFieldSpellcasterVotes)) {
        votes |= 1u << CARD_RACE_SPELLCASTER;
    }
    if (HAS_VOTE(cid, gDuelAIFieldThunderVotes)) {
        votes |= 1u << CARD_RACE_THUNDER;
    }
    if (HAS_VOTE(cid, gDuelAIFieldReptileVotes)) {
        votes |= 1u << CARD_RACE_REPTILE;
    }
    if (HAS_VOTE(cid, gDuelAIFieldPsychicVotes)) {
        votes |= 1u << CARD_RACE_PSYCHIC;
    }
    if (HAS_VOTE(cid, gDuelAIFieldAllVotes)) {
        votes |= ALL_MONSTER_TYPES;
    }
    if (Card_RequiresThreeSameRaceTributes(cid)) {
        votes |= 1u << Card_GetRace(cid);
    }
    return votes;
}

extern const s16 gDuelAIGraveyardNoneVotes[3];
extern const s16 gDuelAIGraveyardDragonVotes[19];
extern const s16 gDuelAIGraveyardZombieVotes[13];
extern const s16 gDuelAIGraveyardFiendVotes[5];
extern const s16 gDuelAIGraveyardPyroVotes[5];
extern const s16 gDuelAIGraveyardRockVotes[6];
extern const s16 gDuelAIGraveyardMachineVotes[13];
extern const s16 gDuelAIGraveyardFishVotes[1];
extern const s16 gDuelAIGraveyardDinosaurVotes[4];
extern const s16 gDuelAIGraveyardInsectVotes[9];
extern const s16 gDuelAIGraveyardBeastVotes[7];
extern const s16 gDuelAIGraveyardBeastWarriorVotes[1];
extern const s16 gDuelAIGraveyardPlantVotes[10];
extern const s16 gDuelAIGraveyardWarriorVotes[8];
extern const s16 gDuelAIGraveyardWingedBeastVotes[2];
extern const s16 gDuelAIGraveyardFairyVotes[5];
extern const s16 gDuelAIGraveyardSpellcasterVotes[3];
extern const s16 gDuelAIGraveyardThunderVotes[3];
extern const s16 gDuelAIGraveyardReptileVotes[7];
extern const s16 gDuelAIGraveyardPsychicVotes[5];

u32 DuelAI_GetGraveyardRacePreference(s32 cid, BOOL resolve)
{
    u32 votes = 0;

    if (resolve) {
        cid = DuelAI_ResolveSpeedSpell((s16)cid);
    }

    if (HAS_VOTE(cid, gDuelAIGraveyardNoneVotes)) {
        votes |= 1u << CARD_RACE_NONE;
    }
    if (HAS_VOTE(cid, gDuelAIGraveyardDragonVotes)) {
        votes |= 1u << CARD_RACE_DRAGON;
    }
    if (HAS_VOTE(cid, gDuelAIGraveyardZombieVotes)) {
        votes |= 1u << CARD_RACE_ZOMBIE;
    }
    if (HAS_VOTE(cid, gDuelAIGraveyardFiendVotes)) {
        votes |= 1u << CARD_RACE_FIEND;
    }
    if (HAS_VOTE(cid, gDuelAIGraveyardPyroVotes)) {
        votes |= 1u << CARD_RACE_PYRO;
    }
    if (HAS_VOTE(cid, gDuelAIGraveyardRockVotes)) {
        votes |= 1u << CARD_RACE_ROCK;
    }
    if (HAS_VOTE(cid, gDuelAIGraveyardMachineVotes)) {
        votes |= 1u << CARD_RACE_MACHINE;
    }
    if (HAS_VOTE(cid, gDuelAIGraveyardFishVotes)) {
        votes |= 1u << CARD_RACE_FISH;
    }
    if (HAS_VOTE(cid, gDuelAIGraveyardDinosaurVotes)) {
        votes |= 1u << CARD_RACE_DINOSAUR;
    }
    if (HAS_VOTE(cid, gDuelAIGraveyardInsectVotes)) {
        votes |= 1u << CARD_RACE_INSECT;
    }
    if (HAS_VOTE(cid, gDuelAIGraveyardBeastVotes)) {
        votes |= 1u << CARD_RACE_BEAST;
    }
    if (HAS_VOTE(cid, gDuelAIGraveyardBeastWarriorVotes)) {
        votes |= 1u << CARD_RACE_BEAST_WARRIOR;
    }
    if (HAS_VOTE(cid, gDuelAIGraveyardPlantVotes)) {
        votes |= 1u << CARD_RACE_PLANT;
    }
    if (HAS_VOTE(cid, gDuelAIGraveyardWarriorVotes)) {
        votes |= 1u << CARD_RACE_WARRIOR;
    }
    if (HAS_VOTE(cid, gDuelAIGraveyardWingedBeastVotes)) {
        votes |= 1u << CARD_RACE_WINGED_BEAST;
    }
    if (HAS_VOTE(cid, gDuelAIGraveyardFairyVotes)) {
        votes |= 1u << CARD_RACE_FAIRY;
    }
    if (HAS_VOTE(cid, gDuelAIGraveyardSpellcasterVotes)) {
        votes |= 1u << CARD_RACE_SPELLCASTER;
    }
    if (HAS_VOTE(cid, gDuelAIGraveyardThunderVotes)) {
        votes |= 1u << CARD_RACE_THUNDER;
    }
    if (HAS_VOTE(cid, gDuelAIGraveyardReptileVotes)) {
        votes |= 1u << CARD_RACE_REPTILE;
    }
    if (HAS_VOTE(cid, gDuelAIGraveyardPsychicVotes)) {
        votes |= 1u << CARD_RACE_PSYCHIC;
    }
    return votes;
}

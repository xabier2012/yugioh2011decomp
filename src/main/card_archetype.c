// The archetypes: the groups of cards that card texts name ("Toon", "Elemental Hero", "Gladiator
// Beast"), each with a test that tells whether a card belongs to it. Card_IsInArchetype runs the
// test of an archetype by its number; overlay 3 also calls many of the tests directly.
//
// An archetype is a list of card ids, sorted for a binary search, and some are made of the lists
// of others. The lists are this file's .rodata (0x0209c56c-0x0209d298), sorted by size, as the
// compiler leaves them. They are not defined here yet: they still come from the delinked
// objects. The length of each one is the count its test passes to the search.
#pragma thumb on

#include "card_archetype.h"

#include "card.h"
#include "card_lists.h"

// A cid and a value for it. The tables of these are sorted by cid.
typedef struct {
    /* 0x0 */ s16 cid;
    /* 0x2 */ s16 value;
} CardValue; // size 0x4

extern const s16 sHeroOtherCids[1]; // Hero's Bond
extern const s16 sBrokenBambooSwordCids[1];
extern const s16 sNitroWarriorCids[1];
extern const s16 sMaskedHeroCids[2];
extern const s16 sRainbowDragonCids[2];
extern const s16 sBlazeAcceleratorCids[2];
extern const s16 sSkyblasterCids[2];
extern const s16 sVisionHeroCids[2];
extern const s16 sInmatoCids[2];
extern const s16 sVehicroidCids[3];
extern const s16 sMajesticCids[3];
extern const s16 sAesirCids[3];
extern const s16 sAllureQueenCids[3];
extern const s16 sSymphonicWarriorCids[3];
extern const s16 sGladiatorBeastsBattleCids[4];
extern const s16 sCyberDragonFusionCids[4];
extern const s16 sSixSamuraiSpellTrapCids[4]; // Return of the Six Samurai, Cunning of the Six Samurai, Six Samurai United...
extern const s16 sIronChainCids[5];
extern const s16 sReactorCids[5];
extern const s16 sForbiddenOneCids[5];
extern const s16 sChrysalisCids[6];
extern const s16 sAssaultModeCids[6];
extern const s16 sSaberOtherCids[6]; // Speed Spell - Saber Slash, Saber Beetle, Sabersaurus... (1 of the 6 cids has no card in this game)
extern const s16 sSphinxCids[6];
extern const s16 sAgentCids[6];
extern const s16 sFortuneLadyCids[6];
extern const s16 sBesCids[6];
extern const s16 sGemOtherCids[6]; // Gem Flash Energy, Crystal Counter, Gem-Armadillo...
extern const s16 sShienCids[7];
extern const s16 sRedEyesCids[7];
extern const s16 sCrystalBeastCids[7];
extern const s16 sClearCids[7];
extern const s16 sGadgetCids[7];
extern const s16 sVenomCids[7];
extern const s16 sPhantomBeastCids[7];
extern const s16 sResonatorCids[8];
extern const s16 sBatterymanCids[8];
extern const s16 sNeoSpacianCids[8];
extern const s16 sNinjaCids[9];
extern const s16 sMachinaCids[9];
extern const s16 sDarkScorpionCids[9];
extern const s16 sRGenexCids[9];
extern const s16 sEarthboundCids[9];
extern const s16 sEvilHeroCids[9];
extern const s16 sNeosOtherCids[10]; // Neo Space, Neos Force, Reverse of Neos...
extern const s16 sMaleficCids[10];
extern const s16 sFrogCids[11];
extern const s16 sMistValleyCids[11];
extern const s16 sMorphtronicSpellTrapCids[11]; // Morphtronic Accelerator, Morphtronic Cord, Morphtronic Engine...
extern const s16 sGemKnightCids[12];
extern const s16 sVolcanicCids[12];
extern const s16 sReptilianneCids[13];
extern const s16 sJunkCids[13];
extern const s16 sGustoCids[13];
extern const s16 sSteelswarmCids[13];
extern const s16 sElementalHeroNeosCids[13];
extern const s16 sLavalCids[13];
extern const s16 sHarpieCids[13];
extern const s16 sCloudianCids[13];
extern const s16 sArcanaForceCids[13];
extern const s16 sGishkiCids[14];
extern const s16 sToonCids[14];
extern const s16 sLightswornCids[15];
extern const s16 sSynchronCids[15];
extern const s16 sGravekeepersCids[16];
extern const s16 sMorphtronicMonsterCids[16]; // Morphtronic Celfon, Morphtronic Magnen, Morphtronic Datatron... (2 of the 16 cids have no card in this game)
extern const s16 sDestinyHeroCids[16];
extern const s16 sOjamaCids[16];
extern const s16 sDarkWorldCids[16];
extern const s16 sAlienCids[16];
extern const s16 sAncientGearCids[17];
extern const s16 sFlamvellCids[18];
extern const s16 sSixSamuraiMonsterCids[18]; // The Six Samurai - Yariza, The Six Samurai - Zanji, The Six Samurai - Nisashi... (1 of the 18 cids has no card in this game)
extern const s16 sAmazonessCids[19];
extern const s16 sVylonCids[19];
extern const s16 sJurracCids[19];
extern const s16 sInfernityCids[19];
extern const s16 sXSaberCids[20];
extern const s16 sAllyOfJusticeCids[21];
extern const s16 sDragunityCids[21];
extern const s16 sWattCids[22];
extern const s16 sKarakuriCids[22];
extern const s16 sGuardianCids[23];
extern const s16 sScrapCids[25];
extern const s16 sFabledCids[27];
extern const s16 sKoakiMeiruCids[27];
extern const s16 sRoidCids[28];
extern const s16 sIceBarrierCids[29];
extern const s16 sFusionCids[29];
extern const s16 sGladiatorBeastCids[29];
extern const s16 sBlackwingCids[31];
extern const s16 sGenexOtherCids[33]; // Genex Controller, Genex Undine, Genex Power Planner...
extern const s16 sNaturiaCids[36];
extern const s16 sWormCids[40];
extern const s16 sArchfiendCids[42];
extern const s16 sElementalHeroCids[58];

// The lists of the archetypes without a name.
extern const s16 data_0209c582[2]; // 2 cids without a card in this game
extern const s16 data_0209c5a0[3]; // 3 cids without a card in this game
extern const s16 data_0209c5ca[4]; // 4 cids without a card in this game
extern const s16 data_0209c5d2[4]; // 4 cids without a card in this game
extern const s16 data_0209c640[6]; // 6 cids without a card in this game
extern const s16 data_0209c68e[7]; // Meklord Emperor Wisel, Meklord Emperor Granel, Meklord Emperor Skiel (4 of the 7 cids have no card in this game)
extern const s16 data_0209c6c6[7]; // Meklord Emperor Wisel, Meklord Emperor Granel, Meklord Emperor Skiel (4 of the 7 cids have no card in this game)
extern const s16 data_0209c712[8]; // The Six Samurai - Yariza, The Six Samurai - Zanji, The Six Samurai - Nisashi...
extern const s16 data_0209cb48[19]; // 19 cids without a card in this game
extern const s16 data_0209cd46[28]; // Meklord Emperor Wisel, Meklord Emperor Granel, Meklord Emperor Skiel (25 of the 28 cids have no card in this game)

extern const CardValue sLvSeries[0x20]; // the series of each LV monster
extern const CardValue sNordicKinds[0x12]; // the kind of each Nordic card

// The test of each archetype, by its number.
extern const ArchetypeCheck sArchetypeChecks[ARCHETYPE_COUNT];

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
// test that comes before them, which the compiler puts inline. What bit 15 of an entry of
// CARD_IntID.bin means is not known.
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

// The six The Six Samurai monsters, Great Shogun Shien and Legendary Six Samurai - Shi En. Not an
// entry of the archetype table; what the eight share is not known.
BOOL func_02023a50(s32 cid) {
    return CardList_Contains(cid, data_0209c712, ARRAY_COUNT(data_0209c712));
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

// Archetype 42.
BOOL func_02023b10(s32 cid) {
    return CardList_Contains(cid, data_0209c5d2, ARRAY_COUNT(data_0209c5d2));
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

// Archetype 109.
BOOL func_02024078(s32 cid) {
    return CardList_Contains(cid, data_0209c6c6, ARRAY_COUNT(data_0209c6c6));
}

// Archetype 110.
BOOL func_02024088(s32 cid) {
    return CardList_Contains(cid, data_0209c5ca, ARRAY_COUNT(data_0209c5ca));
}

// The cards of archetypes 109 and 110, and three cids without a card in this game.
BOOL func_02024098(s32 cid) {
    if (CardList_Contains(cid, data_0209c6c6, ARRAY_COUNT(data_0209c6c6))) {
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

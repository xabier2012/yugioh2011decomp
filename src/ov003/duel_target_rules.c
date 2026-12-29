// Target rules in lookup order. Some CIDs have multiple rows.
// The callback determines how to interpret the parameter and mask.
#pragma thumb on

#include "ov003/duel_target_list.h"

#include "card.h"
#include "card_archetype.h"

#define DREADMASTER_ARCHETYPE     ARCHETYPE_DESTINY_HERO
#define FOSSIL_DIG_MAX_LEVEL      6
#define DECK_REQUIRE_ID_BIT_15    (1u << 1)
#define DECK_LEVEL_AT_MOST(level) ((1u << 23) | ((level) << 18))
#define DECK_RACE(race)           ((u32)(race) << 27)

extern DuelTargetCallback func_ov003_0223c939_unk;
extern DuelTargetCallback func_ov003_0223ca51_unk;
extern DuelTargetCallback func_ov003_0223ca71_unk;
extern DuelTargetCallback func_ov003_0223ca99_unk;
extern DuelTargetCallback func_ov003_0223cab5_unk;
extern DuelTargetCallback Duel_ListDeckTargets;
extern DuelTargetCallback func_ov003_0223caf5_unk;
extern DuelTargetCallback func_ov003_0223cb19_unk;
extern DuelTargetCallback func_ov003_0223cb39_unk;
extern DuelTargetCallback func_ov003_0223cb65_unk;
extern DuelTargetCallback func_ov003_0223cb85_unk;
extern DuelTargetCallback func_ov003_0223cbb1_unk;
extern DuelTargetCallback func_ov003_0223cbc9_unk;
extern DuelTargetCallback func_ov003_0223cbed_unk;
extern DuelTargetCallback func_ov003_0223cd0d_unk;
extern DuelTargetCallback func_ov003_0223cd69_unk;
extern DuelTargetCallback func_ov003_0223cda5_unk;
extern DuelTargetCallback func_ov003_0223cdd9_unk;
extern DuelTargetCallback func_ov003_0223ce09_unk;
extern DuelTargetCallback func_ov003_0223ce45_unk;
extern DuelTargetCallback func_ov003_0223ce65_unk;
extern DuelTargetCallback func_ov003_0223cf1d_unk;
extern DuelTargetCallback func_ov003_0223cf45_unk;
extern DuelTargetCallback func_ov003_0223cfe9_unk;
extern DuelTargetCallback func_ov003_0223d031_unk;
extern DuelTargetCallback func_ov003_0223d059_unk;
extern DuelTargetCallback func_ov003_0223d075_unk;
extern DuelTargetCallback func_ov003_0223d0a1_unk;
extern DuelTargetCallback func_ov003_0223d185_unk;
extern DuelTargetCallback func_ov003_0223d1cd_unk;
extern DuelTargetCallback func_ov003_0223d1e9_unk;
extern DuelTargetCallback func_ov003_0223d21d_unk;
extern DuelTargetCallback func_ov003_0223d245_unk;
extern DuelTargetCallback func_ov003_0223d299_unk;
extern DuelTargetCallback func_ov003_0223d31d_unk;
extern DuelTargetCallback func_ov003_0223d4c5_unk;
extern DuelTargetCallback func_ov003_0223d4e5_unk;
extern DuelTargetCallback func_ov003_0223d501_unk;
extern DuelTargetCallback func_ov003_0223d529_unk;
extern DuelTargetCallback func_ov003_0223d5b1_unk;
extern DuelTargetCallback func_ov003_0223d5fd_unk;
extern DuelTargetCallback func_ov003_0223d61d_unk;
extern DuelTargetCallback func_ov003_0223d641_unk;
extern DuelTargetCallback func_ov003_0223d65d_unk;
extern DuelTargetCallback func_ov003_0223d675_unk;
extern DuelTargetCallback func_ov003_0223d699_unk;
extern DuelTargetCallback func_ov003_0223d6c5_unk;
extern DuelTargetCallback func_ov003_0223d6e1_unk;
extern DuelTargetCallback func_ov003_0223d6fd_unk;
extern DuelTargetCallback func_ov003_0223d71d_unk;
extern DuelTargetCallback func_ov003_0223d741_unk;
extern DuelTargetCallback func_ov003_0223d761_unk;
extern DuelTargetCallback func_ov003_0223d785_unk;
extern DuelTargetCallback func_ov003_0223d7a5_unk;
extern DuelTargetCallback func_ov003_0223d7c1_unk;
extern DuelTargetCallback func_ov003_0223d7fd_unk;
extern DuelTargetCallback func_ov003_0223d819_unk;
extern DuelTargetCallback func_ov003_0223d835_unk;
extern DuelTargetCallback func_ov003_0223d8a5_unk;
extern DuelTargetCallback func_ov003_0223d8d1_unk;
extern DuelTargetCallback func_ov003_0223d8ed_unk;
extern DuelTargetCallback func_ov003_0223d995_unk;
extern DuelTargetCallback func_ov003_0223d9b9_unk;
extern DuelTargetCallback func_ov003_0223d9d9_unk;
extern DuelTargetCallback func_ov003_0223da09_unk;
extern DuelTargetCallback func_ov003_0223da25_unk;
extern DuelTargetCallback func_ov003_0223da5d_unk;
extern DuelTargetCallback func_ov003_0223daa5_unk;
extern DuelTargetCallback func_ov003_0223dad5_unk;
extern DuelTargetCallback func_ov003_0223db25_unk;
extern DuelTargetCallback func_ov003_0223db41_unk;
extern DuelTargetCallback func_ov003_0223dc39_unk;
extern DuelTargetCallback func_ov003_0223dcb1_unk;
extern DuelTargetCallback func_ov003_0223dddd_unk;
extern DuelTargetCallback func_ov003_0223de05_unk;
extern DuelTargetCallback func_ov003_0223de25_unk;
extern DuelTargetCallback func_ov003_0223de51_unk;
extern DuelTargetCallback func_ov003_0223de75_unk;
extern DuelTargetCallback func_ov003_0223e165_unk;
extern DuelTargetCallback func_ov003_0223e185_unk;
extern DuelTargetCallback func_ov003_0223e1a9_unk;
extern DuelTargetCallback func_ov003_0223e1d1_unk;
extern DuelTargetCallback func_ov003_0223e1ed_unk;
extern DuelTargetCallback func_ov003_0223e2c9_unk;
extern DuelTargetCallback func_ov003_0223e31d_unk;
extern DuelTargetCallback func_ov003_0223e339_unk;
extern DuelTargetCallback func_ov003_0223e351_unk;
extern DuelTargetCallback func_ov003_0223e3f9_unk;
extern DuelTargetCallback func_ov003_0223e421_unk;
extern DuelTargetCallback func_ov003_0223e461_unk;
extern DuelTargetCallback func_ov003_0223e481_unk;
extern DuelTargetCallback func_ov003_0223e5b9_unk;
extern DuelTargetCallback func_ov003_0223e5d1_unk;
extern DuelTargetCallback func_ov003_0223e615_unk;
extern DuelTargetCallback func_ov003_0223e631_unk;
extern DuelTargetCallback func_ov003_0223e649_unk;
extern DuelTargetCallback func_ov003_0223e739_unk;
extern DuelTargetCallback func_ov003_0223e769_unk;
extern DuelTargetCallback func_ov003_0223e7c1_unk;
extern DuelTargetCallback func_ov003_0223e7e1_unk;
extern DuelTargetCallback func_ov003_0223e805_unk;
extern DuelTargetCallback func_ov003_0223e821_unk;
extern DuelTargetCallback func_ov003_0223e871_unk;
extern DuelTargetCallback func_ov003_0223e8d9_unk;
extern DuelTargetCallback func_ov003_0223e905_unk;
extern DuelTargetCallback func_ov003_0223e931_unk;
extern DuelTargetCallback func_ov003_0223ea5d_unk;
extern DuelTargetCallback func_ov003_0223eb09_unk;
extern DuelTargetCallback func_ov003_0223eb2d_unk;
extern DuelTargetCallback func_ov003_0223eb89_unk;
extern DuelTargetCallback func_ov003_0223eba9_unk;
extern DuelTargetCallback func_ov003_0223ec19_unk;
extern DuelTargetCallback func_ov003_0223ec41_unk;
extern DuelTargetCallback func_ov003_0223ecb1_unk;
extern DuelTargetCallback func_ov003_0223eced_unk;
extern DuelTargetCallback func_ov003_0223ed09_unk;
extern DuelTargetCallback func_ov003_0223ed2d_unk;
extern DuelTargetCallback func_ov003_0223edf5_unk;
extern DuelTargetCallback func_ov003_0223ee25_unk;
extern DuelTargetCallback func_ov003_0223ef09_unk;
extern DuelTargetCallback func_ov003_0223ef2d_unk;
extern DuelTargetCallback func_ov003_0223f00d_unk;
extern DuelTargetCallback func_ov003_0223f035_unk;
extern DuelTargetCallback func_ov003_0223f041_unk;
extern DuelTargetCallback func_ov003_0223f091_unk;
extern DuelTargetCallback func_ov003_0223f295_unk;
extern DuelTargetCallback func_ov003_0223f2c5_unk;
extern DuelTargetCallback func_ov003_0223f345_unk;
extern DuelTargetCallback func_ov003_0223f3c5_unk;
extern DuelTargetCallback func_ov003_0223f3e1_unk;
extern DuelTargetCallback func_ov003_0223f485_unk;
extern DuelTargetCallback func_ov003_0223f4d5_unk;
extern DuelTargetCallback func_ov003_0223f4f5_unk;
extern DuelTargetCallback func_ov003_0223f575_unk;
extern DuelTargetCallback func_ov003_0223f611_unk;
extern DuelTargetCallback func_ov003_0223f655_unk;
extern DuelTargetCallback func_ov003_0223f67d_unk;
extern DuelTargetCallback func_ov003_0223f6a9_unk;
extern DuelTargetCallback func_ov003_0223f6d9_unk;
extern DuelTargetCallback func_ov003_0223f761_unk;
extern DuelTargetCallback func_ov003_0223f7a1_unk;
extern DuelTargetCallback func_ov003_0223f7f9_unk;
extern DuelTargetCallback func_ov003_0223f8c9_unk;
extern DuelTargetCallback func_ov003_0223f8e5_unk;
extern DuelTargetCallback func_ov003_0223f905_unk;
extern DuelTargetCallback func_ov003_0223f98d_unk;
extern DuelTargetCallback func_ov003_0223f9a9_unk;
extern DuelTargetCallback func_ov003_0223f9dd_unk;
extern DuelTargetCallback func_ov003_0223f9f9_unk;
extern DuelTargetCallback func_ov003_0223fb11_unk;
extern DuelTargetCallback func_ov003_0223fb39_unk;
extern DuelTargetCallback func_ov003_0223fb55_unk;
extern DuelTargetCallback func_ov003_0223fba1_unk;
extern DuelTargetCallback func_ov003_0223fbc5_unk;
extern DuelTargetCallback func_ov003_0223fc19_unk;
extern DuelTargetCallback func_ov003_0223fc69_unk;
extern DuelTargetCallback func_ov003_0223fca5_unk;
extern DuelTargetCallback func_ov003_0223fcd1_unk;
extern DuelTargetCallback func_ov003_0223fd99_unk;
extern DuelTargetCallback func_ov003_0223fdbd_unk;
extern DuelTargetCallback func_ov003_0223fe21_unk;
extern DuelTargetCallback func_ov003_0223fe41_unk;
extern DuelTargetCallback func_ov003_0223fe65_unk;
extern DuelTargetCallback func_ov003_0223fe95_unk;
extern DuelTargetCallback func_ov003_0223fecd_unk;
extern DuelTargetCallback func_ov003_0223fef1_unk;
extern DuelTargetCallback func_ov003_0223ff2d_unk;
extern DuelTargetCallback func_ov003_0223ff71_unk;
extern DuelTargetCallback func_ov003_0223fff1_unk;
extern DuelTargetCallback func_ov003_0224000d_unk;
extern DuelTargetCallback func_ov003_02240049_unk;
extern DuelTargetCallback func_ov003_022400e5_unk;
extern DuelTargetCallback func_ov003_02240101_unk;
extern DuelTargetCallback func_ov003_02240125_unk;
extern DuelTargetCallback func_ov003_02240149_unk;
extern DuelTargetCallback func_ov003_02240195_unk;
extern DuelTargetCallback func_ov003_0224024d_unk;
extern DuelTargetCallback func_ov003_022402dd_unk;
extern DuelTargetCallback func_ov003_02240381_unk;
extern DuelTargetCallback func_ov003_022403a1_unk;
extern DuelTargetCallback func_ov003_02240419_unk;
extern DuelTargetCallback func_ov003_02240495_unk;
extern DuelTargetCallback func_ov003_022404b5_unk;
extern DuelTargetCallback func_ov003_02240551_unk;
extern DuelTargetCallback func_ov003_02240669_unk;
extern DuelTargetCallback func_ov003_022406dd_unk;
extern DuelTargetCallback func_ov003_02240729_unk;
extern DuelTargetCallback func_ov003_02240759_unk;
extern DuelTargetCallback func_ov003_022407a1_unk;
extern DuelTargetCallback func_ov003_022407cd_unk;
extern DuelTargetCallback func_ov003_022407f1_unk;
extern DuelTargetCallback func_ov003_02240835_unk;
extern DuelTargetCallback func_ov003_0224085d_unk;
extern DuelTargetCallback func_ov003_0224094d_unk;
extern DuelTargetCallback func_ov003_022409c9_unk;
extern DuelTargetCallback func_ov003_022409ed_unk;
extern DuelTargetCallback func_ov003_02240a21_unk;
extern DuelTargetCallback func_ov003_02240a71_unk;
extern DuelTargetCallback func_ov003_02240a95_unk;
extern DuelTargetCallback func_ov003_02240ac5_unk;
extern DuelTargetCallback func_ov003_02240afd_unk;
extern DuelTargetCallback func_ov003_02240cc9_unk;
extern DuelTargetCallback func_ov003_02240d35_unk;
extern DuelTargetCallback func_ov003_02240d59_unk;
extern DuelTargetCallback func_ov003_02240d7d_unk;
extern DuelTargetCallback func_ov003_02240dc5_unk;
extern DuelTargetCallback func_ov003_02240de5_unk;
extern DuelTargetCallback func_ov003_02240e29_unk;
extern DuelTargetCallback func_ov003_02240e99_unk;
extern DuelTargetCallback func_ov003_02240ed5_unk;
extern DuelTargetCallback func_ov003_02240ef5_unk;
extern DuelTargetCallback func_ov003_02240f4d_unk;
extern DuelTargetCallback func_ov003_02240f81_unk;
extern DuelTargetCallback func_ov003_02240f9d_unk;
extern DuelTargetCallback func_ov003_02240fd9_unk;
extern DuelTargetCallback func_ov003_02240ff5_unk;
extern DuelTargetCallback func_ov003_0224102d_unk;
extern DuelTargetCallback func_ov003_02241051_unk;
extern DuelTargetCallback func_ov003_02241089_unk;
extern DuelTargetCallback func_ov003_022410c9_unk;
extern DuelTargetCallback func_ov003_022410e5_unk;
extern DuelTargetCallback func_ov003_02241119_unk;
extern DuelTargetCallback func_ov003_0224113d_unk;
extern DuelTargetCallback func_ov003_0224115d_unk;
extern DuelTargetCallback func_ov003_022411a1_unk;
extern DuelTargetCallback func_ov003_02241201_unk;
extern DuelTargetCallback func_ov003_0224124d_unk;
extern DuelTargetCallback func_ov003_02241275_unk;
extern DuelTargetCallback func_ov003_022412ad_unk;
extern DuelTargetCallback func_ov003_022412e1_unk;
extern DuelTargetCallback func_ov003_022413d1_unk;
extern DuelTargetCallback func_ov003_02241471_unk;
extern DuelTargetCallback func_ov003_02241491_unk;
extern DuelTargetCallback func_ov003_02241519_unk;
extern DuelTargetCallback func_ov003_02241539_unk;
extern DuelTargetCallback func_ov003_0224158d_unk;
extern DuelTargetCallback func_ov003_022415dd_unk;
extern DuelTargetCallback func_ov003_02241605_unk;
extern DuelTargetCallback func_ov003_0224164d_unk;
extern DuelTargetCallback func_ov003_02241719_unk;
extern DuelTargetCallback func_ov003_02241739_unk;
extern DuelTargetCallback func_ov003_02241769_unk;
extern DuelTargetCallback func_ov003_022417c5_unk;
extern DuelTargetCallback func_ov003_022417ed_unk;
extern DuelTargetCallback func_ov003_02241815_unk;
extern DuelTargetCallback func_ov003_02241891_unk;
extern DuelTargetCallback func_ov003_022419e5_unk;
extern DuelTargetCallback func_ov003_02241a0d_unk;
extern DuelTargetCallback func_ov003_02241a39_unk;
extern DuelTargetCallback func_ov003_02241a81_unk;
extern DuelTargetCallback func_ov003_02241aad_unk;
extern DuelTargetCallback func_ov003_02241b0d_unk;
extern DuelTargetCallback func_ov003_02241b4d_unk;
extern DuelTargetCallback func_ov003_02241b85_unk;
extern DuelTargetCallback func_ov003_02241ba9_unk;
extern DuelTargetCallback func_ov003_02241bcd_unk;
extern DuelTargetCallback func_ov003_02241bf1_unk;
extern DuelTargetCallback func_ov003_02241c79_unk;
extern DuelTargetCallback func_ov003_02241cd5_unk;
extern DuelTargetCallback func_ov003_02241cf5_unk;
extern DuelTargetCallback func_ov003_02241d15_unk;
extern DuelTargetCallback func_ov003_02241dc9_unk;
extern DuelTargetCallback func_ov003_02241e01_unk;
extern DuelTargetCallback func_ov003_02241e35_unk;
extern DuelTargetCallback func_ov003_02241e59_unk;
extern DuelTargetCallback func_ov003_02241e7d_unk;
extern DuelTargetCallback func_ov003_02241ea5_unk;
extern DuelTargetCallback func_ov003_02241ec9_unk;
extern DuelTargetCallback func_ov003_02241f65_unk;
extern DuelTargetCallback func_ov003_02241f85_unk;
extern DuelTargetCallback func_ov003_02241fb1_unk;
extern DuelTargetCallback func_ov003_02241fd5_unk;
extern DuelTargetCallback func_ov003_02242021_unk;
extern DuelTargetCallback func_ov003_02242059_unk;
extern DuelTargetCallback func_ov003_022420dd_unk;
extern DuelTargetCallback func_ov003_02242105_unk;
extern DuelTargetCallback func_ov003_022421a1_unk;
extern DuelTargetCallback func_ov003_022421c9_unk;
extern DuelTargetCallback func_ov003_022421e5_unk;
extern DuelTargetCallback func_ov003_02242261_unk;
extern DuelTargetCallback func_ov003_02242371_unk;
extern DuelTargetCallback func_ov003_022423ad_unk;
extern DuelTargetCallback func_ov003_022423c9_unk;
extern DuelTargetCallback func_ov003_0224244d_unk;
extern DuelTargetCallback func_ov003_0224246d_unk;
extern DuelTargetCallback func_ov003_02242579_unk;
extern DuelTargetCallback func_ov003_0224263d_unk;
extern DuelTargetCallback func_ov003_0224265d_unk;
extern DuelTargetCallback func_ov003_0224268d_unk;
extern DuelTargetCallback func_ov003_022426dd_unk;
extern DuelTargetCallback func_ov003_02242705_unk;
extern DuelTargetCallback func_ov003_02242721_unk;
extern DuelTargetCallback func_ov003_02242779_unk;
extern DuelTargetCallback func_ov003_0224279d_unk;
extern DuelTargetCallback func_ov003_02242819_unk;
extern DuelTargetCallback func_ov003_02242889_unk;
extern DuelTargetCallback func_ov003_022428e5_unk;
extern DuelTargetCallback func_ov003_02242985_unk;
extern DuelTargetCallback func_ov003_022429a5_unk;
extern DuelTargetCallback func_ov003_022429d1_unk;
extern DuelTargetCallback func_ov003_02242a81_unk;
extern DuelTargetCallback func_ov003_02242b1d_unk;
extern DuelTargetCallback func_ov003_02242b3d_unk;
extern DuelTargetCallback func_ov003_02242b69_unk;
extern DuelTargetCallback func_ov003_02242bad_unk;
extern DuelTargetCallback func_ov003_02242bd1_unk;
extern DuelTargetCallback func_ov003_02242bf5_unk;
extern DuelTargetCallback func_ov003_02242c19_unk;
extern DuelTargetCallback func_ov003_02242c65_unk;
extern DuelTargetCallback func_ov003_02242c8d_unk;
extern DuelTargetCallback func_ov003_02242cad_unk;
extern DuelTargetCallback func_ov003_02242d45_unk;
extern DuelTargetCallback func_ov003_02242d6d_unk;
extern DuelTargetCallback func_ov003_02242db1_unk;
extern DuelTargetCallback func_ov003_02242dd5_unk;
extern DuelTargetCallback func_ov003_02242e41_unk;
extern DuelTargetCallback func_ov003_02242e61_unk;
extern DuelTargetCallback func_ov003_02242ee9_unk;
extern DuelTargetCallback func_ov003_02242f09_unk;
extern DuelTargetCallback func_ov003_02242f29_unk;
extern DuelTargetCallback func_ov003_02242f59_unk;
extern DuelTargetCallback func_ov003_02242fbd_unk;
extern DuelTargetCallback func_ov003_0224301d_unk;
extern DuelTargetCallback func_ov003_02243079_unk;
extern DuelTargetCallback func_ov003_022430a1_unk;
extern DuelTargetCallback func_ov003_022430c5_unk;
extern DuelTargetCallback func_ov003_02243145_unk;
extern DuelTargetCallback func_ov003_022431cd_unk;
extern DuelTargetCallback func_ov003_02243229_unk;
extern DuelTargetCallback func_ov003_02243285_unk;
extern DuelTargetCallback func_ov003_022432a9_unk;
extern DuelTargetCallback func_ov003_022432e1_unk;
extern DuelTargetCallback func_ov003_02243339_unk;
extern DuelTargetCallback func_ov003_0224346d_unk;
extern DuelTargetCallback func_ov003_022434f9_unk;
extern DuelTargetCallback func_ov003_02243541_unk;
extern DuelTargetCallback func_ov003_0224355d_unk;
extern DuelTargetCallback func_ov003_02243611_unk;
extern DuelTargetCallback func_ov003_02243669_unk;
extern DuelTargetCallback func_ov003_022436ad_unk;
extern DuelTargetCallback func_ov003_02243781_unk;
extern DuelTargetCallback func_ov003_022438c9_unk;
extern DuelTargetCallback func_ov003_022438f5_unk;
extern DuelTargetCallback func_ov003_02243a71_unk;
extern DuelTargetCallback func_ov003_02243a9d_unk;
extern DuelTargetCallback func_ov003_02243aa9_unk;

const DuelTargetRule gDuelTargetRules[] = {
    { 0x0D48, 67, func_ov003_0223cbed_unk, 0x00000004 },
    { 0x0D6B, -1, func_ov003_0223cd0d_unk, 0x00A00002 },
    { 0x0D6B, -1, func_ov003_0223cd69_unk, 0x00008002 },
    { 0x0D6B, -1, func_ov003_0223cda5_unk, 0x00000002 },
    { 0x0D70, -1, func_ov003_0223cdd9_unk, 0x00008002 },
    { 0x0DAD, -1, Duel_ListGraveyardTargets, 0x00890002 },
    { 0x0DB2, -1, func_ov003_0223ce09_unk, 0x00010002 },
    { 0x0DB4, -1, func_ov003_0223ce45_unk, 0x00010002 },
    { 0x0DBE, -1, func_ov003_0223ca51_unk, 0x00900002 },
    { 0x0DBF, -1, Duel_ListDeckTargets, 0x00000002 },
    { 0x0E06, -1, func_ov003_0223ce65_unk, 0x0000000E },
    { 0x0E12, -1, func_ov003_0223cf1d_unk, 0x00000002 },
    { 0x0E12, -1, Duel_ListDeckTargets, 0x0000000E },
    { 0x0E12, 71, func_ov003_0223caf5_unk, 0x0000000E },
    { 0x0E14, -1, func_ov003_0223cb65_unk, 0x00000002 },
    { 0x0E17, -1, func_ov003_0223ca51_unk, 0x00080002 },
    { 0x0E20, 3617, func_ov003_0223cf45_unk, 0x00000802 },
    { 0x0E21, 3618, func_ov003_0223cf45_unk, 0x00000802 },
    { 0x0E2A, 75, func_ov003_0223ca71_unk, 0x00000002 },
    { 0x0E2B, 75, func_ov003_0223cfe9_unk, 0x00000002 },
    { 0x0E2E, -1, func_ov003_0223d031_unk, 0x00000002 },
    { 0x0E32, -1, func_ov003_0223d059_unk, 0x00010002 },
    { 0x0E32, -1, func_ov003_0223d0a1_unk, 0x00000000 },
    { 0x0E34, -1, func_ov003_0223de25_unk, 0x00000802 },
    { 0x0E39, 69, func_ov003_0223cab5_unk, 0x00000002 },
    { 0x0E3A, -1, func_ov003_0223d075_unk, 0x00000802 },
    { 0x0E3C, -1, func_ov003_0223d0a1_unk, 0x00000000 },
    { 0x0E3D, -1, func_ov003_0223d1cd_unk, 0x0000000C },
    { 0x0E40, -1, func_ov003_0223d185_unk, 0x38210802 },
    { 0x0E41, 8653, func_ov003_0223e905_unk, 0x00010002 },
    { 0x0E42, -1, func_ov003_0223d1e9_unk, 0x00000802 },
    { 0x0E48, -1, Duel_ListGraveyardTargets, 0x00910002 },
    { 0x0E49, -1, func_ov003_0223f041_unk, 0x00000002 },
    { 0x0E4A, -1, func_ov003_0223f041_unk, 0x00000002 },
    { 0x0E4B, -1, func_ov003_0223f041_unk, 0x00000002 },
    { 0x0E66, -1, func_ov003_0223d075_unk, 0x0000000E },
    { 0x0E67, -1, func_ov003_0223d075_unk, 0x0000000E },
    { 0x0E68, -1, func_ov003_0223d075_unk, 0x0000000E },
    { 0x0E69, -1, func_ov003_0223d075_unk, 0x0000000E },
    { 0x0E6A, 92, func_ov003_0223caf5_unk, 0x00000002 },
    { 0x0E6B, 92, func_ov003_0223caf5_unk, 0x00000002 },
    { 0x0E6B, -1, func_ov003_0223d21d_unk, 0x00000802 },
    { 0x0E6C, 92, Duel_ListGraveyardArchetype, 0x00018002 },
    { 0x0E6E, -1, Duel_ListGraveyardTargets, 0x00010002 },
    { 0x0E75, -1, Duel_ListBanishableTargets, 0x38000002 },
    { 0x0E79, -1, func_ov003_02241471_unk, 0x00000004 },
    { 0x0E79, -1, func_ov003_02241471_unk, 0x00000008 },
    { 0x0E7D, -1, Duel_ListDeckTargets, 0x00000204 },
    { 0x0E7E, 3709, func_ov003_0223f345_unk, 0x0000000E },
    { 0x0E7F, -1, Duel_ListBanishableTargets, 0x79000002 },
    { 0x0E92, 7344, func_ov003_0223d245_unk, 0x00000802 },
    { 0x0E93, -1, func_ov003_0223d299_unk, 0x00000000 },
    { 0x0E94, -1, func_ov003_0223d299_unk, 0x00000000 },
    { 0x0E9B, -1, func_ov003_0223d075_unk, 0x00000802 },
    { 0x0E9C, -1, Duel_ListDeckTargets, 0x00000008 },
    { 0x0E9D, 3740, func_ov003_0223cf45_unk, 0x00000802 },
    { 0x0EA4, -1, func_ov003_0223d31d_unk, 0x00000000 },
    { 0x0EA8, -1, func_ov003_0223d4c5_unk, 0x00000802 },
    { 0x0EA8, -1, func_ov003_0223c939_unk, 0x00000002 },
    { 0x0EA9, -1, func_ov003_0223d4e5_unk, 0x00010002 },
    { 0x0EAD, 31, func_ov003_0223caf5_unk, 0x00000002 },
    { 0x0EAE, 31, func_ov003_0223caf5_unk, 0x00000002 },
    { 0x0EAF, 9, func_ov003_0223cab5_unk, 0x008C0002 },
    { 0x0EB0, -1, func_ov003_0223d501_unk, 0x00010002 },
    { 0x0EB5, 6563, func_ov003_0223d529_unk, 0x00010802 },
    { 0x0EB7, -1, func_ov003_0223cbb1_unk, 0x00010002 },
    { 0x0EB9, -1, func_ov003_0223d5b1_unk, 0x00000002 },
    { 0x0EBE, -1, func_ov003_0223d075_unk, 0x00000802 },
    { 0x0ECA, 52, Duel_ListGraveyardArchetype, 0x00000002 },
    { 0x0FB6, 5230, func_ov003_0223cf45_unk, 0x00000802 },
    { 0x0FD6, -1, Duel_ListDeckTargets, 0x00002002 },
    { 0x100C, -1, func_ov003_0223cbb1_unk, 0x00010008 },
    { 0x1051, 5, func_ov003_0223d5fd_unk, 0x0000000E },
    { 0x10E4, 4068, func_ov003_0223cf45_unk, 0x00000802 },
    { 0x1138, 4837, func_ov003_0223d61d_unk, 0x00000004 },
    { 0x114A, -1, func_ov003_0223d641_unk, 0x00000802 },
    { 0x114F, -1, func_ov003_0223d075_unk, 0x0000000E },
    { 0x1152, -1, func_ov003_0223cbb1_unk, 0x00010004 },
    { 0x11A0, -1, func_ov003_0223d65d_unk, 0x00000002 },
    { 0x11E4, 1500, func_ov003_0223d675_unk, 0x00000002 },
    { 0x1232, 4375, func_ov003_0223d075_unk, 0x00000802 },
    { 0x1293, 4753, func_ov003_0223d075_unk, 0x00000002 },
    { 0x1294, 4753, func_ov003_0223d529_unk, 0x00010802 },
    { 0x12A4, -1, func_ov003_0223ca51_unk, 0x50000002 },
    { 0x12A7, 4769, func_ov003_0223d699_unk, 0x0000000E },
    { 0x12CA, -1, func_ov003_0223ca51_unk, 0x08000002 },
    { 0x12D6, -1, Duel_ListGraveyardTargets, 0x90010002 },
    { 0x12DE, 4041, func_ov003_0223d075_unk, 0x00000802 },
    { 0x12E5, -1, func_ov003_0223d6c5_unk, 0x00000802 },
    { 0x12E5, -1, func_ov003_0223c939_unk, 0x00000002 },
    { 0x12EA, -1, func_ov003_0223d6e1_unk, 0x00010002 },
    { 0x12ED, -1, func_ov003_0223d6fd_unk, 0x00010002 },
    { 0x12F4, 5, func_ov003_0223d71d_unk, 0x0000000E },
    { 0x12F9, -1, func_ov003_0223d741_unk, 0x0001000E },
    { 0x1303, -1, func_ov003_0223d6c5_unk, 0x00000802 },
    { 0x1303, -1, func_ov003_0223c939_unk, 0x00000002 },
    { 0x1308, 4837, func_ov003_0223d075_unk, 0x00000004 },
    { 0x1315, -1, func_ov003_0223ca99_unk, 0x00002002 },
    { 0x132F, -1, Duel_ListDeckTargets, 0x0000000E },
    { 0x132F, 5, func_ov003_0223d71d_unk, 0x0000000E },
    { 0x1333, -1, func_ov003_0223ca99_unk, 0x05002002 },
    { 0x1334, 2, func_ov003_0223d761_unk, 0x00000002 },
    { 0x1335, -1, func_ov003_0223ca99_unk, 0x04002002 },
    { 0x1339, -1, func_ov003_0223d075_unk, 0x00000802 },
    { 0x133A, -1, func_ov003_0223d075_unk, 0x00001002 },
    { 0x133B, -1, func_ov003_0223d785_unk, 0x00010002 },
    { 0x133C, -1, func_ov003_0223ca99_unk, 0x01002002 },
    { 0x133E, -1, func_ov003_0223ca99_unk, 0x03002002 },
    { 0x133F, -1, func_ov003_0223ca99_unk, 0x06002002 },
    { 0x1341, -1, Duel_ListDeckTargets, 0x00000384 },
    { 0x1342, -1, func_ov003_0223ca99_unk, 0x02002002 },
    { 0x1359, -1, func_ov003_0223d7a5_unk, 0x00012002 },
    { 0x135B, -1, func_ov003_0223d7c1_unk, 0x00900002 },
    { 0x1362, -1, func_ov003_0223d7fd_unk, 0x0000000C },
    { 0x1365, -1, func_ov003_0223d819_unk, 0x00010002 },
    { 0x1366, -1, Duel_ListGraveyardTargets, 0x00010002 },
    { 0x136A, -1, func_ov003_0223d075_unk, 0x00001002 },
    { 0x1379, -1, func_ov003_0223d4e5_unk, 0x00010004 },
    { 0x137C, -1, func_ov003_0223d835_unk, 0x00000000 },
    { 0x137D, -1, Duel_ListGraveyardTargets, 0x00010002 },
    { 0x138A, -1, func_ov003_0223d501_unk, 0x00010002 },
    { 0x139D, 4068, func_ov003_0223d075_unk, 0x0000000E },
    { 0x13A1, -1, func_ov003_0223ca99_unk, 0x008C0002 },
    { 0x13ED, -1, func_ov003_0223d8a5_unk, 0x00000000 },
    { 0x13F5, -1, func_ov003_0223d8d1_unk, 0x00000002 },
    { 0x13FE, -1, func_ov003_0223d8ed_unk, 0x00000000 },
    { 0x140B, -1, func_ov003_0223d995_unk, 0x50000002 },
    { 0x143D, -1, func_ov003_0223d9b9_unk, 0x00000802 },
    { 0x1445, -1, func_ov003_0223d9d9_unk, 0x0000000E },
    { 0x1446, -1, Duel_ListGraveyardTargets, 0x58010002 },
    { 0x1449, -1, func_ov003_0223d8d1_unk, 0x00000002 },
    { 0x144C, -1, func_ov003_0223d8d1_unk, 0x00000002 },
    { 0x1452, -1, func_ov003_0223da09_unk, 0x00000004 },
    { 0x1457, -1, func_ov003_0223d8d1_unk, 0x00000002 },
    { 0x1466, -1, Duel_ListBanishableTargets, 0x18000002 },
    { 0x1468, -1, func_ov003_0223da25_unk, 0x0000000E },
    { 0x146E, -1, Duel_ListDeckTargets, 0x00000004 },
    { 0x146F, -1, func_ov003_0223da5d_unk, 0x00000002 },
    { 0x1474, -1, Duel_ListDeckTargets, 0x00000002 },
    { 0x1476, 4385, func_ov003_0223daa5_unk, 0x00000802 },
    { 0x1480, -1, func_ov003_0223d6fd_unk, 0x00010002 },
    { 0x1481, -1, func_ov003_0223d641_unk, 0x00000802 },
    { 0x1482, -1, Duel_ListBanishableTargets, 0x00000002 },
    { 0x1483, -1, Duel_ListBanishableTargets, 0x01000002 },
    { 0x1484, -1, Duel_ListBanishableTargets, 0x04000002 },
    { 0x1485, -1, Duel_ListBanishableTargets, 0x03000002 },
    { 0x1486, -1, Duel_ListBanishableTargets, 0x05000002 },
    { 0x1487, -1, Duel_ListBanishableTargets, 0x06000002 },
    { 0x1488, -1, Duel_ListGraveyardTargets, 0x00010002 },
    { 0x148B, -1, func_ov003_0223dad5_unk, 0x00000000 },
    { 0x1490, -1, Duel_ListBanishableTargets, 0x00000002 },
    { 0x149C, -1, func_ov003_0223d6c5_unk, 0x00000802 },
    { 0x149C, -1, func_ov003_0223c939_unk, 0x00000002 },
    { 0x149E, -1, func_ov003_0223db25_unk, 0x00010002 },
    { 0x14A7, -1, func_ov003_0223db41_unk, 0x00000000 },
    { 0x14B3, -1, func_ov003_0223dc39_unk, 0x00000002 },
    { 0x14BA, -1, func_ov003_0223d075_unk, 0x00000802 },
    { 0x14C1, -1, func_ov003_0223dcb1_unk, 0x00000000 },
    { 0x14C2, -1, func_ov003_0223d6fd_unk, 0x00010002 },
    { 0x14C4, -1, Duel_ListDeckTargets, 0x78900002 },
    { 0x14C6, -1, func_ov003_0223ca51_unk, 0x00900002 },
    { 0x14D0, -1, Duel_ListDeckTargets, 0x78900002 },
    { 0x14D2, -1, func_ov003_0223cbb1_unk, 0x78010002 },
    { 0x14D7, -1, func_ov003_0223cb65_unk, 0x08000002 },
    { 0x14DD, -1, func_ov003_0223d075_unk, 0x00000802 },
    { 0x14E7, -1, func_ov003_0223d4e5_unk, 0x0001000E },
    { 0x14EA, -1, func_ov003_0223cbb1_unk, 0x00010004 },
    { 0x14EE, -1, Duel_ListDeckTargets, 0x00000004 },
    { 0x14EF, -1, func_ov003_0223cbb1_unk, 0x0001000E },
    { 0x14F6, -1, func_ov003_0223dddd_unk, 0x88000002 },
    { 0x14F7, -1, func_ov003_0223de05_unk, 0x00010002 },
    { 0x14FD, 1, func_ov003_0223d5fd_unk, 0x0000000E },
    { 0x1507, 5384, func_ov003_0223de25_unk, 0x00000802 },
    { 0x1508, 5383, func_ov003_0223de25_unk, 0x00000802 },
    { 0x1515, -1, func_ov003_0223d6fd_unk, 0x0001000E },
    { 0x151E, -1, func_ov003_0223ca99_unk, 0x00000002 },
    { 0x1522, -1, Duel_ListDeckTargets, 0x00000002 },
    { 0x1522, -1, Duel_ListDeckTargets, 0x00000004 },
    { 0x1522, -1, Duel_ListDeckTargets, 0x00000008 },
    { 0x1529, 5428, func_ov003_0223cf45_unk, 0x00000802 },
    { 0x152F, 2000, func_ov003_0223de51_unk, 0x10000002 },
    { 0x1531, -1, Duel_ListDeckTargets, 0x00000004 },
    { 0x1534, -1, Duel_ListGraveyardTargets, 0x10010002 },
    { 0x1536, -1, Duel_ListGraveyardTargets, 0x10010002 },
    { 0x1536, -1, func_ov003_0223d6fd_unk, 0x00010002 },
    { 0x153B, -1, func_ov003_0223ca51_unk, 0x10000002 },
    { 0x1547, -1, func_ov003_0223de75_unk, 0x00000000 },
    { 0x1549, -1, func_ov003_0223e165_unk, 0x0001000E },
    { 0x1562, 0, func_ov003_0223caf5_unk, 0x0000000E },
    { 0x156A, -1, Duel_ListGraveyardTargets, 0x18010002 },
    { 0x156D, -1, Duel_ListGraveyardTargets, 0x68010022 },
    { 0x1572, -1, func_ov003_0223ca51_unk, 0x02900002 },
    { 0x1579, -1, func_ov003_0223ca51_unk, 0x00100002 },
    { 0x157A, -1, func_ov003_0223d031_unk, 0x00000002 },
    { 0x1585, 2, func_ov003_0223cab5_unk, 0x00002002 },
    { 0x158B, 2, Duel_ListGraveyardArchetype, 0x00010002 },
    { 0x1590, -1, Duel_ListDeckTargets, 0x00000008 },
    { 0x1593, -1, Duel_ListDeckTargets, 0x00000184 },
    { 0x159C, -1, Duel_ListDeckTargets, 0x0000000E },
    { 0x15A1, -1, Duel_ListDeckTargets, 0x00000184 },
    { 0x15A3, -1, func_ov003_0223e185_unk, 0x00000802 },
    { 0x15AC, 2, Duel_ListGraveyardArchetype, 0x00010002 },
    { 0x15B5, -1, func_ov003_0223ca99_unk, 0x00100002 },
    { 0x15B6, 5559, func_ov003_0223d075_unk, 0x00000802 },
    { 0x15B9, 1200, func_ov003_0223d675_unk, 0x10000002 },
    { 0x15BC, -1, Duel_ListBanishableTargets, 0x03000002 },
    { 0x15D0, 5585, func_ov003_0223daa5_unk, 0x00000802 },
    { 0x15D4, 5589, func_ov003_0223daa5_unk, 0x00000802 },
    { 0x15DD, -1, func_ov003_0223d6fd_unk, 0x0000000E },
    { 0x15E0, 4007, func_ov003_0223cf45_unk, 0x00000802 },
    { 0x15E2, 8, func_ov003_0223e1a9_unk, 0x00900002 },
    { 0x15E6, -1, func_ov003_0223e1d1_unk, 0x00010002 },
    { 0x15ED, -1, func_ov003_0223ca51_unk, 0x001C0002 },
    { 0x15FD, -1, func_ov003_0223e1ed_unk, 0x00000000 },
    { 0x1610, 4983, func_ov003_0223e2c9_unk, 0x00000802 },
    { 0x1611, 4041, func_ov003_0223e2c9_unk, 0x00000802 },
    { 0x1612, -1, func_ov003_0223e31d_unk, 0x90880002 },
    { 0x1616, -1, func_ov003_0223e339_unk, 0x00010004 },
    { 0x1619, -1, func_ov003_0223d641_unk, 0x00980802 },
    { 0x1626, -1, func_ov003_0223d075_unk, 0x0000000E },
    { 0x1628, 1, func_ov003_0223d71d_unk, 0x0000000E },
    { 0x1629, 4983, func_ov003_0223e351_unk, 0x0000000E },
    { 0x162C, 3, func_ov003_0223d5fd_unk, 0x0000000E },
    { 0x1630, -1, func_ov003_0223cbb1_unk, 0x00010004 },
    { 0x1631, 4041, func_ov003_0223d529_unk, 0x00010802 },
    { 0x1638, -1, func_ov003_0223cbb1_unk, 0x00010004 },
    { 0x1642, 5699, func_ov003_0223cf45_unk, 0x00000802 },
    { 0x1647, 3, func_ov003_0223caf5_unk, 0x0000000E },
    { 0x164A, -1, func_ov003_0223e3f9_unk, 0x00010204 },
    { 0x1656, 1, func_ov003_0223d71d_unk, 0x0000000E },
    { 0x165A, 5700, func_ov003_0223cf45_unk, 0x00000802 },
    { 0x165B, 5701, func_ov003_0223daa5_unk, 0x00000802 },
    { 0x1664, -1, func_ov003_0223cbb1_unk, 0x00010204 },
    { 0x166B, -1, Duel_ListDeckTargets, 0x00000204 },
    { 0x1678, -1, func_ov003_0223ca51_unk, 0x90000002 },
    { 0x167D, 5756, func_ov003_0223e2c9_unk, 0x00000802 },
    { 0x167E, 4041, func_ov003_0223cf45_unk, 0x00000802 },
    { 0x1686, 4, func_ov003_0223caf5_unk, 0x0000000E },
    { 0x1686, 4, func_ov003_0223cbc9_unk, 0x0001000E },
    { 0x1689, -1, Duel_ListDeckTargets, 0x00000204 },
    { 0x169F, 1, func_ov003_0223e421_unk, 0x00000002 },
    { 0x16A4, 1, Duel_ListGraveyardArchetype, 0x00010002 },
    { 0x16A8, -1, func_ov003_0223cbb1_unk, 0x01010002 },
    { 0x16B9, -1, Duel_ListBanishableTargets, 0x02000002 },
    { 0x16BC, -1, func_ov003_0223e3f9_unk, 0x00010204 },
    { 0x16C0, -1, Duel_ListBanishableTargets, 0x01000002 },
    { 0x16C1, -1, func_ov003_0223cb19_unk, 0x00000402 },
    { 0x16C2, -1, func_ov003_0223e461_unk, 0x00010002 },
    { 0x16C4, -1, Duel_ListBanishableTargets, 0x00000004 },
    { 0x16C5, -1, Duel_ListBanishableTargets, 0x04000002 },
    { 0x16C6, -1, Duel_ListBanishableTargets, 0x03000002 },
    { 0x16C7, -1, Duel_ListBanishableTargets, 0x05000002 },
    { 0x16C8, -1, Duel_ListBanishableTargets, 0x06000002 },
    { 0x16C9, -1, Duel_ListBanishableTargets, 0x01000002 },
    { 0x16C9, -1, Duel_ListBanishableTargets, 0x02000002 },
    { 0x16CB, -1, Duel_ListBanishableTargets, 0x01000002 },
    { 0x16CB, -1, Duel_ListBanishableTargets, 0x02000002 },
    { 0x16CD, -1, func_ov003_0223e481_unk, 0x00000000 },
    { 0x16D5, -1, func_ov003_0223cbb1_unk, 0x0001000C },
    { 0x16D6, -1, func_ov003_0223e5b9_unk, 0x0001000E },
    { 0x16D8, -1, func_ov003_0223e5d1_unk, 0x00010002 },
    { 0x16E4, -1, Duel_ListBanishableTargets, 0x01000002 },
    { 0x16E4, -1, Duel_ListBanishableTargets, 0x02000002 },
    { 0x16F6, -1, func_ov003_0223ca51_unk, 0x20000002 },
    { 0x16F8, -1, func_ov003_0223cbb1_unk, 0x00010004 },
    { 0x16FD, -1, func_ov003_0223daa5_unk, 0x00000802 },
    { 0x170C, -1, func_ov003_0223e615_unk, 0x00000006 },
    { 0x1712, -1, func_ov003_0223e5d1_unk, 0x00000002 },
    { 0x1713, 5880, func_ov003_0223e2c9_unk, 0x00000802 },
    { 0x1714, -1, func_ov003_0223cbb1_unk, 0x03012002 },
    { 0x1715, -1, func_ov003_0223ca51_unk, 0x48000002 },
    { 0x1717, -1, func_ov003_0223e631_unk, 0x50000002 },
    { 0x1726, -1, func_ov003_0223e649_unk, 0x00000000 },
    { 0x1727, -1, func_ov003_0223cb65_unk, 0x03000002 },
    { 0x1741, 5949, func_ov003_0223cf45_unk, 0x00000802 },
    { 0x1745, -1, func_ov003_0223e3f9_unk, 0x00010204 },
    { 0x1746, -1, Duel_ListDeckTargets, 0x00000002 },
    { 0x1746, -1, Duel_ListDeckTargets, 0x00000004 },
    { 0x1746, -1, Duel_ListDeckTargets, 0x00000008 },
    { 0x1748, 4844, func_ov003_0223e739_unk, 0x0000000E },
    { 0x1754, -1, func_ov003_0223cb65_unk, 0x06000002 },
    { 0x1758, -1, func_ov003_0223cb65_unk, 0x01000002 },
    { 0x1764, -1, func_ov003_0223cb65_unk, 0x01000002 },
    { 0x1768, -1, func_ov003_0223e769_unk, 0x00000002 },
    { 0x1769, -1, func_ov003_0223cbb1_unk, 0x01000002 },
    { 0x1788, -1, func_ov003_0223e7c1_unk, 0x10890002 },
    { 0x178A, -1, func_ov003_0223cbb1_unk, 0x00010008 },
    { 0x178C, -1, func_ov003_0223cbb1_unk, 0x00010284 },
    { 0x1795, -1, func_ov003_0223e7c1_unk, 0x008D0002 },
    { 0x1796, 0, func_ov003_0223d761_unk, 0x008C0002 },
    { 0x179A, -1, func_ov003_0223e165_unk, 0x00014002 },
    { 0x17A2, -1, func_ov003_0223cbb1_unk, 0x00014002 },
    { 0x17AF, 6024, func_ov003_0223cf45_unk, 0x00000802 },
    { 0x17AF, -1, func_ov003_0223da25_unk, 0x0000000E },
    { 0x17B2, 0, func_ov003_0223e7e1_unk, 0x00880002 },
    { 0x17B7, -1, func_ov003_0223de05_unk, 0x00010002 },
    { 0x17BE, -1, func_ov003_0223e5d1_unk, 0x00000002 },
    { 0x17C3, -1, func_ov003_0223ca51_unk, 0x00100002 },
    { 0x17C5, 0, func_ov003_0223cf45_unk, 0x00000802 },
    { 0x17C9, 0, func_ov003_0223cf45_unk, 0x00000802 },
    { 0x17D1, 6178, func_ov003_0223cf45_unk, 0x00000802 },
    { 0x17D2, 6099, func_ov003_0223cf45_unk, 0x00000802 },
    { 0x17D3, 6100, func_ov003_0223cf45_unk, 0x00000802 },
    { 0x17D5, 6102, func_ov003_0223cf45_unk, 0x00000802 },
    { 0x17D7, 6104, func_ov003_0223cf45_unk, 0x00000802 },
    { 0x17D8, 6179, func_ov003_0223cf45_unk, 0x00000802 },
    { 0x17D9, 6106, func_ov003_0223cf45_unk, 0x00000802 },
    { 0x17DA, 6107, func_ov003_0223cf45_unk, 0x00000802 },
    { 0x17DD, 4088, func_ov003_0223daa5_unk, 0x00000802 },
    { 0x17E5, -1, func_ov003_0223ca99_unk, 0x50002002 },
    { 0x17E6, -1, func_ov003_0223ca99_unk, 0x08002002 },
    { 0x17F1, -1, func_ov003_0223e805_unk, 0x00010002 },
    { 0x17F4, -1, func_ov003_0223e821_unk, 0x00000002 },
    { 0x17F5, -1, func_ov003_0223cf45_unk, 0x00000802 },
    { 0x17F7, 7, func_ov003_0223cbc9_unk, 0x00010002 },
    { 0x17F8, -1, func_ov003_0223ca51_unk, 0x00100402 },
    { 0x17F9, -1, func_ov003_0223e871_unk, 0x03000002 },
    { 0x1807, 6155, func_ov003_0223d075_unk, 0x00000002 },
    { 0x180B, 6156, func_ov003_0223d075_unk, 0x00000002 },
    { 0x180C, 6151, func_ov003_0223d075_unk, 0x00000002 },
    { 0x1811, -1, Duel_ListDeckTargets, 0x0000000E },
    { 0x1812, 6164, func_ov003_0223cf45_unk, 0x00000802 },
    { 0x1814, 6166, func_ov003_0223cf45_unk, 0x00000802 },
    { 0x1817, 6170, func_ov003_0223cf45_unk, 0x00000802 },
    { 0x1818, 2000, func_ov003_0223e8d9_unk, 0x90000002 },
    { 0x1820, -1, Duel_ListGraveyardTargets, 0x00010002 },
    { 0x1821, 6176, func_ov003_0223daa5_unk, 0x00000802 },
    { 0x1822, 6238, func_ov003_0223cf45_unk, 0x00000802 },
    { 0x183C, -1, func_ov003_0223d6fd_unk, 0x00010002 },
    { 0x183D, 6018, func_ov003_0223e905_unk, 0x00000002 },
    { 0x1845, -1, func_ov003_0223cbb1_unk, 0x00010002 },
    { 0x1847, -1, func_ov003_0223ce65_unk, 0x005C0002 },
    { 0x184C, 3, func_ov003_0223d5fd_unk, 0x0000000E },
    { 0x185D, 6236, func_ov003_0223cf45_unk, 0x00000802 },
    { 0x185E, 6319, func_ov003_0223cf45_unk, 0x00000802 },
    { 0x1864, -1, func_ov003_0223cbb1_unk, 0x58010002 },
    { 0x1867, -1, func_ov003_0223d075_unk, 0x00000802 },
    { 0x1870, -1, func_ov003_0223e931_unk, 0x00000000 },
    { 0x1871, -1, func_ov003_0223e931_unk, 0x00000000 },
    { 0x1872, -1, func_ov003_0223e931_unk, 0x00000000 },
    { 0x1876, -1, func_ov003_0223ca99_unk, 0x588C0002 },
    { 0x1879, -1, func_ov003_0223ca51_unk, 0x08000002 },
    { 0x187A, -1, func_ov003_0223cbb1_unk, 0x0001000E },
    { 0x187E, 6251, func_ov003_0223cf45_unk, 0x00000802 },
    { 0x187F, -1, func_ov003_0223ea5d_unk, 0x00000000 },
    { 0x1880, 2, func_ov003_0223eb09_unk, 0x00010002 },
    { 0x1881, 3, func_ov003_0223eb09_unk, 0x00010002 },
    { 0x1889, -1, func_ov003_0223eb2d_unk, 0x58000002 },
    { 0x1895, -1, func_ov003_0223eb89_unk, 0x10480002 },
    { 0x1895, -1, func_ov003_0223eba9_unk, 0x10010002 },
    { 0x189A, 4007, func_ov003_0223daa5_unk, 0x00000802 },
    { 0x189E, 19, func_ov003_0223ca71_unk, 0x00000022 },
    { 0x189F, 6307, func_ov003_0223d075_unk, 0x00000002 },
    { 0x18A3, 6308, func_ov003_0223cf45_unk, 0x00000802 },
    { 0x18A4, -1, func_ov003_0223d501_unk, 0x00010002 },
    { 0x18B4, -1, Duel_ListBanishableTargets, 0x30000002 },
    { 0x18C5, -1, func_ov003_0223ec19_unk, 0x00000002 },
    { 0x18CB, -1, func_ov003_0223ec41_unk, 0x00000000 },
    { 0x18CC, 14, Duel_ListGraveyardArchetype, 0x00010002 },
    { 0x18D4, 8, func_ov003_0223ecb1_unk, 0x00900002 },
    { 0x18D9, -1, func_ov003_0223eced_unk, 0x00000002 },
    { 0x18DA, -1, Duel_ListDeckTargets, 0x30000002 },
    { 0x18E0, -1, Duel_ListBanishableTargets, 0x04000002 },
    { 0x18F4, -1, func_ov003_0223ca99_unk, 0x38002002 },
    { 0x18F7, 8, func_ov003_0223cbc9_unk, 0x0001000E },
    { 0x18F8, -1, Duel_ListBanishableTargets, 0x0000000E },
    { 0x18FE, -1, func_ov003_0223d6c5_unk, 0x38000802 },
    { 0x18FE, -1, func_ov003_0223c939_unk, 0x00000002 },
    { 0x1900, -1, func_ov003_0223ca99_unk, 0x00100002 },
    { 0x1907, 6406, func_ov003_0223cf45_unk, 0x00000802 },
    { 0x1908, 8, func_ov003_0223ca71_unk, 0x00000002 },
    { 0x190A, -1, Duel_ListGraveyardTargets, 0x00010002 },
    { 0x1918, 0, func_ov003_0223cf45_unk, 0x00000802 },
    { 0x1919, -1, func_ov003_0223d075_unk, 0x0000000E },
    { 0x191E, -1, func_ov003_0223e5d1_unk, 0x00010002 },
    { 0x191F, -1, func_ov003_0223dad5_unk, 0x00000000 },
    { 0x1920, 8, func_ov003_0223ed09_unk, 0x00000802 },
    { 0x1920, -1, func_ov003_0223c939_unk, 0x00000002 },
    { 0x1921, -1, func_ov003_0223d6c5_unk, 0x08000802 },
    { 0x1921, -1, func_ov003_0223c939_unk, 0x00000002 },
    { 0x1927, -1, func_ov003_0223ed2d_unk, 0x05910002 },
    { 0x192B, -1, func_ov003_0223eb2d_unk, 0x00000002 },
    { 0x1935, -1, func_ov003_0223edf5_unk, 0x00010088 },
    { 0x1938, -1, func_ov003_0223ee25_unk, 0x00000000 },
    { 0x1939, -1, func_ov003_0223ca99_unk, 0x7D002002 },
    { 0x193A, -1, Duel_ListBanishableTargets, 0x78000002 },
    { 0x1944, 7, func_ov003_0223ef09_unk, 0x00010802 },
    { 0x194F, -1, func_ov003_0223d075_unk, 0x00000802 },
    { 0x1951, -1, func_ov003_0223d501_unk, 0x00010002 },
    { 0x195C, 6481, func_ov003_0223e2c9_unk, 0x00000802 },
    { 0x196A, 15, func_ov003_0223caf5_unk, 0x00900002 },
    { 0x196F, -1, func_ov003_0223cbb1_unk, 0x00010002 },
    { 0x1971, -1, func_ov003_0223d8ed_unk, 0x00000000 },
    { 0x1972, 16, func_ov003_0223cab5_unk, 0x00000002 },
    { 0x1973, 15, Duel_ListGraveyardArchetype, 0x00010002 },
    { 0x1974, 15, func_ov003_0223cbc9_unk, 0x00010002 },
    { 0x1978, -1, func_ov003_0223d031_unk, 0x00000002 },
    { 0x1979, -1, func_ov003_0223ef2d_unk, 0x00000000 },
    { 0x197C, -1, func_ov003_0223cb65_unk, 0x00000204 },
    { 0x197C, -1, func_ov003_0223f00d_unk, 0x00010002 },
    { 0x198D, -1, func_ov003_0223f035_unk, 0x00000000 },
    { 0x198E, -1, func_ov003_0223f041_unk, 0x00000002 },
    { 0x1990, -1, Duel_ListGraveyardTargets, 0x00010002 },
    { 0x1996, -1, func_ov003_0223d6fd_unk, 0x00010004 },
    { 0x19A7, -1, func_ov003_0223d075_unk, 0x00000802 },
    { 0x19AC, -1, func_ov003_0223ca51_unk, 0x38880002 },
    { 0x19AD, -1, func_ov003_0223f091_unk, 0x00000000 },
    { 0x19AE, -1, func_ov003_0223f295_unk, 0x00000004 },
    { 0x19B1, 6569, func_ov003_0223e2c9_unk, 0x00000802 },
    { 0x19B5, 6568, func_ov003_0223cf45_unk, 0x00000802 },
    { 0x19B6, -1, func_ov003_0223e8d9_unk, 0x00000002 },
    { 0x19C0, -1, func_ov003_0223d6fd_unk, 0x0001000E },
    { 0x19C5, -1, Duel_ListDeckTargets, 0x50002002 },
    { 0x19CA, -1, Duel_ListBanishableTargets, 0x50000002 },
    { 0x19D7, -1, func_ov003_0223f2c5_unk, 0x00000000 },
    { 0x19D8, 6605, func_ov003_0223cf45_unk, 0x00000802 },
    { 0x19D8, 6606, func_ov003_0223cf45_unk, 0x00000802 },
    { 0x19DC, -1, func_ov003_0223d699_unk, 0x0000000E },
    { 0x19DD, -1, func_ov003_0223d699_unk, 0x0000000E },
    { 0x19EC, 4064, func_ov003_0223f345_unk, 0x00000002 },
    { 0x19F4, -1, func_ov003_0223f3c5_unk, 0x00000002 },
    { 0x1A03, -1, func_ov003_0223f3e1_unk, 0x00000000 },
    { 0x1A05, DREADMASTER_ARCHETYPE, Duel_ListGraveyardArchetype, 0x00000002 },
    { 0x1A0C, 6661, func_ov003_0223cf45_unk, 0x00000802 },
    { 0x1A10, 8, func_ov003_0223caf5_unk, 0x00000002 },
    { 0x1A12, 8, func_ov003_0223f485_unk, 0x00010002 },
    { 0x1A13, -1, func_ov003_0223f4d5_unk, 0x00000002 },
    { 0x1A16, 9, func_ov003_0223e421_unk, 0x00000002 },
    { 0x1A17, 9, func_ov003_0223ecb1_unk, 0x00900002 },
    { 0x1A1A, 6646, func_ov003_0223cf45_unk, 0x00000802 },
    { 0x1A24, -1, func_ov003_0223cb65_unk, 0x88000002 },
    { 0x1A25, -1, func_ov003_0223cb65_unk, 0x88000002 },
    { 0x1A26, -1, func_ov003_0223db25_unk, 0x88000002 },
    { 0x1A2B, -1, func_ov003_0223ca51_unk, 0x05000002 },
    { 0x1A2C, -1, func_ov003_0223ca51_unk, 0x03000002 },
    { 0x1A2D, -1, func_ov003_0223ca51_unk, 0x04000002 },
    { 0x1A2E, -1, func_ov003_0223ca51_unk, 0x06000002 },
    { 0x1A31, -1, func_ov003_0223ca51_unk, 0x88000002 },
    { 0x1A36, -1, func_ov003_0223e5d1_unk, 0x88010002 },
    { 0x1A42, 4068, func_ov003_0223e905_unk, 0x00000002 },
    { 0x1A48, 4837, func_ov003_0223e351_unk, 0x0000000E },
    { 0x1A4D, 27, func_ov003_0223f4f5_unk, 0x00010002 },
    { 0x1A4F, 21, func_ov003_0223cbc9_unk, 0x00010022 },
    { 0x1A5C, 22, func_ov003_0223ed09_unk, 0x00000802 },
    { 0x1A5C, -1, func_ov003_0223c939_unk, 0x00000002 },
    { 0x1A5D, 21, func_ov003_0223ca71_unk, 0x38900002 },
    { 0x1A61, -1, func_ov003_0223f575_unk, 0x00000000 },
    { 0x1A64, ARCHETYPE_DESTINY_HERO, Duel_ListGraveyardArchetype, 0x00010022 },
    { 0x1A6A, 9, func_ov003_0223ca71_unk, 0x00900002 },
    { 0x1A6B, 9, func_ov003_0223f611_unk, 0x00000002 },
    { 0x1A6C, 6768, func_ov003_0223cf45_unk, 0x00000802 },
    { 0x1A76, -1, func_ov003_0223cf45_unk, 0x00000802 },
    { 0x1A7B, 8, func_ov003_0223ca71_unk, 0x00000002 },
    { 0x1A7C, 23, func_ov003_0223ca71_unk, 0x00000002 },
    { 0x1A7D, -1, func_ov003_0223f655_unk, 0x00000304 },
    { 0x1A7E, -1, func_ov003_0223d6c5_unk, 0x00000802 },
    { 0x1A7E, -1, func_ov003_0223c939_unk, 0x00000002 },
    { 0x1A7F, -1, func_ov003_0223d6c5_unk, 0x3A000802 },
    { 0x1A7F, -1, func_ov003_0223c939_unk, 0x00000002 },
    { 0x1A80, 27, func_ov003_0223caf5_unk, 0x00000002 },
    { 0x1A81, 8, func_ov003_0223ca71_unk, 0x00900002 },
    { 0x1A8D, -1, func_ov003_0223f67d_unk, 0x48000002 },
    { 0x1A8F, -1, func_ov003_0223ca99_unk, 0x48900002 },
    { 0x1A97, 25, func_ov003_0223caf5_unk, 0x0000000E },
    { 0x1A98, 25, func_ov003_0223f6a9_unk, 0x00000002 },
    { 0x1A9B, -1, Duel_ListGraveyardTargets, 0x48010002 },
    { 0x1AA1, -1, func_ov003_0223ca51_unk, 0x48000002 },
    { 0x1AA2, -1, Duel_ListBanishableTargets, 0x48000002 },
    { 0x1AA5, -1, Duel_ListGraveyardTargets, 0x00010002 },
    { 0x1AA9, -1, func_ov003_0223cbb1_unk, 0x48010002 },
    { 0x1AAE, -1, func_ov003_0223cbb1_unk, 0x088D0002 },
    { 0x1AAF, -1, func_ov003_0223cbb1_unk, 0x088D0002 },
    { 0x1AB0, -1, func_ov003_0223cbb1_unk, 0x088D0002 },
    { 0x1AB1, -1, func_ov003_0223cbb1_unk, 0x08010002 },
    { 0x1ABE, -1, func_ov003_0223cbb1_unk, 0x00010004 },
    { 0x1ACB, 6854, func_ov003_0223daa5_unk, 0x00000802 },
    { 0x1AD1, 6866, func_ov003_0223cf45_unk, 0x00000802 },
    { 0x1AD6, 6871, func_ov003_0223cf45_unk, 0x00000802 },
    { 0x1AD7, 6872, func_ov003_0223cf45_unk, 0x00000802 },
    { 0x1ADC, 6877, func_ov003_0223cf45_unk, 0x00000802 },
    { 0x1ADD, 6878, func_ov003_0223cf45_unk, 0x00000802 },
    { 0x1AF4, -1, func_ov003_0223f6d9_unk, 0x00000000 },
    { 0x1AF5, -1, func_ov003_0223f761_unk, 0x00940802 },
    { 0x1AF9, -1, func_ov003_0223d6e1_unk, 0x00010002 },
    { 0x1AFB, -1, func_ov003_0223f7a1_unk, 0x00000802 },
    { 0x1B01, -1, func_ov003_0223f7f9_unk, 0x00000000 },
    { 0x1B17, 17, func_ov003_0223cbc9_unk, 0x00010002 },
    { 0x1B1D, -1, func_ov003_0223f8c9_unk, 0x00010002 },
    { 0x1B1F, 8, func_ov003_0223caf5_unk, 0x00000002 },
    { 0x1B22, -1, func_ov003_0223f8e5_unk, 0x00010002 },
    { 0x1B25, -1, func_ov003_0223d075_unk, 0x00000802 },
    { 0x1B26, 9, func_ov003_0223cb39_unk, 0x0000000E },
    { 0x1B27, -1, func_ov003_0223f98d_unk, 0x00490002 },
    { 0x1B27, 9, func_ov003_0223f9a9_unk, 0x00000002 },
    { 0x1B3A, 30, func_ov003_0223cab5_unk, 0x008C0002 },
    { 0x1B44, -1, func_ov003_0223d6fd_unk, 0x0001000E },
    { 0x1B50, -1, func_ov003_0223f9dd_unk, 0x00010002 },
    { 0x1B53, -1, func_ov003_0223ca51_unk, 0x00540402 },
    { 0x1B54, -1, func_ov003_0223f9f9_unk, 0x00000000 },
    { 0x1B59, -1, func_ov003_0223cb19_unk, 0x0000000E },
    { 0x1B5C, 8, func_ov003_0223fb11_unk, 0x00010002 },
    { 0x1B5F, 30, Duel_ListGraveyardArchetype, 0x00010002 },
    { 0x1B62, -1, func_ov003_0223fb39_unk, 0x0001000E },
    { 0x1B65, -1, func_ov003_0223de05_unk, 0x00010002 },
    { 0x1B88, -1, func_ov003_0223cbb1_unk, 0x00010108 },
    { 0x1B8A, -1, func_ov003_0223fb55_unk, 0x89002002 },
    { 0x1B92, 8, func_ov003_0223fba1_unk, 0x00010002 },
    { 0x1B98, -1, func_ov003_0223fbc5_unk, 0x00000000 },
    { 0x1BA1, 31, func_ov003_0223cab5_unk, 0x00000002 },
    { 0x1BA6, 31, func_ov003_0223fc19_unk, 0x00000002 },
    { 0x1BAB, -1, func_ov003_0223fc69_unk, 0x00000012 },
    { 0x1BAC, -1, func_ov003_0223ca51_unk, 0x00900002 },
    { 0x1BAE, 500, func_ov003_0223fca5_unk, 0x20000002 },
    { 0x1BAF, -1, Duel_ListDeckTargets, 0x20000002 },
    { 0x1BB0, -1, func_ov003_0223ce65_unk, 0x20000002 },
    { 0x1BB2, -1, Duel_ListBanishableTargets, 0x20000002 },
    { 0x1BB5, -1, Duel_ListBanishableTargets, 0x00000004 },
    { 0x1BBE, 32, func_ov003_0223caf5_unk, 0x00000002 },
    { 0x1BC8, -1, Duel_ListBanishableTargets, 0x89000002 },
    { 0x1BC8, -1, Duel_ListBanishableTargets, 0x1A000002 },
    { 0x1BC9, -1, Duel_ListBanishableTargets, 0x89000002 },
    { 0x1BC9, -1, Duel_ListBanishableTargets, 0x1A000002 },
    { 0x1BD2, 31, func_ov003_0223cbc9_unk, 0x00010002 },
    { 0x1BD3, 31, Duel_ListGraveyardArchetype, 0x00000002 },
    { 0x1BDB, 32, func_ov003_0223cbc9_unk, 0x00010002 },
    { 0x1BDE, -1, func_ov003_0223fcd1_unk, 0x00000000 },
    { 0x1BE3, -1, func_ov003_0223d4e5_unk, 0x0001000E },
    { 0x1BE9, 30, func_ov003_0223cbc9_unk, 0x00010002 },
    { 0x1BEA, 1, func_ov003_0223d71d_unk, 0x0000000E },
    { 0x1BEC, -1, Duel_ListBanishableTargets, 0x02000002 },
    { 0x1BEF, 0, func_ov003_0223fd99_unk, 0x02010002 },
    { 0x1BF2, 24, func_ov003_0223cab5_unk, 0x00000002 },
    { 0x1BF3, 6769, func_ov003_0223cf45_unk, 0x00000802 },
    { 0x1BF4, 6772, func_ov003_0223cf45_unk, 0x00000802 },
    { 0x1BF5, 6771, func_ov003_0223cf45_unk, 0x00000802 },
    { 0x1BF6, -1, func_ov003_0223fdbd_unk, 0x00000002 },
    { 0x1BF7, 23, func_ov003_0223f905_unk, 0x0000000E },
    { 0x1BF7, 23, func_ov003_0223caf5_unk, 0x0000000E },
    { 0x1BF8, 8, func_ov003_0223ca71_unk, 0x00000002 },
    { 0x1BF9, 8, func_ov003_0223cbc9_unk, 0x0001000E },
    { 0x1BFA, -1, func_ov003_0223fe21_unk, 0x00100802 },
    { 0x1BFB, 6653, func_ov003_0223d075_unk, 0x00000802 },
    { 0x1BFD, -1, func_ov003_0223ca99_unk, 0xA0900002 },
    { 0x1BFE, -1, Duel_ListDeckTargets, 0xA0000002 },
    { 0x1BFF, -1, func_ov003_0223e8d9_unk, 0xA0000002 },
    { 0x1C00, 34, func_ov003_0223cbed_unk, 0x00000002 },
    { 0x1C01, 7184, func_ov003_0223cf45_unk, 0x00000802 },
    { 0x1C03, 31, Duel_ListBanishableArchetype, 0x00000002 },
    { 0x1C04, 6773, func_ov003_0223cf45_unk, 0x00000802 },
    { 0x1C05, 6770, func_ov003_0223cf45_unk, 0x00000802 },
    { 0x1C0F, -1, func_ov003_0223fe41_unk, 0xA0000002 },
    { 0x1C10, -1, func_ov003_0223fe41_unk, 0xA0000002 },
    { 0x1C13, 8, func_ov003_0223cab5_unk, 0x00900002 },
    { 0x1C15, -1, Duel_ListDeckTargets, 0xA0000002 },
    { 0x1C22, -1, func_ov003_0223fe65_unk, 0x18000002 },
    { 0x1C28, 2, func_ov003_0223d5fd_unk, 0x0000000E },
    { 0x1C29, 6775, func_ov003_0223e351_unk, 0x0000000E },
    { 0x1C2A, -1, Duel_ListBanishableTargets, 0x03000002 },
    { 0x1C2A, -1, Duel_ListBanishableTargets, 0x04000002 },
    { 0x1C2B, -1, Duel_ListBanishableTargets, 0x06000002 },
    { 0x1C2B, -1, Duel_ListBanishableTargets, 0x05000002 },
    { 0x1C2F, -1, func_ov003_0223d6e1_unk, 0x10910002 },
    { 0x1C30, -1, func_ov003_0223fe95_unk, 0x00010002 },
    { 0x1C31, 6833, func_ov003_0223fecd_unk, 0x00000802 },
    { 0x1C31, -1, func_ov003_0223c939_unk, 0x00000002 },
    { 0x1C34, -1, Duel_ListDeckTargets, 0x00540402 },
    { 0x1C37, -1, func_ov003_0223d6e1_unk, 0x00010002 },
    { 0x1C3C, -1, func_ov003_0223ce65_unk, 0x00000402 },
    { 0x1C4B, 33, func_ov003_0223fef1_unk, 0x0000000E },
    { 0x1C4C, -1, func_ov003_0223cbb1_unk, 0x00010002 },
    { 0x1C4E, -1, func_ov003_0223cbb1_unk, 0x005D0002 },
    { 0x1C4F, -1, Duel_ListGraveyardTargets, 0x085D0002 },
    { 0x1C50, -1, func_ov003_0223cb19_unk, 0x00200002 },
    { 0x1C56, 1000, func_ov003_0223ff2d_unk, 0x00000002 },
    { 0x1C57, -1, func_ov003_0223ff71_unk, 0x00000002 },
    { 0x1C58, -1, func_ov003_0223de05_unk, 0x00010002 },
    { 0x1C5E, -1, func_ov003_0223fff1_unk, 0x18000802 },
    { 0x1C5E, -1, func_ov003_0223c939_unk, 0x00000002 },
    { 0x1C66, 35, func_ov003_0224000d_unk, 0x00900002 },
    { 0x1C71, 7277, func_ov003_02240049_unk, 0x00000002 },
    { 0x1C72, -1, func_ov003_022400e5_unk, 0x00000822 },
    { 0x1C73, -1, func_ov003_022400e5_unk, 0x00000822 },
    { 0x1C73, 37, func_ov003_0223caf5_unk, 0x00000204 },
    { 0x1C74, -1, func_ov003_022400e5_unk, 0x00000822 },
    { 0x1C75, -1, func_ov003_022400e5_unk, 0x00000822 },
    { 0x1C76, -1, func_ov003_022400e5_unk, 0x00000822 },
    { 0x1C77, -1, func_ov003_022400e5_unk, 0x00000822 },
    { 0x1C78, -1, func_ov003_022400e5_unk, 0x00000822 },
    { 0x1C79, -1, func_ov003_022400e5_unk, 0x00000822 },
    { 0x1C7A, 36, func_ov003_0223cab5_unk, 0x00900002 },
    { 0x1C81, 30, Duel_ListBanishableArchetype, 0x00000002 },
    { 0x1C86, -1, func_ov003_022400e5_unk, 0x00000822 },
    { 0x1C8F, 36, func_ov003_0223f905_unk, 0x0000000E },
    { 0x1C90, 36, func_ov003_0223cbc9_unk, 0x0001000E },
    { 0x1C92, 30, func_ov003_02240101_unk, 0x00010002 },
    { 0x1C95, -1, func_ov003_0223e5d1_unk, 0x30010002 },
    { 0x1C98, 36, func_ov003_0223f905_unk, 0x0000000E },
    { 0x1C99, 36, func_ov003_0223f905_unk, 0x0000000E },
    { 0x1C9A, -1, func_ov003_0223e481_unk, 0x00000000 },
    { 0x1C9B, 30, Duel_ListGraveyardArchetype, 0x00010002 },
    { 0x1CA0, -1, func_ov003_0223f3c5_unk, 0x00010002 },
    { 0x1CA5, 7334, func_ov003_0223f345_unk, 0x00000002 },
    { 0x1CA7, -1, func_ov003_0223cb65_unk, 0x03000002 },
    { 0x1CAC, -1, func_ov003_0223fe65_unk, 0x10000002 },
    { 0x1CAD, 9, func_ov003_02240125_unk, 0x00010022 },
    { 0x1CB0, -1, func_ov003_0223cbb1_unk, 0x0001000E },
    { 0x1CB7, -1, func_ov003_02240149_unk, 0x00010002 },
    { 0x1CBE, -1, Duel_ListBanishableTargets, 0x10000002 },
    { 0x1CBE, -1, func_ov003_0223db25_unk, 0x10010002 },
    { 0x1CBF, -1, func_ov003_0223ed2d_unk, 0x10010002 },
    { 0x1CD5, -1, func_ov003_02240195_unk, 0x00000802 },
    { 0x1CD5, -1, func_ov003_0223c939_unk, 0x00000002 },
    { 0x1CD6, 4837, func_ov003_0223e739_unk, 0x00000004 },
    { 0x1CD6, -1, func_ov003_0224024d_unk, 0x00000002 },
    { 0x1CDB, 31, func_ov003_0223cbc9_unk, 0x00000002 },
    { 0x1CDC, 31, func_ov003_0223caf5_unk, 0x00000002 },
    { 0x1CDE, 31, func_ov003_0223caf5_unk, 0x00000002 },
    { 0x1CDF, 31, func_ov003_0223caf5_unk, 0x00000002 },
    { 0x1CE0, -1, func_ov003_0223fc69_unk, 0x00000002 },
    { 0x1CE6, -1, Duel_ListDeckTargets, 0x00000002 },
    { 0x1CE9, -1, func_ov003_0223f035_unk, 0x00000000 },
    { 0x1CEE, -1, func_ov003_022402dd_unk, 0x02000002 },
    { 0x1CF1, 7410, func_ov003_0223e2c9_unk, 0x00000802 },
    { 0x1CF2, 7411, func_ov003_0223e2c9_unk, 0x00000802 },
    { 0x1CF5, -1, func_ov003_0223cbb1_unk, 0x0001000E },
    { 0x1CF8, 9, func_ov003_0223cb85_unk, 0x00000002 },
    { 0x1CFA, -1, Duel_ListGraveyardTargets, 0x02110002 },
    { 0x1CFB, -1, func_ov003_02240381_unk, 0x02000002 },
    { 0x1CFB, -1, Duel_ListGraveyardTargets, 0x02010002 },
    { 0x1CFC, -1, Duel_ListBanishableTargets, 0x02000002 },
    { 0x1CFD, -1, Duel_ListBanishableTargets, 0x02000002 },
    { 0x1CFE, -1, func_ov003_0223cb65_unk, 0x02000002 },
    { 0x1CFF, -1, Duel_ListDeckTargets, 0x02000002 },
    { 0x1D03, -1, func_ov003_022403a1_unk, 0x00000002 },
    { 0x1D04, -1, Duel_ListBanishableTargets, 0x00000002 },
    { 0x1D07, -1, Duel_ListDeckTargets, 0x78900020 },
    { 0x1D08, -1, func_ov003_022400e5_unk, 0x00000822 },
    { 0x1D08, 36, Duel_ListGraveyardArchetype, 0x00010002 },
    { 0x1D0A, -1, func_ov003_0223ca99_unk, 0x40900002 },
    { 0x1D15, -1, func_ov003_0223d6c5_unk, 0x00000802 },
    { 0x1D15, -1, func_ov003_0223c939_unk, 0x00000002 },
    { 0x1D17, 6653, func_ov003_0223e2c9_unk, 0x00000802 },
    { 0x1D19, -1, Duel_ListDeckTargets, 0x0000000C },
    { 0x1D19, -1, func_ov003_02240419_unk, 0x0000000E },
    { 0x1D1A, -1, func_ov003_0223e5d1_unk, 0x00010002 },
    { 0x1D1C, -1, Duel_ListBanishableTargets, 0x02000002 },
    { 0x1D1D, -1, func_ov003_0223cbb1_unk, 0x02012002 },
    { 0x1D24, 36, func_ov003_0223caf5_unk, 0x00900002 },
    { 0x1D25, -1, func_ov003_02240495_unk, 0x00010002 },
    { 0x1D26, 45, func_ov003_0223caf5_unk, 0x0000000E },
    { 0x1D2F, -1, func_ov003_0223e5d1_unk, 0x02010002 },
    { 0x1D31, -1, func_ov003_022404b5_unk, 0x0000000E },
    { 0x1D33, 36, func_ov003_0223ecb1_unk, 0x00900002 },
    { 0x1D35, -1, Duel_ListBanishableTargets, 0x00000002 },
    { 0x1D3A, -1, func_ov003_022400e5_unk, 0x00000822 },
    { 0x1D3E, -1, Duel_ListDeckTargets, 0x03000002 },
    { 0x1D3F, -1, func_ov003_0223cbb1_unk, 0x20010002 },
    { 0x1D40, -1, func_ov003_0223e481_unk, 0x00000000 },
    { 0x1D43, -1, func_ov003_02240551_unk, 0x00000000 },
    { 0x1D44, -1, func_ov003_0223d6fd_unk, 0x0001000E },
    { 0x1D45, -1, func_ov003_0223d9d9_unk, 0x00000204 },
    { 0x1D4A, -1, func_ov003_0223cbb1_unk, 0x00010004 },
    { 0x1D5A, -1, func_ov003_02240669_unk, 0x18000002 },
    { 0x1D5D, -1, func_ov003_0223db25_unk, 0x00010002 },
    { 0x1D5F, -1, func_ov003_0223e5d1_unk, 0x00010002 },
    { 0x1D62, -1, func_ov003_0223cbb1_unk, 0xA0000002 },
    { 0x1D68, 1, func_ov003_0223d71d_unk, 0x0000000E },
    { 0x1D79, 50, func_ov003_0223caf5_unk, 0xA0900002 },
    { 0x1D7C, -1, func_ov003_022406dd_unk, 0x0000000E },
    { 0x1D83, -1, Duel_ListBanishableTargets, 0x00000002 },
    { 0x1D85, -1, func_ov003_02240729_unk, 0x08000022 },
    { 0x1D86, -1, Duel_ListBanishableTargets, 0x30000002 },
    { 0x1D88, -1, func_ov003_0223e481_unk, 0x00000000 },
    { 0x1D89, -1, func_ov003_0223cb19_unk, 0x02000002 },
    { 0x1D89, -1, Duel_ListDeckTargets, 0x02000002 },
    { 0x1D8A, -1, func_ov003_0223cb65_unk, 0x02000002 },
    { 0x1D8B, -1, Duel_ListBanishableTargets, 0x02000002 },
    { 0x1D90, -1, func_ov003_0223ca99_unk, 0x68000002 },
    { 0x1D91, -1, Duel_ListBanishableTargets, 0x50000002 },
    { 0x1D92, -1, func_ov003_0223ce65_unk, 0x02000002 },
    { 0x1D93, -1, Duel_ListGraveyardTargets, 0x88010022 },
    { 0x1D95, -1, func_ov003_0223ca51_unk, 0x88000002 },
    { 0x1D97, 23, func_ov003_0223ca71_unk, 0x00000002 },
    { 0x1D97, 23, func_ov003_0223caf5_unk, 0x00000002 },
    { 0x1D9B, 4758, func_ov003_0223e905_unk, 0x00010002 },
    { 0x1D9F, 41, func_ov003_0223ca71_unk, 0x00000002 },
    { 0x1DAA, 51, Duel_ListGraveyardArchetype, 0x00910002 },
    { 0x1DB1, 52, func_ov003_0223cab5_unk, 0x00000002 },
    { 0x1DB3, 14, func_ov003_0223ecb1_unk, 0x00000022 },
    { 0x1DB4, 14, Duel_ListBanishableArchetype, 0x00000002 },
    { 0x1DB4, -1, Duel_ListBanishableTargets, 0x98000002 },
    { 0x1DB5, 14, func_ov003_0223cab5_unk, 0x00900022 },
    { 0x1DB8, -1, Duel_ListBanishableTargets, 0x00010088 },
    { 0x1DBA, -1, func_ov003_0223cbb1_unk, 0x00110002 },
    { 0x1DBD, 35, Duel_ListBanishableArchetype, 0x00000002 },
    { 0x1DBF, 9, Duel_ListBanishableArchetype, 0x00000002 },
    { 0x1DC0, 6315, func_ov003_0223d529_unk, 0x00010802 },
    { 0x1DC1, -1, func_ov003_022400e5_unk, 0x00000822 },
    { 0x1DC2, 8, func_ov003_0223caf5_unk, 0x00000002 },
    { 0x1DC4, -1, Duel_ListDeckTargets, 0x00000184 },
    { 0x1DC5, 0, func_ov003_0223e351_unk, 0x0000000E },
    { 0x1DC6, 6315, func_ov003_02240759_unk, 0x00000802 },
    { 0x1DC9, 51, func_ov003_0223cb39_unk, 0x00000002 },
    { 0x1DCC, 14, func_ov003_0223cbc9_unk, 0x00910002 },
    { 0x1DCE, -1, func_ov003_0223db25_unk, 0x01010002 },
    { 0x1DD4, 1000, func_ov003_022407a1_unk, 0x00010002 },
    { 0x1DD5, 8, func_ov003_022407cd_unk, 0x00010002 },
    { 0x1DD6, 45, func_ov003_022407f1_unk, 0x00000802 },
    { 0x1DD7, 9, Duel_ListBanishableArchetype, 0x00000002 },
    { 0x1DDA, 41, func_ov003_02240835_unk, 0x00010002 },
    { 0x1DDC, 51, Duel_ListGraveyardArchetype, 0x00010002 },
    { 0x1DDF, 14, Duel_ListGraveyardArchetype, 0x00010002 },
    { 0x1DE1, -1, func_ov003_0224085d_unk, 0x00000000 },
    { 0x1DEA, -1, func_ov003_0223cbb1_unk, 0x0001000E },
    { 0x1DEE, -1, func_ov003_0224094d_unk, 0x00000000 },
    { 0x1DF7, -1, Duel_ListGraveyardTargets, 0x68010002 },
    { 0x1DF9, -1, func_ov003_0223cb65_unk, 0x88000002 },
    { 0x1DFA, -1, func_ov003_0223cb65_unk, 0x88000002 },
    { 0x1DFD, 7, func_ov003_022409c9_unk, 0x00010002 },
    { 0x1DFF, -1, func_ov003_022409ed_unk, 0x00880002 },
    { 0x1E03, 17, func_ov003_02240a21_unk, 0x00000002 },
    { 0x1E07, -1, Duel_ListGraveyardTargets, 0x00890002 },
    { 0x1E12, -1, func_ov003_0223d6e1_unk, 0x78010002 },
    { 0x1E18, 7705, func_ov003_0223d075_unk, 0x00000802 },
    { 0x1E19, 7704, func_ov003_0223d075_unk, 0x00000802 },
    { 0x1E22, -1, func_ov003_0223ca99_unk, 0xA8900002 },
    { 0x1E23, -1, Duel_ListDeckTargets, 0xA8000002 },
    { 0x1E2A, -1, func_ov003_022400e5_unk, 0x00000822 },
    { 0x1E2A, 36, func_ov003_0223cbc9_unk, 0x0001000E },
    { 0x1E2C, -1, func_ov003_0223d075_unk, 0x00001002 },
    { 0x1E2E, -1, Duel_ListGraveyardTargets, 0x10910002 },
    { 0x1E30, -1, Duel_ListGraveyardTargets, 0x00050002 },
    { 0x1E31, 7, func_ov003_02240a71_unk, 0x00000002 },
    { 0x1E34, -1, func_ov003_0223d8ed_unk, 0x00000000 },
    { 0x1E3E, -1, Duel_ListBanishableTargets, 0x00008002 },
    { 0x1E3F, -1, func_ov003_0223d0a1_unk, 0x00000000 },
    { 0x1E43, -1, func_ov003_02240a95_unk, 0xA88C0002 },
    { 0x1E47, -1, func_ov003_0223cbb1_unk, 0x98012002 },
    { 0x1E4A, -1, Duel_ListGraveyardTargets, 0x00890002 },
    { 0x1E4D, -1, func_ov003_02240ac5_unk, 0x00000002 },
    { 0x1E4F, -1, func_ov003_0223d031_unk, 0x00000002 },
    { 0x1E5A, -1, Duel_ListBanishableTargets, 0x02000002 },
    { 0x1E5A, -1, Duel_ListBanishableTargets, 0x06000002 },
    { 0x1E5A, -1, func_ov003_0223cb19_unk, 0x02000002 },
    { 0x1E5A, -1, func_ov003_0223cb19_unk, 0x06000002 },
    { 0x1E6C, 52, func_ov003_0223fef1_unk, 0x00000022 },
    { 0x1E6D, -1, func_ov003_0223cbb1_unk, 0xA8010002 },
    { 0x1E6E, -1, func_ov003_02240afd_unk, 0x00000000 },
    { 0x1E76, -1, Duel_ListDeckTargets, 0x02100002 },
    { 0x1E77, -1, func_ov003_02240cc9_unk, 0x90000002 },
    { 0x1E78, -1, Duel_ListBanishableTargets, 0x02000002 },
    { 0x1E7C, -1, func_ov003_022406dd_unk, 0x0000000E },
    { 0x1E7E, 57, Duel_ListBanishableArchetype, 0x00000002 },
    { 0x1E80, -1, Duel_ListDeckTargets, 0x03000002 },
    { 0x1E80, 7807, func_ov003_0223d075_unk, 0x00000002 },
    { 0x1E81, 54, func_ov003_02240d35_unk, 0x000C0002 },
    { 0x1E82, 54, func_ov003_0223cab5_unk, 0x00002002 },
    { 0x1E83, 54, func_ov003_0223ca71_unk, 0x00000002 },
    { 0x1E8A, 200, func_ov003_02240d59_unk, 0x00000002 },
    { 0x1E9B, -1, func_ov003_0223ca51_unk, 0x78900002 },
    { 0x1E9D, 1600, func_ov003_0223e8d9_unk, 0x00540002 },
    { 0x1E9E, -1, Duel_ListDeckTargets, 0x000C0002 },
    { 0x1E9F, -1, Duel_ListDeckTargets, 0x38008002 },
    { 0x1EA3, -1, Duel_ListDeckTargets, 0x39100002 },
    { 0x1EA5, -1, func_ov003_0223cb65_unk, 0x58000002 },
    { 0x1EA8, -1, func_ov003_0223e1d1_unk, 0x10010002 },
    { 0x1EA9, -1, func_ov003_0223cb19_unk, 0x0000000E },
    { 0x1EAA, 4007, func_ov003_0223d075_unk, 0x00000002 },
    { 0x1EAE, -1, func_ov003_02240d7d_unk, 0x10000002 },
    { 0x1EB0, -1, func_ov003_02240dc5_unk, 0x10910002 },
    { 0x1EBC, 51, func_ov003_0223caf5_unk, 0x00900002 },
    { 0x1EBE, -1, func_ov003_02240de5_unk, 0x00000002 },
    { 0x1EC2, 58, func_ov003_02240e29_unk, 0x00900002 },
    { 0x1EC6, 58, func_ov003_02240e99_unk, 0x00900022 },
    { 0x1EC9, 58, func_ov003_0223f905_unk, 0x00000002 },
    { 0x1ECD, 59, Duel_ListGraveyardArchetype, 0x00910022 },
    { 0x1ED4, 1000, func_ov003_0223d675_unk, 0x68000002 },
    { 0x1ED6, -1, func_ov003_0223ce65_unk, 0x0000000E },
    { 0x1EDA, -1, Duel_ListBanishableTargets, 0x68000002 },
    { 0x1EDC, -1, Duel_ListBanishableTargets, 0xA8000002 },
    { 0x1EDE, -1, func_ov003_0223ca51_unk, 0x68880002 },
    { 0x1EDF, -1, Duel_ListBanishableTargets, 0x68000002 },
    { 0x1EE0, -1, func_ov003_02240ed5_unk, 0x00010002 },
    { 0x1EE2, 58, func_ov003_0223f905_unk, 0x00000002 },
    { 0x1EE7, -1, func_ov003_0223ca51_unk, 0xA8000002 },
    { 0x1EEA, -1, Duel_ListGraveyardTargets, 0x68010002 },
    { 0x1EF0, -1, func_ov003_02240ef5_unk, 0x00000802 },
    { 0x1EF3, -1, Duel_ListGraveyardTargets, 0x00018002 },
    { 0x1EF8, -1, Duel_ListBanishableTargets, 0xA8010002 },
    { 0x1EFB, -1, Duel_ListGraveyardTargets, 0x68010002 },
    { 0x1F06, 8, func_ov003_0223ed09_unk, 0x00000802 },
    { 0x1F06, -1, func_ov003_0223c939_unk, 0x00000002 },
    { 0x1F2A, -1, func_ov003_0223cb65_unk, 0x08000002 },
    { 0x1F2A, -1, func_ov003_0223cbb1_unk, 0x08010002 },
    { 0x1F2E, -1, func_ov003_02240f4d_unk, 0x00010002 },
    { 0x1F34, -1, func_ov003_02240f81_unk, 0x00010002 },
    { 0x1F35, 7688, func_ov003_0223e2c9_unk, 0x00000802 },
    { 0x1F3E, 7999, func_ov003_0223e2c9_unk, 0x00000802 },
    { 0x1F41, -1, Duel_ListGraveyardTargets, 0x3A110002 },
    { 0x1F45, 500, func_ov003_022407a1_unk, 0x00010002 },
    { 0x1F47, 7735, func_ov003_0223e905_unk, 0x00010002 },
    { 0x1F4A, 1, func_ov003_0223d5fd_unk, 0x0000000E },
    { 0x1F4E, -1, func_ov003_0223ca51_unk, 0x68900002 },
    { 0x1F51, -1, func_ov003_0223d6e1_unk, 0x10010002 },
    { 0x1F51, 7848, func_ov003_0223e905_unk, 0x00010002 },
    { 0x1F52, 8037, func_ov003_0223e905_unk, 0x00010002 },
    { 0x1F53, 8038, func_ov003_0223e905_unk, 0x00010002 },
    { 0x1F54, 8058, func_ov003_0223d075_unk, 0x0000000E },
    { 0x1F55, 8058, func_ov003_02240f9d_unk, 0x0000000E },
    { 0x1F59, -1, func_ov003_022400e5_unk, 0x00000822 },
    { 0x1F59, 36, func_ov003_0223caf5_unk, 0x0000000E },
    { 0x1F5B, -1, func_ov003_02240fd9_unk, 0x00010002 },
    { 0x1F62, 25, Duel_ListGraveyardArchetype, 0x00910002 },
    { 0x1F6A, -1, func_ov003_0223ce65_unk, 0x00480002 },
    { 0x1F6A, -1, func_ov003_02240ff5_unk, 0x00000002 },
    { 0x1F6B, 63, func_ov003_0223caf5_unk, 0x00000002 },
    { 0x1F6D, 58, Duel_ListGraveyardArchetype, 0x00010002 },
    { 0x1F6F, 64, func_ov003_0223cb39_unk, 0x00000002 },
    { 0x1F70, 8058, func_ov003_0224102d_unk, 0x0000000E },
    { 0x1F70, 64, func_ov003_0223ef09_unk, 0x00010802 },
    { 0x1F72, -1, Duel_ListGraveyardTargets, 0xA8890002 },
    { 0x1F73, -1, func_ov003_02241051_unk, 0x0000000E },
    { 0x1F75, -1, func_ov003_02241089_unk, 0x68000002 },
    { 0x1F76, 6969, func_ov003_0223d075_unk, 0x00000802 },
    { 0x1F77, -1, func_ov003_022410c9_unk, 0x50000002 },
    { 0x1F79, 25, func_ov003_0223f6a9_unk, 0x00000002 },
    { 0x1F7A, -1, func_ov003_022410e5_unk, 0x00000802 },
    { 0x1F7B, 1500, func_ov003_02241119_unk, 0x78018002 },
    { 0x1F7C, -1, func_ov003_0224113d_unk, 0x00010002 },
    { 0x1F82, 7998, func_ov003_0224115d_unk, 0x00000002 },
    { 0x1F83, 58, func_ov003_0223caf5_unk, 0x0000000E },
    { 0x1F87, -1, Duel_ListGraveyardTargets, 0xA8010002 },
    { 0x1F89, 36, func_ov003_022411a1_unk, 0x00000002 },
    { 0x1F8C, -1, func_ov003_0223e1d1_unk, 0x08010002 },
    { 0x1F8E, -1, Duel_ListGraveyardTargets, 0x68910022 },
    { 0x1F90, -1, func_ov003_0223ca99_unk, 0xA80C0002 },
    { 0x1F92, -1, Duel_ListDeckTargets, 0x01880002 },
    { 0x1F93, -1, func_ov003_0223d6fd_unk, 0x0001000E },
    { 0x1F93, -1, func_ov003_022400e5_unk, 0x00000822 },
    { 0x1F94, -1, func_ov003_0223d6fd_unk, 0x0001000E },
    { 0x1F95, -1, func_ov003_022406dd_unk, 0x0000000E },
    { 0x1F98, 1500, func_ov003_0223d675_unk, 0x68000002 },
    { 0x1F99, -1, func_ov003_02241201_unk, 0x00000002 },
    { 0x1F99, -1, func_ov003_0223cbb1_unk, 0x00010002 },
    { 0x1F9A, -1, func_ov003_0223ca51_unk, 0x00900002 },
    { 0x1F9A, -1, Duel_ListDeckTargets, 0x00000184 },
    { 0x1F9B, 7734, func_ov003_0223e905_unk, 0x00010002 },
    { 0x1F9D, 65, func_ov003_0223caf5_unk, 0x00000022 },
    { 0x1F9E, -1, func_ov003_0223cb65_unk, 0x0000000E },
    { 0x1F9F, 65, func_ov003_0223cb85_unk, 0x00000022 },
    { 0x1FA1, -1, func_ov003_0224124d_unk, 0x00000002 },
    { 0x1FA4, 60, func_ov003_0223cab5_unk, 0x008C0002 },
    { 0x1FA8, 54, func_ov003_0223caf5_unk, 0x02000002 },
    { 0x1FA9, 54, func_ov003_0223cbc9_unk, 0x00010002 },
    { 0x1FB2, 50, func_ov003_0223caf5_unk, 0xA0000002 },
    { 0x1FB3, 50, func_ov003_02241275_unk, 0xA0000002 },
    { 0x1FB5, -1, func_ov003_0223cb19_unk, 0x18000002 },
    { 0x1FC4, -1, func_ov003_0223cbb1_unk, 0x00010004 },
    { 0x1FC8, -1, func_ov003_0223d075_unk, 0x0000000E },
    { 0x1FC9, -1, Duel_ListDeckTargets, 0x00000204 },
    { 0x1FC9, -1, func_ov003_022412ad_unk, 0x00000000 },
    { 0x1FCA, -1, Duel_ListDeckTargets, 0x78000002 },
    { 0x1FCA, 7698, func_ov003_0223e905_unk, 0x00010002 },
    { 0x1FD2, 25, Duel_ListGraveyardArchetype, 0x00010002 },
    { 0x1FD3, -1, func_ov003_022412e1_unk, 0x00000802 },
    { 0x1FDE, 8159, func_ov003_0223daa5_unk, 0x00000802 },
    { 0x1FDF, -1, func_ov003_0223fe41_unk, 0x68000002 },
    { 0x1FE1, -1, func_ov003_0223d075_unk, 0x00000802 },
    { 0x1FE2, 63, Duel_ListGraveyardArchetype, 0x00910002 },
    { 0x1FE3, 63, func_ov003_0223cab5_unk, 0x00002002 },
    { 0x1FE6, -1, func_ov003_022413d1_unk, 0x00000000 },
    { 0x1FE8, 58, func_ov003_0223ca71_unk, 0x00100002 },
    { 0x1FE9, 58, func_ov003_0223cbc9_unk, 0x0001000C },
    { 0x1FED, 8207, func_ov003_0223e739_unk, 0x0000000E },
    { 0x1FEE, -1, func_ov003_02241471_unk, 0x00000088 },
    { 0x1FEF, -1, func_ov003_02241471_unk, 0x30000002 },
    { 0x1FF0, -1, func_ov003_02241471_unk, 0x08000002 },
    { 0x1FF1, -1, func_ov003_02241471_unk, 0x00000284 },
    { 0x1FF2, -1, func_ov003_02241471_unk, 0x18000002 },
    { 0x1FF4, -1, func_ov003_0223ca99_unk, 0x60100402 },
    { 0x1FF5, -1, Duel_ListBanishableTargets, 0xA8000002 },
    { 0x1FF8, -1, Duel_ListBanishableTargets, 0x05000002 },
    { 0x1FFB, -1, func_ov003_0223ca99_unk, 0x288C0002 },
    { 0x1FFD, -1, func_ov003_0223ca51_unk, 0x088C0002 },
    { 0x1FFD, -1, Duel_ListGraveyardTargets, 0x088C0002 },
    { 0x1FFE, -1, func_ov003_0223cb65_unk, 0x08000002 },
    { 0x1FFE, -1, func_ov003_02241491_unk, 0x08010002 },
    { 0x2005, -1, func_ov003_02241519_unk, 0x00000002 },
    { 0x2005, -1, func_ov003_02240a95_unk, 0x00040002 },
    { 0x2006, -1, func_ov003_02241539_unk, 0x00018002 },
    { 0x2009, -1, func_ov003_0223cb65_unk, 0x68100002 },
    { 0x200A, -1, func_ov003_0224158d_unk, 0x00010002 },
    { 0x200B, -1, func_ov003_022415dd_unk, 0x00000002 },
    { 0x200C, 58, Duel_ListGraveyardArchetype, 0x00910002 },
    { 0x200E, 58, func_ov003_0223cb85_unk, 0x00000002 },
    { 0x200E, 58, Duel_ListGraveyardArchetype, 0x00010002 },
    { 0x200F, 70, func_ov003_0223cb85_unk, 0x00000002 },
    { 0x2010, 8207, func_ov003_0223d075_unk, 0x0000000E },
    { 0x2011, 8207, func_ov003_02241605_unk, 0x0000000E },
    { 0x2011, 70, func_ov003_02240e99_unk, 0x00900002 },
    { 0x2012, -1, func_ov003_0223db25_unk, 0xA8010002 },
    { 0x2019, -1, func_ov003_0224164d_unk, 0x00018002 },
    { 0x201B, -1, func_ov003_0224113d_unk, 0x00010002 },
    { 0x201E, -1, func_ov003_02241719_unk, 0x00000002 },
    { 0x201E, -1, func_ov003_02241739_unk, 0x00010088 },
    { 0x2021, 8207, func_ov003_02241769_unk, 0x0000000E },
    { 0x2022, 8207, func_ov003_02241769_unk, 0x0000000E },
    { 0x2025, -1, func_ov003_0223e1d1_unk, 0x00910002 },
    { 0x202A, -1, func_ov003_022417c5_unk, 0x00910002 },
    { 0x202B, 65, func_ov003_0223cbed_unk, 0x00000002 },
    { 0x202C, -1, func_ov003_0223cb65_unk, 0x0000002E },
    { 0x2034, 60, func_ov003_0223cab5_unk, 0x00900002 },
    { 0x2036, 54, func_ov003_0223caf5_unk, 0x00040002 },
    { 0x2037, 54, func_ov003_0223ca71_unk, 0x008C0002 },
    { 0x2038, 68, func_ov003_0223caf5_unk, 0x00100002 },
    { 0x2039, 68, func_ov003_0223caf5_unk, 0x00080002 },
    { 0x203A, 47, func_ov003_0223caf5_unk, 0x00000002 },
    { 0x203D, 47, func_ov003_0223cbc9_unk, 0x00010002 },
    { 0x203F, 50, Duel_ListBanishableArchetype, 0xA0000002 },
    { 0x2042, 65, func_ov003_0223cbc9_unk, 0x00010002 },
    { 0x2044, -1, Duel_ListBanishableTargets, 0x0000000E },
    { 0x2046, -1, func_ov003_022406dd_unk, 0x0000000E },
    { 0x2048, 13, func_ov003_0223ca71_unk, 0x00000002 },
    { 0x2049, 13, func_ov003_0223caf5_unk, 0x0000000E },
    { 0x204A, 13, func_ov003_0223cb85_unk, 0x0000000E },
    { 0x204A, 13, Duel_ListGraveyardArchetype, 0x00010002 },
    { 0x204C, 8269, func_ov003_0224102d_unk, 0x00000002 },
    { 0x204C, 8269, func_ov003_0223e905_unk, 0x00010002 },
    { 0x204D, 8270, func_ov003_022417ed_unk, 0x00000002 },
    { 0x204D, 8270, func_ov003_0223d61d_unk, 0x00010002 },
    { 0x204E, 8269, func_ov003_02241815_unk, 0x00010002 },
    { 0x204F, -1, func_ov003_02241891_unk, 0x00000000 },
    { 0x2050, 71, func_ov003_0223caf5_unk, 0x0000000E },
    { 0x2054, -1, func_ov003_0223ca51_unk, 0x88000002 },
    { 0x205A, 72, func_ov003_02240101_unk, 0x00010002 },
    { 0x205B, -1, func_ov003_0223cbb1_unk, 0x88010002 },
    { 0x205F, -1, Duel_ListDeckTargets, 0x88000002 },
    { 0x2060, -1, Duel_ListGraveyardTargets, 0x88010022 },
    { 0x2068, -1, func_ov003_022419e5_unk, 0x00010002 },
    { 0x2068, 63, func_ov003_02241a0d_unk, 0x00000802 },
    { 0x206D, 73, func_ov003_0223cab5_unk, 0x00000002 },
    { 0x2075, -1, func_ov003_02241a39_unk, 0x00000000 },
    { 0x2076, -1, func_ov003_02241471_unk, 0x60000002 },
    { 0x2076, 70, func_ov003_0223cbc9_unk, 0x0001000E },
    { 0x2077, -1, func_ov003_02241471_unk, 0x38000002 },
    { 0x2077, -1, func_ov003_0223e481_unk, 0x00000000 },
    { 0x2078, 8207, func_ov003_02241a81_unk, 0x0000000E },
    { 0x2079, 8207, func_ov003_02241a81_unk, 0x0000000E },
    { 0x207D, -1, func_ov003_02241aad_unk, 0x00010004 },
    { 0x207F, -1, func_ov003_0223ca99_unk, 0x03900002 },
    { 0x2080, -1, func_ov003_022407a1_unk, 0x00000002 },
    { 0x2081, -1, func_ov003_0223db25_unk, 0xA8000002 },
    { 0x2082, -1, func_ov003_0223cbb1_unk, 0x00010004 },
    { 0x2083, -1, func_ov003_02241b0d_unk, 0x00010002 },
    { 0x2085, -1, func_ov003_0223cbb1_unk, 0x00010184 },
    { 0x2086, 72, Duel_ListGraveyardArchetype, 0x00910002 },
    { 0x2087, 72, func_ov003_0223cbc9_unk, 0x00010002 },
    { 0x2088, 200, func_ov003_0223de51_unk, 0x04000022 },
    { 0x208A, 1200, func_ov003_02241b4d_unk, 0x39000002 },
    { 0x208A, 1200, func_ov003_022407a1_unk, 0x39010002 },
    { 0x2093, -1, func_ov003_02241b85_unk, 0x00110002 },
    { 0x2096, 8207, func_ov003_02241769_unk, 0x0000000E },
    { 0x2096, 70, func_ov003_0223cb39_unk, 0x00000002 },
    { 0x209A, -1, func_ov003_0223ca51_unk, 0x03900002 },
    { 0x209E, 200, func_ov003_02241ba9_unk, 0x04000002 },
    { 0x20A0, -1, Duel_ListDeckTargets, DECK_REQUIRE_ID_BIT_15 | DECK_LEVEL_AT_MOST(FOSSIL_DIG_MAX_LEVEL) | DECK_RACE(CARD_RACE_DINOSAUR) },
    { 0x20A2, -1, func_ov003_0223ca99_unk, 0x78880002 },
    { 0x20AB, 70, Duel_ListGraveyardArchetype, 0x00010002 },
    { 0x20AC, 8207, func_ov003_02241769_unk, 0x0000000E },
    { 0x20B0, 200, func_ov003_02241bcd_unk, 0x04000002 },
    { 0x20B4, -1, func_ov003_02241471_unk, 0x78000002 },
    { 0x20B4, -1, func_ov003_0223cbb1_unk, 0x788D0002 },
    { 0x20B5, 7857, func_ov003_0223d61d_unk, 0x0000000E },
    { 0x20B7, -1, func_ov003_0223cbb1_unk, 0x58110002 },
    { 0x20B8, 8375, func_ov003_0223d075_unk, 0x00000802 },
    { 0x20BA, -1, func_ov003_02241bf1_unk, 0x80000002 },
    { 0x20C4, 74, func_ov003_0223cbc9_unk, 0x088D0002 },
    { 0x20C5, 74, func_ov003_0223cbc9_unk, 0x088D0002 },
    { 0x20C6, -1, Duel_ListDeckTargets, 0x088C0002 },
    { 0x20C7, -1, Duel_ListGraveyardTargets, 0x80910002 },
    { 0x20C9, -1, func_ov003_02241c79_unk, 0x00010002 },
    { 0x20CB, -1, func_ov003_02241cd5_unk, 0x0000000E },
    { 0x20CB, 65, func_ov003_0223ca71_unk, 0x000C0002 },
    { 0x20CC, -1, func_ov003_02241cf5_unk, 0x00000002 },
    { 0x20CD, -1, func_ov003_0224124d_unk, 0x00000002 },
    { 0x20D2, -1, func_ov003_02241d15_unk, 0x00000000 },
    { 0x20D4, 54, func_ov003_0223cbc9_unk, 0x00010002 },
    { 0x20D5, 47, func_ov003_0223cb85_unk, 0x00000002 },
    { 0x20D9, -1, func_ov003_0223d6fd_unk, 0x01010002 },
    { 0x20DB, 50, func_ov003_0223caf5_unk, 0xA0000002 },
    { 0x20DD, -1, func_ov003_0223d819_unk, 0xA0010002 },
    { 0x20DD, -1, Duel_ListBanishableTargets, 0xA0000002 },
    { 0x20DE, -1, Duel_ListBanishableTargets, 0x80000002 },
    { 0x20E0, 54, func_ov003_0223caf5_unk, 0x00000002 },
    { 0x20E5, -1, func_ov003_0223d075_unk, 0x00000802 },
    { 0x20E6, -1, func_ov003_0223ca99_unk, 0x08200002 },
    { 0x20EB, -1, func_ov003_02241dc9_unk, 0x00000002 },
    { 0x20EB, -1, func_ov003_02241e01_unk, 0x00900002 },
    { 0x20EE, -1, func_ov003_0223cbb1_unk, 0x39000002 },
    { 0x20EF, 9, func_ov003_02240125_unk, 0x00010002 },
    { 0x20F1, 9, func_ov003_02241e35_unk, 0x00000002 },
    { 0x20F2, 9, func_ov003_02241e59_unk, 0x00900022 },
    { 0x20F3, -1, func_ov003_0223de05_unk, 0x00010002 },
    { 0x20FA, -1, func_ov003_0223cbb1_unk, 0x00010184 },
    { 0x20FB, 71, Duel_ListGraveyardArchetype, 0x00010022 },
    { 0x20FE, 73, Duel_ListGraveyardArchetype, 0x00010002 },
    { 0x2101, -1, func_ov003_02241e7d_unk, 0x00000002 },
    { 0x2105, -1, Duel_ListGraveyardTargets, 0x50910002 },
    { 0x210E, -1, func_ov003_02241471_unk, 0x03000002 },
    { 0x210E, -1, func_ov003_0223cbb1_unk, 0x00010004 },
    { 0x210E, 8207, func_ov003_0223e739_unk, 0x0000000E },
    { 0x210F, -1, func_ov003_02241471_unk, 0x78000002 },
    { 0x210F, 70, Duel_ListBanishableArchetype, 0x0000000E },
    { 0x2112, 9, func_ov003_02241ea5_unk, 0x00000002 },
    { 0x2113, -1, func_ov003_0223f9dd_unk, 0x00000002 },
    { 0x2113, -1, func_ov003_0223de05_unk, 0x00910002 },
    { 0x2115, -1, func_ov003_02241ec9_unk, 0x73880002 },
    { 0x2117, 500, func_ov003_02241b4d_unk, 0xA0000002 },
    { 0x2118, -1, func_ov003_02241f65_unk, 0x00000002 },
    { 0x211B, 7734, func_ov003_0223e905_unk, 0x00010002 },
    { 0x211E, 9, func_ov003_02241f85_unk, 0x00000002 },
    { 0x211E, 9, func_ov003_02240125_unk, 0x00010002 },
    { 0x2125, 78, Duel_ListBanishableArchetype, 0x00000002 },
    { 0x2126, 73, func_ov003_02241fb1_unk, 0x00010002 },
    { 0x2129, 9, func_ov003_0223e1a9_unk, 0x00900002 },
    { 0x212C, 2, func_ov003_0223d761_unk, 0x009C0002 },
    { 0x212C, -1, func_ov003_02241fd5_unk, 0x00000384 },
    { 0x212D, -1, func_ov003_0223ce65_unk, 0x03000002 },
    { 0x2130, -1, Duel_ListBanishableTargets, 0x50000002 },
    { 0x2131, -1, func_ov003_0223ca51_unk, 0x00900402 },
    { 0x2132, -1, func_ov003_0223ca51_unk, 0x00900002 },
    { 0x2136, 73, func_ov003_0223ca71_unk, 0x00000002 },
    { 0x2138, -1, func_ov003_02242021_unk, 0x00040002 },
    { 0x2138, -1, func_ov003_02242059_unk, 0x00000002 },
    { 0x213C, 71, Duel_ListGraveyardArchetype, 0x00010002 },
    { 0x2144, -1, func_ov003_02241471_unk, 0x78000002 },
    { 0x2147, -1, func_ov003_022420dd_unk, 0x00010002 },
    { 0x214A, 72, Duel_ListGraveyardArchetype, 0x00910002 },
    { 0x214B, -1, func_ov003_02241471_unk, 0x10000002 },
    { 0x214B, 70, Duel_ListBanishableArchetype, 0x00000002 },
    { 0x214C, -1, func_ov003_02241471_unk, 0x68000002 },
    { 0x214C, -1, Duel_ListDeckTargets, 0x008C0002 },
    { 0x214F, 200, func_ov003_02241bcd_unk, 0x00000002 },
    { 0x2150, -1, Duel_ListBanishableTargets, 0x00000184 },
    { 0x2152, 69, Duel_ListGraveyardArchetype, 0x00010002 },
    { 0x2158, -1, func_ov003_0223d6fd_unk, 0x00010002 },
    { 0x2159, -1, func_ov003_02242105_unk, 0x18000002 },
    { 0x215F, -1, func_ov003_0223cbb1_unk, 0x00010084 },
    { 0x215F, -1, func_ov003_022421a1_unk, 0x00000002 },
    { 0x2161, 8, func_ov003_02241fb1_unk, 0x00010002 },
    { 0x2163, 65, func_ov003_0223cb39_unk, 0x00000002 },
    { 0x2164, 74, func_ov003_0223cbc9_unk, 0x088D0002 },
    { 0x216A, 65, func_ov003_0223f905_unk, 0x00000002 },
    { 0x216E, 65, func_ov003_0223ca71_unk, 0x00880002 },
    { 0x2170, 74, func_ov003_0223caf5_unk, 0x088C0002 },
    { 0x2175, 66, Duel_ListGraveyardArchetype, 0x00910022 },
    { 0x2180, -1, func_ov003_022421c9_unk, 0x00000002 },
    { 0x2181, -1, Duel_ListGraveyardTargets, 0x00008002 },
    { 0x2182, -1, func_ov003_0223cb65_unk, 0x00000004 },
    { 0x218B, -1, func_ov003_0223cb65_unk, 0x00000002 },
    { 0x2191, -1, func_ov003_02241471_unk, 0x50000002 },
    { 0x2192, -1, func_ov003_022421e5_unk, 0x00000000 },
    { 0x2194, 51, func_ov003_0223cbc9_unk, 0x00010002 },
    { 0x2195, -1, Duel_ListBanishableTargets, 0x58000002 },
    { 0x2196, 9, func_ov003_0223e1a9_unk, 0x00900002 },
    { 0x2197, -1, func_ov003_0223cbb1_unk, 0x40010002 },
    { 0x2198, 69, func_ov003_0223cbc9_unk, 0x00010002 },
    { 0x2198, -1, func_ov003_0223cbb1_unk, 0x00010184 },
    { 0x219A, 30, func_ov003_0223fef1_unk, 0x00000002 },
    { 0x219A, -1, func_ov003_02242261_unk, 0x00010002 },
    { 0x219C, 69, func_ov003_0223caf5_unk, 0x00000002 },
    { 0x219C, -1, func_ov003_02240149_unk, 0x02980002 },
    { 0x219D, -1, func_ov003_0223cb65_unk, 0x00000002 },
    { 0x219E, -1, func_ov003_02242371_unk, 0x00000088 },
    { 0x21A0, -1, func_ov003_022423ad_unk, 0x00010002 },
    { 0x21A1, 7734, func_ov003_022423c9_unk, 0x00000802 },
    { 0x21A5, 8612, func_ov003_0223cf45_unk, 0x00000802 },
    { 0x21A6, 8613, func_ov003_0223cf45_unk, 0x00000802 },
    { 0x21AD, -1, Duel_ListGraveyardTargets, 0x000D8002 },
    { 0x21B3, 78, func_ov003_0223caf5_unk, 0x00000002 },
    { 0x21B6, 8631, func_ov003_0223f345_unk, 0x00000002 },
    { 0x21B7, -1, Duel_ListGraveyardTargets, 0x00150002 },
    { 0x21B8, -1, Duel_ListBanishableTargets, 0x00008002 },
    { 0x21B9, 8630, func_ov003_0223e905_unk, 0x00010002 },
    { 0x21BA, 8630, func_ov003_0223d075_unk, 0x00000802 },
    { 0x21BC, -1, func_ov003_02241471_unk, 0x60000002 },
    { 0x21BC, 70, func_ov003_0223cab5_unk, 0x00900022 },
    { 0x21BC, 8207, func_ov003_02241769_unk, 0x0000000E },
    { 0x21BD, 72, func_ov003_0223caf5_unk, 0x00000002 },
    { 0x21C1, -1, func_ov003_0224244d_unk, 0x38000002 },
    { 0x21C2, -1, func_ov003_0223ca99_unk, 0xA8100002 },
    { 0x21C6, -1, func_ov003_02241471_unk, 0x00000004 },
    { 0x21CB, 7735, func_ov003_0223e905_unk, 0x00010002 },
    { 0x21CC, -1, func_ov003_02241fd5_unk, 0x00000002 },
    { 0x21CD, 8654, func_ov003_0223e905_unk, 0x00010002 },
    { 0x21CE, 8653, func_ov003_0223e905_unk, 0x00010002 },
    { 0x21D0, 1000, func_ov003_0224246d_unk, 0x08008002 },
    { 0x21D1, -1, func_ov003_02242579_unk, 0x00018002 },
    { 0x21D4, -1, func_ov003_0224263d_unk, 0x00010002 },
    { 0x21D8, -1, func_ov003_0224265d_unk, 0x00010002 },
    { 0x21DA, 8207, func_ov003_02241769_unk, 0x0000000E },
    { 0x21DA, 70, func_ov003_0223caf5_unk, 0x00000002 },
    { 0x21DB, 2, func_ov003_0223cbc9_unk, 0x00010002 },
    { 0x21DC, -1, func_ov003_0224268d_unk, 0x38010002 },
    { 0x21DE, -1, func_ov003_022426dd_unk, 0x00010002 },
    { 0x21E0, -1, func_ov003_0223fb39_unk, 0x0001000E },
    { 0x21E7, 69, func_ov003_0223caf5_unk, 0x0000000E },
    { 0x21E9, 8631, func_ov003_0223d529_unk, 0x00010802 },
    { 0x21EA, -1, Duel_ListBanishableTargets, 0x50000002 },
    { 0x21F5, 19, func_ov003_0223caf5_unk, 0x00000022 },
    { 0x21F6, 8, func_ov003_02241e35_unk, 0x00000002 },
    { 0x21F7, -1, func_ov003_02242705_unk, 0x3D100002 },
    { 0x21F7, -1, Duel_ListDeckTargets, 0x38000002 },
    { 0x21F8, -1, func_ov003_02242721_unk, 0x38000002 },
    { 0x21FE, -1, func_ov003_02240d7d_unk, 0x00010002 },
    { 0x2200, -1, func_ov003_0223d6fd_unk, 0x0001000E },
    { 0x2200, 200, func_ov003_02242779_unk, 0x04010022 },
    { 0x2201, -1, func_ov003_0223d6fd_unk, 0x0001000E },
    { 0x2202, -1, func_ov003_0223d6fd_unk, 0x0001000E },
    { 0x2209, 65, func_ov003_0223cbed_unk, 0x00000002 },
    { 0x2209, 65, func_ov003_0223caf5_unk, 0x00000002 },
    { 0x220A, 65, func_ov003_0223cb39_unk, 0x00000002 },
    { 0x220C, -1, func_ov003_0224279d_unk, 0x00900002 },
    { 0x220D, 74, func_ov003_0223ca71_unk, 0x80000002 },
    { 0x220E, 74, func_ov003_0223ca71_unk, 0x80000002 },
    { 0x2211, 60, func_ov003_0223cb85_unk, 0x00000002 },
    { 0x2213, 60, func_ov003_0223cab5_unk, 0x00900002 },
    { 0x2214, 47, func_ov003_0223cb85_unk, 0x00000002 },
    { 0x2216, 47, Duel_ListGraveyardArchetype, 0x00010022 },
    { 0x2217, -1, Duel_ListBanishableTargets, 0x0000000E },
    { 0x2218, -1, func_ov003_0223d6fd_unk, 0x0000000E },
    { 0x2219, -1, func_ov003_0223d819_unk, 0x01010002 },
    { 0x221B, 74, func_ov003_0223cbc9_unk, 0x08010002 },
    { 0x221C, -1, func_ov003_0223d6fd_unk, 0x0000000E },
    { 0x221D, -1, func_ov003_02242819_unk, 0x00010002 },
    { 0x221E, -1, Duel_ListBanishableTargets, 0x00000002 },
    { 0x221F, 80, Duel_ListBanishableArchetype, 0x00000002 },
    { 0x2222, -1, func_ov003_0223ca99_unk, 0x18040002 },
    { 0x2224, 2000, func_ov003_02242889_unk, 0x18000002 },
    { 0x2231, 72, func_ov003_0223cab5_unk, 0x00900002 },
    { 0x2233, -1, func_ov003_0223e31d_unk, 0x588C0002 },
    { 0x2235, -1, func_ov003_0223f67d_unk, 0x08000002 },
    { 0x223A, 8207, func_ov003_0223d075_unk, 0x0000000E },
    { 0x223B, -1, Duel_ListGraveyardTargets, 0x38910002 },
    { 0x2250, -1, Duel_ListDeckTargets, 0x088C0002 },
    { 0x2254, 71, Duel_ListGraveyardArchetype, 0x00010002 },
    { 0x2256, -1, func_ov003_0223d075_unk, 0x00000802 },
    { 0x225A, -1, func_ov003_0223ca99_unk, 0x68008002 },
    { 0x225B, -1, func_ov003_0223fe41_unk, 0x68000002 },
    { 0x225D, 1000, func_ov003_02241b4d_unk, 0x38000002 },
    { 0x225E, 81, func_ov003_0223cab5_unk, 0x00000002 },
    { 0x225F, -1, func_ov003_0223cbb1_unk, 0x00010184 },
    { 0x2264, -1, func_ov003_02241471_unk, 0x30000002 },
    { 0x2266, -1, func_ov003_022428e5_unk, 0x00010002 },
    { 0x2267, -1, Duel_ListGraveyardTargets, 0x39910002 },
    { 0x2269, 52, Duel_ListBanishableArchetype, 0x00000002 },
    { 0x226A, -1, func_ov003_0224115d_unk, 0x00000002 },
    { 0x226C, -1, Duel_ListDeckTargets, 0x588C0002 },
    { 0x2272, -1, Duel_ListBanishableTargets, 0x68000002 },
    { 0x2273, -1, func_ov003_0223cb65_unk, 0x01000002 },
    { 0x2273, -1, Duel_ListGraveyardTargets, 0x02550002 },
    { 0x2274, 63, func_ov003_0223cb85_unk, 0x00000002 },
    { 0x2275, 63, func_ov003_0223cb39_unk, 0x00000002 },
    { 0x2276, 71, Duel_ListGraveyardArchetype, 0x00010002 },
    { 0x2277, 71, func_ov003_0223f905_unk, 0x00000002 },
    { 0x2277, 71, Duel_ListGraveyardArchetype, 0x00010002 },
    { 0x227B, -1, func_ov003_02242985_unk, 0x00000002 },
    { 0x227F, 50, func_ov003_022429a5_unk, 0xA0000002 },
    { 0x2280, 47, func_ov003_022429d1_unk, 0x00000002 },
    { 0x2280, 47, func_ov003_0223ca71_unk, 0x00000002 },
    { 0x2281, 8207, func_ov003_0223e351_unk, 0x0000000E },
    { 0x2282, -1, func_ov003_02242a81_unk, 0x00010002 },
    { 0x228B, -1, func_ov003_02242b1d_unk, 0x00010002 },
    { 0x228C, 71, Duel_ListBanishableArchetype, 0x0001000E },
    { 0x228D, -1, func_ov003_022407a1_unk, 0x00010002 },
    { 0x228E, 71, func_ov003_0223caf5_unk, 0x0000000E },
    { 0x2290, 1000, func_ov003_02242b3d_unk, 0x00000002 },
    { 0x2292, 58, func_ov003_0223ca71_unk, 0x00000002 },
    { 0x2293, -1, func_ov003_02242b69_unk, 0x00010204 },
    { 0x2295, -1, func_ov003_0223e461_unk, 0x00000002 },
    { 0x2295, -1, func_ov003_02242bad_unk, 0x00000002 },
    { 0x2298, 1000, func_ov003_0223d675_unk, 0x50000002 },
    { 0x229B, -1, func_ov003_0223d835_unk, 0x00000000 },
    { 0x229E, 76, Duel_ListGraveyardArchetype, 0x00010002 },
    { 0x22A0, 4007, func_ov003_0223d075_unk, 0x00000002 },
    { 0x22A1, 7734, func_ov003_0223de25_unk, 0x00000002 },
    { 0x22A3, 10, func_ov003_02242bd1_unk, 0x00010002 },
    { 0x22BC, 4088, func_ov003_0223d075_unk, 0x00000002 },
    { 0x22C0, 84, func_ov003_0223cab5_unk, 0x00000402 },
    { 0x22C1, 84, func_ov003_0223caf5_unk, 0x00000002 },
    { 0x22C3, 85, func_ov003_0223caf5_unk, 0x00000002 },
    { 0x22C6, 85, Duel_ListBanishableArchetype, 0x00000002 },
    { 0x22CA, 85, Duel_ListBanishableArchetype, 0x00000002 },
    { 0x22CB, -1, Duel_ListDeckTargets, 0x00000204 },
    { 0x22D2, 85, func_ov003_02242bf5_unk, 0x00000002 },
    { 0x22D3, 85, Duel_ListBanishableArchetype, 0x00000002 },
    { 0x22D4, -1, func_ov003_02242c19_unk, 0x00000204 },
    { 0x22D6, 84, func_ov003_0223ed09_unk, 0x00000802 },
    { 0x22D6, -1, func_ov003_0223c939_unk, 0x00000002 },
    { 0x22D6, 84, Duel_ListBanishableArchetype, 0x00000002 },
    { 0x22D7, 85, Duel_ListBanishableArchetype, 0x00000002 },
    { 0x22D8, 86, func_ov003_0223caf5_unk, 0x00000004 },
    { 0x22D9, 84, Duel_ListGraveyardArchetype, 0x00010002 },
    { 0x22ED, -1, func_ov003_02242c65_unk, 0x58018002 },
    { 0x22EE, -1, func_ov003_02242c8d_unk, 0x008D0002 },
    { 0x22EF, -1, func_ov003_02242cad_unk, 0x00010002 },
    { 0x22F2, -1, func_ov003_0223ca51_unk, 0x000C0002 },
    { 0x22F6, 87, Duel_ListGraveyardArchetype, 0x00018002 },
    { 0x22F7, 87, func_ov003_0223cbc9_unk, 0x00010022 },
    { 0x22F8, 87, func_ov003_0223cbc9_unk, 0x00010022 },
    { 0x22F9, -1, Duel_ListDeckTargets, 0x00008002 },
    { 0x22FA, -1, func_ov003_02242d45_unk, 0x00910002 },
    { 0x2304, -1, Duel_ListGraveyardTargets, 0x58050002 },
    { 0x2305, -1, func_ov003_02242d6d_unk, 0x008D0002 },
    { 0x2306, 89, func_ov003_0223caf5_unk, 0x00000004 },
    { 0x2307, -1, func_ov003_02241471_unk, 0x00000002 },
    { 0x2308, -1, func_ov003_0223cbb1_unk, 0xA8010002 },
    { 0x2309, -1, func_ov003_02242db1_unk, 0x08010002 },
    { 0x230D, 8971, func_ov003_02242dd5_unk, 0x00010002 },
    { 0x230E, -1, func_ov003_02242e41_unk, 0x00010002 },
    { 0x2312, 87, func_ov003_0223caf5_unk, 0x00008002 },
    { 0x2313, 87, func_ov003_0223caf5_unk, 0x00000002 },
    { 0x2316, 60, func_ov003_0223caf5_unk, 0x008C0002 },
    { 0x2318, 5, func_ov003_02241275_unk, 0x00000002 },
    { 0x231A, -1, func_ov003_02242e61_unk, 0x00950002 },
    { 0x231C, -1, func_ov003_02242ee9_unk, 0x00000802 },
    { 0x231C, -1, func_ov003_0223c939_unk, 0x00000002 },
    { 0x231F, -1, func_ov003_0223e1d1_unk, 0x00010002 },
    { 0x2321, -1, func_ov003_02242f09_unk, 0x0000000E },
    { 0x2322, -1, func_ov003_0223ca51_unk, 0x78900002 },
    { 0x2323, -1, func_ov003_0223ca51_unk, 0x58900002 },
    { 0x2325, -1, func_ov003_0223db25_unk, 0x00010004 },
    { 0x2326, -1, func_ov003_02242f29_unk, 0x00010002 },
    { 0x232B, 5, Duel_ListGraveyardArchetype, 0x00010002 },
    { 0x232C, 5, func_ov003_0223cab5_unk, 0x00900002 },
    { 0x2346, 72, func_ov003_0223ca71_unk, 0x00900002 },
    { 0x2347, 72, func_ov003_0223caf5_unk, 0x00000002 },
    { 0x234A, 8207, func_ov003_02241a81_unk, 0x0000000E },
    { 0x234E, -1, Duel_ListDeckTargets, 0x40000002 },
    { 0x234E, -1, func_ov003_0223d075_unk, 0x00000802 },
    { 0x234F, -1, func_ov003_0223cb19_unk, 0x60000002 },
    { 0x234F, -1, Duel_ListBanishableTargets, 0x60000002 },
    { 0x2351, 6397, func_ov003_0223de25_unk, 0x00000002 },
    { 0x2354, 7171, func_ov003_02242f59_unk, 0x00000002 },
    { 0x2356, -1, func_ov003_0223cbb1_unk, 0x08010022 },
    { 0x2356, -1, func_ov003_02242fbd_unk, 0x00010002 },
    { 0x2357, 74, func_ov003_0223cbc9_unk, 0x08010002 },
    { 0x2358, 74, func_ov003_0223ca71_unk, 0x00000002 },
    { 0x2359, 74, func_ov003_0223caf5_unk, 0x00900002 },
    { 0x2359, -1, Duel_ListDeckTargets, 0x08000002 },
    { 0x235A, 74, func_ov003_0223f905_unk, 0x08000002 },
    { 0x2361, 27, func_ov003_0224301d_unk, 0x00000002 },
    { 0x236A, 107, func_ov003_02243079_unk, 0x00000802 },
    { 0x237A, 76, Duel_ListGraveyardArchetype, 0x00018002 },
    { 0x2385, 63, func_ov003_022430a1_unk, 0x00000002 },
    { 0x2388, 93, func_ov003_0223cab5_unk, 0x00900002 },
    { 0x2389, 93, func_ov003_0223caf5_unk, 0x0000000E },
    { 0x238D, 87, func_ov003_0223cbc9_unk, 0x00010022 },
    { 0x2391, 88, func_ov003_0223cab5_unk, 0x00000002 },
    { 0x2393, -1, func_ov003_0223d075_unk, 0x00001002 },
    { 0x2394, 60, func_ov003_0223ca71_unk, 0x00000002 },
    { 0x2395, 60, Duel_ListGraveyardArchetype, 0x00010002 },
    { 0x2396, 47, func_ov003_022430c5_unk, 0x00000002 },
    { 0x2398, -1, func_ov003_02243145_unk, 0x00010002 },
    { 0x2399, -1, func_ov003_0223d6fd_unk, 0x00010002 },
    { 0x239A, -1, func_ov003_0223d6fd_unk, 0x0001000E },
    { 0x239E, -1, func_ov003_0223d21d_unk, 0x00000802 },
    { 0x23A0, 93, func_ov003_0223cab5_unk, 0x00000002 },
    { 0x23A1, -1, func_ov003_02242e41_unk, 0x00010002 },
    { 0x23A2, 76, func_ov003_0223caf5_unk, 0x00008002 },
    { 0x23A3, 93, Duel_ListGraveyardArchetype, 0x00510002 },
    { 0x23A6, 87, Duel_ListGraveyardArchetype, 0x00010002 },
    { 0x23AB, 47, func_ov003_0223caf5_unk, 0x00000002 },
    { 0x23AC, -1, func_ov003_0223d6fd_unk, 0x0000000E },
    { 0x23AD, 8207, func_ov003_02241769_unk, 0x0000000E },
    { 0x23B1, -1, func_ov003_0223d6fd_unk, 0x00010002 },
    { 0x23B5, -1, Duel_ListGraveyardTargets, 0x00058002 },
    { 0x23B6, 2000, func_ov003_022431cd_unk, 0x00010002 },
    { 0x23BF, 88, Duel_ListGraveyardArchetype, 0x00910002 },
    { 0x23C6, 94, func_ov003_02243229_unk, 0x00000022 },
    { 0x23C8, 94, func_ov003_02243285_unk, 0x00010006 },
    { 0x23C9, -1, func_ov003_022432a9_unk, 0x0000000E },
    { 0x23CA, 94, func_ov003_0223caf5_unk, 0x00000002 },
    { 0x23CB, 94, func_ov003_022432e1_unk, 0x00000004 },
    { 0x23CC, 95, func_ov003_0223cab5_unk, 0x00880002 },
    { 0x23CD, 95, func_ov003_02243339_unk, 0x00900002 },
    { 0x23CE, 95, Duel_ListBanishableArchetype, 0x00000002 },
    { 0x23CE, 1500, func_ov003_0223de51_unk, 0xAE000002 },
    { 0x23CF, 95, func_ov003_0223cab5_unk, 0x00008002 },
    { 0x23D0, 95, func_ov003_02242bf5_unk, 0x00000002 },
    { 0x23D1, 95, Duel_ListGraveyardArchetype, 0x008D0002 },
    { 0x23D5, 96, func_ov003_0223cab5_unk, 0x00900002 },
    { 0x23D6, 96, Duel_ListGraveyardArchetype, 0x00010002 },
    { 0x23DA, -1, func_ov003_0223fb39_unk, 0x0001000E },
    { 0x23DB, 94, func_ov003_0223cb39_unk, 0x00000002 },
    { 0x23DC, 95, func_ov003_02242bf5_unk, 0x00000002 },
    { 0x23DD, -1, Duel_ListBanishableTargets, 0x06000002 },
    { 0x23DE, 94, func_ov003_02243285_unk, 0x00010002 },
    { 0x23DF, 95, func_ov003_0223cbc9_unk, 0x00010002 },
    { 0x23E1, -1, func_ov003_02241471_unk, 0x00000384 },
    { 0x23E1, 94, func_ov003_0223cbc9_unk, 0x00010002 },
    { 0x23E2, 95, func_ov003_0224346d_unk, 0x00010002 },
    { 0x23E4, -1, Duel_ListDeckTargets, 0x00000204 },
    { 0x23EE, -1, func_ov003_0223ca51_unk, 0x00880002 },
    { 0x23F1, -1, func_ov003_0223cbb1_unk, 0x78910002 },
    { 0x23FC, 84, func_ov003_022434f9_unk, 0x00010002 },
    { 0x23FD, -1, Duel_ListBanishableTargets, 0x00010204 },
    { 0x2402, -1, func_ov003_0223ca51_unk, 0x38940002 },
    { 0x2402, -1, func_ov003_02243541_unk, 0x00010802 },
    { 0x2410, 82, func_ov003_0223caf5_unk, 0x0000000E },
    { 0x2410, -1, func_ov003_022412ad_unk, 0x00000000 },
    { 0x2415, -1, func_ov003_02242105_unk, 0x00040002 },
    { 0x241D, 63, func_ov003_0223ca71_unk, 0x00900002 },
    { 0x2433, 90, func_ov003_0223caf5_unk, 0x00000002 },
    { 0x2447, 98, func_ov003_0224355d_unk, 0x00000002 },
    { 0x2447, -1, Duel_ListBanishableTargets, 0x89000002 },
    { 0x2448, 98, func_ov003_02243611_unk, 0x00000022 },
    { 0x2449, -1, func_ov003_0223cb19_unk, 0x88000002 },
    { 0x2449, 98, Duel_ListBanishableArchetype, 0x00000002 },
    { 0x2449, -1, func_ov003_0223e5d1_unk, 0x89010002 },
    { 0x244A, -1, func_ov003_0223ce65_unk, 0x89000002 },
    { 0x244E, 7734, func_ov003_0223e905_unk, 0x00010002 },
    { 0x2454, 10, func_ov003_0223eb09_unk, 0x00010002 },
    { 0x2458, 100, func_ov003_0223cab5_unk, 0x00000022 },
    { 0x2459, 99, func_ov003_02243669_unk, 0x00000002 },
    { 0x245A, 99, func_ov003_0223cbc9_unk, 0x00010002 },
    { 0x245B, 103, func_ov003_0223cbc9_unk, 0x0000000E },
    { 0x245C, 99, func_ov003_022436ad_unk, 0x00000002 },
    { 0x245D, -1, func_ov003_0223cb65_unk, 0x00000004 },
    { 0x2460, 30, Duel_ListBanishableArchetype, 0x00000002 },
    { 0x2461, 30, func_ov003_0223ca71_unk, 0x00900002 },
    { 0x2462, 30, func_ov003_0223cbc9_unk, 0x00010022 },
    { 0x2467, 93, Duel_ListGraveyardArchetype, 0x00910002 },
    { 0x2468, 87, func_ov003_0223cbc9_unk, 0x00010022 },
    { 0x2469, 87, func_ov003_0223caf5_unk, 0x00000002 },
    { 0x2471, 100, Duel_ListBanishableArchetype, 0x00008002 },
    { 0x2472, 101, Duel_ListBanishableArchetype, 0x00008002 },
    { 0x2472, -1, func_ov003_0223cbb1_unk, 0x00010008 },
    { 0x2473, 102, Duel_ListBanishableArchetype, 0x00008002 },
    { 0x2475, 93, func_ov003_0223cab5_unk, 0x00000002 },
    { 0x2476, -1, func_ov003_02242e41_unk, 0x00010002 },
    { 0x2476, -1, func_ov003_0223d4e5_unk, 0x0001000E },
    { 0x2477, -1, Duel_ListDeckTargets, 0x0000000E },
    { 0x2478, 103, func_ov003_0223caf5_unk, 0x0000000E },
    { 0x247B, 30, func_ov003_0223caf5_unk, 0x008C0002 },
    { 0x247D, 30, func_ov003_02243781_unk, 0x00000002 },
    { 0x247F, 93, func_ov003_0223caf5_unk, 0x00900002 },
    { 0x2482, -1, func_ov003_022438c9_unk, 0x08010002 },
    { 0x2482, -1, func_ov003_022438f5_unk, 0x00000002 },
    { 0x2483, 106, func_ov003_0223cbc9_unk, 0x00000002 },
    { 0x2483, -1, Duel_ListDeckTargets, 0x00100002 },
    { 0x2485, -1, func_ov003_0223d4e5_unk, 0x0001000E },
    { 0x2486, -1, func_ov003_0223ca99_unk, 0x06900002 },
    { 0x2487, -1, func_ov003_0223cbb1_unk, 0x00010204 },
    { 0x2494, 99, func_ov003_0223caf5_unk, 0x00000002 },
    { 0x2496, 30, func_ov003_0223ca71_unk, 0x00000002 },
    { 0x249D, 85, func_ov003_0223caf5_unk, 0x00000002 },
    { 0x249E, 85, func_ov003_0223fba1_unk, 0x00010002 },
    { 0x249F, -1, func_ov003_0223e3f9_unk, 0x00010204 },
    { 0x24A5, -1, func_ov003_022432a9_unk, 0x0000000E },
    { 0x24A6, 95, func_ov003_0223cab5_unk, 0x00540002 },
    { 0x24A7, -1, func_ov003_0223cb19_unk, 0x0000000E },
    { 0x24AD, -1, Duel_ListDeckTargets, 0x00000002 },
    { 0x24AD, -1, Duel_ListDeckTargets, 0x00000004 },
    { 0x24AD, -1, Duel_ListDeckTargets, 0x00000008 },
    { 0x24AF, 84, func_ov003_0223cb85_unk, 0x0000000E },
    { 0x24B0, 85, Duel_ListBanishableArchetype, 0x00000002 },
    { 0x24B1, -1, func_ov003_0223e3f9_unk, 0x00010204 },
    { 0x24B2, 86, func_ov003_0223cbc9_unk, 0x00010002 },
    { 0x24B3, 95, func_ov003_0223cbc9_unk, 0x0001000E },
    { 0x24B4, 86, func_ov003_0223caf5_unk, 0x00000004 },
    { 0x24B5, 86, func_ov003_0223cab5_unk, 0x00008002 },
    { 0x24B7, 84, func_ov003_0223ed09_unk, 0x00000802 },
    { 0x24B7, -1, func_ov003_0223c939_unk, 0x00000002 },
    { 0x24B8, 96, Duel_ListGraveyardArchetype, 0x00910002 },
    { 0x24B9, 96, func_ov003_0223caf5_unk, 0x00000002 },
    { 0x24DC, 36, Duel_ListBanishableArchetype, 0x00010002 },
    { 0x24DC, -1, func_ov003_022400e5_unk, 0x00000822 },
    { 0x24DE, 87, func_ov003_0223cbc9_unk, 0x00010022 },
    { 0x24E0, 60, func_ov003_0223cbc9_unk, 0x00010022 },
    { 0x24E1, 8918, func_ov003_0223d075_unk, 0x0000000E },
    { 0x24E2, -1, func_ov003_0223db25_unk, 0x04010002 },
    { 0x24E3, 94, Duel_ListGraveyardArchetype, 0x00910002 },
    { 0x24E5, 9446, func_ov003_0223d075_unk, 0x00000802 },
    { 0x24E6, -1, func_ov003_0223e1d1_unk, 0x00010002 },
    { 0x24E7, -1, func_ov003_02241aad_unk, 0x00010004 },
    { 0x24E8, 7898, func_ov003_02243a71_unk, 0x00010002 },
    { 0xFFFE, -1, func_ov003_02243a9d_unk, 0x00000000 },
    { 0xFFFF, -1, func_ov003_02243aa9_unk, 0x00000000 },
};

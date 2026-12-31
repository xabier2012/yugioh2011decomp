// Main list after the shared prefix. Move whole rows to change scan order.
// Fields: card ID, four unknown bits, callback parameter and callback.
#pragma thumb on

#include "ov005/duel_ai_rules.h"

#if AI_PLAY_DD_DESIGNATOR > 1
#define DD_DESIGNATOR_RULE DuelAI_CheckDesignatorDeck
#else
#define DD_DESIGNATOR_RULE func_ov005_023107c1_unk
#endif

extern DuelAIRuleCallback func_ov005_023107c1_unk;
extern DuelAIRuleCallback func_ov005_023107c5_unk;
extern DuelAIRuleCallback func_ov005_023107d9_unk;
extern DuelAIRuleCallback func_ov005_023107f9_unk;
extern DuelAIRuleCallback func_ov005_0231084c;
extern DuelAIRuleCallback func_ov005_02310918;
extern DuelAIRuleCallback func_ov005_02310939_unk;
extern DuelAIRuleCallback func_ov005_02310961_unk;
extern DuelAIRuleCallback func_ov005_02310a24;
extern DuelAIRuleCallback func_ov005_02310a39_unk;
extern DuelAIRuleCallback func_ov005_02310c08;
extern DuelAIRuleCallback func_ov005_02310c30;
extern DuelAIRuleCallback func_ov005_02310c80;
extern DuelAIRuleCallback func_ov005_02310ca9_unk;
extern DuelAIRuleCallback func_ov005_02310cd1_unk;
extern DuelAIRuleCallback func_ov005_02310ce1_unk;
extern DuelAIRuleCallback func_ov005_02310e45_unk;
extern DuelAIRuleCallback func_ov005_02310e6d_unk;
extern DuelAIRuleCallback func_ov005_02310e95_unk;
extern DuelAIRuleCallback func_ov005_02310ebd_unk;
extern DuelAIRuleCallback func_ov005_02310ee4;
extern DuelAIRuleCallback func_ov005_0231111c;
extern DuelAIRuleCallback func_ov005_02311128;
extern DuelAIRuleCallback func_ov005_02311161_unk;
extern DuelAIRuleCallback func_ov005_023112fd_unk;
extern DuelAIRuleCallback func_ov005_02311315_unk;
extern DuelAIRuleCallback func_ov005_02311331_unk;
extern DuelAIRuleCallback func_ov005_0231134d_unk;
extern DuelAIRuleCallback func_ov005_02311365_unk;
extern DuelAIRuleCallback func_ov005_023113a9_unk;
extern DuelAIRuleCallback func_ov005_02312304;
extern DuelAIRuleCallback func_ov005_0231231d_unk;
extern DuelAIRuleCallback func_ov005_02312389_unk;
extern DuelAIRuleCallback func_ov005_023123b0;
extern DuelAIRuleCallback func_ov005_023127f9_unk;
extern DuelAIRuleCallback func_ov005_02312830;
extern DuelAIRuleCallback func_ov005_02312a49_unk;
extern DuelAIRuleCallback func_ov005_02313311_unk;
extern DuelAIRuleCallback func_ov005_0231332d_unk;
extern DuelAIRuleCallback func_ov005_02313349_unk;
extern DuelAIRuleCallback func_ov005_02313365_unk;
extern DuelAIRuleCallback func_ov005_02313c99_unk;
extern DuelAIRuleCallback func_ov005_02314029_unk;
extern DuelAIRuleCallback func_ov005_023140d5_unk;
extern DuelAIRuleCallback func_ov005_02314121_unk;
extern DuelAIRuleCallback func_ov005_02314c39_unk;
extern DuelAIRuleCallback func_ov005_02314c69_unk;
extern DuelAIRuleCallback func_ov005_02314d49_unk;
extern DuelAIRuleCallback func_ov005_02314dbd_unk;
extern DuelAIRuleCallback func_ov005_02315f65_unk;
extern DuelAIRuleCallback func_ov005_02315ff5_unk;
extern DuelAIRuleCallback func_ov005_023160a9_unk;
extern DuelAIRuleCallback func_ov005_02316464;
extern DuelAIRuleCallback func_ov005_02316641_unk;
extern DuelAIRuleCallback func_ov005_02316695_unk;
extern DuelAIRuleCallback func_ov005_02316845_unk;
extern DuelAIRuleCallback func_ov005_023169b5_unk;
extern DuelAIRuleCallback func_ov005_02316c71_unk;
extern DuelAIRuleCallback func_ov005_02316dc5_unk;
extern DuelAIRuleCallback func_ov005_023175d5_unk;
extern DuelAIRuleCallback func_ov005_02317929_unk;
extern DuelAIRuleCallback func_ov005_02317d0d_unk;
extern DuelAIRuleCallback func_ov005_02317f7d_unk;
extern DuelAIRuleCallback func_ov005_0231804d_unk;
extern DuelAIRuleCallback func_ov005_02318075_unk;
extern DuelAIRuleCallback func_ov005_023180b1_unk;
extern DuelAIRuleCallback func_ov005_02318649_unk;
extern DuelAIRuleCallback func_ov005_02318671_unk;
extern DuelAIRuleCallback func_ov005_02318735_unk;
extern DuelAIRuleCallback func_ov005_023187ed_unk;
extern DuelAIRuleCallback func_ov005_02318a45_unk;
extern DuelAIRuleCallback func_ov005_02318d8d_unk;
extern DuelAIRuleCallback func_ov005_02318ddd_unk;
extern DuelAIRuleCallback func_ov005_02318e05_unk;
extern DuelAIRuleCallback func_ov005_02318ec9_unk;
extern DuelAIRuleCallback func_ov005_02319099_unk;
extern DuelAIRuleCallback func_ov005_023193ed_unk;
extern DuelAIRuleCallback func_ov005_023195ad_unk;
extern DuelAIRuleCallback func_ov005_02319711_unk;
extern DuelAIRuleCallback func_ov005_02319825_unk;
extern DuelAIRuleCallback func_ov005_02319c35_unk;
extern DuelAIRuleCallback func_ov005_02319cd1_unk;
extern DuelAIRuleCallback func_ov005_02319cf9_unk;
extern DuelAIRuleCallback func_ov005_02319d31_unk;
extern DuelAIRuleCallback func_ov005_0231a099_unk;
extern DuelAIRuleCallback func_ov005_0231a1d1_unk;
extern DuelAIRuleCallback func_ov005_0231a1fd_unk;
extern DuelAIRuleCallback func_ov005_0231a451_unk;
extern DuelAIRuleCallback func_ov005_0231aa0d_unk;
extern DuelAIRuleCallback func_ov005_0231aa21_unk;
extern DuelAIRuleCallback func_ov005_0231ac25_unk;
extern DuelAIRuleCallback func_ov005_0231b035_unk;
extern DuelAIRuleCallback func_ov005_0231b139_unk;
extern DuelAIRuleCallback func_ov005_0231b15d_unk;
extern DuelAIRuleCallback func_ov005_0231b23d_unk;
extern DuelAIRuleCallback func_ov005_0231b285_unk;
extern DuelAIRuleCallback func_ov005_0231b4c1_unk;
extern DuelAIRuleCallback func_ov005_0231ba05_unk;
extern DuelAIRuleCallback func_ov005_0231bb21_unk;
extern DuelAIRuleCallback func_ov005_0231bf6d_unk;
extern DuelAIRuleCallback func_ov005_0231c425_unk;
extern DuelAIRuleCallback func_ov005_0231c535_unk;
extern DuelAIRuleCallback func_ov005_0231c949_unk;
extern DuelAIRuleCallback func_ov005_0231ca7d_unk;
extern DuelAIRuleCallback func_ov005_0231cbc9_unk;
extern DuelAIRuleCallback func_ov005_0231cce1_unk;
extern DuelAIRuleCallback func_ov005_0231ce85_unk;
extern DuelAIRuleCallback func_ov005_0231d37d_unk;
extern DuelAIRuleCallback func_ov005_0231d9a1_unk;
extern DuelAIRuleCallback func_ov005_0231dab9_unk;
extern DuelAIRuleCallback func_ov005_0231db19_unk;
extern DuelAIRuleCallback func_ov005_0231dbd5_unk;
extern DuelAIRuleCallback func_ov005_0231dc79_unk;
extern DuelAIRuleCallback func_ov005_0231dcd9_unk;
extern DuelAIRuleCallback func_ov005_0231df25_unk;
extern DuelAIRuleCallback func_ov005_0231e0d1_unk;
extern DuelAIRuleCallback func_ov005_0231e181_unk;
extern DuelAIRuleCallback func_ov005_0231e799_unk;
extern DuelAIRuleCallback func_ov005_0231e971_unk;
extern DuelAIRuleCallback func_ov005_0231ea09_unk;
extern DuelAIRuleCallback func_ov005_0231f025_unk;
extern DuelAIRuleCallback func_ov005_0231f08d_unk;
extern DuelAIRuleCallback func_ov005_0231f251_unk;
extern DuelAIRuleCallback func_ov005_0231f4fd_unk;
extern DuelAIRuleCallback func_ov005_0231f515_unk;
extern DuelAIRuleCallback func_ov005_0231f591_unk;
extern DuelAIRuleCallback func_ov005_0231f5f9_unk;
extern DuelAIRuleCallback func_ov005_0231f79d_unk;
extern DuelAIRuleCallback func_ov005_0231f80d_unk;
extern DuelAIRuleCallback func_ov005_0231f855_unk;
extern DuelAIRuleCallback func_ov005_0231f8d5_unk;
extern DuelAIRuleCallback func_ov005_0231fa29_unk;
extern DuelAIRuleCallback func_ov005_0231fb09_unk;
extern DuelAIRuleCallback func_ov005_023201a9_unk;
extern DuelAIRuleCallback func_ov005_023201f1_unk;
extern DuelAIRuleCallback func_ov005_02320491_unk;
extern DuelAIRuleCallback func_ov005_0232071d_unk;
extern DuelAIRuleCallback func_ov005_023207e5_unk;
extern DuelAIRuleCallback func_ov005_02320811_unk;
extern DuelAIRuleCallback func_ov005_02320829_unk;
extern DuelAIRuleCallback func_ov005_02320955_unk;
extern DuelAIRuleCallback func_ov005_02320d19_unk;
extern DuelAIRuleCallback func_ov005_02320da5_unk;
extern DuelAIRuleCallback func_ov005_02320dd5_unk;
extern DuelAIRuleCallback func_ov005_02320e79_unk;
extern DuelAIRuleCallback func_ov005_02320ecd_unk;
extern DuelAIRuleCallback func_ov005_02320f3d_unk;
extern DuelAIRuleCallback func_ov005_02320f5d_unk;
extern DuelAIRuleCallback func_ov005_02320fd5_unk;
extern DuelAIRuleCallback func_ov005_02321521_unk;
extern DuelAIRuleCallback func_ov005_02321569_unk;
extern DuelAIRuleCallback func_ov005_02321591_unk;
extern DuelAIRuleCallback func_ov005_023217b5_unk;
extern DuelAIRuleCallback func_ov005_02321d55_unk;
extern DuelAIRuleCallback func_ov005_02321f05_unk;
extern DuelAIRuleCallback func_ov005_02321f1d_unk;
extern DuelAIRuleCallback func_ov005_02321fa9_unk;
extern DuelAIRuleCallback func_ov005_02322025_unk;
extern DuelAIRuleCallback func_ov005_023221bd_unk;
extern DuelAIRuleCallback func_ov005_02322381_unk;
extern DuelAIRuleCallback func_ov005_023223e9_unk;
extern DuelAIRuleCallback func_ov005_02322669_unk;
extern DuelAIRuleCallback func_ov005_02322879_unk;
extern DuelAIRuleCallback func_ov005_023228a1_unk;
extern DuelAIRuleCallback func_ov005_02322bb9_unk;
extern DuelAIRuleCallback func_ov005_02322c3d_unk;
extern DuelAIRuleCallback func_ov005_02322e61_unk;
extern DuelAIRuleCallback func_ov005_02322ea9_unk;
extern DuelAIRuleCallback func_ov005_02322f0d_unk;
extern DuelAIRuleCallback func_ov005_02323235_unk;
extern DuelAIRuleCallback func_ov005_02323455_unk;
extern DuelAIRuleCallback func_ov005_02323661_unk;
extern DuelAIRuleCallback func_ov005_02323789_unk;
extern DuelAIRuleCallback func_ov005_02323799_unk;
extern DuelAIRuleCallback func_ov005_02323a6d_unk;
extern DuelAIRuleCallback func_ov005_02323ae1_unk;
extern DuelAIRuleCallback func_ov005_02323c45_unk;
extern DuelAIRuleCallback func_ov005_02323ced_unk;
extern DuelAIRuleCallback func_ov005_02323d21_unk;
extern DuelAIRuleCallback func_ov005_02323d55_unk;
extern DuelAIRuleCallback func_ov005_02323d91_unk;
extern DuelAIRuleCallback func_ov005_02323f29_unk;
extern DuelAIRuleCallback func_ov005_02323f41_unk;
extern DuelAIRuleCallback func_ov005_02324025_unk;
extern DuelAIRuleCallback func_ov005_0232409d_unk;
extern DuelAIRuleCallback func_ov005_02324129_unk;
extern DuelAIRuleCallback func_ov005_023241d1_unk;
extern DuelAIRuleCallback func_ov005_02324289_unk;
extern DuelAIRuleCallback func_ov005_02324385_unk;
extern DuelAIRuleCallback func_ov005_02324651_unk;
extern DuelAIRuleCallback func_ov005_023246a1_unk;
extern DuelAIRuleCallback func_ov005_023248dd_unk;
extern DuelAIRuleCallback func_ov005_02324ad9_unk;
extern DuelAIRuleCallback func_ov005_02324bb9_unk;
extern DuelAIRuleCallback func_ov005_02324bdd_unk;
extern DuelAIRuleCallback func_ov005_02324c69_unk;
extern DuelAIRuleCallback func_ov005_02324e51_unk;
extern DuelAIRuleCallback func_ov005_02324ee9_unk;
extern DuelAIRuleCallback func_ov005_02325029_unk;
extern DuelAIRuleCallback func_ov005_0232507d_unk;
extern DuelAIRuleCallback func_ov005_023250e5_unk;
extern DuelAIRuleCallback func_ov005_023251c9_unk;
extern DuelAIRuleCallback func_ov005_02325391_unk;
extern DuelAIRuleCallback func_ov005_023253d5_unk;
extern DuelAIRuleCallback func_ov005_02325765_unk;
extern DuelAIRuleCallback func_ov005_023257e9_unk;
extern DuelAIRuleCallback func_ov005_02325811_unk;
extern DuelAIRuleCallback func_ov005_02325849_unk;
extern DuelAIRuleCallback func_ov005_02325871_unk;
extern DuelAIRuleCallback func_ov005_023258f5_unk;
extern DuelAIRuleCallback func_ov005_0232591d_unk;
extern DuelAIRuleCallback func_ov005_023259b9_unk;
extern DuelAIRuleCallback func_ov005_02325acd_unk;
extern DuelAIRuleCallback func_ov005_02325c81_unk;
extern DuelAIRuleCallback func_ov005_02325d21_unk;
extern DuelAIRuleCallback func_ov005_02325e95_unk;
extern DuelAIRuleCallback func_ov005_02325eb9_unk;
extern DuelAIRuleCallback func_ov005_02325f65_unk;
extern DuelAIRuleCallback func_ov005_02326019_unk;
extern DuelAIRuleCallback func_ov005_02326289_unk;
extern DuelAIRuleCallback func_ov005_02326525_unk;
extern DuelAIRuleCallback func_ov005_023265d9_unk;
extern DuelAIRuleCallback func_ov005_023265f9_unk;
extern DuelAIRuleCallback func_ov005_02326629_unk;
extern DuelAIRuleCallback func_ov005_0232665d_unk;
extern DuelAIRuleCallback func_ov005_02326761_unk;
extern DuelAIRuleCallback func_ov005_0232680d_unk;
extern DuelAIRuleCallback func_ov005_023268a9_unk;
extern DuelAIRuleCallback func_ov005_023269e5_unk;
extern DuelAIRuleCallback func_ov005_02326a11_unk;
extern DuelAIRuleCallback func_ov005_02326a39_unk;
extern DuelAIRuleCallback func_ov005_02326be5_unk;
extern DuelAIRuleCallback func_ov005_02326d71_unk;
extern DuelAIRuleCallback func_ov005_023270d5_unk;
extern DuelAIRuleCallback func_ov005_02327109_unk;
extern DuelAIRuleCallback func_ov005_023271e5_unk;
extern DuelAIRuleCallback func_ov005_023272cd_unk;
extern DuelAIRuleCallback func_ov005_02327349_unk;
extern DuelAIRuleCallback func_ov005_023273bd_unk;
extern DuelAIRuleCallback func_ov005_0232748d_unk;
extern DuelAIRuleCallback func_ov005_02327601_unk;
extern DuelAIRuleCallback func_ov005_023277cd_unk;
extern DuelAIRuleCallback func_ov005_02327875_unk;
extern DuelAIRuleCallback func_ov005_023279d5_unk;
extern DuelAIRuleCallback func_ov005_02327bdd_unk;
extern DuelAIRuleCallback func_ov005_02327e25_unk;
extern DuelAIRuleCallback func_ov005_02327ec1_unk;
extern DuelAIRuleCallback func_ov005_023280cd_unk;
extern DuelAIRuleCallback func_ov005_02328119_unk;
extern DuelAIRuleCallback func_ov005_023281e1_unk;
extern DuelAIRuleCallback func_ov005_0232821d_unk;
extern DuelAIRuleCallback func_ov005_023282b5_unk;
extern DuelAIRuleCallback func_ov005_02328355_unk;
extern DuelAIRuleCallback func_ov005_023283b5_unk;
extern DuelAIRuleCallback func_ov005_0232842d_unk;
extern DuelAIRuleCallback func_ov005_023284b9_unk;
extern DuelAIRuleCallback func_ov005_0232866d_unk;
extern DuelAIRuleCallback func_ov005_02328709_unk;
extern DuelAIRuleCallback func_ov005_023289c9_unk;
extern DuelAIRuleCallback func_ov005_02328a21_unk;
extern DuelAIRuleCallback func_ov005_02328acd_unk;
extern DuelAIRuleCallback func_ov005_02328b69_unk;
extern DuelAIRuleCallback func_ov005_02328cad_unk;
extern DuelAIRuleCallback func_ov005_02328cf1_unk;
extern DuelAIRuleCallback func_ov005_02328df1_unk;
extern DuelAIRuleCallback func_ov005_02328fc1_unk;
extern DuelAIRuleCallback func_ov005_02328fe9_unk;
extern DuelAIRuleCallback func_ov005_02329025_unk;
extern DuelAIRuleCallback func_ov005_023291cd_unk;
extern DuelAIRuleCallback func_ov005_023291f1_unk;
extern DuelAIRuleCallback func_ov005_023292e5_unk;
extern DuelAIRuleCallback func_ov005_023295c9_unk;
extern DuelAIRuleCallback func_ov005_02329611_unk;
extern DuelAIRuleCallback func_ov005_02329755_unk;
extern DuelAIRuleCallback func_ov005_0232979d_unk;
extern DuelAIRuleCallback func_ov005_023297d9_unk;
extern DuelAIRuleCallback func_ov005_02329991_unk;
extern DuelAIRuleCallback func_ov005_02329ab9_unk;
extern DuelAIRuleCallback func_ov005_02329b81_unk;
extern DuelAIRuleCallback func_ov005_02329c7d_unk;
extern DuelAIRuleCallback func_ov005_02329efd_unk;
extern DuelAIRuleCallback func_ov005_02329ff5_unk;
extern DuelAIRuleCallback func_ov005_0232a219_unk;
extern DuelAIRuleCallback func_ov005_0232a355_unk;
extern DuelAIRuleCallback func_ov005_0232a5f5_unk;
extern DuelAIRuleCallback func_ov005_0232a66d_unk;
extern DuelAIRuleCallback func_ov005_0232a755_unk;
extern DuelAIRuleCallback func_ov005_0232a781_unk;
extern DuelAIRuleCallback func_ov005_0232a7e1_unk;
extern DuelAIRuleCallback func_ov005_0232a841_unk;
extern DuelAIRuleCallback func_ov005_0232a861_unk;
extern DuelAIRuleCallback func_ov005_0232a969_unk;
extern DuelAIRuleCallback func_ov005_0232aaa5_unk;
extern DuelAIRuleCallback func_ov005_0232abb1_unk;
extern DuelAIRuleCallback func_ov005_0232ac21_unk;
extern DuelAIRuleCallback func_ov005_0232acc9_unk;
extern DuelAIRuleCallback func_ov005_0232ada5_unk;
extern DuelAIRuleCallback func_ov005_0232aebd_unk;
extern DuelAIRuleCallback func_ov005_0232afd1_unk;
extern DuelAIRuleCallback func_ov005_0232b121_unk;
extern DuelAIRuleCallback func_ov005_0232b4e1_unk;
extern DuelAIRuleCallback func_ov005_0232b50d_unk;
extern DuelAIRuleCallback func_ov005_0232b541_unk;
extern DuelAIRuleCallback func_ov005_0232b569_unk;
extern DuelAIRuleCallback func_ov005_0232b591_unk;
extern DuelAIRuleCallback func_ov005_0232b799_unk;
extern DuelAIRuleCallback func_ov005_0232b7b1_unk;
extern DuelAIRuleCallback func_ov005_0232b889_unk;
extern DuelAIRuleCallback func_ov005_0232bb5d_unk;
extern DuelAIRuleCallback func_ov005_0232bbb9_unk;
extern DuelAIRuleCallback func_ov005_0232bbd9_unk;
extern DuelAIRuleCallback func_ov005_0232bc8d_unk;
extern DuelAIRuleCallback func_ov005_0232c065_unk;
extern DuelAIRuleCallback func_ov005_0232c0ad_unk;
extern DuelAIRuleCallback func_ov005_0232c219_unk;
extern DuelAIRuleCallback func_ov005_0232c539_unk;
extern DuelAIRuleCallback func_ov005_0232c609_unk;
extern DuelAIRuleCallback func_ov005_0232c72d_unk;
extern DuelAIRuleCallback func_ov005_0232c7a5_unk;
extern DuelAIRuleCallback func_ov005_0232c7d5_unk;
extern DuelAIRuleCallback func_ov005_0232c7fd_unk;
extern DuelAIRuleCallback func_ov005_0232c83d_unk;
extern DuelAIRuleCallback func_ov005_0232c895_unk;
extern DuelAIRuleCallback func_ov005_0232c8bd_unk;
extern DuelAIRuleCallback func_ov005_0232c909_unk;
extern DuelAIRuleCallback func_ov005_0232c99d_unk;
extern DuelAIRuleCallback func_ov005_0232c9c5_unk;
extern DuelAIRuleCallback func_ov005_0232cb81_unk;
extern DuelAIRuleCallback func_ov005_0232cbad_unk;
extern DuelAIRuleCallback func_ov005_0232ccf9_unk;
extern DuelAIRuleCallback func_ov005_0232ced9_unk;
extern DuelAIRuleCallback func_ov005_0232cf79_unk;
extern DuelAIRuleCallback func_ov005_0232d019_unk;
extern DuelAIRuleCallback func_ov005_0232d1b5_unk;
extern DuelAIRuleCallback func_ov005_0232d3a1_unk;
extern DuelAIRuleCallback func_ov005_0232d411_unk;
extern DuelAIRuleCallback func_ov005_0232d4cd_unk;
extern DuelAIRuleCallback func_ov005_0232d509_unk;
extern DuelAIRuleCallback func_ov005_0232d751_unk;
extern DuelAIRuleCallback func_ov005_0232d775_unk;
extern DuelAIRuleCallback func_ov005_0232d955_unk;
extern DuelAIRuleCallback func_ov005_0232daa9_unk;
extern DuelAIRuleCallback func_ov005_0232dad5_unk;
extern DuelAIRuleCallback func_ov005_0232de3d_unk;
extern DuelAIRuleCallback func_ov005_0232de5d_unk;
extern DuelAIRuleCallback func_ov005_0232e035_unk;
extern DuelAIRuleCallback func_ov005_0232e05d_unk;
extern DuelAIRuleCallback func_ov005_0232e1a1_unk;
extern DuelAIRuleCallback func_ov005_0232e20d_unk;
extern DuelAIRuleCallback func_ov005_0232e275_unk;
extern DuelAIRuleCallback func_ov005_0232e3a9_unk;
extern DuelAIRuleCallback func_ov005_0232e5a5_unk;
extern DuelAIRuleCallback func_ov005_0232e5c5_unk;
extern DuelAIRuleCallback func_ov005_0232e5ed_unk;
extern DuelAIRuleCallback func_ov005_0232e7b1_unk;
extern DuelAIRuleCallback func_ov005_0232e889_unk;
extern DuelAIRuleCallback func_ov005_0232e945_unk;
extern DuelAIRuleCallback func_ov005_0232edad_unk;
extern DuelAIRuleCallback func_ov005_0232eea9_unk;
extern DuelAIRuleCallback func_ov005_0232eee1_unk;
extern DuelAIRuleCallback func_ov005_0232ef35_unk;
extern DuelAIRuleCallback func_ov005_0232ef6d_unk;
extern DuelAIRuleCallback func_ov005_0232ef95_unk;
extern DuelAIRuleCallback func_ov005_0232f005_unk;
extern DuelAIRuleCallback func_ov005_0232f06d_unk;
extern DuelAIRuleCallback func_ov005_0232f1e5_unk;
extern DuelAIRuleCallback func_ov005_0232f229_unk;
extern DuelAIRuleCallback func_ov005_0232f27d_unk;
extern DuelAIRuleCallback func_ov005_0232f325_unk;
extern DuelAIRuleCallback func_ov005_0232f3dd_unk;
extern DuelAIRuleCallback func_ov005_0232f409_unk;
extern DuelAIRuleCallback func_ov005_0232f471_unk;
extern DuelAIRuleCallback func_ov005_0232f495_unk;
extern DuelAIRuleCallback func_ov005_0232f4d1_unk;
extern DuelAIRuleCallback func_ov005_0232feb1_unk;
extern DuelAIRuleCallback func_ov005_0232ff55_unk;
extern DuelAIRuleCallback func_ov005_0232ff79_unk;
extern DuelAIRuleCallback func_ov005_02330019_unk;
extern DuelAIRuleCallback func_ov005_02330091_unk;
extern DuelAIRuleCallback func_ov005_02330141_unk;
extern DuelAIRuleCallback func_ov005_023301b5_unk;
extern DuelAIRuleCallback func_ov005_023301e9_unk;
extern DuelAIRuleCallback func_ov005_02330229_unk;
extern DuelAIRuleCallback func_ov005_023304f1_unk;
extern DuelAIRuleCallback func_ov005_0233058d_unk;
extern DuelAIRuleCallback func_ov005_023305bd_unk;
extern DuelAIRuleCallback func_ov005_023305e5_unk;
extern DuelAIRuleCallback func_ov005_0233076d_unk;
extern DuelAIRuleCallback func_ov005_023308d9_unk;
extern DuelAIRuleCallback func_ov005_02330979_unk;
extern DuelAIRuleCallback func_ov005_02330a5d_unk;
extern DuelAIRuleCallback func_ov005_02330bb5_unk;
extern DuelAIRuleCallback func_ov005_02330e55_unk;
extern DuelAIRuleCallback func_ov005_02330ff1_unk;
extern DuelAIRuleCallback func_ov005_023310e1_unk;
extern DuelAIRuleCallback func_ov005_02331105_unk;
extern DuelAIRuleCallback func_ov005_02331169_unk;
extern DuelAIRuleCallback func_ov005_02331261_unk;
extern DuelAIRuleCallback func_ov005_023312f9_unk;
extern DuelAIRuleCallback func_ov005_0233131d_unk;
extern DuelAIRuleCallback func_ov005_023313f5_unk;
extern DuelAIRuleCallback func_ov005_023314e9_unk;
extern DuelAIRuleCallback func_ov005_02331529_unk;
extern DuelAIRuleCallback func_ov005_02331595_unk;
extern DuelAIRuleCallback func_ov005_02331751_unk;
extern DuelAIRuleCallback func_ov005_02331a40;
extern DuelAIRuleCallback func_ov005_02332279_unk;
extern DuelAIRuleCallback func_ov005_0233245d_unk;
extern DuelAIRuleCallback func_ov005_023325fd_unk;
extern DuelAIRuleCallback func_ov005_02332619_unk;
extern DuelAIRuleCallback func_ov005_02332779_unk;
extern DuelAIRuleCallback func_ov005_023327b1_unk;
extern DuelAIRuleCallback func_ov005_02332839_unk;
extern DuelAIRuleCallback func_ov005_023328dd_unk;
extern DuelAIRuleCallback func_ov005_02332c09_unk;
extern DuelAIRuleCallback func_ov005_02332c35_unk;
extern DuelAIRuleCallback func_ov005_02332d29_unk;
extern DuelAIRuleCallback func_ov005_02332d69_unk;
extern DuelAIRuleCallback func_ov005_02332fb9_unk;
extern DuelAIRuleCallback func_ov005_02332fcd_unk;
extern DuelAIRuleCallback func_ov005_0233300d_unk;
extern DuelAIRuleCallback func_ov005_02333099_unk;
extern DuelAIRuleCallback func_ov005_023330cd_unk;
extern DuelAIRuleCallback func_ov005_0233320d_unk;
extern DuelAIRuleCallback func_ov005_023333b9_unk;
extern DuelAIRuleCallback func_ov005_02333525_unk;
extern DuelAIRuleCallback func_ov005_02333929_unk;
extern DuelAIRuleCallback func_ov005_023339b9_unk;
extern DuelAIRuleCallback func_ov005_02333d51_unk;
extern DuelAIRuleCallback func_ov005_02333df1_unk;
extern DuelAIRuleCallback func_ov005_02333f19_unk;
extern DuelAIRuleCallback func_ov005_02334035_unk;
extern DuelAIRuleCallback func_ov005_0233405d_unk;
extern DuelAIRuleCallback func_ov005_0233413d_unk;
extern DuelAIRuleCallback func_ov005_023341b1_unk;
extern DuelAIRuleCallback func_ov005_0233432d_unk;
extern DuelAIRuleCallback func_ov005_02334405_unk;
extern DuelAIRuleCallback func_ov005_02334545_unk;
extern DuelAIRuleCallback func_ov005_02334601_unk;
extern DuelAIRuleCallback func_ov005_02334621_unk;
extern DuelAIRuleCallback func_ov005_02334695_unk;
extern DuelAIRuleCallback func_ov005_0233488d_unk;
extern DuelAIRuleCallback func_ov005_0233493d_unk;
extern DuelAIRuleCallback func_ov005_02334a59_unk;
extern DuelAIRuleCallback func_ov005_02334aad_unk;
extern DuelAIRuleCallback func_ov005_02334c7d_unk;
extern DuelAIRuleCallback func_ov005_02334e31_unk;
extern DuelAIRuleCallback func_ov005_02334f31_unk;
extern DuelAIRuleCallback func_ov005_023351a1_unk;
extern DuelAIRuleCallback func_ov005_023351e5_unk;
extern DuelAIRuleCallback func_ov005_0233524d_unk;
extern DuelAIRuleCallback func_ov005_02335339_unk;
extern DuelAIRuleCallback func_ov005_02335825_unk;

const DuelAIRule gDuelAIMainRules[] = {
    { 0x1F22, 0xF, 0, func_ov005_0232d955_unk },
    { 0x0FFF, 0xF, 0, func_ov005_02319711_unk },
    { 0x1F63, 0xF, 0, func_ov005_0232e20d_unk },
    { 0x1D02, 0xF, 0, func_ov005_0231a1d1_unk },
    { 0x11A6, 0xF, 0, func_ov005_0231a1d1_unk },
    { 0x1565, 0xF, 0, func_ov005_0231a1d1_unk },
    { 0x1627, 0x3, 0, func_ov005_0231a1d1_unk },
    { 0x1F95, 0xF, 0, func_ov005_023107d9_unk },
    { 0x2074, 0xF, 0, func_ov005_0233058d_unk },
    { 0x208E, 0xF, 1, func_ov005_023305e5_unk },
    { 0x198C, 0xF, 0, func_ov005_02313365_unk },
    { 0x17DB, 0xF, 0, func_ov005_02323ced_unk },
    { 0x17DA, 0xF, 0, func_ov005_02323ae1_unk },
    { 0x0E06, 0xF, 0, func_ov005_023169b5_unk },
    { 0x0DB8, 0xF, 0, func_ov005_023169b5_unk },
    { 0x2014, 0xF, 0, func_ov005_0232f495_unk },
    { 0x10F8, 0xF, 0, func_ov005_02310ee4 },
    { 0x10F9, 0xF, 0, func_ov005_02310ee4 },
    { 0x10FA, 0xF, 0, func_ov005_02310ee4 },
    { 0x10FB, 0xF, 0, func_ov005_02310ee4 },
    { 0x10FC, 0xF, 0, func_ov005_02310ee4 },
    { 0x12E8, 0xF, 0, func_ov005_02310ee4 },
    { 0x141F, 0xF, 0, func_ov005_02310ee4 },
    { 0x1EDC, 0xF, 0, func_ov005_02310ee4 },
    { 0x15E7, 0xF, 0, func_ov005_023107d9_unk },
    { 0x1EBD, 0xF, 0, func_ov005_0232c8bd_unk },
    { 0x23A2, 0xF, 0, func_ov005_02314dbd_unk },
    { 0x2066, 0xF, 0, func_ov005_02330229_unk },
    { 0x1FC9, 0xF, 0, DuelAI_HasEnoughEffectTargets },
    { 0x1562, 0xF, 0, func_ov005_0231fa29_unk },
    { 0x1626, 0xF, 0, DuelAI_HasEnoughEffectTargets },
    { 0x1445, 0xF, 0, func_ov005_0231dbd5_unk },
    { 0x1811, 0xF, 0, DuelAI_HasEnoughEffectTargets },
    { 0x159C, 0xF, 0, func_ov005_0231fb09_unk },
    { 0x20A0, 0xF, 0, DuelAI_HasEnoughEffectTargets }, // Fossil Dig
    { 0x2312, 0xF, 0, DuelAI_CheckEffectMode },
    { 0x23AB, 0xF, 0, DuelAI_CheckEffectMode },
    { 0x247B, 0xF, 0, DuelAI_CheckEffectMode },
    { 0x2494, 0xF, 0, DuelAI_CheckEffectMode },
    { 0x247F, 0xF, 0, func_ov005_02335339_unk },
    { 0x14D0, 0xF, 0, DuelAI_CheckEffectMode },
    { 0x2483, 0xF, 0, DuelAI_CheckEffectMode },
    { 0x1A10, 0xF, 0, DuelAI_HasEnoughEffectTargets },
    { 0x1D24, 0xF, 0, DuelAI_HasEnoughEffectTargets },
    { 0x1EBC, 0xF, 0, func_ov005_0232c895_unk },
    { 0x1F6B, 0xF, 0, func_ov005_0232e5c5_unk },
    { 0x1FC8, 0xF, 0, func_ov005_02310939_unk },
    { 0x2321, 0xF, 0, func_ov005_023341b1_unk },
    { 0x0E7D, 0xF, 0, func_ov005_02318735_unk },
    { 0x1D19, 0x0, 0, func_ov005_02329ff5_unk },
    { 0x1D19, 0x3, 0, func_ov005_023107c1_unk },
    { 0x159A, 0xF, 0, func_ov005_023107c1_unk },
    { 0x175C, 0xF, 0, func_ov005_023107c1_unk },
    { 0x21BC, 0xF, 0, DuelAI_HasEnoughEffectTargets },
    { 0x1BEF, 0xF, 8, func_ov005_0231231d_unk },
    { 0x1D1C, 0xF, 0, func_ov005_023123b0 },
    { 0x1748, 0xF, 0, func_ov005_023123b0 },
    { 0x16D2, 0xF, 0, func_ov005_023107c1_unk },
    { 0x1DD3, 0xF, 0, func_ov005_023123b0 },
    { 0x209F, 0xF, 0, func_ov005_023123b0 },
    { 0x0DBD, 0xF, 0, func_ov005_023123b0 },
    { 0x0E88, 0x3, 0, func_ov005_023123b0 },
    { 0x1F6F, 0xF, 0, func_ov005_023123b0 },
    { 0x1BF9, 0xF, 0, func_ov005_023258f5_unk },
    { 0x1E6D, 0xF, 0, func_ov005_023258f5_unk },
    { 0x196F, 0xF, 0, func_ov005_023258f5_unk },
    { 0x2126, 0xF, 0, func_ov005_023123b0 },
    { 0x0DB0, 0xF, 0, func_ov005_023123b0 },
    { 0x1EF8, 0xF, 0, func_ov005_0232d751_unk },
    { 0x1DC7, 0xF, 0, func_ov005_023123b0 },
    { 0x12EC, 0xF, 0, func_ov005_023123b0 },
    { 0x2255, 0xF, 0, func_ov005_02332fb9_unk },
    { 0x21F7, 0xF, 0, func_ov005_023123b0 },
    { 0x1C90, 0xF, 0, func_ov005_023258f5_unk },
    { 0x203D, 0xF, 0, func_ov005_023123b0 },
    { 0x1DC3, 0xF, 0, func_ov005_023123b0 },
    { 0x1776, 0xF, 0, func_ov005_023123b0 },
    { 0x1D22, 0x3, 0, func_ov005_0232a355_unk },
    { 0x23A5, 0x3, 0, func_ov005_0232a355_unk },
    { 0x20DD, 0xF, 0, func_ov005_023107d9_unk },
    { 0x145A, 0xF, 0, func_ov005_0231dcd9_unk },
    { 0x1CBE, 0xF, 0, func_ov005_023107d9_unk },
    { 0x131F, 0xF, 0, func_ov005_0231ba05_unk },
    { 0x248A, 0xF, 0, func_ov005_023123b0 },
    { 0x1A7E, 0xF, 0, DuelAI_CheckFusion },
    { 0x1A7F, 0xF, 0, DuelAI_CheckFusion },
    { 0x1921, 0xF, 0, DuelAI_CheckFusion },
    { 0x1CD5, 0xF, 0, DuelAI_CheckFusion },
    { 0x1F06, 0xF, 0, DuelAI_CheckIndexedFusion },
    { 0x1920, 0xF, 0, DuelAI_CheckIndexedFusion },
    { 0x231C, 0xF, 0, DuelAI_CheckIndexedFusion },
    { 0x0EA4, 0xF, 0, DuelAI_CheckFusion },
    { 0x1D15, 0xF, 0, DuelAI_CheckFusion },
    { 0x1A5C, 0xF, 0, DuelAI_CheckFusion },
    { 0x1C5E, 0xF, 0, DuelAI_CheckFusion },
    { 0x22D6, 0xF, 0, DuelAI_CheckFusion },
    { 0x24B7, 0xF, 0, DuelAI_CheckFusion },
    { 0x12E5, 0xF, 0, DuelAI_CheckFusion },
    { 0x1303, 0xF, 0, DuelAI_CheckFusion },
    { 0x18FE, 0xF, 0, DuelAI_CheckFusion },
    { 0x149C, 0x3, 0, DuelAI_CheckFusion },
    { 0x0EA3, 0xF, 0, DuelAI_CheckFusion },
    { 0x1D2A, 0xF, 0, func_ov005_0232a5f5_unk },
    { 0x23C7, 0x4, 0, func_ov005_02334e31_unk },
    { 0x1247, 0xF, 1, func_ov005_02313c99_unk },
    { 0x1245, 0xF, 1, func_ov005_02313c99_unk },
    { 0x1244, 0xF, 1, func_ov005_02313c99_unk },
    { 0x1248, 0xF, 1, func_ov005_02313c99_unk },
    { 0x124A, 0xF, 1, func_ov005_02313c99_unk },
    { 0x124B, 0xF, 1, func_ov005_02313c99_unk },
    { 0x124D, 0xF, 1, func_ov005_02313c99_unk },
    { 0x125C, 0xF, 1, func_ov005_02313c99_unk },
    { 0x125A, 0xF, 1, func_ov005_02313c99_unk },
    { 0x125F, 0xF, 1, func_ov005_02313c99_unk },
    { 0x125E, 0xF, 1, func_ov005_02313c99_unk },
    { 0x1262, 0xF, 1, func_ov005_02313c99_unk },
    { 0x1261, 0xF, 1, func_ov005_02313c99_unk },
    { 0x1277, 0xF, 1, func_ov005_02313c99_unk },
    { 0x12C2, 0xF, 1, func_ov005_02313c99_unk },
    { 0x13EF, 0xF, 1, func_ov005_02313c99_unk },
    { 0x1438, 0xF, 1, func_ov005_02313c99_unk },
    { 0x1442, 0xF, 1, func_ov005_02313c99_unk },
    { 0x15E1, 0xF, 1, func_ov005_02313c99_unk },
    { 0x1659, 0xF, 1, func_ov005_02313c99_unk },
    { 0x1699, 0xF, 1, func_ov005_02313c99_unk },
    { 0x18CE, 0xF, 1, func_ov005_02313c99_unk },
    { 0x18CF, 0xF, 1, func_ov005_02313c99_unk },
    { 0x1698, 0xF, 1, func_ov005_02313c99_unk },
    { 0x1716, 0xF, 1, func_ov005_02313c99_unk },
    { 0x19D9, 0xF, 1, func_ov005_02313c99_unk },
    { 0x1AC2, 0xF, 1, func_ov005_02313c99_unk },
    { 0x1B55, 0xF, 1, func_ov005_02313c99_unk },
    { 0x1B56, 0xF, 1, func_ov005_02313c99_unk },
    { 0x212B, 0xF, 1, func_ov005_02313c99_unk },
    { 0x21DD, 0xF, 1, func_ov005_02313c99_unk },
    { 0x2282, 0xF, 1, func_ov005_02313c99_unk },
    { 0x24B6, 0xF, 1, func_ov005_02313c99_unk },
    { 0x23DE, 0xF, 1, func_ov005_02313c99_unk },
    { 0x1B54, 0xF, 0, func_ov005_023107c1_unk },
    { 0x1247, 0xF, 0, func_ov005_02313c99_unk },
    { 0x1245, 0xF, 0, func_ov005_02313c99_unk },
    { 0x1244, 0xF, 0, func_ov005_02313c99_unk },
    { 0x1248, 0xF, 0, func_ov005_02313c99_unk },
    { 0x124A, 0xF, 0, func_ov005_02313c99_unk },
    { 0x124B, 0xF, 0, func_ov005_02313c99_unk },
    { 0x124D, 0xF, 0, func_ov005_02313c99_unk },
    { 0x125C, 0xF, 0, func_ov005_02313c99_unk },
    { 0x125A, 0xF, 0, func_ov005_02313c99_unk },
    { 0x125F, 0xF, 0, func_ov005_02313c99_unk },
    { 0x125E, 0xF, 0, func_ov005_02313c99_unk },
    { 0x1262, 0xF, 0, func_ov005_02313c99_unk },
    { 0x1261, 0xF, 0, func_ov005_02313c99_unk },
    { 0x1277, 0xF, 0, func_ov005_02313c99_unk },
    { 0x12C2, 0xF, 0, func_ov005_02313c99_unk },
    { 0x13EF, 0xF, 0, func_ov005_02313c99_unk },
    { 0x1438, 0xF, 0, func_ov005_02313c99_unk },
    { 0x1442, 0xF, 0, func_ov005_02313c99_unk },
    { 0x15E1, 0xF, 0, func_ov005_02313c99_unk },
    { 0x1659, 0xF, 0, func_ov005_02313c99_unk },
    { 0x1699, 0xF, 0, func_ov005_02313c99_unk },
    { 0x18CE, 0xF, 0, func_ov005_02313c99_unk },
    { 0x18CF, 0xF, 0, func_ov005_02313c99_unk },
    { 0x1698, 0xF, 0, func_ov005_02313c99_unk },
    { 0x1716, 0xF, 0, func_ov005_02313c99_unk },
    { 0x19D9, 0xF, 0, func_ov005_02313c99_unk },
    { 0x1AC2, 0xF, 0, func_ov005_02313c99_unk },
    { 0x1B55, 0xF, 0, func_ov005_02313c99_unk },
    { 0x1B56, 0xF, 0, func_ov005_02313c99_unk },
    { 0x212B, 0xF, 0, func_ov005_02313c99_unk },
    { 0x21DD, 0xF, 0, func_ov005_02313c99_unk },
    { 0x2282, 0xF, 0, func_ov005_02313c99_unk },
    { 0x24B6, 0xF, 0, func_ov005_02313c99_unk },
    { 0x23DE, 0xF, 0, func_ov005_02313c99_unk },
    { 0x1C8F, 0xF, 0, func_ov005_023123b0 },
    { 0x212D, 0xF, 0, func_ov005_023123b0 },
    { 0x12CC, 0xF, 0, func_ov005_023123b0 },
    { 0x1888, 0xF, 0, func_ov005_02324c69_unk },
    { 0x1790, 0xF, 0, func_ov005_02323455_unk },
    { 0x1548, 0xF, 0, func_ov005_0231f8d5_unk },
    { 0x0DAE, 0xF, 0, func_ov005_023123b0 },
    { 0x1B26, 0xF, 0, func_ov005_023123b0 },
    { 0x2096, 0xF, 0, func_ov005_023123b0 },
    { 0x1C3C, 0xF, 0, func_ov005_02328df1_unk },
    { 0x1D92, 0xF, 0, func_ov005_02328df1_unk },
    { 0x1C50, 0xF, 0, func_ov005_023123b0 },
    { 0x21D0, 0xF, 0, func_ov005_023123b0 },
    { 0x1DC9, 0xF, 0, func_ov005_0232b7b1_unk },
    { 0x2275, 0xF, 0, func_ov005_023330cd_unk },
    { 0x244A, 0xF, 0, func_ov005_023330cd_unk },
    { 0x2008, 0xF, 0, func_ov005_0232d3a1_unk },
    { 0x23B2, 0xF, 0, func_ov005_0232a66d_unk },
    { 0x2169, 0xF, 0, func_ov005_0232a66d_unk },
    { 0x2091, 0xF, 0, func_ov005_0232a66d_unk },
    { 0x1D2D, 0xF, 0, func_ov005_0232a66d_unk },
    { 0x1CF5, 0xF, 0, func_ov005_023107d9_unk },
    { 0x1F5F, 0xF, 0, func_ov005_0232e1a1_unk },
    { 0x1FB5, 0xF, 0, func_ov005_0232ef6d_unk },
    { 0x2214, 0xF, 0, func_ov005_0232ef6d_unk },
    { 0x23E0, 0xF, 0, func_ov005_0232a66d_unk },
    { 0x2313, 0xF, 0, func_ov005_02334035_unk },
    { 0x1F89, 0xF, 0, func_ov005_0232edad_unk },
    { 0x12D5, 0xF, 0, func_ov005_0231ac25_unk },
    { 0x1F78, 0x3, 0, func_ov005_0232e889_unk },
    { 0x20D0, 0xF, 0, func_ov005_02316695_unk },
    { 0x18C6, 0xF, 0, func_ov005_02316695_unk },
    { 0x0E13, 0xF, 0, func_ov005_02313349_unk },
    { 0x1281, 0xF, 0, func_ov005_02313349_unk },
    { 0x1284, 0xF, 0, func_ov005_02313349_unk },
    { 0x219B, 0xF, 0, func_ov005_02313349_unk },
    { 0x1BB8, 0xF, 0, func_ov005_02313349_unk },
    { 0x0E56, 0xF, 0, func_ov005_02313349_unk },
    { 0x2431, 0xF, 0, func_ov005_023107d9_unk },
    { 0x0E51, 0xF, 0, func_ov005_02313349_unk },
    { 0x2432, 0xF, 0, func_ov005_023107d9_unk },
    { 0x0E4C, 0xF, 0, func_ov005_02313349_unk },
    { 0x2430, 0xF, 0, func_ov005_02313349_unk },
    { 0x221E, 0xF, 0, func_ov005_02313349_unk },
    { 0x1AD6, 0xF, 0, func_ov005_02313349_unk },
    { 0x1AD7, 0xF, 0, func_ov005_02313349_unk },
    { 0x1AD8, 0xF, 0, func_ov005_02313349_unk },
    { 0x2259, 0xF, 0, func_ov005_0233300d_unk },
    { 0x1C84, 0xF, 0, func_ov005_02311161_unk },
    { 0x21FC, 0xF, 0, func_ov005_02310e45_unk },
    { 0x210C, 0xF, 0, func_ov005_023113a9_unk },
    { 0x1F99, 0xF, 0, func_ov005_0232eea9_unk },
    { 0x1322, 0xF, 0, func_ov005_0231bb21_unk },
    { 0x169A, 0xF, 0, func_ov005_02321f1d_unk },
    { 0x1EDF, 0xF, 0, func_ov005_0231bb21_unk },
    { 0x12D1, 0xF, 0, func_ov005_02316695_unk },
    { 0x12C3, 0xF, 0, func_ov005_02316695_unk },
    { 0x12FC, 0xF, 0, func_ov005_02316695_unk },
    { 0x0DB5, 0xF, 0, func_ov005_02316695_unk },
    { 0x0E08, 0xF, 0, func_ov005_02316695_unk },
    { 0x21E1, 0xF, 0, func_ov005_02316695_unk },
    { 0x1B41, 0x4, 0, func_ov005_02316695_unk },
    { 0x1B42, 0x4, 0, func_ov005_02316695_unk },
    { 0x1B43, 0x4, 0, func_ov005_02316695_unk },
    { 0x218B, 0xF, 0, func_ov005_02316695_unk },
    { 0x14E6, 0xF, 0, func_ov005_0231f08d_unk },
    { 0x13EB, 0xF, 0, func_ov005_0231ce85_unk },
    { 0x2419, 0xF, 0, func_ov005_02310c30 },
    { 0x205A, 0xF, 2, DuelAI_HasEnoughEffectTargets },
    { 0x1F90, 0xF, 2, DuelAI_HasEnoughEffectTargets },
    { 0x1876, 0xF, 0, func_ov005_02324ad9_unk },
    { 0x2254, 0xF, 0, func_ov005_02324ad9_unk },
    { 0x1FF4, 0xF, 0, func_ov005_02324ad9_unk },
    { 0x2175, 0xF, 0, func_ov005_02324ad9_unk },
    { 0x1F6A, 0xF, 0, func_ov005_0232e5a5_unk },
    { 0x2013, 0xF, 0, func_ov005_02310c30 },
    { 0x1E40, 0xF, 0, func_ov005_02310c30 },
    { 0x0E1A, 0xF, 0, func_ov005_02310c30 },
    { 0x2102, 0xF, 0, func_ov005_02310c30 },
    { 0x1E32, 0x4, 0, func_ov005_02310c30 },
    { 0x1E33, 0x4, 0, func_ov005_02310c30 },
    { 0x201D, 0xF, 0, func_ov005_02310c30 },
    { 0x1DD0, 0xF, 0, func_ov005_0232b889_unk },
    { 0x2167, 0xF, 0, func_ov005_02310c30 },
    { 0x246D, 0xF, 0, func_ov005_02310c30 },
    { 0x246E, 0xF, 0, func_ov005_02310c30 },
    { 0x2204, 0x4, 0, func_ov005_02332c09_unk },
    { 0x202D, 0x4, 0, func_ov005_0232ff55_unk },
    { 0x22C0, 0xF, 0, func_ov005_02333d51_unk },
    { 0x15E3, 0xF, 0, func_ov005_02310c30 },
    { 0x21C6, 0xF, 0, func_ov005_023107c1_unk },
    { 0x0E3F, 0xF, 0, func_ov005_02310c30 },
    { 0x1EC1, 0xF, 0, func_ov005_02310c30 },
    { 0x22F3, 0xF, 0, func_ov005_02310c30 },
    { 0x1F0E, 0xF, 0, func_ov005_023107c1_unk },
    { 0x2165, 0xF, 0, func_ov005_02310c30 },
    { 0x1D43, 0xF, 0, func_ov005_0232a7e1_unk },
    { 0x0EA9, 0xF, 0, func_ov005_02318e05_unk },
    { 0x1DC2, 0xF, 0, func_ov005_023107c1_unk },
    { 0x1F5B, 0xF, 0, func_ov005_0232a7e1_unk },
    { 0x1F99, 0xF, 0, func_ov005_0232eee1_unk },
    { 0x1FA9, 0xF, 0, DuelAI_CheckEffectMode },
    { 0x1F34, 0xF, 0, func_ov005_0232dad5_unk },
    { 0x246C, 0xF, 0, func_ov005_02310c30 },
    { 0x0E05, 0xF, 0, func_ov005_02310c30 },
    { 0x1A74, 0xF, 0, func_ov005_02326a11_unk },
    { 0x219C, 0xF, 0, DuelAI_CheckEffectMode },
    { 0x2309, 0xF, 0, func_ov005_02329755_unk },
    { 0x1CB7, 0xF, 0, func_ov005_02329755_unk },
    { 0x2385, 0xF, 0, func_ov005_02329755_unk },
    { 0x12C5, 0xF, 0, func_ov005_0231aa0d_unk },
    { 0x2256, 0xF, 0, func_ov005_02312304 },
    { 0x0EB0, 0xF, 0, func_ov005_02318ec9_unk },
    { 0x204A, 0x3, 0, func_ov005_02330091_unk },
    { 0x1EFA, 0xF, 0, func_ov005_0232d775_unk },
    { 0x0E9D, 0xF, 0, func_ov005_02318d8d_unk },
    { 0x167D, 0xF, 0, DuelAI_HasEnoughEffectTargets },
    { 0x167E, 0xF, 0, func_ov005_02321d55_unk },
    { 0x1713, 0xF, 0, func_ov005_02322bb9_unk },
    { 0x187E, 0xF, 0, func_ov005_02324bdd_unk },
    { 0x195C, 0xF, 0, func_ov005_02325871_unk },
    { 0x1AD1, 0xF, 0, func_ov005_023273bd_unk },
    { 0x1DC6, 0xF, 0, func_ov005_0232b799_unk },
    { 0x18A3, 0xF, 0, func_ov005_02324ee9_unk },
    { 0x1F3E, 0xF, 0, func_ov005_02324ee9_unk },
    { 0x20E6, 0xF, 0, func_ov005_02324ee9_unk },
    { 0x10E4, 0xF, 0, DuelAI_CheckEffectMode },
    { 0x1476, 0xF, 0, func_ov005_02312304 },
    { 0x165B, 0xF, 0, func_ov005_02312304 },
    { 0x0EB5, 0xF, 0, func_ov005_02312304 },
    { 0x21B8, 0x4, 0, func_ov005_02312304 },
    { 0x1E5A, 0x4, 0, func_ov005_02312304 },
    { 0x216E, 0x4, 0, func_ov005_02312304 },
    { 0x216A, 0x4, 0, func_ov005_02312304 },
    { 0x2415, 0x4, 0, func_ov005_02312304 },
    { 0x1FDE, 0xF, 0, func_ov005_02312304 },
    { 0x20B9, 0x4, 0, func_ov005_02312304 },
    { 0x1BFA, 0xF, 0, func_ov005_02310ca9_unk },
    { 0x2146, 0xF, 0, func_ov005_02312304 },
    { 0x1FE8, 0xF, 0, func_ov005_0232748d_unk },
    { 0x1AF5, 0xF, 0, func_ov005_0232748d_unk },
    { 0x216F, 0xF, 0, func_ov005_02310c30 },
    { 0x24A3, 0xF, 0, func_ov005_02310c30 },
    { 0x1F2D, 0x4, 0, func_ov005_0232daa9_unk },
    { 0x2205, 0x4, 0, func_ov005_02332c35_unk },
    { 0x22D7, 0xF, 0, func_ov005_02312304 },
    { 0x20B8, 0xF, 0, func_ov005_02312304 },
    { 0x21E8, 0xF, 0, func_ov005_023201f1_unk },
    { 0x15B8, 0xF, 0, func_ov005_023201f1_unk },
    { 0x1F76, 0xF, 0, func_ov005_0232e7b1_unk },
    { 0x0E39, 0x3, 0, DuelAI_CheckEffectMode },
    { 0x19D8, 0x3, 0, DuelAI_HasEnoughEffectTargets },
    { 0x1232, 0x3, 0, DuelAI_HasEnoughEffectTargets },
    { 0x23B5, 0xF, 0, func_ov005_02334c7d_unk },
    { 0x15E2, 0x3, 0, func_ov005_023207e5_unk },
    { 0x0E12, 0xF, 0, DuelAI_CheckEffectMode },
    { 0x20FB, 0xF, 0, DuelAI_CheckEffectMode },
    { 0x2277, 0x3, 0, func_ov005_023107d9_unk },
    { 0x1F8C, 0xF, 0, DuelAI_CheckEffectMode },
    { 0x2086, 0xF, 0, func_ov005_02314d49_unk },
    { 0x2113, 0xF, 0, DuelAI_CheckEffectMode },
    { 0x0E40, 0xF, 0, DuelAI_CheckEffectMode },
    { 0x2402, 0xF, 0, DuelAI_CheckEffectMode },
    { 0x1B5C, 0x3, 0, DuelAI_CheckEffectMode },
    { 0x2273, 0xF, 0, func_ov005_02314c39_unk },
    { 0x1DFF, 0xF, 0, func_ov005_02314c39_unk },
    { 0x0EAF, 0xF, 0, func_ov005_02314c39_unk },
    { 0x1C13, 0xF, 0, func_ov005_02328a21_unk },
    { 0x22FA, 0xF, 0, func_ov005_02312304 },
    { 0x1B53, 0xF, 0, func_ov005_02312304 },
    { 0x0DBE, 0xF, 0, func_ov005_02316dc5_unk },
    { 0x0E32, 0xF, 0, func_ov005_02317f7d_unk },
    { 0x0E6E, 0xF, 0, func_ov005_02314c39_unk },
    { 0x12EA, 0xF, 0, func_ov005_02314d49_unk },
    { 0x1366, 0xF, 0, func_ov005_02314d49_unk },
    { 0x23B6, 0xF, 0, func_ov005_02314d49_unk },
    { 0x1F72, 0xF, 0, func_ov005_02314d49_unk },
    { 0x1B65, 0xF, 0, func_ov005_02314c39_unk },
    { 0x1F87, 0xF, 0, func_ov005_02314c39_unk },
    { 0x232B, 0xF, 0, func_ov005_02314c39_unk },
    { 0x137D, 0xF, 0, func_ov005_02314d49_unk },
    { 0x1536, 0xF, 0, func_ov005_02314c69_unk },
    { 0x20AB, 0xF, 0, func_ov005_02314c39_unk },
    { 0x15E6, 0xF, 0, func_ov005_02314c39_unk },
    { 0x0E48, 0xF, 0, func_ov005_02314c39_unk },
    { 0x23E2, 0xF, 0, func_ov005_02314c39_unk },
    { 0x24B8, 0xF, 0, func_ov005_02312304 },
    { 0x2482, 0xF, 0, func_ov005_02312304 },
    { 0x18CC, 0xF, 0, func_ov005_023250e5_unk },
    { 0x1D5F, 0xF, 0, func_ov005_023270d5_unk },
    { 0x1A9B, 0xF, 0, func_ov005_023270d5_unk },
    { 0x231A, 0xF, 0, func_ov005_023270d5_unk },
    { 0x14F7, 0xF, 0, func_ov005_02314c39_unk },
    { 0x1880, 0xF, 0, func_ov005_02314c39_unk },
    { 0x1881, 0xF, 0, func_ov005_02314c39_unk },
    { 0x23A6, 0xF, 0, func_ov005_0233493d_unk },
    { 0x19D7, 0xF, 0, func_ov005_02326019_unk },
    { 0x1A36, 0xF, 0, func_ov005_0232680d_unk },
    { 0x1A12, 0xF, 0, func_ov005_02314c39_unk },
    { 0x1C95, 0xF, 0, func_ov005_02314c39_unk },
    { 0x1D2F, 0xF, 0, func_ov005_02314c39_unk },
    { 0x1DD4, 0xF, 0, func_ov005_02314d49_unk },
    { 0x1E4A, 0xF, 0, func_ov005_02314d49_unk },
    { 0x0DAD, 0xF, 0, func_ov005_02314c39_unk },
    { 0x200E, 0xF, 0, func_ov005_02314c39_unk },
    { 0x201B, 0xF, 0, func_ov005_02314c39_unk },
    { 0x20CB, 0xF, 0, func_ov005_02331169_unk },
    { 0x1F7C, 0xF, 0, func_ov005_02312389_unk },
    { 0x2005, 0xF, 0, func_ov005_0232f325_unk },
    { 0x0DB4, 0xF, 0, func_ov005_02316641_unk },
    { 0x1DDC, 0xF, 0, func_ov005_02314c39_unk },
    { 0x1B5F, 0xF, 0, func_ov005_02314c39_unk },
    { 0x1365, 0xF, 0, func_ov005_0231c425_unk },
    { 0x1ECD, 0xF, 0, func_ov005_0232ccf9_unk },
    { 0x1A98, 0xF, 0, func_ov005_02326d71_unk },
    { 0x1C92, 0xF, 0, func_ov005_02326d71_unk },
    { 0x22D9, 0xF, 0, func_ov005_02326d71_unk },
    { 0x1C37, 0xF, 0, func_ov005_02326d71_unk },
    { 0x15ED, 0xF, 0, func_ov005_02320829_unk },
    { 0x1A2B, 0xF, 0, func_ov005_02320829_unk },
    { 0x1A2C, 0xF, 0, func_ov005_02320829_unk },
    { 0x1A2D, 0xF, 0, func_ov005_02320829_unk },
    { 0x1A2E, 0xF, 0, func_ov005_02320829_unk },
    { 0x1D90, 0xF, 0, func_ov005_02326d71_unk },
    { 0x1E22, 0xF, 0, func_ov005_02326d71_unk },
    { 0x1DB1, 0xF, 0, func_ov005_02326d71_unk },
    { 0x20C7, 0xF, 0, func_ov005_02326d71_unk },
    { 0x236A, 0xF, 0, func_ov005_02310c30 },
    { 0x2235, 0xF, 0, func_ov005_02332d69_unk },
    { 0x237A, 0xF, 0, func_ov005_02334601_unk },
    { 0x22EF, 0xF, 0, func_ov005_02316845_unk },
    { 0x1E83, 0xF, 0, func_ov005_0232c72d_unk },
    { 0x0EA8, 0xF, 0, func_ov005_02318ddd_unk },
    { 0x1EE0, 0x3, 0, func_ov005_0232d019_unk },
    { 0x1EC2, 0xF, 0, func_ov005_0232c909_unk },
    { 0x1A13, 0xF, 0, func_ov005_02326629_unk },
    { 0x1E43, 0xF, 0, func_ov005_02315f65_unk },
    { 0x0DB2, 0xF, 0, func_ov005_02315f65_unk },
    { 0x23BF, 0xF, 0, func_ov005_02315f65_unk },
    { 0x1C58, 0xF, 0, func_ov005_02315f65_unk },
    { 0x21D4, 0xF, 0, func_ov005_02315f65_unk },
    { 0x200C, 0xF, 0, func_ov005_02315f65_unk },
    { 0x2025, 0xF, 0, func_ov005_02315f65_unk },
    { 0x223B, 0xF, 0, func_ov005_02315f65_unk },
    { 0x231F, 0xF, 0, func_ov005_02315f65_unk },
    { 0x0D6B, 0xF, 0, func_ov005_02315f65_unk },
    { 0x1B27, 0xF, 0, func_ov005_023277cd_unk },
    { 0x1F75, 0xF, 0, func_ov005_02326d71_unk },
    { 0x1FB3, 0xF, 0, func_ov005_02326d71_unk },
    { 0x2083, 0xF, 0, func_ov005_02326d71_unk },
    { 0x1FFD, 0xF, 0, DuelAI_CheckEffectMode },
    { 0x204F, 0x4, 0, func_ov005_023107c1_unk },
    { 0x0E2B, 0xF, 0, func_ov005_02314c69_unk },
    { 0x0E2E, 0xF, 0, func_ov005_02314c69_unk },
    { 0x2219, 0xF, 0, DuelAI_HasEnoughEffectTargets },
    { 0x2054, 0x3, 0, DuelAI_HasEnoughEffectOptions },
    { 0x1E4D, 0x3, 0, func_ov005_0232c219_unk },
    { 0x21DC, 0x3, 0, func_ov005_023328dd_unk },
    { 0x21D1, 0xF, 0, func_ov005_02310c08 },
    { 0x15A3, 0xF, 0, func_ov005_02310ca9_unk },
    { 0x140B, 0xF, 0, func_ov005_02310ca9_unk },
    { 0x1889, 0xF, 0, func_ov005_02310ca9_unk },
    { 0x20BA, 0xF, 0, func_ov005_02310ca9_unk },
    { 0x0D70, 0xF, 0, func_ov005_02310ca9_unk },
    { 0x146F, 0x3, 0, func_ov005_02312304 },
    { 0x1C66, 0x3, 0, func_ov005_02328fc1_unk },
    { 0x1FD2, 0x3, 0, DuelAI_CheckEffectMode },
    { 0x23FC, 0xF, 0, func_ov005_02334f31_unk },
    { 0x1870, 0xF, 0, func_ov005_023248dd_unk },
    { 0x1871, 0xF, 0, func_ov005_023248dd_unk },
    { 0x1872, 0xF, 0, func_ov005_023248dd_unk },
    { 0x247D, 0xF, 0, func_ov005_02310c08 },
    { 0x2449, 0xF, 0, func_ov005_023107d9_unk },
    { 0x1D3A, 0xF, 0, func_ov005_0232a755_unk },
    { 0x1EEA, 0x3, 0, func_ov005_0232d411_unk },
    { 0x22EA, 0xF, 0, func_ov005_02333f19_unk },
    { 0x1D35, 0xF, 0, func_ov005_0231b23d_unk },
    { 0x12F3, 0xF, 0, func_ov005_0231b23d_unk },
    { 0x209B, 0x3, 0, func_ov005_02330a5d_unk },
    { 0x2115, 0xF, 0, func_ov005_023314e9_unk },
    { 0x0EAA, 0xF, 0, func_ov005_02316c71_unk },
    { 0x0DB9, 0xF, 0, func_ov005_02316c71_unk },
    { 0x0E1E, 0xF, 0, func_ov005_023107c1_unk },
    { 0x2307, 0xF, 0, func_ov005_02313349_unk },
    { 0x17A8, 0xF, 0, func_ov005_02323789_unk },
    { 0x1AF3, 0xF, 0, func_ov005_023107c1_unk },
    { 0x16CF, 0xF, 0, func_ov005_023107c1_unk },
    { 0x1923, 0xF, 0, func_ov005_023107c1_unk },
    { 0x162D, 0xF, 0, func_ov005_023107c1_unk },
    { 0x15EF, 0xF, 0, func_ov005_023107c1_unk },
    { 0x1DCD, 0xF, 0, func_ov005_023107c1_unk },
    { 0x247C, 0xF, 0, func_ov005_023107d9_unk },
    { 0x175B, 0xF, 0, func_ov005_02323235_unk },
    { 0x1D82, 0xF, 0, func_ov005_0232ac21_unk },
    { 0x2484, 0xF, 0, func_ov005_0232ac21_unk },
    { 0x1475, 0xF, 0, func_ov005_0231e0d1_unk },
    { 0x2024, 0xF, 0, func_ov005_0232bc8d_unk },
    { 0x209C, 0xF, 0, func_ov005_02330bb5_unk },
    { 0x1FF6, 0xF, 0, func_ov005_02310c08 },
    { 0x1878, 0xF, 0, func_ov005_02324bb9_unk },
    { 0x227C, 0xF, 0, func_ov005_0231084c },
    { 0x2104, 0xF, 0, func_ov005_0232bc8d_unk },
    { 0x1E2F, 0xF, 0, func_ov005_0232bc8d_unk },
    { 0x1F67, 0xF, 0, func_ov005_023107d9_unk },
    { 0x1F53, 0xF, 0, func_ov005_0232e035_unk },
    { 0x22D2, 0xF, 0, func_ov005_0232abb1_unk },
    { 0x2078, 0xF, 0, func_ov005_0232bc8d_unk },
    { 0x1D7C, 0xF, 0, func_ov005_0232abb1_unk },
    { 0x2046, 0xF, 0, func_ov005_02330019_unk },
    { 0x203A, 0xF, 0, func_ov005_0231ea09_unk },
    { 0x14CB, 0xF, 0, func_ov005_0231ea09_unk },
    { 0x1233, 0xF, 0, func_ov005_0231a1fd_unk },
    { 0x1236, 0xF, 0, func_ov005_0231a1fd_unk },
    { 0x123A, 0xF, 0, func_ov005_0231a1fd_unk },
    { 0x123C, 0xF, 0, func_ov005_0231a1fd_unk },
    { 0x123D, 0xF, 0, func_ov005_0231a1fd_unk },
    { 0x123E, 0xF, 0, func_ov005_0231a1fd_unk },
    { 0x1304, 0xF, 0, func_ov005_0231a1fd_unk },
    { 0x1305, 0xF, 0, func_ov005_0231a1fd_unk },
    { 0x198C, 0xF, 0, func_ov005_02323c45_unk },
    { 0x17DB, 0xF, 0, func_ov005_02323c45_unk },
    { 0x1436, 0x3, 0, func_ov005_0231dab9_unk },
    { 0x2487, 0xF, 0, func_ov005_023107d9_unk },
    { 0x23DF, 0xF, 0, func_ov005_02313311_unk },
    { 0x1F79, 0xF, 0, func_ov005_0232e945_unk },
    { 0x2280, 0xF, 0, func_ov005_0233320d_unk },
    { 0x2131, 0xF, 0, func_ov005_02310c08 },
    { 0x1F30, 0xF, 0, func_ov005_02313349_unk },
    { 0x174C, 0xF, 0, func_ov005_02313349_unk },
    { 0x128D, 0xF, 0, func_ov005_02313349_unk },
    { 0x208B, 0xF, 0, func_ov005_02313311_unk },
    { 0x16C0, 0xF, 0, func_ov005_02313311_unk },
    { 0x23DC, 0xF, 0, func_ov005_02313311_unk },
    { 0x15DF, 0xF, 0, func_ov005_0232071d_unk },
    { 0x1773, 0xF, 0, func_ov005_0231332d_unk },
    { 0x2274, 0xF, 0, func_ov005_02333099_unk },
    { 0x1E0C, 0xF, 0, func_ov005_0231332d_unk },
    { 0x21B5, 0xF, 0, func_ov005_02313349_unk },
    { 0x1C5C, 0xF, 0, func_ov005_02313349_unk },
    { 0x2192, 0xF, 0, func_ov005_02313349_unk },
    { 0x1A1E, 0xF, 0, func_ov005_02313349_unk },
    { 0x1B4E, 0xF, 0, func_ov005_02313349_unk },
    { 0x1D04, 0xF, 0, func_ov005_02313311_unk },
    { 0x1CFD, 0xF, 0, func_ov005_02313311_unk },
    { 0x2460, 0xF, 0, func_ov005_02313311_unk },
    { 0x1C6F, 0xF, 0, func_ov005_02313311_unk },
    { 0x1388, 0xF, 0, func_ov005_02313311_unk },
    { 0x2447, 0xF, 0, func_ov005_02313311_unk },
    { 0x24AB, 0xF, 0, func_ov005_02313311_unk },
    { 0x1C32, 0xF, 0, func_ov005_02328cad_unk },
    { 0x17F2, 0xF, 0, func_ov005_0231b035_unk },
    { 0x12E3, 0xF, 0, func_ov005_0231b035_unk },
    { 0x1711, 0xF, 0, func_ov005_0231b035_unk },
    { 0x142E, 0xF, 0, func_ov005_02310c08 },
    { 0x1D84, 0xF, 0, func_ov005_0232acc9_unk },
    { 0x1FF1, 0xF, 0, func_ov005_0231b285_unk },
    { 0x1FC4, 0xF, 0, func_ov005_02310c08 },
    { 0x1F66, 0xF, 0, func_ov005_0232e3a9_unk },
    { 0x211F, 0xF, 0, func_ov005_0232e3a9_unk },
    { 0x239B, 0xF, 0, func_ov005_0232e3a9_unk },
    { 0x12F8, 0xF, 0, func_ov005_0231b285_unk },
    { 0x145E, 0xF, 0, func_ov005_0231b285_unk },
    { 0x14E0, 0xF, 0, func_ov005_023107d9_unk },
    { 0x15FA, 0xF, 0, func_ov005_02320d19_unk },
    { 0x18C9, 0xF, 0, func_ov005_0231332d_unk },
    { 0x1C54, 0xF, 0, func_ov005_0231332d_unk },
    { 0x226E, 0xF, 0, func_ov005_02310e6d_unk },
    { 0x1F9E, 0xF, 0, func_ov005_02310e6d_unk },
    { 0x1C2A, 0xF, 0, func_ov005_02310e6d_unk },
    { 0x1F3F, 0xF, 0, func_ov005_02310e6d_unk },
    { 0x1A09, 0xF, 0, func_ov005_02310e6d_unk },
    { 0x1EA5, 0xF, 0, func_ov005_02310e95_unk },
    { 0x1727, 0xF, 0, func_ov005_02310e95_unk },
    { 0x24AF, 0xF, 0, func_ov005_02310e95_unk },
    { 0x23DB, 0xF, 0, func_ov005_02310e95_unk },
    { 0x17DA, 0xF, 0, func_ov005_02323a6d_unk },
    { 0x217E, 0xF, 0, func_ov005_023107d9_unk },
    { 0x15B4, 0xF, 0, func_ov005_023201a9_unk },
    { 0x21C1, 0xF, 0, func_ov005_023325fd_unk },
    { 0x2100, 0xF, 0, func_ov005_0232b569_unk },
    { 0x1DB0, 0xF, 0, func_ov005_0232b541_unk },
    { 0x1DBF, 0xF, 0, func_ov005_0232b591_unk },
    { 0x14C3, 0xF, 0, func_ov005_02310c08 },
    { 0x1615, 0xF, 0, func_ov005_02310c08 },
    { 0x1E97, 0xF, 0, func_ov005_02310c08 },
    { 0x1EE2, 0xF, 0, func_ov005_02310c08 },
    { 0x186A, 0xF, 0, func_ov005_02310c08 },
    { 0x23AD, 0xF, 0, func_ov005_02310ca9_unk },
    { 0x1970, 0xF, 0, func_ov005_0232591d_unk },
    { 0x1764, 0xF, 0, func_ov005_02310ce1_unk },
    { 0x1EE9, 0xF, 0, func_ov005_0232d3a1_unk },
    { 0x1BDA, 0xF, 0, func_ov005_023282b5_unk },
    { 0x1430, 0xF, 0, func_ov005_0231d9a1_unk },
    { 0x2271, 0xF, 0, func_ov005_023223e9_unk },
    { 0x2162, 0xF, 0, func_ov005_023223e9_unk },
    { 0x1BC8, 0xF, 0, func_ov005_023223e9_unk },
    { 0x16CB, 0xF, 0, func_ov005_023223e9_unk },
    { 0x16C9, 0xF, 0, func_ov005_023223e9_unk },
    { 0x1C81, 0xF, 0, func_ov005_023223e9_unk },
    { 0x1BB0, 0x3, 0, func_ov005_02327e25_unk },
    { 0x1BAE, 0x3, 0, func_ov005_02327e25_unk },
    { 0x21C3, 0xF, 0, func_ov005_02332619_unk },
    { 0x23A1, 0xF, 0, func_ov005_02317929_unk },
    { 0x0E07, 0xF, 0, func_ov005_02317929_unk },
    { 0x2168, 0xF, 0, func_ov005_02321591_unk },
    { 0x20C5, 0xF, 0, func_ov005_02321591_unk },
    { 0x164B, 0xF, 0, func_ov005_02321591_unk },
    { 0x1BD1, 0xF, 0, func_ov005_02321591_unk },
    { 0x1A35, 0xF, 0, func_ov005_02326761_unk },
    { 0x21BF, 0xF, 0, func_ov005_02321591_unk },
    { 0x2463, 0xF, 0, func_ov005_02321591_unk },
    { 0x1EAD, 0xF, 0, func_ov005_02321591_unk },
    { 0x1D8E, 0xF, 0, func_ov005_02321591_unk },
    { 0x226B, 0xF, 0, func_ov005_02321591_unk },
    { 0x234D, 0xF, 0, func_ov005_02321591_unk },
    { 0x1E99, 0xF, 0, func_ov005_02321591_unk },
    { 0x1F10, 0xF, 0, func_ov005_02321591_unk },
    { 0x1F50, 0xF, 0, func_ov005_02321591_unk },
    { 0x20F0, 0xF, 0, func_ov005_02321591_unk },
    { 0x22D5, 0xF, 0, func_ov005_02321591_unk },
    { 0x23EA, 0xF, 0, func_ov005_02321591_unk },
    { 0x230E, 0xF, 0, func_ov005_02317929_unk },
    { 0x0D48, 0xF, 2, func_ov005_023107f9_unk },
    { 0x2185, 0xF, 0, func_ov005_02310c08 },
    { 0x2121, 0xF, 0, func_ov005_02331595_unk },
    { 0x20E1, 0xF, 0, func_ov005_023107d9_unk },
    { 0x17A9, 0xF, 0, func_ov005_02310918 },
    { 0x1D12, 0xF, 0, func_ov005_02316464 },
    { 0x1D9C, 0xF, 0, func_ov005_023107c1_unk },
    { 0x2350, 0xF, 0, func_ov005_02310c08 },
    { 0x1A11, 0xF, 0, func_ov005_023265f9_unk },
    { 0x1EA0, 0xF, 0, func_ov005_0232c7fd_unk },
    { 0x202B, 0xF, 0, func_ov005_0232feb1_unk },
    { 0x2386, 0xF, 0, func_ov005_02334695_unk },
    { 0x1F9A, 0xF, 0, func_ov005_023107d9_unk },
    { 0x1F55, 0xF, 0, func_ov005_0232e05d_unk },
    { 0x20B3, 0xF, 0, func_ov005_02313349_unk },
    { 0x14E1, 0xF, 0, func_ov005_02310c08 },
    { 0x1C6E, 0xF, 0, func_ov005_02310c08 },
    { 0x1C83, 0xF, 0, func_ov005_02325765_unk },
    { 0x1B36, 0xF, 0, func_ov005_02310c08 },
    { 0x1B37, 0xF, 0, func_ov005_02310c08 },
    { 0x1E29, 0xF, 0, func_ov005_0232bbd9_unk },
    { 0x1DA8, 0xF, 0, func_ov005_0232b50d_unk },
    { 0x1C2B, 0xF, 0, func_ov005_02310e45_unk },
    { 0x15B1, 0xF, 0, func_ov005_02310e45_unk },
    { 0x15F9, 0xF, 0, func_ov005_02310e45_unk },
    { 0x1FB8, 0xF, 0, func_ov005_0232ef95_unk },
    { 0x208F, 0xF, 0, func_ov005_0233076d_unk },
    { 0x1753, 0xF, 0, func_ov005_02322e61_unk },
    { 0x1FC5, 0xF, 0, func_ov005_02310c08 },
    { 0x1962, 0xF, 0, func_ov005_02310c08 },
    { 0x1BCC, 0xF, 0, func_ov005_02310c08 },
    { 0x1BD0, 0xF, 0, func_ov005_02321591_unk },
    { 0x19C8, 0xF, 0, func_ov005_02325f65_unk },
    { 0x1BE8, 0xF, 0, func_ov005_0232866d_unk },
    { 0x211E, 0xF, 0, func_ov005_02331529_unk },
    { 0x0E79, 0xF, 0, func_ov005_02318671_unk },
    { 0x233E, 0xF, 0, func_ov005_023107c1_unk },
    { 0x2014, 0xF, 0, func_ov005_0232f4d1_unk },
    { 0x0E22, 0xF, 0, func_ov005_02311128 },
    { 0x0E23, 0xF, 0, func_ov005_02311128 },
    { 0x204C, 0xF, 0, func_ov005_02311128 },
    { 0x0E46, 0xF, 0, func_ov005_02311128 },
    { 0x1EC4, 0xF, 0, func_ov005_0232c99d_unk },
    { 0x1984, 0xF, 0, func_ov005_02325acd_unk },
    { 0x214F, 0xF, 0, func_ov005_02311128 },
    { 0x0E03, 0xF, 0, func_ov005_023175d5_unk },
    { 0x0E21, 0xF, 0, func_ov005_02317d0d_unk },
    { 0x1BC0, 0xF, 0, func_ov005_02317d0d_unk },
    { 0x1BBF, 0xF, 0, func_ov005_02317d0d_unk },
    { 0x0E20, 0xF, 0, func_ov005_02317d0d_unk },
    { 0x225C, 0xF, 0, func_ov005_02317d0d_unk },
    { 0x2428, 0xF, 0, func_ov005_023351a1_unk },
    { 0x22CA, 0xF, 0, func_ov005_02333df1_unk },
    { 0x17F6, 0xF, 0, func_ov005_02323d91_unk },
    { 0x1FE1, 0xF, 0, func_ov005_0232f1e5_unk },
    { 0x204D, 0xF, 0, func_ov005_02330141_unk },
    { 0x2259, 0xF, 0, func_ov005_02332fcd_unk },
    { 0x15EE, 0x3, 0, func_ov005_02320955_unk },
    { 0x1F74, 0x3, 0, func_ov005_02320955_unk },
    { 0x0E62, 0xF, 0, func_ov005_02311128 },
    { 0x1BAF, 0xF, 0, func_ov005_02327ec1_unk },
    { 0x2010, 0xF, 0, func_ov005_023127f9_unk },
    { 0x205F, 0xF, 0, func_ov005_023301e9_unk },
    { 0x1474, 0xF, 0, func_ov005_0231df25_unk },
    { 0x20EB, 0xF, 0, func_ov005_02331261_unk },
    { 0x22F9, 0xF, 0, func_ov005_02310c08 },
    { 0x24AD, 0xF, 0, func_ov005_02335825_unk },
    { 0x24B2, 0xF, 0, DuelAI_HasEnoughEffectTargets },
    { 0x1629, 0xF, 0, DuelAI_HasEnoughEffectTargets },
    { 0x21DB, 0xF, 2, DuelAI_HasEnoughEffectTargets },
    { 0x1714, 0xF, 2, DuelAI_HasEnoughEffectTargets },
    { 0x23E1, 0xF, 2, DuelAI_HasEnoughEffectTargets },
    { 0x17F1, 0xF, 2, DuelAI_HasEnoughEffectTargets },
    { 0x1BEF, 0xF, 2, DuelAI_HasEnoughEffectTargets },
    { 0x1DCC, 0xF, 2, DuelAI_HasEnoughEffectTargets },
    { 0x1E47, 0xF, 2, DuelAI_HasEnoughEffectTargets },
    { 0x14D2, 0xF, 0, DuelAI_HasEnoughEffectTargets },
    { 0x1664, 0xF, 0, DuelAI_HasEnoughEffectTargets },
    { 0x1B17, 0xF, 0, DuelAI_HasEnoughEffectTargets },
    { 0x1D1D, 0xF, 0, DuelAI_HasEnoughEffectTargets },
    { 0x1F2A, 0xF, 0, func_ov005_02324289_unk },
    { 0x1C4E, 0xF, 0, func_ov005_02324289_unk },
    { 0x1845, 0xF, 0, func_ov005_02324289_unk },
    { 0x1138, 0xF, 0, func_ov005_02319cd1_unk },
    { 0x200A, 0xF, 0, func_ov005_0232f409_unk },
    { 0x2006, 0xF, 0, func_ov005_0232f3dd_unk },
    { 0x1FE6, 0xF, 0, func_ov005_0232f229_unk },
    { 0x14EA, 0xF, 0, func_ov005_0231f251_unk },
    { 0x20B5, 0xF, 0, func_ov005_023310e1_unk },
    { 0x2198, 0xF, 0, func_ov005_02310d3c },
    { 0x0EB7, 0x3, 0, DuelAI_HasEnoughEffectTargets },
    { 0x1DCE, 0xF, 0, DuelAI_HasEnoughEffectTargets },
    { 0x16D6, 0xF, 2, DuelAI_HasEnoughEffectTargets },
    { 0x2012, 0xF, 0, func_ov005_0232f471_unk },
    { 0x2081, 0xF, 0, DuelAI_HasEnoughEffectTargets },
    { 0x2398, 0x4, 0, func_ov005_023107d9_unk },
    { 0x149E, 0xF, 0, func_ov005_023107c1_unk },
    { 0x204E, 0xF, 0, func_ov005_023301b5_unk },
    { 0x1D89, 0xF, 0, func_ov005_0232aebd_unk },
    { 0x20FA, 0xF, 0, func_ov005_023312f9_unk },
    { 0x17F7, 0xF, 2, DuelAI_HasEnoughEffectTargets },
    { 0x21E0, 0xF, 0, func_ov005_0231231d_unk },
    { 0x17A2, 0xF, 0, DuelAI_HasEnoughEffectTargets },
    { 0x207D, 0xF, 0, func_ov005_023305bd_unk },
    { 0x187A, 0xF, 0, func_ov005_0231f251_unk },
    { 0x210E, 0xF, 0, DuelAI_HasEnoughEffectTargets },
    { 0x1537, 0xF, 0, func_ov005_0231f80d_unk },
    { 0x1913, 0xF, 0, func_ov005_02310c80 },
    { 0x2221, 0xF, 0, func_ov005_02310c80 },
    { 0x1E1E, 0xF, 0, func_ov005_02310c80 },
    { 0x1EB8, 0xF, 0, func_ov005_02310c80 },
    { 0x2355, 0xF, 0, func_ov005_02310c80 },
    { 0x23A0, 0xF, 0, func_ov005_02310c80 },
    { 0x10E6, 0xF, 0, func_ov005_02310c80 },
    { 0x1909, 0xF, 0, func_ov005_02310c80 },
    { 0x0D6D, 0xF, 0, func_ov005_023160a9_unk },
    { 0x2471, 0xF, 0, func_ov005_023351e5_unk },
    { 0x1E66, 0xF, 0, func_ov005_02310c08 },
    { 0x0E57, 0xF, 0, func_ov005_02310c08 },
    { 0x211B, 0xF, 0, func_ov005_02310cd1_unk },
    { 0x21CB, 0xF, 0, func_ov005_02310c08 },
    { 0x1A06, 0xF, 0, func_ov005_02326289_unk },
    { 0x1F61, 0xF, 0, func_ov005_023107c1_unk },
    { 0x12CA, 0xF, 0, func_ov005_023107c1_unk },
    { 0x1509, 0xF, 0, func_ov005_023107c1_unk },
    { 0x1A76, 0xF, 0, func_ov005_023107c1_unk },
    { 0x19AC, 0xF, 0, func_ov005_023107c1_unk },
    { 0x1A6A, 0xF, 0, func_ov005_023107c1_unk },
    { 0x1A81, 0xF, 0, func_ov005_023107c1_unk },
    { 0x16D8, 0xF, 0, DuelAI_CheckEffectMode },
    { 0x13EA, 0xF, 0, func_ov005_023107c1_unk },
    { 0x17A3, 0xF, 1, func_ov005_02310a24 },
    { 0x1568, 0xF, 0, func_ov005_023107c1_unk },
    { 0x1A71, 0xF, 0, func_ov005_02310ee4 },
    { 0x199B, 0xF, 0, func_ov005_02325c81_unk },
    { 0x1600, 0xF, 0, func_ov005_02320e79_unk },
    { 0x1A0D, 0xF, 0, func_ov005_02326525_unk },
    { 0x1ABB, 0xF, 0, func_ov005_02327349_unk },
    { 0x1AF7, 0xF, 0, func_ov005_02327601_unk },
    { 0x143A, 0xF, 0, func_ov005_0231db19_unk },
    { 0x15E8, 0xF, 0, func_ov005_02320811_unk },
    { 0x17AB, 0xF, 0, func_ov005_02323799_unk },
    { 0x17AC, 0xF, 0, func_ov005_02323799_unk },
    { 0x1840, 0xF, 0, func_ov005_02323799_unk },
    { 0x1624, 0xF, 0, func_ov005_02320fd5_unk },
    { 0x1A7C, 0xF, 0, func_ov005_02310939_unk },
    { 0x1712, 0xF, 0, func_ov005_023228a1_unk },
    { 0x1636, 0xF, 0, func_ov005_02321521_unk },
    { 0x1717, 0xF, 0, func_ov005_02322c3d_unk },
    { 0x1925, 0xF, 0, func_ov005_023253d5_unk },
    { 0x16A0, 0xF, 0, func_ov005_02322025_unk },
    { 0x13FC, 0xF, 0, func_ov005_0231d37d_unk },
    { 0x1638, 0xF, 0, func_ov005_02321569_unk },
    { 0x17F5, 0xF, 0, func_ov005_02323d55_unk },
    { 0x157A, 0xF, 0, func_ov005_02310c08 },
    { 0x15FF, 0xF, 0, func_ov005_02320dd5_unk },
    { 0x12ED, 0xF, 0, func_ov005_0231b139_unk },
    { 0x169E, 0xF, 0, func_ov005_02321fa9_unk },
    { 0x17A1, 0xF, 0, func_ov005_02323661_unk },
    { 0x1945, 0xF, 0, func_ov005_02310939_unk },
    { 0x1857, 0xF, 0, func_ov005_02324651_unk },
    { 0x19B2, 0xF, 0, func_ov005_023107c1_unk },
    { 0x19AE, 0xF, 0, func_ov005_02325e95_unk },
    { 0x153C, 0xF, 0, func_ov005_0231f855_unk },
    { 0x1A42, 0xF, 0, func_ov005_023268a9_unk },
    { 0x1DDF, 0xF, 2, DuelAI_HasEnoughEffectTargets },
    { 0x1BDE, 0xF, 0, func_ov005_0232842d_unk },
    { 0x1A31, 0xF, 0, func_ov005_0232665d_unk },
    { 0x1988, 0xF, 0, func_ov005_02310961_unk },
    { 0x1A7B, 0xF, 0, func_ov005_02326a39_unk },
    { 0x169D, 0x3, 0, DuelAI_CheckArchfiendsOath },
    { 0x195B, 0xF, 0, func_ov005_02325849_unk },
    { 0x1A0F, 0xF, 0, func_ov005_023265d9_unk },
    { 0x12FA, 0xF, 0, func_ov005_0231b4c1_unk },
    { 0x132E, 0xF, 0, func_ov005_0231bf6d_unk },
    { 0x2159, 0xF, 0, func_ov005_0231bf6d_unk },
    { 0x1AF2, 0xF, 0, func_ov005_02310c08 },
    { 0x2295, 0xF, 0, func_ov005_0231e799_unk },
    { 0x14C2, 0xF, 0, func_ov005_0231e799_unk },
    { 0x1515, 0xF, 0, func_ov005_0231e799_unk },
    { 0x2485, 0xF, 0, func_ov005_0231e799_unk },
    { 0x20D9, 0x4, 0, func_ov005_0231e799_unk },
    { 0x1B44, 0x4, 0, func_ov005_0231e799_unk },
    { 0x2476, 0xF, 0, func_ov005_0231e799_unk },
    { 0x1B52, 0xF, 0, func_ov005_02327875_unk },
    { 0x1BD7, 0xF, 0, func_ov005_0232821d_unk },
    { 0x1BF2, 0xF, 0, func_ov005_02328709_unk },
    { 0x1C30, 0xF, 0, func_ov005_023107c1_unk },
    { 0x1BF6, 0xF, 0, func_ov005_02310c08 },
    { 0x1CDF, 0x3, 0, func_ov005_02329991_unk },
    { 0x1BA7, 0x3, 0, func_ov005_023107d9_unk },
    { 0x1BA1, 0xF, 0, DuelAI_CheckEffectMode },
    { 0x1BD4, 0xF, 0, func_ov005_023281e1_unk },
    { 0x1BA8, 0xF, 0, func_ov005_02327bdd_unk },
    { 0x1BD2, 0xF, 0, func_ov005_023280cd_unk },
    { 0x1BD3, 0xF, 0, func_ov005_02328119_unk },
    { 0x1CDB, 0xF, 0, func_ov005_023297d9_unk },
    { 0x1C15, 0xF, 0, func_ov005_02310c08 },
    { 0x1C34, 0xF, 0, DuelAI_HasEnoughEffectTargets },
    { 0x1C31, 0xF, 0, func_ov005_02328b69_unk },
    { 0x1BE4, 0xF, 0, func_ov005_023284b9_unk },
    { 0x1C33, 0xF, 0, func_ov005_02328cf1_unk },
    { 0x12F0, 0xF, 0, func_ov005_0231b15d_unk },
    { 0x0EA6, 0xF, 0, func_ov005_02310c08 },
    { 0x1A32, 0xF, 0, func_ov005_02310c08 },
    { 0x1972, 0xF, 0, func_ov005_023259b9_unk },
    { 0x1847, 0xF, 0, func_ov005_02324385_unk },
    { 0x17F4, 0xF, 0, func_ov005_02323d21_unk },
    { 0x0E92, 0xF, 0, func_ov005_023107c1_unk },
    { 0x1C67, 0xF, 0, func_ov005_02328fe9_unk },
    { 0x18D3, 0xF, 0, func_ov005_023251c9_unk },
    { 0x1AA6, 0xF, 0, func_ov005_023271e5_unk },
    { 0x170F, 0xF, 0, func_ov005_02322879_unk },
    { 0x1C8A, 0xF, 0, func_ov005_0231f80d_unk },
    { 0x1C93, 0xF, 0, func_ov005_023291f1_unk },
    { 0x1C9B, 0xF, 0, func_ov005_023292e5_unk },
    { 0x1393, 0xF, 0, func_ov005_0231cce1_unk },
    { 0x1326, 0xF, 0, func_ov005_02310c08 },
    { 0x1665, 0xF, 0, func_ov005_02310918 },
    { 0x1D1F, 0xF, 0, func_ov005_0232a219_unk },
    { 0x1D3B, 0xF, 0, func_ov005_0232a781_unk },
    { 0x1819, 0xF, 0, func_ov005_02323f41_unk },
    { 0x1E3F, 0xF, 0, func_ov005_02310c08 },
    { 0x1E42, 0xF, 0, func_ov005_0232c065_unk },
    { 0x1104, 0xF, 0, func_ov005_02319c35_unk },
    { 0x0E70, 0xF, 0, func_ov005_02318649_unk },
    { 0x19BB, 0xF, 0, func_ov005_02325eb9_unk },
    { 0x15E0, 0xF, 0, DuelAI_HasEnoughEffectTargets },
    { 0x1529, 0xF, 0, DuelAI_HasEnoughEffectTargets },
    { 0x1A6C, 0xF, 0, DuelAI_HasEnoughEffectTargets },
    { 0x1BF3, 0xF, 0, DuelAI_HasEnoughEffectTargets },
    { 0x1BF4, 0xF, 0, DuelAI_HasEnoughEffectTargets },
    { 0x1BF5, 0xF, 0, DuelAI_HasEnoughEffectTargets },
    { 0x1C04, 0xF, 0, DuelAI_HasEnoughEffectTargets },
    { 0x1C05, 0xF, 0, DuelAI_HasEnoughEffectTargets },
    { 0x1820, 0xF, 0, func_ov005_02310d3c },
    { 0x14B9, 0xF, 0, func_ov005_02310939_unk },
    { 0x1954, 0xF, 0, func_ov005_02310918 },
    { 0x19A3, 0xF, 0, func_ov005_023107c1_unk },
    { 0x1895, 0xF, 0, func_ov005_023107c1_unk },
    { 0x18F0, 0xF, 0, func_ov005_02310c08 },
    { 0x1879, 0xF, 0, func_ov005_023107c1_unk },
    { 0x186F, 0xF, 0, func_ov005_023107c1_unk },
    { 0x1821, 0xF, 0, func_ov005_023107c1_unk },
    { 0x1708, 0xF, 0, func_ov005_02310c08 },
    { 0x191E, 0xF, 0, DuelAI_CheckEffectMode },
    { 0x1A96, 0xF, 0, func_ov005_02310c08 },
    { 0x1A04, 0xF, 0, func_ov005_023107c1_unk },
    { 0x1B4C, 0xF, 0, func_ov005_023107c1_unk },
    { 0x19A9, 0xF, 0, func_ov005_02310918 },
    { 0x178F, 0xF, 0, func_ov005_02310918 },
    { 0x1A6D, 0xF, 0, func_ov005_02310c08 },
    { 0x1A6E, 0xF, 0, func_ov005_02310d3c },
    { 0x1C07, 0xF, 0, func_ov005_023107c1_unk },
    { 0x16B2, 0xF, 0, func_ov005_02322381_unk },
    { 0x1754, 0xF, 0, func_ov005_02322ea9_unk },
    { 0x19F3, 0xF, 0, func_ov005_02310e45_unk },
    { 0x1ADF, 0xF, 0, func_ov005_02310e45_unk },
    { 0x1953, 0xF, 0, func_ov005_023257e9_unk },
    { 0x1FAC, 0xF, 0, func_ov005_0232ef35_unk },
    { 0x1153, 0xF, 0, func_ov005_02312830 },
    { 0x152A, 0xF, 0, func_ov005_0231f79d_unk },
    { 0x152B, 0xF, 0, func_ov005_0231f79d_unk },
    { 0x1D87, 0xF, 0, func_ov005_0232ada5_unk },
    { 0x1611, 0xF, 0, DuelAI_HasEnoughEffectTargets },
    { 0x1610, 0xF, 0, DuelAI_HasEnoughEffectTargets },
    { 0x1900, 0xF, 0, func_ov005_02318ddd_unk },
    { 0x0FB6, 0xF, 0, func_ov005_023195ad_unk },
    { 0x1C6B, 0xF, 0, func_ov005_023195ad_unk },
    { 0x1457, 0xF, 0, func_ov005_0231dc79_unk },
    { 0x144C, 0xF, 0, func_ov005_0231dc79_unk },
    { 0x1449, 0xF, 0, func_ov005_0231dc79_unk },
    { 0x138A, 0xF, 0, func_ov005_0231ca7d_unk },
    { 0x114A, 0xF, 0, func_ov005_02319cf9_unk },
    { 0x11A0, 0xF, 0, func_ov005_02319d31_unk },
    { 0x161C, 0xF, 0, func_ov005_02320f5d_unk },
    { 0x1386, 0xF, 0, func_ov005_0231c949_unk },
    { 0x1617, 0xF, 0, func_ov005_02320ecd_unk },
    { 0x128E, 0xF, 0, func_ov005_02310c08 },
    { 0x1741, 0xF, 0, DuelAI_HasEnoughEffectTargets },
    { 0x173F, 0xF, 0, func_ov005_023107c5_unk },
    { 0x1696, 0xF, 0, func_ov005_02321f05_unk },
    { 0x1DB4, 0xF, 0, func_ov005_0232b569_unk },
    { 0x1507, 0xF, 0, func_ov005_02321f05_unk },
    { 0x1508, 0xF, 0, func_ov005_0231f4fd_unk },
    { 0x185D, 0xF, 0, func_ov005_023246a1_unk },
    { 0x1957, 0xF, 0, func_ov005_02325811_unk },
    { 0x1758, 0xF, 0, func_ov005_02322f0d_unk },
    { 0x1810, 0xF, 0, func_ov005_02323f29_unk },
    { 0x18F8, 0xF, 0, func_ov005_02325391_unk },
    { 0x15BC, 0xF, 0, func_ov005_02320491_unk },
    { 0x1A70, 0xF, 0, func_ov005_023269e5_unk },
    { 0x1C06, 0xF, 0, func_ov005_023269e5_unk },
    { 0x1A8D, 0xF, 0, func_ov005_02326be5_unk },
    { 0x1B5A, 0xF, 0, func_ov005_023279d5_unk },
    { 0x1B69, 0xF, 0, func_ov005_02310918 },
    { 0x1B71, 0xF, 0, func_ov005_023107d9_unk },
    { 0x1C22, 0xF, 0, DuelAI_CheckEffectMode },
    { 0x1CAC, 0xF, 0, DuelAI_CheckEffectMode },
    { 0x1D03, 0xF, 0, DuelAI_CheckEffectMode },
    { 0x1CFB, 0xF, 0, DuelAI_CheckEffectMode },
    { 0x1EB0, 0xF, 0, DuelAI_CheckEffectMode },
    { 0x2011, 0xF, 0, DuelAI_CheckEffectMode },
    { 0x1DAA, 0xF, 0, func_ov005_02310ebd_unk },
    { 0x1E77, 0xF, 0, func_ov005_0232c539_unk },
    { 0x1C23, 0xF, 0, func_ov005_0231111c },
    { 0x1C25, 0xF, 0, func_ov005_023107d9_unk },
    { 0x1BA5, 0xF, 0, func_ov005_02310c08 },
    { 0x1C03, 0xF, 0, func_ov005_023107d9_unk },
    { 0x1C0E, 0xF, 0, func_ov005_02310c08 },
    { 0x1C0C, 0xF, 0, func_ov005_023289c9_unk },
    { 0x1C0D, 0xF, 0, func_ov005_023289c9_unk },
    { 0x1C2F, 0xF, 0, func_ov005_02328acd_unk },
    { 0x18A4, 0xF, 0, func_ov005_02325029_unk },
    { 0x17BC, 0xF, 0, func_ov005_023107c1_unk },
    { 0x1CAD, 0xF, 0, func_ov005_02329611_unk },
    { 0x1CA7, 0xF, 0, func_ov005_023295c9_unk },
    { 0x14C5, 0xF, 0, func_ov005_0231e971_unk },
    { 0x1CA9, 0xF, 0, func_ov005_02310ca9_unk },
    { 0x14B8, 0xF, 0, func_ov005_02311161_unk },
    { 0x1C71, 0xF, 0, DuelAI_HasEnoughEffectTargets },
    { 0x1C70, 0xF, 0, func_ov005_02329025_unk },
    { 0x1B10, 0xF, 0, func_ov005_02310c80 },
    { 0x1AB3, 0xF, 0, func_ov005_023272cd_unk },
    { 0x1D44, 0xF, 0, DuelAI_CheckEffectMode },
    { 0x1D7B, 0xF, 0, func_ov005_0232aaa5_unk },
    { 0x15D8, 0xF, 0, func_ov005_02310c08 },
    { 0x1D0A, 0xF, 0, func_ov005_02329c7d_unk },
    { 0x1D13, 0xF, 0, func_ov005_02329efd_unk },
    { 0x1D85, 0xF, 0, DuelAI_HasEnoughEffectTargets },
    { 0x1D96, 0x3, 0, func_ov005_0232b121_unk },
    { 0x1D93, 0xF, 0, func_ov005_0232afd1_unk },
    { 0x1D97, 0xF, 0, func_ov005_0232b4e1_unk },
    { 0x1DBD, 0xF, 0, func_ov005_02310c08 },
    { 0x1E89, 0xF, 0, func_ov005_0232c7a5_unk },
    { 0x1F1A, 0xF, 0, func_ov005_02310e45_unk },
    { 0x0DC4, 0xF, 0, func_ov005_023107c1_unk },
    { 0x183B, 0xF, 0, func_ov005_0232409d_unk },
    { 0x2232, 0xF, 0, func_ov005_0232b50d_unk },
    { 0x1619, 0xF, 0, func_ov005_02320f3d_unk },
    { 0x1EC8, 0xF, 0, func_ov005_0232cb81_unk },
    { 0x1E79, 0xF, 0, func_ov005_0232c609_unk },
    { 0x1855, 0xF, 0, func_ov005_02319825_unk },
    { 0x0FFF, 0xF, 0, func_ov005_02319825_unk },
    { 0x1D9A, 0xF, 0, func_ov005_0231a099_unk },
    { 0x1AA0, 0xF, 0, func_ov005_0231a099_unk },
    { 0x1F63, 0xF, 0, func_ov005_0231a099_unk },
    { 0x1D02, 0xF, 0, func_ov005_0231a099_unk },
    { 0x1ECF, 0xF, 0, func_ov005_0231a099_unk },
    { 0x1702, 0xF, 0, func_ov005_0231a099_unk },
    { 0x179B, 0xF, 0, func_ov005_0231a099_unk },
    { 0x1D0B, 0xF, 0, func_ov005_0231a099_unk },
    { 0x158C, 0xF, 0, func_ov005_0231a099_unk },
    { 0x1EC4, 0xF, 0, func_ov005_0232c9c5_unk },
    { 0x2381, 0xF, 0, func_ov005_02334621_unk },
    { 0x144B, 0xF, 0, func_ov005_0231a099_unk },
    { 0x1BCE, 0xF, 0, func_ov005_0231a099_unk },
    { 0x13A8, 0xF, 0, func_ov005_0231a099_unk },
    { 0x17E1, 0xF, 0, func_ov005_0231a099_unk },
    { 0x11A6, 0xF, 0, func_ov005_0231a099_unk },
    { 0x1565, 0xF, 0, func_ov005_0231a099_unk },
    { 0x1627, 0x3, 0, func_ov005_0231a099_unk },
    { 0x16D7, 0xF, 0, func_ov005_02322669_unk },
    { 0x1CF8, 0xF, 0, func_ov005_02329ab9_unk },
    { 0x226F, 0xF, 0, func_ov005_023107c1_unk },
    { 0x1620, 0xF, 0, func_ov005_02314121_unk },
    { 0x1917, 0xF, 0, func_ov005_02314121_unk },
    { 0x15CF, 0xF, 0, func_ov005_02314121_unk },
    { 0x15B3, 0xF, 0, func_ov005_02314121_unk },
    { 0x15D1, 0xF, 0, func_ov005_02314121_unk },
    { 0x1825, 0xF, 0, func_ov005_02314121_unk },
    { 0x1C82, 0xF, 0, func_ov005_02314121_unk },
    { 0x15B0, 0xF, 0, func_ov005_02314121_unk },
    { 0x15CE, 0xF, 0, func_ov005_02314121_unk },
    { 0x194B, 0xF, 0, func_ov005_02314121_unk },
    { 0x0E6D, 0xF, 0, func_ov005_02314121_unk },
    { 0x15D3, 0xF, 0, func_ov005_02314121_unk },
    { 0x15D5, 0xF, 0, func_ov005_02314121_unk },
    { 0x15D6, 0xF, 0, func_ov005_02314121_unk },
    { 0x15D7, 0xF, 0, func_ov005_02314121_unk },
    { 0x1693, 0xF, 0, func_ov005_02314121_unk },
    { 0x1916, 0xF, 0, func_ov005_02314121_unk },
    { 0x1CD1, 0xF, 0, func_ov005_02314121_unk },
    { 0x1CF4, 0xF, 0, func_ov005_02314121_unk },
    { 0x21C7, 0xF, 0, func_ov005_02314121_unk },
    { 0x21F5, 0xF, 0, func_ov005_02314121_unk },
    { 0x21F6, 0xF, 0, func_ov005_02314121_unk },
    { 0x2267, 0xF, 0, func_ov005_02314121_unk },
    { 0x1F33, 0xF, 0, func_ov005_02314121_unk },
    { 0x1FFC, 0xF, 0, func_ov005_0232f27d_unk },
    { 0x20B4, 0xF, 0, func_ov005_02330ff1_unk },
    { 0x20C8, 0xF, 0, func_ov005_02331105_unk },
    { 0x235A, 0x3, 0, func_ov005_0231f80d_unk },
    { 0x219A, 0x3, 0, func_ov005_023107d9_unk },
    { 0x229F, 0xF, 0, func_ov005_023339b9_unk },
    { 0x2098, 0xF, 0, func_ov005_02330979_unk },
    { 0x21D8, 0x3, 0, func_ov005_023327b1_unk },
    { 0x0E04, 0xF, 0, func_ov005_02310c08 },
    { 0x1F4B, 0xF, 0, func_ov005_0232de3d_unk },
    { 0x2226, 0xF, 0, func_ov005_02332d29_unk },
    { 0x2272, 0xF, 0, func_ov005_02332d29_unk },
    { 0x1E7E, 0xF, 0, DuelAI_HasEnoughEffectTargets },
    { 0x21F3, 0xF, 0, func_ov005_0231aa21_unk },
    { 0x12CB, 0xF, 0, func_ov005_0231aa21_unk },
    { 0x2279, 0xF, 0, func_ov005_0231aa21_unk },
    { 0x231B, 0xF, 0, func_ov005_0231aa21_unk },
    { 0x1F24, 0xF, 0, func_ov005_02312a49_unk },
    { 0x2249, 0xF, 0, func_ov005_02312a49_unk },
    { 0x20CC, 0xF, 0, func_ov005_02312a49_unk },
    { 0x2111, 0xF, 0, func_ov005_023313f5_unk },
    { 0x1ED0, 0xF, 0, func_ov005_02310c30 },
    { 0x21AA, 0xF, 0, func_ov005_02310c30 },
    { 0x1D0D, 0xF, 0, func_ov005_02310c08 },
    { 0x1EA4, 0xF, 0, func_ov005_02310c30 },
    { 0x230B, 0xF, 0, func_ov005_02324025_unk },
    { 0x190E, 0xF, 0, func_ov005_02324025_unk },
    { 0x1F17, 0x4, 0, func_ov005_02316845_unk },
    { 0x1E0A, 0xF, 0, func_ov005_02316845_unk },
    { 0x2178, 0xF, 0, func_ov005_02316845_unk },
    { 0x1482, 0xF, 0, func_ov005_0231e181_unk },
    { 0x16C4, 0xF, 0, func_ov005_0231e181_unk },
    { 0x1DB8, 0xF, 0, func_ov005_0231e181_unk },
    { 0x1B1B, 0xF, 0, func_ov005_0231e181_unk },
    { 0x2158, 0xF, 0, func_ov005_0231e181_unk },
    { 0x2164, 0xF, 0, func_ov005_0231e181_unk },
    { 0x1EDB, 0xF, 0, func_ov005_0231e181_unk },
    { 0x1ED1, 0xF, 0, func_ov005_0232ced9_unk },
    { 0x1E8B, 0xF, 0, func_ov005_0232c7d5_unk },
    { 0x1EC9, 0xF, 0, func_ov005_0232cbad_unk },
    { 0x1ED6, 0xF, 0, func_ov005_0232cbad_unk },
    { 0x1F4D, 0xF, 0, func_ov005_0232de5d_unk },
    { 0x206A, 0xF, 0, func_ov005_023304f1_unk },
    { 0x23AA, 0xF, 0, func_ov005_02316845_unk },
    { 0x0DBC, 0xF, 0, func_ov005_02316845_unk },
    { 0x1FB0, 0xF, 0, func_ov005_02316845_unk },
    { 0x227D, 0xF, 0, func_ov005_02316845_unk },
    { 0x224E, 0xF, 0, func_ov005_02316845_unk },
    { 0x1F64, 0xF, 0, func_ov005_0232e275_unk },
    { 0x2108, 0xF, 0, func_ov005_0233131d_unk },
    { 0x0DB6, 0xF, 0, func_ov005_02316845_unk },
    { 0x16CE, 0xF, 0, func_ov005_02316845_unk },
    { 0x2009, 0xF, 0, func_ov005_02316845_unk },
    { 0x2284, 0xF, 0, func_ov005_023333b9_unk },
    { 0x2374, 0xF, 0, func_ov005_02334545_unk },
    { 0x232D, 0xF, 0, func_ov005_0231cbc9_unk },
    { 0x20BC, 0xF, 0, func_ov005_0231cbc9_unk },
    { 0x1391, 0xF, 0, func_ov005_0231cbc9_unk },
    { 0x2417, 0xF, 0, func_ov005_0231cbc9_unk },
    { 0x2314, 0xF, 0, func_ov005_0233405d_unk },
    { 0x1FF5, 0xF, 0, func_ov005_02329b81_unk },
    { 0x221F, 0xF, 0, func_ov005_02329b81_unk },
    { 0x1CFE, 0xF, 0, func_ov005_02329b81_unk },
    { 0x1FFE, 0xF, 0, func_ov005_02329b81_unk },
    { 0x1337, 0xF, 0, func_ov005_02312a49_unk },
    { 0x1BEE, 0xF, 0, func_ov005_02312a49_unk },
    { 0x1CA3, 0xF, 0, func_ov005_02312a49_unk },
    { 0x19A5, 0xF, 0, func_ov005_02325d21_unk },
    { 0x21ED, 0x3, 0, func_ov005_02325d21_unk },
    { 0x1A61, 0xF, 0, func_ov005_02325d21_unk },
    { 0x1835, 0xF, 0, func_ov005_02324025_unk },
    { 0x2183, 0xF, 0, func_ov005_023221bd_unk },
    { 0x2288, 0xF, 0, func_ov005_023187ed_unk },
    { 0x18CA, 0xF, 0, func_ov005_023187ed_unk },
    { 0x234F, 0xF, 0, func_ov005_023107d9_unk },
    { 0x234A, 0xF, 0, func_ov005_0233432d_unk },
    { 0x1863, 0xF, 0, func_ov005_02310c80 },
    { 0x2481, 0xF, 0, func_ov005_023221bd_unk },
    { 0x16A3, 0xF, 0, func_ov005_023221bd_unk },
    { 0x17AA, 0xF, 0, func_ov005_023221bd_unk },
    { 0x1295, 0xF, 0, func_ov005_0231a451_unk },
    { 0x1FBE, 0xF, 0, func_ov005_0232f005_unk },
    { 0x1893, 0xF, 0, func_ov005_02324e51_unk },
    { 0x169B, 0xF, 0, func_ov005_023187ed_unk },
    { 0x1C24, 0xF, 0, func_ov005_02310c08 },
    { 0x21AB, 0xF, 0, func_ov005_0233245d_unk },
    { 0x20AA, 0xF, 0, func_ov005_02330e55_unk },
    { 0x229D, 0xF, 0, func_ov005_02333929_unk },
    { 0x239D, 0xF, 0, func_ov005_0233488d_unk },
    { 0x248D, 0xF, 0, func_ov005_02310c80 },
    { 0x18CB, 0xF, 0, func_ov005_0232507d_unk },
    { 0x1C5B, 0xF, 0, func_ov005_02310c80 },
    { 0x14DC, 0xF, 0, func_ov005_0231f025_unk },
    { 0x203F, 0xF, 0, func_ov005_0232ff79_unk },
    { 0x1E27, 0xF, 0, func_ov005_0232bbb9_unk },
    { 0x1EDD, 0xF, 0, func_ov005_0232cf79_unk },
    { 0x1581, 0xF, 0, func_ov005_023107d9_unk },
    { 0x1763, 0xF, 0, func_ov005_02310c80 },
    { 0x1C53, 0xF, 0, func_ov005_0231f025_unk },
    { 0x1D5D, 0xF, 0, func_ov005_0232a969_unk },
    { 0x1D5A, 0xF, 0, func_ov005_023107c1_unk },
    { 0x2199, 0xF, 0, func_ov005_02310c80 },
    { 0x1EDA, 0xF, 0, func_ov005_02310c80 },
    { 0x21CC, 0xF, 0, func_ov005_023107d9_unk },
    { 0x0E84, 0xF, 0, func_ov005_023187ed_unk },
    { 0x214E, 0xF, 0, func_ov005_02331a40 },
    { 0x2473, 0xF, 0, func_ov005_0233524d_unk },
    { 0x24E4, 0xF, 0, func_ov005_023107d9_unk },
    { 0x0D6C, 0xF, 0, func_ov005_02315ff5_unk },
    { 0x1AFD, 0xF, 0, func_ov005_02310c08 },
    { 0x1AEF, 0xF, 0, func_ov005_02310c08 },
    { 0x1AF1, 0xF, 0, func_ov005_02310c08 },
    { 0x1AF0, 0xF, 0, func_ov005_023107d9_unk },
    { 0x23D0, 0xF, 0, func_ov005_023123b0 },
    { 0x1BDB, 0xF, 0, func_ov005_02328355_unk },
    { 0x1BDD, 0xF, 0, func_ov005_023283b5_unk },
    { 0x1D45, 0xF, 0, func_ov005_0232a841_unk },
    { 0x249F, 0xF, 0, DuelAI_CheckEffectMode },
    { 0x001F, 0xF, 0, func_ov005_023107c5_unk },
    { 0x0E38, 0xF, 0, func_ov005_023112fd_unk },
    { 0x165D, 0xF, 0, func_ov005_023217b5_unk },
    { 0x16CC, 0xF, 0, func_ov005_02311331_unk },
    { 0x19B0, 0xF, 0, func_ov005_02311331_unk },
    { 0x19D8, 0x0, 0, func_ov005_02311331_unk },
    { 0x1ABA, 0xF, 0, func_ov005_023112fd_unk },
    { 0x1B58, 0xF, 0, func_ov005_023112fd_unk },
    { 0x1CDE, 0xF, 0, func_ov005_02311331_unk },
    { 0x1D16, 0xF, 0, func_ov005_02311315_unk },
    { 0x1D46, 0x3, 0, func_ov005_0232a861_unk },
    { 0x1E3B, 0xF, 0, func_ov005_02311315_unk },
    { 0x1E46, 0xF, 0, func_ov005_0232c0ad_unk },
    { 0x197C, 0xF, 0, func_ov005_023112fd_unk },
    { 0x1EE3, 0xF, 0, func_ov005_0232d1b5_unk },
    { 0x1EE4, 0xF, 0, func_ov005_02311331_unk },
    { 0x1842, 0xF, 0, func_ov005_023241d1_unk },
    { 0x0E9E, 0xF, 0, func_ov005_023112fd_unk },
    { 0x1D14, 0xF, 0, func_ov005_023112fd_unk },
    { 0x1909, 0xF, 0, func_ov005_023112fd_unk },
    { 0x1C8E, 0xF, 0, func_ov005_02311331_unk },
    { 0x1D23, 0xF, 0, func_ov005_02311331_unk },
    { 0x1C8C, 0xF, 0, func_ov005_023291cd_unk },
    { 0x1D17, 0xF, 0, func_ov005_023112fd_unk },
    { 0x1E01, 0xF, 0, func_ov005_0232bb5d_unk },
    { 0x1E02, 0xF, 0, func_ov005_02311331_unk },
    { 0x1ECE, 0xF, 0, func_ov005_02310c08 },
    { 0x1EED, 0x0, 0, func_ov005_0232d509_unk },
    { 0x1EED, 0x3, 0, func_ov005_02318075_unk },
    { 0x0EC5, 0xF, 0, func_ov005_02311331_unk },
    { 0x2097, 0xF, 0, func_ov005_02311331_unk },
    { 0x1DD2, 0xF, 0, func_ov005_02311331_unk },
    { 0x15EB, 0xF, 0, func_ov005_023112fd_unk },
    { 0x1F69, 0xF, 0, func_ov005_02310c08 },
    { 0x1F6C, 0xF, 0, func_ov005_0232e5ed_unk },
    { 0x145B, 0xF, 0, func_ov005_023112fd_unk },
    { 0x150D, 0xF, 0, func_ov005_0231f591_unk },
    { 0x1514, 0xF, 0, func_ov005_0231f5f9_unk },
    { 0x2090, 0xF, 0, func_ov005_02311331_unk },
    { 0x2124, 0xF, 0, func_ov005_02311331_unk },
    { 0x1992, 0xF, 0, func_ov005_02311331_unk },
    { 0x150A, 0xF, 0, func_ov005_02311331_unk },
    { 0x20F3, 0xF, 0, func_ov005_02311331_unk },
    { 0x21D7, 0xF, 0, func_ov005_02332779_unk },
    { 0x0E36, 0x0, 0, func_ov005_0231804d_unk },
    { 0x0E36, 0x3, 0, func_ov005_023180b1_unk },
    { 0x23B0, 0xF, 0, func_ov005_02334a59_unk },
    { 0x23B1, 0xF, 0, func_ov005_02334aad_unk },
    { 0x23AE, 0xF, 0, func_ov005_02311365_unk },
    { 0x231D, 0xF, 0, func_ov005_02311365_unk },
    { 0x231E, 0xF, 0, func_ov005_02311365_unk },
    { 0x18D1, 0xF, 0, func_ov005_02311365_unk },
    { 0x1238, 0xF, 0, func_ov005_02311315_unk },
    { 0x1B1C, 0xF, 0, func_ov005_02311315_unk },
    { 0x1F68, 0xF, 0, func_ov005_0231134d_unk },
    { 0x2094, 0x0, 0, func_ov005_02310c08 },
    { 0x2094, 0x3, 0, func_ov005_023308d9_unk },
    { 0x1232, 0x0, 0, func_ov005_02311331_unk },
    { 0x143C, 0xF, 0, func_ov005_023112fd_unk },
    { 0x12D3, 0xF, 0, func_ov005_023112fd_unk },
    { 0x15EA, 0xF, 0, func_ov005_023112fd_unk },
    { 0x1841, 0xF, 0, func_ov005_02311331_unk },
    { 0x1ABC, 0xF, 0, func_ov005_023112fd_unk },
    { 0x0FEE, 0xF, 0, func_ov005_02310939_unk },
    { 0x1A9E, 0xF, 0, func_ov005_02327109_unk },
    { 0x18D0, 0xF, 0, func_ov005_023112fd_unk },
    { 0x0E37, 0xF, 0, func_ov005_023112fd_unk },
    { 0x212E, 0xF, 0, func_ov005_02331751_unk },
    { 0x21F8, 0xF, 1, func_ov005_02310a24 },
    { 0x21D9, 0x0, 1, func_ov005_02310a24 },
    { 0x21D9, 0x3, 0, func_ov005_02310939_unk },
    { 0x227A, 0xF, 2, func_ov005_02310a24 },
    { 0x227B, 0xF, 1, func_ov005_02310a24 },
    { 0x2285, 0xF, 1, func_ov005_02310a39_unk },
    { 0x2319, 0xF, 1, func_ov005_02310a24 },
    { 0x2320, 0xF, 0, func_ov005_0233413d_unk },
    { 0x234B, 0xF, 0, func_ov005_02334405_unk },
    { 0x0E8B, 0xF, 0, func_ov005_02318a45_unk },
    { 0x150B, 0xF, 0, func_ov005_0231f515_unk },
    { 0x183F, 0xF, 0, func_ov005_02324129_unk },
    { 0x10F0, 0xF, 0, func_ov005_023140d5_unk },
    { 0x10F1, 0xF, 0, func_ov005_023140d5_unk },
    { 0x10F2, 0xF, 0, func_ov005_023140d5_unk },
    { 0x10F3, 0xF, 0, func_ov005_023140d5_unk },
    { 0x10F4, 0xF, 0, func_ov005_02314029_unk },
    { 0x10F5, 0xF, 0, func_ov005_023140d5_unk },
    { 0x1323, 0xF, 0, func_ov005_023140d5_unk },
    { 0x1344, 0xF, 0, func_ov005_023140d5_unk },
    { 0x1345, 0xF, 0, func_ov005_023140d5_unk },
    { 0x1346, 0xF, 0, func_ov005_023140d5_unk },
    { 0x1347, 0xF, 0, func_ov005_023140d5_unk },
    { 0x1348, 0xF, 0, func_ov005_023140d5_unk },
    { 0x1349, 0xF, 0, func_ov005_023140d5_unk },
    { 0x2348, 0xF, 0, func_ov005_023140d5_unk },
    { 0x143E, 0xF, 0, func_ov005_023140d5_unk },
    { 0x1443, 0xF, 0, func_ov005_023140d5_unk },
    { 0x14D1, 0xF, 0, func_ov005_02314029_unk },
    { 0x159D, 0xF, 0, func_ov005_02314029_unk },
    { 0x169F, 0xF, 0, func_ov005_02314029_unk },
    { 0x175E, 0xF, 0, func_ov005_02314029_unk },
    { 0x187F, 0xF, 0, func_ov005_023140d5_unk },
    { 0x18FF, 0xF, 0, func_ov005_023140d5_unk },
    { 0x19F2, 0xF, 0, func_ov005_023140d5_unk },
    { 0x1A0C, 0xF, 0, func_ov005_02314029_unk },
    { 0x1A66, 0xF, 0, func_ov005_023140d5_unk },
    { 0x1A77, 0xF, 0, func_ov005_023140d5_unk },
    { 0x1AA7, 0xF, 0, func_ov005_02314029_unk }, // Jurassic World
    { 0x1B5B, 0xF, 0, func_ov005_023140d5_unk },
    { 0x1BD9, 0xF, 0, func_ov005_02314029_unk },
    { 0x1BFC, 0xF, 0, func_ov005_023140d5_unk },
    { 0x1C8B, 0xF, 0, func_ov005_023140d5_unk },
    { 0x1D21, 0xF, 0, func_ov005_023140d5_unk },
    { 0x1DC8, 0xF, 0, func_ov005_023140d5_unk },
    { 0x1DCA, 0xF, 0, func_ov005_02314029_unk },
    { 0x1DCB, 0xF, 0, func_ov005_023140d5_unk },
    { 0x1E03, 0xF, 0, func_ov005_02314029_unk },
    { 0x215B, 0xF, 0, func_ov005_02332279_unk },
    { 0x1EB1, 0xF, 0, func_ov005_0232c83d_unk },
    { 0x1EEC, 0xF, 0, func_ov005_0232d4cd_unk },
    { 0x0EAD, 0xF, 0, func_ov005_02314029_unk },
    { 0x0EB7, 0x0, 0, func_ov005_02319099_unk },
    { 0x0EB8, 0xF, 0, func_ov005_023140d5_unk },
    { 0x0ECC, 0xF, 0, func_ov005_023193ed_unk },
    { 0x1F6D, 0xF, 0, func_ov005_02314029_unk },
    { 0x2189, 0xF, 0, func_ov005_02314029_unk },
    { 0x2120, 0xF, 0, func_ov005_023140d5_unk },
    { 0x21DA, 0xF, 0, func_ov005_02332839_unk },
    { 0x2316, 0xF, 0, func_ov005_02314029_unk },
    { 0x2318, 0xF, 0, func_ov005_02314029_unk },
    { 0x23A7, 0xF, 0, func_ov005_023140d5_unk },
    { 0x2433, 0xF, 0, func_ov005_02314029_unk },
    { 0x1A67, 0xF, 0, func_ov005_023107c5_unk },
    { 0x191F, 0xF, 0, func_ov005_023107c1_unk },
    { 0x1CD6, 0xF, 0, func_ov005_0232979d_unk },
    { 0x15FD, 0xF, 0, func_ov005_02320da5_unk },
    { 0x1379, 0xF, 0, func_ov005_0231c535_unk },
    { 0x1FD3, 0xF, 0, func_ov005_0232f06d_unk },
    { 0x228F, 0xF, 0, func_ov005_02333525_unk },
#if AI_PLAY_DD_DESIGNATOR
    { 0x16D3, 0xF, 0, DD_DESIGNATOR_RULE }, // D.D. Designator
#endif
};

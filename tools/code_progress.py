"""Reconcile the BYYP objdiff report with ARM9 symbols and ownership ranges."""

import argparse
import csv
import json
import re
import struct
from collections import Counter
from dataclasses import dataclass, replace
from pathlib import Path

from check_shift import destination

MODULES = ("main", "itcm", "dtcm", *(f"ov{i:03}" for i in range(50)))
GROUPS = ("game", "library", "unclassified", "metadata")

# Half-open ranges from docs/code_progress.md. Leave the slot-2 and ad-hoc
# blocks open, along with startup, .init, most of ITCM and the unmapped overlays.
RANGES = {
    "main": (
        (0x02000C5C, 0x02007D24, "game"),
        (0x020096B8, 0x02009A78, "game"),
        (0x0200CA40, 0x020310E4, "game"),
        (0x020310E4, 0x0209B288, "library"),
    ),
    "itcm": (
        (0x01FF8000, 0x01FF98C4, "game"),
        (0x01FF9B54, 0x01FF9C64, "library"),
        (0x01FF9C8C, 0x01FFA044, "game"),
    ),
    "ov000": (
        (0x02141700, 0x02142034, "game"),
        (0x02145F58, 0x0214600C, "game"),
    ),
    "ov001": ((0x02144F08, 0x02146088, "game"),),
    "ov002": ((0x02151B00, 0x02152358, "game"),),
    "ov003": (
        (0x02141818, 0x02142238, "game"),
        (0x02142444, 0x02142578, "game"),
        (0x0214284C, 0x021428B0, "game"),
        (0x02142AC4, 0x02143194, "game"),
        (0x02143268, 0x021434FC, "game"),
        (0x02144D40, 0x0214586C, "game"),
        (0x02145EFC, 0x021466E8, "game"),
        (0x02146718, 0x02146784, "game"),
        (0x021467F0, 0x021468C4, "game"),
        (0x02148AA0, 0x0214C1D4, "game"),
        (0x0214C71C, 0x0214C91C, "game"),
        (0x0214C944, 0x0214CC44, "game"),
        (0x0214EBE8, 0x021521A4, "game"),
        (0x02152460, 0x0215279C, "game"),
        (0x02152F2C, 0x021536A8, "game"),
        (0x02153A6C, 0x021552B0, "game"),
        (0x02155CE0, 0x02156074, "game"),
        (0x02156B90, 0x02157B38, "game"),
        (0x021584C8, 0x0215CC14, "game"),
        (0x0215D098, 0x0215EB64, "game"),
        (0x0215F594, 0x0215F844, "game"),
        (0x0215F900, 0x0215FBE4, "game"),
        (0x021607F8, 0x02161764, "game"),
        (0x02163274, 0x02163808, "game"),
        (0x02164514, 0x02164578, "game"),
        (0x02168254, 0x021695A0, "game"),
        (0x02169CEC, 0x02169F5C, "game"),
        (0x02169F60, 0x0216A644, "game"),
        (0x0216A760, 0x0216BAD8, "game"),
        (0x0216C000, 0x0216D57C, "game"),
        (0x0216D5CC, 0x0216E574, "game"),
        (0x0216E690, 0x0216E718, "game"),
        (0x0216EA6C, 0x02170F24, "game"),
        (0x0217111C, 0x0217139C, "game"),
        (0x021792F0, 0x0217930C, "game"),
        (0x021795A8, 0x021795C4, "game"),
        (0x02179BB0, 0x02179BDC, "game"),
        (0x0217A078, 0x0217A414, "game"),
        (0x0217A55C, 0x0217A5D8, "game"),
        (0x0217A664, 0x0217B51C, "game"),
        (0x0217E814, 0x0217F3BC, "game"),
        (0x02183404, 0x02183A08, "game"),
        (0x02184A88, 0x02184B2C, "game"),
        (0x02184BDC, 0x02184C70, "game"),
        (0x021854D4, 0x021854FC, "game"),
        (0x02185518, 0x021855FC, "game"),
        (0x02185690, 0x02185D18, "game"),
        (0x02189DA8, 0x0218A8C0, "game"),
        (0x0218B95C, 0x0218BD34, "game"),
        (0x0218BF24, 0x0218C038, "game"),
        (0x0218C384, 0x0218C580, "game"),
        (0x0218CDE0, 0x0218CF44, "game"),
        (0x0218CF50, 0x0218E2C0, "game"),
        (0x0218E2C4, 0x0218E63C, "game"),
        (0x0218E648, 0x0218E6D4, "game"),
        (0x0218E7CC, 0x0218EC38, "game"),
        (0x021916C0, 0x02191850, "game"),
        (0x02191BA4, 0x02191D54, "game"),
        (0x021945D0, 0x02194650, "game"),
        (0x02194658, 0x021947EC, "game"),
        (0x02194F38, 0x021959D4, "game"),
        (0x02195B6C, 0x02196510, "game"),
        (0x0219AAC4, 0x0219AAF0, "game"),
        (0x0219AD0C, 0x0219AD50, "game"),
        (0x0219AF00, 0x0219B34C, "game"),
        (0x0219B39C, 0x0219B3F0, "game"),
        (0x0219B47C, 0x0219B4D0, "game"),
        (0x0219B550, 0x0219C534, "game"),
        (0x0219C5F8, 0x0219C64C, "game"),
        (0x0219C88C, 0x0219C8C8, "game"),
        (0x0219C908, 0x0219C93C, "game"),
        (0x0219C964, 0x0219CF38, "game"),
        (0x0219D06C, 0x0219D520, "game"),
        (0x0219D970, 0x0219DA2C, "game"),
        (0x0219DA5C, 0x0219DB04, "game"),
        (0x0219E59C, 0x0219EA28, "game"),
        (0x0219EA68, 0x0219F508, "game"),
        (0x0219F9E0, 0x0219FBF4, "game"),
        (0x021A0BC8, 0x021A0D20, "game"),
        (0x021A1238, 0x021A12D4, "game"),
        (0x021A1430, 0x021A14E8, "game"),
        (0x021A1D70, 0x021A1E24, "game"),
        (0x021A1F9C, 0x021A1FAC, "game"),
        (0x021A220C, 0x021A241C, "game"),
        (0x021A25A0, 0x021A2616, "game"),
        (0x021A32B4, 0x021A3320, "game"),
        (0x021A36EC, 0x021A3800, "game"),
        (0x021A7B7C, 0x021A7BC4, "game"),
        (0x021A7C94, 0x021A7D18, "game"),
        (0x021A7D98, 0x021A8004, "game"),
        (0x021A804C, 0x021A82B0, "game"),
        (0x021ABFA8, 0x021AC004, "game"),
        (0x021AC620, 0x021AC798, "game"),
        (0x021AD334, 0x021AD410, "game"),
        (0x021AF0A8, 0x021AF1E8, "game"),
        (0x021B0828, 0x021B088C, "game"),
        (0x021B104C, 0x021B109C, "game"),
        (0x021B1EE8, 0x021B1F7C, "game"),
        (0x021B1FA4, 0x021B2094, "game"),
        (0x021B22F8, 0x021B2338, "game"),
        (0x021B2424, 0x021B2684, "game"),
        (0x021B88F0, 0x021B93A4, "game"),
        (0x021B93CC, 0x021B9514, "game"),
        (0x021BA9AC, 0x021BA9C4, "game"),
        (0x021BAC00, 0x021BAC32, "game"),
        (0x021BAE30, 0x021BAEDC, "game"),
        (0x021BB0DC, 0x021BB128, "game"),
        (0x021BC224, 0x021BC254, "game"),
        (0x021BC4B8, 0x021BC918, "game"),
        (0x021BE044, 0x021BE0B4, "game"),
        (0x021BE254, 0x021BE2D8, "game"),
        (0x021BE63C, 0x021BE83C, "game"),
        (0x021BF5E4, 0x021BF884, "game"),
        (0x021BFF88, 0x021C01D0, "game"),
        (0x021C0E08, 0x021C102C, "game"),
        (0x021C115C, 0x021C1228, "game"),
        (0x021C12F0, 0x021C1388, "game"),
        (0x021C14C0, 0x021C1520, "game"),
        (0x021C15B8, 0x021C1794, "game"),
        (0x021C18B4, 0x021C192C, "game"),
        (0x021C1C38, 0x021C1CF0, "game"),
        (0x021C2580, 0x021C2628, "game"),
        (0x021C2760, 0x021C28B4, "game"),
        (0x021C3BC8, 0x021C4154, "game"),
        (0x021C479C, 0x021C4814, "game"),
        (0x021C6988, 0x021C6A0C, "game"),
        (0x021C6B00, 0x021C6D8E, "game"),
        (0x021C6D90, 0x021C6DD6, "game"),
        (0x021C6DD8, 0x021C6E96, "game"),
        (0x021C6E98, 0x021C6EBA, "game"),
        (0x021C7098, 0x021C7104, "game"),
        (0x021C750C, 0x021C7536, "game"),
        (0x021C75DC, 0x021C7626, "game"),
        (0x021C7628, 0x021C7654, "game"),
        (0x021C7CAC, 0x021C7D10, "game"),
        (0x021CDD4C, 0x021CDDA8, "game"),
        (0x021CDE04, 0x021CDE44, "game"),
        (0x021CF310, 0x021CF31C, "game"),
        (0x021CF374, 0x021CF40C, "game"),
        (0x021CF538, 0x021CF582, "game"),
        (0x021CF5BC, 0x021CF612, "game"),
        (0x021CF75C, 0x021CF768, "game"),
        (0x021CF834, 0x021CF898, "game"),
        (0x021D0950, 0x021D1300, "game"),
        (0x021D2094, 0x021D2146, "game"),
        (0x021D2148, 0x021D2168, "game"),
        (0x021D2584, 0x021D2598, "game"),
        (0x021D25E4, 0x021D2660, "game"),
        (0x021D2738, 0x021D2768, "game"),
        (0x021D2A40, 0x021D2AAC, "game"),
        (0x021D2AD8, 0x021D2B1C, "game"),
        (0x021D2B38, 0x021D2C1C, "game"),
        (0x021D2D40, 0x021D2D78, "game"),
        (0x021D2FC4, 0x021D3424, "game"),
        (0x021D3E78, 0x021D6CA4, "game"),
        (0x021D6D34, 0x021D6D98, "game"),
        (0x021D6E40, 0x021D732C, "game"),
        (0x021DB3BC, 0x021DB3EC, "game"),
        (0x021DE730, 0x021DE740, "game"),
        (0x021E5060, 0x021E5084, "game"),
        (0x021E8C40, 0x021E8CC8, "game"),
        (0x021F0134, 0x021F01E0, "game"),
        (0x021F069C, 0x021F06B8, "game"),
        (0x021F4E24, 0x021F4E58, "game"),
        (0x021F591C, 0x021F5A1C, "game"),
        (0x021F5D84, 0x021F5E38, "game"),
        (0x021F7624, 0x021F7642, "game"),
        (0x021FB810, 0x021FB850, "game"),
        (0x021FDFCC, 0x021FE01C, "game"),
        (0x02204674, 0x02204724, "game"),
        (0x02204898, 0x022048B0, "game"),
        (0x02206304, 0x022065F8, "game"),
        (0x022078FC, 0x02207A06, "game"),
        (0x022087B4, 0x02208848, "game"),
        (0x0220CA44, 0x0220CBB4, "game"),
        (0x022116C8, 0x022118A0, "game"),
        (0x02214860, 0x02214904, "game"),
        (0x02214DC0, 0x02214DE6, "game"),
        (0x02214DE8, 0x0221500C, "game"),
        (0x0221939C, 0x0221943C, "game"),
        (0x02219E78, 0x02219FC8, "game"),
        (0x022218B8, 0x022219BC, "game"),
        (0x022236B0, 0x02223758, "game"),
        (0x02231E08, 0x02231F50, "game"),
        (0x022345F4, 0x022348C0, "game"),
        (0x02235604, 0x02235700, "game"),
        (0x02236618, 0x022366A8, "game"),
        (0x0223686C, 0x02236958, "game"),
        (0x02237494, 0x02237554, "game"),
        (0x022378E4, 0x022379B8, "game"),
        (0x022386F0, 0x0223872A, "game"),
        (0x0223872C, 0x022387BC, "game"),
        (0x02239EF0, 0x0223A2A8, "game"),
        (0x0223C4E8, 0x0223C52C, "game"),
        (0x0223C824, 0x0223C838, "game"),
        (0x0223C9D0, 0x0223CA50, "game"),
        (0x02243A9C, 0x02243AA8, "game"),
        (0x02243B9C, 0x0224401C, "game"),
        (0x022460C0, 0x02246128, "game"),
        (0x02247ECC, 0x02247F40, "game"),
        (0x022481C0, 0x02248248, "game"),
        (0x0224A118, 0x0224A874, "game"),
        (0x0224AD94, 0x0224AE50, "game"),
        (0x0224AEB8, 0x0224AF10, "game"),
        (0x0224B094, 0x0224B184, "game"),
        (0x0224B7CC, 0x0224B9C8, "game"),
        (0x0224B9F0, 0x0224BA58, "game"),
        (0x0224BBB0, 0x0224BC10, "game"),
        (0x0224BC14, 0x0224D440, "game"),
        (0x0224E12C, 0x0224E200, "game"),
        (0x02253834, 0x02253864, "game"),
        (0x022538FC, 0x02253EC8, "game"),
        (0x022564EC, 0x02256F7C, "game"),
        (0x02258FA8, 0x02258FD0, "game"),
        (0x0225965C, 0x02259878, "game"),
        (0x022598A0, 0x022598CC, "game"),
        (0x02259994, 0x022599C8, "game"),
        (0x022599F8, 0x02259A50, "game"),
        (0x02259A9C, 0x02259ABE, "game"),
        (0x02259B88, 0x02259BC8, "game"),
        (0x0225A238, 0x0225A8B4, "game"),
        (0x0225B160, 0x0225B298, "game"),
        (0x0225B6A0, 0x0225B6FC, "game"),
        (0x0225BE1C, 0x0225BE2C, "game"),
        (0x0225BF24, 0x0225BF30, "game"),
        (0x0225C1F0, 0x0225C25C, "game"),
        (0x0225C81C, 0x0225C8F0, "game"),
        (0x0225D430, 0x0225D498, "game"),
        (0x02260E48, 0x02260EB0, "game"),
        (0x02260F08, 0x02261034, "game"),
        (0x022611F4, 0x0226126C, "game"),
        (0x022612B4, 0x02261324, "game"),
        (0x022625A4, 0x022628B8, "game"),
        (0x022651B8, 0x02265470, "game"),
        (0x022656DC, 0x02265768, "game"),
        (0x0225D6E0, 0x0225D73C, "game"),
        (0x02269048, 0x022690F0, "game"),
        (0x0226925C, 0x02269320, "game"),
        (0x022693C4, 0x022696DC, "game"),
        (0x0226A444, 0x0226A4F4, "game"),
        (0x0226AA04, 0x0226ABA4, "game"),
        (0x0226B93C, 0x0226B950, "game"),
    ),
    "ov005": (
        (0x022C5900, 0x022C5C00, "game"),
        (0x022CC6B4, 0x022CC790, "game"),
        (0x022DA6EC, 0x022DA7EC, "game"),
        (0x022DADC8, 0x022DAE08, "game"),
        (0x022DBF2C, 0x022DBF40, "game"),
        (0x022DC804, 0x022DCA00, "game"),
        (0x022DCB00, 0x022DCED0, "game"),
        (0x022E0050, 0x022E0080, "game"),
        (0x022F0524, 0x022F05C0, "game"),
        (0x022F1BB8, 0x022F2248, "game"),
        (0x022F28D0, 0x022F2948, "game"),
        (0x022F3430, 0x022F3B94, "game"),
        (0x02307A2C, 0x02307A88, "game"),
        (0x02308478, 0x023087D0, "game"),
        (0x0230898C, 0x02308E18, "game"),
        (0x0230AC70, 0x0230AD10, "game"),
        (0x0230C068, 0x0230C224, "game"),
        (0x0230C764, 0x0230CAB0, "game"),
        (0x0230E448, 0x0230EC04, "game"),
        (0x0230F2FC, 0x0230F320, "game"),
        (0x02310888, 0x02310918, "game"),
        (0x023139D0, 0x02313C98, "game"),
        (0x02316978, 0x023169B4, "game"),
        (0x02320B38, 0x02320BBA, "game"),
        (0x02321F84, 0x02321FA8, "game"),
        (0x02328CF0, 0x02328D58, "game"),
        (0x0232A310, 0x0232A32C, "game"),
        (0x0232AF40, 0x0232AFD0, "game"),
        (0x0232D878, 0x0232D8FA, "game"),
        (0x02335830, 0x02335A84, "game"),
        (0x0234174C, 0x023419A4, "game"),
        (0x023430B0, 0x023431F4, "game"),
        (0x02343260, 0x023433B0, "game"),
        (0x023464C0, 0x02346638, "game"),
        (0x023466C8, 0x02346B8C, "game"),
        (0x02346CA0, 0x02346FA8, "game"),
        (0x0234719C, 0x02347230, "game"),
        (0x02347318, 0x023475F8, "game"),
        (0x02347DD4, 0x02347E18, "game"),
        (0x023481BC, 0x023481D4, "game"),
        (0x02349FCC, 0x0234A0A0, "game"),
        (0x02350CC8, 0x02350E56, "game"),
        (0x023511FC, 0x02351294, "game"),
        (0x023512D4, 0x02351450, "game"),
        (0x02351484, 0x02351508, "game"),
        (0x02352638, 0x023526C4, "game"),
        (0x02355F60, 0x02355F74, "game"),
        (0x02357E88, 0x02358040, "game"),
        (0x0235A6A8, 0x0235A704, "game"),
        (0x0235A9D8, 0x0235AA3C, "game"),
        (0x0235AAE4, 0x0235AFC0, "game"),
        (0x0235C2DC, 0x0235C390, "game"),
        (0x0235DDD4, 0x0235DFB0, "game"),
        (0x023628E0, 0x02362A5C, "game"),
        (0x02367A0C, 0x02367C00, "game"),
        (0x023681DC, 0x023683B0, "game"),
        (0x023683E8, 0x02368614, "game"),
        (0x023686C0, 0x023688D8, "game"),
        (0x0236A438, 0x0236A49C, "game"),
        (0x02374AE8, 0x02374BD2, "game"),
        (0x023804D0, 0x0238059C, "game"),
        (0x023830F4, 0x023832B4, "game"),
        (0x02384944, 0x02384B2C, "game"),
        (0x02388380, 0x02388398, "game"),
        (0x02390178, 0x023907B0, "game"),
        (0x023909A4, 0x02390A70, "game"),
        (0x023914B8, 0x02391590, "game"),
    ),
    "ov006": (
        (0x02155BB8, 0x02155FC4, "game"),
        (0x02156B88, 0x02156E90, "game"),
        (0x02156FB4, 0x02157138, "game"),
        (0x021574E4, 0x02157FA8, "game"),
        (0x02158F6C, 0x0215935C, "game"),
        (0x02159C70, 0x02159C9C, "game"),
        (0x02159CC4, 0x02159CE4, "game"),
        (0x0215A350, 0x0215ADFC, "game"),
        (0x0215CFE0, 0x0215D07C, "game"),
        (0x0215D738, 0x0215D7B8, "game"),
        (0x0215E0C0, 0x0215E13C, "game"),
        (0x0215EE28, 0x0215F46C, "game"),
        (0x0215F85C, 0x0215FA7C, "game"),
        (0x02164D18, 0x02164FD4, "game"),
        (0x0216C220, 0x0216C358, "game"),
        (0x0216DDC8, 0x0216DE90, "game"),
        (0x0216EB60, 0x0216EDD8, "game"),
        (0x0216FF5C, 0x0216FFD8, "game"),
        (0x02171E1C, 0x02171F84, "game"),
        (0x021726E8, 0x021727DC, "game"),
        (0x021883C4, 0x0218861C, "game"),
        (0x0218DFDC, 0x0218E01C, "game"),
        (0x0218E29C, 0x0218E2F8, "game"),
        (0x0218E460, 0x0218E4F0, "game"),
        (0x0218F604, 0x0218F690, "game"),
        (0x0218FC70, 0x0218FC90, "game"),
        (0x02191F94, 0x021924D0, "game"),
        (0x02192694, 0x021926B4, "game"),
    ),
    "ov007": (
        (0x0214E8A0, 0x0214EA38, "game"),
        (0x0214EAB8, 0x0214EF50, "game"),
        (0x021538D4, 0x02153C38, "game"),
        (0x0215402C, 0x0215418C, "game"),
        (0x021545C4, 0x021546A8, "game"),
        (0x02154D44, 0x02155288, "game"),
        (0x02156B88, 0x02157000, "game"),
        (0x02158B90, 0x02159684, "game"),
        (0x0215AD24, 0x0215AF8C, "game"),
        (0x0215CB28, 0x0215CB74, "game"),
    ),
    "ov008": (
        (0x02151944, 0x02151A60, "game"),
        (0x021541F0, 0x02154690, "game"),
        (0x02154E44, 0x02155118, "game"),
        (0x02155C9C, 0x02155F08, "game"),
        (0x0215693C, 0x02156CB4, "game"),
        (0x0215DD60, 0x0215DDAC, "game"),
        (0x021615D0, 0x021615FC, "game"),
    ),
    "ov010": (
        (0x0214DA10, 0x0214DB10, "game"),
        (0x0214DD6C, 0x0214DE78, "game"),
        (0x0214E488, 0x0214E634, "game"),
        (0x021557F8, 0x02155DD8, "game"),
        (0x02157B5C, 0x02157C4C, "game"),
        (0x02157DC0, 0x02157E04, "game"),
    ),
    "ov011": (
        (0x02141708, 0x02141850, "game"),
        (0x02141D10, 0x021425F0, "game"),
        (0x02143D74, 0x021446F8, "game"),
    ),
    "ov013": (
        (0x0214EA58, 0x0214EB28, "game"),
        (0x02151688, 0x02151798, "game"),
    ),
    "ov016": ((0x02151B00, 0x02151B20, "game"),),
    "ov018": (
        (0x0214CD94, 0x0214E1F4, "game"),
        (0x0214EE78, 0x0214F03C, "game"),
        (0x021514DC, 0x021515EC, "game"),
        (0x0215173C, 0x02151EA0, "game"),
        (0x02153E44, 0x02154F04, "game"),
        (0x021550A4, 0x02155774, "game"),
        (0x02155DB8, 0x02155E38, "game"),
        (0x02156730, 0x021572CC, "game"),
        (0x021575BC, 0x02157838, "game"),
        (0x02158EB8, 0x02159F48, "game"),
        (0x0215B4CC, 0x0215B818, "game"),
    ),
    "ov021": (
        (0x02158C5C, 0x0215962C, "game"),
        (0x0215BD74, 0x0215C670, "game"),
    ),
    "ov025": (
        (0x0214CFEC, 0x0214D1B4, "game"),
        (0x0214DF18, 0x0214E1D0, "game"),
    ),
    "ov028": (
        (0x0214C8BC, 0x0214CA5C, "game"),
        (0x0214F9C0, 0x0214FA80, "game"),
        (0x0214FCAC, 0x0214FEC0, "game"),
        (0x021500F8, 0x021501DC, "game"),
        (0x021502E4, 0x021504E0, "game"),
        (0x021504F4, 0x021505A0, "game"),
        (0x0215086C, 0x02150988, "game"),
        (0x0215161C, 0x02151664, "game"),
        (0x021517F0, 0x0215185C, "game"),
        (0x02152698, 0x02152750, "game"),
        (0x02152A1C, 0x02154140, "game"),
    ),
    "ov029": (
        (0x0215CC44, 0x0215D188, "game"),
        (0x0215D414, 0x0215D4E8, "game"),
        (0x02161D80, 0x021629A8, "game"),
        (0x02163118, 0x02163568, "game"),
        (0x02165ED0, 0x02166584, "game"),
        (0x02166834, 0x021668D4, "game"),
        (0x02166AC0, 0x02166C4C, "game"),
        (0x02166F44, 0x021670CC, "game"),
        (0x02167E14, 0x021681FC, "game"),
        (0x02168B78, 0x02168D34, "game"),
        (0x0216919C, 0x02169FB8, "game"),
        (0x0216A2B4, 0x0216A5B4, "game"),
        (0x0216A684, 0x0216AA0C, "game"),
        (0x0217049C, 0x02170AC8, "game"),
        (0x02170F2C, 0x02171D48, "game"),
        (0x0217327C, 0x02173308, "game"),
        (0x02173E20, 0x02174068, "game"),
        (0x02174194, 0x02174B48, "game"),
        (0x021751C8, 0x02175644, "game"),
        (0x02175E78, 0x0217690C, "game"),
        (0x021772DC, 0x02177708, "game"),
    ),
    "ov031": (
        (0x0215CD5C, 0x0215CED8, "game"),
        (0x0215D0A8, 0x0215D46C, "game"),
        (0x0215E708, 0x0215F804, "game"),
        (0x021629E8, 0x02166AC4, "game"),
        (0x02166B24, 0x02167A5C, "game"),
        (0x02167C50, 0x02167DA4, "game"),
        (0x02167E08, 0x021687D0, "game"),
        (0x02168898, 0x021688B4, "game"),
        (0x021688DC, 0x021688F8, "game"),
        (0x02168920, 0x0216893C, "game"),
        (0x02168F24, 0x02168F34, "game"),
        (0x021690B4, 0x021690E4, "game"),
        (0x02169824, 0x02169AFC, "game"),
        (0x02169E64, 0x0216A0F4, "game"),
        (0x0216AB44, 0x0216AC08, "game"),
        (0x0216AC20, 0x0216AEE4, "game"),
        (0x0216AFBC, 0x0216B424, "game"),
        (0x0216BB10, 0x0216C3B0, "game"),
        (0x0216CB38, 0x0216D7EC, "game"),
        (0x021704E4, 0x02170568, "game"),
        (0x021714A4, 0x0217157C, "game"),
        (0x0217173C, 0x02171AD0, "game"),
        (0x02172B70, 0x02172B80, "game"),
        (0x02172E48, 0x02173048, "game"),
        (0x02173194, 0x02173238, "game"),
        (0x02173260, 0x02173428, "game"),
        (0x02173440, 0x02173534, "game"),
        (0x02173664, 0x021737C4, "game"),
        (0x02173980, 0x02173FA0, "game"),
        (0x02174280, 0x021742B0, "game"),
        (0x02174414, 0x021763D4, "game"),
        (0x02176820, 0x02176D2C, "game"),
        (0x02176E50, 0x021774BC, "game"),
        (0x021777F0, 0x02177A2C, "game"),
        (0x02178E18, 0x02179440, "game"),
        (0x0217957C, 0x0217E664, "game"),
        (0x0217FC9C, 0x02180AD8, "game"),
    ),
    "ov032": (
        (0x0215FE90, 0x0216015C, "game"),
        (0x02160A70, 0x02160AAC, "game"),
        (0x02161338, 0x02161484, "game"),
    ),
    "ov034": (
        (0x0215E980, 0x0215E9CC, "game"),
    ),
    "ov035": (
        (0x0215DD60, 0x0215E4B4, "game"),
        (0x0215E6F0, 0x0215E770, "game"),
        (0x02164184, 0x0216421C, "game"),
        (0x021650C8, 0x0216518C, "game"),
    ),
    "ov042": (
        (0x0215D7CC, 0x0215D808, "game"),
        (0x0215D9FC, 0x0215DFD4, "game"),
        (0x0215E81C, 0x0215FE20, "game"),
        (0x021607E4, 0x02160A88, "game"),
        (0x02161904, 0x02161D84, "game"),
    ),
    "ov044": ((0x0214EE3C, 0x0214FB0C, "game"),),
    "ov045": ((0x0214EE14, 0x0214FAA0, "game"),),
    "ov046": (
        (0x0214CF84, 0x0214D25C, "game"),
        (0x0214DD68, 0x0214FABC, "game"),
    ),
}


@dataclass(frozen=True)
class Symbol:
    address: int
    unknown_size: bool = False
    metadata: bool = False
    mode: str = ""
    size: int = 0
    transition: bool = False


def read_symbols(root: Path) -> dict[tuple[str, str], Symbol]:
    symbols = {}
    for module in MODULES:
        folder = root
        if module.startswith("ov"):
            folder = root / "overlays" / module
        elif module != "main":
            folder = root / module
        path = folder / "symbols.txt"
        for line in path.read_text(encoding="utf-8").splitlines():
            match = re.match(r"(\S+)\s+kind:(\S+)\s+addr:(0x[0-9a-fA-F]+)\b", line)
            if not match:
                if "kind:function(" in line:
                    raise ValueError(f"{path}: malformed function symbol {line}")
                continue
            name, kind, address = match.groups()
            key = module, name
            # objdiff includes this data symbol in the executable section.
            metadata = key == ("main", "BuildInfo") and kind.startswith("data(")
            if not metadata and not kind.startswith("function("):
                continue
            if key in symbols:
                raise ValueError(f"{path}: ambiguous symbol {name}")
            definition = re.match(r"function\((arm|thumb),size=(\w+)", kind)
            symbols[key] = Symbol(
                int(address, 16),
                ",unknown" in kind,
                metadata,
                definition[1] if definition else "",
                int(definition[2], 0) if definition else 0,
            )
    return symbols


def transition_sites(data: bytes, base: int, target: int, relocs: str) -> set[int]:
    """Cross-check direct ARM BLX instructions against the module's relocations."""
    if len(data) % 4 or base % 4:
        raise ValueError("unaligned overlay image")
    decoded = set()
    for offset in range(0, len(data), 4):
        value = struct.unpack_from("<I", data, offset)[0]
        if value & 0xFE000000 == 0xFA000000:
            address = base + offset
            if destination("arm_call_thumb", address, value) == target:
                decoded.add(address)
    declared = set()
    for line in relocs.splitlines():
        if not line.startswith("from:"):
            continue
        fields = dict(item.split(":", 1) for item in line.split())
        if fields.get("module") != "main" or fields["kind"] != "arm_call_thumb":
            continue
        if int(fields["to"], 0) != target or int(fields.get("add", "0"), 0):
            continue
        site = int(fields["from"], 0)
        if site in declared:
            raise ValueError(f"duplicate transition at {site:#x}")
        declared.add(site)
    if decoded != declared:
        raise ValueError(
            f"transition relocation mismatch at {min(decoded ^ declared):#x}"
        )
    return decoded


def transition_callers(
    symbols: dict[str, Symbol], sites: set[int]
) -> dict[str, list[int]]:
    callers = {}
    for site in sorted(sites):
        owners = [
            name
            for name, sym in symbols.items()
            if sym.address <= site and site + 4 <= sym.address + sym.size
        ]
        if len(owners) != 1:
            raise ValueError(f"expected one transition caller at {site:#x}")
        name = owners[0]
        sym = symbols[name]
        if sym.mode != "arm" or sym.unknown_size:
            raise ValueError(f"unverified ARM caller {name}")
        callers.setdefault(name, []).append(site)
    return callers


def map_transitions(
    root: Path, extract: Path, symbols: dict[tuple[str, str], Symbol], details: bool
) -> None:
    entry = symbols["main", "Overlay_RequestTransition"]
    if entry.mode != "thumb" or entry.address != 0x02016CF4:
        raise ValueError("unexpected BYYP transition target")
    target = entry.address
    arm = (extract / "arm9" / "arm9.bin").read_bytes()
    ids = overlay_ids(arm[0xA9CF8:0xA9E88])
    calls = functions = modules = size = 0
    for module in MODULES:
        if not module.startswith("ov"):
            continue
        folder = root / "overlays" / module
        layout = (folder / "delinks.txt").read_text()
        match = re.search(r"start:(0x[0-9a-fA-F]+)", layout)
        if not match:
            raise ValueError(f"{module}: missing base")
        data = (extract / "arm9_overlays" / f"{module}.bin").read_bytes()
        local = {name: sym for (owner, name), sym in symbols.items() if owner == module}
        try:
            sites = transition_sites(
                data, int(match[1], 0), target, (folder / "relocs.txt").read_text()
            )
            callers = transition_callers(local, sites)
        except ValueError as error:
            raise ValueError(f"{module}: {error}") from error
        calls += len(sites)
        functions += len(callers)
        modules += bool(callers)
        for name, addresses in callers.items():
            sym = local[name]
            symbols[module, name] = replace(sym, transition=True)
            size += sym.size
            if details:
                locations = " ".join(f"{site:#010x}" for site in addresses)
                print(f"{module} {sym.address:#010x} {sym.size:5} {name}  {locations}")
    print(
        f"Transition calls: {calls} sites in {functions} functions, {size} bytes across {modules} overlays"
    )
    if details:
        print("Request index -> ROM overlay ID (other entries are identical)")
        for index, value in enumerate(ids):
            if index != value:
                print(f"{index} -> {value}")


def overlay_ids(table: bytes) -> list[int]:
    if len(table) != 50 * 8:
        raise ValueError("expected 50 overlay load records")
    ids = [idx for idx, _ in struct.iter_unpack("<II", table)]
    if sorted(ids) != list(range(50)):
        raise ValueError("overlay load records do not cover IDs 0 through 49")
    return ids


def module_name(unit: str) -> str:
    gap = re.fullmatch(r"_dsd_gap@(\w+)_\d+", unit)
    if gap:
        return gap[1]
    # Source directories may have a descriptive suffix after the module ID.
    source = re.match(r"src/(main|itcm|dtcm|ov\d{3})(?:_[^/]+)?/", unit)
    if source:
        return source[1]
    raise ValueError(f"cannot identify module for {unit}")


def ownership(module: str, symbol: Symbol, size: int) -> str:
    if symbol.metadata:
        return "metadata"
    if symbol.transition and size != symbol.size:
        raise ValueError(
            f"{module}: transition caller size differs at {symbol.address:#x}"
        )
    start = symbol.address
    end = start + size
    for low, high, group in RANGES.get(module, ()):
        if low <= start < high and end <= high:
            if symbol.transition and group != "game":
                raise ValueError(f"{module}: transition caller in {group} range")
            return group
        if start < high and end > low:
            raise ValueError(
                f"{module}: entry at {start:#x} crosses ownership boundary"
            )
    return "game" if symbol.transition else "unclassified"


def check_counts(name: str, counts: Counter, measures: dict) -> None:
    for key in (
        "total_functions",
        "matched_functions",
        "total_code",
        "matched_code",
        "complete_code",
    ):
        expected = int(measures.get(key, 0))
        if counts[key] != expected:
            raise ValueError(f"{name}: {key} {counts[key]} != objdiff {expected}")


def summarize(report: dict, symbols: dict[tuple[str, str], Symbol]) -> dict:
    by_module = {module: {g: Counter() for g in GROUPS} for module in MODULES}
    remaining = symbols.copy()
    for unit in report["units"]:
        name = unit["name"]
        module = module_name(name)
        if module not in by_module:
            raise ValueError(f"unknown module {module}")
        complete = unit["metadata"]["complete"]
        subtotal = Counter()
        for function in unit.get("functions", []):
            key = module, function["name"]
            symbol = remaining.pop(key, None)
            if symbol is None:
                raise ValueError(f"{name}: missing or duplicate symbol {key[1]}")
            size = int(function["size"])
            if size < 0:
                raise ValueError(f"{name}: negative size for {key[1]}")
            group = ownership(module, symbol, size)
            matched = function.get("fuzzy_match_percent") == 100
            counts = Counter(total_functions=1, total_code=size)
            if symbol.unknown_size:
                counts["unknown_size"] = 1
            if matched:
                counts.update(matched_functions=1, matched_code=size)
            if complete:
                counts.update(complete_functions=1, complete_code=size)
            by_module[module][group].update(counts)
            subtotal.update(counts)
        check_counts(name, subtotal, unit["measures"])
    missing = [key for key, symbol in remaining.items() if not symbol.metadata]
    if missing:
        raise ValueError(
            f"{len(missing)} functions absent from report, first {missing[0]}"
        )
    totals = {g: sum((row[g] for row in by_module.values()), Counter()) for g in GROUPS}
    check_counts("report", sum(totals.values(), Counter()), report["measures"])
    return {"all": totals, **by_module}


def display(summary: dict, modules: bool) -> None:
    print("BYYP ARM9 code by ownership (partial map)")
    print(
        "Module  Group           Entries  Matched  Linked     Bytes  Matched  Linked  Unknown sizes"
    )
    for module, groups in summary.items():
        if module != "all" and not modules:
            continue
        if not any(groups.values()):
            print(f"{module:7} No reported code")
            continue
        for group, c in groups.items():
            if c["total_functions"]:
                print(
                    f"{module:7} {group:14} {c['total_functions']:8} {c['matched_functions']:8}"
                    f" {c['complete_functions']:7} {c['total_code']:9} {c['matched_code']:8}"
                    f" {c['complete_code']:7} {c['unknown_size']:14}"
                )
    game = summary["all"]["game"]
    if game["total_code"]:
        print(
            f"Classified game bytes only: {game['matched_code'] / game['total_code']:.2%} matched,"
            f" {game['complete_code'] / game['total_code']:.2%} linked from source."
        )
    print(
        "Unclassified code remains outside this denominator. See docs/code_progress.md."
    )


def check_readme(text: str, measures: dict, groups: dict) -> None:
    """Compare published code metrics with the verified report and symbol map."""
    linked = sum(counts["complete_functions"] for counts in groups.values())
    expected = {
        "Matching C functions": (
            f"{measures['matched_functions']:,} of {measures['total_functions']:,} functions "
            f"({measures['matched_functions_percent']:.2f} %) cover "
            f"{int(measures['matched_code']):,} of {int(measures['total_code']):,} code bytes "
            f"({measures['matched_code_percent']:.2f} %)"
        ),
        "Linked from C": (
            f"{linked:,} functions in {measures['complete_units']:,} complete units cover "
            f"{int(measures['complete_code']):,} code bytes ({measures['complete_code_percent']:.2f} %)"
        ),
        "Code ownership": (
            f"{groups['game']['total_code']:,} bytes of mapped game code from libraries, "
            f"metadata and {groups['unclassified']['total_code']:,} unclassified bytes"
        ),
    }
    check_rows(text, expected)


def check_archives(text: str, inventory: Path) -> None:
    """Count outer PAC members once, regardless of nested rows and editor options."""
    with inventory.open(encoding="utf-8", newline="") as stream:
        members = [row for row in csv.DictReader(stream) if not row["child"]]
    archives = {row["archive"] for row in members}
    counts = Counter(row["access"] for row in members)
    if not members or len({(r["archive"], r["member"]) for r in members}) != len(members):
        raise ValueError("empty or duplicate PAC inventory")
    if counts.keys() - {"editor", "container", "binary"}:
        raise ValueError(f"unreported PAC access category in inventory: {counts}")
    containers = f"Another {counts['container']:,} split into binary files and " if counts["container"] else ""
    check_rows(text, {
        "Archive rebuild": f"all {len(archives):,} PACs from {len(members):,} extracted members",
        "Archive editors": (
            f"at least part of {counts['editor']:,} members. {containers}"
            f"{counts['binary']:,} have no dedicated converter"
        ),
    })


def check_rows(text: str, expected: dict[str, str]) -> None:
    progress = []
    active = False
    for line in text.splitlines():
        if line.startswith("## "):
            active = line == "## Progress"
        elif active:
            progress.append(re.sub(r"\[([^\]]+)\]\([^)]+\)", r"\1", line))
    errors = []
    for label, value in expected.items():
        prefix = f"| **{label}** | "
        rows = [line[len(prefix) :] for line in progress if line.startswith(prefix)]
        if len(rows) != 1 or " " + value not in " " + rows[0]:
            errors.append(f"{label} should contain {value}")
    if errors:
        raise ValueError("README.md Progress mismatch\n" + "\n".join(errors))


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--modules", action="store_true", help="include all 53 modules")
    parser.add_argument("--inventory", type=Path, help="check README archive rows against this inventory CSV")
    parser.add_argument(
        "--check-readme",
        action="store_true",
        help="check the matching, linked and ownership rows in README.md",
    )
    parser.add_argument(
        "--transitions",
        action="store_true",
        help="list direct overlay callers and nonidentity load indices",
    )
    args = parser.parse_args()
    try:
        report = json.loads(Path("build/eur/report.json").read_text(encoding="utf-8"))
        symbols = read_symbols(Path("config/eur/arm9"))
        map_transitions(
            Path("config/eur/arm9"), Path("extract/eur"), symbols, args.transitions
        )
        summary = summarize(report, symbols)
        display(summary, args.modules)
        if args.check_readme:
            check_readme(
                Path("README.md").read_text(encoding="utf-8"),
                report["measures"],
                summary["all"],
            )
            print("README.md code metrics match the report and ownership map.")
        if args.inventory:
            check_archives(Path("README.md").read_text(encoding="utf-8"), args.inventory)
            print("README.md archive metrics match the PAC inventory.")
    except (OSError, ValueError, KeyError) as error:
        parser.error(str(error))


if __name__ == "__main__":
    main()

// Mode setters. func_02018dfc resets the shared state (data_020b878c, include/variables.h); the
// others call it and then pick a mode in unk_080.
#pragma thumb on

#include "functions.h"
#include "variables.h"

void func_020185dc(s32 arg0);

void func_02018dfc(void) {
    data_020b878c.unk_0A8 = 0;
    data_020b878c.unk_0B4 = 0;
    data_020b878c.unk_0B8 = -1;
    data_020b878c.unk_464 = 0;
    if (func_0201b36c(0x2733) == FALSE && func_0201b36c(0x2734) == FALSE &&
        func_0201b36c(0x2735) == FALSE) {
        data_020b878c.unk_488 = 2;
    }
    data_020b878c.unk_468 = 0;
    data_020b878c.unk_46C = 1;
    data_020b878c.unk_460 = 0;
    data_020b878c.unk_78C = 0;
    data_020b878c.unk_0BC = 0;
    data_020b878c.unk_0C0 = 0;
    data_020b878c.unk_454 = 0;
    data_020b878c.unk_458 = 0;
    data_020b878c.unk_084 = 0;
}

void func_02018e6c(s32 arg0, s32 arg1) {
    func_02018dfc();
    data_020b878c.unk_080 = 0;
    data_020b878c.unk_088 = 0;
    data_020b878c.unk_07C = arg0;
    data_020b878c.unk_0AC = arg1;
}

void func_02018e90(void) {
}

void func_02018e94(void) {
}

void func_02018e98(s32 arg0) {
    func_02018dfc();
    data_020b878c.unk_08C = 0;
    func_020185dc(0);
    func_020189b8(1, arg0, func_0201a428(arg0 & 0x7FFFFFFF));
    data_020b878c.unk_080 = 7;
    data_020b878c.unk_07C = 0;
    data_020b878c.unk_0AC = 0;
    data_020b878c.unk_088 = 8000;
}

void func_02018edc(void) {
    func_02018dfc();
    func_020185dc(0);
    func_020185dc(1);
    data_020b878c.unk_488 = 0;
    data_020b878c.unk_0A8 = 0;
    data_020b878c.unk_080 = 8;
    data_020b878c.unk_084 = 16;
}

void func_02018f0c(void) {
    func_02018dfc();
    func_020185dc(0);
    func_020185dc(1);
    data_020b878c.unk_488 = 0;
    data_020b878c.unk_0A8 = 0;
    data_020b878c.unk_080 = 10;
    data_020b878c.unk_084 = 0;
}

void func_02018f38(void) {
    func_02018dfc();
    func_020185dc(0);
    func_020185dc(1);
    data_020b878c.unk_488 = 0;
    data_020b878c.unk_0A8 = 0;
    data_020b878c.unk_080 = 11;
    data_020b878c.unk_084 = 0;
}

void func_02018f64(void) {
    func_02018dfc();
    func_020185dc(0);
    func_020185dc(1);
    data_020b878c.unk_488 = 0;
    data_020b878c.unk_0A8 = 0;
    data_020b878c.unk_080 = 12;
    data_020b878c.unk_084 = 0;
}

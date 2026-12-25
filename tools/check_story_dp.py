"""Exercise overlay 31 Duel Point transactions from check_rpg_paths.py."""

import struct
from contextlib import contextmanager

from check_shift import check
from unicorn import UC_HOOK_MEM_WRITE
from unicorn.arm_const import UC_ARM_REG_R0

PROFILE_SIZE = 0x3338
DUEL_POINTS = 0x28
MAX_DP = 9_999_999
MASK = 0xFFFFFFFF
MIN_INT = -0x80000000
MAX_INT = 0x7FFFFFFF
REWARD_STARTS = (0, 1, 123, MAX_DP - 11, MAX_DP - 10, MAX_DP - 9, MAX_DP)

# Calls to the comparison and deduction, then the insufficient-funds target.
PAYMENTS = {
    "bar01": (
        (0x3ED8, 0x3EF1, 0x3F1D), (0x3FB7, 0x3FD0, 0x3FFC),
        (0x4096, 0x40AF, 0x40E9), (0x4197, 0x41B0, 0x4214), (0x42D0, 0x42EC, 0x436B),
    ),
    "bik01": ((0x38AD, 0x38C9, 0x3E99),),
    "bik02": ((0x3895, 0x38B1, 0x3E81),),
    "car01": ((0x37F6, 0x3812, 0x3DE2),),
    "car02": ((0x3A1C, 0x3A38, 0x4008),),
}
REFUSAL_PATHS = {"bik01": 0x22EC, "bik02": 0x22EA, "car01": 0x22CA, "car02": 0x23B6}


def signed(value):
    return ((value & MASK) ^ 0x80000000) - 0x80000000


@contextmanager
def balance(branch, initial):
    """Seed one balance and restore the whole profile even on a failed check."""
    profile = branch.story.addr["gSaveProfile"]
    saved = bytes(branch.cpu.mem_read(profile, PROFILE_SIZE))
    try:
        branch.cpu.mem_write(profile + DUEL_POINTS, struct.pack("<I", initial & MASK))
        yield
    finally:
        branch.cpu.mem_write(profile, saved)


@contextmanager
def transaction(branch, initial, delta=None):
    """Compare every store, including the uncapped sum, and all final profile bytes."""
    cpu = branch.cpu
    profile = branch.story.addr["gSaveProfile"]
    check("DP before transaction", branch.story.word(profile + DUEL_POINTS), initial & MASK)
    expected = cpu.mem_read(profile, PROFILE_SIZE)
    writes = []
    if delta is not None:
        total = signed(initial + delta)
        writes.append((DUEL_POINTS, 4, total & MASK))
        if total > MAX_DP:
            writes.append((DUEL_POINTS, 4, MAX_DP))
        struct.pack_into("<I", expected, DUEL_POINTS, min(total, MAX_DP) & MASK)

    stores = []

    def observe(uc, access, addr, size, value, data):
        stores.append((addr - profile, size, value & MASK))

    hook = cpu.hook_add(UC_HOOK_MEM_WRITE, observe, begin=profile, end=profile + PROFILE_SIZE - 1)
    try:
        yield
        if stores != writes:
            raise SystemExit(f"{branch.label}: profile stores {stores}, expected {writes}")
        if cpu.mem_read(profile, PROFILE_SIZE) != expected:
            raise SystemExit(f"{branch.label}: changed profile after DP transaction")
    finally:
        cpu.hook_del(hook)


def dispatch(branch, op, argument, result=None):
    """Use only after the last script step. The ARM dispatcher reuses the VM stack."""
    branch.cpu.mem_write(branch.data + 4, struct.pack("<I", argument & MASK))
    branch.results = []
    branch.story.call("func_ov031_02165678", op, branch.data + 4)
    expected = [] if result is None else [(branch.data + 0x104, 4, result & MASK)]
    if branch.results != expected:
        raise SystemExit(f"{branch.label}: {op:#x} stores {branch.results}, expected {expected}")


def read_balance(branch, amount):
    with transaction(branch, amount):
        dispatch(branch, 0x602, 0, amount)
        for threshold in (amount - 1, amount, amount + 1, 0, -1, MIN_INT, MAX_INT):
            dispatch(branch, 0x603, threshold, int(amount >= signed(threshold)))


def repeat_bonus(branch, initial):
    # The caption stopped at the dispatch of 0x888. Finish it before adding DP.
    branch.results = []
    branch.finish()
    branch.expect(0x7C7C, 0x601, 10)
    with transaction(branch, initial, 10):
        branch.finish()
    read_balance(branch, min(initial + 10, MAX_DP))
    branch.dp_rewards += 1


def check_bounds(branch):
    """Synthetic ARM inputs include values outside the normal script balance range."""
    for initial, delta in (
        (0, 0), (0, -1), (10, -11), (10, -10), (10, -9), (MAX_DP, -1),
        (MAX_DP, 10), (MAX_DP - 1, 1), (0, MAX_INT), (1, MAX_INT), (0, MIN_INT), (-1, 2),
    ):
        with branch.case(f"DP {initial} plus {delta}", {}), balance(branch, initial):
            with transaction(branch, initial, delta):
                dispatch(branch, 0x601, delta)
            read_balance(branch, min(signed(initial + delta), MAX_DP))
            branch.dp_limits += 1


def refusal(branch, stem, target):
    if stem == "bar01":
        branch.expect(target + 11, 0x882, 22, 179, MASK, 0, 1)
    else:
        # The call at target + 9 enters the scene helper, which issues 0x550.
        branch.expect(0x322E, 0x550, REFUSAL_PATHS[stem], 1, entry=0x1730)
        if (target + 12, 0x31DC) not in zip(branch.ips, branch.ips[1:]):
            raise SystemExit(f"{branch.label}: missed scene helper")
    if target not in branch.ips:
        raise SystemExit(f"{branch.label}: missed refusal at {target:#x}")


def script_price(branch, stem, gate):
    # MOV AX, price / MOV BX, 0. Check the actual debit independently below.
    mov_ax, price, mov_bx, high = struct.unpack_from("<BHBH", branch.script.code, gate - 6)
    if (mov_ax, mov_bx, high) != (0xB8, 0xBB, 0) or not price:
        raise SystemExit(f"{stem}: expected a positive 16-bit price before {gate:#x}")
    return price


def payment(branch, stem, site, price, initial, *, start=None, resume=None):
    """Continue at dispatch return, resume after a choice or enter the comparison directly."""
    gate, debit, failure = site
    enough = initial >= price
    with transaction(branch, initial):
        branch.expect(gate, 0x603, price, start=start, resume=resume)
        branch.finish(int(enough))
        if enough:
            # Verify both scene requests but supply their return values.
            branch.expect(debit - 15, 0xA01, 30)
            branch.cpu.reg_write(UC_ARM_REG_R0, 0)
            branch.expect(debit - 9, 0x980, 199)
            branch.cpu.reg_write(UC_ARM_REG_R0, 0)
            branch.expect(debit, 0x601, -price & MASK)
        else:
            refusal(branch, stem, failure)
    if enough:
        with transaction(branch, initial, -price):
            branch.finish()
            branch.expect(debit + 6, 0xA01, 45 if stem == "bar01" else 90)
        branch.dp_paid += 1
    else:
        branch.dp_refused += 1


def check_payments(branch, stem):
    """Run both sides of the nine direct comparisons. Allow matching price edits."""
    for site in PAYMENTS[stem]:
        gate = site[0]
        price = script_price(branch, stem, gate)
        for initial in (0, price - 1, price, price + 1, MAX_DP):
            label = f"{stem} {gate:#x} price {price} balance {initial}"
            with branch.case(label, {}), balance(branch, initial):
                payment(branch, stem, site, price, initial, start=gate - 6)

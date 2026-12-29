"""Expected RGB555 background during a main menu profile write."""

DEFAULT_RGB = (0, 6, 10)


def add_pulse_options(parser):
    parser.add_argument("--dim-save", action="store_true", help="expect SAVE_PULSE_SHIFT 2 instead of 1")
    parser.add_argument("--save-rgb", nargs=3, type=int, choices=range(32), default=DEFAULT_RGB,
                        metavar=("R", "G", "B"), help="save background channels from 0 to 31")


def save_ramp(rgb, dim):
    """Return one half-cycle, including both endpoints."""
    steps = [(31 - channel) // (4 if dim else 2) for channel in rgb]
    return [sum((base + step * tick // 32) << shift for base, step, shift in zip(rgb, steps, (0, 5, 10)))
            for tick in range(33)]

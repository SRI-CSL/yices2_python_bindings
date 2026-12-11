"""Private range checks for integer arguments.

ctypes silently wraps a Python int that is out of range around to fit the C type of a
function's parameter (so -1 becomes 2**32 - 1 for a uint32_t, and 2**32 + 1 becomes 1).
The new wrappers use these checks to raise a YicesException instead.
"""

from .YicesException import YicesException


def _check_range(value, low, high, name):
    """Returns value if low <= value < high, raises a YicesException otherwise."""
    if not low <= value < high:
        raise YicesException(msg='{0} must be in [{1}, {2}), got {3!r}\n'.format(name, low, high, value))
    return value


def check_uint32(value, name):
    """Returns value if it fits a C uint32_t."""
    return _check_range(value, 0, 2**32, name)


def check_int32(value, name):
    """Returns value if it fits a C int32_t."""
    return _check_range(value, -2**31, 2**31, name)

"""Private checks of the arguments of the new wrappers.

ctypes wraps a Python int that is out of range around to fit the C type of a function's
parameter (so -1 becomes 2**32 - 1 for a uint32_t, and 2**32 + 1 becomes 1), and it passes None
as a NULL pointer, which the library does not survive. The wrappers use these checks to refuse
such arguments before they reach the library:

 - a value of the wrong Python type (a float, a str or None for an int, an int for a name) is a TypeError;
 - an int that does not fit in the C type, or a name that cannot be passed to C, is a YicesException.
"""

import operator

from .YicesException import YicesException


def _check_range(value, low, high, name):
    """Returns value as a Python int if low <= value < high, raises otherwise."""
    index = operator.index(value)      # a TypeError for a float, a str, None, ...
    if not low <= index < high:
        raise YicesException(msg='{0} must be in [{1}, {2}), got {3!r}\n'.format(name, low, high, value))
    return index


def check_uint32(value, name):
    """Returns value if it fits a C uint32_t."""
    return _check_range(value, 0, 2**32, name)


def check_int32(value, name):
    """Returns value if it fits a C int32_t."""
    return _check_range(value, -2**31, 2**31, name)


def check_id(value, name='an id'):
    """Returns value if it fits the C type of the ids of terms, types and type macros (int32_t)."""
    return check_int32(value, name)


def check_ids(values, name='an id'):
    """Returns the list of the values, if they are all valid ids."""
    return [check_int32(value, name) for value in values]


def check_name(name, where):
    """Returns name if it can be given to the library as a C string.

    Anything but a str would be converted to some other name or crash (None), and
    a NUL character would end the C string there.
    """
    if not isinstance(name, str):
        raise TypeError('{0}: the name must be a str, got {1!r}'.format(where, name))
    if '\0' in name:
        raise YicesException(msg='{0}: the name must not contain a NUL character, got {1!r}\n'.format(where, name))
    return name

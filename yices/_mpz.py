"""Private helpers that move Python ints in and out of GMP mpz_t objects.

The finite-field and model functions of the Yices API take and return mpz_t values.
The objects made by yices_api.yices_new_mpz are never freed by yices_api, so the
Pythonesque classes create them here, inside a context manager that clears them.
"""

import operator

from contextlib import contextmanager
from ctypes import POINTER, byref

import yices_api as yapi

from .YicesException import YicesException


def _clear(z):
    """Releases the memory held by the mpz_t object z."""
    clear = yapi.libgmp.__gmpz_clear
    clear.restype = None
    clear.argtypes = [POINTER(yapi.mpz_t)]
    clear(byref(z))


@contextmanager
def temp_mpz(value=0):
    """Yields a new mpz_t object set to the Python int value, and clears it on exit.

    Anything but an int is a TypeError: GMP would parse a str in base 0 (where '013' is octal),
    and yices_new_mpz(None) would mean 0.
    """
    value = operator.index(value)
    z = yapi.yices_new_mpz() if yapi.hasGMP() else None
    if z is None:
        raise YicesException(msg='this function needs the GMP library, which is not available\n')
    try:
        yapi.yices_set_mpz(z, value)
        yield z
    finally:
        _clear(z)


def mpz_int(z):
    """Returns the value of the mpz_t object z as a Python int."""
    return yapi.yices_get_mpz_int(z)

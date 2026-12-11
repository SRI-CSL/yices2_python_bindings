"""What the loaded libyices can do, so that the tests that need more than it has are skipped.

The tests are written against the development version of libyices, and they have to run against
the released 2.8.0 as well. The two report the same version number, so the differences are tested
for by trying them out, and not by looking at the version. A probe that may crash the library
runs in a subprocess, and is run once.

 - needs_gmp: the GMP library is needed by everything that handles an mpz_t
 - needs_ff_queries: yices_type_is_ff and yices_ff_type_order, added after the 2.8.0 release
 - needs_ff_reduction: a finite field value in a model is reduced modulo the order; 2.8.0 keeps 12 in GF(7)
 - needs_mcsat: libyices was built with MCSAT; non-linear arithmetic and interpolation need it
 - needs_macro_fix: the fixes to the type macro functions, see SRI-CSL/yices2#758; without them
   deleting a bad macro id crashes the process, and the types that macros give are not kept
"""

import functools
import os
import subprocess
import sys
import unittest

import yices_api as yapi


needs_gmp = unittest.skipUnless(yapi.hasGMP(), 'needs the GMP library')

needs_ff_queries = unittest.skipUnless(
    hasattr(yapi.libyices, 'yices_type_is_ff') and hasattr(yapi.libyices, 'yices_ff_type_order'),
    'needs a libyices with yices_type_is_ff and yices_ff_type_order (added after the 2.8.0 release)')

needs_mcsat = unittest.skipUnless(bool(yapi.yices_has_mcsat()), 'needs a libyices built with MCSAT')


# Sets 12 in GF(7), and prints the value that the model holds.
_FF_REDUCTION_PROBE = '''
import yices_api as y
y.yices_init()
x = y.yices_new_uninterpreted_term(y.yices_ff_type(y.yices_new_mpz(7)))
mdl = y.yices_model_from_map(0, None, None)
y.yices_model_set_ff_mpz(mdl, x, y.yices_new_mpz(12))
val, mod = y.yices_new_mpz(), y.yices_new_mpz()
y.yices_get_ff_value(mdl, x, val, mod)
print('VALUE', y.yices_get_mpz_int(val))
'''

# Deletes a type constructor twice; a libyices with the fixes reports INVALID_MACRO the second time,
# an older one may crash.
_MACRO_FIX_PROBE = '''
import yices_api as y
y.yices_init()
c = y.yices_type_constructor('probe_c', 1)
y.yices_delete_type_macro(c)
y.yices_clear_error()
y.yices_delete_type_macro(c)
print('FIXED' if y.yices_error_code() == y.INVALID_MACRO else 'OLD')
'''


def _probe(code):
    """Runs code in a new interpreter, in the directory of the bindings; returns its output, or '' if it failed."""
    root = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
    try:
        done = subprocess.run([sys.executable, '-c', code], cwd=root,
                              capture_output=True, text=True, timeout=60, check=False)
    except subprocess.TimeoutExpired:
        return ''
    return done.stdout if done.returncode == 0 else ''


@functools.lru_cache(maxsize=None)
def library_reduces_ff():
    """True if the loaded libyices reduces the finite field values that are put in a model."""
    return 'VALUE 5' in _probe(_FF_REDUCTION_PROBE)


@functools.lru_cache(maxsize=None)
def library_has_macro_fix():
    """True if the loaded libyices survives and reports bad type macro ids (the fixes of yices2#758).

    The environment variable YICES_TEST_MACROS=1 (resp. 0) forces the answer to True (resp. False).
    """
    forced = os.environ.get('YICES_TEST_MACROS')
    if forced in ('0', '1'):
        return forced == '1'
    return 'FIXED' in _probe(_MACRO_FIX_PROBE)


def needs_ff_reduction(test):
    """Decorator: skips the test where the library does not reduce finite field values (checked when it runs)."""
    @functools.wraps(test)
    def wrapper(self, *args, **kwargs):
        if not library_reduces_ff():
            self.skipTest('needs a libyices that reduces finite field values modulo the order (not in 2.8.0)')
        return test(self, *args, **kwargs)
    return wrapper


def skip_unless_macro_fix():
    """For setUpClass: skips the whole class where the library has not got the type macro fixes."""
    if not library_has_macro_fix():
        raise unittest.SkipTest('needs a libyices with the type macro fixes of SRI-CSL/yices2#758')

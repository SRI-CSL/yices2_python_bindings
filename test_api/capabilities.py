"""What the loaded libyices can do, so that the tests that need more than it has are skipped.

The tests are written against the development version of libyices, and they have to run against
the released 2.8.0 as well. The two report the same version number, so the differences are tested
for by trying them out, and not by looking at the version. A probe that may crash the library
runs in a subprocess, and is run once.

 - needs_gmp: the GMP library is needed by everything that handles an mpz_t
 - needs_ff_queries: yices_type_is_ff and yices_ff_type_order, added after the 2.8.0 release
 - needs_ff_reduction: a finite field value in a model is reduced modulo the order; 2.8.0 keeps 12 in GF(7)
 - needs_mcsat: libyices was built with MCSAT; non-linear arithmetic and interpolation need it
 - skip_unless_macro_fix (for setUpClass): the fixes to the type macro functions, see SRI-CSL/yices2#758;
   without them deleting a bad macro id crashes the process, and the types that macros give are not kept

A test that is skipped is not a test that passed: if every leg of a CI matrix skipped the same tests, nothing
would notice. So the environment variable YICES_TEST_REQUIRE, a comma-separated list of the names
above without "needs_" (gmp, ff_queries, ff_reduction, mcsat, macro_fix), says what the library of this run must
have, and test_api/capabilities_test.py fails if it has not.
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


class ProbeError(RuntimeError):
    """A probe could not run at all (the library was not found, the interpreter failed): not an answer about the library."""


# The probes print READY once the library is loaded and initialised. A probe that ends without it
# did not get to ask its question, which is an error; one that ends after it, by a crash, got its
# answer: the library cannot do it.

# Sets 12 in GF(7), and prints the value that the model holds.
_FF_REDUCTION_PROBE = '''
import yices_api as y
y.yices_init()
print('READY', flush=True)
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
print('READY', flush=True)
c = y.yices_type_constructor('probe_c', 1)
y.yices_delete_type_macro(c)
y.yices_clear_error()
y.yices_delete_type_macro(c)
print('FIXED' if y.yices_error_code() == y.INVALID_MACRO else 'OLD')
'''


def _probe(code):
    """Runs code in a new interpreter, in the directory of the bindings, and returns its output.

    Raises a ProbeError if the code never printed READY: the question was not asked.
    """
    root = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
    try:
        done = subprocess.run([sys.executable, '-c', code], cwd=root,
                              capture_output=True, text=True, timeout=60, check=False)
    except subprocess.TimeoutExpired as exc:
        raise ProbeError('the probe did not finish in 60 seconds') from exc
    if 'READY' not in done.stdout:
        raise ProbeError('the probe could not start (exit status {0}): {1}'.format(done.returncode, done.stderr.strip()[-600:]))
    return done.stdout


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


# the capabilities that YICES_TEST_REQUIRE can name
CAPABILITIES = {
    'gmp': lambda: bool(yapi.hasGMP()),
    'ff_queries': lambda: hasattr(yapi.libyices, 'yices_type_is_ff') and hasattr(yapi.libyices, 'yices_ff_type_order'),
    'ff_reduction': library_reduces_ff,
    'mcsat': lambda: bool(yapi.yices_has_mcsat()),
    'macro_fix': library_has_macro_fix,
}


def required_capabilities():
    """The names in the environment variable YICES_TEST_REQUIRE; a ValueError for a name that is not a capability."""
    names = [name.strip() for name in os.environ.get('YICES_TEST_REQUIRE', '').split(',') if name.strip()]
    unknown = [name for name in names if name not in CAPABILITIES]
    if unknown:
        raise ValueError('YICES_TEST_REQUIRE names {0}, which are not capabilities ({1})'.format(
            ', '.join(unknown), ', '.join(sorted(CAPABILITIES))))
    return names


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

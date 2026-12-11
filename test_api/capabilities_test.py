"""Tests of test_api/capabilities.py: the tests that need a capable libyices are skipped on a library that is not,
and these make sure that this does not go unnoticed (YICES_TEST_REQUIRE), and that the probes measure what they claim."""

import os
import unittest

from unittest import mock

import yices_api as yapi

from test_api import capabilities
from test_api.capabilities import ProbeError, CAPABILITIES, required_capabilities, _probe


class TestCapabilities(unittest.TestCase):

    def setUp(self):
        yapi.yices_init()

    def tearDown(self):
        yapi.yices_exit()

    def test_required_capabilities_are_present(self):
        """The libyices of this run has what the run says it has (YICES_TEST_REQUIRE): else tests were skipped for nothing."""
        for name in required_capabilities():
            with self.subTest(capability=name):
                self.assertTrue(CAPABILITIES[name](), 'YICES_TEST_REQUIRE says that this libyices has {0}, but it has not'.format(name))

    def test_the_names_that_can_be_required(self):
        with mock.patch.dict(os.environ, {'YICES_TEST_REQUIRE': ' gmp, macro_fix ,,'}):
            self.assertEqual(required_capabilities(), ['gmp', 'macro_fix'])
        with mock.patch.dict(os.environ, {'YICES_TEST_REQUIRE': ''}):
            self.assertEqual(required_capabilities(), [])
        with mock.patch.dict(os.environ, {'YICES_TEST_REQUIRE': 'gmp,macros'}):    # a typo must not mean "nothing is required"
            with self.assertRaises(ValueError):
                required_capabilities()

    def test_probes_load_the_same_build_of_libyices(self):
        """The probes run in another interpreter: it has to load the same build of libyices as this one.

        What identifies a build here is its version, architecture, mode, build date and whether it has MCSAT.
        Two builds that agree on all of these (two builds of the same day without MCSAT, say) cannot be told
        apart this way, and the name that is given to the loader is no better on Linux, where it is only
        the soname: the tests below, which compare what the library does with what a probe says, are the
        real check.
        """
        fields = ('yices_version', 'yices_build_arch', 'yices_build_mode', 'yices_build_date')
        here = ' '.join([str(getattr(yapi, field)) for field in fields] + [str(bool(yapi.yices_has_mcsat()))])
        probe = ("import yices_api as y\ny.yices_init()\nprint('READY')\n"
                 "print('BUILD', y.yices_version, y.yices_build_arch, y.yices_build_mode, y.yices_build_date, bool(y.yices_has_mcsat()))\n")
        self.assertIn('BUILD ' + here, _probe(probe))

    @capabilities.needs_gmp
    def test_ff_reduction_probe_agrees_with_this_process(self):
        """Puts 12 in GF(7) here, and compares with what the probe says."""
        x = yapi.yices_new_uninterpreted_term(yapi.yices_ff_type(yapi.yices_new_mpz(7)))
        mdl = yapi.yices_model_from_map(0, None, None)
        yapi.yices_model_set_ff_mpz(mdl, x, yapi.yices_new_mpz(12))
        val, mod = yapi.yices_new_mpz(), yapi.yices_new_mpz()
        yapi.yices_get_ff_value(mdl, x, val, mod)
        here = yapi.yices_get_mpz_int(val)
        self.assertIn(here, (5, 12))
        self.assertEqual(capabilities.library_reduces_ff(), here == 5)

    def test_macro_fix_probe_agrees_with_this_process(self):
        """With the fixes, deleting a macro twice is reported: this is safe to try here only when the probe says so."""
        if not capabilities.library_has_macro_fix():
            self.skipTest('the library has not got the type macro fixes')
        c = yapi.yices_type_constructor('capab_probe_c', 1)
        yapi.yices_delete_type_macro(c)
        yapi.yices_clear_error()
        yapi.yices_delete_type_macro(c)
        self.assertEqual(yapi.yices_error_code(), yapi.INVALID_MACRO)

    def test_a_probe_that_cannot_start_is_an_error(self):
        """A broken environment must not read as an old library."""
        for code in ('raise SystemExit(3)', 'import no_such_module_at_all'):
            with self.subTest(code=code):
                with self.assertRaises(ProbeError):
                    _probe(code)

    def test_a_probe_that_does_not_finish_is_an_error(self):
        timeout = capabilities.subprocess.TimeoutExpired('probe', 60)
        with mock.patch('test_api.capabilities.subprocess.run', side_effect=timeout):
            with self.assertRaises(ProbeError):
                _probe("print('READY')")

    def test_a_probe_that_crashes_after_it_started_is_an_answer(self):
        out = _probe("print('READY', flush=True)\nimport os\nos.abort()\n")
        self.assertIn('READY', out)
        self.assertNotIn('FIXED', out)

    def test_a_probe_error_is_not_cached_as_an_answer(self):
        """lru_cache does not keep an exception: a later call asks again."""
        capabilities.library_reduces_ff.cache_clear()
        with mock.patch('test_api.capabilities._probe', side_effect=ProbeError('no')):
            with self.assertRaises(ProbeError):
                capabilities.library_reduces_ff()
        with mock.patch('test_api.capabilities._probe', return_value='READY\nVALUE 5\n'):
            self.assertTrue(capabilities.library_reduces_ff())
        capabilities.library_reduces_ff.cache_clear()


if __name__ == '__main__':
    unittest.main()

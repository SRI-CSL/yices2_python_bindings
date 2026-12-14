import unittest

from unittest import mock

import yices_api as yapi

from yices import _mpz
from yices._mpz import mpz_int, temp_mpz
from yices.Model import Model
from yices.Terms import Terms
from yices.Types import Types
from yices.Yices import Yices
from yices.YicesException import YicesException

# pylint: disable=E0401
from .utils import needs_gmp


class TestMpz(unittest.TestCase):

    def setUp(self):
        Yices.init()

    def tearDown(self):
        Yices.exit()

    @needs_gmp
    def test_roundtrip(self):
        for v in (0, 1, -1, 7, 2**63, -2**63 - 1, 2**200):
            with temp_mpz(v) as z:
                self.assertEqual(mpz_int(z), v)

    @needs_gmp
    def test_cleared_once(self):
        with mock.patch.object(_mpz, '_clear', wraps=_mpz._clear) as clear:
            with temp_mpz(5):
                self.assertEqual(clear.call_count, 0)
            self.assertEqual(clear.call_count, 1)
            with self.assertRaises(RuntimeError):
                with temp_mpz(5):
                    raise RuntimeError('boom')
            self.assertEqual(clear.call_count, 2)

    @needs_gmp
    def test_bad_value_is_refused_and_does_not_leak(self):
        # None used to mean 0, and a value that fails to convert used to leak the mpz
        with mock.patch.object(yapi, 'yices_new_mpz', wraps=yapi.yices_new_mpz) as new, \
             mock.patch.object(_mpz, '_clear', wraps=_mpz._clear) as clear:
            for bad in (1.5, None, b'5'):
                with self.assertRaises(TypeError):
                    with temp_mpz(bad):
                        pass
            self.assertEqual(new.call_count, clear.call_count)

    @needs_gmp
    def test_strings_are_refused(self):
        # gmp would parse a str in base 0, where '013' is octal: Types.ff_type('013') would be the field of order 11
        for bad in ('013', '5', '0x1f'):
            with self.assertRaises(TypeError):
                with temp_mpz(bad):
                    pass
        with self.assertRaises(TypeError):
            Types.ff_type('013')

    @needs_gmp
    def test_every_mpz_is_cleared(self):
        """The wrappers create mpz objects and clear them: the two counts balance, on the paths that fail too."""
        with mock.patch.object(yapi, 'yices_new_mpz', wraps=yapi.yices_new_mpz) as new, \
             mock.patch.object(_mpz, '_clear', wraps=_mpz._clear) as clear:
            ff7 = Types.ff_type(7)
            if hasattr(yapi.libyices, 'yices_ff_type_order'):
                self.assertEqual(Types.ff_type_order(ff7), 7)
            x = Terms.new_uninterpreted_term(ff7)
            const = Terms.ff_const(10, 7)
            self.assertEqual(Terms.ff_const_value(const), 3)
            total = Terms.ff_add(Terms.ff_mul(Terms.ff_const(2, 7), x), x)
            Terms.ffsum_component(total, 0)
            mdl = Model()
            mdl.set_ff(x, 3)
            self.assertEqual(mdl.get_ff_value(x), (3, 7))
            self.assertEqual(mdl.get_value(x), 3)
            mdl.dispose()
            # and the paths that fail
            with self.assertRaises(YicesException):
                Types.ff_type(8)
            with self.assertRaises(YicesException):
                Terms.ff_const_value(x)
            with self.assertRaises(YicesException):
                Terms.ffsum_component(const, 5)
            with self.assertRaises(TypeError):
                Terms.ff_const(1.5, 7)
            mdl = Model()
            with self.assertRaises(YicesException):
                mdl.get_ff_value(Terms.integer(1))
            mdl.dispose()
            self.assertGreater(new.call_count, 0)
            self.assertEqual(new.call_count, clear.call_count)

    def test_no_gmp(self):
        with mock.patch.object(yapi, 'hasGMP', return_value=False):
            with self.assertRaises(YicesException):
                with temp_mpz(1):
                    pass

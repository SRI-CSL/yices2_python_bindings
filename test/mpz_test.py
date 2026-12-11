import unittest

from unittest import mock

import yices_api as yapi

from yices import _mpz
from yices._mpz import mpz_int, temp_mpz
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
    def test_bad_value_is_refused_and_cleared(self):
        # None used to mean 0, and a value that fails to convert used to leak the mpz
        with mock.patch.object(_mpz, '_clear', wraps=_mpz._clear) as clear:
            for bad in (1.5, None):
                with self.assertRaises(TypeError):
                    with temp_mpz(bad):
                        pass
            self.assertEqual(clear.call_count, 2)

    def test_no_gmp(self):
        with mock.patch.object(yapi, 'hasGMP', return_value=False):
            with self.assertRaises(YicesException):
                with temp_mpz(1):
                    pass

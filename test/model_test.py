import ctypes
import unittest

from fractions import Fraction
from unittest import mock

import yices_api as yapi

from yices import _mpz
from yices.Config import Config
from yices.Context import Context
from yices.Model import Model
from yices.Parameters import Parameters
from yices.Status import Status
from yices.Types import Types
from yices.Terms import Terms
from yices.Yices import Yices
from yices.YicesException import YicesException
from yices.Yvals import Yval

# pylint: disable=E0401
from .utils import define_const, assert_formula, needs_ff_reduction, needs_gmp

# pylint: disable=W0612

class TestModels(unittest.TestCase):

    # pylint: disable=W0601

    def setUp(self):
        # this is required for some strange reason.
        # seems like yices/__init__.py does not get evaluated
        Yices.init()
        self.cfg = Config()
        self.ctx = Context(self.cfg)
        self.param = Parameters()
        self.param.default_params_for_context(self.ctx)
        global bool_t, int_t, real_t
        bool_t = Types.bool_type()
        int_t = Types.int_type()
        real_t = Types.real_type()


    def tearDown(self):
        self.cfg.dispose()
        self.ctx.dispose()
        self.param.dispose()
        Yices.exit()

    def test_bool_models(self):
        b1 = define_const('b1', bool_t)
        b2 = define_const('b2', bool_t)
        b3 = define_const('b3', bool_t)
        b_fml1 = Terms.parse_term('(or b1 b2 b3)')
        self.ctx.assert_formula(b_fml1)
        self.assertEqual(self.ctx.check_context(self.param), Status.SAT)
        b_mdl1 = Model.from_context(self.ctx, 1)
        self.assertNotEqual(b_mdl1, None)
        bval1 = b_mdl1.get_bool_value(b1)
        bval2 = b_mdl1.get_bool_value(b2)
        bval3 = b_mdl1.get_bool_value(b3)
        self.assertEqual(bval1, False)
        self.assertEqual(bval2, False)
        self.assertEqual(bval3, True)
        b_fmla2 = Terms.parse_term('(not b3)')
        self.ctx.assert_formula(b_fmla2)
        self.assertEqual(self.ctx.check_context(self.param), Status.SAT)
        b_mdl1 = Model.from_context(self.ctx, 1)
        self.assertNotEqual(b_mdl1, None)
        bval1 = b_mdl1.get_bool_value(b1)
        bval2 = b_mdl1.get_bool_value(b2)
        bval3 = b_mdl1.get_bool_value(b3)
        val1 = b_mdl1.get_value(b1)
        val2 = b_mdl1.get_value(b2)
        val3 = b_mdl1.get_value(b3)
        self.assertEqual(bval1, False)
        self.assertEqual(bval2, True)
        self.assertEqual(bval3, False)
        self.assertEqual(bval1, val1)
        self.assertEqual(bval2, val2)
        self.assertEqual(bval3, val3)

    def test_int_models(self):
        ''' int32, int64 '''
        i1 = define_const('i1', int_t)
        i2 = define_const('i2', int_t)
        assert_formula('(> i1 3)', self.ctx)
        assert_formula('(< i2 i1)', self.ctx)
        self.assertEqual(self.ctx.check_context(self.param), Status.SAT)
        mdl = Model.from_context(self.ctx, 1)
        i32v1 = mdl.get_integer_value(i1)
        i32v2 = mdl.get_integer_value(i2)
        self.assertEqual(i32v1, 4)
        self.assertEqual(i32v2, 3)
        mdl.print_to_fd(1)
        mdl.print_to_fd(1, 80, 100, 0)
        mdlstr = mdl.to_string(80, 100, 0)
        self.assertEqual(mdlstr, '(= i1 4)\n(= i2 3)')

    def test_rat_models(self):
        ''' rational32, rational64, double '''
        r1 = define_const('r1', real_t)
        r2 = define_const('r2', real_t)
        assert_formula('(> r1 3)', self.ctx)
        assert_formula('(< r1 4)', self.ctx)
        assert_formula('(< (- r1 r2) 0)', self.ctx)
        self.assertEqual(self.ctx.check_context(self.param), Status.SAT)
        mdl = Model.from_context(self.ctx, 1)
        v1 = mdl.get_fraction_value(r1)
        v2 = mdl.get_fraction_value(r2)
        # r1 = 7/2, r2 = 4/1
        self.assertEqual(v1.numerator, 7)
        self.assertEqual(v1.denominator, 2)
        self.assertEqual(v2.numerator, 4)
        self.assertEqual(v2.denominator, 1)
        rdoub1 = mdl.get_float_value(r1)
        rdoub2 = mdl.get_float_value(r2)
        self.assertEqual(rdoub1, 3.5)
        self.assertEqual(rdoub2, 4.0)
        val1 = mdl.get_value(r1)
        val2 = mdl.get_value(r2)
        self.assertEqual(val1, 3.5)
        self.assertEqual(val2, 4.0)


    def test_bv_models(self):
        bv_t = Types.bv_type(3)
        bv1 = define_const('bv1', bv_t)
        bv2 = define_const('bv2', bv_t)
        bv3 = define_const('bv3', bv_t)
        fmla1 = Terms.parse_term('(= bv1 (bv-add bv2 bv3))')
        fmla2 = Terms.parse_term('(bv-gt bv2 0b000)')
        fmla3 = Terms.parse_term('(bv-gt bv3 0b000)')
        self.ctx.assert_formula(fmla1)
        self.ctx.assert_formulas([fmla1, fmla2, fmla3])
        self.assertEqual(self.ctx.check_context(self.param), Status.SAT)
        mdl1 = Model.from_context(self.ctx, 1)
        val1 = mdl1.get_value(bv1)
        self.assertEqual(val1[0], 0)
        self.assertEqual(val1[1], 0)
        self.assertEqual(val1[2], 0)
        val2 = mdl1.get_value(bv2)
        self.assertEqual(val2[0], 0)
        self.assertEqual(val2[1], 0)
        self.assertEqual(val2[2], 1)
        val3 = mdl1.get_value(bv3)
        self.assertEqual(val3[0], 0)
        self.assertEqual(val3[1], 0)
        self.assertEqual(val3[2], 1)
        mdl1.dispose()


    def test_tuple_models(self):
        tup_t = Types.new_tuple_type([bool_t, real_t, int_t])
        t1 = define_const('t1', tup_t)
        assert_formula('(ite (select t1 1) (< (select t1 2) (select t1 3)) (> (select t1 2) (select t1 3)))', self.ctx)
        self.assertEqual(self.ctx.check_context(self.param), Status.SAT)
        mdl = Model.from_context(self.ctx, 1)
        mdlstr = mdl.to_string(80, 100, 0)
        self.assertEqual(mdlstr, '(= t1 (mk-tuple false 1 0))')
        val = mdl.get_value(t1)
        self.assertEqual(val[0], False)
        self.assertEqual(val[1], 1)
        self.assertEqual(val[2], 0)


    def test_model_from_map(self):
        bv_t = Types.bv_type(8)
        i1 = define_const('i1', int_t)
        r1 = define_const('r1', real_t)
        bv1 = define_const('bv1', bv_t)
        iconst1 = Terms.integer(42)
        rconst1 = Terms.rational(13, 131)
        bvconst1 = Terms.bvconst_integer(8, 134)
        mapping = { i1: iconst1, r1: rconst1, bv1: bvconst1  }
        mdl = Model.from_map(mapping)
        mdlstr = mdl.to_string(80, 100, 0)
        self.assertEqual(mdlstr, '(= i1 42)\n(= r1 13/131)\n(= bv1 0b10000110)')
        mdl.dispose()


    def test_implicant(self):
        i1 = define_const('i1', int_t)
        assert_formula('(and (> i1 2) (< i1 8) (/= i1 4))', self.ctx)
        self.assertEqual(self.ctx.check_context(self.param), Status.SAT)
        mdl = Model.from_context(self.ctx, 1)
        mdlstr = mdl.to_string(80, 100, 0)
        self.assertEqual(mdlstr, '(= i1 7)')
        fml = Terms.parse_term('(>= i1 3)')
        tarray = mdl.implicant_for_formula(fml)
        self.assertEqual(len(tarray), 1)
        implstr = Terms.to_string(tarray[0], 200, 10, 0)
        self.assertEqual(implstr, '(>= (+ -3 i1) 0)')
        fml2 = Terms.parse_term('(<= i1 9)')
        tarray2 = mdl.implicant_for_formulas([fml, fml2])
        self.assertEqual(len(tarray2), 2)
        implstr2 = Terms.to_string(tarray2[0], 200, 10, 0)
        self.assertEqual(implstr2, '(>= (+ -3 i1) 0)')
        implstr3 = Terms.to_string(tarray2[1], 200, 10, 0)
        self.assertEqual(implstr3, '(>= (+ 9 (* -1 i1)) 0)')



    def test_scalar_models(self):
        scalar_t = Types.new_scalar_type(10)
        sc1 = define_const('sc1', scalar_t)
        sc2 = define_const('sc2', scalar_t)
        sc3 = define_const('sc3', scalar_t)
        assert_formula('(/= sc1 sc2)', self.ctx)
        assert_formula('(/= sc1 sc3)', self.ctx)
        self.assertEqual(self.ctx.check_context(self.param), Status.SAT)
        mdl = Model.from_context(self.ctx, 1)
        val1 = mdl.get_scalar_value(sc1)
        val2 = mdl.get_scalar_value(sc2)
        val3 = mdl.get_scalar_value(sc3)
        self.assertEqual(val1, 9)
        self.assertEqual(val2, 8)
        self.assertEqual(val3, 8)
        self.assertEqual(Terms.is_scalar(sc1), True)
        sc1val = mdl.get_value_as_term(sc1)
        self.assertEqual(Terms.is_scalar(sc1val), True)
        self.assertEqual(mdl.get_value(sc1), sc1val)



    def test_function_models(self):
        funtype = Types.new_function_type([int_t, bool_t, real_t], real_t)
        ftystr = Types.to_string(funtype, 100, 80, 0)
        Types.print_to_fd(1, funtype, 100, 80, 0)
        self.assertEqual(ftystr, '(-> int bool real real)')
        fun1 = define_const('fun1', funtype)
        b1 = define_const('b1', bool_t)
        i1 = define_const('i1', int_t)
        r1 = define_const('r1', real_t)
        assert_formula('(> (fun1 i1 b1 r1) (fun1 (+ i1 1) (not b1) (- r1 i1)))', self.ctx)
        self.assertEqual(self.ctx.check_context(self.param), Status.SAT)
        mdl = Model.from_context(self.ctx, 1)
        mdlstr = mdl.to_string(80, 100, 0)
        self.assertEqual(mdlstr, '(= b1 false)\n(= i1 1463)\n(= r1 -579)\n(function fun1\n (type (-> int bool real real))\n (= (fun1 1463 false -579) 1)\n (= (fun1 1464 true -2042) 0)\n (default 2))')
        fun1val = mdl.get_value(fun1)
        self.assertEqual(fun1val((1463, False, -579)), 1)
        self.assertEqual(fun1val((1464, True, -2042)), 0)
        self.assertEqual(fun1val((1462, True, -2041)), 2)

    # pylint: disable=C0103
    def test_model_support(self):
        x = define_const('x', real_t)
        y = define_const('y', real_t)
        z = define_const('z', real_t)
        formula = Terms.parse_term('(> x 0)')
        t0 = Terms.parse_term('(ite (> x 0) (+ x z) y)')
        t1 = Terms.parse_term('(+ (* x z) y)')
        self.ctx.assert_formula(formula)
        self.assertEqual(self.ctx.check_context(), Status.SAT)
        mdl = Model.from_context(self.ctx, 1)
        support = mdl.support_for_term(t0)
        self.assertEqual(len(support), 2)
        self.assertEqual(support[0], x)
        self.assertEqual(support[1], z)
        support = mdl.support_for_terms([t0, t1])
        self.assertEqual(len(support), 3)
        self.assertEqual(support[0], x)
        self.assertEqual(support[1], y)
        self.assertEqual(support[2], z)

    def test_2_6_4(self):
        mdl = Model()
        # bool set and then get
        bt = define_const('bt', bool_t)
        mdl.set_bool(bt, True)
        val = mdl.get_bool_value(bt)
        self.assertEqual(val, True)
        # integer set and then get
        it = define_const('it', int_t)
        mdl.set_integer(it, 123456789)
        val = mdl.get_integer_value(it)
        self.assertEqual(val, 123456789)
        # fraction set and get
        rt = define_const('rt', real_t)
        frac = Fraction(1000, 3000)
        mdl.set_fraction(rt, frac)
        val = mdl.get_fraction_value(rt)
        self.assertEqual(val, frac)

        mdl.dispose()

    @needs_gmp
    def test_finite_field_values(self):
        """Model.get_value must handle finite-field values (YVAL_FINITEFIELD), up to arbitrary precision."""
        import yices_api as yapi   # pylint: disable=C0415

        # 2^127 - 1 is prime: a value larger than 64 bits exercises the mpz -> int conversion
        order = 2**127 - 1
        ff_t = yapi.yices_ff_type(yapi.yices_new_mpz(str(order)))
        self.assertGreaterEqual(ff_t, 0)
        small = define_const('ff_small', ff_t)
        big = define_const('ff_big', ff_t)

        mdl = Model()
        big_val = 2**100 + 12345
        self.assertEqual(yapi.yices_model_set_ff_mpz(mdl.model, small, yapi.yices_new_mpz(7)), 0)
        self.assertEqual(yapi.yices_model_set_ff_mpz(mdl.model, big, yapi.yices_new_mpz(str(big_val))), 0)
        self.assertEqual(mdl.get_value(small), 7)
        self.assertEqual(mdl.get_value(big), big_val)

        # without GMP this must be an exception: the library used to be called with NULL mpz values (crash)
        import unittest.mock   # pylint: disable=C0415
        with unittest.mock.patch.object(yapi, 'hasGMP', return_value=False):
            with self.assertRaises(YicesException):
                mdl.get_value(small)
        mdl.dispose()

    @needs_gmp
    @needs_ff_reduction
    def test_finite_field_values_are_reduced(self):
        """A value that is not below the order is reduced modulo it; libyices 2.8.0 keeps it as it is."""
        import yices_api as yapi   # pylint: disable=C0415
        order = 2**127 - 1
        ff_t = yapi.yices_ff_type(yapi.yices_new_mpz(str(order)))
        wrapped = define_const('ff_wrapped', ff_t)
        mdl = Model()
        self.assertEqual(yapi.yices_model_set_ff_mpz(mdl.model, wrapped, yapi.yices_new_mpz(str(order + 5))), 0)
        self.assertEqual(mdl.get_value(wrapped), 5)
        mdl.dispose()

    @needs_gmp
    @needs_ff_reduction
    def test_set_ff_reduces_modulo_the_order(self):
        x = define_const('ffr', Types.ff_type(7))
        mdl = Model()
        mdl.set_ff(x, 7 + 5)
        self.assertEqual(mdl.get_ff_value(x), (5, 7))
        mdl.dispose()

    @needs_gmp
    def test_finite_field_builders(self):
        ff_t = Types.ff_type(7)
        x = define_const('ffx', ff_t)
        y = define_const('ffy', ff_t)
        z = define_const('ffz', ff_t)
        i = define_const('ffi', int_t)
        mdl = Model()
        mdl.set_ff(x, 3)
        self.assertEqual(mdl.get_value(x), 3)
        self.assertEqual(mdl.get_ff_value(x), (3, 7))
        mdl.set_ff(y, 5)
        self.assertEqual(mdl.get_ff_value(y), (5, 7))
        with self.assertRaises(YicesException):
            mdl.set_ff(i, 3)
        with mock.patch.object(yapi, 'hasGMP', return_value=False):
            with self.assertRaises(YicesException):
                mdl.set_ff(z, 1)
            with self.assertRaises(YicesException):
                mdl.get_ff_value(x)
        mdl.dispose()

    def test_simple_setters(self):
        mdl = Model()
        i = define_const('si', int_t)
        mdl.set_term(i, Terms.integer(5))
        self.assertEqual(mdl.get_integer_value(i), 5)
        r1 = define_const('sr1', real_t)
        mdl.set_double(r1, 0.5)
        self.assertEqual(mdl.get_float_value(r1), 0.5)
        r2 = define_const('sr2', real_t)
        mdl.set_float(r2, 0.25)
        self.assertEqual(mdl.get_float_value(r2), 0.25)
        s = define_const('ss', Types.new_scalar_type(3))
        mdl.set_scalar(s, 2)
        self.assertEqual(mdl.get_scalar_value(s), 2)
        j = define_const('sj', int_t)
        with self.assertRaises(YicesException):
            mdl.set_term(j, i)                    # i is not a constant
        mdl.dispose()

    def test_tuple_builders(self):
        mdl = Model()
        a = define_const('ta', int_t)
        b = define_const('tb', bool_t)
        mdl.set_integer(a, 3)
        mdl.set_bool(b, True)
        ya, yb = mdl.get_yval(a), mdl.get_yval(b)
        tup = mdl.make_tuple([ya, yb])
        self.assertEqual(mdl.get_value_from_yval(tup), (3, True))
        tup_t = Types.new_tuple_type([int_t, bool_t])
        t = define_const('tt', tup_t)
        mdl.set_tuple(t, [ya, yb])
        self.assertEqual(mdl.get_value(t), (3, True))
        u = define_const('tu', tup_t)
        mdl.set_yval(u, tup)
        self.assertEqual(mdl.get_value(u), (3, True))
        with self.assertRaises(YicesException):
            mdl.make_tuple([])
        with self.assertRaises(YicesException):
            mdl.set_tuple(define_const('tv', tup_t), [])
        mdl.dispose()

    def test_function_builders(self):
        mdl = Model()
        fun_t = Types.new_function_type([int_t], int_t)
        mapping = mdl.make_mapping([mdl.get_yval(Terms.integer(3))], mdl.get_yval(Terms.integer(10)))
        default = mdl.get_yval(Terms.integer(0))
        g = define_const('fg', fun_t)
        mdl.set_function(g, [mapping], default)
        h = define_const('fh', fun_t)
        mdl.set_yval(h, mdl.make_function(fun_t, [mapping], default))
        for fun in (g, h):
            self.assertEqual(mdl.get_value(Terms.application(fun, [Terms.integer(3)])), 10)
            self.assertEqual(mdl.get_value(Terms.application(fun, [Terms.integer(4)])), 0)
        with self.assertRaises(YicesException):
            mdl.make_function(int_t, [mapping], default)
        with self.assertRaises(YicesException):
            mdl.make_mapping([], default)         # no function type has arity 0
        # a function given only by its default value is fine
        k = define_const('fk', fun_t)
        mdl.set_yval(k, mdl.make_function(fun_t, [], default))
        self.assertEqual(mdl.get_value(Terms.application(k, [Terms.integer(7)])), 0)
        mdl.dispose()

    def test_clone_and_project(self):
        x = define_const('cx', int_t)
        y = define_const('cy', int_t)
        w = define_const('cw', int_t)
        base = Model.population()
        mdl = Model()
        mdl.set_integer(x, 3)
        mdl.set_integer(y, 4)
        clone = mdl.clone()
        self.assertEqual(Model.population(), base + 2)
        self.assertEqual(clone.get_integer_value(x), 3)
        clone.set_integer(w, 9)                   # the clone is independent of its source
        self.assertIn(w, clone.collect_defined_terms())
        self.assertNotIn(w, mdl.collect_defined_terms())
        proj = mdl.project([x])
        self.assertEqual(Model.population(), base + 3)
        self.assertEqual(proj.get_integer_value(x), 3)
        self.assertNotIn(y, proj.collect_defined_terms())
        with self.assertRaises(YicesException):
            mdl.project([Terms.integer(1)])       # not an uninterpreted term
        self.assertEqual(Model.population(), base + 3)   # a failed call creates no model
        for model in (proj, clone, mdl):
            model.dispose()
        self.assertEqual(Model.population(), base)

    def test_export_value(self):
        a = define_const('ea', int_t)
        b = define_const('eb', bool_t)
        src = Model()
        src.set_integer(a, 3)
        src.set_bool(b, True)
        tup = src.make_tuple([src.get_yval(a), src.get_yval(b)])
        dst = Model()
        exported = src.export_value(dst, tup)
        self.assertEqual(dst.get_value_from_yval(exported), (3, True))
        src.dispose()
        dst.dispose()

    def test_zero_division_functions(self):
        # The setters must be used before any evaluation in the model, which makes the default
        # (constant-zero) interpretations explicit: so the descriptors come from set variables.
        five, zero = Terms.integer(5), Terms.integer(0)
        real_fun_t = Types.new_function_type([real_t], real_t)
        int_fun_t = Types.new_function_type([int_t], int_t)
        for name, fun_t, var_t, division, value in (
                ('rdiv', real_fun_t, real_t, Terms.division(five, zero), 42),
                ('idiv', int_fun_t, int_t, Terms.idiv(five, zero), 7),
                ('mod', int_fun_t, int_t, Terms.imod(five, zero), 9)):
            mdl = Model()
            x = define_const('z' + name, var_t)
            mdl.set_integer(x, value)
            fun = mdl.make_function(fun_t, [], mdl.get_yval(x))       # (op a 0) = value for every a
            getattr(mdl, 'set_zero_' + name + '_function')(fun)
            for getter in ('get_zero_rdiv_function', 'get_zero_idiv_function', 'get_zero_mod_function'):
                self.assertEqual(getattr(mdl, getter)().node_tag, Yval.FUNCTION)
            self.assertTrue(mdl.formula_true_in_model(Terms.arith_eq_atom(division, Terms.integer(value))))
            with self.assertRaises(YicesException):                  # the interpretation is now explicit
                getattr(mdl, 'set_zero_' + name + '_function')(fun)
            mdl.dispose()
        mdl = Model()
        a = define_const('zbad', int_t)
        mdl.set_integer(a, 1)
        with self.assertRaises(YicesException):                      # not a function value
            mdl.set_zero_idiv_function(mdl.get_yval(a))
        mdl.dispose()

    def test_implicant_cubes(self):
        x = define_const('qx', real_t)
        mdl = Model()
        mdl.set_integer(x, 3)
        atom = Terms.arith_gt_atom(x, Terms.integer(1))
        cubes = mdl.implicant_cubes_for_formula(atom, 2)
        self.assertTrue(cubes)
        for cube in cubes:
            self.assertTrue(cube)
            for literal in cube:
                self.assertTrue(mdl.formula_true_in_model(literal))
        self.assertEqual(mdl.implicant_cubes_for_formula(atom, 1), [mdl.implicant_for_formula(atom)])
        self.assertTrue(mdl.implicant_cubes_for_formulas([atom], 0))
        # a disjunction with two true disjuncts has two cubes (separated by NULL_TERM in the C vector),
        # unless max_cubes caps it
        y = define_const('qy', real_t)
        mdl.set_integer(y, 3)
        either = Terms.yor([atom, Terms.arith_gt_atom(y, Terms.integer(2))])
        for max_cubes, count in ((0, 2), (2, 2), (5, 2), (1, 1)):
            cubes = mdl.implicant_cubes_for_formula(either, max_cubes)
            self.assertEqual(len(cubes), count, max_cubes)
            for cube in cubes:
                self.assertTrue(cube)
                for literal in cube:
                    self.assertTrue(mdl.formula_true_in_model(literal))
        self.assertEqual(len(mdl.implicant_cubes_for_formulas([either], 0)), 2)
        with self.assertRaises(YicesException):
            mdl.implicant_cubes_for_formula(Terms.arith_lt_atom(x, Terms.integer(1)), 1)   # false in the model
        mdl.dispose()

    def test_generalize_with_budget(self):
        x = define_const('gx', real_t)
        y = define_const('gy', real_t)
        mdl = Model()
        mdl.set_integer(x, 3)
        mdl.set_integer(y, 1)
        # exists y. 0 < y < x  is  x > 0: eliminating y has to leave a constraint on x
        lower = Terms.arith_gt_atom(y, Terms.zero())
        upper = Terms.arith_lt_atom(y, x)
        formula = Terms.yand([lower, upper])
        for mode in (Model.GEN_DEFAULT, Model.GEN_BY_SUBST, Model.GEN_BY_PROJ, Model.GEN_BY_PROJ_WIDE):
            single = mdl.generalize_model_with_budget(formula, [y], mode, 4)
            array = mdl.generalize_model_array_with_budget([lower, upper], [y], mode, 4)
            self.assertTrue(single, mode)
            self.assertTrue(array, mode)
            for literal in single + array:
                self.assertTrue(mdl.formula_true_in_model(literal))
        # the budget is ignored outside GEN_BY_PROJ_WIDE
        self.assertEqual(mdl.generalize_model_with_budget(formula, [y], Model.GEN_BY_SUBST, 4),
                         mdl.generalize_model(formula, [y], Model.GEN_BY_SUBST))
        self.assertEqual(mdl.generalize_model_array_with_budget([lower, upper], [y], Model.GEN_BY_SUBST, 4),
                         mdl.generalize_model_array([lower, upper], [y], Model.GEN_BY_SUBST))
        mdl.dispose()

    def test_integer_arguments_are_range_checked(self):
        # ctypes wraps out-of-range ints around to fit the C type: a negative cap or budget
        # would become about 4 billion, and 2**32 + 1 a scalar index of 1
        x = define_const('rx', real_t)
        s = define_const('rs', Types.new_scalar_type(3))
        mdl = Model()
        mdl.set_integer(x, 3)
        atom = Terms.arith_gt_atom(x, Terms.integer(1))
        for bad in (-1, 2**32):
            with self.assertRaises(YicesException):
                mdl.implicant_cubes_for_formula(atom, bad)
            with self.assertRaises(YicesException):
                mdl.implicant_cubes_for_formulas([atom], bad)
            with self.assertRaises(YicesException):
                mdl.generalize_model_with_budget(atom, [x], Model.GEN_BY_PROJ_WIDE, bad)
            with self.assertRaises(YicesException):
                mdl.generalize_model_array_with_budget([atom], [x], Model.GEN_BY_PROJ_WIDE, bad)
        # the mode is an unsigned C int: -1 would become 2**32 - 1
        for bad in (-1, 2**32):
            with self.assertRaises(YicesException):
                mdl.generalize_model_with_budget(atom, [x], bad, 4)
            with self.assertRaises(YicesException):
                mdl.generalize_model_array_with_budget([atom], [x], bad, 4)
        for bad in (2**31, 2**32 + 1, -2**31 - 1):
            with self.assertRaises(YicesException):
                mdl.set_scalar(s, bad)
        mdl.set_scalar(s, 1)
        self.assertEqual(mdl.get_scalar_value(s), 1)
        mdl.dispose()

    def test_budget_changes_the_wide_projection(self):
        x = define_const('bx', real_t)
        y = define_const('by', real_t)
        mdl = Model()
        mdl.set_integer(x, 10)
        mdl.set_integer(y, 1)
        # exists y. one of three ranges of y, each of which projects to a different cube over x
        ranges = [Terms.yand([Terms.arith_gt_atom(y, Terms.integer(-k)),
                              Terms.arith_lt_atom(y, Terms.add(x, Terms.integer(j)))])
                  for j, k in ((0, 0), (1, 5), (2, 9))]
        formula = Terms.yor(ranges)
        wide = Model.GEN_BY_PROJ_WIDE
        one = mdl.generalize_model_with_budget(formula, [y], wide, 1)
        three = mdl.generalize_model_with_budget(formula, [y], wide, 3)
        unbounded = mdl.generalize_model_with_budget(formula, [y], wide, 0)
        self.assertNotEqual(one, three)           # a budget of one cube gives a narrower result
        self.assertEqual(three, unbounded)        # three cubes are all there is
        self.assertEqual(mdl.generalize_model_array_with_budget([formula], [y], wide, 1), one)
        for literal in one + three:
            self.assertTrue(mdl.formula_true_in_model(literal))
        mdl.dispose()

    @needs_gmp
    def test_ids_do_not_wrap_around(self):
        """ctypes would wrap 2**32 + id around to id, and the method would act on the term or type id."""
        x = define_const('wx', real_t)
        fun_t = Types.new_function_type([int_t], int_t)
        # the terms that are set by a call that would work, if the id was not refused
        ux = define_const('wux', real_t)
        uff = define_const('wuff', Types.ff_type(7))
        usc = define_const('wusc', Types.new_scalar_type(3))
        utup = define_const('wutup', Types.new_tuple_type([int_t]))
        uf = define_const('wuf', fun_t)
        mdl = Model()
        mdl.set_integer(x, 3)
        atom = Terms.arith_gt_atom(x, Terms.integer(1))
        yv = mdl.get_yval(x)
        yv_int = mdl.get_yval(define_const('wint', int_t, '(+ 1 1)'))
        wide = Model.GEN_BY_PROJ_WIDE

        def w(ident):
            return ident + 2**32
        calls = [lambda: mdl.set_ff(w(uff), 1),
                 lambda: mdl.set_term(w(ux), Terms.integer(1)), lambda: mdl.set_term(ux, w(Terms.integer(1))),
                 lambda: mdl.set_double(w(ux), 1.5), lambda: mdl.set_float(w(ux), 1.5),
                 lambda: mdl.set_scalar(w(usc), 0),
                 lambda: mdl.get_yval(w(x)), lambda: mdl.set_yval(w(ux), yv),
                 lambda: mdl.set_tuple(w(utup), [yv_int]), lambda: mdl.set_function(w(uf), [], yv_int),
                 lambda: mdl.make_function(w(fun_t), [], yv_int),
                 lambda: mdl.get_ff_value(w(uff)),
                 lambda: mdl.project([w(x)]),
                 lambda: mdl.implicant_cubes_for_formula(w(atom), 1),
                 lambda: mdl.implicant_cubes_for_formulas([w(atom)], 1),
                 lambda: mdl.generalize_model_with_budget(w(atom), [x], wide, 1),
                 lambda: mdl.generalize_model_with_budget(atom, [w(x)], wide, 1),
                 lambda: mdl.generalize_model_with_budget(atom, [x], w(wide), 1),
                 lambda: mdl.generalize_model_array_with_budget([w(atom)], [x], wide, 1),
                 lambda: mdl.generalize_model_array_with_budget([atom], [w(x)], wide, 1),
                 lambda: mdl.generalize_model_array_with_budget([atom], [x], w(wide), 1)]
        for i, call in enumerate(calls):
            with self.assertRaises(YicesException, msg='call {0}'.format(i)):
                call()
        # a value of the wrong Python type is a TypeError, whatever the method
        for call in (lambda: mdl.set_scalar(usc, 1.0), lambda: mdl.get_yval(1.5), lambda: mdl.project(['x']),
                     lambda: mdl.generalize_model_with_budget(atom, [x], 1.5, 1)):
            with self.assertRaises(TypeError):
                call()
        mdl.dispose()

    def test_implicant_cubes_need_a_cap(self):
        """The default used to be no cap at all, and 16 clauses (a or b) made it run for minutes."""
        x = define_const('ncx', real_t)
        mdl = Model()
        mdl.set_integer(x, 3)
        atom = Terms.arith_gt_atom(x, Terms.integer(1))
        with self.assertRaises(TypeError):
            mdl.implicant_cubes_for_formula(atom)
        with self.assertRaises(TypeError):
            mdl.implicant_cubes_for_formulas([atom])
        mdl.dispose()

    def test_empty_tuples_are_refused(self):
        tup = define_const('etup', Types.new_tuple_type([int_t]))
        mdl = Model()
        with self.assertRaises(YicesException):
            mdl.set_tuple(tup, [])
        with self.assertRaises(YicesException):
            mdl.make_tuple([])
        mdl.dispose()

    def test_set_float_rounds_to_single_precision(self):
        x = define_const('sfx', real_t)
        y = define_const('sfy', real_t)
        mdl = Model()
        mdl.set_float(x, 0.1)
        mdl.set_double(y, 0.1)
        single = Fraction(ctypes.c_float(0.1).value)
        self.assertNotEqual(single, Fraction(0.1))
        self.assertEqual(mdl.get_value(x), single)
        self.assertEqual(mdl.get_value(y), Fraction(0.1))
        mdl.dispose()

    def test_zero_division_getters_return_their_own_function(self):
        """Each getter returns the function that its setter was given: the values of x / 0, x div 0, x mod 0."""
        real_fun_t = Types.new_function_type([real_t], real_t)
        int_fun_t = Types.new_function_type([int_t], int_t)
        mdl = Model()
        for name, fun_t, var_t, value in (('rdiv', real_fun_t, real_t, 42), ('idiv', int_fun_t, int_t, 7),
                                          ('mod', int_fun_t, int_t, 9)):
            x = define_const('zg' + name, var_t)
            mdl.set_integer(x, value)
            getattr(mdl, 'set_zero_' + name + '_function')(mdl.make_function(fun_t, [], mdl.get_yval(x)))
        for name, value in (('rdiv', 42), ('idiv', 7), ('mod', 9)):
            fun = mdl.get_value_from_function_yval(getattr(mdl, 'get_zero_' + name + '_function')())
            self.assertEqual(fun(5), value, name)
        mdl.dispose()

    def test_export_value_gives_the_value_in_the_destination(self):
        """The descriptor that export_value returns is a descriptor of the destination model."""
        a = define_const('xva', int_t)
        b = define_const('xvb', int_t)
        c = define_const('xvc', int_t)
        src = Model()
        src.set_integer(a, 5)
        dst = Model()
        dst.set_integer(b, 100)          # the nodes of dst are not the nodes of src
        dst.set_integer(c, 200)
        exported = src.export_value(dst, src.get_yval(a))
        self.assertEqual(dst.get_value_from_yval(exported), 5)
        src.dispose()
        dst.dispose()

    @needs_gmp
    def test_finite_field_atoms_are_evaluated(self):
        """The atoms say what they mean: equality, disequality, and the same with zero."""
        ff_t = Types.ff_type(7)
        x, y, z, w = (define_const(name, ff_t) for name in ('fax', 'fay', 'faz', 'faw'))
        mdl = Model()
        for term, val in ((x, 3), (y, 3), (z, 4), (w, 0)):
            mdl.set_ff(term, val)
        self.assertTrue(mdl.formula_true_in_model(Terms.ff_eq_atom(x, y)))
        self.assertFalse(mdl.formula_true_in_model(Terms.ff_eq_atom(x, z)))
        self.assertFalse(mdl.formula_true_in_model(Terms.ff_neq_atom(x, y)))
        self.assertTrue(mdl.formula_true_in_model(Terms.ff_neq_atom(x, z)))
        self.assertTrue(mdl.formula_true_in_model(Terms.ff_eq0_atom(w)))
        self.assertFalse(mdl.formula_true_in_model(Terms.ff_eq0_atom(x)))
        self.assertFalse(mdl.formula_true_in_model(Terms.ff_neq0_atom(w)))
        self.assertTrue(mdl.formula_true_in_model(Terms.ff_neq0_atom(x)))
        mdl.dispose()

    def test_non_finite_floats_are_refused(self):
        # the library divides by zero, and the process dies, on inf and nan
        r = define_const('nf', real_t)
        mdl = Model()
        for bad in (float('inf'), float('-inf'), float('nan'), 10**400):
            with self.assertRaises(YicesException):
                mdl.set_double(r, bad)
            with self.assertRaises(YicesException):
                mdl.set_float(r, bad)
        with self.assertRaises(YicesException):
            mdl.set_float(r, 1e39)                # finite as a double, infinite as a float
        mdl.set_double(r, 1e39)                   # a finite double is fine
        mdl.dispose()

    def test_node_descriptors_are_checked(self):
        # the library is given a NULL pointer for None, and the process dies
        i = define_const('ni', int_t)
        fun_t = Types.new_function_type([int_t], int_t)
        g = define_const('ng', fun_t)
        mdl = Model()
        dst = Model()
        yv = mdl.get_yval(Terms.integer(3))
        for call in (lambda: mdl.set_yval(i, None),
                     lambda: mdl.set_yval(i, 5),
                     lambda: mdl.make_tuple([None]),
                     lambda: mdl.make_mapping([yv], None),
                     lambda: mdl.make_mapping([None], yv),
                     lambda: mdl.make_function(fun_t, [], None),
                     lambda: mdl.make_function(fun_t, [None], yv),
                     lambda: mdl.set_function(g, [], None),
                     lambda: mdl.set_tuple(i, [None]),
                     lambda: mdl.export_value(dst, None),
                     lambda: mdl.set_zero_rdiv_function(None),
                     lambda: mdl.set_zero_idiv_function(None),
                     lambda: mdl.set_zero_mod_function(None)):
            with self.assertRaises(YicesException):
                call()
        dst.dispose()

    @needs_gmp
    def test_finite_field_value_releases_gmp_objects(self):
        """Model.get_value must clear the two mpz objects of a finite-field value, also when the C call fails."""
        # Model.get_value_from_ff_yval clears its mpz objects with yices._mpz._clear (through temp_mpz)
        ff_t = yapi.yices_ff_type(yapi.yices_new_mpz(str(2**127 - 1)))
        const = define_const('ff_leak', ff_t)
        mdl = Model()
        self.assertEqual(yapi.yices_model_set_ff_mpz(mdl.model, const, yapi.yices_new_mpz(7)), 0)

        with mock.patch.object(_mpz, '_clear', wraps=_mpz._clear) as clear:
            self.assertEqual(mdl.get_value(const), 7)
            self.assertEqual(clear.call_count, 2)
            clear.reset_mock()
            with mock.patch.object(yapi, 'yices_val_get_ff', return_value=-1):
                with self.assertRaises(YicesException):
                    mdl.get_value(const)
            self.assertEqual(clear.call_count, 2)
        mdl.dispose()

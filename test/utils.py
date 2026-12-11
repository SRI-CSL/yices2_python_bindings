import functools
import os
import subprocess
import sys
import unittest

import yices_api as yapi

from yices.Types import Types
from yices.Terms import Terms
from yices.YicesException import YicesException


# The finite-field tests skip, instead of failing, where the library cannot support them.
needs_gmp = unittest.skipUnless(yapi.hasGMP(), 'needs the GMP library')
needs_ff_queries = unittest.skipUnless(
    hasattr(yapi.libyices, 'yices_type_is_ff') and hasattr(yapi.libyices, 'yices_ff_type_order'),
    'needs a libyices with yices_type_is_ff and yices_ff_type_order (added after the 2.8.0 release)')


# Deletes a type constructor twice; a libyices with the type macro fixes of SRI-CSL/yices2#758
# reports INVALID_MACRO the second time, an older one may crash (hence the subprocess).
_MACRO_FIX_PROBE = '''
import yices_api as y
y.yices_init()
c = y.yices_type_constructor('probe_c', 1)
y.yices_delete_type_macro(c)
y.yices_clear_error()
y.yices_delete_type_macro(c)
print('FIXED' if y.yices_error_code() == y.INVALID_MACRO else 'OLD')
'''


@functools.lru_cache(maxsize=None)
def library_has_macro_fix():
    """True if the loaded libyices survives and reports bad type macro ids (the fixes of yices2#758).

    The environment variable YICES_TEST_MACROS=1 (resp. 0) forces the answer to True (resp. False).
    """
    forced = os.environ.get('YICES_TEST_MACROS')
    if forced in ('0', '1'):
        return forced == '1'
    root = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
    try:
        done = subprocess.run([sys.executable, '-c', _MACRO_FIX_PROBE], cwd=root,
                              capture_output=True, text=True, timeout=60, check=False)
    except subprocess.TimeoutExpired:
        return False
    return done.returncode == 0 and 'FIXED' in done.stdout


def isstr(s):
    return isinstance(s, str)


def define_type(name, ytype=None):
    '''Tries to emulate yices type declarations'''
    if ytype is None:
        ytyp = Types.new_uninterpreted_type()
    elif isstr(ytype):
        ytyp = Types.parse_type(ytype)
    else:
        ytyp = ytype
    Types.set_name(ytyp, name)
    return ytyp

def define_const(name, ytype, defn=None):
    '''Tries to emulate yices define_term
    (see eval_define_term in yices2/src/parser_utils/term_stack2)
    '''
    if defn is None:
        term = Terms.new_uninterpreted_term(ytype)
        Terms.set_name(term, name)
        return term
    # Have a defn
    if isstr(defn):
        term = Terms.parse_term(defn)
    else:
        term = defn
    term_type = Terms.type_of_term(term)
    if not Types.is_subtype(term_type, ytype):
        raise YicesException(msg='incompatible sort in definition')
    Terms.set_name(term, name)
    return term

def assert_formula(formula, ctx):
    if isstr(formula):
        formula = Terms.parse_term(formula)
    ctx.assert_formula(formula)

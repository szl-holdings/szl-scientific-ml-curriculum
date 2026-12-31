"""Fictional manufactured equation checks; no model, physical data or solver claim."""
import cmath
import math
import unittest

POINTS=((0.4,0.3),(0.9,0.8),(1.2,0.6))
def heat(x,t): return math.sin(x)*math.exp(-t)
def wave(x,t): return math.sin(x)*math.cos(t)
def relaxation(x,t): return math.exp(-t)
def complex_wave(x,t): return cmath.exp(1j*(x-t))

def residual(field,law,x,t,h):
    if not math.isfinite(h) or h<=0: raise ValueError("invalid step")
    u=field(x,t)
    dt=(field(x,t+h)-field(x,t-h))/(2*h)
    dtt=(field(x,t+h)-2*u+field(x,t-h))/(h*h)
    dxx=(field(x+h,t)-2*u+field(x-h,t))/(h*h)
    if law=="heat": return abs(dt-dxx)
    if law=="wave": return abs(dtt-dxx)
    if law=="relaxation": return abs(dt+u)
    if law=="complex": return abs(1j*dt+dxx)
    raise ValueError("unsupported law")

def maximum(field,law,h): return max(residual(field,law,x,t,h) for x,t in POINTS)

class EquationResidual(unittest.TestCase):
    def test_correct_families(self):
        for field,law in ((heat,"heat"),(wave,"wave"),(relaxation,"relaxation"),(complex_wave,"complex")):
            with self.subTest(law=law):
                self.assertLess(maximum(field,law,.005),1e-4)
    def test_wrong_law(self):
        self.assertGreater(maximum(heat,"wave",.005),.1)
        self.assertGreater(maximum(wave,"heat",.005),.1)
    def test_refinement(self):
        # For these two nonzero truncation cases: shrinking the step improves residual.
        for field,law in ((heat,"heat"),(relaxation,"relaxation")):
            coarse=maximum(field,law,.02); fine=maximum(field,law,.01)
            self.assertGreater(coarse,2*fine)
    def test_identical_initial_slice_not_identification(self):
        for x,t in POINTS: self.assertEqual(heat(x,0),wave(x,0))
        self.assertGreater(abs(heat(.9,.8)-wave(.9,.8)),.1)
    def test_invalid(self):
        with self.assertRaises(ValueError): maximum(heat,"invalid",.01)
        with self.assertRaises(ValueError): maximum(heat,"heat",0)
    def test_zero_field_ambiguous(self):
        for law in ("heat","wave","relaxation","complex"):
            self.assertEqual(maximum(lambda x,t:0,law,.01),0)

if __name__=="__main__":
    unittest.main()

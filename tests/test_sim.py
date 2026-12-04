import ctypes as ct
import json
import subprocess
import unittest
from pathlib import Path
from random import Random
from sim.engine import Access, Cost, LRU, WINDOW, replay, score, trace, validate_weights
from sim.optimize import run

class Features(ct.Structure):
    _fields_=[(k,ct.c_uint32) for k in ('age','hits','other','dirty')]

class SimulationTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        subprocess.run(['python3','-m','sim.generate'],check=True)
        subprocess.run(['gcc','-O2','-std=c11','-Wall','-Wextra','-Werror','-shared','-fPIC','-Ibuild',
                        'sim/policy.c','-o','build/sim_policy.so'],check=True)
        cls.lib=ct.CDLL(str(Path('build/sim_policy.so').resolve()))
        cls.lib.mps_choose.argtypes=[ct.POINTER(Features),ct.c_size_t,ct.POINTER(ct.c_uint32)]
        cls.lib.mps_choose.restype=ct.c_int
        cls.lib.mps_choose_candidate.argtypes=[ct.POINTER(Features),ct.c_size_t]
        cls.lib.mps_choose_candidate.restype=ct.c_int

    def test_accounting(self):
        x=[Access(0,0,False),Access(0,1,False),Access(0,0,False),Access(0,1,False)]
        r=replay(x,1)
        self.assertEqual((r['first_touches'],r['refaults'],r['writes'],r['modeled_cost']), (2,2,2,26))
        self.assertEqual(r['peak_pages'],1)

    def test_dirty_refault(self):
        x=[Access(0,0,False),Access(0,1,False),Access(0,0,True),Access(0,1,False)]
        self.assertEqual(replay(x,1)['writes'],3)

    def test_lru_imitation(self):
        e=trace('mixed',12,500)
        a=replay(e,32,'lru'); b=replay(e,32,'score',LRU)
        a.pop('scanned'); b.pop('scanned')
        self.assertEqual(a,b)

    def test_oracle_fault_bound(self):
        for kind in ('switch','scan','mixed','uniform','burst'):
            e=trace(kind,23,500)
            self.assertLessEqual(replay(e,32,'oracle')['faults'],replay(e,32)['faults'])

    def test_native(self):
        rng=Random(913)
        chosen=tuple(json.loads(Path('sim/candidate.json').read_text())['weights'])
        for _ in range(3000):
            w=tuple(rng.randrange(65) for _ in range(4))
            f=[(rng.randrange(2**32),rng.randrange(128),rng.randrange(2),rng.randrange(2))
               for _ in range(rng.randrange(1,WINDOW+1))]
            arr=(Features*len(f))(*(Features(*x) for x in f))
            self.assertEqual(self.lib.mps_choose(arr,len(f),(ct.c_uint32*4)(*w)),
                             max(range(len(f)),key=lambda i:score(w,*f[i])))
            self.assertEqual(self.lib.mps_choose_candidate(arr,len(f)),
                             max(range(len(f)),key=lambda i:score(chosen,*f[i])))
        self.assertEqual(self.lib.mps_choose(None,0,(ct.c_uint32*4)(1,2,3,4)),-1)
        arr=(Features*1)(Features(0,0,0,0))
        self.assertEqual(self.lib.mps_choose(arr,1,(ct.c_uint32*4)(65,0,0,0)),0)
        self.assertEqual(self.lib.mps_choose(arr,9,(ct.c_uint32*4)(1,0,0,0)),-1)

    def test_full_native_replay(self):
        w=tuple(json.loads(Path('sim/candidate.json').read_text())['weights'])
        def native(weights,f):
            a=(Features*len(f))(*(Features(*x) for x in f))
            return self.lib.mps_choose(a,len(f),(ct.c_uint32*4)(*weights))
        for kind in ('mixed','uniform','burst'):
            e=trace(kind,1111,600)
            self.assertEqual(replay(e,32,'score',w),replay(e,32,'score',w,native=native))
        # Fail closed to oldest page if a score callback returns an invalid index.
        self.assertEqual(replay(e,32,'score',w,native=lambda w,f: -1)['faults'],replay(e,32)['faults'])

    def test_deterministic_search_and_holdout(self):
        a=run(3,400); b=run(3,400)
        self.assertEqual(a,b)
        self.assertFalse(set(x['seed'] for x in a['train']) &
                         set(x['seed'] for x in a['heldout']))
        self.assertEqual(len(a['local_history']),len(a['random_history']))

    def test_invalid_inputs(self):
        with self.assertRaises(ValueError): replay([],0)
        with self.assertRaises(ValueError): validate_weights([1,2,3,65])

"""Simulate scoring, partial runs, validation and fallback without a GPU."""
import json
from contextlib import nullcontext
from pathlib import Path
import tempfile
import sys
import unittest
from unittest.mock import patch
sys.path.insert(0,str(Path(__file__).resolve().parents[1]/'runtime'))
import tune


class AutoTest(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.pool = tune.profiles(262144,8)
        self.state = {'tests':{}}
        for name,value in [('STATE',Path(tmp.name)/'state.json'),
                           ('instance',lambda *args:nullcontext())]:
            p = patch.object(tune,name,value)
            p.start()
            self.addCleanup(p.stop)
        self.bench = self.enterContext(patch.object(tune,'bench',return_value={'cost_s':10}))
        self.long = self.enterContext(patch.object(tune,'retrieval',return_value=242000))

    def select(self):
        return tune.select(self.state,self.pool.copy(),12)

    def test_lan(self):
        self.enterContext(patch.object(tune, 'FIT', 1536, create=True))
        origins = 'http://192.168.1.20:8080'
        with patch.dict(tune.os.environ, {'T4_LAN_ORIGINS': origins, 'LLAMA_API_KEY': ''}), patch.object(sys, 'argv', ['test', 'model', 'projector']):
            profile = next(iter(self.pool.values()))
            with self.assertRaises(ValueError):
                tune.command(profile, True)
            tune.os.environ['LLAMA_API_KEY'] = 'a' * 64
            self.assertIn(origins, tune.command(profile, True))
            self.assertNotIn(origins, tune.command(profile, False))
            with patch.object(tune.http.client, 'HTTPConnection') as conn:
                response = conn.return_value.getresponse.return_value
                response.status, response.read.return_value = 200, b'{}'
                tune.request('/props')
                self.assertEqual(conn.return_value.request.call_args.args[3]['Authorization'], 'Bearer ' + 'a' * 64)

    def test_select_and_reuse(self):
        self.assertEqual(self.select(),['256k-f16-t8-b1024-u256'])
        self.assertEqual(self.bench.call_count,10)
        self.state = json.loads(tune.STATE.read_text())
        self.select()
        self.assertEqual(self.bench.call_count,10)
        self.assertEqual(self.long.call_count,1)

    def test_bad_long(self):
        self.long.side_effect = [ValueError('bad code'),242000]
        self.assertEqual(self.select(),['256k-q8_0-t8-b1024-u256'])

    def test_all_bad(self):
        self.bench.side_effect = MemoryError()
        self.assertEqual(self.select(),[])
        self.long.assert_not_called()

    def test_crash(self):
        self.bench.side_effect = KeyboardInterrupt()
        with self.assertRaises(KeyboardInterrupt):
            self.select()
        self.state = json.loads(tune.STATE.read_text())
        self.bench.side_effect = None
        self.select()
        self.assertEqual(next(iter(self.state['tests'].values()))['status'],'interrupted')
        self.assertEqual(self.bench.call_count,10)

    def test_speed_tradeoff(self):
        self.bench.side_effect = [{'cost_s':4}]+[{'cost_s':10}]*9
        self.assertEqual(self.select(),['128k-f16-t8-b1024-u256'])

    def test_retrieval(self):
        with patch.object(tune,'request',return_value={'tokens':range(121000)}), \
             patch.object(tune,'chat',return_value={'usage':{'prompt_tokens':121080},
                 'choices':[{'message':{'content':'AHORN-817263 BIBER-492751 FALKE-638194'}}]}) as chat:
            self.assertEqual(real_retrieval(131072),121080)
            chat.return_value['choices'][0]['message']['content']='AHORN-817263'
            with self.assertRaises(ValueError):
                real_retrieval(131072)

    def test_limit(self):
        self.assertEqual(max(p[0] for p in self.pool.values()),262144)
        self.assertEqual(max(p[0] for p in tune.profiles(524288,8).values()),524288)

    def test_wrong_answer(self):
        with patch.object(tune,'chat',return_value={'choices':[{'message':{'content':'123'}}]}):
            with self.assertRaises(ValueError):
                real_bench()

real_bench,real_retrieval=tune.bench,tune.retrieval
if __name__ == '__main__':
    unittest.main()

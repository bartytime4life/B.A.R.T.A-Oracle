from unittest import TestCase
from unittest.mock import patch
import json
import council


class LocalOnly(TestCase):
    def test_off(self):
        with patch.dict('os.environ', {}, clear=True), patch('council.HTTPConnection') as connection:
            with self.assertRaisesRegex(ValueError, 'off'):
                council.interpret({'date': '2026-12-24'})
            connection.assert_not_called()

    @patch.dict('os.environ', ORACLE_LOCAL_QWEN='1')
    def test_public_data_only(self):
        with patch('council.HTTPConnection') as connection:
            for p in ({'date':'2099-01-01'}, {'date':'2026-12-24','question':'private data'}):
                with self.assertRaises(ValueError):
                    council.interpret(p)
            connection.assert_not_called()

    @patch.dict('os.environ', ORACLE_LOCAL_QWEN='1')
    def test_output_is_a_lookup(self):
        with patch('council.HTTPConnection') as connection:
            response=connection.return_value.getresponse.return_value
            response.status=200
            def send(obj):
                response.read.return_value=json.dumps({'model':'qwen3:8b','done':True,'response':json.dumps(obj)}).encode()
                return council.interpret({'date':'2026-12-24'})
            result=send({'question':'premium'})
            self.assertEqual(result['question'],council.QUESTIONS['premium'])
            self.assertEqual(result['inputs']['10Y'],5.04)
            self.assertEqual(result['inputs']['2Y'],4.85)
            connection.assert_called_once_with('127.0.0.1',11434,timeout=45)
            for bad in ({'question':'order'}, {'question':'premium','content':'extra'}, None):
                with self.assertRaises(ValueError):
                    send(bad)
            response.status=503
            with self.assertRaises(ValueError):
                send({'question':'premium'})

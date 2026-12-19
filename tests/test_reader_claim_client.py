import hashlib
import json
import unittest
from scripts.reader_claim import claim,HOST,PATH,AUD

RAW=b'fixture-only signed decision'
SCOPE={'project':'ghostmesh-readers','main':'a'*40,'approval':'b'*64,'decision':hashlib.sha256(RAW).hexdigest()}
ENV={'GITHUB_REPOSITORY':'pinklon/ghostmesh-readers','GITHUB_EVENT_NAME':'workflow_dispatch','GITHUB_REF':'refs/heads/main',
     'GITHUB_SHA':'a'*40,'ACTIONS_ID_TOKEN_REQUEST_URL':'https://pipelines.actions.githubusercontent.com/oidc?api-version=2.0',
     'ACTIONS_ID_TOKEN_REQUEST_TOKEN':'fixture-only'}

class Client(unittest.TestCase):
    def test_exact_two_requests_and_confirmed_response(self):
        calls=[]
        def transport(host,path,method,headers,body=None,limit=4096):
            calls.append((host,path,method,headers,body))
            if method=='GET':
                self.assertIn('audience=https%3A%2F%2Fshareplane.malott.ai',path)
                return b'{"value":"dummy.fixture.jwt"}'
            self.assertEqual((host,path),(HOST,PATH))
            self.assertEqual(json.loads(body),{'scope':SCOPE,'decision':RAW.decode()})
            self.assertEqual(headers['Authorization'],'Bearer dummy.fixture.jwt')
            return ('reader-approval-claimed-v1 '+SCOPE['approval']+' '+SCOPE['decision']+'\n').encode()
        self.assertTrue(claim(SCOPE,RAW,ENV,transport))
        self.assertEqual(len(calls),2)
    def test_denied_or_ambiguous_no_retry(self):
        calls=[]
        def transport(*args,**kwargs):
            calls.append(args)
            if len(calls)==1:return b'{"value":"dummy.fixture.jwt"}'
            raise OSError('ambiguous')
        with self.assertRaises(OSError):claim(SCOPE,RAW,ENV,transport)
        self.assertEqual(len(calls),2)
        for patch in ({'GITHUB_SHA':'wrong'},{'ACTIONS_ID_TOKEN_REQUEST_URL':'https://evil.invalid/oidc?x=1'},
                      {'ACTIONS_ID_TOKEN_REQUEST_URL':'https://pipelines.actions.githubusercontent.com/oidc?audience=x'}):
            with self.assertRaises(ValueError):claim(SCOPE,RAW,{**ENV,**patch},transport)
        with self.assertRaises(ValueError):claim(SCOPE,b'wrong',ENV,transport)
        self.assertEqual(len(calls),2)

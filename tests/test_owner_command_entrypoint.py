"""Provider-free real entrypoint wiring; no protected workflow or provider calls."""
import os
import unittest
from unittest.mock import patch
from scripts import deploy_readers

class MainEntrypoint(unittest.TestCase):
    def test_default_off_and_owner_guard(self):
        sha='a'*40
        env=dict(GITHUB_REPOSITORY='pinklon/ghostmesh-readers', GITHUB_REF='refs/heads/main',
                 GITHUB_EVENT_NAME='workflow_dispatch',GITHUB_SHA=sha,APPROVED_MAIN=sha,
                 APPROVED_TREE='b'*64,LIVE_CATALOG='c'*64,RUNNER_TEMP='/synthetic',
                 CLOUDFLARE_API_TOKEN='inert-test',CLOUDFLARE_ACCOUNT_ID='inert-test',
                 GITHUB_ACTOR='pinklon',GITHUB_TRIGGERING_ACTOR='pinklon')
        with patch.dict(os.environ,env,clear=True), \
             patch.object(deploy_readers.subprocess,'check_output',return_value=sha+'\n'), \
             patch.object(deploy_readers,'release') as release, \
             patch.object(deploy_readers,'claim_approval',return_value=True) as claim:
            with self.assertRaisesRegex(ValueError,'UNQUALIFIED'):
                deploy_readers.main()
            release.assert_not_called()
            os.environ['READERS_CLAIM_CLIENT_ENABLED']='true'
            os.environ['GITHUB_TRIGGERING_ACTOR']='not-owner'
            with self.assertRaisesRegex(ValueError,'owner dispatch'):
                deploy_readers.main()
            release.assert_not_called()
            os.environ['GITHUB_TRIGGERING_ACTOR']='pinklon'
            with self.assertRaisesRegex(ValueError,'policy missing'):
                deploy_readers.main()
            release.assert_not_called()
            os.environ['READERS_CLAIM_POLICY']='owner-controlled-v4'
            deploy_readers.main()
            release.assert_called_once()
            self.assertEqual(release.call_args.kwargs['version'],'v4')
            scope={'inert':'test'}
            self.assertTrue(release.call_args.kwargs['claim'](scope))
            claim.assert_called_once_with(scope,os.environ)

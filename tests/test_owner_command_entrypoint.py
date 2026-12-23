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
                 GITHUB_ACTOR='pinklon',GITHUB_TRIGGERING_ACTOR='pinklon',
                 ACTIONS_ID_TOKEN_REQUEST_TOKEN='inert-oidc')
        with patch.dict(os.environ,env,clear=True), \
             patch.object(deploy_readers.subprocess,'check_output',return_value=sha+'\n'), \
             patch('scripts.reader_scope.previous', return_value={}), \
             patch('scripts.reader_scope.isolate', return_value=['sample/index.html']) as isolate, \
             patch('scripts.reader_scope.require_serving') as serving, \
             patch.object(deploy_readers, 'inventory', return_value=env['APPROVED_TREE']) as inventory, \
             patch.object(deploy_readers,'release') as release, \
             patch.object(deploy_readers,'verify_postflight') as postflight, \
             patch.object(deploy_readers,'claim_approval',return_value=True) as claim, \
             patch.object(deploy_readers.subprocess,'run') as run:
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
            release.return_value={'id':'reader:sample','html':'d'*64}
            deploy_readers.main()
            release.assert_called_once()
            postflight.assert_called_once()
            self.assertEqual(release.call_args.kwargs['version'],'v4')
            scope=dict(main=sha, tree=env['APPROVED_TREE'], predecessor=env['LIVE_CATALOG'],
                       id='reader:sample')
            target = release.call_args.args[0]
            upload = release.call_args.args[3]
            with self.assertRaisesRegex(ValueError, 'Unclaimed'):
                upload(target)
            with self.assertRaisesRegex(ValueError, 'mismatch'):
                release.call_args.kwargs['claim'](dict(scope, tree='f'*64))
            claim.assert_not_called()
            run.assert_not_called()
            self.assertTrue(release.call_args.kwargs['claim'](scope))
            claim.assert_called_once()
            self.assertNotIn('CLOUDFLARE_API_TOKEN', claim.call_args.args[1])
            self.assertEqual(claim.call_args.args[1]['ACTIONS_ID_TOKEN_REQUEST_TOKEN'], 'inert-oidc')
            isolate.assert_called_once()
            self.assertEqual(serving.call_count, 1)
            upload(target)
            self.assertEqual(serving.call_count, 2)
            with self.assertRaisesRegex(ValueError, 'Unclaimed'):
                upload(target)
            with self.assertRaisesRegex(ValueError, 'mismatch'):
                release.call_args.kwargs['claim'](scope)
            run.assert_called_once()
            self.assertEqual(run.call_args.args[0][1:3], ['pages','deploy'])
            self.assertNotIn('ACTIONS_ID_TOKEN_REQUEST_TOKEN', run.call_args.kwargs['env'])
            self.assertEqual(run.call_args.kwargs['env']['CLOUDFLARE_API_TOKEN'], 'inert-test')

            for after_claim in (False, True):
                for source in (serving, inventory):
                    with self.subTest(after_claim=after_claim, source=source):
                        deploy_readers.main()
                        approve = release.call_args.kwargs['claim']
                        upload = release.call_args.args[3]
                        if after_claim:
                            self.assertTrue(approve(scope))
                        count = claim.call_count
                        source.side_effect = ValueError('drift')
                        with self.assertRaisesRegex(ValueError, 'drift'):
                            upload(target) if after_claim else approve(scope)
                        source.side_effect = None
                        with self.assertRaisesRegex(ValueError, 'Unclaimed'):
                            upload(target)
                        self.assertEqual(claim.call_count, count)
                        run.assert_called_once()

            for result in (False, None, 'unknown'):
                deploy_readers.main()
                claim.return_value = result
                self.assertFalse(release.call_args.kwargs['claim'](scope))
                with self.assertRaisesRegex(ValueError, 'Unclaimed'):
                    release.call_args.args[3](target)
            run.assert_called_once()

"""Publication failure modes, not snapshots of implementation details."""
import json,shutil,subprocess,sys,tempfile,unittest
from pathlib import Path
from unittest.mock import patch
ROOT=Path(__file__).resolve().parents[1];sys.path.insert(0,str(ROOT/'scripts'))
from check_site import check
class PublicationGate(unittest.TestCase):
 def test_local_cli_cannot_masquerade_as_release_in_ci(self):
  import os
  with patch.dict(os.environ, {'GITHUB_ACTIONS':'true'}):
   result=subprocess.run([sys.executable,'-B',str(ROOT/'scripts/check_site.py'),'--local'],capture_output=True,text=True,env=os.environ.copy())
  self.assertEqual(2,result.returncode)
  self.assertIn('cannot qualify a GitHub Actions release gate',result.stdout)
 def setUp(self):
  self.tmp=tempfile.TemporaryDirectory();self.root=Path(self.tmp.name)
  for name in ['site','content','docs']:shutil.copytree(ROOT/name,self.root/name)
  # These fixtures test local publication rules. The separate CI site gate checks
  # live owner provenance; test_editorial_depth exercises its adversarial cases.
  self.owner=patch('editorial_depth._authenticated_owner_decision_errors',return_value=[])
  self.owner.start()
 def tearDown(self):
  self.owner.stop();self.tmp.cleanup()
 def mutate(self,fn):
  p=self.root/'content/catalog.json';d=json.loads(p.read_text());fn(d);p.write_text(json.dumps(d))
 def structural_errors(self):
  # Draft Readers deliberately fail the editorial release gate. These two
  # relationship fixtures test structural validity without granting acceptance.
  return [error for error in check(self.root)
          if not error.endswith('editorial release held by qualitative decision or unresolved gap')
          and not error.endswith('editorial receipt missing or invalid')
          and not error.endswith('editorial acceptance missing')]
 def test_draft_pr_defers_only_new_reader_editorial_receipt(self):
  import os
  # The production fixture now has an accepted receipt. Remove it only in this
  # isolated fixture to exercise draft-only deferral against a missing receipt.
  (self.root/'content/editorial-depth/the-router-is-not-the-organization.json').unlink()
  event=self.root/'draft-event.json'
  event.write_text(json.dumps({'number':137,'pull_request':{'draft':True}}))
  with patch.dict(os.environ, {'GITHUB_EVENT_NAME':'pull_request','GITHUB_EVENT_PATH':str(event)}):
   draft_errors=check(self.root,local_only=True)
   self.assertFalse(any('the-router-is-not-the-organization: editorial receipt' in e for e in draft_errors),draft_errors)
   self.assertFalse(draft_errors,draft_errors)
  event.write_text(json.dumps({'number':137,'pull_request':{'draft':False}}))
  with patch.dict(os.environ, {'GITHUB_EVENT_NAME':'pull_request','GITHUB_EVENT_PATH':str(event)}):
   self.assertTrue(any('editorial receipt missing or invalid' in e for e in check(self.root,local_only=True)))
  # CI supplies the real pull_request event; a "local" fixture must explicitly
  # remove that ambient context instead of inheriting the draft flag.
  with patch.dict(os.environ, {'GITHUB_EVENT_NAME':'', 'GITHUB_EVENT_PATH':''}):
   self.assertTrue(any('editorial receipt missing or invalid' in e for e in check(self.root,local_only=True)))
 def rejected(self,term):
  errors=check(self.root)
  self.assertTrue(any(term in error for error in errors),errors)
 def test_source_media_outside_publish_directory(self):
  (self.root/'content/private.vtt').write_text('WEBVTT');self.rejected('Private source media')
 def test_public_capture_formats(self):
  names=['capture.mkv','capture.MKA','capture.opus','capture.ttml','capture.unknown']
  for name in names:
   (self.root/'site'/name).write_text('capture fixture')
  errors=check(self.root)
  for name in names:
   with self.subTest(name=name):
    self.assertIn('Unapproved public file type: '+name,errors)
 def test_reviewed_script_is_bound_to_approved_path_and_bytes(self):
  self.assertEqual([],self.structural_errors())
  approved=self.root/'site/scout/essays/the-page-left-the-context/retention-probe.py'
  original=approved.read_bytes()
  other=self.root/'site/assets/retention-probe.py';other.write_bytes(original)
  self.rejected('Unapproved public file type');other.unlink()
  approved.write_bytes(original+b'\n# unapproved change\n')
  self.rejected('Pinned public asset digest mismatch')
 def test_renamed_capture_is_rejected(self):
  captures={'ebml':b'\x1a\x45\xdf\xa3test','wave':b'RIFFtestWAVE',
            'mp4':b'\x00\x00\x00\x18ftypisom','ogg':b'OggStest','vtt':b'WEBVTT\n'}
  for name,payload in captures.items():
   (self.root/'site/assets'/f'{name}.css').write_bytes(payload)
  errors=check(self.root)
  for name in captures:
   with self.subTest(name=name):
    self.assertIn(f'Private source capture signature: assets/{name}.css',errors)
 def test_public_symlinks(self):
  for name,target in [('directory-link',self.root/'content'),('dangling-link',self.root/'missing'),('file-link.html',self.root/'missing-private.html'),('file-link.css',self.root/'site/assets/knowledge.css')]:
   with self.subTest(name=name):
    p=self.root/'site'/name;p.symlink_to(target)
    self.rejected('Public symlink');p.unlink()
 def test_non_utf8_public_asset(self):
  (self.root/'site/assets/capture.css').write_bytes(b'\xff\xfeinvalid')
  self.rejected('Non-text public asset')
 def test_unknown_binary_public_asset(self):
  (self.root/'site/assets/capture.css').write_bytes(b'unknown\x00binary')
  self.rejected('Binary public asset')
 def test_encoded_em_dash_is_rendered_prose(self):
  p=self.root/'site/readers/index.html';p.write_text(p.read_text().replace('</main>','<p>Bad &#8212; prose</p></main>'));self.rejected('Em dash')
 def test_confirmation_without_evidence(self):
  self.mutate(lambda d:d['readers'][0]['claims'][0].update(status='corroborated',references=[],counterevidence=[]));self.rejected('confirmation from empty')
 def test_counterevidence_does_not_promote_aggregate(self):
  def bad(d):
   r=d['readers'][0];r['evidenceState']='partially corroborated'
   for c in r['claims']:c['status']='unverified'
  self.mutate(bad);self.rejected('aggregate evidence promotion')
 def test_reference_must_resolve(self):
  self.mutate(lambda d:d['readers'][0]['claims'][0].update(references=['invented']));self.rejected('dangling reference')
 def test_timezone_is_required(self):
  self.mutate(lambda d:d['readers'][0]['references'][0].update(checkedAt='2026-10-18T12:00:00'));self.rejected('timezone required')
 def test_future_check_is_rejected(self):
  self.mutate(lambda d:d['readers'][0]['references'][0].update(checkedAt='2099-01-01T00:00:00Z'));self.rejected('future timestamp')
 def test_invalid_source_date_is_rejected(self):
  self.mutate(lambda d:d['readers'][0]['references'][0].update(publicationDate='2026-99-99',datePrecision='day'));self.rejected('invalid source date')
 def test_claim_identity_is_global(self):
  self.mutate(lambda d:d['readers'][1]['claims'][0].update(id=d['readers'][0]['claims'][0]['id']));self.rejected('Duplicate global claim')
 def test_relation_requires_provenance(self):
  self.mutate(lambda d:d['readers'][0]['relationships'][0].update(provenance=[]));self.rejected('unqualified relation')
 def test_missing_or_generic_relationship_assessment_is_rejected(self):
  self.mutate(lambda d:d['readers'][0].pop('relationshipReview'));self.rejected('missing or invalid relationship review date')
  self.mutate(lambda d:d['readers'][0].update(relationshipReview={'reviewedAt':'2026-10-20','reviewedCatalogSize':len(d['readers']),'decision':'none','reviewedTargets':[],'rationale':'No links'}));self.rejected('relationship review needs a substantive rationale')
 def test_compact_relationship_review_date_is_rejected(self):
  self.mutate(lambda d:d['readers'][0]['relationshipReview'].update(reviewedAt='20261020'));self.rejected('missing or invalid relationship review date')
 def test_impossible_or_false_zero_relationship_assessment_is_rejected(self):
  self.mutate(lambda d:d['readers'][0]['relationshipReview'].update(reviewedCatalogSize=0));self.rejected('impossible relationship review catalog size')
  self.mutate(lambda d:d['readers'][0]['relationshipReview'].update(reviewedCatalogSize=len(d['readers'])+1));self.rejected('impossible relationship review catalog size')
  self.mutate(lambda d:d['readers'][0]['relationshipReview'].update(reviewedCatalogSize=len(d['readers']),decision='none',reviewedTargets=[]));self.rejected('relationship review targets differ from catalog edges')
 def test_historical_review_snapshot_survives_new_reader(self):
  self.mutate(lambda d:d['readers'][0]['relationshipReview'].update(reviewedCatalogSize=len(d['readers'])-1))
  self.assertEqual([],self.structural_errors())
 def test_justified_zero_relationship_assessment_is_allowed(self):
  data=json.loads((self.root/'content/catalog.json').read_text())
  unlinked=[r for r in data['readers'] if not r['relationships']]
  self.assertTrue(unlinked,'Expected at least one Reader with a justified zero-link review')
  for reader in unlinked:
   with self.subTest(slug=reader['slug']):
    self.assertEqual('none',reader['relationshipReview']['decision'])
    self.assertEqual([],reader['relationshipReview']['reviewedTargets'])
  self.assertEqual([],self.structural_errors())
 def test_five_relations_remain_public_and_navigable(self):
  p=self.root/'content/catalog.json';data=json.loads(p.read_text());reader=data['readers'][0]
  existing={edge['target'] for edge in reader['relationships']}
  for target in data['readers'][1:]:
   if target['id'] in existing:continue
   reader['relationships'].append({'target':target['id'],'type':'related topic',
    'reason':'Synthetic capacity fixture only; not an editorial relationship.',
    'provenance':[f'/{reader["slug"]}/#at-a-glance',f'/{target["slug"]}/#at-a-glance'],
    'basis':'synthetic-test','direction':'outgoing'})
   if len(reader['relationships'])==5:break
  self.assertEqual(5,len(reader['relationships']))
  reader['relationships'][-1]['type']='examines same claim'
  substantive_target=next(r for r in data['readers'] if r['id']==reader['relationships'][-1]['target'])
  reader['relationshipReview']['reviewedTargets']=[edge['target'] for edge in reader['relationships']]
  p.write_text(json.dumps(data))
  schema=json.loads((self.root/'content/catalog.schema.json').read_text())
  self.assertNotIn('maxItems',schema['$defs']['reader']['properties']['relationships'])
  scripts=self.root/'scripts';scripts.mkdir();shutil.copy2(ROOT/'scripts/generate_site.py',scripts/'generate_site.py')
  shutil.copy2(ROOT/'scripts/map_design.py',scripts/'map_design.py')
  shutil.copy2(ROOT/'scripts/catalog_design.py',scripts/'catalog_design.py')
  shutil.copy2(ROOT/'scripts/scout_feed.py',scripts/'scout_feed.py')
  shutil.copy2(ROOT/'scripts/scout_pages.py',scripts/'scout_pages.py')
  shutil.copy2(ROOT/'scripts/scout_research.py',scripts/'scout_research.py')
  shutil.copy2(ROOT/'scripts/social_cards.py',scripts/'social_cards.py')
  result=subprocess.run([sys.executable,str(scripts/'generate_site.py')],capture_output=True,text=True)
  self.assertEqual(0,result.returncode,result.stdout+result.stderr)
  self.assertEqual([],self.structural_errors())
  slug=reader['slug'];public=json.loads((self.root/'site/catalog.json').read_text())
  self.assertEqual(5,len(next(r for r in public['readers'] if r['id']==reader['id'])['relationships']))
  receipt=json.loads((self.root/'site'/slug/'receipt.json').read_text())
  self.assertEqual(5,len(receipt['normalization']['relationships']))
  section=(self.root/'site'/slug/'index.html').read_text().split('<section class="gm-related"',1)[1].split('</section>',1)[0]
  self.assertEqual(5,section.count('<article>'))
  self.assertIn(f'/{substantive_target["slug"]}/',section)
  fifth=reader['relationships'][-1];provenance=fifth['provenance']
  fifth['provenance']=[]
  p.write_text(json.dumps(data));self.rejected('unqualified relation')
  fifth['provenance']=provenance
  reader['relationships'][-1]['target']='reader:missing'
  p.write_text(json.dumps(data));self.rejected('unqualified relation')
if __name__=='__main__':unittest.main()

import tempfile
import unittest
from pathlib import Path
from unittest.mock import Mock, patch
import re
import windows_release_check as w

class IsolationTests(unittest.TestCase):
    def runner(self):
        d=tempfile.TemporaryDirectory();self.addCleanup(d.cleanup)
        return w.Runner(Path(d.name),b'old',b'new',None,None,False,unsigned_lab=True)
    def test_failed_stage_retained_but_following_stage_runs(self):
        r=self.runner();r.cleanup_stage=Mock();seen=[]
        def fail():raise RuntimeError('injected error')
        r.run_stage('first',fail);r.run_stage('second',lambda:seen.append('second'))
        self.assertEqual(seen,['second']);self.assertEqual(r.cleanup_stage.call_count,2)
        self.assertIn('first: RuntimeError: injected error',r.report['errors']);self.assertFalse(r.report['passed']);self.assertFalse(r.report['lab_passed'])
    def test_cleanup_failure_aborts_stage_sequence(self):
        r=self.runner();r.cleanup_stage=Mock(side_effect=RuntimeError('occupied port'))
        with self.assertRaisesRegex(RuntimeError,'occupied port'):r.run_stage('first',lambda:None)
    def test_edge_cleanup_exact_profile_only(self):
        r=self.runner();_,root,target=r.profile('with space');r.ps=Mock()
        r.stop_edge_profile(target);cmd=r.ps.call_args.args[0];pattern=cmd.split("$pattern='",1)[1].split("'; $matches",1)[0].replace("''", "'");profile=str(root/'DesktopProfile')
        for arg in (f'--user-data-dir="{profile}"',f'"--user-data-dir={profile}"',f'--user-data-dir={profile}'):
            self.assertIsNotNone(re.search(pattern,'msedge.exe '+arg+' --app=x'))
        for arg in (f'--user-data-dir="{profile}-other"',f'--user-data-dir="{profile}/other"',f'--another={profile}'):
            self.assertIsNone(re.search(pattern,'msedge.exe '+arg+' --app=x'))
        with self.assertRaisesRegex(RuntimeError,'outside scratch'):r.stop_edge_profile(Path('/unrelated/PatenteStudio.exe'))
        self.assertEqual(r.ps.call_count,1)
    def test_failure_diagnostics_include_startup_not_keys(self):
        r=self.runner();_,root,target=r.profile('diagnostic');(root/'diagnostica').mkdir();(root/'diagnostica'/'avvio.log').write_text('START\nEXIT\n');(root/'config.json').write_text('SECRET_NOT_IN_REPORT');r.cleanup_stage=Mock()
        def fail():raise RuntimeError('timeout')
        r.run_stage('recovery',fail);info=r.report['stage_diagnostics'][0];self.assertIn('EXIT',str(info));self.assertNotIn('SECRET_NOT_IN_REPORT',str(info));self.assertIn('timeout',info['traceback'])
    def test_stage_profiles_are_independent(self):
        r=self.runner();_,ra,ta=r.profile('pending-recovery',r.new);_,rb,tb=r.profile('sealed-backup',r.new);self.assertNotEqual(ra,rb);self.assertEqual(ta.read_bytes(),tb.read_bytes())
        with self.assertRaises(FileExistsError):r.profile('pending-recovery',r.new)
    def test_no_pass_on_error_even_if_all_flags_true(self):
        r=self.runner();r.unsigned_lab=False;r.report['mode']='signed_release';r.report['checks']={k:True for k in w.REQUIRED_0914_CHECKS};r.completed=True;r.report['errors']=['fault'];r.save();self.assertFalse(r.report['passed'])

if __name__=='__main__':unittest.main()

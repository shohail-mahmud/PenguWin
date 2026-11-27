"""Retry an already imported, verified PenguWin distro without reimporting."""
from pathlib import Path
from tempfile import TemporaryDirectory
from unittest.mock import patch
import sys
sys.path.insert(0,str(Path(__file__).resolve().parent.parent))
sys.path.insert(0,str(Path(__file__).resolve().parent))
from test_setup_flow import Backend, Host, PAYLOAD
from core.ownership import install_location, record_ownership
from core.uninstall import mark_new_data_directory
from core.setup_flow import ensure_debian

def test_retry_existing_owned():
    with TemporaryDirectory() as d:
        events=[]; b=Backend(d,events); h=Host(events,[True]); root=b.download_dir.parent
        mark_new_data_directory(root)
        b.download_dir.mkdir()
        (b.download_dir/'test.tar.gz').write_bytes(PAYLOAD)
        h.registration=str(install_location(b))
        record_ownership(b)
        with patch('core.setup_flow.download',side_effect=AssertionError('should not download')):
            ensure_debian(b,h,progress=lambda *a:None,status=lambda s:None)
        assert 'import' not in events and 'nonroot' in events
        assert (root/'penguwin-ready.json').exists()
        print('PASS retry of verified partial installation does not import or download again')
if __name__=='__main__': test_retry_existing_owned()

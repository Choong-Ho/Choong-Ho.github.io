from pathlib import Path

def patch_map(root):
 p=Path(root)/'projects/Demo.Web.Visualization/MapView.xaml.cs'
 s=p.read_text(encoding='utf-8-sig')
 old='''                _loaded = true;
                Attach();'''
 new='''                _loaded = true;
                Attach();
                if (_attached == null)
                {
                    RenderLabels();
                }'''
 assert s.count(old)==1
 s=s.replace(old,new)
 old='''        private void RenderLabels()
        {
            if (_attached == null'''
 new='''        private void RenderLabels()
        {
            // OpenSilver marks the subtree as unloading before parent Unloaded.
            // Do not remove nested label children during that traversal.
            // The view owns only value labels; native detach releases their DOM.
            // A later load redraws/reuses them, or clears them when no model exists.
            if (!_loaded)
            {
                return;
            }

            if (_attached == null'''
 assert s.count(old)==1
 p.write_text(s.replace(old,new),encoding='utf-8')

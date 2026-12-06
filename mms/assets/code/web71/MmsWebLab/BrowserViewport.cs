using System.Windows;

namespace MmsWebLab
{
    // 페이지가 전체 문서 스크롤을 소유한다. 창과 ViewModel에는 브라우저 좌표 계산을 넣지 않는다.
    internal static class BrowserViewport
    {
        public static void PlaceInVisibleViewport(FrameworkElement root)
        {
            var div = OpenSilver.Interop.GetDiv(root);
            using var result = OpenSilver.Interop.ExecuteJavaScript(@"
                if ($0 && window.parent !== window) {
                    const frame = window.frameElement.getBoundingClientRect();
                    const r = $0.getBoundingClientRect();
                    const left = Math.max(0, -frame.left), top = Math.max(0, -frame.top);
                    const right = Math.min(window.innerWidth, window.parent.innerWidth-frame.left);
                    const bottom = Math.min(window.innerHeight, window.parent.innerHeight-frame.top);
                    const x = Math.max(left+8, (left+right-r.width)/2);
                    const y = Math.max(top+8, (top+bottom-r.height)/2);
                    // Apply initial offset only; native window drag remains in its own transform.
                    $0.style.translate = (x-r.left)+'px '+(y-r.top)+'px';
                }", div);
        }

        public static void Reveal(FrameworkElement element)
        {
            if (!element.IsLoaded)
            {
                return;
            }

            var div = OpenSilver.Interop.GetDiv(element);
            using var result = OpenSilver.Interop.ExecuteJavaScript(
                "if($0&&window.parent!==window){const r=$0.getBoundingClientRect();if(r.height>0)window.parent.postMessage({type:'mms-lab-reveal',top:r.top,bottom:r.bottom},location.origin)}", div);
        }
    }
}

using System.Windows;

namespace MmsWebLab
{
    // 페이지가 전체 문서 스크롤을 소유한다. 창과 ViewModel에는 브라우저 좌표 계산을 넣지 않는다.
    internal static class BrowserViewport
    {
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

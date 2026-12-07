using System;
using System.Windows;
using OpenSilver;

namespace MmsWebLab
{
    // OpenSilver 팝업 내부의 DOM 입력만 C# View에 전달한다. 창이 닫히면 양쪽 등록을 해제한다.
    internal sealed class BrowserWindowInput : IDisposable
    {
        #region Fields
        private readonly string _registrationId = Guid.NewGuid().ToString("N");
        private IDisposable _callback;
        #endregion

        #region Constructors
        public BrowserWindowInput(FrameworkElement surface, Action<string> onKey)
        {
            var element = Interop.GetDiv(surface);
            _callback = Interop.CreateJavascriptCallback(onKey);
            try
            {
                using var result = Interop.ExecuteJavaScript(@"
                    (() => {
                        const root = $0, callback = $1, registrationId = $2;
                        const previousTabIndex = root.getAttribute('tabindex');
                        root.tabIndex = -1;
                        root.setAttribute('data-mms-original-window', '');
                        // 문서 입력을 한 곳에서 중재한다. 실제 pointer 대상과 지연된 native focus를 구분한다.
                        let router = document.__mmsWindowRouter;
                        if (!router) {
                            const entries = new Map();
                            let pointerOwner = false;
                            let owner = null;
                            const find = target => {
                                const found = target?.closest?.('[data-mms-original-window]');
                                return entries.has(found) ? found : null;
                            };
                            const setOwner = (next, pointer) => {
                                owner = next;
                                pointerOwner = pointer && next !== null;
                                if (next) document.__mmsActiveOriginalWindow = next;
                                else delete document.__mmsActiveOriginalWindow;
                            };
                            const focus = target => {
                                if (owner === target && target?.isConnected && !target.contains(document.activeElement)) {
                                    target.focus({preventScroll:true});
                                }
                            };
                            const down = e => setOwner(find(e.target), true);
                            const click = e => {
                                const target = find(e.target);
                                if (target) {
                                    setOwner(target, true);
                                    queueMicrotask(() => focus(target));
                                }
                            };
                            const up = () => {
                                const target = owner;
                                if (target) queueMicrotask(() => focus(target));
                            };
                            const focusIn = e => {
                                const target = find(e.target);
                                // 다른 원본 창의 늦은 focus는 실제 클릭한 창을 바꾸지 않는다.
                                // 일반 UI로의 포커스 전환과 Tab 키는 기존 입력 소유권을 해제한다.
                                if (!target || !pointerOwner || target === owner) setOwner(target, pointerOwner);
                            };
                            const blur = () => setOwner(null, false);
                            const key = e => {
                                if (e.key === 'Tab') {
                                    pointerOwner = false;
                                    return;
                                }
                                if (!owner?.isConnected || e.isComposing || e.ctrlKey || e.altKey || e.metaKey || e.shiftKey) return;
                                if (e.key !== 'ArrowLeft' && e.key !== 'ArrowRight' && e.key !== 'Escape') return;
                                const target = find(e.target);
                                if (target !== owner && e.target !== document.body && e.target !== document.documentElement) {
                                    if (!pointerOwner || !target) return;
                                    focus(owner);
                                }
                                const handler = entries.get(owner)?.handler;
                                if (!handler) return;
                                e.preventDefault();
                                e.stopImmediatePropagation();
                                handler.withoutReturnValue(e.key);
                            };
                            document.addEventListener('pointerdown', down, true);
                            document.addEventListener('pointerup', up, true);
                            document.addEventListener('click', click, true);
                            document.addEventListener('focusin', focusIn, true);
                            document.addEventListener('keydown', key, true);
                            window.addEventListener('blur', blur);
                            router = document.__mmsWindowRouter = {
                                add(target, handler, id, previousTabIndex) {
                                    entries.set(target, {handler, id, previousTabIndex});
                                    setOwner(target, true);
                                    focus(target);
                                },
                                remove(id) {
                                    // 등록 ID로 해제한다. 이미 DOM에서 분리된 창도 Map에서 제거할 수 있다.
                                    let target = null, registration = null;
                                    for (const [element, entry] of entries) {
                                        if (entry.id === id) { target = element; registration = entry; break; }
                                    }
                                    if (!registration) return;
                                    entries.delete(target);
                                    if (owner === target) setOwner(null, false);
                                    target.removeAttribute('data-mms-original-window');
                                    if (registration.previousTabIndex === null) target.removeAttribute('tabindex');
                                    else target.setAttribute('tabindex', registration.previousTabIndex);
                                    if (entries.size) return;
                                    document.removeEventListener('pointerdown', down, true);
                                    document.removeEventListener('pointerup', up, true);
                                    document.removeEventListener('click', click, true);
                                    document.removeEventListener('focusin', focusIn, true);
                                    document.removeEventListener('keydown', key, true);
                                    window.removeEventListener('blur', blur);
                                    delete document.__mmsWindowRouter;
                                }
                            };
                        }
                        router.add(root, callback, registrationId, previousTabIndex);
                    })();
                ", element, _callback, _registrationId);
            }
            catch
            {
                Dispose();
                throw;
            }
        }
        #endregion

        #region Methods
        public void Dispose()
        {
            var callback = _callback;
            if (callback == null)
            {
                return;
            }

            _callback = null;
            try
            {
                // DOM 연결 상태와 무관하게 문서의 등록을 제거한 뒤 C# callback을 해제한다.
                using var result = Interop.ExecuteJavaScript("document.__mmsWindowRouter?.remove($0)", _registrationId);
            }
            finally
            {
                callback.Dispose();
            }
        }
        #endregion
    }
}

using System;

namespace IndependentDemo.Core
{
    // 탭 헤더는 무거운 분석 세션과 독립적으로 등록한다.
    public sealed class TabEntry<T>
        where T : class, ITabSession
    {
        #region Fields
        private Func<T> _factory;
        #endregion

        #region Properties
        public string Key
        {
            get;
        }

        public string Title
        {
            get;
        }

        public bool IsPinned
        {
            get;
        }

        public T Session
        {
            get;
            private set;
        }

        public bool IsRealized => Session != null;
        #endregion

        #region Constructors
        internal TabEntry(string key, string title, bool isPinned, Func<T> factory)
        {
            Key = key;
            Title = title;
            IsPinned = isPinned;
            _factory = factory ?? throw new ArgumentNullException(nameof(factory));
        }

        internal TabEntry(string key, T session)
        {
            Key = key;
            Session = session ?? throw new ArgumentNullException(nameof(session));
            Title = session.Title;
            IsPinned = session.IsPinned;
        }
        #endregion

        #region Methods
        internal T CreateSession() => _factory();

        internal void AttachSession(T session)
        {
            Session = session;
            _factory = null;
        }

        internal void ReleaseFactory() => _factory = null;

        internal void DetachSession() => Session = null;
        #endregion
    }
}

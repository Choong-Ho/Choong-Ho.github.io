namespace IndependentDemo.Core
{
    public sealed class TabEntry<T> where T : class, ITabSession
    {
        #region Properties
        public string Key { get; }

        public T Session { get; }

        public string Title => Session.Title;

        public bool IsPinned => Session.IsPinned;
        #endregion

        #region Constructors
        internal TabEntry(string key, T session)
        {
            Key = key;
            Session = session;
        }
        #endregion
    }
}

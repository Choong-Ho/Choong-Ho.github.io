using IndependentDemo.Foundation;

namespace IndependentDemo.Search
{
    public sealed class StandardData : NotifyPropertyChanged
    {
        private bool _checked = true;

        public StandardData(string name)
        {
            Name = name;
        }

        public string Name
        {
            get;
        }

        public bool Checked
        {
            get => _checked;
            set => SetPropertyChanged(ref _checked, value);
        }
    }
}

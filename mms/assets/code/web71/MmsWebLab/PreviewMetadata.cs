namespace IndependentDemo.Desktop
{
    public sealed class PreviewMetadata
    {
        #region Properties
        public string Key
        {
            get;
        }

        public int Seed
        {
            get;
        }

        public int Count
        {
            get;
        }

        public string[] Values
        {
            get;
        }

        public string Header => $"{Values[0]} / {Values[4]} / {Key}";
        #endregion

        #region Constructors
        public PreviewMetadata(int index)
        {
            Key = $"CDU-{index + 1}";
            Seed = unchecked(38721 + index * 113);
            Count = 640;
            // 검색 조건 메타데이터만 구성한다. 이 단계에서는 맵을 생성하지 않는다.
            Values = new[]
            {
                $"LOT-{1 + index % 12}",
                $"DEV-{1 + index / 12 % 4}",
                $"STEP-{1 + index / 48 % 5}",
                $"EQ-{1 + index / 8 % 3}",
                $"CD-{1 + index / 240 % 3}",
                $"PP-{1 + index / 20 % 6}"};
        }
        #endregion
    }
}

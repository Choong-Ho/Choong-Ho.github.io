namespace IndependentDemo.Foundation
{
    public interface ICreateWindowService
    {
        T CreateService<T>() where T : class;
    }
}

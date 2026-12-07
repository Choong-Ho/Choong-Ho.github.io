using System;
using System.Reactive;
using System.ComponentModel;
using System.Reactive.Linq;
using IndependentDemo.Core;
using System.Threading.Tasks;
using System.Windows.Input;
using ReactiveUI;

namespace IndependentDemo.Foundation
{
    // Command와 구독의 수명을 ViewModel의 수명에 연결한다.
    public abstract class LifetimeViewModel : NotifyPropertyChanged, IDisposable
    {
        #region Fields
        private readonly SynchronousDisposal _disposal = new SynchronousDisposal();
        #endregion

        #region Properties
        protected OwnedSubscriptions Subscriptions
        {
            get;
        } = new OwnedSubscriptions();

        public bool IsDisposed => _disposal.IsStarted;
        #endregion

        #region Methods
        // 생성과 해제 등록을 한 곳에서 처리하여 파생 ViewModel의 중복을 줄인다.
        protected ICommand CreateCommand(Action action, IObservable<bool> canExecute = null, Action<Exception> onError = null)
        {
            EnsureActive();
            return RegisterCommand(ReactiveCommand.Create(action, canExecute), onError);
        }

        protected ICommand CreateCommand<TArg>(Action<TArg> action, IObservable<bool> canExecute = null, Action<Exception> onError = null)
        {
            EnsureActive();
            return RegisterCommand(ReactiveCommand.Create<TArg>(action, canExecute), onError);
        }

        // 비동기 작업은 async void Action으로 만들지 않고 Task 기반 Command를 사용한다.
        protected ICommand CreateAsyncCommand(Func<Task> action, IObservable<bool> canExecute = null, Action<Exception> onError = null)
        {
            EnsureActive();
            return RegisterCommand(ReactiveCommand.CreateFromTask(action, canExecute), onError);
        }

        protected ICommand CreateAsyncCommand<TArg>(Func<TArg, Task> action, IObservable<bool> canExecute = null, Action<Exception> onError = null)
        {
            EnsureActive();
            return RegisterCommand(ReactiveCommand.CreateFromTask<TArg>(action, canExecute), onError);
        }

        // 기존 상태 통지를 Command 실행 가능 조건으로 사용한다.
        // 중복 상태 저장 없이 조건 변경만 통지하며 구독 수명은 등록한 Command에 속한다.
        protected IObservable<bool> ObserveAvailability(string propertyName, Func<bool> predicate) =>
            Observable.FromEventPattern<PropertyChangedEventHandler, PropertyChangedEventArgs>(
                handler => PropertyChanged += handler, handler => PropertyChanged -= handler)
                .Where(change => change.EventArgs.PropertyName == propertyName)
                .Select(_ => predicate())
                .StartWith(predicate())
                .DistinctUntilChanged();

        private void EnsureActive()
        {
            if (IsDisposed)
            {
                throw new ObjectDisposedException(GetType().Name);
            }
        }

        private ICommand RegisterCommand<TArg>(ReactiveCommand<TArg, Unit> command, Action<Exception> onError)
        {
            Subscriptions.Add(command);
            // 호출자가 정의한 오류 처리만 연결한다. 오류를 임의로 무시하지 않는다.
            Subscriptions.Add(command.ThrownExceptions.Subscribe(error =>
            {
                Console.Error.WriteLine(error);
                onError?.Invoke(error);
            }));
            return command;
        }

        public void Dispose() => _disposal.Run(DisposeCore);

        protected Task DisposeAndWaitAsync() => _disposal.RunAsync(DisposeCore);

        private void DisposeCore() =>
            ResourceCleanup.RunAll(Subscriptions.Dispose, DisposeManagedObjects, ClearPropertyChangedHandlers);

        protected virtual void DisposeManagedObjects()
        {
        }
        #endregion
    }
}

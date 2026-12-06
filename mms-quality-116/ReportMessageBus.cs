using System;
using System.Collections.Generic;
using System.Reactive.Concurrency;
using IndependentDemo.Core;
using ReactiveUI;

namespace IndependentDemo.Desktop
{
    // Report 소유의 동기 UI 메시지 계약. ReactiveUI의 타입별 채널은 유지한다.
    // 같은 타입의 재진입은 현재 발행을 완료한 뒤 처리하여 Rx ObserveOn 큐에
    // 오류가 늦게 남지 않게 한다. 다른 타입의 동기 요청/응답은 유지한다.
    public sealed class ReportMessageBus
    {
        #region Fields
        private readonly IMessageBus _bus = new MessageBus();
        private readonly Dictionary<Type, object> _channels = new Dictionary<Type, object>();
        #endregion
        #region Methods
        public IDisposable Subscribe<T>(Action<T> receive) => GetChannel<T>().Subscribe(receive);

        public void SendMessage<T>(T message) => GetChannel<T>().Send(message);

        private Channel<T> GetChannel<T>()
        {
            if (_channels.TryGetValue(typeof(T), out var existing))
            {
                return (Channel<T>)existing;
            }

            _bus.RegisterScheduler<T>(ImmediateScheduler.Instance);
            var channel = new Channel<T>(_bus);
            _channels.Add(typeof(T), channel);
            return channel;
        }
        #endregion

        private sealed class Channel<T>
        {
            private readonly IMessageBus _bus;
            private bool _sending;
            private Queue<T> _pending;
            private List<Exception> _errors;

            public Channel(IMessageBus bus)
            {
                _bus = bus;
            }

            public IDisposable Subscribe(Action<T> receive)
            {
                if (receive == null)
                {
                    throw new ArgumentNullException(nameof(receive));
                }

                return _bus.Listen<T>().Subscribe(message =>
                {
                    try
                    {
                        receive(message);
                    }
                    catch (Exception error)
                    {
                        if (!_sending)
                        {
                            throw;
                        }

                        (_errors ??= new List<Exception>()).Add(error);
                    }
                });
            }

            public void Send(T message)
            {
                if (_sending)
                {
                    (_pending ??= new Queue<T>()).Enqueue(message);
                    return;
                }

                _sending = true;
                List<Exception> errors;
                try
                {
                    do
                    {
                        try
                        {
                            _bus.SendMessage(message);
                        }
                        catch (Exception error)
                        {
                            (_errors ??= new List<Exception>()).Add(error);
                        }

                        if (_pending == null || _pending.Count == 0)
                        {
                            break;
                        }

                        message = _pending.Dequeue();
                    } while (true);

                    errors = _errors;
                }
                finally
                {
                    _pending = null;
                    _errors = null;
                    _sending = false;
                }

                ResourceCleanup.RethrowFailures(errors);
            }
        }
    }
}

using System;
using System.Collections.Generic;
using System.Reactive.Concurrency;
using IndependentDemo.Core;
using ReactiveUI;

namespace IndependentDemo.Desktop
{
    // Report 소유의 동기 UI 메시지 계약. ReactiveUI 타입별 채널은 유지한다.
    // 현재 메시지를 완료한 뒤 동일 타입의 재진입을 처리한다.
    public sealed class ReportMessageBus : IDisposable
    {
        #region Fields
        private readonly IMessageBus _bus = new MessageBus();
        private readonly Dictionary<Type, object> _channels = new Dictionary<Type, object>();
        private HashSet<Subscription> _subscriptions = new HashSet<Subscription>();
        private bool _disposed;
        #endregion

        #region Properties
        public int ActiveSubscriptionCount => _subscriptions?.Count ?? 0;
        #endregion

        #region Methods
        public IDisposable Subscribe<T>(Action<T> receive)
        {
            EnsureActive();
            ArgumentNullException.ThrowIfNull(receive);
            return GetChannel<T>().Subscribe(receive);
        }

        public void SendMessage<T>(T message)
        {
            EnsureActive();
            GetChannel<T>().Send(message);
        }

        private void EnsureActive()
        {
            if (_disposed)
            {
                throw new ObjectDisposedException(nameof(ReportMessageBus));
            }
        }

        private Channel<T> GetChannel<T>()
        {
            if (_channels.TryGetValue(typeof(T), out var existing))
            {
                return (Channel<T>)existing;
            }

            _bus.RegisterScheduler<T>(ImmediateScheduler.Instance);
            var channel = new Channel<T>(this);
            _channels.Add(typeof(T), channel);
            return channel;
        }

        public void Dispose()
        {
            if (_disposed)
            {
                return;
            }

            // 폐기 시작을 먼저 게시한다. 현재 발행의 나머지 구독자와
            // 대기 메시지는 실행하지 않으며 기존 오류는 발행자에게 전달한다.
            _disposed = true;
            var subscriptions = _subscriptions;
            _subscriptions = null;
            _channels.Clear();
            ResourceCleanup.DisposeAll(subscriptions);
        }
        #endregion

        private sealed class Subscription : IDisposable
        {
            private ReportMessageBus _owner;
            private IDisposable _inner;

            public Subscription(ReportMessageBus owner)
            {
                _owner = owner;
            }

            public bool IsActive => _owner != null && !_owner._disposed;

            public void Attach(IDisposable inner)
            {
                _inner = inner;
            }

            public void Dispose()
            {
                var owner = _owner;
                if (owner == null)
                {
                    return;
                }

                // Rx 발행 중에는 이전 observer snapshot이 남을 수 있으므로
                // 실제 구독 해제 호출보다 먼저 이 구독을 비활성화한다.
                _owner = null;
                owner._subscriptions?.Remove(this);
                var inner = _inner;
                _inner = null;
                inner?.Dispose();
            }
        }

        private sealed class Channel<T>
        {
            private readonly ReportMessageBus _owner;
            private bool _sending;
            private Queue<T> _pending;
            private List<Exception> _errors;

            public Channel(ReportMessageBus owner)
            {
                _owner = owner;
            }

            public IDisposable Subscribe(Action<T> receive)
            {
                var subscription = new Subscription(_owner);
                _owner._subscriptions.Add(subscription);
                try
                {
                    subscription.Attach(_owner._bus.Listen<T>().Subscribe(message =>
                    {
                        if (!subscription.IsActive)
                        {
                            return;
                        }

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
                    }));
                    return subscription;
                }
                catch
                {
                    subscription.Dispose();
                    throw;
                }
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
                            _owner._bus.SendMessage(message);
                        }
                        catch (Exception error)
                        {
                            (_errors ??= new List<Exception>()).Add(error);
                        }

                        if (_owner._disposed || _pending == null || _pending.Count == 0)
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

"""Thread-safe I/O bridge between the CPU thread and the GUI thread.

The CPU thread reads from input_q (blocking on INPUT) and pushes to
output_q (on OUTPUT). The GUI thread does the opposite.
"""

# `queue` is Python's standard-library module of thread-safe queues.
# Java equivalent: java.util.concurrent (BlockingQueue, etc.).
import queue
# `Optional[X]` is the type hint for "X or None". Java equivalent: Optional<X>
# or simply a nullable reference.
from typing import Optional


class IOBus:
    def __init__(self) -> None:
        # `queue.Queue[int]` is a thread-safe FIFO queue. Java equivalent:
        # `LinkedBlockingQueue<Integer>` — supports `put`, `take`, `poll`, etc.
        # The `[int]` is a generic type parameter (Python's PEP 585 syntax).
        self.input_q: queue.Queue[int] = queue.Queue()
        self.output_q: queue.Queue[int] = queue.Queue()

    def push_input(self, value: int) -> None:
        """Called by the GUI when the user provides a number."""
        # `int(value)` coerces whatever the GUI passed (could be a string from
        # a text field) into a Python int. Java equivalent: Integer.parseInt
        # (or already an int — int(int) is a no-op).
        # `q.put(x)` enqueues; this never blocks because the queue is unbounded.
        self.input_q.put(int(value))

    def get_output_nowait(self) -> Optional[int]:
        """Called by the GUI to drain pending OUTPUT values. Returns None if empty."""
        # `try / except` is Python's `try / catch`. The mapping is:
        #   try:                    try {
        #       return q.get_nowait()       return q.poll();
        #   except queue.Empty:     } catch (NoSuchElementException e) {
        #       return None                 return null;
        #                           }
        # `get_nowait()` is non-blocking — raises queue.Empty if no element.
        # Compare to BlockingQueue.poll() in Java which returns null instead.
        try:
            return self.output_q.get_nowait()
        except queue.Empty:
            return None

    def clear(self) -> None:
        # `with q.mutex:` acquires the queue's internal lock. The `with`
        # statement is Python's try-with-resources / try-finally combo:
        # `__enter__` runs at the top, `__exit__` runs no matter how we exit.
        # Here it's like Java's `synchronized(q.mutex) { ... }`.
        # `q.queue` is the underlying deque; clearing it under the lock drops
        # every element atomically (no consumer/producer can see a half-state).
        with self.input_q.mutex:
            self.input_q.queue.clear()
        with self.output_q.mutex:
            self.output_q.queue.clear()

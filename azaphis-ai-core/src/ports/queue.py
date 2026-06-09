from abc import ABC, abstractmethod

from src.domain.models import Song


class JobQueuePort(ABC):
    """
    Outbound port defining the contract for message brokering and background job queuing.

    This interface decouples the core domain from specific message queue infrastructures
    (e.g., Redis, RabbitMQ, SQS). It ensures that long-running tasks, such as Virtual
    Symphony (VS) audio separation, can be offloaded to background AI workers asynchronously
    without blocking the main application event loop.
    """

    @abstractmethod
    def enqueue_vs_generation(self, song: Song) -> bool:
        """
        Publishes a song entity to the processing queue to trigger Virtual Symphony (VS) generation by the Worker.

        Args:
            song (Song): The domain entity containing the necessary metadata and audio references for processing.

        Returns:
            bool: True if the job was successfully published to the message broker; False otherwise.
        """
        pass

from abc import ABC, abstractmethod


class PdfGeneratorPort(ABC):
    """
    Outbound port defining the contract for PDF generation services.
    """

    @abstractmethod
    def generate_from_url(self, url: str) -> bytes:
        """
        Generates a PDF document in-memory from a given URL.

        Args:
            url (str): The source URL to generate the PDF from.

        Returns:
            bytes: The raw PDF data.
        """
        pass

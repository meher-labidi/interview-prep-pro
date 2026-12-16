class LLMError(Exception):
    """An error whose message is safe and useful to show to the user."""


class CVError(Exception):
    """The uploaded CV could not be read."""

"""Exception types shared across FileePy."""

class FileePyError(Exception):
    """Base class for all FileePy errors."""


class MissingDependency(FileePyError):
    """A required third-party Python package or external tool is missing."""

    def __init__(self, what: str, hint: str = ""):
        self.what = what
        self.hint = hint
        msg = f"Missing dependency: {what}"
        if hint:
            msg += f". {hint}"
        super().__init__(msg)


class UnsupportedConversion(FileePyError):
    """No converter route exists between the source and target formats."""


class ConversionError(FileePyError):
    """A converter failed while processing a file."""


class InvalidInput(FileePyError):
    """The input file is malformed or not in the expected format."""

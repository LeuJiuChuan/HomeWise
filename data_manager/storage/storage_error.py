class StorageError(Exception):
    """The Supabase database could not be reached or could not answer.

    Raised by store methods that return data (e.g. reading past searches or an account),
    so callers can tell "nothing saved" apart from "could not check". The message is
    written for the user and can be shown as-is.
    """

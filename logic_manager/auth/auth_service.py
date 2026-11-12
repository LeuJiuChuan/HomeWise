from typing import Optional

from data_manager.storage import StorageError
from data_manager.users import User, UserStore
from logic_manager.auth.account_rules import AccountRules
from logic_manager.auth.login_limiter import LoginLimiter
from logic_manager.auth.password_hasher import PasswordHasher


class AuthService:
    """Registers, logs in and manages accounts.

    Association: it uses a UserStore it is given (Supabase) but does not own it.
    If the database cannot be reached, every method returns that as its error message.
    Composition: it creates and owns its PasswordHasher, AccountRules and LoginLimiter
    (unless tests pass their own).
    """

    def __init__(self, store: UserStore, hasher: Optional[PasswordHasher] = None,
                 rules: Optional[AccountRules] = None, limiter: Optional[LoginLimiter] = None):
        self._store = store
        self._hasher = hasher or PasswordHasher()
        self._rules = rules or AccountRules()
        self._limiter = limiter or LoginLimiter()

    @property
    def rules(self) -> AccountRules:
        return self._rules

    # ------------------------------------------------------------ sign up / log in ---

    def register(self, username: str, password: str) -> tuple[Optional[User], Optional[str]]:
        """Create an account. Returns (user, None) or (None, error)."""
        error = self.check_new_account(username, password)
        if error:
            return None, error
        salt = self._hasher.new_salt()
        user = User(username.lower(), self._hasher.hash(password, salt), salt)
        error = self._store.add(user)
        return (None, error) if error else (user, None)

    def check_new_account(self, username: str, password: str) -> Optional[str]:
        """Account rules, checked here too so the web form cannot skip them."""
        return self._rules.username_problem(username) or self._rules.password_problem(password)

    def check_username(self, username: str) -> Optional[str]:
        return self._rules.username_problem(username)

    def login(self, username: str, password: str) -> tuple[Optional[User], Optional[str]]:
        """Check a log in. Returns (user, None) or (None, error). Locks after repeated failures."""
        key = (username or "").lower()
        locked = self._locked_message(key)
        if locked:
            return None, locked
        try:
            user = self._verified_user(key, password)
        except StorageError as error:
            return None, str(error)   # database down: not the user's fault, so no failed attempt
        if user is None:
            if self._limiter.record_failure(key) == 0:
                return None, self._locked_message(key)
            # same message either way, so nobody can find out which usernames exist
            return None, "Incorrect username or password."
        self._limiter.record_success(key)
        return user, None

    # ------------------------------------------------------------ account settings ---

    def change_password(self, username: str, current_password: str, new_password: str) -> Optional[str]:
        """Change a password after checking the current one. Returns an error or None."""
        key = (username or "").lower()
        locked = self._locked_message(key)
        if locked:
            return locked
        try:
            user = self._verified_user(key, current_password)
        except StorageError as error:
            return str(error)
        if user is None:
            if self._limiter.record_failure(key) == 0:
                return self._locked_message(key)
            return "Current password is incorrect."
        self._limiter.record_success(key)
        problem = self._rules.password_problem(new_password)
        if problem:
            return problem
        if new_password == current_password:
            return "New password must be different from the current one."
        salt = self._hasher.new_salt()
        updated = User(user.username, self._hasher.hash(new_password, salt), salt, user.created, user.searches)
        return self._store.update(updated)

    def delete_account(self, username: str, password: str) -> Optional[str]:
        """Delete an account after checking its password. Returns an error or None."""
        key = (username or "").lower()
        locked = self._locked_message(key)
        if locked:
            return locked
        try:
            user = self._verified_user(key, password)
        except StorageError as error:
            return str(error)
        if user is None:
            if self._limiter.record_failure(key) == 0:
                return self._locked_message(key)
            return "Password is incorrect."
        self._limiter.record_success(key)
        return self._store.delete(key)

    # ------------------------------------------------------------ helpers ---

    def _verified_user(self, username: str, password: str) -> Optional[User]:
        user = self._store.get(username)
        if user is None or not self._hasher.verify(password or "", user.salt, user.password_hash):
            return None
        return user

    def _locked_message(self, username: str) -> Optional[str]:
        seconds = self._limiter.seconds_locked(username)
        if seconds:
            return f"Too many failed attempts. Try again in {seconds} seconds."
        return None

"""Changes to the account once signed in: a new password, a new authenticator, new recovery codes
and a new recovery key, each asking for the password and a code again, as Preferences › Account
makes them (docs/architecture/sign-in/account.md#recovery), and the authenticator's code confirming
Delete Everything. A new password only wraps the data key again;
a new recovery key makes a new one, and the secrets are sealed again with it."""

from __future__ import annotations

import base64
from typing import Any

from . import keys, totp
from .stored import AccountError, Stored, _b64, _password


class Changes(Stored):
    def _confirmed(self, password: str, code: str) -> tuple[bytes, dict[str, Any]] | None:
        """The password and a code again: the password's key and the account with the code used
        up, not yet written; None if either is wrong."""
        data = self.data()
        if data is None or "totp" not in data:
            return None
        passed = self._checked(data, password, code)
        if passed is None:
            return None
        key, data, _ = passed
        return key, data

    def confirm(self, password: str, code: str) -> bool:
        """The password and a code again, for a change kept beside the sign-in (a new API token),
        the code used up. False if either is wrong."""
        with self._lock:
            confirmed = self._confirmed(password, code)
            if confirmed is None:
                return False
            self._write(confirmed[1])
            return True

    def change_password(self, password: str, code: str, new_password: str) -> bool:
        """A new password, given the old one and a code again: the data key is wrapped for it,
        and the secrets aren't touched. False if the password or code is wrong."""
        with self._lock:
            _password(new_password)
            confirmed = self._confirmed(password, code)
            if confirmed is None:
                return False
            key, data = confirmed
            data_key = keys.unwrap(key, data["data_key"]["password"])
            stored, new_key = keys.hash_password(new_password)
            wrapped = {**data["data_key"], "password": keys.wrap(new_key, data_key)}
            self._write({**data, "password": stored, "data_key": wrapped})
            self.data_key = data_key
            return True

    def begin_authenticator(self, password: str, code: str) -> dict[str, str] | None:
        """A new authenticator's seed to add to the app, given the password and a code from the
        old one or a recovery code: its `otpauth://` link and the key as text. The old one works
        until `finish_authenticator`. None if the password or code is wrong."""
        with self._lock:
            confirmed = self._confirmed(password, code)
            if confirmed is None:
                return None
            _, data = confirmed
            self._write(data)
            self.replacing = totp.new_seed()
            return {
                "link": totp.link(self.replacing, data["username"]),
                "key": totp.as_text(self.replacing),
            }

    def finish_authenticator(self, code: str) -> list[str] | None:
        """The code from the app confirms the new seed was added: it replaces the old one, with
        new recovery codes, shown once. None if the code is wrong, a wrong try."""
        with self._lock:
            seed = self.replacing
            data = self.data()
            if seed is None or data is None:
                raise AccountError("Start again: enter the password and a code")
            found = totp.matching_step(seed, code, -1)
            if found is None:
                return None
            codes, stored_codes = keys.new_recovery_codes()
            the_totp = {"seed": _b64(seed), "last_step": found}
            self._write({**data, "totp": the_totp, "recovery_codes": stored_codes})
            self.replacing = None
            return codes

    def new_recovery_codes(self, password: str, code: str) -> list[str] | None:
        """Ten new recovery codes in place of those left, shown once. None if the password or
        code is wrong."""
        with self._lock:
            confirmed = self._confirmed(password, code)
            if confirmed is None:
                return None
            _, data = confirmed
            codes, stored_codes = keys.new_recovery_codes()
            self._write({**data, "recovery_codes": stored_codes})
            return codes

    def new_recovery_key(self, password: str, code: str) -> str | None:
        """A new recovery key, shown once, with a new data key wrapped for it and the password,
        and the secrets sealed again with that: the old key, a key file's or one with an old copy
        of `account.json`, opens nothing. None if the password or code is wrong."""
        with self._lock:
            confirmed = self._confirmed(password, code)
            if confirmed is None:
                return None
            key, data = confirmed
            old_key = keys.unwrap(key, data["data_key"]["password"])
            data_key = keys.new_data_key()
            recovery_key = keys.new_recovery_key()
            wrapped = {
                "password": keys.wrap(key, data_key),
                "recovery": keys.wrap(keys.recovery_key_wrap(recovery_key), data_key),
            }
            # The secrets first: if sealing them fails, the account still has the old key.
            for reseal in list(self.resealing):
                reseal(old_key, data_key)
            self._write({**data, "data_key": wrapped})
            self.data_key = data_key
            return recovery_key

    def confirms(self, code: str) -> bool:
        """Whether `code` is the authenticator's now (a step either side), confirming Delete
        Everything for a browser already signed in
        (docs/library/sharing/defaults.md#delete-everything). It isn't used up, as a sign-in's is:
        it lets nobody in, and the session is already the user's. A recovery code doesn't do."""
        with self._lock:
            data = self.data()
            if data is None or "totp" not in data:
                return False
            seed = base64.b64decode(data["totp"]["seed"])
            return totp.matching_step(seed, code, -1) is not None

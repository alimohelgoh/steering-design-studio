"""Licence verification.

A licence is a JSON document signed with the vendor's Ed25519 private key.
The application holds only the public key, so licences cannot be created or
altered without the private key (kept by the vendor, never shipped).

Key text format:   SDS1.<base64url(payload)>.<base64url(signature)>
Licence file:      the key text between BEGIN/END lines (``.sdslic``)

Payload fields
  id        licence number            edition   Professional | Academic | Trial
  name      licensee (person)         org       organisation
  email     contact (optional)        machine   machine ID, or "*" for any computer
  issued    YYYY-MM-DD                expires   YYYY-MM-DD or null (perpetual)
"""
from __future__ import annotations

import base64
import datetime as dt
import hashlib
import json
import os
import platform
import sys
import uuid
from dataclasses import dataclass, field

from cryptography.exceptions import InvalidSignature
from cryptography.hazmat.primitives.asymmetric.ed25519 import Ed25519PublicKey

PUBLIC_KEY_HEX = "b2e62468dca59662631008df917ab1c558d4904a9ed0b6d2065b08f81926a77a"
PREFIX = "SDS1"
BEGIN = "-----BEGIN STEERING DESIGN STUDIO LICENSE-----"
END = "-----END STEERING DESIGN STUDIO LICENSE-----"
EDITIONS = ("Professional", "Academic", "Trial")
WARN_DAYS = 14


class LicenseError(Exception):
    """Raised with a message that can be shown to the user."""


@dataclass
class License:
    id: str
    edition: str
    name: str
    org: str = ""
    email: str = ""
    machine: str = "*"
    issued: str = ""
    expires: str | None = None
    raw: str = field(default="", repr=False)

    @property
    def expiry_date(self) -> dt.date | None:
        return dt.date.fromisoformat(self.expires) if self.expires else None

    def days_left(self, today: dt.date | None = None) -> int | None:
        if not self.expires:
            return None
        return (self.expiry_date - (today or dt.date.today())).days

    @property
    def licensee(self) -> str:
        return f"{self.name}, {self.org}" if self.org else self.name

    @property
    def stamp(self) -> str:
        """Short diagonal stamp for report pages."""
        return {"Trial": "EVALUATION COPY", "Academic": "ACADEMIC USE"}.get(self.edition, "")

    @property
    def watermark(self) -> str:
        if self.edition == "Trial":
            return "Evaluation copy. Not for design release."
        if self.edition == "Academic":
            return "Academic licence. Not for commercial use."
        return ""


# ----------------------------------------------------------------- machine ID
def _raw_machine_key() -> str:
    if sys.platform == "win32":
        try:
            import winreg
            with winreg.OpenKey(winreg.HKEY_LOCAL_MACHINE, r"SOFTWARE\Microsoft\Cryptography", 0,
                                winreg.KEY_READ | getattr(winreg, "KEY_WOW64_64KEY", 0)) as k:
                return str(winreg.QueryValueEx(k, "MachineGuid")[0])
        except OSError:
            pass
    for p in ("/etc/machine-id", "/var/lib/dbus/machine-id"):
        try:
            with open(p, encoding="ascii") as fh:
                v = fh.read().strip()
                if v:
                    return v
        except OSError:
            pass
    return f"{uuid.getnode():012x}-{platform.node()}"


def machine_id() -> str:
    """Stable identifier of this computer, e.g. 7Q2M-K4XD-9PRT-B3HV."""
    digest = hashlib.sha256(b"SDS-machine|" + _raw_machine_key().encode()).digest()
    code = base64.b32encode(digest).decode().rstrip("=")[:16]
    return "-".join(code[i:i + 4] for i in range(0, 16, 4))


# ------------------------------------------------------------------- encoding
def _b64d(s: str) -> bytes:
    return base64.urlsafe_b64decode(s + "=" * (-len(s) % 4))


def b64e(b: bytes) -> str:
    return base64.urlsafe_b64encode(b).decode().rstrip("=")


def canonical(payload: dict) -> bytes:
    return json.dumps(payload, sort_keys=True, separators=(",", ":"), ensure_ascii=False).encode()


def extract_key(text: str) -> str:
    """Accept a bare key or the contents of a licence file."""
    lines = [ln.strip() for ln in text.strip().splitlines()]
    lines = [ln for ln in lines if ln and ln not in (BEGIN, END) and not ln.startswith("#")]
    return "".join(lines).replace(" ", "")


def parse(text: str, public_key_hex: str = PUBLIC_KEY_HEX) -> License:
    """Verify the signature and return the licence. Raises LicenseError."""
    key = extract_key(text)
    parts = key.split(".")
    if len(parts) != 3 or parts[0] != PREFIX:
        raise LicenseError("This is not a Steering Design Studio licence key.")
    try:
        payload_b, sig = _b64d(parts[1]), _b64d(parts[2])
    except (ValueError, TypeError) as e:
        raise LicenseError("The licence key is damaged. Copy it again from the licence e-mail or file.") from e
    try:
        Ed25519PublicKey.from_public_bytes(bytes.fromhex(public_key_hex)).verify(sig, payload_b)
    except InvalidSignature as e:
        raise LicenseError("The licence key is not valid. It has been altered or was not issued for "
                           "this product.") from e
    try:
        p = json.loads(payload_b)
        lic = License(id=str(p["id"]), edition=str(p["edition"]), name=str(p["name"]),
                      org=str(p.get("org", "")), email=str(p.get("email", "")),
                      machine=str(p.get("machine", "*")), issued=str(p.get("issued", "")),
                      expires=p.get("expires"), raw=key)
    except (ValueError, KeyError, TypeError) as e:
        raise LicenseError("The licence key content could not be read.") from e
    if lic.edition not in EDITIONS:
        raise LicenseError(f"Unknown licence edition '{lic.edition}'.")
    return lic


def check(lic: License, today: dt.date | None = None, this_machine: str | None = None) -> None:
    """Raise LicenseError if the licence cannot be used on this computer today."""
    today = today or dt.date.today()
    if lic.machine != "*" and lic.machine.upper() != (this_machine or machine_id()).upper():
        raise LicenseError(f"Licence {lic.id} is registered to computer {lic.machine}. "
                           f"This computer is {this_machine or machine_id()}.")
    if lic.issued:
        try:
            if dt.date.fromisoformat(lic.issued) > today + dt.timedelta(days=1):
                raise LicenseError("The licence is not valid yet. Check the computer's date.")
        except ValueError as e:
            raise LicenseError("The licence issue date could not be read.") from e
    if lic.expires and lic.expiry_date < today:
        raise LicenseError(f"Licence {lic.id} expired on {lic.expires}.")


def to_file_text(key: str) -> str:
    key = extract_key(key)
    body = "\n".join(key[i:i + 64] for i in range(0, len(key), 64))
    return f"{BEGIN}\n{body}\n{END}\n"


# ------------------------------------------------------------------ storage
def user_dir() -> str:
    base = os.environ.get("APPDATA") or os.path.join(os.path.expanduser("~"), ".config")
    d = os.path.join(base, "SteeringDesignStudio")
    os.makedirs(d, exist_ok=True)
    return d


def user_license_path() -> str:
    return os.path.join(user_dir(), "license.sdslic")


def site_license_path() -> str:
    """A licence placed next to the executable applies to every user of the computer."""
    base = os.path.dirname(sys.executable) if getattr(sys, "frozen", False) else \
        os.path.abspath(os.path.join(os.path.dirname(__file__), "..", "..", ".."))
    return os.path.join(base, "license.sdslic")


def _guard_path() -> str:
    return os.path.join(user_dir(), "lg.dat")


def clock_guard(today: dt.date | None = None) -> None:
    """Detect the system date being set back to extend a time-limited licence."""
    today = today or dt.date.today()
    p = _guard_path()
    last = None
    try:
        with open(p, encoding="ascii") as fh:
            stamp, check_ = fh.read().strip().split("|")
            if hashlib.sha256(f"sds|{stamp}".encode()).hexdigest()[:16] == check_:
                last = dt.date.fromisoformat(stamp)
    except (OSError, ValueError):
        pass
    if last and today < last - dt.timedelta(days=1):
        raise LicenseError(f"The computer's date ({today}) is earlier than the last time the program "
                           f"was used ({last}). Correct the date and time, then start again.")
    if last is None or today > last:
        try:
            with open(p, "w", encoding="ascii") as fh:
                s = today.isoformat()
                fh.write(f"{s}|{hashlib.sha256(f'sds|{s}'.encode()).hexdigest()[:16]}")
        except OSError:
            pass


def install(text: str) -> License:
    """Verify and store a licence for the current user."""
    lic = parse(text)
    check(lic)
    with open(user_license_path(), "w", encoding="ascii") as fh:
        fh.write(to_file_text(lic.raw))
    return lic


def remove_user_license() -> None:
    try:
        os.remove(user_license_path())
    except FileNotFoundError:
        pass


def current() -> tuple[License | None, str]:
    """Return (licence, problem). Licence is None if the program may not run."""
    problems = []
    for p in (user_license_path(), site_license_path()):
        if not os.path.exists(p):
            continue
        try:
            with open(p, encoding="ascii", errors="replace") as fh:
                lic = parse(fh.read())
            check(lic)
            clock_guard()
            return lic, ""
        except LicenseError as e:
            problems.append(str(e))
    return None, problems[0] if problems else "No licence is installed on this computer."

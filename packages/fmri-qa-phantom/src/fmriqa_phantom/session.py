"""One simulated session as a flat set of settings, for the command and the page.

`SessionSettings` names everything a user may choose, in the units they think
in. `LIMITS` bounds the numbers, `PRESETS` lists ready-made faults, and
`settings_from_dict` reads settings back from a `ground-truth.json`.
"""

import math
from collections.abc import Mapping
from dataclasses import asdict, dataclass, fields, replace

from mrqa_phantom_kit.coil import HeadCoil

from .protocol import PROTOCOLS, InvalidSettingError, Protocol, check_range
from .simulate import Phantom, Scanner

__all__ = [
    "LIMITS",
    "PRESETS",
    "Preset",
    "SessionSettings",
    "settings_from_dict",
]

#: Field strengths a session can have. The first-birn echo time depends on it.
FIELD_STRENGTHS_T = (1.5, 3.0)
#: The first-birn echo time at 1.5 T. Everything else uses 30 ms.
_FIRST_BIRN_TE_1P5T_MS = 40.0

#: Inclusive limits of the numeric settings.
LIMITS: dict[str, tuple[float, float]] = {
    "volumes": (2, 400),
    "diameter_mm": (50.0, 215.0),
    "t1_ms": (50.0, 5000.0),
    "t2star_ms": (5.0, 1000.0),
    "snr": (5.0, 10_000.0),
    "instability_pct": (0.0, 5.0),
    "drift_pct": (-20.0, 20.0),
    "ghost_pct": (0.0, 30.0),
    "coil_correction_pct": (0.0, 100.0),
    "shift_mm": (-20.0, 20.0),
    "spikes": (0, 20),
    "seed": (0, 2**31 - 1),
}


@dataclass(frozen=True, slots=True)
class SessionSettings:
    """What to simulate. The defaults are a healthy 3 T scanner.

    `Phantom` and `Scanner` describe the settings they share with this class.

    Parameters
    ----------
    protocol : str
        A key of `PROTOCOLS`.
    field_t : float
        1.5 or 3. The sidecars record it, and first-birn sets its TE by it.
    volumes : int
        Volumes in each run.

    Raises
    ------
    InvalidSettingError
        If a value is out of range, or there are more spikes than volumes.
    """

    protocol: str = "fbirn"
    field_t: float = 3.0
    volumes: int = 200
    diameter_mm: float = 175.0
    t1_ms: float = 1350.0
    t2star_ms: float = 60.0
    snr: float = 450.0
    instability_pct: float = 0.075
    drift_pct: float = 0.3
    ghost_pct: float = 1.0
    coil: HeadCoil = "uniform"
    coil_correction_pct: float = 0.0
    shift_mm: float = 0.0
    spikes: int = 0
    seed: int = 0

    def __post_init__(self) -> None:
        """Reject settings that cannot be simulated."""
        if self.protocol not in PROTOCOLS:
            names = " or ".join(PROTOCOLS)
            raise InvalidSettingError("protocol", self.protocol, names)
        if self.field_t not in FIELD_STRENGTHS_T:
            raise InvalidSettingError("field_t", self.field_t, "1.5 or 3")
        for name, (low, high) in LIMITS.items():
            check_range(name, getattr(self, name), low, high)
        if self.spikes > self.volumes:
            raise InvalidSettingError(
                "spikes", self.spikes, f"at most the {self.volumes} volumes"
            )

    def acquisition(self) -> Protocol:
        """Return the protocol with this session's run length and echo time."""
        chosen = PROTOCOLS[self.protocol]
        runs = tuple(replace(run, volumes=self.volumes) for run in chosen.runs)
        low_field = self.protocol == "first-birn" and self.field_t < 3.0
        te_ms = _FIRST_BIRN_TE_1P5T_MS if low_field else chosen.te_ms
        return replace(chosen, runs=runs, te_ms=te_ms)

    def phantom(self) -> Phantom:
        """Return the phantom's part of the settings."""
        return Phantom(self.diameter_mm, self.t1_ms, self.t2star_ms)

    def scanner(self) -> Scanner:
        """Return the scanner's part of the settings."""
        return Scanner(**{f.name: getattr(self, f.name) for f in fields(Scanner)})


def _coerce(name: str, value: object, default: object) -> object:
    """Return a JSON value as the type of the setting's default."""
    if isinstance(default, str):
        if isinstance(value, str):
            return value
        raise InvalidSettingError(name, value, "text")
    if isinstance(value, bool) or not isinstance(value, int | float):
        raise InvalidSettingError(name, value, "a number")
    if isinstance(default, int):
        if not math.isfinite(value) or value != int(value):
            raise InvalidSettingError(name, value, "a whole number")
        return int(value)
    return float(value)


def settings_from_dict(raw: Mapping[str, object]) -> SessionSettings:
    """Build settings from `asdict(settings)` or its JSON; absent ones default.

    Raises
    ------
    InvalidSettingError
        For an unknown name, a wrong type or a value out of range.
    """
    defaults = asdict(SessionSettings())
    for name in raw:
        if name not in defaults:
            raise InvalidSettingError("settings", name, "names this version knows")
    values = {name: _coerce(name, v, defaults[name]) for name, v in raw.items()}
    # `_coerce` matched each value to its field's type.
    return SessionSettings(**values)  # type: ignore[arg-type]


@dataclass(frozen=True, slots=True)
class Preset:
    """A named set of changes to the default `SessionSettings`."""

    key: str
    label: str
    note: str  # what it does, in a sentence
    settings: Mapping[str, float | str]


PRESETS: tuple[Preset, ...] = (
    Preset("healthy", "Healthy scanner", "A stable 3 T scanner.", {}),
    Preset(
        "noise",
        "Low SNR",
        "Thermal noise three times the usual, as from a failing coil element.",
        {"snr": 150.0},
    ),
    Preset(
        "instability",
        "Unstable gain",
        "The signal jumps by 0.4% from volume to volume, everywhere at once.",
        {"instability_pct": 0.4},
    ),
    Preset(
        "drift",
        "Signal drift",
        "The signal rises by 3% over each run.",
        {"drift_pct": 3.0},
    ),
    Preset(
        "array",
        "32-channel coil, uncorrected",
        "The edge of the phantom is three times as bright as the middle.",
        {"coil": "32-channel"},
    ),
    Preset(
        "array-corrected",
        "32-channel coil, corrected",
        "The scanner evens out the signal, so the noise is strongest in the middle.",
        {"coil": "32-channel", "coil_correction_pct": 100.0},
    ),
    Preset(
        "ghosting",
        "Ghosting",
        "A ghost 6% as bright as the phantom, half a field of view away.",
        {"ghost_pct": 6.0},
    ),
    Preset(
        "shift",
        "Frequency drift",
        "The phantom slides 2 mm along the phase-encode axis over each run.",
        {"shift_mm": 2.0},
    ),
    Preset(
        "spikes",
        "RF spikes",
        "Stripes cross the middle slice in three volumes of each run.",
        {"spikes": 3},
    ),
)

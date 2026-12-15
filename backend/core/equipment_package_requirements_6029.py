"""Controlled expansion of known equipment packages.

A package represents multiple individually identifiable equipment
components sold together as one system.

This module never modifies an approved MSR, guesses unknown package
contents, creates physical serial numbers or authorizes installation.
"""

from types import MappingProxyType


KNOWN_PACKAGE_COMPONENTS = MappingProxyType({
    'RA14AY18AJ1NA / RCFY2417STANMC / R801V0754A17UHSCAP': (
        ('RA14AY18AJ1NA', 1),
        ('RCFY2417STANMC', 1),
        ('R801V0754A17UHSCAP', 1),
    ),
    'RA14AY24BJ1NA / RCFY2414STAAMC / R801T0503A14DZSNAS': (
        ('RA14AY24BJ1NA', 1),
        ('RCFY2414STAAMC', 1),
        ('R801T0503A14DZSNAS', 1),
    ),
    'RA14AY24BJ1NA / RCFY2414STAAMC / R801T0503A14UHSNAS': (
        ('RA14AY24BJ1NA', 1),
        ('RCFY2414STAAMC', 1),
        ('R801T0503A14UHSNAS', 1),
    ),
    'RA14AY24BJ1NA / RCFY2417STANMC / R801V0754A17UHSCAP': (
        ('RA14AY24BJ1NA', 1),
        ('RCFY2417STANMC', 1),
        ('R801V0754A17UHSCAP', 1),
    ),
    'RA14AY24BJ1NA / RCFY2417STANMC / R802V0754A17UHSCAP': (
        ('RA14AY24BJ1NA', 1),
        ('RCFY2417STANMC', 1),
        ('R802V0754A17UHSCAP', 1),
    ),
    'RA14AY24BJ1NA / RCFY2417STANMC / R921T0403A17M4SNAS': (
        ('RA14AY24BJ1NA', 1),
        ('RCFY2417STANMC', 1),
        ('R921T0403A17M4SNAS', 1),
    ),
    'RA14AY36AJ1NA / RCFY3617STANMC / R801V0754A17UHSCAP': (
        ('RA14AY36AJ1NA', 1),
        ('RCFY3617STANMC', 1),
        ('R801V0754A17UHSCAP', 1),
    ),
    'RA14AY36AJ1NA / RCFY3617STANMC / R921V0703A17M4SCAP': (
        ('RA14AY36AJ1NA', 1),
        ('RCFY3617STANMC', 1),
        ('R921V0703A17M4SCAP', 1),
    ),
    'RA14AY36AJ1NA / RCFY3621STANMC / R801T0754A21UHSNAS': (
        ('RA14AY36AJ1NA', 1),
        ('RCFY3621STANMC', 1),
        ('R801T0754A21UHSNAS', 1),
    ),
    'RA14AY36AJ1NA / RCFY3621STANMC / R801T0755A21DZSNAS': (
        ('RA14AY36AJ1NA', 1),
        ('RCFY3621STANMC', 1),
        ('R801T0755A21DZSNAS', 1),
    ),
    'RA14AY36AJ1NA / RCFY3621STANMC / R802V1005A21UHSCAP': (
        ('RA14AY36AJ1NA', 1),
        ('RCFY3621STANMC', 1),
        ('R802V1005A21UHSCAP', 1),
    ),
    'RA15AY18AJ1NA / RCFY2414STAAMC / R802V0503A14UHSCAP': (
        ('RA15AY18AJ1NA', 1),
        ('RCFY2414STAAMC', 1),
        ('R802V0503A14UHSCAP', 1),
    ),
    'UA16AY24AJ2NA / RCFY2417MTANMC / R801V0503A14UHSCAP': (
        ('UA16AY24AJ2NA', 1),
        ('RCFY2417MTANMC', 1),
        ('R801V0503A14UHSCAP', 1),
    ),
    'UA16AY36AJ2NA / RCFY3617STANMC / R801V0754A17UHSCAP': (
        ('UA16AY36AJ2NA', 1),
        ('RCFY3617STANMC', 1),
        ('R801V0754A17UHSCAP', 1),
    ),
    'UA16AY48AJ2NA / RCFY4821STANMC / R801V1005A21UHSCAP': (
        ('UA16AY48AJ2NA', 1),
        ('RCFY4821STANMC', 1),
        ('R801V1005A21UHSCAP', 1),
    ),
})


def _package_key(model_number):

    return " / ".join(
        part.strip().upper()
        for part in model_number.split("/")
    )


def expand_purchase_requirement(
    *,
    model_number,
    quantity,
):

    if (
        type(model_number) is not str
        or not model_number.strip()
        or len(model_number) > 300
    ):
        raise ValueError(
            "Approved model identification is invalid."
        )

    if (
        type(quantity) is not int
        or not 1 <= quantity <= 999
    ):
        raise ValueError(
            "Approved equipment quantity is invalid."
        )

    model = model_number.strip()

    components = KNOWN_PACKAGE_COMPONENTS.get(
        _package_key(model)
    )

    if components is None:

        if "/" in model:

            raise ValueError(
                "A slash-separated model requires a confirmed "
                "equipment package definition before comparison."
            )

        return [{
            "model_number": model,
            "quantity": quantity,
        }]

    results = []

    seen = set()

    for component_model, units_per_package in components:

        normalized = component_model.casefold()

        if normalized in seen:

            raise ValueError(
                "Duplicate component in equipment package definition."
            )

        seen.add(normalized)

        if (
            not component_model
            or "/" in component_model
            or type(units_per_package) is not int
            or units_per_package < 1
        ):
            raise ValueError(
                "Invalid equipment package component."
            )

        results.append({
            "model_number": component_model,
            "quantity": quantity * units_per_package,
        })

    if not results:

        raise ValueError(
            "Equipment package contains no identifiable components."
        )

    return results

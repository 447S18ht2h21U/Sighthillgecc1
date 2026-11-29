"""Shared Amazon SES provider foundation.

No credentials, network connections, email transmission,
authenticated event ingestion or operational authority.

Parsing an SES-shaped event does not authenticate its source.
"""

import re

from dataclasses import dataclass
from datetime import datetime, timezone


class ProviderValidationError(ValueError):
    pass


REQUIRED_EVENTS = frozenset({
    "Send",
    "Delivery",
    "DeliveryDelay",
    "Bounce",
    "Reject",
    "Complaint",
    "Rendering Failure",
})


@dataclass(frozen=True)
class SESConfiguration:
    region: str
    account_id: str
    configuration_set: str
    sender: str
    queue_url: str
    topic_arn: str


def require_string(value, label, maximum=512):
    if (
        not isinstance(value, str)
        or not value
        or len(value) > maximum
        or value != value.strip()
        or any(ord(char) < 32 for char in value)
    ):
        raise ProviderValidationError(
            "Invalid " + label + "."
        )

    return value


def require_email(value):
    value = require_string(value, "email address", 254)

    if not re.fullmatch(
        r"[^\s@,;<>]+@[^\s@,;<>]+\.[^\s@,;<>]+",
        value,
    ):
        raise ProviderValidationError(
            "Invalid email address."
        )

    return value


def validate_configuration(values):
    if not isinstance(values, dict):
        raise ProviderValidationError(
            "SES configuration required."
        )

    region = require_string(
        values.get("region"), "AWS region", 40
    )

    account = require_string(
        values.get("account_id"), "AWS account", 12
    )

    name = require_string(
        values.get("configuration_set"),
        "SES configuration set",
        64,
    )

    sender = require_email(values.get("sender"))

    queue = require_string(
        values.get("queue_url"),
        "delivery event queue",
    )

    topic = require_string(
        values.get("topic_arn"),
        "delivery notification topic",
    )

    if not re.fullmatch(
        r"[a-z]{2}(?:-[a-z]+)+-\d+",
        region,
    ):
        raise ProviderValidationError(
            "Invalid AWS region."
        )

    if not re.fullmatch(r"\d{12}", account):
        raise ProviderValidationError(
            "Invalid AWS account."
        )

    if not re.fullmatch(r"[A-Za-z0-9_-]+", name):
        raise ProviderValidationError(
            "Invalid SES configuration set."
        )

    queue_prefix = (
        f"https://sqs.{region}.amazonaws.com/{account}/"
    )

    if not queue.startswith(queue_prefix):
        raise ProviderValidationError(
            "Event queue differs from configured account or region."
        )

    if not re.fullmatch(
        r"[A-Za-z0-9_-]+(?:\.fifo)?",
        queue[len(queue_prefix):],
    ):
        raise ProviderValidationError(
            "Invalid event queue name."
        )

    topic_prefix = (
        f"arn:aws:sns:{region}:{account}:"
    )

    if not topic.startswith(topic_prefix):
        raise ProviderValidationError(
            "Notification topic differs from configured account or region."
        )

    if not re.fullmatch(
        r"[A-Za-z0-9_-]+",
        topic[len(topic_prefix):],
    ):
        raise ProviderValidationError(
            "Invalid notification topic name."
        )

    return SESConfiguration(
        region=region,
        account_id=account,
        configuration_set=name,
        sender=sender,
        queue_url=queue,
        topic_arn=topic,
    )


def configuration_readiness(values):
    try:
        configuration = validate_configuration(values)
    except ProviderValidationError as error:
        return {
            "configuration_valid": False,
            "configuration_error": str(error),
            "live_dispatch_enabled": False,
            "provider_authenticated": False,
            "delivery_events_authenticated": False,
        }

    return {
        "configuration_valid": True,
        "region": configuration.region,
        "sender": configuration.sender,
        "configuration_set": configuration.configuration_set,
        "required_events": sorted(REQUIRED_EVENTS),
        "live_dispatch_enabled": False,
        "provider_authenticated": False,
        "delivery_events_authenticated": False,
    }


def timestamp(value):
    value = require_string(
        value, "event timestamp", 64
    )

    try:
        parsed = datetime.fromisoformat(
            value.replace("Z", "+00:00")
        )
    except ValueError:
        raise ProviderValidationError(
            "Invalid event timestamp."
        )

    if parsed.tzinfo is None:
        raise ProviderValidationError(
            "Event timestamp must include a timezone."
        )

    return parsed.astimezone(timezone.utc)


def require_object(value, label):
    if not isinstance(value, dict):
        raise ProviderValidationError(
            "Invalid " + label + "."
        )

    return value


def validate_event(
    event,
    *,
    configuration,
    expected_message_id,
    expected_recipient,
):
    """Validate shape and correlation only.

    The caller must independently authenticate the AWS
    event source before using an event as delivery evidence.

    This function deliberately cannot grant delivery authority.
    """

    if not isinstance(configuration, SESConfiguration):
        raise ProviderValidationError(
            "Validated configuration required."
        )

    event = require_object(event, "SES event")

    kind = event.get("eventType")

    if kind not in REQUIRED_EVENTS:
        raise ProviderValidationError(
            "Unsupported SES event type."
        )

    expected_message_id = require_string(
        expected_message_id,
        "expected provider message ID",
    )

    expected_recipient = require_email(
        expected_recipient
    )

    mail = require_object(
        event.get("mail"), "mail event"
    )

    if mail.get("messageId") != expected_message_id:
        raise ProviderValidationError(
            "Provider message ID differs."
        )

    if mail.get("sendingAccountId") != configuration.account_id:
        raise ProviderValidationError(
            "Sending account differs."
        )

    if mail.get("source") != configuration.sender:
        raise ProviderValidationError(
            "Sender identity differs."
        )

    destination = mail.get("destination")

    if destination != [expected_recipient]:
        raise ProviderValidationError(
            "Expected exactly one matching recipient."
        )

    tags = require_object(
        mail.get("tags"), "event tags"
    )

    if tags.get("ses:configuration-set") != [
        configuration.configuration_set
    ]:
        raise ProviderValidationError(
            "SES configuration set differs."
        )

    sent_at = timestamp(mail.get("timestamp"))

    section_names = {
        "Send": "send",
        "Delivery": "delivery",
        "DeliveryDelay": "deliveryDelay",
        "Bounce": "bounce",
        "Reject": "reject",
        "Complaint": "complaint",
        "Rendering Failure": "failure",
    }

    detail = require_object(
        event.get(section_names[kind]),
        "event details",
    )

    event_at = sent_at
    smtp_response = None

    if kind == "Delivery":
        if detail.get("recipients") != [
            expected_recipient
        ]:
            raise ProviderValidationError(
                "Delivery recipient differs."
            )

        event_at = timestamp(
            detail.get("timestamp")
        )

        smtp_response = require_string(
            detail.get("smtpResponse"),
            "receiving server response",
            2048,
        )

        if not re.match(
            r"^2\d{2}(?:[\s-]|$)",
            smtp_response,
        ):
            raise ProviderValidationError(
                "Successful receiving server response required."
            )

    elif kind in (
        "DeliveryDelay",
        "Bounce",
        "Complaint",
    ):
        recipient_fields = {
            "DeliveryDelay": "delayedRecipients",
            "Bounce": "bouncedRecipients",
            "Complaint": "complainedRecipients",
        }

        recipients = detail.get(
            recipient_fields[kind]
        )

        if (
            not isinstance(recipients, list)
            or len(recipients) != 1
            or not isinstance(recipients[0], dict)
            or recipients[0].get("emailAddress")
                != expected_recipient
        ):
            raise ProviderValidationError(
                "Event recipient differs."
            )

        event_at = timestamp(
            detail.get("timestamp")
        )

    if event_at < sent_at:
        raise ProviderValidationError(
            "Event precedes original submission."
        )

    classifications = {
        "Send": "SUBMISSION_REPORTED",
        "Delivery": "DELIVERY_REPORTED",
        "DeliveryDelay": "DELAY_REPORTED",
        "Bounce": "BOUNCE_REPORTED",
        "Reject": "REJECTION_REPORTED",
        "Complaint": "COMPLAINT_REPORTED",
        "Rendering Failure": "RENDERING_FAILURE_REPORTED",
    }

    return {
        "provider": "AMAZON_SES",
        "provider_message_id": expected_message_id,
        "recipient": expected_recipient,
        "event_type": kind,
        "reported_status": classifications[kind],
        "reported_sent_at": sent_at.isoformat(),
        "reported_event_at": event_at.isoformat(),
        "smtp_response": smtp_response,
        "source_authenticated": False,
        "provider_authenticated": False,
        "customer_delivery_verified": False,
        "project_completion_authorized": False,
    }

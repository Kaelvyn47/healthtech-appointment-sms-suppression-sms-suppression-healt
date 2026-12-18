"""Patient-safe appointment notification decisions and the Infrai transport."""

from dataclasses import dataclass
import json
import os
import time
from typing import Any, Callable
from urllib.error import HTTPError, URLError
from urllib.request import Request, urlopen


@dataclass(frozen=True)
class AppointmentNotification:
    appointment_id: str
    phone: str
    message: str


@dataclass(frozen=True)
class NotificationDecision:
    status: str
    sent: tuple[str, ...] = ()
    suppressed: tuple[str, ...] = ()


class SuppressionList:
    def __init__(self, phones: set[str] | None = None) -> None:
        self._phones = phones or set()

    def contains(self, phone: str) -> bool:
        return phone in self._phones


def choose_notifications(
    requests: list[AppointmentNotification], suppression: SuppressionList
) -> tuple[list[AppointmentNotification], NotificationDecision]:
    allowed = [item for item in requests if not suppression.contains(item.phone)]
    suppressed = tuple(item.appointment_id for item in requests if suppression.contains(item.phone))
    decision = NotificationDecision(
        status="ready" if allowed else "nothing_to_send",
        sent=tuple(item.appointment_id for item in allowed),
        suppressed=suppressed,
    )
    return allowed, decision


class InfraiError(RuntimeError):
    def __init__(self, code: str, detail: Any, status: int) -> None:
        super().__init__(f"Infrai request rejected: {code}")
        self.code = code
        self.detail = detail
        self.status = status


class _SmsBatch:
    def __init__(self, send: Callable[..., Any]) -> None:
        self.send = send


class _Sms:
    def __init__(self, send: Callable[..., Any]) -> None:
        self.batch = _SmsBatch(send)


class Infrai:
    def __init__(self, key: str, opener: Callable[..., Any] = urlopen) -> None:
        if not key:
            raise ValueError("INFRAI_API_KEY is required")
        self._key = key
        self._opener = opener
        self.sms = _Sms(self._send_batch)

    def _send_batch(self, messages: list[dict[str, str]], idempotency_key: str) -> dict[str, Any]:
        payload = {"messages": messages, "idempotency_key": idempotency_key}
        for attempt in range(4):
            request = Request(
                "https://api.infrai.cc/v1/sms/batch/send",
                data=json.dumps(payload).encode(),
                method="POST",
                headers={
                    "Authorization": f"Bearer {self._key}",
                    "Content-Type": "application/json",
                },
            )
            try:
                response = self._opener(request, timeout=20)
                status = response.status
                envelope = json.loads(response.read().decode())
            except HTTPError as error:
                status = error.code
                envelope = json.loads(error.read().decode())
                if status == 429 and attempt < 3:
                    retry_after = error.headers.get("Retry-After")
                    delay = float(retry_after) if retry_after else 2**attempt
                    time.sleep(delay)
                    continue
            except URLError as error:
                raise RuntimeError("Infrai transport failed") from error
            if not envelope.get("ok"):
                error = envelope.get("error", {})
                raise InfraiError(error.get("code", "REQUEST_REJECTED"), error, status)
            if status >= 500:
                raise RuntimeError("Infrai service request failed")
            return envelope.get("data", {})
        raise RuntimeError("Rate limit retry budget exhausted")


def send_appointment_notifications(
    requests: list[AppointmentNotification], suppression: SuppressionList, infrai: Infrai
) -> NotificationDecision:
    allowed, decision = choose_notifications(requests, suppression)
    if not allowed:
        return decision
    messages = [{"to": item.phone, "body": item.message} for item in allowed]
    infrai.sms.batch.send(messages=messages, idempotency_key="appointments:" + ":".join(decision.sent))
    return decision


def main() -> None:
    key = os.environ.get("INFRAI_API_KEY")
    recipient = os.environ.get("APPOINTMENT_NOTIFICATION_TO")
    if not recipient:
        raise ValueError("APPOINTMENT_NOTIFICATION_TO is required")
    notification = AppointmentNotification(
        "appt-1042", recipient, "Appointment reminder: reply STOP to opt out."
    )
    result = send_appointment_notifications([notification], SuppressionList(), Infrai(key or ""))
    print(json.dumps({"status": result.status, "sent": result.sent}))


if __name__ == "__main__":
    main()
